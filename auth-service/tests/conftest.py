"""Shared fixtures for the auth-service test suite.

The suite exercises the real FastAPI application, Pydantic schemas, SQLAlchemy
models and bcrypt/JWT helpers. Only the database is swapped for a per-test
in-memory SQLite database and the bcrypt cost factor is lowered so the suite
runs quickly while still hashing/verifying real bcrypt hashes.
"""

import pytest
from fastapi.testclient import TestClient
from passlib.context import CryptContext
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app import auth as auth_module
from app import models as _models  # noqa: F401  (registers the models on Base.metadata)

# Real bcrypt, lower work factor for test speed (production default is 12).
auth_module.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=4)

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


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


DEFAULT_PASSWORD = "Password123!"


@pytest.fixture
def make_user(client):
    def _make(
        email="user@example.com",
        name="Test User",
        password=DEFAULT_PASSWORD,
        role="MEMBER",
        **extra,
    ):
        payload = {"email": email, "name": name, "password": password, "role": role}
        payload.update(extra)
        response = client.post("/auth/signup", json=payload)
        assert response.status_code == 200, response.text
        return response.json()

    return _make


@pytest.fixture
def login(client):
    def _login(email, password=DEFAULT_PASSWORD):
        response = client.post(
            "/auth/login",
            data={"username": email, "password": password},
        )
        assert response.status_code == 200, response.text
        return response.json()["access_token"]

    return _login


@pytest.fixture
def auth_headers():
    def _headers(token):
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.fixture
def user_with_token(make_user, login):
    def _make(email="member@example.com", name="Member", password=DEFAULT_PASSWORD, role="MEMBER"):
        user = make_user(email=email, name=name, password=password, role=role)
        token = login(email, password)
        return user, token, {"Authorization": f"Bearer {token}"}

    return _make
