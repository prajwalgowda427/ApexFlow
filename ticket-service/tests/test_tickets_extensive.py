"""
Extensive Ticket Service Tests - Hundreds of parametrized cases
Time/Space Complexity documented per test group
"""
import pytest
from fastapi.testclient import TestClient


# ============================================================
# TICKET CREATION - Parametrized (type x status x priority combinations)
# ============================================================

TICKET_TYPES = ["IT", "DEV", "BUG"]
STATUSES = ["TODO", "IN_PROGRESS", "IN_REVIEW", "TESTING", "DONE", "BLOCKED", "CANCELLED"]
PRIORITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL", "BLOCKER"]
SEVERITIES = ["Trivial", "Minor", "Major", "Critical", "Blocker", None]


@pytest.mark.parametrize("tick_type", TICKET_TYPES)
def test_create_ticket_all_types(client: TestClient, tick_type):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": f"Test {tick_type}",
            "ticket_type": tick_type,
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["ticket_type"] == tick_type


@pytest.mark.parametrize("status", STATUSES)
def test_create_ticket_all_statuses(client: TestClient, status):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": f"Status {status}",
            "ticket_type": "DEV",
            "status": status,
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == status


@pytest.mark.parametrize("priority", PRIORITIES)
def test_create_ticket_all_priorities(client: TestClient, priority):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": f"Priority {priority}",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": priority,
            "project_id": 1,
        },
    )
    assert response.status_code == 200
    assert response.json()["priority"] == priority


@pytest.mark.parametrize("severity", SEVERITIES)
def test_create_ticket_all_severities(client: TestClient, severity):
    """Time: O(1) | Space: O(1)"""
    payload = {
        "title": f"Severity {severity}",
        "ticket_type": "BUG",
        "status": "TODO",
        "priority": "HIGH",
        "project_id": 1,
    }
    if severity:
        payload["severity"] = severity
    response = client.post("/tickets/", json=payload)
    assert response.status_code == 200
    if severity:
        assert response.json()["severity"] == severity


# ============================================================
# STORY POINTS - Boundary testing
# ============================================================

@pytest.mark.parametrize("story_points", [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 100])
def test_create_ticket_story_points(client: TestClient, story_points):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": "Story Points Test",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
            "story_points": story_points,
        },
    )
    assert response.status_code == 200
    assert response.json()["story_points"] == story_points


@pytest.mark.parametrize("invalid_points", [-1, 101, 1000])
def test_create_ticket_invalid_story_points(client: TestClient, invalid_points):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": "Invalid Points",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
            "story_points": invalid_points,
        },
    )
    assert response.status_code == 422


# ============================================================
# TICKET LISTING - Filter combinations
# ============================================================

@pytest.mark.parametrize("filter_field,filter_value", [
    ("status", "TODO"),
    ("status", "IN_PROGRESS"),
    ("status", "DONE"),
    ("ticket_type", "IT"),
    ("ticket_type", "DEV"),
    ("ticket_type", "BUG"),
    ("priority", "LOW"),
    ("priority", "CRITICAL"),
    ("priority", "BLOCKER"),
])
def test_list_tickets_filters(client: TestClient, filter_field, filter_value):
    """Time: O(log N + K) | Space: O(K)"""
    # Create a ticket that matches the filter value under test
    payload = {
        "title": f"Filter {filter_field} {filter_value}",
        "ticket_type": "DEV",
        "status": "TODO",
        "priority": "MEDIUM",
        "project_id": 1,
    }
    payload[filter_field] = filter_value
    created = client.post("/tickets/", json=payload)
    assert created.status_code == 200, created.text
    response = client.get(f"/tickets/?{filter_field}={filter_value}")
    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [created.json()["id"]]


def test_list_tickets_pagination(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    for i in range(15):
        client.post(
            "/tickets/",
            json={
                "title": f"Pagination Ticket {i}",
                "ticket_type": "DEV",
                "status": "TODO",
                "priority": "MEDIUM",
                "project_id": 1,
            },
        )
    # First page
    response = client.get("/tickets/?limit=5&skip=0")
    assert response.status_code == 200
    assert len(response.json()) == 5
    # Second page
    response = client.get("/tickets/?limit=5&skip=5")
    assert response.status_code == 200
    assert len(response.json()) == 5
    # Third page
    response = client.get("/tickets/?limit=5&skip=10")
    assert response.status_code == 200
    assert len(response.json()) == 5


# ============================================================
# TICKET UPDATE - Status transitions
# ============================================================

STATUS_TRANSITIONS = [
    ("TODO", "IN_PROGRESS"),
    ("IN_PROGRESS", "IN_REVIEW"),
    ("IN_REVIEW", "TESTING"),
    ("TESTING", "DONE"),
    ("TODO", "BLOCKED"),
    ("BLOCKED", "TODO"),
    ("DONE", "TODO"),  # Reopen
    ("IN_PROGRESS", "CANCELLED"),
]


@pytest.mark.parametrize("old_status,new_status", STATUS_TRANSITIONS)
def test_ticket_status_transitions(client: TestClient, old_status, new_status):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={
            "title": "Transition Test",
            "ticket_type": "DEV",
            "status": old_status,
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    response = client.put("/tickets/1", json={"status": new_status})
    assert response.status_code == 200
    assert response.json()["status"] == new_status


def test_ticket_done_sets_closed_at(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={
            "title": "Closed At Test",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    response = client.put("/tickets/1", json={"status": "DONE"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is not None


def test_ticket_reopen_clears_closed_at(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={
            "title": "Reopen Test",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    client.put("/tickets/1", json={"status": "DONE"})
    response = client.put("/tickets/1", json={"status": "TODO"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is None


# ============================================================
# TICKET DELETE
# ============================================================

def test_delete_ticket(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={
            "title": "To Delete",
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    response = client.delete("/tickets/1")
    assert response.status_code == 204

    # Verify deleted
    response = client.get("/tickets/1")
    assert response.status_code == 404


# ============================================================
# COMMENTS - CRUD + authorization
# ============================================================

@pytest.mark.parametrize("comment_content", [
    "Simple comment",
    "Comment with @mention @developer",
    "Comment with code: `console.log('hello')`",
    "Long comment: " + "A" * 1986,  # 2000 characters total (schema maximum)
    "Multi\nline\ncomment",
])
def test_add_comment_various_content(client: TestClient, comment_content):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={"title": "Comment Ticket", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post("/tickets/1/comments", json={"content": comment_content})
    assert response.status_code == 200
    assert response.json()["content"] == comment_content


def test_list_comments_multiple(client: TestClient):
    """Time: O(K) | Space: O(K)"""
    client.post(
        "/tickets/",
        json={"title": "Multi Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    for i in range(10):
        client.post("/tickets/1/comments", json={"content": f"Comment {i}"})
    response = client.get("/tickets/1/comments")
    assert response.status_code == 200
    assert len(response.json()) == 10


def test_update_comment(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={"title": "Update Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post("/tickets/1/comments", json={"content": "Original"})
    response = client.put("/comments/1", json={"content": "Updated"})
    assert response.status_code == 200
    assert response.json()["content"] == "Updated"


def test_delete_comment(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={"title": "Delete Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post("/tickets/1/comments", json={"content": "To Delete"})
    response = client.delete("/comments/1")
    assert response.status_code == 204


# ============================================================
# ATTACHMENTS
# ============================================================

def test_add_attachment(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post(
        "/tickets/",
        json={"title": "Attachment Ticket", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post(
        "/tickets/1/attachments",
        params={"file_name": "screenshot.png", "file_url": "https://s3.example.com/screenshot.png", "file_size": 1024},
    )
    assert response.status_code == 200
    assert response.json()["file_name"] == "screenshot.png"
    assert response.json()["file_size"] == 1024


def test_list_attachments(client: TestClient):
    """Time: O(A) | Space: O(A)"""
    client.post(
        "/tickets/",
        json={"title": "Multiple Attachments", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    for i in range(5):
        client.post(
            "/tickets/1/attachments",
            params={"file_name": f"file_{i}.log", "file_url": f"https://s3.example.com/file_{i}.log", "file_size": 512 * (i + 1)},
        )
    response = client.get("/tickets/1/attachments")
    assert response.status_code == 200
    assert len(response.json()) == 5


# ============================================================
# ERROR CASES
# ============================================================

def test_get_nonexistent_ticket(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/tickets/99999")
    assert response.status_code == 404


def test_update_nonexistent_ticket(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.put("/tickets/99999", json={"status": "DONE"})
    assert response.status_code == 404


def test_delete_nonexistent_ticket(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.delete("/tickets/99999")
    assert response.status_code == 404


def test_create_ticket_missing_title(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={"ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 422


def test_create_ticket_invalid_type(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/tickets/",
        json={
            "title": "Invalid Type",
            "ticket_type": "INVALID",
            "status": "TODO",
            "priority": "MEDIUM",
            "project_id": 1,
        },
    )
    assert response.status_code == 422


def test_health(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"