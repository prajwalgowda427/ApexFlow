"""Membership and sprint-delete tests for project-service."""


def test_memberships_me_lists_only_callers_projects(client, make_project, add_member, actor):
    first = make_project(name="First", key="FIRST")
    second = make_project(name="Second", key="SECOND")
    add_member(first["id"], 2, "MEMBER")
    add_member(second["id"], 3, "MEMBER")
    assert sorted(client.get("/projects/memberships/me").json()) == sorted([first["id"], second["id"]])
    actor["id"] = 2
    assert client.get("/projects/memberships/me").json() == [first["id"]]
    actor["id"] = 99
    assert client.get("/projects/memberships/me").json() == []


def test_non_member_cannot_read_or_list_project(client, make_project, actor):
    project = make_project()
    actor["id"] = 2
    assert client.get(f"/projects/{project['id']}").status_code == 403
    assert client.get("/projects/").json() == []
    assert client.get(f"/projects/{project['id']}/members").status_code == 403


def test_non_member_cannot_update_or_delete_project(client, make_project, actor):
    project = make_project()
    actor["id"] = 2
    assert client.put(f"/projects/{project['id']}", json={"name": "Hijacked"}).status_code == 403
    assert client.delete(f"/projects/{project['id']}").status_code == 403


def test_member_cannot_manage_project(client, make_project, add_member, actor):
    project = make_project()
    add_member(project["id"], 2, "MEMBER")
    actor["id"] = 2
    assert client.get(f"/projects/{project['id']}").status_code == 200
    assert client.put(f"/projects/{project['id']}", json={"name": "No"}).status_code == 403
    assert client.delete(f"/projects/{project['id']}").status_code == 403
    assert client.post(f"/projects/{project['id']}/members", json={"user_id": 3}).status_code == 403


def test_non_member_cannot_list_or_manage_sprints(client, make_project, actor):
    project = make_project()
    created = client.post("/sprints/", json={"project_id": project["id"], "name": "Sprint 1"})
    assert created.status_code == 200
    sprint_id = created.json()["id"]
    actor["id"] = 2
    assert client.get(f"/sprints/?project_id={project['id']}").status_code == 403
    assert client.put(f"/sprints/{sprint_id}", json={"name": "Hijack"}).status_code == 403
    assert client.delete(f"/sprints/{sprint_id}").status_code == 403


def test_sprint_delete_manager_and_missing(client, make_project, add_member, actor):
    project = make_project()
    created = client.post("/sprints/", json={"project_id": project["id"], "name": "Sprint Del"}).json()
    add_member(project["id"], 2, "MEMBER")
    add_member(project["id"], 3, "MANAGER")
    actor["id"] = 2
    assert client.delete(f"/sprints/{created['id']}").status_code == 403
    actor["id"] = 3
    assert client.delete(f"/sprints/{created['id']}").status_code == 204
    assert client.delete(f"/sprints/{created['id']}").status_code == 404
    assert client.get(f"/sprints/?project_id={project['id']}").json() == []


def test_memberships_route_requires_auth(raw_client):
    assert raw_client.get("/projects/memberships/me").status_code == 401


def test_sprint_delete_requires_auth(raw_client):
    assert raw_client.delete("/sprints/1").status_code == 401
