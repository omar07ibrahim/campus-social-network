"""Moderation and appeals (FR-5, FR-6, FR-10, FR-14, NFR-5, NFR-12)."""

import pytest
from sqlalchemy import select

from app.models import AuditEvent, ModerationRecord, Post


@pytest.fixture
def setup(session, make_user, make_group):
    author, author_h = make_user("Noor")
    reporter, reporter_h = make_user("Omar")
    mod1, mod1_h = make_user("Makar", role="moderator")
    mod2, mod2_h = make_user("Layla", role="moderator")
    officer, officer_h = make_user("Salama")
    group = make_group("Robotics", officers=[officer], members=[author])
    campus = Post(author_id=author.id, content_html="<p>buy now</p>")
    grouped = Post(
        author_id=author.id, visibility="group", group_id=group.id, content_html="<p>g</p>"
    )
    session.add_all([campus, grouped])
    session.commit()
    return locals()


def test_report_once(client, setup):
    pid = setup["campus"].id
    h = setup["reporter_h"]
    assert (
        client.post(f"/posts/{pid}/reports", json={"reason": "spam"}, headers=h).status_code == 201
    )
    res = client.post(f"/posts/{pid}/reports", json={"reason": "spam"}, headers=h)
    assert res.status_code == 409
    assert res.json()["code"] == "already_reported"


def test_moderator_sees_report_and_hides(client, setup, session):
    pid = setup["campus"].id
    client.post(f"/posts/{pid}/reports", json={"reason": "spam"}, headers=setup["reporter_h"])
    queue = client.get("/moderation/reports", headers=setup["mod1_h"]).json()
    assert [r["post_id"] for r in queue] == [pid]
    res = client.post(f"/posts/{pid}/hide", json={"reason": "spam link"}, headers=setup["mod1_h"])
    assert res.status_code == 200
    assert client.get("/moderation/reports", headers=setup["mod1_h"]).json() == []
    session.expire_all()
    assert session.get(Post, pid).status == "hidden"
    assert session.scalar(select(AuditEvent).where(AuditEvent.action == "hide_post"))


def test_officer_can_hide_in_own_group_only(client, setup):
    h = setup["officer_h"]
    assert (
        client.post(
            f"/posts/{setup['grouped'].id}/hide", json={"reason": "off topic"}, headers=h
        ).status_code
        == 200
    )
    res = client.post(f"/posts/{setup['campus'].id}/hide", json={"reason": "off topic"}, headers=h)
    assert res.status_code == 403


def _hide_and_appeal(client, setup):
    pid = setup["campus"].id
    rid = client.post(
        f"/posts/{pid}/hide", json={"reason": "spam"}, headers=setup["mod1_h"]
    ).json()["id"]
    res = client.post(
        f"/moderation/{rid}/appeal", json={"statement": "Not spam"}, headers=setup["author_h"]
    )
    assert res.status_code == 200
    return pid, rid


def test_author_sees_own_records(client, setup):
    _, rid = _hide_and_appeal(client, setup)
    mine = client.get("/moderation/mine", headers=setup["author_h"]).json()
    assert mine[0]["id"] == rid
    assert mine[0]["appeal_status"] == "pending"


def test_only_author_can_appeal_and_only_once(client, setup):
    _, rid = _hide_and_appeal(client, setup)
    again = client.post(
        f"/moderation/{rid}/appeal", json={"statement": "again"}, headers=setup["author_h"]
    )
    assert again.status_code == 409
    other = client.post(
        f"/moderation/{rid}/appeal", json={"statement": "not mine"}, headers=setup["reporter_h"]
    )
    assert other.status_code == 403


def test_same_moderator_cannot_decide_appeal(client, setup):
    _, rid = _hide_and_appeal(client, setup)
    res = client.post(
        f"/moderation/{rid}/appeal/decision", json={"outcome": "upheld"}, headers=setup["mod1_h"]
    )
    assert res.status_code == 403
    assert res.json()["code"] == "same_moderator"


def test_second_moderator_restores_post(client, setup):
    pid, rid = _hide_and_appeal(client, setup)
    res = client.post(
        f"/moderation/{rid}/appeal/decision",
        json={"outcome": "restored", "note": "Fine"},
        headers=setup["mod2_h"],
    )
    assert res.status_code == 200
    assert res.json()["appeal_status"] == "restored"
    assert client.get(f"/posts/{pid}", headers=setup["reporter_h"]).status_code == 200


def test_database_rejects_same_moderator_even_if_code_forgets(session, setup):
    record = ModerationRecord(post_id=setup["campus"].id, decided_by=setup["mod1"].id, reason="x")
    session.add(record)
    session.commit()
    record.appeal_decided_by = setup["mod1"].id
    with pytest.raises(Exception, match="CHECK constraint"):
        session.commit()
    session.rollback()
