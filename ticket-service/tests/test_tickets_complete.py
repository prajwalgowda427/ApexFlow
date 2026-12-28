"""
Complete Ticket Tests - Every field, button, edge case
Time: O(1) per test | Space: O(1) per test
"""
import pytest
from fastapi.testclient import TestClient


class TestTicketCreation:
    """Every ticket field tested"""

    @pytest.mark.parametrize("ttype", ["IT", "DEV", "BUG"])
    def test_all_types(self, client, ttype):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": ttype, "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        assert r.status_code == 200

    @pytest.mark.parametrize("status", ["TODO", "IN_PROGRESS", "IN_REVIEW", "TESTING", "DONE", "BLOCKED", "CANCELLED"])
    def test_all_statuses(self, client, status):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": status, "priority": "MEDIUM", "project_id": 1})
        assert r.status_code == 200

    @pytest.mark.parametrize("priority", ["LOW", "MEDIUM", "HIGH", "CRITICAL", "BLOCKER"])
    def test_all_priorities(self, client, priority):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": priority, "project_id": 1})
        assert r.status_code == 200

    @pytest.mark.parametrize("severity", [None, "Trivial", "Minor", "Major", "Critical", "Blocker"])
    def test_all_severities(self, client, severity):
        p = {"title": "T", "ticket_type": "BUG", "status": "TODO", "priority": "HIGH", "project_id": 1}
        if severity: p["severity"] = severity
        r = client.post("/tickets/", json=p)
        assert r.status_code == 200

    @pytest.mark.parametrize("points", [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 100])
    def test_story_points_valid(self, client, points):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1, "story_points": points})
        assert r.status_code == 200

    @pytest.mark.parametrize("points", [-1, 101, 1000])
    def test_story_points_invalid(self, client, points):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1, "story_points": points})
        assert r.status_code == 422

    @pytest.mark.parametrize("field", ["title", "project_id"])
    def test_missing_required(self, client, field):
        p = {"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1}
        del p[field]
        r = client.post("/tickets/", json=p)
        assert r.status_code == 422

    @pytest.mark.parametrize("ttype,status,priority", [
        ("INVALID", "TODO", "MEDIUM"), ("DEV", "INVALID", "MEDIUM"), ("DEV", "TODO", "INVALID"),
    ])
    def test_invalid_enum(self, client, ttype, status, priority):
        r = client.post("/tickets/", json={"title": "T", "ticket_type": ttype, "status": status, "priority": priority, "project_id": 1})
        assert r.status_code == 422


class TestTicketStatus:
    """Status transitions and closed_at"""

    transitions = [("TODO", "IN_PROGRESS"), ("IN_PROGRESS", "IN_REVIEW"),
                   ("IN_REVIEW", "TESTING"), ("TESTING", "DONE"),
                   ("TODO", "BLOCKED"), ("BLOCKED", "TODO"), ("DONE", "TODO")]

    @pytest.mark.parametrize("old,new", transitions)
    def test_transition(self, client, old, new):
        client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": old, "priority": "MEDIUM", "project_id": 1})
        r = client.put("/tickets/1", json={"status": new})
        assert r.status_code == 200
        assert r.json()["status"] == new

    def test_done_sets_closed_at(self, client):
        client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        r = client.put("/tickets/1", json={"status": "DONE"})
        assert r.status_code == 200
        assert r.json()["closed_at"] is not None

    def test_reopen_clears_closed_at(self, client):
        client.post("/tickets/", json={"title": "T", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        client.put("/tickets/1", json={"status": "DONE"})
        r = client.put("/tickets/1", json={"status": "TODO"})
        assert r.status_code == 200
        assert r.json()["closed_at"] is None


class TestTicketCRUD:
    """Get, update, delete"""

    def test_get(self, client):
        client.post("/tickets/", json={"title": "Get", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        r = client.get("/tickets/1")
        assert r.status_code == 200

    def test_get_nonexistent(self, client):
        r = client.get("/tickets/99999")
        assert r.status_code == 404

    def test_update(self, client):
        client.post("/tickets/", json={"title": "Old", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        r = client.put("/tickets/1", json={"title": "New", "priority": "HIGH"})
        assert r.status_code == 200
        assert r.json()["title"] == "New"

    def test_update_nonexistent(self, client):
        r = client.put("/tickets/99999", json={"status": "DONE"})
        assert r.status_code == 404

    def test_delete(self, client):
        client.post("/tickets/", json={"title": "Del", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        r = client.delete("/tickets/1")
        assert r.status_code == 204
        r = client.get("/tickets/1")
        assert r.status_code == 404

    def test_delete_nonexistent(self, client):
        r = client.delete("/tickets/99999")
        assert r.status_code == 404


class TestFilters:
    """Filter combinations"""

    @pytest.mark.parametrize("field,value", [
        ("status", "TODO"), ("status", "IN_PROGRESS"), ("status", "DONE"),
        ("ticket_type", "IT"), ("ticket_type", "DEV"), ("ticket_type", "BUG"),
        ("priority", "LOW"), ("priority", "HIGH"), ("priority", "CRITICAL"),
    ])
    def test_filter(self, client, field, value):
        payload = {"title": f"F {value}", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1}
        payload[field] = value
        created = client.post("/tickets/", json=payload)
        assert created.status_code == 200, created.text
        r = client.get(f"/tickets/?{field}={value}")
        assert r.status_code == 200
        assert [t["id"] for t in r.json()] == [created.json()["id"]]

    def test_pagination(self, client):
        for i in range(25):
            client.post("/tickets/", json={"title": f"P{i}", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1})
        r1 = client.get("/tickets/?limit=10&skip=0")
        r2 = client.get("/tickets/?limit=10&skip=10")
        r3 = client.get("/tickets/?limit=10&skip=20")
        assert len(r1.json()) == 10
        assert len(r2.json()) == 10
        assert len(r3.json()) == 5


class TestComments:
    """Comment CRUD"""

    contents = ["Simple", "@mention user", "Code: `x=1`", "A" * 2000, "Multi\nline", "!@#$%^&*()", "😀🎉"]

    @pytest.mark.parametrize("content", contents)
    def test_add_comment(self, client, content):
        client.post("/tickets/", json={"title": "C", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        r = client.post("/tickets/1/comments", json={"content": content})
        assert r.status_code == 200
        assert r.json()["content"] == content

    def test_empty_comment(self, client):
        client.post("/tickets/", json={"title": "C", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        r = client.post("/tickets/1/comments", json={"content": ""})
        assert r.status_code == 422

    def test_list_comments(self, client):
        client.post("/tickets/", json={"title": "C", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        for i in range(10):
            client.post("/tickets/1/comments", json={"content": f"C{i}"})
        r = client.get("/tickets/1/comments")
        assert r.status_code == 200
        assert len(r.json()) == 10

    def test_update_comment(self, client):
        client.post("/tickets/", json={"title": "C", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        client.post("/tickets/1/comments", json={"content": "Orig"})
        r = client.put("/comments/1", json={"content": "New"})
        assert r.status_code == 200
        assert r.json()["content"] == "New"

    def test_delete_comment(self, client):
        client.post("/tickets/", json={"title": "C", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        client.post("/tickets/1/comments", json={"content": "Del"})
        r = client.delete("/comments/1")
        assert r.status_code == 204


class TestAttachments:
    """Attachment CRUD"""

    def test_add(self, client):
        client.post("/tickets/", json={"title": "A", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        r = client.post("/tickets/1/attachments", params={"file_name": "f.png", "file_url": "https://s3.com/f.png", "file_size": 1024})
        assert r.status_code == 200

    def test_list(self, client):
        client.post("/tickets/", json={"title": "A", "ticket_type": "DEV", "status": "TODO", "project_id": 1})
        for i in range(5):
            client.post("/tickets/1/attachments", params={"file_name": f"f{i}.log", "file_url": f"https://s3.com/f{i}.log", "file_size": 512})
        r = client.get("/tickets/1/attachments")
        assert r.status_code == 200
        assert len(r.json()) == 5


class TestHealth:
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200