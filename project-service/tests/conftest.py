"""Shared fixtures for the project-service test suite."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.auth import get_current_active_user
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
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def make_project(client):
    def _make(**overrides):
        payload = {"name": "Core Platform", "key": "CORE", "description": "Main project"}
        payload.update(overrides)
        r = client.post("/projects/", json=payload)
        assert r.status_code == 200, r.text
        return r.json()

    return _make


@pytest.fixture
def add_member(client):
    def _add(project_id, user_id, role="MEMBER"):
        r = client.post(f"/projects/{project_id}/members", json={"user_id": user_id, "role": role})
        assert r.status_code == 200, r.text
        return r.json()

    return _add
