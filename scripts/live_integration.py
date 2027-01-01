"""Live end-to-end integration checks against the running Docker stack.

Run inside the gateway container (it already has httpx and redis installed):

    docker compose -p apexflow-ft exec -T gateway python - < scripts/live_integration.py

The script talks to the gateway on 127.0.0.1:8000, inspects Redis directly on
redis:6379, and uses the default Compose limits (auth 60/min, api 600/min).
"""
import json
import sys
import time

import httpx
import redis

GW = "http://127.0.0.1:8000"
results = []


def check(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f" :: {extra}" if extra and not cond else ""), flush=True)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def signup_and_login(c, email, name, password, role="MEMBER"):
    r = c.post("/auth/signup", json={"email": email, "name": name, "password": password, "role": role})
    assert r.status_code == 200, r.text
    user = r.json()
    r = c.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    tokens = r.json()
    return user, tokens


def main():
    suffix = str(int(time.time() * 1000))[-9:]
    rds = redis.from_url("redis://redis:6379/0", decode_responses=True)
    for pattern in ("apexflow:cache:*", "apexflow:version:*", "apexflow:ratelimit:*"):
        for key in rds.scan_iter(pattern):
            rds.delete(key)

    c = httpx.Client(base_url=GW, timeout=20.0)

    # ---- Gateway health / CORS / routing ----
    r = c.get("/health")
    check("gateway health 200", r.status_code == 200, r.text)
    body = r.json()
    check(
        "gateway health payload",
        body.get("status") == "ok" and body.get("redis") == "configured",
        str(body),
    )

    r = c.options(
        "/tickets/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    check(
        "CORS preflight allowed origin",
        r.status_code == 200
        and r.headers.get("access-control-allow-origin") == "http://localhost:5173"
        and r.headers.get("access-control-allow-credentials") == "true",
        f"{r.status_code} {dict(r.headers)}",
    )
    r = c.options(
        "/tickets/",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
    )
    check(
        "CORS preflight rejects unknown origin",
        "access-control-allow-origin" not in {k.lower() for k in r.headers},
        f"{r.status_code} {dict(r.headers)}",
    )
    r = c.get("/tickets/", headers={"Origin": "http://localhost:3000"})
    check(
        "CORS actual request exposes origin",
        r.status_code == 401 and r.headers.get("access-control-allow-origin") == "http://localhost:3000",
        f"{r.status_code} {dict(r.headers)}",
    )
    r = c.get("/unknown/thing")
    check(
        "unknown service -> 404 detail",
        r.status_code == 404 and r.json().get("detail") == "Unknown service",
        r.text,
    )

    # ---- Auth basics, validation, rate headers ----
    email = f"e2e_{suffix}@example.com"
    email2 = f"e2e_b_{suffix}@example.com"
    password = "Password123!"
    new_password = "NewPassword456!"

    r = c.post(
        "/auth/signup",
        json={"email": email.upper(), "name": "  E2E User  ", "password": password, "role": "MEMBER"},
    )
    check(
        "signup 200 + normalization",
        r.status_code == 200 and r.json().get("email") == email and r.json().get("name") == "E2E User",
        r.text,
    )
    user_id = r.json()["id"]
    check("signup never returns password hash", "hashed_password" not in r.text and "password" not in r.json(), r.text)

    r = c.post("/auth/signup", json={"email": email, "name": "Dup", "password": password})
    check("duplicate signup 400", r.status_code == 400 and "already registered" in r.text.lower(), r.text)
    r = c.post("/auth/signup", json={"email": f"short_{suffix}@example.com", "name": "Short", "password": "short"})
    check("signup short password 422", r.status_code == 422, r.text)

    r = c.post("/auth/signup", json={"email": email2, "name": "Second User", "password": password})
    check("second signup 200", r.status_code == 200, r.text)
    user2_id = r.json()["id"]

    r = c.post("/auth/login", data={"username": email, "password": "WrongPassword1!"})
    check(
        "login wrong password 401",
        r.status_code == 401 and r.json().get("detail") == "Incorrect email or password",
        r.text,
    )

    r = c.post("/auth/login", data={"username": email, "password": password})
    login_body = r.json()
    check(
        "login 200 + access and refresh tokens",
        r.status_code == 200 and login_body.get("access_token") and login_body.get("refresh_token") and login_body.get("expires_in"),
        r.text,
    )
    token = login_body["access_token"]
    refresh_token = login_body["refresh_token"]
    auth = bearer(token)

    r = c.post("/auth/login", data={"username": email2, "password": password})
    token2 = r.json()["access_token"]
    auth2 = bearer(token2)

    r = c.get("/auth/me", headers=auth)
    check(
        "GET /auth/me",
        r.status_code == 200 and r.json().get("id") == user_id and r.json().get("role") == "MEMBER",
        r.text,
    )
    check("GET /auth/me unauthenticated 401", c.get("/auth/me").status_code == 401)
    r = c.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    check("GET /auth/me malformed token 401", r.status_code == 401, r.text)

    # ---- Refresh rotation, reuse detection, logout ----
    r = c.post("/auth/refresh", json={"refresh_token": refresh_token})
    rotated = r.json() if r.status_code == 200 else {}
    check(
        "refresh rotates token pair",
        r.status_code == 200
        and rotated.get("access_token")
        and rotated.get("refresh_token")
        and rotated.get("refresh_token") != refresh_token,
        r.text,
    )
    r = c.post("/auth/refresh", json={"refresh_token": refresh_token})
    check(
        "refresh token reuse detected 401",
        r.status_code == 401 and r.json().get("detail") == "Refresh token reuse detected",
        r.text,
    )
    r = c.post("/auth/refresh", json={"refresh_token": rotated.get("refresh_token", "")})
    check("reuse revokes rotated family token 401", r.status_code == 401, r.text)
    r = c.post("/auth/refresh", json={"refresh_token": "not-a-token"})
    check("unknown refresh token 401", r.status_code == 401, r.text)

    r = c.post("/auth/login", data={"username": email, "password": password})
    pair = r.json()
    r = c.post("/auth/logout", json={"refresh_token": pair["refresh_token"]})
    check("logout 200", r.status_code == 200 and r.json().get("message") == "Logged out", r.text)
    r = c.post("/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    check("refresh after logout 401", r.status_code == 401, r.text)

    # ---- Password reset request (generic, no token exposure) ----
    r = c.post("/auth/password-reset/request", json={"email": email})
    body1 = r.json()
    r2 = c.post("/auth/password-reset/request", json={"email": f"missing_{suffix}@example.com"})
    check(
        "password-reset request generic and token-free",
        r.status_code == 200
        and r2.status_code == 200
        and body1 == r2.json()
        and "token" not in json.dumps(body1).lower()
        and "if the email is registered" in body1.get("message", "").lower(),
        f"{r.status_code} {body1} / {r2.status_code} {r2.text}",
    )
    r = c.post("/auth/password-reset/confirm", json={"token": "bogus", "new_password": "AnotherPass789!"})
    check(
        "password-reset confirm invalid token 400",
        r.status_code == 400 and r.json().get("detail") == "Invalid or expired token",
        r.text,
    )

    # ---- OAuth (real exchange; providers unconfigured in default env) ----
    r = c.get("/auth/oauth/google/authorize", params={"redirect_uri": "http://localhost:5173/oauth/callback"})
    check(
        "OAuth authorize unconfigured provider 503",
        r.status_code == 503 and r.json().get("detail") == "OAuth provider 'google' is not configured",
        r.text,
    )
    r = c.get("/auth/oauth/facebook/authorize")
    check(
        "OAuth authorize unsupported provider 400",
        r.status_code == 400 and r.json().get("detail") == "Unsupported provider",
        r.text,
    )
    r = c.post("/auth/oauth/login", json={"provider": "github", "code": "fake", "redirect_uri": "http://localhost:5173/oauth/callback"})
    check(
        "OAuth login unconfigured provider 503",
        r.status_code == 503 and r.json().get("detail") == "OAuth provider 'github' is not configured",
        r.text,
    )
    r = c.post("/auth/oauth/login", json={"provider": "facebook", "code": "fake"})
    check(
        "OAuth login unsupported provider 400",
        r.status_code == 400 and r.json().get("detail") == "Unsupported provider",
        r.text,
    )

    # ---- Audit log requires ADMIN ----
    r = c.get("/auth/audit-logs", headers=auth)
    check("audit logs require admin 403", r.status_code == 403, r.text)

    # ---- Password change ----
    r = c.put("/auth/me", json={"name": "Updated E2E"}, headers=auth)
    check("PUT /auth/me updates name", r.status_code == 200 and r.json().get("name") == "Updated E2E", r.text)
    r = c.put("/auth/me", json={"role": "ADMIN"}, headers=auth)
    check(
        "PUT /auth/me non-admin role change 403",
        r.status_code == 403 and r.json().get("detail") == "Only administrators can change roles",
        r.text,
    )
    r = c.post("/auth/change-password", json={"current_password": "WrongOld1!", "new_password": new_password}, headers=auth)
    check(
        "change-password wrong current 400",
        r.status_code == 400 and r.json().get("detail") == "Current password is incorrect",
        r.text,
    )
    r = c.post("/auth/change-password", json={"current_password": password, "new_password": password}, headers=auth)
    check("change-password same password 400", r.status_code == 400 and "different" in r.text, r.text)
    r = c.post("/auth/change-password", json={"current_password": password, "new_password": new_password}, headers=auth)
    check(
        "change-password success",
        r.status_code == 200 and r.json().get("message") == "Password changed successfully",
        r.text,
    )
    r = c.post("/auth/login", data={"username": email, "password": password})
    check("old password rejected after change", r.status_code == 401, r.text)
    r = c.post("/auth/login", data={"username": email, "password": new_password})
    check("new password accepted after change", r.status_code == 200, r.text)
    auth = bearer(r.json()["access_token"])

    # ---- Auth cache MISS/HIT + version bump ----
    r = c.get("/auth/me", headers=auth)
    check("GET /auth/me cache MISS", r.status_code == 200 and r.headers.get("x-cache") == "MISS", f"{r.status_code} {r.headers.get('x-cache')}")
    r = c.get("/auth/me", headers=auth)
    check("GET /auth/me cache HIT", r.status_code == 200 and r.headers.get("x-cache") == "HIT", f"{r.headers.get('x-cache')}")
    v_before = int(rds.get("apexflow:version:auth") or 0)
    r = c.put("/auth/me", json={"name": "Cache Bump Name"}, headers=auth)
    v_after = int(rds.get("apexflow:version:auth") or 0)
    check("auth write bumps auth cache version", r.status_code == 200 and v_after == v_before + 1, f"{v_before}->{v_after}")
    r = c.get("/auth/me", headers=auth)
    check(
        "GET /auth/me MISS after write + fresh name",
        r.status_code == 200 and r.headers.get("x-cache") == "MISS" and r.json().get("name") == "Cache Bump Name",
        f"{r.status_code} {r.headers.get('x-cache')} {r.text}",
    )
    check("auth cache version key has ttl", rds.ttl("apexflow:version:auth") > 0, str(rds.ttl("apexflow:version:auth")))

    # ---- Projects and membership ----
    key = f"E2E{suffix[-4:]}"
    r = c.post("/projects/", json={"name": "E2E Project", "key": key, "description": "Live e2e"}, headers=auth)
    check(
        "create project 200",
        r.status_code == 200 and r.json().get("key") == key and r.json().get("owner_id") == user_id,
        r.text,
    )
    project_id = r.json()["id"]
    r = c.get(f"/projects/{project_id}/members", headers=auth)
    members = r.json()
    check(
        "creator auto-added as ADMIN member",
        r.status_code == 200 and any(m["user_id"] == user_id and m["role"] == "ADMIN" for m in members),
        r.text,
    )

    # Non-member cannot see or touch the project before being invited.
    r = c.get("/projects/", headers=auth2)
    check("non-member project list excludes project", r.status_code == 200 and r.json() == [], r.text)
    r = c.get(f"/projects/{project_id}", headers=auth2)
    check("non-member GET project 403", r.status_code == 403, r.text)

    # Tickets are guarded by project membership.
    r = c.post("/tickets/", json={"project_id": project_id, "title": "Uninvited ticket"}, headers=auth2)
    check(
        "non-member create ticket 403",
        r.status_code == 403 and r.json().get("detail") == "Not a member of this project",
        r.text,
    )
    r = c.get("/tickets/", headers=auth2)
    check("non-member ticket list is empty", r.status_code == 200 and r.json() == [], r.text)

    r = c.post(f"/projects/{project_id}/members", json={"user_id": user2_id, "role": "MEMBER"}, headers=auth)
    check("manager adds member 200", r.status_code == 200 and r.json().get("user_id") == user2_id, r.text)
    r = c.post(f"/projects/{project_id}/members", json={"user_id": user2_id, "role": "MEMBER"}, headers=auth)
    check("duplicate member 400", r.status_code == 400, r.text)
    r = c.post(f"/projects/{project_id}/members", json={"user_id": 999999, "role": "MEMBER"}, headers=auth2)
    check("non-manager cannot add member 403", r.status_code == 403, r.text)

    r = c.get("/projects/", headers=auth2)
    check("member sees project in list", r.status_code == 200 and any(p["id"] == project_id for p in r.json()), r.text)

    r = c.get("/projects/", headers=auth)
    check("GET /projects/ cache MISS", r.status_code == 200 and r.headers.get("x-cache") == "MISS", f"{r.status_code} {r.headers.get('x-cache')}")
    r = c.get("/projects/", headers=auth)
    check("GET /projects/ cache HIT", r.status_code == 200 and r.headers.get("x-cache") == "HIT", f"{r.headers.get('x-cache')}")
    proj_keys = [k for k in rds.scan_iter("apexflow:cache:projects:*") if k.endswith(":projects/?")]
    hashes = {k.split(":")[4] for k in proj_keys}
    check("cache is per-token isolated", len(hashes) >= 2, f"keys={proj_keys}")

    r = c.put(f"/projects/{project_id}", json={"description": "Updated desc"}, headers=auth)
    check("update project 200", r.status_code == 200 and r.json().get("description") == "Updated desc", r.text)
    r = c.put(f"/projects/{project_id}", json={"description": "Hack"}, headers=auth2)
    check("plain member cannot update project 403", r.status_code == 403, r.text)
    r = c.put("/projects/999999", json={"name": "X"}, headers=auth)
    check("update missing project 404", r.status_code == 404, r.text)

    # ---- Sprints through the gateway ----
    r = c.post(
        "/sprints/",
        json={"project_id": project_id, "name": "Sprint 1", "goal": "Ship e2e", "status": "PLANNING"},
        headers=auth,
    )
    check("create sprint via gateway 200", r.status_code == 200 and r.json().get("project_id") == project_id, r.text)
    sprint_id = r.json()["id"]
    r = c.get(f"/sprints/?project_id={project_id}", headers=auth)
    check("list sprints via gateway", r.status_code == 200 and any(s["id"] == sprint_id for s in r.json()), r.text)
    r = c.put(f"/sprints/{sprint_id}", json={"status": "ACTIVE"}, headers=auth)
    check("update sprint status via gateway", r.status_code == 200 and r.json().get("status") == "ACTIVE", r.text)
    r = c.post("/sprints/", json={"project_id": project_id, "name": "Sprint 2"}, headers=auth2)
    check("member cannot create sprint 403", r.status_code == 403, r.text)
    r = c.delete(f"/sprints/{sprint_id}", headers=auth2)
    check("member cannot delete sprint 403", r.status_code == 403, r.text)
    r = c.delete(f"/sprints/{sprint_id}", headers=auth)
    check("manager deletes sprint 204", r.status_code == 204, r.text)
    r = c.get(f"/sprints/?project_id={project_id}", headers=auth)
    check("deleted sprint is not listed", r.status_code == 200 and all(s["id"] != sprint_id for s in r.json()), r.text)

    # ---- Tickets, comments, attachments ----
    r = c.post(
        "/tickets/",
        json={
            "title": "E2E ticket",
            "description": "created by live e2e",
            "project_id": project_id,
            "ticket_type": "BUG",
            "status": "TODO",
            "priority": "HIGH",
            "severity": "Major",
            "story_points": 3,
        },
        headers=auth,
    )
    check(
        "create ticket 200",
        r.status_code == 200 and r.json().get("reporter_id") == user_id and r.json().get("status") == "TODO",
        r.text,
    )
    ticket_id = r.json()["id"]
    check("new ticket closed_at is null", r.json().get("closed_at") is None, r.text)
    check("new ticket embeds empty attachments", r.json().get("attachments") == [], r.text)

    r = c.get(f"/tickets/?project_id={project_id}&status=TODO", headers=auth)
    check("list tickets filtered", r.status_code == 200 and [t["id"] for t in r.json()] == [ticket_id], r.text)
    r = c.get("/tickets/", headers=auth2)
    check("member lists project ticket", r.status_code == 200 and any(t["id"] == ticket_id for t in r.json()), r.text)

    r = c.get(f"/tickets/{ticket_id}", headers=auth)
    check("GET ticket cache MISS", r.status_code == 200 and r.headers.get("x-cache") == "MISS", f"{r.status_code} {r.headers.get('x-cache')}")
    r = c.get(f"/tickets/{ticket_id}", headers=auth)
    check("GET ticket cache HIT", r.status_code == 200 and r.headers.get("x-cache") == "HIT", f"{r.headers.get('x-cache')}")
    v_before = int(rds.get("apexflow:version:tickets") or 0)

    r = c.put(f"/tickets/{ticket_id}", json={"status": "DONE"}, headers=auth)
    check(
        "update ticket to DONE sets closed_at",
        r.status_code == 200 and r.json().get("status") == "DONE" and r.json().get("closed_at"),
        r.text,
    )
    v_after = int(rds.get("apexflow:version:tickets") or 0)
    check("ticket write bumps ticket cache version", v_after == v_before + 1, f"{v_before}->{v_after}")
    r = c.get(f"/tickets/{ticket_id}", headers=auth)
    check(
        "ticket cache MISS after write",
        r.status_code == 200 and r.headers.get("x-cache") == "MISS" and r.json().get("status") == "DONE",
        f"{r.headers.get('x-cache')} {r.text[:120]}",
    )
    r = c.put(f"/tickets/{ticket_id}", json={"status": "IN_PROGRESS"}, headers=auth)
    check("moving ticket out of DONE clears closed_at", r.status_code == 200 and r.json().get("closed_at") is None, r.text)

    r = c.post(f"/tickets/{ticket_id}/comments", json={"content": "First live comment"}, headers=auth)
    check("add comment 200", r.status_code == 200 and r.json().get("author_id") == user_id, r.text)
    comment_id = r.json()["id"]
    r = c.get(f"/tickets/{ticket_id}/comments", headers=auth)
    check("list comments", r.status_code == 200 and any(x["id"] == comment_id for x in r.json()), r.text)
    r = c.put(f"/tickets/comments/{comment_id}", json={"content": "Edited live comment"}, headers=auth2)
    check("non-author cannot edit comment 403", r.status_code == 403, r.text)
    r = c.put(f"/tickets/comments/{comment_id}", json={"content": "Edited live comment"}, headers=auth)
    check(
        "author edits comment",
        r.status_code == 200 and r.json().get("content") == "Edited live comment",
        r.text,
    )
    r = c.delete(f"/tickets/comments/{comment_id}", headers=auth)
    check("author deletes comment 204", r.status_code == 204, r.text)

    # Binary attachments: upload, embedded list, download, delete.
    upload_bytes = b"live e2e attachment bytes"
    r = c.post(
        f"/tickets/{ticket_id}/attachments/upload",
        files={"file": ("evidence.txt", upload_bytes, "text/plain")},
        headers=auth,
    )
    check(
        "upload binary attachment 200",
        r.status_code == 200
        and r.json().get("file_name") == "evidence.txt"
        and r.json().get("file_size") == len(upload_bytes),
        r.text,
    )
    attachment_id = r.json()["id"]
    r = c.get(f"/tickets/{ticket_id}", headers=auth)
    embedded = r.json().get("attachments", [])
    check(
        "ticket detail embeds attachment metadata",
        r.status_code == 200 and len(embedded) == 1 and embedded[0]["id"] == attachment_id,
        r.text[:300],
    )
    r = c.get(f"/tickets/attachments/{attachment_id}/download", headers=auth)
    check(
        "download attachment bytes",
        r.status_code == 200 and r.content == upload_bytes and "evidence.txt" in r.headers.get("content-disposition", ""),
        f"{r.status_code} {r.headers}",
    )
    r = c.get(f"/tickets/attachments/{attachment_id}/download", headers=auth2)
    check("member can download attachment", r.status_code == 200 and r.content == upload_bytes, r.text[:100])

    # Legacy JSON metadata attachment endpoint still works alongside uploads.
    r = c.post(
        f"/tickets/{ticket_id}/attachments",
        params={"file_name": "spec.pdf", "file_url": "https://example.com/spec.pdf", "file_size": 1234},
        headers=auth,
    )
    check("legacy metadata attachment 200", r.status_code == 200 and r.json().get("file_name") == "spec.pdf", r.text)
    legacy_id = r.json()["id"]
    r = c.delete(f"/tickets/attachments/{legacy_id}", headers=auth)
    check("delete metadata attachment 204", r.status_code == 204, r.text)
    r = c.delete(f"/tickets/attachments/{attachment_id}", headers=auth)
    check("delete binary attachment 204", r.status_code == 204, r.text)
    r = c.get(f"/tickets/attachments/{attachment_id}/download", headers=auth)
    check("deleted attachment download 404", r.status_code == 404, r.text)

    r = c.post("/tickets/", json={"title": "Bad", "project_id": 0}, headers=auth)
    check("invalid ticket payload 422", r.status_code == 422, r.text)
    r = c.post("/tickets/", json={"title": "No auth", "project_id": project_id})
    check("create ticket unauthenticated 401", r.status_code == 401, r.text)

    r = c.post("/tickets/", json={"title": "Throwaway", "project_id": project_id}, headers=auth)
    throwaway_id = r.json()["id"]
    r = c.delete(f"/tickets/{throwaway_id}", headers=auth)
    check("delete ticket 204", r.status_code == 204, r.text)
    r = c.get(f"/tickets/{throwaway_id}", headers=auth)
    check("deleted ticket 404", r.status_code == 404, r.text)

    # ---- Notifications: JWT-scoped routes and preferences ----
    nop = c.post("/notifications/", json={"user_id": user_id, "title": "No auth"})
    check("notifications require auth 401", nop.status_code == 401, nop.text)
    r = c.post("/notifications/", json={"user_id": user2_id, "title": "Spoof", "message": "x"}, headers=auth)
    check(
        "cannot create notification for another user 403",
        r.status_code == 403 and r.json().get("detail") == "Cannot create notifications for another user",
        r.text,
    )
    r = c.post("/notifications/", json={"user_id": user_id, "title": "E2E Notice", "message": "Hello live"}, headers=auth)
    check("create notification 200", r.status_code == 200 and r.json().get("is_read") is False, r.text)
    notif_id = r.json()["id"]
    r = c.post("/notifications/", json={"user_id": user_id, "title": "", "message": "x"}, headers=auth)
    check("notification empty title 422", r.status_code == 422, r.text)

    r = c.get(f"/notifications/?user_id={user2_id}", headers=auth)
    check("cannot list another user's notifications 403", r.status_code == 403, r.text)
    r = c.get(f"/notifications/?user_id={user_id}", headers=auth)
    check("list notifications", r.status_code == 200 and any(n["id"] == notif_id for n in r.json()), r.text)
    r = c.get(f"/notifications/?user_id={user_id}", headers=auth)
    check("notifications list cached HIT", r.headers.get("x-cache") == "HIT", f"{r.headers.get('x-cache')}")
    r = c.put(f"/notifications/{notif_id}/read", headers=auth2)
    check("cannot mark another user's notification read 404", r.status_code == 404, r.text)
    r = c.put(f"/notifications/{notif_id}/read", headers=auth)
    check("mark notification read", r.status_code == 200 and r.json().get("is_read") is True, r.text)
    r = c.get(f"/notifications/?user_id={user_id}&unread_only=true", headers=auth)
    check(
        "unread_only excludes read notification",
        r.status_code == 200 and all(n["id"] != notif_id for n in r.json()),
        r.text,
    )
    r = c.put(f"/notifications/{notif_id}/unread", headers=auth)
    check("mark notification unread", r.status_code == 200 and r.json().get("is_read") is False, r.text)
    r = c.get(f"/notifications/{user_id}/unread-count", headers=auth)
    check(
        "unread-count shape",
        r.status_code == 200 and r.json() == {"user_id": user_id, "unread_count": 1},
        r.text,
    )
    r = c.get(f"/notifications/{user_id}/unread-count", headers=auth2)
    check("cannot read another user's unread count 403", r.status_code == 403, r.text)
    r = c.put("/notifications/999999/read", headers=auth)
    check(
        "missing notification 404",
        r.status_code == 404 and r.json().get("detail") == "Notification not found",
        r.text,
    )

    r = c.get("/notifications/preferences", headers=auth)
    check(
        "notification preference defaults",
        r.status_code == 200
        and r.json() == {"assigned": True, "comments": True, "status": False, "digest": True},
        r.text,
    )
    r = c.put("/notifications/preferences", json={"digest": False, "status": True}, headers=auth)
    check(
        "notification preferences update",
        r.status_code == 200
        and r.json() == {"assigned": True, "comments": True, "status": True, "digest": False},
        r.text,
    )
    r = c.get("/notifications/preferences", headers=auth2)
    check(
        "notification preferences are per user",
        r.status_code == 200
        and r.json() == {"assigned": True, "comments": True, "status": False, "digest": True},
        r.text,
    )

    # ---- Redis internals ----
    cache_keys = list(rds.scan_iter("apexflow:cache:*"))
    check("cache keys stored in redis", len(cache_keys) > 0, str(len(cache_keys)))
    ttls = [rds.ttl(k) for k in cache_keys]
    check("cache keys have positive ttl <= 30s", all(0 < t <= 30 for t in ttls), str(ttls))
    check(
        "ticket version key exists with ttl",
        rds.exists("apexflow:version:tickets") == 1 and rds.ttl("apexflow:version:tickets") > 0,
    )

    before = len(list(rds.scan_iter("apexflow:cache:projects:*")))
    r = c.get("/projects/")
    check(
        "unauthenticated protected GET is 401",
        r.status_code == 401 and "x-cache" not in {k.lower() for k in r.headers},
        f"{r.status_code} {dict(r.headers)}",
    )
    after = len(list(rds.scan_iter("apexflow:cache:projects:*")))
    check("401 response is not cached", before == after, f"{before}->{after}")

    # ---- Rate limiting (isolated spoofed client IP so the run is unaffected) ----
    rl_ip = "198.51.100.77"
    rl_headers = {"X-Forwarded-For": rl_ip}
    codes = [c.get("/auth/health", headers=rl_headers).status_code for _ in range(60)]
    check("first 60 auth requests in window allowed", all(code == 200 for code in codes), str(codes[-5:]))
    limited = c.get("/auth/health", headers=rl_headers)
    check(
        "61st auth request rate limited 429",
        limited.status_code == 429
        and limited.json().get("detail") == "Too many requests"
        and limited.headers.get("retry-after") == "60",
        f"{limited.status_code} {limited.text} {dict(limited.headers)}",
    )
    check(
        "rate-limit counter stored in redis",
        any(rds.scan_iter(f"apexflow:ratelimit:auth:{rl_ip}:*")),
    )

    # ---- Summary ----
    failed = [name for name, ok, _ in results if not ok]
    print(f"\nLIVE E2E: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        for name in failed:
            print("  FAILED:", name)
        sys.exit(1)


if __name__ == "__main__":
    main()
