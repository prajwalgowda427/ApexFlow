import pytest
from fastapi.testclient import TestClient


def test_create_ticket(client: TestClient):
    response = client.post(
        "/tickets/",
        json={
            "title": "Fix login bug",
            "description": "Users cannot login on Safari",
            "ticket_type": "BUG",
            "status": "TODO",
            "priority": "HIGH",
            "project_id": 1,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Fix login bug"
    assert data["ticket_type"] == "BUG"
    assert data["priority"] == "HIGH"
    assert data["id"] == 1


def test_list_tickets(client: TestClient):
    client.post(
        "/tickets/",
        json={
            "title": "Ticket 1",
            "ticket_type": "DEV",
            "status": "TODO",
            "project_id": 1,
        },
    )
    client.post(
        "/tickets/",
        json={
            "title": "Ticket 2",
            "ticket_type": "IT",
            "status": "DONE",
            "project_id": 1,
        },
    )
    response = client.get("/tickets/")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_ticket(client: TestClient):
    client.post(
        "/tickets/",
        json={
            "title": "Single Ticket",
            "ticket_type": "DEV",
            "status": "TODO",
            "project_id": 1,
        },
    )
    response = client.get("/tickets/1")
    assert response.status_code == 200
    assert response.json()["title"] == "Single Ticket"


def test_update_ticket_status(client: TestClient):
    client.post(
        "/tickets/",
        json={
            "title": "Status Update Test",
            "ticket_type": "DEV",
            "status": "TODO",
            "project_id": 1,
        },
    )
    response = client.put("/tickets/1", json={"status": "IN_PROGRESS"})
    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"


def test_filter_tickets_by_status(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Todo Ticket", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post(
        "/tickets/",
        json={"title": "Done Ticket", "ticket_type": "DEV", "status": "DONE", "project_id": 1},
    )
    response = client.get("/tickets/?status=TODO")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Todo Ticket"


def test_add_comment(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Comment Test", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    response = client.post(
        "/tickets/1/comments",
        json={"content": "This is a comment"},
    )
    assert response.status_code == 200
    assert response.json()["content"] == "This is a comment"


def test_list_comments(client: TestClient):
    client.post(
        "/tickets/",
        json={"title": "Comment List Test", "ticket_type": "DEV", "status": "TODO", "project_id": 1},
    )
    client.post("/tickets/1/comments", json={"content": "Comment 1"})
    client.post("/tickets/1/comments", json={"content": "Comment 2"})
    response = client.get("/tickets/1/comments")
    assert response.status_code == 200
    assert len(response.json()) == 2