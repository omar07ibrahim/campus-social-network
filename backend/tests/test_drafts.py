"""Shared drafts over REST (FR-7, NFR-8): version checks, publishing once, officer-only."""

import pytest

from app.models import Draft


@pytest.fixture
def team(session, make_user, make_group):
    salama, salama_h = make_user("Salama")
    aro, aro_h = make_user("Aro")
    omar, omar_h = make_user("Omar")
    group = make_group("Robotics", officers=[salama, aro], members=[omar])
    draft = Draft(
        group_id=group.id, title="Build night", content_html="<p>v1</p>", last_edited_by=salama.id
    )
    session.add(draft)
    session.commit()
    return {"group": group, "draft": draft, "salama": salama_h, "aro": aro_h, "omar": omar_h}


def _save(client, team, who, text, version):
    return client.put(
        f"/drafts/{team['draft'].id}",
        json={"title": "Build night", "content_html": f"<p>{text}</p>", "version": version},
        headers=team[who],
    )


def test_save_increments_version(client, team):
    res = _save(client, team, "salama", "v2", 1)
    assert res.status_code == 200
    assert res.json()["version"] == 2
    assert res.json()["editor"]["display_name"] == "Salama"


def test_stale_save_gets_409_with_current_draft(client, team):
    assert _save(client, team, "salama", "salama edit", 1).status_code == 200
    res = _save(client, team, "aro", "aro edit", 1)  # Aro still had version 1
    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "version_conflict"
    assert body["current"]["version"] == 2
    assert body["current"]["content_html"] == "<p>salama edit</p>"
    # After merging, Aro saves on top of version 2.
    assert _save(client, team, "aro", "merged", 2).json()["version"] == 3


def test_member_who_is_not_officer_cannot_see_or_edit(client, team):
    assert client.get(f"/drafts/{team['draft'].id}", headers=team["omar"]).status_code == 404
    assert _save(client, team, "omar", "x", 1).status_code == 404
    assert client.get(f"/groups/{team['group'].id}/drafts", headers=team["omar"]).status_code == 403


def test_publish_once(client, team):
    did = team["draft"].id
    first = client.post(f"/drafts/{did}/publish", json={"version": 1}, headers=team["salama"])
    assert first.status_code == 201
    assert first.json()["group"]["name"] == "Robotics"
    second = client.post(f"/drafts/{did}/publish", json={"version": 1}, headers=team["aro"])
    assert second.status_code == 409
    assert second.json()["code"] == "already_published"
    feed = client.get("/posts", headers=team["omar"]).json()
    assert len(feed) == 1


def test_draft_html_is_sanitized(client, team):
    res = client.put(
        f"/drafts/{team['draft'].id}",
        json={"title": "t", "content_html": "<p>ok</p><script>x()</script>", "version": 1},
        headers=team["salama"],
    )
    assert "script" not in res.json()["content_html"]
