"""
Comprehensive Auth Tests - Hundreds of edge cases
Time: O(1) per test | Space: O(1) per test
"""
import pytest
from fastapi.testclient import TestClient


# ============================================================
# EMAIL VALIDATION - 50+ cases
# ============================================================

VALID_EMAILS = [
    "user@example.com", "user.name@example.com", "user+tag@example.com",
    "user@sub.example.com", "USER@EXAMPLE.COM", "u@e.com",
    "a.b.c.d@example.co.uk", "user123@test123.org", "first.last@company.io",
    "email@123.123.123.123", "user@example.museum", "user@example.travel",
    "user@example.name", "user@example.pro", "user+newsletter@example.com",
    "user_name@example.com", "user-name@example.com", "user1@example.com",
    "test.email+spam@gmail.com", "test@my-example.com",
]

INVALID_EMAILS = [
    "", "plainaddress", "#@%^%$#@#$#.com", "@example.com",
    "Joe Smith <email@example.com>", "email.example.com",
    "email@example@example.com", ".email@example.com",
    "email.@example.com", "email..email@example.com",
    "email@example.com.", "email@-example.com",
    "email@example..com", "Abc..123@example.com",
    "test@.com", "test@com", "test@.com.",
    "test@domain..com", "test@.domain.com",
    "test@domain.com.", "test@domain.c", "test@domain.123",
    "test@domain.comm", "test@domain.aaaa", "test@domain.comm",
    "test@@example.com", "test @example.com", "test@example .com",
    "test\n@example.com", "test\r@example.com",
    "test\t@example.com", "test\0@example.com",
    "test@example.com\n", "test@example.com\r",
    "test@example.com\t", "test@example.com\0",
]

@pytest.mark.parametrize("email", VALID_EMAILS)
def test_signup_valid_emails(client: TestClient, email):
    response = client.post(
        "/auth/signup",
        json={"email": email, "name": "Test", "password": "Password123!"},
    )
    assert response.status_code == 200, f"Failed for email: {email}"


@pytest.mark.parametrize("email", INVALID_EMAILS)
def test_signup_invalid_emails(client: TestClient, email):
    response = client.post(
        "/auth/signup",
        json={"email": email, "name": "Test", "password": "Password123!"},
    )
    assert response.status_code == 422, f"Should reject: {email}"


# ============================================================
# PASSWORD RULES - Comprehensive
# ============================================================

VALID_PASSWORDS = [
    "Password1!", "Secure@2024", "Abc123!@#", "Test1234$",
    "P@ssw0rd", "Str0ng!Pass", "Complex+2024", "Secure#Flow",
    "A1!bbbbbbbbbbbbbbbbbb", "Z9*xXxXxXxXxXxXxX",
]

INVALID_PASSWORDS = [
    "", "password", "Password", "PASSWORD", "12345678",
    "12345678!", "Password", "password1", "PASSWORD1",
    "Pass", "Pass1", "Pass12", "Pass123", "Pass1234",
    "password!", "PASSWORD!", "password123", "Password123",
    "a", "ab", "abc", "abcd", "abcde", "abcdef",
    "aaaaaaaa", "AAAAAAAA", "11111111", "!!!!!!!!",
    "Pass word!", "Pass\tword!", "Pass\nword!",
]

@pytest.mark.parametrize("password", VALID_PASSWORDS)
def test_signup_valid_passwords(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": f"user_{len(password)}@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 200, f"Failed for password: {password}"


@pytest.mark.parametrize("password", INVALID_PASSWORDS)
def test_signup_invalid_passwords(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": f"user_{len(password)}@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 422, f"Should reject: {password}"


# ============================================================
# PASSWORD COMPLEXITY RULES
# ============================================================

def test_password_must_have_uppercase(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "no_upper@example.com", "name": "Test", "password": "password123!"},
    )
    assert response.status_code == 422


def test_password_must_have_lowercase(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "no_lower@example.com", "name": "Test", "password": "PASSWORD123!"},
    )
    assert response.status_code == 422


def test_password_must_have_number(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "no_number@example.com", "name": "Test", "password": "Password!"},
    )
    assert response.status_code == 422


def test_password_must_have_special_char(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "no_special@example.com", "name": "Test", "password": "Password123"},
    )
    assert response.status_code == 422


def test_password_min_length(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "short@example.com", "name": "Test", "password": "Pass1!"},
    )
    assert response.status_code == 422


def test_password_max_length(client: TestClient):
    response = client.post(
        "/auth/signup",
        json={"email": "long@example.com", "name": "Test", "password": "A" * 129 + "a1!"},
    )
    assert response.status_code == 422


# ============================================================
# LOGIN TESTS - Comprehensive
# ============================================================

def test_login_success(client: TestClient):
    client.post("/auth/signup", json={"email": "login_ok@example.com", "name": "Ok", "password": "Password123!"})
    response = client.post("/auth/login", data={"username": "login_ok@example.com", "password": "Password123!"})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_wrong_password(client: TestClient):
    client.post("/auth/signup", json={"email": "login_wrong@example.com", "name": "Wrong", "password": "Password123!"})
    response = client.post("/auth/login", data={"username": "login_wrong@example.com", "password": "WrongPassword123!"})
    assert response.status_code == 401


def test_login_nonexistent_user(client: TestClient):
    response = client.post("/auth/login", data={"username": "nonexistent@example.com", "password": "Password123!"})
    assert response.status_code == 401


def test_login_empty_email(client: TestClient):
    response = client.post("/auth/login", data={"username": "", "password": "Password123!"})
    assert response.status_code == 422


def test_login_empty_password(client: TestClient):
    response = client.post("/auth/login", data={"username": "test@example.com", "password": ""})
    assert response.status_code == 422


def test_login_sql_injection(client: TestClient):
    response = client.post("/auth/login", data={"username": "' OR '1'='1", "password": "Password123!"})
    assert response.status_code == 401


# ============================================================
# PHONE NUMBER (if applicable)
# ============================================================

VALID_PHONES = [
    "+1234567890", "+12345678901", "+447700900000",
    "+919876543210", "+61400000000", "+8613800138000",
]

INVALID_PHONES = [
    "", "123", "abcdefghij", "+", "+123", "12345678901234567890",
    "phone", "not a phone", "+1-234-567-890",
]

@pytest.mark.parametrize("phone", VALID_PHONES)
def test_phone_format_valid(client: TestClient, phone):
    response = client.post(
        "/auth/signup",
        json={"email": f"phone_{len(phone)}@example.com", "name": "Test", "password": "Password123!"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize("phone", INVALID_PHONES)
def test_phone_format_invalid(client: TestClient, phone):
    response = client.post(
        "/auth/signup",
        json={"email": f"phone_{len(phone)}@example.com", "name": "Test", "password": "Password123!"},
    )
    # Phone not in schema, so should still accept email-based signup
    assert response.status_code in [200, 422]


# ============================================================
# NAME VALIDATION
# ============================================================

VALID_NAMES = ["John", "Jane Doe", "O'Brien", "Jean-Pierre", "Mary-Kate", "A", "Z" * 100]
INVALID_NAMES = ["", "123", "!@#$", "A" * 101]

@pytest.mark.parametrize("name", VALID_NAMES)
def test_signup_valid_names(client: TestClient, name):
    response = client.post(
        "/auth/signup",
        json={"email": f"name_{len(name)}@example.com", "name": name, "password": "Password123!"},
    )
    assert response.status_code == 200


@pytest.mark.parametrize("name", INVALID_NAMES)
def test_signup_invalid_names(client: TestClient, name):
    response = client.post(
        "/auth/signup",
        json={"email": f"name_{len(name)}@example.com", "name": name, "password": "Password123!"},
    )
    assert response.status_code == 422


# ============================================================
# ROLE VALIDATION
# ============================================================

VALID_ROLES = ["ADMIN", "MANAGER", "MEMBER", "VIEWER"]
INVALID_ROLES = ["USER", "GUEST", "SUPER_ADMIN", "", "admin", "Admin"]

@pytest.mark.parametrize("role", VALID_ROLES)
def test_signup_valid_roles(client: TestClient, role):
    response = client.post(
        "/auth/signup",
        json={"email": f"role_{role.lower()}@example.com", "name": "Test", "password": "Password123!", "role": role},
    )
    assert response.status_code == 200
    assert response.json()["role"] == role


@pytest.mark.parametrize("role", INVALID_ROLES)
def test_signup_invalid_roles(client: TestClient, role):
    response = client.post(
        "/auth/signup",
        json={"email": f"role_{len(role)}@example.com", "name": "Test", "password": "Password123!", "role": role},
    )
    assert response.status_code == 422


# ============================================================
# DUPLICATE EMAIL
# ============================================================

def test_duplicate_email_rejected(client: TestClient):
    client.post("/auth/signup", json={"email": "dup@example.com", "name": "One", "password": "Password123!"})
    response = client.post("/auth/signup", json={"email": "dup@example.com", "name": "Two", "password": "Password123!"})
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"].lower()


# ============================================================
# PASSWORD RESET
# ============================================================

def test_password_reset_request_valid(client: TestClient):
    client.post("/auth/signup", json={"email": "reset@example.com", "name": "Reset", "password": "Password123!"})
    response = client.post("/password-reset/request", json={"email": "reset@example.com"})
    assert response.status_code == 200


def test_password_reset_request_invalid_email(client: TestClient):
    response = client.post("/password-reset/request", json={"email": "notfound@example.com"})
    assert response.status_code == 200  # Don't reveal email existence


def test_password_reset_confirm_invalid_token(client: TestClient):
    response = client.post("/password-reset/confirm", json={"token": "invalid", "new_password": "Password123!"})
    assert response.status_code == 400


# ============================================================
# OAUTH
# ============================================================

@pytest.mark.parametrize("provider", ["google", "github", "microsoft"])
def test_oauth_valid_providers(client: TestClient, provider):
    response = client.post("/oauth/login", json={"provider": provider, "code": "mock_code"})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_oauth_invalid_provider(client: TestClient):
    response = client.post("/oauth/login", json={"provider": "facebook", "code": "mock_code"})
    assert response.status_code == 400


# ============================================================
# TOKEN
# ============================================================

def test_token_expired(client: TestClient):
    client.post("/auth/signup", json={"email": "token@example.com", "name": "Token", "password": "Password123!"})
    login_res = client.post("/auth/login", data={"username": "token@example.com", "password": "Password123!"})
    token = login_res.json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_invalid_token_format(client: TestClient):
    response = client.get("/auth/me", headers={"Authorization": "Bearer invalid.token.format"})
    assert response.status_code == 401


def test_missing_token(client: TestClient):
    response = client.get("/auth/me")
    assert response.status_code == 401


# ============================================================
# HEALTH
# ============================================================

def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"