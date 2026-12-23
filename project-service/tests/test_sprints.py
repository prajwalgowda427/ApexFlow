from fastapi.testclient import TestClient


def test_create_sprint(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Sprint Project", "key": "SPR", "description": "Desc"},
    )
    response = client.post(
        "/sprints/",
        json={
            "name": "Sprint 1",
            "goal": "Complete login feature",
            "project_id": 1,
            "status": "PLANNING",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Sprint 1"
    assert data["project_id"] == 1


def test_list_sprints(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Sprint List Project", "key": "SPRL", "description": "Desc"},
    )
    client.post(
        "/sprints/",
        json={"name": "Sprint A", "project_id": 1, "status": "ACTIVE"},
    )
    client.post(
        "/sprints/",
        json={"name": "Sprint B", "project_id": 1, "status": "CLOSED"},
    )
    response = client.get("/sprints/?project_id=1")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_update_sprint(client: TestClient):
    client.post(
        "/projects/",
        json={"name": "Sprint Update", "key": "SPU", "description": "Desc"},
    )
    client.post(
        "/sprints/",
        json={"name": "Old Sprint", "project_id": 1, "status": "PLANNING"},
    )
    response = client.put("/sprints/1", json={"status": "ACTIVE"})
    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"