"""Project-membership authorization tests for ticket-service."""

import httpx
import pytest

from app import access as access_module


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def _install_project_service(monkeypatch, handler):
    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append((url, headers))
        return handler(url, headers)

    monkeypatch.setattr(access_module.httpx, "get", fake_get)
    return calls


def test_create_ticket_requires_membership(real_access_client, monkeypatch):
    calls = _install_project_service(
        monkeypatch, lambda url, headers: FakeResponse(403, {"detail": "Not a member of this project"})
    )
    r = real_access_client.post("/tickets/", json={"title": "Denied", "project_id": 7})
    assert r.status_code == 403
    assert r.json()["detail"] == "Not a member of this project"
    assert calls and calls[0][0].endswith("/projects/7")
    assert calls[0][1]["Authorization"].startswith("Bearer")


def test_create_ticket_for_missing_project_returns_404(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(404, {"detail": "Project not found"}))
    r = real_access_client.post("/tickets/", json={"title": "Ghost project", "project_id": 999})
    assert r.status_code == 404
    assert r.json()["detail"] == "Project not found"


def test_create_ticket_succeeds_for_member(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(200, {"id": 1}))
    r = real_access_client.post("/tickets/", json={"title": "Allowed", "project_id": 1})
    assert r.status_code == 200
    assert r.json()["project_id"] == 1


def test_project_service_failure_returns_503(real_access_client, monkeypatch):
    def explode(url, headers=None, timeout=None):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(access_module.httpx, "get", explode)
    r = real_access_client.post("/tickets/", json={"title": "No project svc", "project_id": 1})
    assert r.status_code == 503
    assert r.json()["detail"] == "Project service unavailable"


def test_project_service_error_status_returns_502(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(500, {}))
    r = real_access_client.post("/tickets/", json={"title": "Boom", "project_id": 1})
    assert r.status_code == 502


def test_missing_authorization_header_is_rejected_before_project_lookup(real_access_client, monkeypatch):
    calls = _install_project_service(monkeypatch, lambda url, headers: FakeResponse(200, {}))
    r = real_access_client.post(
        "/tickets/", json={"title": "No token header", "project_id": 1}, headers={"Authorization": ""}
    )
    assert r.status_code == 401
    assert calls == []


def test_ticket_read_update_delete_enforce_membership(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(200, {"id": 1}))
    created = real_access_client.post("/tickets/", json={"title": "Scoped", "project_id": 1})
    assert created.status_code == 200
    ticket_id = created.json()["id"]

    def deny(url, headers):
        if url.endswith("/projects/1"):
            return FakeResponse(403, {"detail": "Not a member of this project"})
        return FakeResponse(200, {})

    _install_project_service(monkeypatch, deny)
    assert real_access_client.get(f"/tickets/{ticket_id}").status_code == 403
    assert real_access_client.put(f"/tickets/{ticket_id}", json={"title": "x"}).status_code == 403
    assert real_access_client.delete(f"/tickets/{ticket_id}").status_code == 403
    assert real_access_client.get(f"/tickets/{ticket_id}/comments").status_code == 403
    assert real_access_client.post(f"/tickets/{ticket_id}/comments", json={"content": "hi"}).status_code == 403
    assert real_access_client.get(f"/tickets/{ticket_id}/attachments").status_code == 403
    assert real_access_client.post(
        f"/tickets/{ticket_id}/attachments/upload", files={"file": ("x.txt", b"hello", "text/plain")}
    ).status_code == 403


def test_comment_routes_enforce_membership(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(200, {"id": 1}))
    ticket = real_access_client.post("/tickets/", json={"title": "Comment host", "project_id": 1}).json()
    comment = real_access_client.post(f"/tickets/{ticket['id']}/comments", json={"content": "note"}).json()

    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(403, {}))
    assert real_access_client.put(f"/tickets/comments/{comment['id']}", json={"content": "x"}).status_code == 403
    assert real_access_client.delete(f"/tickets/comments/{comment['id']}").status_code == 403
    assert real_access_client.put(f"/comments/{comment['id']}", json={"content": "x"}).status_code == 403
    assert real_access_client.delete(f"/comments/{comment['id']}").status_code == 403


def test_list_tickets_without_project_filters_to_member_projects(real_access_client, monkeypatch):
    def handler(url, headers):
        if url.endswith("/projects/memberships/me"):
            return FakeResponse(200, [1])
        return FakeResponse(200, {"id": 1})

    _install_project_service(monkeypatch, handler)
    one = real_access_client.post("/tickets/", json={"title": "Project one", "project_id": 1})
    two = real_access_client.post("/tickets/", json={"title": "Project two", "project_id": 2})
    assert one.status_code == 200 and two.status_code == 200

    # Now the caller is no longer a member of project 2.
    def narrowed(url, headers):
        if url.endswith("/projects/memberships/me"):
            return FakeResponse(200, [1])
        if url.endswith("/projects/2"):
            return FakeResponse(403, {})
        return FakeResponse(200, {"id": 1})

    _install_project_service(monkeypatch, narrowed)
    r = real_access_client.get("/tickets/")
    assert r.status_code == 200
    ids = {ticket["project_id"] for ticket in r.json()}
    assert ids == {1}
    assert real_access_client.get("/tickets/?project_id=2").status_code == 403


def test_list_tickets_returns_empty_when_user_has_no_memberships(real_access_client, monkeypatch):
    _install_project_service(
        monkeypatch, lambda url, headers: FakeResponse(200, []) if url.endswith("/memberships/me") else FakeResponse(200, {})
    )
    r = real_access_client.get("/tickets/")
    assert r.status_code == 200
    assert r.json() == []


def test_memberships_endpoint_failure_returns_502(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(500, {}))
    r = real_access_client.get("/tickets/")
    assert r.status_code == 502


def test_memberships_endpoint_401_returns_401(real_access_client, monkeypatch):
    _install_project_service(monkeypatch, lambda url, headers: FakeResponse(401, {}))
    r = real_access_client.get("/tickets/")
    assert r.status_code == 401


def test_health_route_bypasses_membership(real_access_client, monkeypatch):
    calls = _install_project_service(monkeypatch, lambda url, headers: FakeResponse(500, {}))
    r = real_access_client.get("/health")
    assert r.status_code == 200
    assert calls == []

