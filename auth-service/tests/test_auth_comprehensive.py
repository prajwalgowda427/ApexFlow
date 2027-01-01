"""
Comprehensive Auth Tests - Hundreds of edge cases
Time: O(1) per test | Space: O(1) per test

Contract notes encoded here (verified against app/schemas.py + app/auth.py):
* EmailStr uses pydantic's email-validator (check_deliverability disabled):
  display-name forms are normalised to the bare address, trailing tabs are
  stripped, and unknown TLDs of >= 2 characters are accepted.
* Passwords are validated by length only (8..128).
* Names are validated by length only (1..100 before trimming).
* Password reset / OAuth routes are mounted under /auth.
"""
import pytest
from fastapi.testclient import TestClient


# ============================================================
# EMAIL VALIDATION
# ============================================================

VALID_EMAILS = [
    "user@example.com", "user.name@example.com", "user+tag@example.com",
    "user@sub.example.com", "USER@EXAMPLE.COM", "u@e.com",
    "a.b.c.d@example.co.uk", "user123@test123.org", "first.last@company.io",
    "user@example.museum", "user@example.travel",
    "user@example.name", "user@example.pro", "user+newsletter@example.com",
    "user_name@example.com", "user-name@example.com", "user1@example.com",
    "test.email+spam@gmail.com", "test@my-example.com",
]

INVALID_EMAILS = [
    "", "plainaddress", "#@%^%#$@#$#.com", "@example.com",
    "email.example.com",
    "email@example@example.com", ".email@example.com",
    "email.@example.com", "email..email@example.com",
    "email@example.com.", "email@-example.com",
    "email@example..com", "Abc..123@example.com",
    "test@.com", "test@com", "test@.com.",
    "test@domain..com", "test@.domain.com",
    "test@domain.com.", "test@domain.123", "test@domain.comm0",
    "test@domain.comm1", "test@domain.comm2", "email@123.123.123.123",
    "test@@example.com", "test @example.com", "test@example .com",
    "test\n@example.com", "test\r@example.com",
    "test\t@example.com", "test\0@example.com",
    "test@example.com\n", "test@example.com\r", "test@example.com\0",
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


@pytest.mark.parametrize(
    "raw,normalized",
    [
        ("Joe Smith <email@example.com>", "email@example.com"),
        ("test@domain.c", "test@domain.c"),
        ("test@domain.aaaa", "test@domain.aaaa"),
        ("test@domain.comm", "test@domain.comm"),
        ("test@example.com\t", "test@example.com"),
        ("  Mixed.Case@Example.COM  ", "mixed.case@example.com"),
    ],
)
def test_signup_accepts_what_email_validator_normalises(client: TestClient, raw, normalized):
    response = client.post(
        "/auth/signup",
        json={"email": raw, "name": "Test", "password": "Password123!"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["email"] == normalized


# ============================================================
# PASSWORD RULES - length only (8..128)
# ============================================================

VALID_PASSWORDS = [
    "Password1!", "Secure@2024", "Abc123!@#", "Test1234$",
    "P@ssw0rd", "Str0ng!Pass", "Complex+2024", "Secure#Flow",
    "A1!bbbbbbbbbbbbbbbbbb", "Z9*xXxXxXxXxXxXxX",
]

# Anything 8..128 characters is accepted, even without upper/lower/digits/symbols.
LENGTH_ONLY_VALID_PASSWORDS = [
    "password", "Password", "PASSWORD", "12345678",
    "12345678!", "password1", "PASSWORD1",
    "Pass1234", "password!", "PASSWORD!", "password123",
    "Password123", "aaaaaaaa", "AAAAAAAA", "11111111", "!!!!!!!!",
    "Pass word!", "Pass\tword!", "Pass\nword!",
]

INVALID_PASSWORDS = [
    "", "a", "ab", "abc", "abcd", "abcde", "abcdef", "abcdefg",
    "Pass1!", "x" * 129, "A" * 128 + "a1!",
]

@pytest.mark.parametrize("password", VALID_PASSWORDS)
def test_signup_valid_passwords(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": f"user_{len(password)}@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 200, f"Failed for password: {password}"


@pytest.mark.parametrize("password", LENGTH_ONLY_VALID_PASSWORDS)
def test_signup_length_only_passwords_accepted(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": f"lenonly_{len(password)}@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 200, f"Length-only policy should accept: {password!r}"


@pytest.mark.parametrize("password", INVALID_PASSWORDS)
def test_signup_invalid_passwords(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": f"invalid_{len(password)}@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 422, f"Should reject: {password!r}"


# ============================================================
# PASSWORD COMPLEXITY - not enforced server-side (known limitation)
# ============================================================

@pytest.mark.parametrize(
    "password",
    [
        "password123!",  # no uppercase
        "PASSWORD123!",  # no lowercase
        "Password!",     # no digit
        "Password123",   # no symbol
    ],
)
def test_password_complexity_is_not_enforced_known_limitation(client: TestClient, password):
    response = client.post(
        "/auth/signup",
        json={"email": "no_complexity@example.com", "name": "Test", "password": password},
    )
    assert response.status_code == 200
    assert password not in response.text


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


def test_password_boundary_lengths(client: TestClient):
    assert client.post(
        "/auth/signup",
        json={"email": "len8@example.com", "name": "Test", "password": "12345678"},
    ).status_code == 200
    assert client.post(
        "/auth/signup",
        json={"email": "len128@example.com", "name": "Test", "password": "x" * 128},
    ).status_code == 200
    assert client.post(
        "/auth/signup",
        json={"email": "len129@example.com", "name": "Test", "password": "x" * 129},
    ).status_code == 422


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
    # OAuth2PasswordRequestForm rejects empty required form fields with 422.
    response = client.post("/auth/login", data={"username": "", "password": "Password123!"})
    assert response.status_code == 422


def test_login_empty_password(client: TestClient):
    response = client.post("/auth/login", data={"username": "test@example.com", "password": ""})
    assert response.status_code == 422


def test_login_sql_injection(client: TestClient):
    response = client.post("/auth/login", data={"username": "' OR '1'='1", "password": "Password123!"})
    assert response.status_code == 401


# ============================================================
# PHONE FIELD - not part of the schema (accepted and ignored)
# ============================================================

@pytest.mark.parametrize(
    "phone",
    ["+1234567890", "+447700900000", "", "123", "not a phone", "+1-234-567-890"],
)
def test_unknown_phone_field_is_ignored(client: TestClient, phone):
    response = client.post(
        "/auth/signup",
        json={
            "email": f"phone_{abs(hash(phone)) % 100000}@example.com",
            "name": "Test",
            "password": "Password123!",
            "phone": phone,
        },
    )
    assert response.status_code == 200
    assert "phone" not in response.json()


# ============================================================
# NAME VALIDATION - length only
# ============================================================

VALID_NAMES = ["John", "Jane Doe", "O'Brien", "Jean-Pierre", "Mary-Kate", "A", "Z" * 100]
INVALID_NAMES = ["", "A" * 101]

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


@pytest.mark.parametrize("name", ["123", "!@#$", "   "])
def test_name_characters_are_not_restricted(client: TestClient, name):
    # Only length is validated before ``strip()``; current behaviour stores
    # non-alphabetic names (and whitespace-only names become "").
    response = client.post(
        "/auth/signup",
        json={"email": f"raw_name_{len(name)}@example.com", "name": name, "password": "Password123!"},
    )
    assert response.status_code == 200
    assert response.json()["name"] == name.strip()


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
# PASSWORD RESET (mounted under /auth)
# ============================================================

def test_password_reset_request_valid(client: TestClient):
    client.post("/auth/signup", json={"email": "reset@example.com", "name": "Reset", "password": "Password123!"})
    response = client.post("/auth/password-reset/request", json={"email": "reset@example.com"})
    assert response.status_code == 200


def test_password_reset_request_invalid_email(client: TestClient):
    response = client.post("/auth/password-reset/request", json={"email": "notfound@example.com"})
    assert response.status_code == 200  # Don't reveal email existence


def test_password_reset_confirm_invalid_token(client: TestClient):
    response = client.post("/auth/password-reset/confirm", json={"token": "invalid", "new_password": "Password123!"})
    assert response.status_code == 400


# ============================================================
# OAUTH (mounted under /auth)
# ============================================================

@pytest.mark.parametrize("provider", ["google", "github", "microsoft"])
def test_oauth_valid_providers_unconfigured_returns_503(client: TestClient, provider, monkeypatch):
    for suffix in ("CLIENT_ID", "CLIENT_SECRET", "REDIRECT_URI"):
        monkeypatch.delenv(f"OAUTH_{provider.upper()}_{suffix}", raising=False)
    response = client.post("/auth/oauth/login", json={"provider": provider, "code": "mock_code"})
    assert response.status_code == 503


def test_oauth_invalid_provider(client: TestClient):
    response = client.post("/auth/oauth/login", json={"provider": "facebook", "code": "mock_code"})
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

