"""JWT dependency tests for project-service (strict claim validation)."""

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


def _valid_claims(uid=None, email="jwt@example.com", ttl_minutes=30):
    claims = {
        "sub": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
    }
    if uid is not None:
        claims["uid"] = uid
    return claims


def _b64url(data: dict) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/projects/"),
        ("POST", "/projects/"),
        ("GET", "/projects/1"),
        ("PUT", "/projects/1"),
        ("DELETE", "/projects/1"),
        ("POST", "/projects/1/members"),
        ("GET", "/projects/1/members"),
        ("POST", "/sprints/"),
        ("GET", "/sprints/?project_id=1"),
        ("PUT", "/sprints/1"),
    ],
)
def test_every_project_and_sprint_route_requires_authentication(raw_client, method, path):
    r = raw_client.request(method, path)
    assert r.status_code == 401


def test_missing_token_www_authenticate_header(raw_client):
    r = raw_client.get("/projects/")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"


@pytest.mark.parametrize("header", ["Bearer garbage", "Bearer a.b.c", "Basic abc", "Bearer"])
def test_malformed_tokens_rejected(raw_client, header):
    assert raw_client.get("/projects/", headers={"Authorization": header}).status_code == 401


def test_valid_token_accepted(raw_client):
    r = raw_client.get("/projects/", headers=_bearer(_token(_valid_claims(uid=5))))
    assert r.status_code == 200
    assert r.json() == []


def test_uid_claim_becomes_owner_id(raw_client):
    token = _token(_valid_claims(uid=77))
    r = raw_client.post("/projects/", headers=_bearer(token), json={"name": "Owned", "key": "OWN"})
    assert r.status_code == 200
    assert r.json()["owner_id"] == 77


def test_missing_uid_is_rejected(raw_client):
    token = _token(_valid_claims(uid=None))
    r = raw_client.post("/projects/", headers=_bearer(token), json={"name": "Default", "key": "DEF"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Could not validate credentials"


@pytest.mark.parametrize("uid", [0, -5, "1", False, 2.5])
def test_invalid_uid_is_rejected(raw_client, uid):
    token = _token({"sub": "jwt@example.com", "uid": uid, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)})
    assert raw_client.get("/projects/", headers=_bearer(token)).status_code == 401


def test_empty_sub_is_rejected(raw_client):
    token = _token({"sub": "  ", "uid": 1, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)})
    assert raw_client.get("/projects/", headers=_bearer(token)).status_code == 401


def test_missing_exp_is_rejected(raw_client):
    token = _token({"sub": "noexp@example.com", "uid": 1})
    assert raw_client.get("/projects/", headers=_bearer(token)).status_code == 401


def test_unknown_user_token_accepted_known_limitation(raw_client):
    token = _token(_valid_claims(uid=55555, email="ghost@example.com"))
    r = raw_client.post("/projects/", headers=_bearer(token), json={"name": "Ghost", "key": "GHO"})
    assert r.status_code == 200
    assert r.json()["owner_id"] == 55555


def test_expired_token_rejected(raw_client):
    token = _token(_valid_claims(uid=1, ttl_minutes=-1))
    r = raw_client.get("/projects/", headers=_bearer(token))
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"
    assert r.json()["detail"] == "Could not validate credentials"


def test_wrong_secret_rejected(raw_client):
    token = _token(_valid_claims(uid=1), secret="wrong-secret")
    assert raw_client.get("/projects/", headers=_bearer(token)).status_code == 401


def test_alg_none_rejected(raw_client):
    header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url({"sub": "attacker@example.com", "uid": 1})
    assert raw_client.get("/projects/", headers=_bearer(f"{header}.{payload}.")).status_code == 401


def test_missing_sub_rejected(raw_client):
    token = _token({"uid": 1, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)})
    assert raw_client.get("/projects/", headers=_bearer(token)).status_code == 401


def test_health_does_not_require_auth(raw_client):
    r = raw_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"service": "project", "status": "ok"}


def test_prefixed_health_path_is_public(raw_client):
    r = raw_client.get("/projects/health")
    assert r.status_code == 200
    assert r.json() == {"service": "project", "status": "ok"}


def test_prefixed_health_path_is_not_shadowed_by_project_id_route(client):
    # The static health route is declared before GET /projects/{project_id}, so
    # the dynamic route cannot capture "health" as a project id.
    r = client.get("/projects/health")
    assert r.status_code == 200
    assert r.json() == {"service": "project", "status": "ok"}

