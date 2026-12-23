"""
Complete Project & Sprint Tests - Every field, button, edge case
Time: O(1) per test | Space: O(1) per test
"""
import pytest
from fastapi.testclient import TestClient


class TestProjectCreation:
    @pytest.mark.parametrize("name,key,desc", [
        ("Website Redesign", "WEB", "Redesign site"),
        ("Mobile App", "MOB", "Build apps"),
        ("API Migration", "API", "Migrate v2"),
        ("Security Audit", "SEC", "Q4 review"),
        ("A", "A", None),
    ])
    def test_valid(self, client, name, key, desc):
        r = client.post("/projects/", json={"name": name, "key": key, "description": desc})
        assert r.status_code == 200
        assert r.json()["key"] == key

    @pytest.mark.parametrize("name,key,desc", [
        ("", "KEY", "D"), ("Test", "", "D"), ("Test", "invalid key", "D"),
        ("Test", "key!", "D"), ("Test", "key_with_special!", "D"),
    ])
    def test_invalid(self, client, name, key, desc):
        r = client.post("/projects/", json={"name": name, "key": key, "description": desc})
        assert r.status_code == 422

    def test_duplicate_key(self, client):
        client.post("/projects/", json={"name": "P1", "key": "DUP", "description": "D"})
        r = client.post("/projects/", json={"name": "P2", "key": "DUP", "description": "D"})
        assert r.status_code == 400


class TestProjectList:
    def test_pagination(self, client):
        for i in range(25):
            client.post("/projects/", json={"name": f"P{i}", "key": f"P{i:02d}", "description": "D"})
        r1 = client.get("/projects/?limit=10&skip=0")
        r2 = client.get("/projects/?limit=10&skip=10")
        r3 = client.get("/projects/?limit=10&skip=20")
        assert len(r1.json()) == 10
        assert len(r2.json()) == 10
        assert len(r3.json()) == 5

    def test_get(self, client):
        client.post("/projects/", json={"name": "Get", "key": "GET", "description": "D"})
        r = client.get("/projects/1")
        assert r.status_code == 200

    def test_get_nonexistent(self, client):
        r = client.get("/projects/99999")
        assert r.status_code == 404


class TestProjectUpdate:
    @pytest.mark.parametrize("field,value", [
        ("name", "New Name"), ("key", "NEWKEY"),
        ("description", "New Desc"), ("is_archived", True), ("is_archived", False),
    ])
    def test_update(self, client, field, value):
        client.post("/projects/", json={"name": "Old", "key": "OLD", "description": "D"})
        r = client.put("/projects/1", json={field: value})
        assert r.status_code == 200
        assert r.json()[field] == value

    def test_update_nonexistent(self, client):
        r = client.put("/projects/99999", json={"name": "Hack"})
        assert r.status_code == 404


class TestProjectArchive:
    def test_archive(self, client):
        client.post("/projects/", json={"name": "Arc", "key": "ARC", "description": "D"})
        r = client.delete("/projects/1")
        assert r.status_code == 204
        r = client.get("/projects/")
        assert len(r.json()) == 0


class TestMembers:
    @pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "MEMBER", "VIEWER"])
    def test_add_member_role(self, client, role):
        client.post("/projects/", json={"name": "M", "key": "MEM", "description": "D"})
        r = client.post("/projects/1/members", json={"user_id": 2, "role": role})
        assert r.status_code == 200
        assert r.json()["role"] == role

    def test_duplicate_member(self, client):
        client.post("/projects/", json={"name": "M", "key": "MEM", "description": "D"})
        client.post("/projects/1/members", json={"user_id": 2, "role": "MEMBER"})
        r = client.post("/projects/1/members", json={"user_id": 2, "role": "ADMIN"})
        assert r.status_code == 400

    def test_list_members(self, client):
        client.post("/projects/", json={"name": "M", "key": "MEM", "description": "D"})
        for i in range(1, 11):
            client.post("/projects/1/members", json={"user_id": i, "role": "MEMBER"})
        r = client.get("/projects/1/members")
        assert r.status_code == 200
        assert len(r.json()) == 10


class TestSprints:
    @pytest.mark.parametrize("status", ["PLANNING", "ACTIVE", "CLOSED"])
    def test_create_status(self, client, status):
        client.post("/projects/", json={"name": "S", "key": "SPR", "description": "D"})
        r = client.post("/sprints/", json={"name": f"Sprint {status}", "project_id": 1, "status": status})
        assert r.status_code == 200
        assert r.json()["status"] == status

    def test_create_with_dates(self, client):
        client.post("/projects/", json={"name": "S", "key": "SPR", "description": "D"})
        r = client.post("/sprints/", json={"name": "Sprint Dates", "project_id": 1, "start_date": "2024-01-01T00:00:00Z", "end_date": "2024-01-14T23:59:59Z", "status": "PLANNING"})
        assert r.status_code == 200

    def test_list(self, client):
        client.post("/projects/", json={"name": "S", "key": "SPR", "description": "D"})
        for i in range(5):
            client.post("/sprints/", json={"name": f"Sprint {i}", "project_id": 1, "status": "PLANNING"})
        r = client.get("/sprints/?project_id=1")
        assert r.status_code == 200
        assert len(r.json()) == 5

    def test_update(self, client):
        client.post("/projects/", json={"name": "S", "key": "SPR", "description": "D"})
        client.post("/sprints/", json={"name": "Old", "project_id": 1, "status": "PLANNING"})
        r = client.put("/sprints/1", json={"name": "New", "status": "ACTIVE"})
        assert r.status_code == 200
        assert r.json()["name"] == "New"

    def test_orphan_project(self, client):
        r = client.post("/sprints/", json={"name": "Orphan", "project_id": 99999, "status": "PLANNING"})
        assert r.status_code == 404


class TestHealth:
    def test_health_project(self, client):
        r = client.get("/health")
        assert r.status_code == 200