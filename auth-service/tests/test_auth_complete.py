"""
Complete Auth Tests - Every field, every validation, every edge case
Time: O(1) per test | Space: O(1) per test

These tests pin the *actual* auth-service contract:
* password policy is length-only (8..128 characters),
* names are length-checked only (1..100 after validation, then trimmed),
* only administrators may change roles via PUT /auth/me,
* password-reset and OAuth routes live under /auth.
"""
import pytest
from fastapi.testclient import TestClient


class TestSignup:
    """Every signup field tested"""

    @pytest.mark.parametrize("email", [
        "a@b.com", "user@example.com", "user.name@domain.co.uk",
        "user+tag@example.org", "USER@EXAMPLE.COM", "test@sub.domain.io",
        "first.last+newsletter@gmail.com", "user123@test123.net",
    ])
    def test_valid_email(self, client, email):
        r = client.post("/auth/signup", json={"email": email, "name": "Test", "password": "Password123!"})
        assert r.status_code == 200

    @pytest.mark.parametrize("email", [
        "", "plain", "@example.com", "user@", "user@.com",
        "user@domain..com", "user..name@example.com",
        "user name@example.com", "user@exa mple.com",
        "user@example.com\n", "user@example.com\r",
        "user@@example.com", "test@.com", "test@com",
    ])
    def test_invalid_email(self, client, email):
        r = client.post("/auth/signup", json={"email": email, "name": "Test", "password": "Password123!"})
        assert r.status_code == 422

    @pytest.mark.parametrize("name", [
        "John", "Jane Doe", "O'Brien", "Jean-Pierre",
        "Mary-Kate", "A", "Z" * 100, "a\u00e9a\u00e9a, a\u00e9", "U.O-U.O_",
    ])
    def test_valid_name(self, client, name):
        r = client.post("/auth/signup", json={"email": f"user_{len(name)}@example.com", "name": name, "password": "Password123!"})
        assert r.status_code == 200

    @pytest.mark.parametrize("name", ["", "A" * 101, None])
    def test_invalid_name(self, client, name):
        r = client.post("/auth/signup", json={"email": f"user_{len(str(name))}@example.com", "name": name, "password": "Password123!"})
        assert r.status_code == 422

    @pytest.mark.parametrize("password", [
        "Password1!", "Secure@2024", "Abc123!@#", "P@ssw0rd",
        "Str0ng!Pass", "Complex+2024", "Z9*xXxXxXxXxXxXxX",
    ])
    def test_valid_password(self, client, password):
        r = client.post("/auth/signup", json={"email": f"user_{len(password)}@example.com", "name": "Test", "password": password})
        assert r.status_code == 200

    @pytest.mark.parametrize("password", [
        "", "Pass", "Pass1", "Pass12", "Pass123",  # shorter than 8 characters
        "a" * 129 + "a1!",                        # longer than 128 characters
    ])
    def test_invalid_password(self, client, password):
        r = client.post("/auth/signup", json={"email": f"user_{len(password)}@example.com", "name": "Test", "password": password})
        assert r.status_code == 422

    @pytest.mark.parametrize("password", [
        "password", "Password", "PASSWORD", "12345678", "12345678!",
        "password!", "PASSWORD!", "password123", "Password123",
        "Pass word!", "Pass\tword!",
    ])
    def test_long_but_simple_password_is_accepted_known_limitation(self, client, password):
        # The server only enforces 8..128 characters; composition rules are UI copy.
        r = client.post(
            "/auth/signup",
            json={"email": f"simple_{len(password)}@example.com", "name": "Test", "password": password},
        )
        assert r.status_code == 200

    @pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "MEMBER", "VIEWER"])
    def test_valid_role(self, client, role):
        r = client.post("/auth/signup", json={"email": f"role_{role}@example.com", "name": "Test", "password": "Password123!", "role": role})
        assert r.status_code == 200
        assert r.json()["role"] == role

    @pytest.mark.parametrize("role", ["USER", "GUEST", "SUPER_ADMIN", "", "admin", "Admin", None])
    def test_invalid_role(self, client, role):
        r = client.post("/auth/signup", json={"email": f"role_{len(str(role))}@example.com", "name": "Test", "password": "Password123!", "role": role})
        assert r.status_code == 422

    def test_duplicate_email(self, client):
        client.post("/auth/signup", json={"email": "dup@example.com", "name": "One", "password": "Password123!"})
        r = client.post("/auth/signup", json={"email": "dup@example.com", "name": "Two", "password": "Password123!"})
        assert r.status_code == 400
        assert "already registered" in r.json()["detail"].lower()

    def test_missing_fields(self, client):
        for payload in [
            {"name": "Test", "password": "Password123!"},
            {"email": "a@b.com", "password": "Password123!"},
            {"email": "a@b.com", "name": "Test"},
            {},
        ]:
            r = client.post("/auth/signup", json=payload)
            assert r.status_code == 422


class TestLogin:
    """Every login scenario"""

    def test_valid_login(self, client):
        client.post("/auth/signup", json={"email": "login@example.com", "name": "Test", "password": "Password123!"})
        r = client.post("/auth/login", data={"username": "login@example.com", "password": "Password123!"})
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_wrong_password(self, client):
        client.post("/auth/signup", json={"email": "login@example.com", "name": "Test", "password": "Password123!"})
        r = client.post("/auth/login", data={"username": "login@example.com", "password": "WrongPassword123!"})
        assert r.status_code == 401

    def test_nonexistent_user(self, client):
        r = client.post("/auth/login", data={"username": "none@example.com", "password": "Password123!"})
        assert r.status_code == 401

    @pytest.mark.parametrize("field", ["username", "password"])
    def test_missing_field(self, client, field):
        data = {"username": "a@b.com", "password": "Password123!"}
        del data[field]
        r = client.post("/auth/login", data=data)
        assert r.status_code == 422

    def test_sql_injection(self, client):
        r = client.post("/auth/login", data={"username": "' OR '1'='1", "password": "Password123!"})
        assert r.status_code == 401


class TestProfile:
    """Profile endpoints"""

    def test_get_me(self, client):
        client.post("/auth/signup", json={"email": "me@example.com", "name": "Test", "password": "Password123!"})
        login = client.post("/auth/login", data={"username": "me@example.com", "password": "Password123!"})
        token = login.json()["access_token"]
        r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()["email"] == "me@example.com"

    def test_get_me_no_token(self, client):
        r = client.get("/auth/me")
        assert r.status_code == 401

    def test_get_me_invalid_token(self, client):
        r = client.get("/auth/me", headers={"Authorization": "Bearer invalid"})
        assert r.status_code == 401

    @pytest.mark.parametrize("field,value", [
        ("name", "New Name"), ("image", "https://img.com/a.png"),
    ])
    def test_update_profile(self, client, field, value):
        client.post("/auth/signup", json={"email": "update@example.com", "name": "Old", "password": "Password123!"})
        login = client.post("/auth/login", data={"username": "update@example.com", "password": "Password123!"})
        token = login.json()["access_token"]
        r = client.put("/auth/me", json={field: value}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert r.json()[field] == value

    @pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "MEMBER", "VIEWER"])
    def test_member_cannot_change_own_role(self, client, role):
        client.post("/auth/signup", json={"email": "update_role@example.com", "name": "Old", "password": "Password123!"})
        login = client.post("/auth/login", data={"username": "update_role@example.com", "password": "Password123!"})
        token = login.json()["access_token"]
        r = client.put("/auth/me", json={"role": role}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 403
        assert r.json()["detail"] == "Only administrators can change roles"

    def test_update_no_token(self, client):
        r = client.put("/auth/me", json={"name": "Hack"})
        assert r.status_code == 401


class TestPasswordReset:
    """Password reset flows (mounted under /auth)"""

    def test_request_valid(self, client):
        client.post("/auth/signup", json={"email": "reset@example.com", "name": "Test", "password": "Password123!"})
        r = client.post("/auth/password-reset/request", json={"email": "reset@example.com"})
        assert r.status_code == 200

    def test_request_nonexistent(self, client):
        r = client.post("/auth/password-reset/request", json={"email": "notfound@example.com"})
        assert r.status_code == 200

    def test_confirm_invalid_token(self, client):
        r = client.post("/auth/password-reset/confirm", json={"token": "bad", "new_password": "Password123!"})
        assert r.status_code == 400


class TestOAuth:
    """OAuth providers must be configured; unconfigured providers fail closed."""

    @pytest.mark.parametrize("provider", ["google", "github", "microsoft"])
    def test_unconfigured_provider_returns_503(self, client, provider, monkeypatch):
        for suffix in ("CLIENT_ID", "CLIENT_SECRET", "REDIRECT_URI"):
            monkeypatch.delenv(f"OAUTH_{provider.upper()}_{suffix}", raising=False)
        r = client.post("/auth/oauth/login", json={"provider": provider, "code": "code123"})
        assert r.status_code == 503
        assert "not configured" in r.json()["detail"]

    def test_invalid_provider(self, client):
        r = client.post("/auth/oauth/login", json={"provider": "facebook", "code": "code123"})
        assert r.status_code == 400


class TestHealth:
    def test_health(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

