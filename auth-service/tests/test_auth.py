import pytest
from fastapi.testclient import TestClient


def test_signup_success(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "test@example.com", "name": "Test User", "password": "password123", "role": "MEMBER"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["name"] == "Test User"
    assert data["role"] == "MEMBER"
    assert data["is_active"] is True


def test_signup_duplicate_email(client: TestClient):
    client.post(
        "/auth/signup",
        json={"email": "dup@example.com", "name": "User1", "password": "password123"},
    )
    response = client.post(
        "/auth/signup",
        json={"email": "dup@example.com", "name": "User2", "password": "password123"},
    )
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


def test_login_success(client: TestClient):
    client.post(
        "/auth/signup",
        json={"email": "login@example.com", "name": "Login User", "password": "password123"},
    )
    response = client.post(
        "/auth/login",
        data={"username": "login@example.com", "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client: TestClient):
    client.post(
        "/auth/signup",
        json={"email": "wrong@example.com", "name": "Wrong", "password": "correctpass"},
    )
    response = client.post(
        "/auth/login",
        data={"username": "wrong@example.com", "password": "wrongpass"},
    )
    assert response.status_code == 401


def test_get_me(client: TestClient):
    client.post(
        "/auth/signup",
        json={"email": "me@example.com", "name": "Me User", "password": "password123"},
    )
    login_res = client.post(
        "/auth/login",
        data={"username": "me@example.com", "password": "password123"},
    )
    token = login_res.json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"


def test_update_profile(client: TestClient):
    client.post(
        "/auth/signup",
        json={"email": "update@example.com", "name": "Old Name", "password": "password123"},
    )
    login_res = client.post(
        "/auth/login",
        data={"username": "update@example.com", "password": "password123"},
    )
    token = login_res.json()["access_token"]
    response = client.put(
        "/auth/me",
        json={"name": "New Name"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"