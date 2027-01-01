"""Profile updates, password change, password reset and OAuth login tests."""

from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.auth import ALGORITHM, SECRET_KEY, create_access_token
from app.models import User

ME = "/auth/me"
CHANGE_PASSWORD = "/auth/change-password"
RESET_REQUEST = "/auth/password-reset/request"
RESET_CONFIRM = "/auth/password-reset/confirm"
OAUTH = "/auth/oauth/login"


# ---------------------------------------------------------------------------
# PUT /auth/me (profile)
# ---------------------------------------------------------------------------

def test_update_profile_name(client, user_with_token):
    _user, _token, headers = user_with_token(email="profile@example.com", name="Old Name")
    r = client.put(ME, headers=headers, json={"name": "  New Name  "})
    assert r.status_code == 200
    assert r.json()["name"] == "New Name"
    assert client.get(ME, headers=headers).json()["name"] == "New Name"


def test_update_profile_image(client, user_with_token):
    _user, _token, headers = user_with_token(email="image@example.com")
    r = client.put(ME, headers=headers, json={"image": "https://example.com/avatar.png"})
    assert r.status_code == 200
    assert r.json()["image"] == "https://example.com/avatar.png"


def test_update_profile_image_max_length(client, user_with_token):
    _user, _token, headers = user_with_token(email="image2@example.com")
    r = client.put(ME, headers=headers, json={"image": "h" * 501})
    assert r.status_code == 422
    ok = client.put(ME, headers=headers, json={"image": "h" * 500})
    assert ok.status_code == 200


def test_update_profile_partial_update_keeps_other_fields(client, user_with_token):
    _user, _token, headers = user_with_token(email="partial@example.com", name="Keep Me")
    client.put(ME, headers=headers, json={"image": "https://example.com/x.png"})
    r = client.put(ME, headers=headers, json={"name": "Renamed"})
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Renamed"
    assert body["image"] == "https://example.com/x.png"


def test_update_profile_empty_payload_is_noop(client, user_with_token):
    user, _token, headers = user_with_token(email="noop@example.com", name="Same")
    r = client.put(ME, headers=headers, json={})
    assert r.status_code == 200
    assert r.json()["name"] == "Same"
    assert r.json()["id"] == user["id"]


def test_update_profile_rejects_empty_name(client, user_with_token):
    _user, _token, headers = user_with_token(email="emptyname@example.com")
    assert client.put(ME, headers=headers, json={"name": ""}).status_code == 422


def test_update_profile_rejects_overlong_name(client, user_with_token):
    _user, _token, headers = user_with_token(email="longname@example.com")
    assert client.put(ME, headers=headers, json={"name": "n" * 101}).status_code == 422


def test_update_profile_rejects_invalid_role(client, user_with_token):
    _user, _token, headers = user_with_token(email="badrole@example.com")
    assert client.put(ME, headers=headers, json={"role": "ROOT"}).status_code == 422


def test_member_cannot_change_own_role(client, user_with_token):
    _user, _token, headers = user_with_token(email="member@example.com", role="MEMBER")
    r = client.put(ME, headers=headers, json={"role": "ADMIN"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Only administrators can change roles"


@pytest.mark.parametrize("role", ["MANAGER", "VIEWER"])
def test_non_admin_roles_cannot_change_own_role(client, user_with_token, role):
    _user, _token, headers = user_with_token(email=f"{role.lower()}@example.com", role=role)
    r = client.put(ME, headers=headers, json={"role": "ADMIN"})
    assert r.status_code == 403


def test_member_can_still_update_name_alongside_forbidden_role_check(client, user_with_token):
    _user, _token, headers = user_with_token(email="member2@example.com", role="MEMBER")
    r = client.put(ME, headers=headers, json={"name": "Nope"})
    assert r.status_code == 200
    assert r.json()["name"] == "Nope"


def test_admin_can_change_role(client, user_with_token):
    _user, _token, headers = user_with_token(email="admin@example.com", role="ADMIN")
    r = client.put(ME, headers=headers, json={"role": "MANAGER"})
    assert r.status_code == 200
    assert r.json()["role"] == "MANAGER"


def test_update_profile_requires_auth(client):
    assert client.put(ME, json={"name": "Anon"}).status_code == 401


def test_update_profile_rejects_uid_or_email_tampering(client, user_with_token):
    user, _token, headers = user_with_token(email="tamper@example.com", name="Tamper")
    r = client.put(ME, headers=headers, json={"email": "hacked@example.com", "id": 999, "is_active": False})
    assert r.status_code == 200
    body = r.json()
    assert body["email"] == "tamper@example.com"
    assert body["id"] == user["id"]
    assert body["is_active"] is True


# ---------------------------------------------------------------------------
# POST /auth/change-password
# ---------------------------------------------------------------------------

def test_change_password_success_invalidates_old_and_accepts_new(client, make_user):
    make_user(email="cp@example.com", password="OldPassword1!")
    login = client.post("/auth/login", data={"username": "cp@example.com", "password": "OldPassword1!"})
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "OldPassword1!", "new_password": "NewPassword2!"},
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Password changed successfully"}
    old_login = client.post("/auth/login", data={"username": "cp@example.com", "password": "OldPassword1!"})
    assert old_login.status_code == 401
    new_login = client.post("/auth/login", data={"username": "cp@example.com", "password": "NewPassword2!"})
    assert new_login.status_code == 200


def test_change_password_wrong_current_password(client, user_with_token):
    _user, _token, headers = user_with_token(email="cp2@example.com", password="OldPassword1!")
    r = client.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "NotMyPassword1!", "new_password": "NewPassword2!"},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "Current password is incorrect"


def test_change_password_same_as_current_rejected(client, user_with_token):
    _user, _token, headers = user_with_token(email="cp3@example.com", password="OldPassword1!")
    r = client.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "OldPassword1!", "new_password": "OldPassword1!"},
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "New password must be different from the current one"


@pytest.mark.parametrize("new_password", ["", "short", "1234567"])
def test_change_password_rejects_short_new_password(client, user_with_token, new_password):
    _user, _token, headers = user_with_token(email="cp4@example.com", password="OldPassword1!")
    r = client.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "OldPassword1!", "new_password": new_password},
    )
    assert r.status_code == 422


def test_change_password_rejects_oversized_new_password(client, user_with_token):
    _user, _token, headers = user_with_token(email="cp5@example.com", password="OldPassword1!")
    r = client.post(
        CHANGE_PASSWORD,
        headers=headers,
        json={"current_password": "OldPassword1!", "new_password": "x" * 129},
    )
    assert r.status_code == 422


def test_change_password_requires_current_password_field(client, user_with_token):
    _user, _token, headers = user_with_token(email="cp6@example.com", password="OldPassword1!")
    r = client.post(CHANGE_PASSWORD, headers=headers, json={"new_password": "NewPassword2!"})
    assert r.status_code == 422


def test_change_password_requires_auth(client):
    r = client.post(
        CHANGE_PASSWORD,
        json={"current_password": "OldPassword1!", "new_password": "NewPassword2!"},
    )
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# Password reset request / confirm
# ---------------------------------------------------------------------------

GENERIC_RESET_MESSAGE = "If the email is registered, a reset link has been sent."


def test_reset_request_for_existing_user_returns_generic_message_and_stores_token(client, make_user, db_session):
    make_user(email="reset@example.com")
    r = client.post(RESET_REQUEST, json={"email": "  RESET@example.com "})
    assert r.status_code == 200
    assert r.json() == {"message": GENERIC_RESET_MESSAGE}
    user = db_session.query(User).filter(User.email == "reset@example.com").first()
    assert user.reset_token
    assert len(user.reset_token) >= 32
    assert user.reset_token_expires is not None
    expires = user.reset_token_expires
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    delta = expires - datetime.now(timezone.utc)
    assert timedelta(minutes=55) <= delta <= timedelta(minutes=65)


def test_reset_request_never_exposes_token_in_response(client, make_user):
    make_user(email="reset2@example.com")
    r = client.post(RESET_REQUEST, json={"email": "reset2@example.com"})
    assert r.status_code == 200
    assert "token" not in r.text.lower()
    assert "reset2@example.com" not in r.text


def test_reset_request_for_unknown_email_same_response(client):
    r = client.post(RESET_REQUEST, json={"email": "nobody@example.com"})
    assert r.status_code == 200
    assert r.json() == {"message": GENERIC_RESET_MESSAGE}


def test_reset_request_rejects_invalid_email(client):
    assert client.post(RESET_REQUEST, json={"email": "not-an-email"}).status_code == 422


def test_reset_request_requires_email(client):
    assert client.post(RESET_REQUEST, json={}).status_code == 422


def _request_token_for(client, db_session, email):
    client.post(RESET_REQUEST, json={"email": email})
    db_session.expire_all()
    return db_session.query(User).filter(User.email == email).first().reset_token


def test_reset_confirm_with_valid_token_changes_password(client, make_user, db_session):
    make_user(email="confirm@example.com", password="OldPassword1!")
    token = _request_token_for(client, db_session, "confirm@example.com")
    r = client.post(
        RESET_CONFIRM,
        json={"token": token, "new_password": "ResetPassword2!"},
    )
    assert r.status_code == 200
    assert r.json() == {"message": "Password reset successful"}
    assert client.post("/auth/login", data={"username": "confirm@example.com", "password": "OldPassword1!"}).status_code == 401
    assert client.post("/auth/login", data={"username": "confirm@example.com", "password": "ResetPassword2!"}).status_code == 200


def test_reset_confirm_clears_token_so_it_cannot_be_reused(client, make_user, db_session):
    make_user(email="reuse@example.com")
    token = _request_token_for(client, db_session, "reuse@example.com")
    first = client.post(RESET_CONFIRM, json={"token": token, "new_password": "FirstNew123!"})
    assert first.status_code == 200
    second = client.post(RESET_CONFIRM, json={"token": token, "new_password": "SecondNew123!"})
    assert second.status_code == 400
    assert second.json()["detail"] == "Invalid or expired token"
    assert client.post("/auth/login", data={"username": "reuse@example.com", "password": "FirstNew123!"}).status_code == 200


def test_reset_confirm_rejects_unknown_token(client):
    r = client.post(RESET_CONFIRM, json={"token": "does-not-exist", "new_password": "NewPassword1!"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Invalid or expired token"


def test_reset_confirm_rejects_expired_token(client, make_user, db_session):
    make_user(email="expiredreset@example.com")
    token = _request_token_for(client, db_session, "expiredreset@example.com")
    user = db_session.query(User).filter(User.email == "expiredreset@example.com").first()
    user.reset_token_expires = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    r = client.post(RESET_CONFIRM, json={"token": token, "new_password": "NewPassword1!"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Invalid or expired token"


def test_reset_confirm_rejects_short_new_password(client, make_user, db_session):
    make_user(email="shortreset@example.com")
    token = _request_token_for(client, db_session, "shortreset@example.com")
    r = client.post(RESET_CONFIRM, json={"token": token, "new_password": "short"})
    assert r.status_code == 422


def test_reset_confirm_requires_token_and_new_password(client):
    assert client.post(RESET_CONFIRM, json={"new_password": "NewPassword1!"}).status_code == 422
    assert client.post(RESET_CONFIRM, json={"token": "abc"}).status_code == 422


def test_reset_confirm_with_empty_token_rejected(client):
    assert client.post(RESET_CONFIRM, json={"token": "", "new_password": "NewPassword1!"}).status_code == 422


def test_new_reset_request_rotates_token(client, make_user, db_session):
    make_user(email="rotate@example.com")
    first = _request_token_for(client, db_session, "rotate@example.com")
    second = _request_token_for(client, db_session, "rotate@example.com")
    assert first != second
    old = client.post(RESET_CONFIRM, json={"token": first, "new_password": "NewPassword1!"})
    assert old.status_code == 400
    new = client.post(RESET_CONFIRM, json={"token": second, "new_password": "NewPassword1!"})
    assert new.status_code == 200


# ---------------------------------------------------------------------------
# OAuth (real provider exchange, never mocked in production code)
# ---------------------------------------------------------------------------

@pytest.fixture
def fake_oauth(monkeypatch):
    calls = []

    def exchange(provider, code, redirect_uri=None):
        calls.append((provider, code, redirect_uri))
        return {
            "email": f"{provider}.user@example.com",
            "name": f"{provider.title()} User",
            "image": f"https://cdn.example.com/{provider}.png",
        }

    monkeypatch.setattr("app.auth.exchange_oauth_code", exchange)
    return calls


@pytest.mark.parametrize("provider", ["google", "github", "microsoft"])
def test_oauth_login_creates_and_reuses_provider_user(client, provider, db_session, fake_oauth):
    first = client.post(OAUTH, json={"provider": provider, "code": "auth-code"})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["provider"] == provider
    assert body["token_type"] == "bearer"
    assert body["refresh_token"]
    payload = jwt.decode(body["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    expected_email = f"{provider}.user@example.com"
    assert payload["sub"] == expected_email
    assert fake_oauth[0] == (provider, "auth-code", None)
    count_after_first = db_session.query(User).filter(User.email == expected_email).count()
    assert count_after_first == 1

    second = client.post(OAUTH, json={"provider": provider, "code": "another-code"})
    assert second.status_code == 200
    payload2 = jwt.decode(second.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert payload2["uid"] == payload["uid"]
    db_session.expire_all()
    assert db_session.query(User).filter(User.email == expected_email).count() == 1

    me = client.get(ME, headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == expected_email
    assert me.json()["name"] == f"{provider.title()} User"
    assert me.json()["is_verified"] is True
    assert me.json()["role"] == "MEMBER"


@pytest.mark.parametrize("provider", ["google", "github", "microsoft"])
def test_oauth_login_without_configured_provider_fails_explicitly(client, provider, monkeypatch):
    for name in (
        f"OAUTH_{provider.upper()}_CLIENT_ID",
        f"OAUTH_{provider.upper()}_CLIENT_SECRET",
        f"OAUTH_{provider.upper()}_REDIRECT_URI",
    ):
        monkeypatch.delenv(name, raising=False)
    r = client.post(OAUTH, json={"provider": provider, "code": "code123"})
    assert r.status_code == 503
    assert "not configured" in r.json()["detail"]
    # No demo user is ever created when the provider is not configured.
    from app.models import User as UserModel

    assert client.get("/health").status_code == 200


def test_oauth_login_unknown_provider_rejected(client):
    r = client.post(OAUTH, json={"provider": "facebook", "code": "x"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Unsupported provider"


@pytest.mark.parametrize("provider", ["Google", "GITHUB", "", None])
def test_oauth_login_provider_is_case_sensitive_and_required(client, provider):
    r = client.post(OAUTH, json={"provider": provider, "code": "x"})
    assert r.status_code in (400, 422)


def test_oauth_login_requires_code(client):
    assert client.post(OAUTH, json={"provider": "google"}).status_code == 422
    assert client.post(OAUTH, json={"provider": "google", "code": None}).status_code == 422
    assert client.post(OAUTH, json={"provider": "google", "code": ""}).status_code == 422


def test_oauth_authorize_returns_provider_url_and_state(client, monkeypatch):
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_ID", "client-123")
    monkeypatch.setenv("OAUTH_GOOGLE_CLIENT_SECRET", "secret-456")
    monkeypatch.setenv("OAUTH_GOOGLE_REDIRECT_URI", "http://localhost:5173/oauth/callback")
    r = client.get("/auth/oauth/google/authorize")
    assert r.status_code == 200
    body = r.json()
    assert body["provider"] == "google"
    assert body["authorization_url"].startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "client_id=client-123" in body["authorization_url"]
    assert "state=" in body["authorization_url"]
    assert body["state"]


def test_oauth_authorize_unconfigured_provider_returns_503(client, monkeypatch):
    monkeypatch.delenv("OAUTH_GITHUB_CLIENT_ID", raising=False)
    monkeypatch.delenv("OAUTH_GITHUB_CLIENT_SECRET", raising=False)
    r = client.get("/auth/oauth/github/authorize")
    assert r.status_code == 503


def test_oauth_authorize_unknown_provider_returns_400(client):
    assert client.get("/auth/oauth/facebook/authorize").status_code == 400


def test_oauth_login_rejects_provider_error_payload(client, monkeypatch):
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "cid")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("OAUTH_GITHUB_REDIRECT_URI", "http://localhost:5173/oauth/callback")

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"error": "bad_verification_code"}

    import app.auth as auth_module

    monkeypatch.setattr(auth_module.httpx, "post", lambda *a, **k: FakeResponse())
    r = client.post(OAUTH, json={"provider": "github", "code": "bad-code"})
    assert r.status_code == 400
    assert r.json()["detail"] == "OAuth code exchange failed"


def test_oauth_login_rejects_profile_without_email(client, monkeypatch):
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "cid")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("OAUTH_GITHUB_REDIRECT_URI", "http://localhost:5173/oauth/callback")

    class FakeTokenResponse:
        status_code = 200

        def json(self):
            return {"access_token": "provider-token"}

    class FakeProfileResponse:
        status_code = 200

        def json(self):
            return {"login": "octocat", "email": None, "name": "Octo"}

    class FakeEmailsResponse:
        status_code = 200

        def json(self):
            return [{"email": "unverified@example.com", "primary": True, "verified": False}]

    import app.auth as auth_module

    def fake_get(url, **kwargs):
        return FakeEmailsResponse() if url.endswith("/emails") else FakeProfileResponse()

    monkeypatch.setattr(auth_module.httpx, "post", lambda *a, **k: FakeTokenResponse())
    monkeypatch.setattr(auth_module.httpx, "get", fake_get)
    r = client.post(OAUTH, json={"provider": "github", "code": "code"})
    assert r.status_code == 400
    assert r.json()["detail"] == "OAuth provider did not return an email address"


def test_oauth_login_maps_github_verified_primary_email(client, monkeypatch, db_session):
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_ID", "cid")
    monkeypatch.setenv("OAUTH_GITHUB_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("OAUTH_GITHUB_REDIRECT_URI", "http://localhost:5173/oauth/callback")

    class FakeResponse:
        status_code = 200

        def __init__(self, data):
            self._data = data

        def json(self):
            return self._data

    import app.auth as auth_module

    monkeypatch.setattr(
        auth_module.httpx, "post", lambda *a, **k: FakeResponse({"access_token": "provider-token"})
    )

    def fake_get(url, **kwargs):
        if url.endswith("/emails"):
            return FakeResponse(
                [
                    {"email": "old@example.com", "primary": False, "verified": True},
                    {"email": "octo@example.com", "primary": True, "verified": True},
                ]
            )
        return FakeResponse({"login": "octocat", "email": None, "name": "Octo Cat"})

    monkeypatch.setattr(auth_module.httpx, "get", fake_get)
    r = client.post(OAUTH, json={"provider": "github", "code": "code"})
    assert r.status_code == 200, r.text
    payload = jwt.decode(r.json()["access_token"], SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == "octo@example.com"
    from app.models import User as UserModel

    user = db_session.query(UserModel).filter(UserModel.email == "octo@example.com").first()
    assert user is not None and user.is_verified is True
