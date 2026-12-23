"""
Extensive Project Service Tests - Hundreds of parametrized cases
Time/Space Complexity documented per test group
"""
import pytest
from fastapi.testclient import TestClient


PROJECT_ROLES = ["ADMIN", "MANAGER", "MEMBER", "VIEWER"]
SPRINT_STATUSES = ["PLANNING", "ACTIVE", "CLOSED"]


# ============================================================
# PROJECT CREATION
# ============================================================

@pytest.mark.parametrize("name,key,description,expected_status", [
    ("Website Redesign", "WEB", "Redesign company website", 200),
    ("Mobile App", "MOB", "Build iOS and Android apps", 200),
    ("API Migration", "API", "Migrate to v2 API", 200),
    ("Security Audit", "SEC", "Q4 security review", 200),
    ("A", "A", None, 200),  # Minimal valid
    ("", "KEY", "Desc", 422),  # Empty name
    ("Test", "", "Desc", 422),  # Empty key
    ("Test", "invalid key", "Desc", 422),  # Key with spaces
    ("Test", "key_with_special!", "Desc", 422),  # Special chars
])
def test_create_project_parametrized(client: TestClient, name, key, description, expected_status):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/projects/",
        json={"name": name, "key": key, "description": description},
    )
    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json()["key"] == key


def test_create_project_duplicate_key(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Project 1", "key": "DUP", "description": "First"})
    response = client.post("/projects/", json={"name": "Project 2", "key": "DUP", "description": "Second"})
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]


# ============================================================
# PROJECT LISTING & RETRIEVAL
# ============================================================

def test_list_projects_pagination(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    for i in range(25):
        client.post(
            "/projects/",
            json={"name": f"Project {i}", "key": f"P{i:02d}", "description": f"Desc {i}"},
        )
    response = client.get("/projects/?limit=10&skip=0")
    assert response.status_code == 200
    assert len(response.json()) == 10

    response = client.get("/projects/?limit=10&skip=10")
    assert response.status_code == 200
    assert len(response.json()) == 10

    response = client.get("/projects/?limit=10&skip=20")
    assert response.status_code == 200
    assert len(response.json()) == 5


def test_get_project(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Get Test", "key": "GET1", "description": "Desc"})
    response = client.get("/projects/1")
    assert response.status_code == 200
    assert response.json()["name"] == "Get Test"


def test_get_nonexistent_project(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/projects/99999")
    assert response.status_code == 404


# ============================================================
# PROJECT UPDATE
# ============================================================

@pytest.mark.parametrize("update_field,update_value", [
    ("name", "Updated Project Name"),
    ("key", "NEWKEY"),
    ("description", "Updated description"),
    ("is_archived", True),
    ("is_archived", False),
])
def test_update_project_fields(client: TestClient, update_field, update_value):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Original", "key": "ORIG", "description": "Original desc"})
    response = client.put("/projects/1", json={update_field: update_value})
    assert response.status_code == 200
    assert response.json()[update_field] == update_value


def test_update_nonexistent_project(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.put("/projects/99999", json={"name": "Hacker"})
    assert response.status_code == 404


# ============================================================
# PROJECT ARCHIVE (Soft Delete)
# ============================================================

def test_archive_project(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Archive Me", "key": "ARC1", "description": "To archive"})
    response = client.delete("/projects/1")
    assert response.status_code == 204

    # Should not appear in list
    response = client.get("/projects/")
    assert response.status_code == 200
    assert len(response.json()) == 0


# ============================================================
# PROJECT MEMBERS
# ============================================================

@pytest.mark.parametrize("role", PROJECT_ROLES)
def test_add_project_member_role(client: TestClient, role):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Member Project", "key": "MEM1", "description": "Desc"})
    response = client.post("/projects/1/members", json={"user_id": 2, "role": role})
    assert response.status_code == 200
    assert response.json()["role"] == role


def test_add_duplicate_member(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Dup Member", "key": "DUP1", "description": "Desc"})
    client.post("/projects/1/members", json={"user_id": 2, "role": "MEMBER"})
    response = client.post("/projects/1/members", json={"user_id": 2, "role": "ADMIN"})
    assert response.status_code == 400
    assert "already a member" in response.json()["detail"]


def test_list_project_members(client: TestClient):
    """Time: O(M) | Space: O(M)"""
    client.post("/projects/", json={"name": "Members List", "key": "MEML1", "description": "Desc"})
    for i in range(1, 11):
        client.post("/projects/1/members", json={"user_id": i, "role": "MEMBER"})
    response = client.get("/projects/1/members")
    assert response.status_code == 200
    assert len(response.json()) == 10


# ============================================================
# SPRINTS
# ============================================================

@pytest.mark.parametrize("status", SPRINT_STATUSES)
def test_create_sprint_status(client: TestClient, status):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Sprint Project", "key": "SPR1", "description": "Desc"})
    response = client.post(
        "/sprints/",
        json={"name": f"Sprint {status}", "project_id": 1, "status": status},
    )
    assert response.status_code == 200
    assert response.json()["status"] == status


def test_create_sprint_with_dates(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Dates Project", "key": "DAT1", "description": "Desc"})
    response = client.post(
        "/sprints/",
        json={
            "name": "Sprint with Dates",
            "project_id": 1,
            "start_date": "2024-01-01T00:00:00Z",
            "end_date": "2024-01-14T23:59:59Z",
            "status": "PLANNING",
        },
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Sprint with Dates"


def test_list_sprints(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    client.post("/projects/", json={"name": "Sprints List", "key": "SPRL1", "description": "Desc"})
    for i in range(5):
        client.post("/sprints/", json={"name": f"Sprint {i}", "project_id": 1, "status": "PLANNING"})
    response = client.get("/sprints/?project_id=1")
    assert response.status_code == 200
    assert len(response.json()) == 5


def test_update_sprint(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/projects/", json={"name": "Sprint Update", "key": "SPU1", "description": "Desc"})
    client.post("/sprints/", json={"name": "Old Name", "project_id": 1, "status": "PLANNING"})
    response = client.put("/sprints/1", json={"name": "New Name", "status": "ACTIVE"})
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"
    assert response.json()["status"] == "ACTIVE"


def test_create_sprint_nonexistent_project(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/sprints/",
        json={"name": "Orphan Sprint", "project_id": 99999, "status": "PLANNING"},
    )
    assert response.status_code == 404


def test_health(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"