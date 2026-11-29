"""WebSocket channel (FR-13, docs/websocket.md): live updates between two sessions,
concurrent edits, reconnection and refused or revoked access."""

import pytest
from starlette.websockets import WebSocketDisconnect

from app.models import Draft
from app.security import create_access_token


def connect(client, user):
    """Open a socket for ``user`` and consume the ``ready`` message."""
    ws = client.websocket_connect(f"/ws?token={create_access_token(user.id)}")
    ws.__enter__()
    assert ws.receive_json()["type"] == "ready"
    return ws


def subscribe(ws, channel):
    ws.send_json({"type": "subscribe", "channel": channel})
    return ws.receive_json()


def assert_nothing_pending(ws):
    """Messages arrive in order, so if the reply to ping is pong, nothing else was queued."""
    ws.send_json({"type": "ping"})
    assert ws.receive_json() == {"type": "pong"}


@pytest.fixture
def team(session, make_user, make_group):
    salama, salama_h = make_user("Salama")
    aro, aro_h = make_user("Aro")
    noor, noor_h = make_user("Noor")
    group = make_group("Robotics", officers=[salama, aro])
    draft = Draft(
        group_id=group.id, title="Build night", content_html="<p>v1</p>", last_edited_by=salama.id
    )
    session.add(draft)
    session.commit()
    return locals()


def test_invalid_token_gets_error_and_close_4401(client):
    with client.websocket_connect("/ws?token=forged") as ws:
        assert ws.receive_json()["code"] == "invalid_token"
        with pytest.raises(WebSocketDisconnect) as exc:
            ws.receive_json()
        assert exc.value.code == 4401


def test_new_post_reaches_other_session_live(client, team):
    ws = connect(client, team["noor"])
    assert subscribe(ws, "feed") == {"type": "subscribed", "channel": "feed"}
    client.post("/posts", json={"content_html": "<p>Hello live</p>"}, headers=team["salama_h"])
    event = ws.receive_json()
    assert event["type"] == "post.created"
    assert event["post"]["content_html"] == "<p>Hello live</p>"
    ws.__exit__(None, None, None)


def test_group_post_not_pushed_to_non_member(client, team):
    ws = connect(client, team["noor"])
    subscribe(ws, "feed")
    client.post(
        "/posts",
        json={"content_html": "<p>secret</p>", "visibility": "group", "group_id": team["group"].id},
        headers=team["salama_h"],
    )
    assert_nothing_pending(ws)
    ws.__exit__(None, None, None)


def test_non_officer_refused_draft_channel_but_stays_connected(client, team):
    ws = connect(client, team["noor"])
    reply = subscribe(ws, f"draft:{team['draft'].id}")
    assert reply["type"] == "error"
    assert reply["code"] == "forbidden_channel"
    assert_nothing_pending(ws)  # connection still usable
    ws.__exit__(None, None, None)


def test_unknown_channel_and_bad_message(client, team):
    ws = connect(client, team["noor"])
    assert subscribe(ws, "nonsense")["code"] == "unknown_channel"
    ws.send_text("not json")
    assert ws.receive_json()["code"] == "bad_message"
    ws.__exit__(None, None, None)


def test_two_officers_see_presence_edits_and_conflict(client, team):
    channel = f"draft:{team['draft'].id}"
    s_ws = connect(client, team["salama"])
    assert subscribe(s_ws, channel)["type"] == "subscribed"
    assert s_ws.receive_json()["viewers"] == ["Salama"]
    a_ws = connect(client, team["aro"])
    subscribe(a_ws, channel)
    assert a_ws.receive_json()["viewers"] == ["Aro", "Salama"]
    assert s_ws.receive_json()["viewers"] == ["Aro", "Salama"]

    # Both loaded version 1. Salama saves first.
    body = {"title": "Build night", "content_html": "<p>Salama</p>", "version": 1}
    assert (
        client.put(f"/drafts/{team['draft'].id}", json=body, headers=team["salama_h"]).status_code
        == 200
    )
    for ws in (s_ws, a_ws):
        event = ws.receive_json()
        assert event["type"] == "draft.updated"
        assert event["draft"]["version"] == 2
        assert event["draft"]["editor"]["display_name"] == "Salama"

    # Aro's save based on version 1 is refused; nobody gets an update event.
    body = {"title": "Build night", "content_html": "<p>Aro</p>", "version": 1}
    res = client.put(f"/drafts/{team['draft'].id}", json=body, headers=team["aro_h"])
    assert res.status_code == 409
    assert_nothing_pending(s_ws)

    # Aro leaves: Salama sees presence shrink.
    a_ws.__exit__(None, None, None)
    assert s_ws.receive_json()["viewers"] == ["Salama"]
    s_ws.__exit__(None, None, None)


def test_officer_removed_while_connected_stops_receiving(client, team):
    channel = f"draft:{team['draft'].id}"
    a_ws = connect(client, team["aro"])
    subscribe(a_ws, channel)
    a_ws.receive_json()  # presence
    res = client.put(
        f"/groups/{team['group'].id}/members/{team['aro'].id}",
        json={"role": "member"},
        headers=team["salama_h"],
    )
    assert res.status_code == 200
    revoked = a_ws.receive_json()
    assert revoked == {"type": "unsubscribed", "channel": channel, "reason": "access_revoked"}
    body = {"title": "t", "content_html": "<p>after</p>", "version": 1}
    client.put(f"/drafts/{team['draft'].id}", json=body, headers=team["salama_h"])
    assert_nothing_pending(a_ws)
    a_ws.__exit__(None, None, None)


def test_member_who_leaves_stops_getting_group_posts(client, team, session, make_user):
    from app.models import GroupMembership

    omar, omar_h = make_user("Omar")
    session.add(GroupMembership(user_id=omar.id, group_id=team["group"].id, role="member"))
    session.commit()
    ws = connect(client, omar)
    subscribe(ws, "feed")
    group_post = {"content_html": "<p>g</p>", "visibility": "group", "group_id": team["group"].id}
    client.post("/posts", json=group_post, headers=team["salama_h"])
    assert ws.receive_json()["type"] == "post.created"
    client.delete(f"/groups/{team['group'].id}/members/me", headers=omar_h)
    client.post("/posts", json=group_post, headers=team["salama_h"])
    assert_nothing_pending(ws)
    ws.__exit__(None, None, None)


def test_reconnect_resubscribes_and_rest_shows_missed_changes(client, team):
    channel = f"draft:{team['draft'].id}"
    a_ws = connect(client, team["aro"])
    subscribe(a_ws, channel)
    a_ws.receive_json()
    a_ws.__exit__(None, None, None)  # connection drops

    # A change happens while Aro is offline.
    body = {"title": "t", "content_html": "<p>while offline</p>", "version": 1}
    client.put(f"/drafts/{team['draft'].id}", json=body, headers=team["salama_h"])

    # Client reconnects, subscribes again and refetches over REST (docs/websocket.md).
    a_ws = connect(client, team["aro"])
    assert subscribe(a_ws, channel)["type"] == "subscribed"
    a_ws.receive_json()  # presence
    latest = client.get(f"/drafts/{team['draft'].id}", headers=team["aro_h"]).json()
    assert latest["version"] == 2
    assert latest["content_html"] == "<p>while offline</p>"
    body = {"title": "t", "content_html": "<p>live again</p>", "version": 2}
    client.put(f"/drafts/{team['draft'].id}", json=body, headers=team["salama_h"])
    assert a_ws.receive_json()["type"] == "draft.updated"
    a_ws.__exit__(None, None, None)


def test_comment_reaches_post_channel(client, team):
    pid = client.post("/posts", json={"content_html": "<p>q</p>"}, headers=team["salama_h"]).json()[
        "id"
    ]
    ws = connect(client, team["noor"])
    subscribe(ws, f"post:{pid}")
    client.post(f"/posts/{pid}/comments", json={"content": "live reply"}, headers=team["aro_h"])
    event = ws.receive_json()
    assert event["type"] == "comment.created"
    assert event["comment"]["content"] == "live reply"
    ws.__exit__(None, None, None)


def test_report_reaches_moderators_only(client, team, make_user):
    mod, _ = make_user("Makar", role="moderator")
    pid = client.post("/posts", json={"content_html": "<p>q</p>"}, headers=team["salama_h"]).json()[
        "id"
    ]
    student_ws = connect(client, team["noor"])
    assert subscribe(student_ws, "moderation")["code"] == "forbidden_channel"
    mod_ws = connect(client, mod)
    subscribe(mod_ws, "moderation")
    client.post(f"/posts/{pid}/reports", json={"reason": "spam"}, headers=team["noor_h"])
    assert mod_ws.receive_json()["type"] == "report.created"
    mod_ws.__exit__(None, None, None)
    student_ws.__exit__(None, None, None)
