"""
Comprehensive Ticket Tests - Hundreds of edge cases
Time: O(1) per test | Space: O(1) per test
"""
import pytest
from fastapi.testclient import TestClient


TITLES = [
    "Fix login bug", "UI issue on dashboard", "API timeout",
    "Database connection failed", "Memory leak in service",
    "Security vulnerability", "Performance issue",
    "A", "Z" * 200, "Test with special chars: !@#$%^&*()",
]

DESCRIPTIONS = [
    None, "", "Simple desc", "A" * 5000,
    "Desc with <script>alert('xss')</script>",
    "Desc with 'quotes' and \"double quotes\"",
]

TICKET_TYPES = ["IT", "DEV", "BUG"]
STATUSES = ["TODO", "IN_PROGRESS", "IN_REVIEW", "TESTING", "DONE", "BLOCKED", "CANCELLED"]
PRIORITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL", "BLOCKER"]
SEVERITIES = [None, "Trivial", "Minor", "Major", "Critical", "Blocker"]
STORY_POINTS = [0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 100]


@pytest.mark.parametrize("title", TITLES)
def test_create_ticket_titles(client: TestClient, title):
    response = client.post(
        "/tickets/",
        json={"title": title, "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 200
    assert response.json()["title"] == title


@pytest.mark.parametrize("ticket_type", TICKET_TYPES)
def test_create_ticket_types(client: TestClient, ticket_type):
    response = client.post(
        "/tickets/",
        json={"title": "Type Test", "ticket_type": ticket_type, "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 200
    assert response.json()["ticket_type"] == ticket_type


@pytest.mark.parametrize("status", STATUSES)
def test_create_ticket_statuses(client: TestClient, status):
    response = client.post(
        "/tickets/",
        json={"title": "Status Test", "ticket_type": "DEV", "status": status, "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 200
    assert response.json()["status"] == status


@pytest.mark.parametrize("priority", PRIORITIES)
def test_create_ticket_priorities(client: TestClient, priority):
    response = client.post(
        "/tickets/",
        json={"title": "Priority Test", "ticket_type": "DEV", "status": "TODO", "priority": priority, "project_id": 1},
    )
    assert response.status_code == 200
    assert response.json()["priority"] == priority


@pytest.mark.parametrize("severity", SEVERITIES)
def test_create_ticket_severities(client: TestClient, severity):
    payload = {"title": "Severity Test", "ticket_type": "BUG", "status": "TODO", "priority": "HIGH", "project_id": 1}
    if severity:
        payload["severity"] = severity
    response = client.post("/tickets/", json=payload)
    assert response.status_code == 200


@pytest.mark.parametrize("points", STORY_POINTS)
def test_create_ticket_story_points(client: TestClient, points):
    response = client.post(
        "/tickets/",
        json={"title": "Points Test", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1, "story_points": points},
    )
    assert response.status_code == 200
    assert response.json()["story_points"] == points


# Invalid story points
@pytest.mark.parametrize("points", [-1, 101, 1000])
def test_create_ticket_invalid_story_points(client: TestClient, points):
    response = client.post(
        "/tickets/",
        json={"title": "Invalid Points", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1, "story_points": points},
    )
    assert response.status_code == 422


# Invalid ticket type
def test_create_ticket_invalid_type(client: TestClient):
    response = client.post(
        "/tickets/",
        json={"title": "Invalid Type", "ticket_type": "INVALID", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 422


# Invalid status
def test_create_ticket_invalid_status(client: TestClient):
    response = client.post(
        "/tickets/",
        json={"title": "Invalid Status", "ticket_type": "DEV", "status": "INVALID", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 422


# Invalid priority
def test_create_ticket_invalid_priority(client: TestClient):
    response = client.post(
        "/tickets/",
        json={"title": "Invalid Priority", "ticket_type": "DEV", "status": "TODO", "priority": "INVALID", "project_id": 1},
    )
    assert response.status_code == 422


# Missing title
def test_create_ticket_missing_title(client: TestClient):
    response = client.post(
        "/tickets/",
        json={"ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    assert response.status_code == 422


# Missing project_id
def test_create_ticket_missing_project(client: TestClient):
    response = client.post(
        "/tickets/",
        json={"title": "No Project", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM"},
    )
    assert response.status_code == 422


# ============================================================
# STATUS TRANSITIONS
# ============================================================

TRANSITIONS = [
    ("TODO", "IN_PROGRESS"), ("IN_PROGRESS", "IN_REVIEW"),
    ("IN_REVIEW", "TESTING"), ("TESTING", "DONE"),
    ("TODO", "BLOCKED"), ("BLOCKED", "TODO"),
    ("DONE", "TODO"), ("IN_PROGRESS", "CANCELLED"),
    ("CANCELLED", "TODO"),
]


@pytest.mark.parametrize("old_status,new_status", TRANSITIONS)
def test_status_transitions(client: TestClient, old_status, new_status):
    client.post(
        "/tickets/",
        json={"title": "Transition", "ticket_type": "DEV", "status": old_status, "priority": "MEDIUM", "project_id": 1},
    )
    response = client.put("/tickets/1", json={"status": new_status})
    assert response.status_code == 200
    assert response.json()["status"] == new_status


# Closed at timestamp
def test_done_sets_closed_at(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Closed Test", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    response = client.put("/tickets/1", json={"status": "DONE"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is not None


def test_reopen_clears_closed_at(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Reopen Test", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    client.put("/tickets/1", json={"status": "DONE"})
    response = client.put("/tickets/1", json={"status": "TODO"})
    assert response.status_code == 200
    assert response.json()["closed_at"] is None


# ============================================================
# FILTERS
# ============================================================

@pytest.mark.parametrize("field,value", [
    ("status", "TODO"), ("status", "IN_PROGRESS"), ("status", "DONE"),
    ("ticket_type", "IT"), ("ticket_type", "DEV"), ("ticket_type", "BUG"),
    ("priority", "LOW"), ("priority", "HIGH"), ("priority", "CRITICAL"),
])
def test_list_filters(client: TestClient, field, value):
    payload = {"title": f"Filter {value}", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1}
    payload[field] = value
    created = client.post("/tickets/", json=payload)
    assert created.status_code == 200, created.text
    response = client.get(f"/tickets/?{field}={value}")
    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [created.json()["id"]]


# Pagination
def test_pagination(client: TestClient):
    for i in range(25):
        client.post(
            "/tickets/",
            json={"title": f"Page {i}", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
        )
    r1 = client.get("/tickets/?limit=10&skip=0")
    r2 = client.get("/tickets/?limit=10&skip=10")
    r3 = client.get("/tickets/?limit=10&skip=20")
    assert len(r1.json()) == 10
    assert len(r2.json()) == 10
    assert len(r3.json()) == 5


# ============================================================
# GET / UPDATE / DELETE
# ============================================================

def test_get_ticket(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Get Test", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    response = client.get("/tickets/1")
    assert response.status_code == 200
    assert response.json()["title"] == "Get Test"


def test_get_nonexistent(client: TestClient):
    response = client.get("/tickets/99999")
    assert response.status_code == 404


def test_update_ticket(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Original", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    response = client.put("/tickets/1", json={"title": "Updated", "priority": "HIGH"})
    assert response.status_code == 200
    assert response.json()["title"] == "Updated"
    assert response.json()["priority"] == "HIGH"


def test_update_nonexistent(client: TestClient):
    response = client.put("/tickets/99999", json={"status": "DONE"})
    assert response.status_code == 404


def test_delete_ticket(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Delete Me", "ticket_type": "DEV", "status": "TODO", "priority": "MEDIUM", "project_id": 1},
    )
    response = client.delete("/tickets/1")
    assert response.status_code == 204
    response = client.get("/tickets/1")
    assert response.status_code == 404


def test_delete_nonexistent(client: TestClient):
    response = client.delete("/tickets/99999")
    assert response.status_code == 404


# ============================================================
# COMMENTS
# ============================================================

COMMENT_CONTENTS = [
    "Simple comment", "Comment with @mention",
    "Code: `console.log()`", "A" * 2000, "Multi\nline",
    "Special: !@#$%^&*()", "Emoji: 😀🎉🚀",
]


@pytest.mark.parametrize("content", COMMENT_CONTENTS)
def test_add_comment(client: TestClient, content):
    client.post(
        "/tickets/",
        json={"title": "Comment Test", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post("/tickets/1/comments", json={"content": content})
    assert response.status_code == 200
    assert response.json()["content"] == content


def test_list_comments(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Comments List", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    for i in range(10):
        client.post("/tickets/1/comments", json={"content": f"Comment {i}"})
    response = client.get("/tickets/1/comments")
    assert response.status_code == 200
    assert len(response.json()) == 10


def test_update_comment(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Update Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post("/tickets/1/comments", json={"content": "Original"})
    response = client.put("/comments/1", json={"content": "Updated"})
    assert response.status_code == 200
    assert response.json()["content"] == "Updated"


def test_delete_comment(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Delete Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post("/tickets/1/comments", json={"content": "Delete Me"})
    response = client.delete("/comments/1")
    assert response.status_code == 204


# Empty comment
def test_add_empty_comment(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Empty Comment", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post("/tickets/1/comments", json={"content": ""})
    assert response.status_code == 422


# ============================================================
# ATTACHMENTS
# ============================================================

def test_add_attachment(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Attachment Test", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post(
        "/tickets/1/attachments",
        params={"file_name": "file.png", "file_url": "https://s3.com/file.png", "file_size": 1024},
    )
    assert response.status_code == 200
    assert response.json()["file_name"] == "file.png"


def test_list_attachments(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Attachments List", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    for i in range(5):
        client.post(
            "/tickets/1/attachments",
            params={"file_name": f"file_{i}.log", "file_url": f"https://s3.com/f{i}.log", "file_size": 512},
        )
    response = client.get("/tickets/1/attachments")
    assert response.status_code == 200
    assert len(response.json()) == 5


# ============================================================
# HEALTH
# ============================================================

def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"