from fastapi.testclient import TestClient


def test_create_notification(client: TestClient):
    response = client.post(
        "/notifications/",
        json={"user_id": 1, "title": "Ticket Assigned", "message": "You have a new ticket"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == 1
    assert data["title"] == "Ticket Assigned"
    assert data["is_read"] is False


def test_list_notifications(client: TestClient):
    client.post(
        "/notifications/",
        json={"user_id": 1, "title": "Notif 1", "message": "Msg 1"},
    )
    client.post(
        "/notifications/",
        json={"user_id": 1, "title": "Notif 2", "message": "Msg 2"},
    )
    assert client.post(
        "/notifications/",
        json={"user_id": 2, "title": "Other User", "message": "Msg 3"},
    ).status_code == 403
    response = client.get("/notifications/?user_id=1")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_mark_as_read(client: TestClient):
    client.post(
        "/notifications/",
        json={"user_id": 1, "title": "Read Test", "message": "Msg"},
    )
    response = client.put("/notifications/1/read")
    assert response.status_code == 200
    assert response.json()["is_read"] is True
