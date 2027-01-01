"""
Extensive Notification Service Tests - Parametrized cases
Time/Space Complexity documented per test group
"""
import pytest
from fastapi.testclient import TestClient
from app.models import Notification


# ============================================================
# NOTIFICATION CREATION
# ============================================================

@pytest.mark.parametrize("user_id,title,message", [
    (1, "Ticket Assigned", "You have a new ticket"),
    (2, "Bug Reported", "Critical bug in production"),
    (3, "Sprint Started", "Sprint 14 is now active"),
    (1, "Comment Added", "Someone commented on your ticket"),
    (5, "", None),  # Empty title should fail
    (1, "A" * 201, "Too long title"),  # Over 200 chars
])
def test_create_notification_parametrized(client: TestClient, user_id, title, message):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/notifications/",
        json={"user_id": user_id, "title": title, "message": message},
    )
    if len(title) > 200 or not title:
        assert response.status_code == 422
    elif user_id != 1:
        assert response.status_code == 403
    else:
        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == user_id
        assert data["title"] == title
        assert data["is_read"] is False


# ============================================================
# NOTIFICATION LISTING
# ============================================================

def test_list_notifications_by_user(client: TestClient, db_session):
    """Time: O(K) | Space: O(K)"""
    for i in range(5):
        client.post("/notifications/", json={"user_id": 1, "title": f"Notif {i}", "message": f"Msg {i}"})
    db_session.add(Notification(user_id=2, title="Other User", message="Msg", is_read=False))
    db_session.commit()
    assert client.get("/notifications/?user_id=2").status_code == 403
    response = client.get("/notifications/?user_id=1")
    assert response.status_code == 200
    assert len(response.json()) == 5


def test_list_notifications_unread_only(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    client.post("/notifications/", json={"user_id": 1, "title": "Unread 1", "message": "Msg"})
    client.post("/notifications/", json={"user_id": 1, "title": "Unread 2", "message": "Msg"})
    client.post("/notifications/", json={"user_id": 1, "title": "Read One", "message": "Msg"})
    # Mark one as read
    client.put("/notifications/3/read")
    response = client.get("/notifications/?user_id=1&unread_only=true")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_list_notifications_pagination(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    for i in range(15):
        client.post("/notifications/", json={"user_id": 1, "title": f"Notif {i}", "message": "Msg"})
    response = client.get("/notifications/?user_id=1&limit=5&skip=0")
    assert response.status_code == 200
    assert len(response.json()) == 5
    response = client.get("/notifications/?user_id=1&limit=5&skip=10")
    assert response.status_code == 200
    assert len(response.json()) == 5


# ============================================================
# MARK AS READ / UNREAD
# ============================================================

def test_mark_as_read(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/notifications/", json={"user_id": 1, "title": "To Read", "message": "Msg"})
    response = client.put("/notifications/1/read")
    assert response.status_code == 200
    assert response.json()["is_read"] is True


def test_mark_as_unread(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/notifications/", json={"user_id": 1, "title": "To Unread", "message": "Msg"})
    client.put("/notifications/1/read")
    response = client.put("/notifications/1/unread")
    assert response.status_code == 200
    assert response.json()["is_read"] is False


def test_mark_nonexistent_as_read(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.put("/notifications/99999/read")
    assert response.status_code == 404


# ============================================================
# UNREAD COUNT
# ============================================================

def test_unread_count(client: TestClient, db_session):
    """Time: O(1) | Space: O(1)"""
    client.post("/notifications/", json={"user_id": 1, "title": "N1", "message": "Msg"})
    client.post("/notifications/", json={"user_id": 1, "title": "N2", "message": "Msg"})
    db_session.add(Notification(user_id=2, title="N3", message="Msg", is_read=False))
    db_session.commit()
    client.put("/notifications/1/read")
    response = client.get("/notifications/1/unread-count")
    assert response.status_code == 200
    assert response.json()["unread_count"] == 1
    assert client.get("/notifications/2/unread-count").status_code == 403


# ============================================================
# ERROR CASES
# ============================================================

def test_mark_nonexistent_as_unread(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.put("/notifications/99999/unread")
    assert response.status_code == 404


def test_health(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
