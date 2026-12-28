"""Shared fixtures for the ticket-service test suite.

Uses a per-test in-memory SQLite database and overrides the auth dependency
with a switchable caller identity. Tests for the JWT dependency itself use the
``raw_client`` fixture, which does not override auth.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.auth import ALGORITHM, SECRET_KEY, get_current_active_user
from app import models as _models  # noqa: F401

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def actor():
    return {"id": 1, "email": "user1@test.com"}


@pytest.fixture
def client(db_session, actor):
    def override_get_db():
        yield db_session

    def override_user():
        return {"email": actor["email"], "id": actor["id"]}

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_active_user] = override_user
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def raw_client(db_session):
    """Client with the real JWT dependency (auth NOT overridden)."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def ticket_payload():
    def _payload(**overrides):
        data = {
            "title": "Default ticket",
            "description": "Created by tests",
            "project_id": 1,
            "ticket_type": "DEV",
            "status": "TODO",
            "priority": "MEDIUM",
        }
        data.update(overrides)
        return data

    return _payload


@pytest.fixture
def make_ticket(client, ticket_payload):
    def _make(**overrides):
        response = client.post("/tickets/", json=ticket_payload(**overrides))
        assert response.status_code == 200, response.text
        return response.json()

    return _make
