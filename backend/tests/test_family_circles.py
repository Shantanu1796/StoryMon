from app.models.family import FamilyMembership
from tests.helpers import auth_headers, make_user


def create_circle(client, headers, name="Sunday cousins"):
    return client.post("/api/v1/family/circles", headers=headers, json={"name": name})


def test_create_list_and_detail(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    created = create_circle(client, headers)
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Sunday cousins"
    assert body["my_role"] == "owner"
    assert body["owner_name"] == user.name
    assert body["member_count"] == 1

    listed = client.get("/api/v1/family/circles", headers=headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [body["id"]]

    detail = client.get(f"/api/v1/family/circles/{body['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["members"][0]["user_id"] == user.id


def test_duplicate_circle_name_is_rejected(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    assert create_circle(client, headers).status_code == 201
    duplicate = create_circle(client, headers, "sunday cousins")
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "circle_exists"


def test_member_cannot_rename_or_delete(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner)).json()
    db_session.add(FamilyMembership(circle_id=circle["id"], user_id=member.id))
    db_session.commit()

    headers = auth_headers(member)
    assert client.patch(
        f"/api/v1/family/circles/{circle['id']}", headers=headers, json={"name": "New"}
    ).status_code == 403
    assert client.delete(
        f"/api/v1/family/circles/{circle['id']}", headers=headers
    ).status_code == 403


def test_non_member_cannot_read_circle(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    circle = create_circle(client, auth_headers(owner)).json()
    assert client.get(
        f"/api/v1/family/circles/{circle['id']}", headers=auth_headers(other)
    ).status_code == 404


def test_owner_can_rename_and_delete(client, db_session):
    user = make_user(db_session)
    headers = auth_headers(user)
    circle = create_circle(client, headers).json()

    renamed = client.patch(
        f"/api/v1/family/circles/{circle['id']}",
        headers=headers,
        json={"name": "Cousins forever"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Cousins forever"

    assert client.delete(
        f"/api/v1/family/circles/{circle['id']}", headers=headers
    ).status_code == 204
    assert client.get(
        f"/api/v1/family/circles/{circle['id']}", headers=headers
    ).status_code == 404


def test_member_can_leave_but_owner_cannot(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner)).json()
    db_session.add(FamilyMembership(circle_id=circle["id"], user_id=member.id))
    db_session.commit()

    member_headers = auth_headers(member)
    assert client.delete(
        f"/api/v1/family/circles/{circle['id']}/members/me", headers=member_headers
    ).status_code == 204
    assert client.get("/api/v1/family/circles", headers=member_headers).json() == []

    owner_leave = client.delete(
        f"/api/v1/family/circles/{circle['id']}/members/me", headers=auth_headers(owner)
    )
    assert owner_leave.status_code == 400
    assert owner_leave.json()["detail"]["code"] == "owner_cannot_leave"
