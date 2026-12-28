"""Project CRUD, membership and role-authorization tests."""

import pytest


ROLES = ["ADMIN", "MANAGER", "MEMBER", "VIEWER"]


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_project_defaults_and_owner(client, actor, make_project):
    project = make_project(name="Website", key="WEB", description="Redesign")
    assert project["id"] >= 1
    assert project["name"] == "Website"
    assert project["key"] == "WEB"
    assert project["description"] == "Redesign"
    assert project["owner_id"] == actor["id"]
    assert project["is_archived"] is False
    assert project["created_at"]
    assert "members" not in project


def test_create_project_without_description(client):
    r = client.post("/projects/", json={"name": "No desc", "key": "NODESC"})
    assert r.status_code == 200
    assert r.json()["description"] is None


def test_create_project_creator_becomes_admin_member(client, actor, make_project):
    project = make_project()
    members = client.get(f"/projects/{project['id']}/members").json()
    assert len(members) == 1
    assert members[0]["user_id"] == actor["id"]
    assert members[0]["role"] == "ADMIN"


def test_create_project_duplicate_key_400(client, make_project):
    make_project(key="DUP")
    r = client.post("/projects/", json={"name": "Another", "key": "DUP"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Project key already exists"


def test_project_keys_are_case_sensitive_in_uniqueness_check(client, make_project):
    # Lowercase keys are rejected by schema validation before the duplicate check.
    make_project(key="CASE")
    r = client.post("/projects/", json={"name": "Lower", "key": "case"})
    assert r.status_code == 422


@pytest.mark.parametrize(
    "key",
    ["", "lower", "Mixed1", "KEY-WITH-DASH", "KEY WITH SPACE", "A" * 11, "KEY_1", "KÉY"],
)
def test_create_project_invalid_key(client, key):
    assert client.post("/projects/", json={"name": "Bad key", "key": key}).status_code == 422


def test_create_project_key_boundaries(client, make_project):
    assert client.post("/projects/", json={"name": "Single", "key": "A"}).status_code == 200
    assert client.post("/projects/", json={"name": "Max", "key": "K" * 10}).status_code == 200
    assert client.post("/projects/", json={"name": "Digits", "key": "1234567890"}).status_code == 200


@pytest.mark.parametrize("name", ["", "n" * 101])
def test_create_project_invalid_name(client, name):
    assert client.post("/projects/", json={"name": name, "key": "NAME"}).status_code == 422


@pytest.mark.parametrize("description", ["d" * 1001])
def test_create_project_invalid_description(client, description):
    assert client.post("/projects/", json={"name": "Desc", "key": "DESC", "description": description}).status_code == 422


def test_create_project_boundary_lengths(client):
    r = client.post("/projects/", json={"name": "n" * 100, "key": "BND", "description": "d" * 1000})
    assert r.status_code == 200


@pytest.mark.parametrize("missing", ["name", "key"])
def test_create_project_requires_name_and_key(client, missing):
    payload = {"name": "X", "key": "X"}
    payload.pop(missing)
    assert client.post("/projects/", json=payload).status_code == 422


# ---------------------------------------------------------------------------
# List / read
# ---------------------------------------------------------------------------

def test_list_projects_returns_only_memberships(client, actor, make_project, add_member):
    own = make_project(name="Mine", key="MINE")
    other = make_project(name="Theirs", key="THEIR")
    add_member(own["id"], 2, "MEMBER")
    actor["id"] = 2
    listed = client.get("/projects/").json()
    assert [p["id"] for p in listed] == [own["id"]]
    assert other["id"] not in [p["id"] for p in listed]


def test_list_projects_empty_for_new_user(client):
    assert client.get("/projects/").json() == []


def test_list_projects_hides_archived(client, make_project):
    active = make_project(name="Active", key="ACT")
    archived = make_project(name="Archived", key="ARC")
    client.delete(f"/projects/{archived['id']}")
    listed = client.get("/projects/").json()
    assert [p["id"] for p in listed] == [active["id"]]


def test_list_projects_pagination(client, make_project):
    created = [make_project(name=f"P{i}", key=f"P{i}") for i in range(5)]
    first = client.get("/projects/?limit=2&skip=0").json()
    second = client.get("/projects/?limit=2&skip=2").json()
    third = client.get("/projects/?limit=2&skip=4").json()
    assert len(first) == 2 and len(second) == 2 and len(third) == 1
    assert {p["id"] for p in first + second + third} == {p["id"] for p in created}
    assert client.get("/projects/?skip=10").json() == []


def test_list_projects_pagination_validation(client):
    for query in ["skip=-1", "limit=0", "limit=1001", "skip=abc", "limit=abc"]:
        assert client.get(f"/projects/?{query}").status_code == 422


def test_list_projects_limit_1000_allowed(client):
    assert client.get("/projects/?limit=1000").status_code == 200


def test_get_project_as_member(client, make_project):
    project = make_project()
    r = client.get(f"/projects/{project['id']}")
    assert r.status_code == 200
    assert r.json()["id"] == project["id"]


def test_get_project_as_added_member(client, actor, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "VIEWER")
    actor["id"] = 2
    r = client.get(f"/projects/{project['id']}")
    assert r.status_code == 200


def test_get_project_as_non_member_403(client, actor, make_project):
    project = make_project()
    actor["id"] = 99
    r = client.get(f"/projects/{project['id']}")
    assert r.status_code == 403
    assert r.json()["detail"] == "Not a member of this project"


def test_get_missing_project_404(client):
    r = client.get("/projects/9999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


def test_get_project_invalid_id_422(client):
    assert client.get("/projects/abc").status_code == 422


def test_archived_project_still_readable_by_member(client, make_project):
    project = make_project()
    client.delete(f"/projects/{project['id']}")
    r = client.get(f"/projects/{project['id']}")
    assert r.status_code == 200
    assert r.json()["is_archived"] is True


# ---------------------------------------------------------------------------
# Update / archive
# ---------------------------------------------------------------------------

def test_owner_admin_can_update_project(client, make_project):
    project = make_project(name="Old", key="OLD", description="Old desc")
    r = client.put(
        f"/projects/{project['id']}",
        json={"name": "New", "key": "NEW", "description": "New desc"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "New"
    assert body["key"] == "NEW"
    assert body["description"] == "New desc"


def test_update_project_same_key_allowed(client, make_project):
    project = make_project(key="SAME")
    r = client.put(f"/projects/{project['id']}", json={"key": "SAME", "name": "Renamed"})
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed"


def test_update_project_duplicate_key_400(client, make_project):
    first = make_project(name="First", key="FIRST")
    make_project(name="Second", key="SECOND")
    r = client.put(f"/projects/{first['id']}", json={"key": "SECOND"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Project key already exists"


def test_update_project_archive_and_unarchive_via_put(client, make_project):
    project = make_project()
    archived = client.put(f"/projects/{project['id']}", json={"is_archived": True})
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert client.get("/projects/").json() == []
    restored = client.put(f"/projects/{project['id']}", json={"is_archived": False})
    assert restored.json()["is_archived"] is False
    assert len(client.get("/projects/").json()) == 1


@pytest.mark.parametrize("role", ["MANAGER", "MEMBER", "VIEWER"])
def test_update_project_role_matrix(client, actor, make_project, add_member, role):
    project = make_project()
    add_member(project["id"], 2, role)
    actor["id"] = 2
    r = client.put(f"/projects/{project['id']}", json={"name": "Attempt"})
    if role == "MANAGER":
        assert r.status_code == 200
        assert r.json()["name"] == "Attempt"
    else:
        assert r.status_code == 403
        assert r.json()["detail"] == "Insufficient role"


def test_update_project_non_member_403(client, actor, make_project):
    project = make_project()
    actor["id"] = 50
    r = client.put(f"/projects/{project['id']}", json={"name": "Nope"})
    assert r.status_code == 403


def test_update_missing_project_404(client):
    r = client.put("/projects/9999", json={"name": "Ghost"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


@pytest.mark.parametrize(
    "payload",
    [{"name": ""}, {"name": "n" * 101}, {"key": "lower"}, {"key": "A" * 11}, {"description": "d" * 1001}],
)
def test_update_project_validation(client, make_project, payload):
    project = make_project()
    assert client.put(f"/projects/{project['id']}", json=payload).status_code == 422


def test_update_project_empty_payload_noop(client, make_project):
    project = make_project(name="Same")
    r = client.put(f"/projects/{project['id']}", json={})
    assert r.status_code == 200
    assert r.json()["name"] == "Same"


def test_delete_project_soft_deletes(client, make_project):
    project = make_project()
    r = client.delete(f"/projects/{project['id']}")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get(f"/projects/{project['id']}").json()["is_archived"] is True
    assert client.delete(f"/projects/{project['id']}").status_code == 204


@pytest.mark.parametrize("role", ["MEMBER", "VIEWER"])
def test_delete_project_requires_manager(client, actor, make_project, add_member, role):
    project = make_project()
    add_member(project["id"], 2, role)
    actor["id"] = 2
    r = client.delete(f"/projects/{project['id']}")
    assert r.status_code == 403
    assert r.json()["detail"] == "Insufficient role"


def test_delete_project_as_manager_allowed(client, actor, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "MANAGER")
    actor["id"] = 2
    assert client.delete(f"/projects/{project['id']}").status_code == 204


def test_delete_missing_project_404(client):
    r = client.delete("/projects/9999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", ROLES)
def test_add_member_each_role(client, make_project, add_member, role):
    project = make_project()
    member = add_member(project["id"], 20, role)
    assert member["project_id"] == project["id"]
    assert member["user_id"] == 20
    assert member["role"] == role
    assert member["joined_at"]


@pytest.mark.parametrize("role", ["OWNER", "admin", "Guest", "", "SUPERADMIN"])
def test_add_member_invalid_role(client, make_project, role):
    project = make_project()
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 2, "role": role})
    assert r.status_code == 422


@pytest.mark.parametrize("user_id", [0, -1, "abc"])
def test_add_member_invalid_user_id(client, make_project, user_id):
    project = make_project()
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": user_id, "role": "MEMBER"})
    assert r.status_code == 422


def test_add_member_default_role_is_member(client, make_project):
    project = make_project()
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 8})
    assert r.status_code == 200
    assert r.json()["role"] == "MEMBER"


def test_add_member_duplicate_400(client, make_project, add_member):
    project = make_project()
    add_member(project["id"], 21, "MEMBER")
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 21, "role": "VIEWER"})
    assert r.status_code == 400
    assert r.json()["detail"] == "User already a member"


def test_add_creator_again_400(client, actor, make_project):
    project = make_project()
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": actor["id"], "role": "VIEWER"})
    assert r.status_code == 400


def test_add_member_accepts_arbitrary_user_id(client, make_project):
    # No cross-service user lookup: any positive integer id is accepted.
    project = make_project()
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 999999, "role": "MEMBER"})
    assert r.status_code == 200


@pytest.mark.parametrize("role", ["MEMBER", "VIEWER"])
def test_add_member_requires_manager(client, actor, make_project, add_member, role):
    project = make_project()
    add_member(project["id"], 2, role)
    actor["id"] = 2
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 3, "role": "MEMBER"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Insufficient role"


def test_added_manager_can_add_members(client, actor, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "MANAGER")
    actor["id"] = 2
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 3, "role": "MEMBER"})
    assert r.status_code == 200


def test_add_member_non_member_403(client, actor, make_project):
    project = make_project()
    actor["id"] = 42
    r = client.post(f"/projects/{project['id']}/members", json={"user_id": 42, "role": "ADMIN"})
    assert r.status_code == 403


def test_add_member_missing_project_404(client):
    r = client.post("/projects/9999/members", json={"user_id": 2, "role": "MEMBER"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


def test_list_members_includes_all_added(client, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "MANAGER")
    add_member(project["id"], 3, "VIEWER")
    r = client.get(f"/projects/{project['id']}/members")
    assert r.status_code == 200
    assert len(r.json()) == 3
    assert {m["user_id"] for m in r.json()} == {1, 2, 3}


def test_list_members_as_member_allowed(client, actor, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "VIEWER")
    actor["id"] = 2
    r = client.get(f"/projects/{project['id']}/members")
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_list_members_as_non_member_403(client, actor, make_project):
    project = make_project()
    actor["id"] = 77
    r = client.get(f"/projects/{project['id']}/members")
    assert r.status_code == 403
    assert r.json()["detail"] == "Not a member of this project"


def test_list_members_missing_project_404(client):
    assert client.get("/projects/9999/members").status_code == 404


def test_openapi_lists_project_and_sprint_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for expected in [
        "/projects/",
        "/projects/{project_id}",
        "/projects/{project_id}/members",
        "/sprints/",
        "/sprints/{sprint_id}",
    ]:
        assert expected in paths, expected
