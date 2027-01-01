"""
Complete Notification Tests - Every field, edge case
Time: O(1) per test | Space: O(1) per test
"""
import pytest
from fastapi.testclient import TestClient
from app.models import Notification


class TestNotificationCreation:
    @pytest.mark.parametrize("uid,title,msg,expect", [
        (1, "Ticket Assigned", "New ticket", 200),
        (2, "Bug Reported", "Critical bug", 403),
        (3, "Sprint Started", "Sprint active", 403),
        (1, "", None, 422),
        (1, "A" * 201, "Too long", 422),
    ])
    def test_create(self, client, uid, title, msg, expect):
        r = client.post("/notifications/", json={"user_id": uid, "title": title, "message": msg})
        assert r.status_code == expect
        if expect == 200:
            assert r.json()["is_read"] is False


class TestNotificationList:
    def test_by_user(self, client, db_session):
        for i in range(5):
            client.post("/notifications/", json={"user_id": 1, "title": f"N{i}", "message": "M"})
        db_session.add(Notification(user_id=2, title="Other", message="M", is_read=False))
        db_session.commit()
        r = client.get("/notifications/?user_id=1")
        assert r.status_code == 200
        assert len(r.json()) == 5

    def test_unread_only(self, client):
        client.post("/notifications/", json={"user_id": 1, "title": "U1", "message": "M"})
        client.post("/notifications/", json={"user_id": 1, "title": "U2", "message": "M"})
        client.post("/notifications/", json={"user_id": 1, "title": "R1", "message": "M"})
        client.put("/notifications/3/read")
        r = client.get("/notifications/?user_id=1&unread_only=true")
        assert r.status_code == 200
        assert len(r.json()) == 2

    def test_pagination(self, client):
        for i in range(15):
            client.post("/notifications/", json={"user_id": 1, "title": f"N{i}", "message": "M"})
        r1 = client.get("/notifications/?user_id=1&limit=5&skip=0")
        r2 = client.get("/notifications/?user_id=1&limit=5&skip=10")
        assert len(r1.json()) == 5
        assert len(r2.json()) == 5


class TestReadUnread:
    def test_mark_read(self, client):
        client.post("/notifications/", json={"user_id": 1, "title": "T", "message": "M"})
        r = client.put("/notifications/1/read")
        assert r.status_code == 200
        assert r.json()["is_read"] is True

    def test_mark_unread(self, client):
        client.post("/notifications/", json={"user_id": 1, "title": "T", "message": "M"})
        client.put("/notifications/1/read")
        r = client.put("/notifications/1/unread")
        assert r.status_code == 200
        assert r.json()["is_read"] is False

    def test_nonexistent(self, client):
        r = client.put("/notifications/99999/read")
        assert r.status_code == 404


class TestUnreadCount:
    def test_count(self, client, db_session):
        client.post("/notifications/", json={"user_id": 1, "title": "N1", "message": "M"})
        client.post("/notifications/", json={"user_id": 1, "title": "N2", "message": "M"})
        db_session.add(Notification(user_id=2, title="N3", message="M", is_read=False))
        db_session.commit()
        client.put("/notifications/1/read")
        r = client.get("/notifications/1/unread-count")
        assert r.status_code == 200
        assert r.json()["unread_count"] == 1
        assert client.get("/notifications/2/unread-count").status_code == 403


class TestHealth:
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
