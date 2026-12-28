"""JWT verification behaviour of ticket-service (claims-only, no user lookup)."""

import base64
import json
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.auth import ALGORITHM, SECRET_KEY


def _token(claims, secret=SECRET_KEY, algorithm=ALGORITHM):
    return jwt.encode(claims, secret, algorithm=algorithm)


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _b64url(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _valid_claims(uid=None, email="jwt@example.com", ttl_minutes=30):
    claims = {
        "sub": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
    }
    if uid is not None:
        claims["uid"] = uid
    return claims


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/tickets/"),
        ("GET", "/tickets/1"),
        ("POST", "/tickets/"),
        ("PUT", "/tickets/1"),
        ("DELETE", "/tickets/1"),
        ("POST", "/tickets/1/comments"),
        ("GET", "/tickets/1/comments"),
        ("PUT", "/comments/1"),
        ("DELETE", "/comments/1"),
        ("POST", "/tickets/1/attachments"),
        ("GET", "/tickets/1/attachments"),
        ("PUT", "/tickets/comments/1"),
        ("DELETE", "/tickets/comments/1"),
    ],
)
def test_every_ticket_route_requires_authentication(raw_client, method, path):
    r = raw_client.request(method, path)
    assert r.status_code == 401


def test_missing_token_detail(raw_client):
    r = raw_client.get("/tickets/")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"
    assert r.json()["detail"] in ("Not authenticated", "Could not validate credentials")


@pytest.mark.parametrize("header", ["Bearer garbage", "Bearer a.b.c", "Basic abc", "Bearer"])
def test_garbage_tokens_rejected(raw_client, header):
    r = raw_client.get("/tickets/", headers={"Authorization": header})
    assert r.status_code == 401


def test_valid_token_is_accepted(raw_client):
    token = _token(_valid_claims(uid=5))
    r = raw_client.get("/tickets/", headers=_bearer(token))
    assert r.status_code == 200
    assert r.json() == []


def test_token_without_uid_falls_back_to_user_id_1(raw_client):
    token = _token(_valid_claims(uid=None))
    r = raw_client.post(
        "/tickets/",
        headers=_bearer(token),
        json={"title": "No uid", "project_id": 1},
    )
    assert r.status_code == 200
    assert r.json()["reporter_id"] == 1


def test_token_uid_is_used_as_caller_id(raw_client):
    token = _token(_valid_claims(uid=42))
    r = raw_client.post(
        "/tickets/",
        headers=_bearer(token),
        json={"title": "Uid 42", "project_id": 1},
    )
    assert r.status_code == 200
    assert r.json()["reporter_id"] == 42


def test_token_for_unknown_user_is_still_accepted_known_limitation(raw_client):
    """No users table / is_active check: any signed token with a subject works."""
    token = _token(_valid_claims(uid=98765, email="ghost@example.com"))
    r = raw_client.post(
        "/tickets/",
        headers=_bearer(token),
        json={"title": "Ghost ticket", "project_id": 1},
    )
    assert r.status_code == 200
    assert r.json()["reporter_id"] == 98765


def test_expired_token_rejected(raw_client):
    token = _token(_valid_claims(uid=1, ttl_minutes=-1))
    r = raw_client.get("/tickets/", headers=_bearer(token))
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"
    assert r.json()["detail"] == "Could not validate credentials"


def test_token_signed_with_wrong_secret_rejected(raw_client):
    token = _token(_valid_claims(uid=1), secret="a-different-secret")
    r = raw_client.get("/tickets/", headers=_bearer(token))
    assert r.status_code == 401


def test_alg_none_token_rejected(raw_client):
    header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url({"sub": "attacker@example.com", "uid": 1})
    r = raw_client.get("/tickets/", headers=_bearer(f"{header}.{payload}."))
    assert r.status_code == 401


def test_token_without_sub_rejected(raw_client):
    claims = {"uid": 1, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
    token = _token(claims)
    r = raw_client.get("/tickets/", headers=_bearer(token))
    assert r.status_code == 401


def test_token_with_empty_sub_is_accepted_known_limitation(raw_client):
    # Only ``sub is None`` is rejected; an empty string is a valid subject for
    # this claims-only dependency.
    claims = {"sub": "", "uid": 1, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}
    r = raw_client.get("/tickets/", headers=_bearer(_token(claims)))
    assert r.status_code == 200


def test_unexpired_token_without_exp_is_accepted_by_library(raw_client):
    """python-jose only verifies exp when present; tokens are always minted with exp."""
    token = _token({"sub": "noexp@example.com", "uid": 1})
    r = raw_client.get("/tickets/", headers=_bearer(token))
    assert r.status_code == 200


def test_health_endpoint_does_not_require_auth(raw_client):
    r = raw_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"service": "ticket", "status": "ok"}


def test_prefixed_health_path_requires_auth(raw_client):
    assert raw_client.get("/tickets/health").status_code == 401


def test_prefixed_health_path_is_shadowed_by_ticket_id_route(client):
    # GET /tickets/health is matched by GET /tickets/{ticket_id}, so with a
    # valid identity the path parameter validation fails (422) - the health
    # handler behind the same path is unreachable.
    r = client.get("/tickets/health")
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["path", "ticket_id"]
