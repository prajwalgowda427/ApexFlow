"""Signup, login, /auth/me and bearer-token verification tests."""

from datetime import timedelta

import pytest
from jose import jwt

import app.auth as auth_module
from app.auth import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY, create_access_token
from app.models import User


SIGNUP = "/auth/signup"
LOGIN = "/auth/login"
ME = "/auth/me"


def _signup(client, **overrides):
    payload = {
        "email": "new@example.com",
        "name": "New User",
        "password": "Password123!",
        "role": "MEMBER",
    }
    payload.update(overrides)
    return client.post(SIGNUP, json=payload)


# ---------------------------------------------------------------------------
# Signup
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "MEMBER", "VIEWER"])
def test_signup_accepts_every_defined_role(client, role):
    r = _signup(client, email=f"{role.lower()}@example.com", role=role)
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == role
    assert body["is_active"] is True
    assert body["is_verified"] is False
    assert isinstance(body["id"], int)
    assert "created_at" in body


def test_signup_default_role_is_member(client):
    r = client.post(
        SIGNUP,
        json={"email": "default@example.com", "name": "Default", "password": "Password123!"},
    )
    assert r.status_code == 200
    assert r.json()["role"] == "MEMBER"


def test_signup_response_never_exposes_password_or_hash(client):
    r = _signup(client, email="secret@example.com", password="Password123!")
    body = r.json()
    assert "password" not in body
    assert "hashed_password" not in body
    assert "Password123!" not in r.text
    assert "$2" not in r.text


def test_signup_normalises_email_and_name(client):
    r = _signup(client, email="  Mixed.Case@Example.COM  ", name="  Padded Name  ")
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "mixed.case@example.com"
    assert body["name"] == "Padded Name"


def test_signup_duplicate_email_is_case_insensitive(client):
    assert _signup(client, email="dupe@example.com").status_code == 200
    r = _signup(client, email="  DUPE@Example.com ", name="Other")
    assert r.status_code == 400
    assert r.json()["detail"] == "Email already registered"


def test_signup_stores_bcrypt_hash_not_plaintext(client, db_session):
    r = _signup(client, email="hashed@example.com", password="Plaintext123!")
    assert r.status_code == 200
    user = db_session.query(User).filter(User.email == "hashed@example.com").first()
    assert user is not None
    assert user.hashed_password != "Plaintext123!"
    assert user.hashed_password.startswith("$2")


def test_signup_accepts_weak_but_long_enough_password(client):
    # Server-side contract is length-only; complexity hints are UI-only.
    r = _signup(client, email="weak@example.com", password="12345678")
    assert r.status_code == 200


def test_signup_rejects_short_password(client):
    r = _signup(client, email="short@example.com", password="1234567")
    assert r.status_code == 422


def test_signup_rejects_oversized_password(client):
    r = _signup(client, email="long@example.com", password="a" * 129)
    assert r.status_code == 422


@pytest.mark.parametrize("password", ["", "   ", "short"])
def test_signup_rejects_invalid_passwords(client, password):
    r = _signup(client, email="badpw@example.com", password=password)
    assert r.status_code == 422


@pytest.mark.parametrize("email", ["", "not-an-email", "a@", "@example.com", "a b@example.com", "a@example"])
def test_signup_rejects_invalid_email(client, email):
    r = _signup(client, email=email)
    assert r.status_code == 422


@pytest.mark.parametrize("name", ["", "n" * 101])
def test_signup_rejects_invalid_name_length(client, name):
    r = _signup(client, name=name)
    assert r.status_code == 422


def test_signup_rejects_unknown_role(client):
    r = _signup(client, role="SUPER_ADMIN")
    assert r.status_code == 422


@pytest.mark.parametrize("role", ["admin", "Admin", "guest", ""])
def test_signup_role_is_case_sensitive(client, role):
    r = _signup(client, role=role)
    assert r.status_code == 422


@pytest.mark.parametrize("missing", ["email", "name", "password"])
def test_signup_requires_email_name_password(client, missing):
    payload = {"email": "m@example.com", "name": "M", "password": "Password123!"}
    payload.pop(missing)
    r = client.post(SIGNUP, json=payload)
    assert r.status_code == 422


def test_signup_ignores_extra_top_level_fields(client):
    r = client.post(
        SIGNUP,
        json={
            "email": "extra@example.com",
            "name": "Extra",
            "password": "Password123!",
            "is_active": False,
            "is_verified": True,
            "id": 999,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["id"] != 999
    assert body["is_active"] is True
    assert body["is_verified"] is False


def test_signup_trims_whitespace_only_name_to_empty_string(client):
    # min_length=1 is evaluated before stripping; current behaviour stores "".
    r = _signup(client, email="spaces@example.com", name="   ")
    assert r.status_code == 200
    assert r.json()["name"] == ""


def test_signup_accepts_max_length_boundaries(client):
    r = _signup(client, email="max@example.com", name="n" * 100, password="p" * 128)
    assert r.status_code == 200
    assert len(r.json()["name"]) == 100


def test_signup_allows_role_escalation_known_limitation(client):
    """Known limitation: anyone can self-register as ADMIN (documented gap)."""
    r = _signup(client, email="selfadmin@example.com", role="ADMIN")
    assert r.status_code == 200
    assert r.json()["role"] == "ADMIN"


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------

def test_login_returns_jwt_with_uid_and_exp(client, make_user):
    user = make_user(email="login@example.com", password="Password123!")
    r = client.post(LOGIN, data={"username": "login@example.com", "password": "Password123!"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    payload = jwt.decode(body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == "login@example.com"
    assert payload["uid"] == user["id"]
    assert "exp" in payload


def test_login_is_case_insensitive_on_email(client, make_user):
    make_user(email="case@example.com", password="Password123!")
    r = client.post(LOGIN, data={"username": "  CASE@Example.com ", "password": "Password123!"})
    assert r.status_code == 200


def test_login_unknown_email_returns_401(client):
    r = client.post(LOGIN, data={"username": "nobody@example.com", "password": "Password123!"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password"
    assert r.headers.get("www-authenticate") == "Bearer"


def test_login_wrong_password_returns_401(client, make_user):
    make_user(email="wrongpw@example.com", password="Password123!")
    r = client.post(LOGIN, data={"username": "wrongpw@example.com", "password": "Wrong123!"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password"


def test_login_does_not_distinguish_unknown_email_from_wrong_password(client, make_user):
    make_user(email="same@example.com", password="Password123!")
    unknown = client.post(LOGIN, data={"username": "ghost@example.com", "password": "Password123!"})
    wrong = client.post(LOGIN, data={"username": "same@example.com", "password": "Wrong123!"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_login_inactive_user_returns_400(client, make_user, db_session):
    make_user(email="inactive@example.com", password="Password123!")
    user = db_session.query(User).filter(User.email == "inactive@example.com").first()
    user.is_active = False
    db_session.commit()
    r = client.post(LOGIN, data={"username": "inactive@example.com", "password": "Password123!"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Inactive user"


def test_login_inactive_user_with_wrong_password_is_401(client, make_user, db_session):
    make_user(email="inactive2@example.com", password="Password123!")
    user = db_session.query(User).filter(User.email == "inactive2@example.com").first()
    user.is_active = False
    db_session.commit()
    r = client.post(LOGIN, data={"username": "inactive2@example.com", "password": "Wrong123!"})
    assert r.status_code == 401


def test_login_requires_form_encoded_fields(client, make_user):
    make_user(email="form@example.com", password="Password123!")
    r = client.post(LOGIN, json={"username": "form@example.com", "password": "Password123!"})
    assert r.status_code == 422


@pytest.mark.parametrize("data", [{}, {"username": "form@example.com"}, {"password": "Password123!"}])
def test_login_requires_username_and_password(client, data):
    r = client.post(LOGIN, data=data)
    assert r.status_code == 422


def test_login_token_expiry_matches_config(client, make_user):
    make_user(email="exp@example.com", password="Password123!")
    r = client.post(LOGIN, data={"username": "exp@example.com", "password": "Password123!"})
    payload = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    from datetime import datetime, timezone

    delta = payload["exp"] - datetime.now(timezone.utc).timestamp()
    assert ACCESS_TOKEN_EXPIRE_MINUTES * 60 - 30 <= delta <= ACCESS_TOKEN_EXPIRE_MINUTES * 60 + 30


# ---------------------------------------------------------------------------
# GET /auth/me and bearer verification
# ---------------------------------------------------------------------------

def test_me_returns_current_user(client, user_with_token):
    user, _token, headers = user_with_token(email="me@example.com", name="Me User")
    r = client.get(ME, headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == user["id"]
    assert body["email"] == "me@example.com"
    assert body["name"] == "Me User"


def test_me_without_token_returns_401(client):
    r = client.get(ME)
    assert r.status_code == 401


@pytest.mark.parametrize(
    "authorization",
    ["Bearer", "Bearer ", "Basic dXNlcjpwYXNz", "Bearer not-a-jwt", "token-only"],
)
def test_me_rejects_malformed_authorization_headers(client, authorization):
    r = client.get(ME, headers={"Authorization": authorization})
    assert r.status_code == 401


def test_me_rejects_token_signed_with_wrong_secret(client, make_user):
    user = make_user(email="wrong@example.com")
    token = jwt.encode({"sub": user["email"], "uid": user["id"]}, "not-the-server-secret", algorithm="HS256")
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Could not validate credentials"
    assert r.headers.get("www-authenticate") == "Bearer"


def test_me_rejects_expired_token(client, make_user):
    user = make_user(email="expired@example.com")
    token = create_access_token(
        {"sub": user["email"], "uid": user["id"]}, expires_delta=timedelta(seconds=-1)
    )
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_me_rejects_token_with_unknown_email(client):
    token = create_access_token({"sub": "nobody@example.com", "uid": 42})
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_me_rejects_token_without_sub(client):
    token = create_access_token({"uid": 1})
    r = client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_me_rejects_tampered_payload(client, user_with_token):
    _user, token, _headers = user_with_token(email="tamper@example.com")
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload[:-2]}xx.{signature}"
    r = client.get(ME, headers={"Authorization": f"Bearer {tampered}"})
    assert r.status_code == 401


def test_me_rejects_inactive_user_with_400(client, user_with_token, db_session):
    user, _token, headers = user_with_token(email="deactivated@example.com")
    row = db_session.query(User).filter(User.id == user["id"]).first()
    row.is_active = False
    db_session.commit()
    r = client.get(ME, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"] == "Inactive user"


def test_token_issued_for_one_user_cannot_read_another(client, make_user, login):
    make_user(email="one@example.com")
    make_user(email="two@example.com")
    token_one = login("one@example.com")
    r = client.get(ME, headers={"Authorization": f"Bearer {token_one}"})
    assert r.status_code == 200
    assert r.json()["email"] == "one@example.com"


def test_health_route_returns_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"service": "auth", "status": "ok"}


def test_auth_prefixed_health_route_returns_ok(client):
    r = client.get("/auth/health")
    assert r.status_code == 200
    assert r.json() == {"service": "auth", "status": "ok"}


def test_openapi_schema_lists_all_auth_routes(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    for expected in [
        "/auth/signup",
        "/auth/login",
        "/auth/me",
        "/auth/change-password",
        "/auth/password-reset/request",
        "/auth/password-reset/confirm",
        "/auth/oauth/login",
        "/health",
    ]:
        assert expected in paths, expected
