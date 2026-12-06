from app.models.family import FamilyMembership
from app.models.story import Story
from tests.helpers import auth_headers, make_user


def create_circle(client, headers, name="Sunday cousins"):
    return client.post("/api/v1/family/circles", headers=headers, json={"name": name}).json()


def add_member(db, circle_id, user):
    db.add(FamilyMembership(circle_id=circle_id, user_id=user.id))
    db.commit()


def make_story(db, owner, title="A Beach Day"):
    story = Story(owner_id=owner.id, title=title, child="Maya", theme="forest", cover="forest")
    db.add(story)
    db.commit()
    db.refresh(story)
    return story


def share(client, headers, circle_id, story_id):
    return client.post(
        f"/api/v1/family/circles/{circle_id}/stories/{story_id}", headers=headers
    )


def test_owner_shares_story_and_member_sees_it(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner))
    add_member(db_session, circle["id"], member)
    story = make_story(db_session, owner)

    created = share(client, auth_headers(owner), circle["id"], story.id)
    assert created.status_code == 201
    assert created.json()["title"] == "A Beach Day"
    assert created.json()["shared_by_name"] == owner.name

    listed = client.get(
        f"/api/v1/family/circles/{circle['id']}/stories", headers=auth_headers(member)
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [story.id]


def test_non_member_cannot_see_shared_stories(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    other = make_user(db_session, "other@example.com")
    circle = create_circle(client, auth_headers(owner))
    story = make_story(db_session, owner)
    share(client, auth_headers(owner), circle["id"], story.id)

    assert client.get(
        f"/api/v1/family/circles/{circle['id']}/stories", headers=auth_headers(other)
    ).status_code == 404


def test_member_cannot_share_someone_elses_story(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner))
    add_member(db_session, circle["id"], member)
    story = make_story(db_session, owner)

    assert share(client, auth_headers(member), circle["id"], story.id).status_code == 404


def test_duplicate_share_is_rejected(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    circle = create_circle(client, auth_headers(owner))
    story = make_story(db_session, owner)
    assert share(client, auth_headers(owner), circle["id"], story.id).status_code == 201
    duplicate = share(client, auth_headers(owner), circle["id"], story.id)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "already_shared"


def test_circle_owner_can_unshare_story(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner))
    add_member(db_session, circle["id"], member)
    story = make_story(db_session, member)
    share(client, auth_headers(member), circle["id"], story.id)

    unshared = client.delete(
        f"/api/v1/family/circles/{circle['id']}/stories/{story.id}",
        headers=auth_headers(owner),
    )
    assert unshared.status_code == 204
    listed = client.get(
        f"/api/v1/family/circles/{circle['id']}/stories", headers=auth_headers(owner)
    )
    assert listed.json() == []


def test_leaving_circle_removes_members_shares(client, db_session):
    owner = make_user(db_session, "owner@example.com")
    member = make_user(db_session, "member@example.com")
    circle = create_circle(client, auth_headers(owner))
    add_member(db_session, circle["id"], member)
    story = make_story(db_session, member)
    share(client, auth_headers(member), circle["id"], story.id)

    assert client.delete(
        f"/api/v1/family/circles/{circle['id']}/members/me",
        headers=auth_headers(member),
    ).status_code == 204
    listed = client.get(
        f"/api/v1/family/circles/{circle['id']}/stories", headers=auth_headers(owner)
    )
    assert listed.json() == []
