"""Access rules (ADR-01): requests changed by hand must not read or change protected content.

Each test plays an attacker who calls the API directly, bypassing the UI.
"""

import pytest

from app.models import Post


@pytest.fixture
def world(session, make_user, make_group):
    """Robotics Club (Salama officer, Omar member) with one group-only post; Noor outsider."""
    salama, salama_h = make_user("Salama")
    omar, omar_h = make_user("Omar")
    noor, noor_h = make_user("Noor")
    mod, mod_h = make_user("Makar", role="moderator")
    group = make_group("Robotics Club", officers=[salama], members=[omar])
    post = Post(author_id=salama.id, visibility="group", group_id=group.id, content_html="<p>x</p>")
    session.add(post)
    session.commit()
    return {
        "group": group,
        "post": post,
        "salama": salama_h,
        "omar": omar_h,
        "noor": noor_h,
        "mod": mod_h,
    }


def test_outsider_feed_excludes_group_post(client, world):
    ids = [p["id"] for p in client.get("/posts", headers=world["noor"]).json()]
    assert world["post"].id not in ids


def test_member_feed_includes_group_post(client, world):
    ids = [p["id"] for p in client.get("/posts", headers=world["omar"]).json()]
    assert world["post"].id in ids


def test_outsider_direct_link_is_404_not_403(client, world):
    res = client.get(f"/posts/{world['post'].id}", headers=world["noor"])
    assert res.status_code == 404  # existence is not revealed


def test_outsider_cannot_read_comments(client, world):
    res = client.get(f"/posts/{world['post'].id}/comments", headers=world["noor"])
    assert res.status_code == 404


def test_outsider_cannot_comment(client, world):
    res = client.post(
        f"/posts/{world['post'].id}/comments", json={"content": "hi"}, headers=world["noor"]
    )
    assert res.status_code == 404


def test_outsider_cannot_filter_feed_by_group(client, world):
    res = client.get(f"/posts?group_id={world['group'].id}", headers=world["noor"])
    assert res.status_code == 403
    assert res.json()["code"] == "not_group_member"


def test_outsider_cannot_post_into_group(client, world):
    res = client.post(
        "/posts",
        json={"content_html": "<p>spam</p>", "visibility": "group", "group_id": world["group"].id},
        headers=world["noor"],
    )
    assert res.status_code == 403


def test_outsider_cannot_list_members(client, world):
    res = client.get(f"/groups/{world['group'].id}/members", headers=world["noor"])
    assert res.status_code == 403


def test_member_cannot_appoint_officer(client, world, session):
    res = client.put(
        f"/groups/{world['group'].id}/members/1", json={"role": "officer"}, headers=world["omar"]
    )
    assert res.status_code == 403
    assert res.json()["code"] == "not_officer"


def test_student_cannot_verify_group(client, world):
    res = client.post(f"/groups/{world['group'].id}/verify", headers=world["salama"])
    assert res.status_code == 403
    assert res.json()["code"] == "not_student_affairs"


def test_leaving_group_removes_access(client, world):
    assert client.get(f"/posts/{world['post'].id}", headers=world["omar"]).status_code == 200
    gid = world["group"].id
    assert client.delete(f"/groups/{gid}/members/me", headers=world["omar"]).status_code == 204
    assert client.get(f"/posts/{world['post'].id}", headers=world["omar"]).status_code == 404


def test_moderator_can_open_reported_group_post_but_not_in_feed(client, world):
    pid = world["post"].id
    assert client.get(f"/posts/{pid}", headers=world["mod"]).status_code == 200
    assert pid not in [p["id"] for p in client.get("/posts", headers=world["mod"]).json()]


def test_student_cannot_read_moderation_queue(client, world):
    assert client.get("/moderation/reports", headers=world["omar"]).status_code == 403
    assert client.get("/moderation/records", headers=world["omar"]).status_code == 403


def test_member_cannot_hide_group_post(client, world):
    res = client.post(
        f"/posts/{world['post'].id}/hide", json={"reason": "dislike"}, headers=world["omar"]
    )
    assert res.status_code == 403


def test_hidden_post_invisible_to_others_but_visible_to_author(client, world):
    pid = world["post"].id
    assert (
        client.post(f"/posts/{pid}/hide", json={"reason": "spam"}, headers=world["mod"]).status_code
        == 200
    )
    assert client.get(f"/posts/{pid}", headers=world["omar"]).status_code == 404
    assert client.get(f"/posts/{pid}", headers=world["salama"]).status_code == 200
    ids = [p["id"] for p in client.get("/posts", headers=world["salama"]).json()]
    assert pid not in ids


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/posts"),
        ("post", "/posts"),
        ("get", "/groups"),
        ("post", "/groups/1/join"),
        ("post", "/posts/1/hide"),
        ("get", "/moderation/reports"),
    ],
)
def test_every_protected_endpoint_requires_token(client, method, path):
    res = client.request(method.upper(), path, json={})
    assert res.status_code == 401
