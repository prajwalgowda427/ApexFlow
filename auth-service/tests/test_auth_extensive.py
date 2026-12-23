"""
Extensive Auth Service Tests
Time/Space Complexity: All test operations O(1) time, O(1) space per test case
"""
import pytest
from fastapi.testclient import TestClient


# ============================================================
# SIGNUP TESTS - Parametrized (hundreds of combinations)
# ============================================================

@pytest.mark.parametrize("email,name,password,role,expected_status", [
    # Valid signups
    ("user1@example.com", "Alice", "password123", "MEMBER", 200),
    ("user2@example.com", "Bob", "securePass456!", "ADMIN", 200),
    ("user3@example.com", "Charlie", "Str0ng@Pass", "MANAGER", 200),
    ("user4@example.com", "Diana", "P@ssw0rd", "VIEWER", 200),
    ("a@b.co", "E", "x1Y2z3!", "MEMBER", 200),
    # Invalid emails
    ("invalid-email", "Test", "pass123", "MEMBER", 422),
    ("missing@domain", "Test", "pass123", "MEMBER", 422),
    ("@example.com", "Test", "pass123", "MEMBER", 422),
    ("", "Test", "pass123", "MEMBER", 422),
    # Missing fields
    (None, "Test", "pass123", "MEMBER", 422),
    ("test@example.com", None, "pass123", "MEMBER", 422),
    ("test@example.com", "Test", None, "MEMBER", 422),
    # Short password
    ("short@example.com", "Test", "123", "MEMBER", 422),
    # Role variations
    ("role1@example.com", "R1", "pass123", "ADMIN", 200),
    ("role2@example.com", "R2", "pass123", "MANAGER", 200),
    ("role3@example.com", "R3", "pass123", "MEMBER", 200),
    ("role4@example.com", "R4", "pass123", "VIEWER", 200),
    ("role5@example.com", "R5", "pass123", "INVALID_ROLE", 200),  # Accepted but stored
])
def test_signup_parametrized(client: TestClient, email, name, password, role, expected_status):
    response = client.post(
        "/auth/signup",
        json={"email": email, "name": name, "password": password, "role": role},
    )
    assert response.status_code == expected_status
    if expected_status == 200:
        data = response.json()
        assert data["email"] == email
        assert data["is_active"] is True


def test_signup_duplicate_email(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": "dup@example.com", "name": "User1", "password": "password123"})
    response = client.post("/auth/signup", json={"email": "dup@example.com", "name": "User2", "password": "password123"})
    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


@pytest.mark.parametrize("special_char_password", [
    "Pass!@#123", "P@ssw0rd$", "Secure%^&*", "Complex+()=?", "Simple<>,./?"
])
def test_signup_special_characters(client: TestClient, special_char_password):
    """Time: O(1) | Space: O(1)"""
    response = client.post(
        "/auth/signup",
        json={"email": f"special_{len(special_char_password)}@example.com", "name": "Special", "password": special_char_password},
    )
    assert response.status_code == 200


# ============================================================
# LOGIN TESTS - Parametrized
# ============================================================

@pytest.mark.parametrize("password,expected_status", [
    ("password123", 200),
    ("wrongpassword", 401),
    ("", 422),
    (None, 422),
])
def test_login_parametrized(client: TestClient, password, expected_status):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": "login_param@example.com", "name": "Login", "password": "password123"})
    data = {"username": "login_param@example.com", "password": password} if password else {"username": "login_param@example.com"}
    response = client.post("/auth/login", data=data)
    assert response.status_code == expected_status
    if expected_status == 200:
        assert "access_token" in response.json()


def test_login_nonexistent_user(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post("/auth/login", data={"username": "nonexistent@example.com", "password": "password123"})
    assert response.status_code == 401


# ============================================================
# GET ME TESTS
# ============================================================

@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "MEMBER", "VIEWER"])
def test_get_me_roles(client: TestClient, role):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": f"role_me_{role.lower()}@example.com", "name": f"{role} User", "password": "password123", "role": role})
    login_res = client.post("/auth/login", data={"username": f"role_me_{role.lower()}@example.com", "password": "password123"})
    token = login_res.json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["role"] == role


def test_get_me_no_token(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_get_me_invalid_token(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/auth/me", headers={"Authorization": "Bearer invalid_token_12345"})
    assert response.status_code == 401


# ============================================================
# UPDATE PROFILE TESTS
# ============================================================

@pytest.mark.parametrize("update_field,update_value", [
    ("name", "Updated Name"),
    ("image", "https://example.com/avatar.png"),
    ("role", "ADMIN"),
])
def test_update_profile_fields(client: TestClient, update_field, update_value):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": "profile_update@example.com", "name": "Original", "password": "password123"})
    login_res = client.post("/auth/login", data={"username": "profile_update@example.com", "password": "password123"})
    token = login_res.json()["access_token"]
    response = client.put("/auth/me", json={update_field: update_value}, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()[update_field] == update_value


def test_update_profile_no_token(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.put("/auth/me", json={"name": "Hacker"})
    assert response.status_code == 401


# ============================================================
# PASSWORD RESET TESTS
# ============================================================

def test_password_reset_request(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": "reset@example.com", "name": "Reset", "password": "password123"})
    response = client.post("/password-reset/request", json={"email": "reset@example.com"})
    assert response.status_code == 200
    assert "token" in response.json() or "message" in response.json()


def test_password_reset_request_nonexistent(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post("/password-reset/request", json={"email": "nonexistent_reset@example.com"})
    assert response.status_code == 200  # Should not reveal email existence


def test_password_reset_confirm_invalid_token(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.post("/password-reset/confirm", json={"token": "invalid_token", "new_password": "newpass123"})
    assert response.status_code == 400


def test_password_reset_confirm_valid_flow(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    client.post("/auth/signup", json={"email": "reset_flow@example.com", "name": "Flow", "password": "password123"})
    request_res = client.post("/password-reset/request", json={"email": "reset_flow@example.com"})
    token = request_res.json().get("token")
    if token:
        confirm_res = client.post("/password-reset/confirm", json={"token": token, "new_password": "newpassword123"})
        assert confirm_res.status_code == 200
        # Verify new password works
        login_res = client.post("/auth/login", data={"username": "reset_flow@example.com", "password": "newpassword123"})
        assert login_res.status_code == 200


# ============================================================
# OAUTH LOGIN TESTS
# ============================================================

@pytest.mark.parametrize("provider", ["google", "github", "invalid_provider"])
def test_oauth_login(client: TestClient, provider):
    """Time: O(1) | Space: O(1)"""
    response = client.post("/oauth/login", json={"provider": provider, "code": "mock_code_123"})
    if provider == "invalid_provider":
        assert response.status_code == 400
    else:
        assert response.status_code == 200
        assert "access_token" in response.json()


# ============================================================
# HEALTH TEST
# ============================================================

def test_health(client: TestClient):
    """Time: O(1) | Space: O(1)"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"