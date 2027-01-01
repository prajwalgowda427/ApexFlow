"""Unit tests for the auth-service helpers (hashing, JWT, dependencies, roles)."""

import base64
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from jose import jwt

import app.auth as auth_module
from app.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    SECRET_KEY,
    authenticate_user,
    create_access_token,
    get_current_active_user,
    get_current_user,
    get_password_hash,
    require_role,
    verify_password,
)
from app.models import User
from app.schemas import TokenData, UserCreate


def _b64url(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = get_password_hash("Sup3rSecret!")
    assert hashed != "Sup3rSecret!"
    assert hashed.startswith("$2")
    assert verify_password("Sup3rSecret!", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_same_password_gets_unique_salted_hashes():
    first = get_password_hash("SamePassword1!")
    second = get_password_hash("SamePassword1!")
    assert first != second
    assert verify_password("SamePassword1!", first)
    assert verify_password("SamePassword1!", second)


def test_create_access_token_contains_sub_uid_and_exp():
    token = create_access_token({"sub": "a@example.com", "uid": 7})
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == "a@example.com"
    assert payload["uid"] == 7
    assert "exp" in payload
    delta = payload["exp"] - datetime.now(timezone.utc).timestamp()
    assert ACCESS_TOKEN_EXPIRE_MINUTES * 60 - 30 <= delta <= ACCESS_TOKEN_EXPIRE_MINUTES * 60 + 30


def test_create_access_token_custom_expiry():
    token = create_access_token({"sub": "a@example.com"}, expires_delta=timedelta(minutes=5))
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    delta = payload["exp"] - datetime.now(timezone.utc).timestamp()
    assert 4 * 60 <= delta <= 5 * 60 + 30


def test_create_access_token_does_not_mutate_input_dict():
    data = {"sub": "a@example.com"}
    create_access_token(data)
    assert data == {"sub": "a@example.com"}


def test_authenticate_user_success(db_session):
    user = User(
        email="auth@example.com",
        name="Auth",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    found = authenticate_user(db_session, "auth@example.com", "Secret123!")
    assert found is not None
    assert found.id == user.id


def test_authenticate_user_unknown_email(db_session):
    assert authenticate_user(db_session, "missing@example.com", "Secret123!") is False


def test_authenticate_user_wrong_password(db_session):
    user = User(
        email="auth2@example.com",
        name="Auth",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    assert authenticate_user(db_session, "auth2@example.com", "Wrong123!") is False


def test_get_current_user_decodes_valid_token(db_session):
    user = User(
        email="me@example.com",
        name="Me",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    token = create_access_token({"sub": user.email, "uid": user.id})
    current = get_current_user(token=token, db=db_session)
    assert current.id == user.id


def test_get_current_user_rejects_uid_not_matching_user(db_session):
    user = User(
        email="uid@example.com",
        name="Uid",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token({"sub": "uid@example.com", "uid": 999999})
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=token, db=db_session)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Could not validate credentials"


def test_get_current_user_rejects_unknown_subject(db_session):
    token = create_access_token({"sub": "ghost@example.com", "uid": 1})
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=token, db=db_session)
    assert exc.value.status_code == 401
    assert exc.value.detail == "Could not validate credentials"
    assert exc.value.headers["WWW-Authenticate"] == "Bearer"


def test_get_current_user_rejects_token_without_subject(db_session):
    token = create_access_token({"uid": 1})
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=token, db=db_session)
    assert exc.value.status_code == 401


def test_get_current_user_rejects_expired_token(db_session):
    user = User(
        email="expired@example.com",
        name="Expired",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token(
        {"sub": "expired@example.com"}, expires_delta=timedelta(seconds=-10)
    )
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=token, db=db_session)
    assert exc.value.status_code == 401


def test_get_current_user_rejects_wrong_secret(db_session):
    user = User(
        email="wrongsec@example.com",
        name="Wrong",
        hashed_password=get_password_hash("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    token = jwt.encode({"sub": "wrongsec@example.com"}, "other-secret", algorithm="HS256")
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=token, db=db_session)
    assert exc.value.status_code == 401


def test_get_current_user_rejects_alg_none_token(db_session):
    header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url({"sub": "any@example.com", "uid": 1})
    with pytest.raises(HTTPException) as exc:
        get_current_user(token=f"{header}.{payload}.", db=db_session)
    assert exc.value.status_code == 401


def test_get_current_active_user_returns_active_user(db_session):
    user = User(
        email="active@example.com",
        name="Active",
        hashed_password=get_password_hash("Secret123!"),
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    assert get_current_active_user(current_user=user).email == "active@example.com"


def test_get_current_active_user_rejects_inactive_user(db_session):
    user = User(
        email="inactive@example.com",
        name="Inactive",
        hashed_password=get_password_hash("Secret123!"),
        is_active=False,
    )
    with pytest.raises(HTTPException) as exc:
        get_current_active_user(current_user=user)
    assert exc.value.status_code == 400
    assert exc.value.detail == "Inactive user"


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER"])
def test_require_role_allows_listed_role(db_session, role):
    user = User(
        email="role@example.com",
        name="Role",
        hashed_password=get_password_hash("Secret123!"),
        role=role,
        is_active=True,
    )
    checker = require_role(["ADMIN", "MANAGER"])
    result = checker(current_user=user)
    assert result.role == role


@pytest.mark.parametrize("role", ["MEMBER", "VIEWER"])
def test_require_role_blocks_unlisted_role(db_session, role):
    user = User(
        email="viewer@example.com",
        name="Viewer",
        hashed_password=get_password_hash("Secret123!"),
        role=role,
        is_active=True,
    )
    checker = require_role(["ADMIN", "MANAGER"])
    with pytest.raises(HTTPException) as exc:
        checker(current_user=user)
    assert exc.value.status_code == 403
    assert exc.value.detail == "Operation not permitted for this role"


def test_schema_validation_min_max_password():
    with pytest.raises(Exception):
        UserCreate(email="a@example.com", name="A", password="short")
    with pytest.raises(Exception):
        UserCreate(email="a@example.com", name="A", password="x" * 129)
    ok = UserCreate(email="a@example.com", name="A", password="x" * 128)
    assert len(ok.password) == 128


def test_token_data_model_defaults_to_none():
    assert TokenData().email is None
    assert TokenData(email="a@example.com").email == "a@example.com"

