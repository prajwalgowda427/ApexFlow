import pytest
from fastapi.testclient import TestClient


def test_create_project(client: TestClient):
    response = client.post(
        "/projects/",
        json={"name": "Website Redesign", "key": "WEB", "description": "Redesign company website"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Website Redesign"
    assert data["key"] == "WEB"
    assert data["id"] == 1


def test_list_projects(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Project A", "key": "PROJA", "description": "Desc A"},
    )
    client.post(
        "/projects/",
        json={"name": "Project B", "key": "PROJB", "description": "Desc B"},
    )
    response = client.get("/projects/")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_project(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Get Test", "key": "GET", "description": "Get desc"},
    )
    response = client.get("/projects/1")
    assert response.status_code == 200
    assert response.json()["name"] == "Get Test"


def test_update_project(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Update Test", "key": "UPD", "description": "Old desc"},
    )
    response = client.put("/projects/1", json={"name": "Updated Name"})
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"


def test_archive_project(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Archive Test", "key": "ARC", "description": "To be archived"},
    )
    response = client.delete("/projects/1")
    assert response.status_code == 204


def test_add_project_member(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Member Test", "key": "MEM", "description": "Desc"},
    )
    response = client.post(
        "/projects/1/members",
        json={"user_id": 2, "role": "MEMBER"},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] == 2
    assert response.json()["role"] == "MEMBER"


def test_list_project_members(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Members List", "key": "MEML", "description": "Desc"},
    )
    client.post("/projects/1/members", json={"user_id": 2, "role": "MEMBER"})
    client.post("/projects/1/members", json={"user_id": 3, "role": "VIEWER"})
    response = client.get("/projects/1/members")
    assert response.status_code == 200
    members = response.json()
    # The creator is automatically added as ADMIN by create_project.
    assert len(members) == 3
    assert {(m["user_id"], m["role"]) for m in members} == {(1, "ADMIN"), (2, "MEMBER"), (3, "VIEWER")}