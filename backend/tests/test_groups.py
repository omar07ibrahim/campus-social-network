"""Communities (FR-9, FR-12): create, join, leave, officers, verification."""


def test_create_group_makes_creator_officer(client, make_user):
    _, h = make_user("Aro")
    res = client.post("/groups", json={"name": "Photo Club"}, headers=h)
    assert res.status_code == 201
    assert res.json()["my_role"] == "officer"


def test_duplicate_group_name(client, make_user):
    _, h = make_user("Aro")
    client.post("/groups", json={"name": "Photo Club"}, headers=h)
    assert client.post("/groups", json={"name": "Photo Club"}, headers=h).status_code == 409


def test_join_and_leave(client, make_user, make_group):
    salama, _ = make_user("Salama")
    _, omar_h = make_user("Omar")
    group = make_group("Robotics", officers=[salama])
    assert client.post(f"/groups/{group.id}/join", headers=omar_h).json()["my_role"] == "member"
    assert client.post(f"/groups/{group.id}/join", headers=omar_h).status_code == 409
    assert client.delete(f"/groups/{group.id}/members/me", headers=omar_h).status_code == 204


def test_last_officer_cannot_leave(client, make_user, make_group):
    salama, h = make_user("Salama")
    group = make_group("Robotics", officers=[salama])
    res = client.delete(f"/groups/{group.id}/members/me", headers=h)
    assert res.status_code == 409
    assert res.json()["code"] == "last_officer"


def test_officer_appoints_officer(client, make_user, make_group):
    salama, h = make_user("Salama")
    omar, _ = make_user("Omar")
    group = make_group("Robotics", officers=[salama], members=[omar])
    res = client.put(f"/groups/{group.id}/members/{omar.id}", json={"role": "officer"}, headers=h)
    assert res.status_code == 200
    assert res.json()["role"] == "officer"


def test_student_affairs_verifies(client, make_user, make_group):
    salama, _ = make_user("Salama")
    _, affairs_h = make_user("Hessa", role="student_affairs")
    group = make_group("Robotics", officers=[salama])
    res = client.post(f"/groups/{group.id}/verify", headers=affairs_h)
    assert res.status_code == 200
    assert res.json()["verified"] is True
