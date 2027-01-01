"""Hardening tests: refresh-token rotation, logout, audit log, reset delivery."""

import os
import subprocess
import sys

import pytest
from jose import jwt

from app.auth import ALGORITHM, SECRET_KEY
from app.models import AuditLog, RefreshToken, User
from app import email as email_module


def _login_body(client, email, password="Password123!"):
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_login_returns_access_and_refresh_tokens(make_user, client):
    make_user(email="tokens@example.com")
    body = _login_body(client, "tokens@example.com")
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["expires_in"] > 0
    assert body["refresh_token"] != body["access_token"]


def test_refresh_rotates_tokens_and_old_token_cannot_be_reused(make_user, client, db_session):
    make_user(email="rotate@example.com")
    first = _login_body(client, "rotate@example.com")
    r = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert r.status_code == 200, r.text
    second = r.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert second["access_token"] != first["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {second['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "rotate@example.com"

    # Replaying the rotated token is rejected and revokes the whole family.
    replay = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert replay.status_code == 401
    assert replay.json()["detail"] == "Refresh token reuse detected"
    follow_up = client.post("/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert follow_up.status_code == 401
    active = (
        db_session.query(RefreshToken)
        .filter(RefreshToken.revoked_at.is_(None))
        .count()
    )
    assert active == 0


def test_refresh_rejects_unknown_and_malformed_tokens(client):
    assert client.post("/auth/refresh", json={"refresh_token": "unknown"}).status_code == 401
    assert client.post("/auth/refresh", json={}).status_code == 422


def test_refresh_rejects_expired_token(make_user, client, db_session):
    make_user(email="expiredrefresh@example.com")
    body = _login_body(client, "expiredrefresh@example.com")
    row = db_session.query(RefreshToken).order_by(RefreshToken.id.desc()).first()
    from datetime import datetime, timedelta, timezone

    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.commit()
    r = client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert r.status_code == 401
    assert r.json()["detail"] == "Refresh token expired"


def test_logout_revokes_refresh_token(make_user, client):
    make_user(email="logout@example.com")
    body = _login_body(client, "logout@example.com")
    r = client.post("/auth/logout", json={"refresh_token": body["refresh_token"]})
    assert r.status_code == 200
    assert r.json() == {"message": "Logged out"}
    again = client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert again.status_code == 401


def test_logout_unknown_token_is_still_ok(client):
    assert client.post("/auth/logout", json={"refresh_token": "nope"}).status_code == 200


def test_password_reset_revokes_refresh_tokens(make_user, client, db_session):
    make_user(email="resetrefresh@example.com")
    body = _login_body(client, "resetrefresh@example.com")
    client.post("/auth/password-reset/request", json={"email": "resetrefresh@example.com"})
    user = db_session.query(User).filter(User.email == "resetrefresh@example.com").first()
    confirm = client.post(
        "/auth/password-reset/confirm",
        json={"token": user.reset_token, "new_password": "BrandNewPass1!"},
    )
    assert confirm.status_code == 200
    r = client.post("/auth/refresh", json={"refresh_token": body["refresh_token"]})
    assert r.status_code == 401


def test_password_reset_request_delivers_link_via_configured_channel(make_user, client, db_session, monkeypatch):
    make_user(email="deliver@example.com")
    delivered = []

    def fake_send(email, link):
        delivered.append((email, link))
        return "log"

    monkeypatch.setattr("app.auth.send_password_reset", fake_send)
    r = client.post("/auth/password-reset/request", json={"email": "deliver@example.com"})
    assert r.status_code == 200
    assert r.json() == {"message": "If the email is registered, a reset link has been sent."}
    assert len(delivered) == 1
    email, link = delivered[0]
    assert email == "deliver@example.com"
    assert "/reset-password?token=" in link
    user = db_session.query(User).filter(User.email == "deliver@example.com").first()
    assert user.reset_token in link
    # The token is still never exposed in the HTTP response.
    assert user.reset_token not in r.text


def test_password_reset_request_does_not_send_for_unknown_email(client, monkeypatch):
    delivered = []
    monkeypatch.setattr("app.auth.send_password_reset", lambda e, l: delivered.append((e, l)))
    r = client.post("/auth/password-reset/request", json={"email": "missing@example.com"})
    assert r.status_code == 200
    assert delivered == []


def test_password_reset_request_survives_delivery_failure(make_user, client, db_session, monkeypatch):
    make_user(email="mailfail@example.com")

    def boom(email, link):
        raise OSError("smtp down")

    monkeypatch.setattr("app.auth.send_password_reset", boom)
    r = client.post("/auth/password-reset/request", json={"email": "mailfail@example.com"})
    assert r.status_code == 200
    assert r.json() == {"message": "If the email is registered, a reset link has been sent."}
    user = db_session.query(User).filter(User.email == "mailfail@example.com").first()
    assert user.reset_token


def test_send_password_reset_uses_smtp_when_configured(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "2525")
    monkeypatch.setenv("SMTP_USER", "mailer")
    monkeypatch.setenv("SMTP_PASSWORD", "secret")
    monkeypatch.setenv("SMTP_FROM", "no-reply@example.com")
    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            captured["host"] = host
            captured["port"] = port

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self):
            captured["tls"] = True

        def login(self, user, password):
            captured["login"] = (user, password)

        def send_message(self, message):
            captured["message"] = message

    monkeypatch.setattr(email_module.smtplib, "SMTP", FakeSMTP)
    channel = email_module.send_password_reset("dest@example.com", "http://localhost:5173/reset-password?token=abc")
    assert channel == "smtp"
    assert captured["host"] == "smtp.example.com"
    assert captured["port"] == 2525
    assert captured["tls"] is True
    assert captured["login"] == ("mailer", "secret")
    message = captured["message"]
    assert message["To"] == "dest@example.com"
    assert "reset-password?token=abc" in message.get_content()


def test_send_password_reset_falls_back_to_log_without_smtp(monkeypatch, caplog):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    with caplog.at_level("WARNING", logger="apexflow.auth"):
        channel = email_module.send_password_reset("dest@example.com", "http://localhost/reset?token=xyz")
    assert channel == "log"
    assert "reset?token=xyz" in caplog.text


def test_audit_log_records_login_and_signup(make_user, client):
    make_user(email="audit@example.com")
    _login_body(client, "audit@example.com")
    client.post("/auth/login", data={"username": "audit@example.com", "password": "wrong-password"})
    admin = make_user(email="auditor@example.com", role="ADMIN", name="Auditor")
    token = _login_body(client, "auditor@example.com")["access_token"]
    r = client.get("/auth/audit-logs", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    events = [(row["actor_email"], row["action"]) for row in r.json()]
    assert ("audit@example.com", "signup") in events
    assert ("audit@example.com", "login") in events
    assert ("audit@example.com", "login_failed") in events
    assert ("auditor@example.com", "login") in events
    assert r.json()[0]["ip_address"] is not None


def test_audit_log_is_admin_only(make_user, client):
    member_token = _login_body(client, make_user(email="memberaudit@example.com")["email"])["access_token"]
    r = client.get("/auth/audit-logs", headers={"Authorization": f"Bearer {member_token}"})
    assert r.status_code == 403
    assert client.get("/auth/audit-logs").status_code == 401


def test_audit_log_limit_validation(make_user, client):
    token = _login_body(client, make_user(email="adminlimit@example.com", role="ADMIN")["email"])["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/audit-logs?limit=0", headers=headers).status_code == 422
    assert client.get("/auth/audit-logs?limit=1000", headers=headers).status_code == 422


def test_password_reset_token_stored_and_cleared(make_user, client, db_session):
    make_user(email="cleared@example.com")
    client.post("/auth/password-reset/request", json={"email": "cleared@example.com"})
    user = db_session.query(User).filter(User.email == "cleared@example.com").first()
    token = user.reset_token
    assert token
    r = client.post("/auth/password-reset/confirm", json={"token": token, "new_password": "NewPass123!"})
    assert r.status_code == 200
    db_session.expire_all()
    assert db_session.query(User).filter(User.email == "cleared@example.com").first().reset_token is None


def test_jwt_claim_validation_in_auth_service(make_user, client):
    user = make_user(email="claims@example.com")
    from app.auth import create_access_token

    no_uid = create_access_token({"sub": "claims@example.com"})
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {no_uid}"}).status_code == 401
    bad_uid = create_access_token({"sub": "claims@example.com", "uid": 9999})
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {bad_uid}"}).status_code == 401
    empty_sub = create_access_token({"sub": "   ", "uid": user["id"]})
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {empty_sub}"}).status_code == 401


def test_production_rejects_default_secret_key():
    env = dict(os.environ)
    env["ENV"] = "production"
    env.pop("SECRET_KEY", None)
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run(
        [sys.executable, "-c", "import app.auth"],
        cwd=backend_dir,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "SECRET_KEY" in (result.stderr + result.stdout)


def test_openapi_lists_new_auth_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for expected in [
        "/auth/refresh",
        "/auth/logout",
        "/auth/oauth/{provider}/authorize",
        "/auth/audit-logs",
    ]:
        assert expected in paths, expected
