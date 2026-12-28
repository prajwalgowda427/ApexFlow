"""Sprint routes: creation, listing, updates and role checks."""

import pytest


def _create_sprint(client, project_id, **overrides):
    payload = {
        "name": "Sprint 1",
        "goal": "Ship the release",
        "project_id": project_id,
    }
    payload.update(overrides)
    return client.post("/sprints/", json=payload)


def test_create_sprint_defaults(client, make_project):
    project = make_project()
    r = _create_sprint(client, project["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["id"] >= 1
    assert body["name"] == "Sprint 1"
    assert body["goal"] == "Ship the release"
    assert body["project_id"] == project["id"]
    assert body["status"] == "PLANNING"
    assert body["start_date"] is None
    assert body["end_date"] is None
    assert body["created_at"]


@pytest.mark.parametrize("status", ["PLANNING", "ACTIVE", "CLOSED"])
def test_create_sprint_each_status(client, make_project, status):
    project = make_project()
    r = _create_sprint(client, project["id"], status=status)
    assert r.status_code == 200
    assert r.json()["status"] == status


def test_create_sprint_with_dates(client, make_project):
    project = make_project()
    r = _create_sprint(
        client,
        project["id"],
        start_date="2026-12-01T09:00:00Z",
        end_date="2026-12-14T17:00:00Z",
    )
    assert r.status_code == 200
    assert r.json()["start_date"].startswith("2026-12-01")
    assert r.json()["end_date"].startswith("2026-12-14")


@pytest.mark.parametrize(
    "payload",
    [
        {"name": ""},
        {"name": "n" * 101},
        {"goal": "g" * 2001},
        {"status": "OPEN"},
        {"status": "planning"},
        {"project_id": 0},
        {"project_id": -1},
        {"start_date": "not-a-date"},
    ],
)
def test_create_sprint_validation(client, make_project, payload):
    project = make_project()
    data = {"name": "Sprint", "project_id": project["id"]}
    data.update(payload)
    assert client.post("/sprints/", json=data).status_code == 422


def test_create_sprint_requires_name_and_project(client):
    assert client.post("/sprints/", json={"project_id": 1}).status_code == 422
    assert client.post("/sprints/", json={"name": "No project"}).status_code == 422


def test_create_sprint_missing_project_404(client):
    r = _create_sprint(client, 9999)
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


@pytest.mark.parametrize("role", ["MEMBER", "VIEWER"])
def test_create_sprint_requires_manager(client, actor, make_project, add_member, role):
    project = make_project()
    add_member(project["id"], 2, role)
    actor["id"] = 2
    r = _create_sprint(client, project["id"])
    assert r.status_code == 403
    assert r.json()["detail"] == "Insufficient role"


def test_create_sprint_allowed_for_manager_and_admin(client, actor, make_project, add_member):
    project = make_project()
    add_member(project["id"], 2, "MANAGER")
    actor["id"] = 2
    assert _create_sprint(client, project["id"], name="By manager").status_code == 200
    add_member(project["id"], 3, "ADMIN")
    actor["id"] = 3
    assert _create_sprint(client, project["id"], name="By admin").status_code == 200


def test_create_sprint_non_member_403(client, actor, make_project):
    project = make_project()
    actor["id"] = 31
    assert _create_sprint(client, project["id"]).status_code == 403


def test_list_sprints_returns_only_project_sprints(client, make_project):
    first = make_project(name="First", key="FIRST")
    second = make_project(name="Second", key="SECOND")
    _create_sprint(client, first["id"], name="F1")
    _create_sprint(client, first["id"], name="F2")
    _create_sprint(client, second["id"], name="S1")
    r = client.get(f"/sprints/?project_id={first['id']}")
    assert r.status_code == 200
    assert {s["name"] for s in r.json()} == {"F1", "F2"}


def test_list_sprints_requires_project_id(client):
    assert client.get("/sprints/").status_code == 422


def test_list_sprints_invalid_project_id(client):
    assert client.get("/sprints/?project_id=abc").status_code == 422


def test_list_sprints_missing_project_404(client):
    r = client.get("/sprints/?project_id=9999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


def test_list_sprints_as_member_allowed(client, actor, make_project, add_member):
    project = make_project()
    _create_sprint(client, project["id"])
    add_member(project["id"], 2, "VIEWER")
    actor["id"] = 2
    r = client.get(f"/sprints/?project_id={project['id']}")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_list_sprints_as_non_member_403(client, actor, make_project):
    project = make_project()
    _create_sprint(client, project["id"])
    actor["id"] = 44
    r = client.get(f"/sprints/?project_id={project['id']}")
    assert r.status_code == 403
    assert r.json()["detail"] == "Not a member of this project"


def test_list_sprints_pagination(client, make_project):
    project = make_project()
    for i in range(5):
        _create_sprint(client, project["id"], name=f"S{i}")
    page = client.get(f"/sprints/?project_id={project['id']}&skip=1&limit=2").json()
    assert len(page) == 2
    assert client.get(f"/sprints/?project_id={project['id']}&skip=10").json() == []


@pytest.mark.parametrize("query", ["skip=-1", "limit=0", "limit=1001"])
def test_list_sprints_pagination_validation(client, make_project, query):
    project = make_project()
    assert client.get(f"/sprints/?project_id={project['id']}&{query}").status_code == 422


def test_update_sprint_fields(client, make_project):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    r = client.put(
        f"/sprints/{sprint['id']}",
        json={
            "name": "Renamed Sprint",
            "goal": "Updated goal",
            "status": "ACTIVE",
            "start_date": "2026-12-02T09:00:00Z",
            "end_date": "2026-12-15T17:00:00Z",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Renamed Sprint"
    assert body["goal"] == "Updated goal"
    assert body["status"] == "ACTIVE"
    assert body["start_date"].startswith("2026-12-02")


def test_update_sprint_partial_and_empty(client, make_project):
    project = make_project()
    sprint = _create_sprint(client, project["id"], name="Keep").json()
    assert client.put(f"/sprints/{sprint['id']}", json={}).json()["name"] == "Keep"
    r = client.put(f"/sprints/{sprint['id']}", json={"status": "CLOSED"})
    assert r.json()["status"] == "CLOSED"
    assert r.json()["name"] == "Keep"


@pytest.mark.parametrize(
    "payload",
    [
        {"name": ""},
        {"name": "n" * 101},
        {"goal": "g" * 2001},
        {"status": "DONE"},
        {"start_date": "nope"},
    ],
)
def test_update_sprint_validation(client, make_project, payload):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    assert client.put(f"/sprints/{sprint['id']}", json=payload).status_code == 422


def test_update_missing_sprint_404(client):
    r = client.put("/sprints/9999", json={"name": "Ghost"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Sprint not found"


@pytest.mark.parametrize("role", ["MEMBER", "VIEWER"])
def test_update_sprint_requires_manager(client, actor, make_project, add_member, role):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    add_member(project["id"], 2, role)
    actor["id"] = 2
    r = client.put(f"/sprints/{sprint['id']}", json={"name": "Attempt"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Insufficient role"


def test_update_sprint_non_member_403(client, actor, make_project):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    actor["id"] = 66
    assert client.put(f"/sprints/{sprint['id']}", json={"name": "Nope"}).status_code == 403


def test_update_sprint_manager_allowed(client, actor, make_project, add_member):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    add_member(project["id"], 2, "MANAGER")
    actor["id"] = 2
    r = client.put(f"/sprints/{sprint['id']}", json={"name": "Manager update"})
    assert r.status_code == 200
    assert r.json()["name"] == "Manager update"


def test_sprint_cannot_move_between_projects_via_update(client, make_project):
    project = make_project()
    sprint = _create_sprint(client, project["id"]).json()
    r = client.put(f"/sprints/{sprint['id']}", json={"project_id": 999})
    assert r.status_code == 200
    assert r.json()["project_id"] == project["id"]
