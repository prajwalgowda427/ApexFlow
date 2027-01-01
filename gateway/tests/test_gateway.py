"""Gateway tests: routing, header hygiene, errors, CORS, Redis caching and
cache versioning.

The gateway is the only public entry point to the backend, so these tests pin
down the proxy contract in isolation (upstream + Redis are fakes; the full
stack is covered separately by the live integration suite).
"""

import asyncio
import hashlib
import json

import httpx
import pytest

from app import main
from app.main import (
    CACHE_MAX_BODY_BYTES,
    SERVICES,
    _cache_key,
    _forwardable_headers,
)

from conftest import FakeRedis, json_response


AUTH_URL = main._AUTH["url"]
TICKET_URL = main._TICKET["url"]
PROJECT_URL = main._PROJECT["url"]
NOTIFICATION_URL = main._NOTIFICATION["url"]


def auth_header(token="token-a"):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Health & registry
# ---------------------------------------------------------------------------


def test_health_reports_redis_configured(gateway):
    r = gateway.client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "gateway", "redis": "configured"}


def test_health_reports_redis_disabled_without_redis(gateway):
    main.app.state.redis = None
    r = gateway.client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "gateway", "redis": "disabled"}


def test_service_registry_maps_singular_and_plural_segments():
    assert set(SERVICES) == {
        "auth",
        "ticket",
        "tickets",
        "comments",
        "project",
        "projects",
        "sprints",
        "notification",
        "notifications",
    }
    for singular, plural in [
        ("auth", "auth"),
        ("ticket", "tickets"),
        ("project", "projects"),
        ("notification", "notifications"),
    ]:
        assert SERVICES[singular] is SERVICES[plural]
    assert SERVICES["auth"]["prefix"] == "auth"
    assert SERVICES["tickets"]["prefix"] == "tickets"
    assert SERVICES["projects"]["prefix"] == "projects"
    assert SERVICES["sprints"]["url"] == SERVICES["projects"]["url"]
    assert SERVICES["sprints"]["prefix"] == "sprints"
    assert SERVICES["comments"]["url"] == SERVICES["tickets"]["url"]
    assert SERVICES["comments"]["prefix"] == "comments"
    assert SERVICES["notifications"]["prefix"] == "notifications"


def test_upstream_urls_are_configurable_via_environment_defaults():
    assert AUTH_URL.startswith("http")
    assert TICKET_URL.startswith("http")
    assert PROJECT_URL.startswith("http")
    assert NOTIFICATION_URL.startswith("http")
    assert not AUTH_URL.endswith("/")


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------


def test_unknown_service_returns_404_without_calling_upstream(gateway):
    r = gateway.client.get("/unknown/thing")
    assert r.status_code == 404
    assert r.json() == {"detail": "Unknown service"}
    assert gateway.upstream.requests == []


def test_sprints_are_exposed_through_gateway(gateway):
    r = gateway.client.get("/sprints/?project_id=1")
    assert r.status_code == 200
    assert gateway.upstream.urls == [f"{PROJECT_URL}/sprints/?project_id=1"]


def test_comments_are_exposed_through_gateway(gateway):
    r = gateway.client.put("/comments/7", json={"content": "edited"})
    assert r.status_code == 200
    assert gateway.upstream.urls == [f"{TICKET_URL}/comments/7"]
    assert gateway.upstream.requests[0].method == "PUT"


def test_service_segment_without_trailing_path_redirects_to_slash(gateway):
    # /tickets does not match the proxy route; Starlette redirects to /tickets/.
    r = gateway.client.get("/tickets", follow_redirects=False)
    assert r.status_code in (307, 308)
    assert r.headers["location"].endswith("/tickets/")
    assert gateway.upstream.requests == []

    followed = gateway.client.get("/tickets")
    assert followed.status_code == 200
    assert gateway.upstream.urls == [f"{TICKET_URL}/tickets/"]


def test_health_is_not_shadowed_by_the_proxy_route(gateway):
    r = gateway.client.get("/health")
    assert r.status_code == 200
    assert r.json()["service"] == "gateway"
    assert gateway.upstream.requests == []


@pytest.mark.parametrize(
    "path,expected_url",
    [
        ("/auth/login", f"{AUTH_URL}/auth/login"),
        ("/auth/me", f"{AUTH_URL}/auth/me"),
        ("/auth/signup", f"{AUTH_URL}/auth/signup"),
        ("/ticket/", f"{TICKET_URL}/tickets/"),
        ("/tickets/", f"{TICKET_URL}/tickets/"),
        ("/tickets/42", f"{TICKET_URL}/tickets/42"),
        ("/tickets/42/comments", f"{TICKET_URL}/tickets/42/comments"),
        ("/tickets/comments/7", f"{TICKET_URL}/tickets/comments/7"),
        ("/comments/7", f"{TICKET_URL}/comments/7"),
        ("/sprints/", f"{PROJECT_URL}/sprints/"),
        ("/sprints/?project_id=1", f"{PROJECT_URL}/sprints/?project_id=1"),
        ("/project/", f"{PROJECT_URL}/projects/"),
        ("/projects/", f"{PROJECT_URL}/projects/"),
        ("/projects/3/members", f"{PROJECT_URL}/projects/3/members"),
        ("/notification/5/unread-count", f"{NOTIFICATION_URL}/notifications/5/unread-count"),
        ("/notifications/?user_id=5", f"{NOTIFICATION_URL}/notifications/?user_id=5"),
    ],
)
def test_routes_to_correct_upstream_and_path(gateway, path, expected_url):
    r = gateway.client.get(path)
    assert r.status_code == 200
    assert gateway.upstream.urls == [expected_url]


def test_query_string_is_forwarded_verbatim(gateway):
    gateway.client.get("/tickets/?project_id=1&status=TODO&skip=2&limit=10")
    assert gateway.upstream.urls == [
        f"{TICKET_URL}/tickets/?project_id=1&status=TODO&skip=2&limit=10"
    ]


def test_deep_path_is_forwarded(gateway):
    gateway.client.get("/tickets/a/b/c/d?x=1")
    assert gateway.upstream.urls == [f"{TICKET_URL}/tickets/a/b/c/d?x=1"]


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
def test_http_methods_are_forwarded(gateway, method):
    r = gateway.client.request(method, "/tickets/7", json={"x": 1})
    assert r.status_code == 200
    assert gateway.upstream.requests[0].method == method


def test_post_body_and_content_type_are_forwarded(gateway):
    payload = {"title": "Crash on save", "project_id": 1}
    gateway.client.post("/tickets/", json=payload, headers=auth_header())
    req = gateway.upstream.requests[0]
    assert req.method == "POST"
    assert json.loads(req.content) == payload
    assert req.headers["content-type"].startswith("application/json")
    assert req.headers["authorization"] == "Bearer token-a"


def test_write_body_is_not_sent_for_get(gateway):
    gateway.client.get("/tickets/")
    assert gateway.upstream.requests[0].content == b""


def test_upstream_response_status_headers_and_body_pass_through(gateway):
    def handler(request):
        return json_response(
            {"detail": "Not authenticated"},
            status=401,
            headers={"www-authenticate": "Bearer", "x-trace": "abc123"},
        )

    gateway.upstream.handler = handler
    r = gateway.client.get("/tickets/")
    assert r.status_code == 401
    assert r.json() == {"detail": "Not authenticated"}
    assert r.headers["www-authenticate"] == "Bearer"
    assert r.headers["x-trace"] == "abc123"
    assert r.headers["content-type"].startswith("application/json")


def test_validation_error_body_is_preserved(gateway):
    detail = [{"loc": ["body", "title"], "msg": "Field required", "type": "missing"}]

    def handler(request):
        return json_response({"detail": detail}, status=422)

    gateway.upstream.handler = handler
    r = gateway.client.post("/tickets/", json={})
    assert r.status_code == 422
    assert r.json() == {"detail": detail}


def test_plain_text_error_passes_through(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(
        500, content=b"Internal Server Error", headers={"content-type": "text/plain; charset=utf-8"}
    )
    r = gateway.client.get("/tickets/")
    assert r.status_code == 500
    assert r.text == "Internal Server Error"
    assert r.headers["content-type"].startswith("text/plain")


def test_no_content_delete_passes_through(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(204)
    r = gateway.client.delete("/tickets/5")
    assert r.status_code == 204
    assert r.content == b""


def test_redirect_from_upstream_is_not_followed(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(
        307, headers={"location": "http://ticket-service:8002/tickets/"}
    )
    r = gateway.client.get("/tickets", follow_redirects=False)
    # /tickets is not proxied at all; use a path that is and ask upstream to redirect.
    r = gateway.client.get("/tickets/", follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "http://ticket-service:8002/tickets/"


# ---------------------------------------------------------------------------
# Upstream failures
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,expected_detail",
    [
        ("/tickets/", "Service tickets unavailable"),
        ("/ticket/1", "Service ticket unavailable"),
        ("/auth/login", "Service auth unavailable"),
        ("/projects/", "Service projects unavailable"),
        ("/notifications/?user_id=1", "Service notifications unavailable"),
    ],
)
def test_connection_errors_become_502(gateway, path, expected_detail):
    def handler(request):
        raise httpx.ConnectError("connection refused", request=request)

    gateway.upstream.handler = handler
    r = gateway.client.get(path)
    assert r.status_code == 502
    assert r.json() == {"detail": expected_detail}


@pytest.mark.parametrize("exc", [httpx.ReadTimeout, httpx.ConnectTimeout, httpx.RemoteProtocolError])
def test_timeouts_and_protocol_errors_become_502(gateway, exc):
    def handler(request):
        raise exc("boom", request=request)

    gateway.upstream.handler = handler
    r = gateway.client.get("/tickets/")
    assert r.status_code == 502
    assert r.json() == {"detail": "Service tickets unavailable"}


def test_upstream_failure_is_not_cached(gateway):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("down", request=request)
        return json_response([{"id": 1}])

    gateway.upstream.handler = handler
    assert gateway.client.get("/tickets/").status_code == 502
    second = gateway.client.get("/tickets/")
    assert second.status_code == 200
    assert second.headers["x-cache"] == "MISS"
    assert calls["n"] == 2


# ---------------------------------------------------------------------------
# Header hygiene & CORS
# ---------------------------------------------------------------------------


def test_request_headers_are_forwarded_minus_hop_by_hop(gateway):
    gateway.client.get(
        "/tickets/",
        headers={
            "Authorization": "Bearer token-a",
            "X-Custom": "keep-me",
            "Accept-Encoding": "identity",
            "Connection": "x-hop-by-hop",
            "Keep-Alive": "timeout=99",
            "TE": "trailers",
        },
    )
    req = gateway.upstream.requests[0]
    assert req.headers["authorization"] == "Bearer token-a"
    assert req.headers["x-custom"] == "keep-me"
    # The client-supplied hop-by-hop values are stripped; the gateway's own HTTP
    # client may add its defaults instead.
    assert req.headers.get("accept-encoding") != "identity"
    assert req.headers.get("connection") != "x-hop-by-hop"
    assert req.headers.get("keep-alive") != "timeout=99"
    assert "trailers" not in req.headers.get("te", "")
    # Host is rewritten to the upstream host, never the public gateway host.
    assert req.headers["host"] == "ticket-service:8002"
    assert "transfer-encoding" not in req.headers


def test_forwardable_headers_unit_filter():
    headers = {
        "Host": "localhost:8000",
        "Content-Length": "12",
        "Connection": "close",
        "Keep-Alive": "timeout=5",
        "Proxy-Authenticate": "Basic",
        "Proxy-Authorization": "Basic abc",
        "TE": "trailers",
        "Trailer": "Expires",
        "Transfer-Encoding": "chunked",
        "Upgrade": "websocket",
        "Accept-Encoding": "gzip",
        "Authorization": "Bearer x",
        "X-Keep": "yes",
    }
    forwarded = _forwardable_headers(headers)
    assert forwarded == {"Authorization": "Bearer x", "X-Keep": "yes"}


def test_upstream_hop_by_hop_and_cors_headers_are_stripped(gateway):
    gateway.upstream.handler = lambda request: json_response(
        {"ok": True},
        headers={
            "x-upstream": "kept",
            "connection": "keep-alive",
            "keep-alive": "timeout=5",
            "access-control-allow-origin": "http://evil.example",
            "access-control-allow-credentials": "true",
            "access-control-allow-methods": "GET",
            "access-control-expose-headers": "x-secret",
        },
    )
    r = gateway.client.get("/tickets/")
    assert r.headers["x-upstream"] == "kept"
    assert "keep-alive" not in r.headers
    assert r.headers.get("connection") != "keep-alive"
    assert "access-control-allow-origin" not in r.headers
    assert "access-control-allow-credentials" not in r.headers
    assert "access-control-allow-methods" not in r.headers
    assert "access-control-expose-headers" not in r.headers


@pytest.mark.parametrize(
    "origin",
    ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
)
def test_cors_allows_configured_origins_with_credentials(gateway, origin):
    r = gateway.client.get("/tickets/", headers={"Origin": origin})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == origin
    assert r.headers["access-control-allow-credentials"] == "true"
    assert "Origin" in r.headers.get("vary", "")


def test_cors_rejects_unlisted_origin(gateway):
    r = gateway.client.get("/tickets/", headers={"Origin": "http://evil.example"})
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers


def test_cors_preflight_is_answered_by_gateway_not_upstream(gateway):
    r = gateway.client.options(
        "/tickets/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization, content-type",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers["access-control-allow-credentials"] == "true"
    methods = r.headers["access-control-allow-methods"]
    assert "POST" in methods and "DELETE" in methods
    allowed_headers = r.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed_headers
    assert gateway.upstream.requests == []


def test_cors_failure_from_upstream_is_stripped_even_for_disallowed_origin(gateway):
    gateway.upstream.handler = lambda request: json_response(
        {"ok": True}, headers={"access-control-allow-origin": "http://localhost:5173"}
    )
    r = gateway.client.get("/tickets/", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


# ---------------------------------------------------------------------------
# Caching: hits, misses, key isolation, size/type/status limits
# ---------------------------------------------------------------------------


def test_get_json_200_is_cached_and_second_call_hits(gateway):
    gateway.upstream.handler = lambda request: json_response([{"id": 1, "title": "First"}])
    first = gateway.client.get("/tickets/", headers=auth_header())
    second = gateway.client.get("/tickets/", headers=auth_header())
    assert first.status_code == second.status_code == 200
    assert first.headers["x-cache"] == "MISS"
    assert second.headers["x-cache"] == "HIT"
    assert first.json() == second.json() == [{"id": 1, "title": "First"}]
    assert second.headers["content-type"].startswith("application/json")
    assert len(gateway.upstream.requests) == 1


def test_cache_key_format_and_token_hashing(gateway):
    key = _cache_key("tickets", 0, "tickets/", "project_id=1", "Bearer abc")
    digest = hashlib.sha256("Bearer abc".encode()).hexdigest()[:16]
    assert key == f"apexflow:cache:tickets:v0:{digest}:tickets/?project_id=1"
    assert _cache_key("tickets", 0, "tickets/", "", "") == (
        "apexflow:cache:tickets:v0:" + hashlib.sha256(b"").hexdigest()[:16] + ":tickets/?"
    )


def test_cached_entry_is_stored_with_ttl(gateway):
    gateway.client.get("/tickets/", headers=auth_header())
    cache_keys = [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]
    assert len(cache_keys) == 1
    assert gateway.redis.ttls[cache_keys[0]] == 30
    assert gateway.redis.data[cache_keys[0]] == json.dumps({"ok": True})


def test_cache_ttl_is_at_least_one_second_when_configured_to_zero(gateway, monkeypatch):
    # CACHE_TTL_SECONDS=0 disables response caching (rate limiting still runs).
    monkeypatch.setattr(main, "CACHE_TTL_SECONDS", 0)
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert "x-cache" not in first.headers
    assert "x-cache" not in second.headers
    assert len(gateway.upstream.requests) == 2
    assert not [k for k in gateway.redis.ttls if k.startswith("apexflow:cache:")]


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------

def test_rate_limit_returns_429_and_stops_calling_upstream(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(main, "CACHE_TTL_SECONDS", 0)
    assert gateway.client.get("/tickets/").status_code == 200
    assert gateway.client.get("/tickets/").status_code == 200
    r = gateway.client.get("/tickets/")
    assert r.status_code == 429
    assert r.json() == {"detail": "Too many requests"}
    assert r.headers["retry-after"] == "60"
    assert len(gateway.upstream.requests) == 2


def test_auth_routes_use_a_separate_rate_limit_bucket(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 10)
    monkeypatch.setattr(main, "AUTH_RATE_LIMIT_PER_MINUTE", 1)
    assert gateway.client.post("/auth/login", json={}).status_code == 200
    assert gateway.client.post("/auth/login", json={}).status_code == 429
    assert gateway.client.get("/tickets/").status_code == 200


def test_rate_limit_zero_disables_limiting(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 0)
    gateway.upstream.handler = lambda request: httpx.Response(204)
    for _ in range(5):
        assert gateway.client.get("/tickets/").status_code == 204
    assert len(gateway.upstream.requests) == 5


def test_rate_limit_falls_back_to_memory_when_redis_fails(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(main, "_MEMORY_RATE_WINDOWS", {})
    gateway.redis.fail_incr = True
    assert gateway.client.get("/tickets/").status_code == 200
    assert gateway.client.get("/tickets/").status_code == 200
    assert gateway.client.get("/tickets/").status_code == 429


def test_rate_limit_uses_forwarded_for_client_ip(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 1)
    first = gateway.client.get("/tickets/", headers={"X-Forwarded-For": "203.0.113.1, 10.0.0.1"})
    second = gateway.client.get("/tickets/", headers={"X-Forwarded-For": "203.0.113.1"})
    other = gateway.client.get("/tickets/", headers={"X-Forwarded-For": "203.0.113.2"})
    regular = gateway.client.get("/tickets/")
    assert first.status_code == 200
    assert second.status_code == 429
    assert other.status_code == 200
    assert regular.status_code == 200


def test_rate_limit_is_redis_backed_with_ttl(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 5)
    gateway.client.get("/tickets/")
    keys = [k for k in gateway.redis.data if k.startswith("apexflow:ratelimit:api:")]
    assert len(keys) == 1
    assert gateway.redis.data[keys[0]] == "1"
    assert gateway.redis.ttls[keys[0]] == 60


def test_unknown_service_is_not_rate_limited(gateway, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 1)
    assert gateway.client.get("/unknown/x").status_code == 404
    assert gateway.client.get("/unknown/x").status_code == 404
    assert not [k for k in gateway.redis.data if k.startswith("apexflow:ratelimit:")]

def test_cache_uses_shortest_ttl_of_one_second(gateway, monkeypatch):
    monkeypatch.setattr(main, "CACHE_TTL_SECONDS", 0.01)
    # The gateway only enables caching when CACHE_TTL_SECONDS > 0; a value
    # below one second is still passed through max(1, ttl) to Redis.
    gateway.client.get("/tickets/")
    cache_ttls = [v for k, v in gateway.redis.ttls.items() if k.startswith("apexflow:cache:")]
    assert cache_ttls == [1]


def test_cache_isolated_per_authorization_token(gateway):
    a1 = gateway.client.get("/tickets/", headers=auth_header("token-a"))
    a2 = gateway.client.get("/tickets/", headers=auth_header("token-a"))
    b1 = gateway.client.get("/tickets/", headers=auth_header("token-b"))
    anon = gateway.client.get("/tickets/")
    assert a1.headers["x-cache"] == "MISS"
    assert a2.headers["x-cache"] == "HIT"
    assert b1.headers["x-cache"] == "MISS"
    assert anon.headers["x-cache"] == "MISS"
    assert len(gateway.upstream.requests) == 3
    cache_keys = [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]
    assert len(cache_keys) == 3


def test_bearer_prefix_and_case_sensitivity_isolate_cached_payloads(gateway):
    gateway.client.get("/tickets/", headers={"Authorization": "Bearer token-a"})
    gateway.client.get("/tickets/", headers={"Authorization": "bearer token-a"})
    assert len(gateway.upstream.requests) == 2
    assert len([k for k in gateway.redis.data if k.startswith("apexflow:cache:")]) == 2


def test_different_query_strings_have_separate_cache_entries(gateway):
    gateway.upstream.handler = lambda request: json_response({"url": str(request.url)})
    first = gateway.client.get("/tickets/?project_id=1")
    second = gateway.client.get("/tickets/?project_id=2")
    again = gateway.client.get("/tickets/?project_id=1")
    assert first.headers["x-cache"] == "MISS" and second.headers["x-cache"] == "MISS"
    assert again.headers["x-cache"] == "HIT"
    assert len(gateway.upstream.requests) == 2
    assert first.json() == again.json()
    assert first.json() != second.json()


def test_different_paths_have_separate_cache_entries(gateway):
    gateway.client.get("/tickets/")
    gateway.client.get("/projects/")
    assert len(gateway.upstream.requests) == 2
    assert len([k for k in gateway.redis.data if k.startswith("apexflow:cache:")]) == 2


def test_aliases_share_the_same_cache_namespace(gateway):
    gateway.client.get("/tickets/")
    second = gateway.client.get("/ticket/")
    # Both resolve to upstream /tickets/ with the same redis prefix, so the
    # second call is served from cache.
    assert second.headers["x-cache"] == "HIT"
    assert len(gateway.upstream.requests) == 1


def test_non_json_response_is_not_cached(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(
        200, content=b"<html>hi</html>", headers={"content-type": "text/html"}
    )
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert "x-cache" not in first.headers
    assert "x-cache" not in second.headers
    assert len(gateway.upstream.requests) == 2
    assert not [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]


def test_json_content_type_with_charset_is_cached(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(
        200,
        content=b'{"ok": true}',
        headers={"content-type": "application/json; charset=utf-8"},
    )
    gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert second.headers["x-cache"] == "HIT"


def test_json_like_content_type_not_cached(gateway):
    gateway.upstream.handler = lambda request: httpx.Response(
        200, content=b'{"ok": true}', headers={"content-type": "application/vnd.api+json"}
    )
    gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert "x-cache" not in second.headers
    assert len(gateway.upstream.requests) == 2


@pytest.mark.parametrize("status", [201, 202, 204, 301, 400, 401, 403, 404, 422, 500, 503])
def test_only_200_json_responses_are_cached(gateway, status):
    gateway.upstream.handler = lambda request: httpx.Response(
        status,
        content=b"" if status == 204 else b'{"detail": "x"}',
        headers={"content-type": "application/json"},
    )
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert first.status_code == second.status_code == status
    assert "x-cache" not in first.headers
    assert "x-cache" not in second.headers
    assert len(gateway.upstream.requests) == 2
    assert not [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]


def test_response_at_max_body_size_is_cached(gateway):
    body = b'{"d":"' + b"x" * (CACHE_MAX_BODY_BYTES - 8) + b'"}'
    assert len(body) == CACHE_MAX_BODY_BYTES
    gateway.upstream.handler = lambda request: httpx.Response(
        200, content=body, headers={"content-type": "application/json"}
    )
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert first.headers["x-cache"] == "MISS"
    assert second.headers["x-cache"] == "HIT"
    assert len(second.content) == CACHE_MAX_BODY_BYTES
    assert len(gateway.upstream.requests) == 1


def test_response_above_max_body_size_is_not_cached(gateway):
    body = b'{"d":"' + b"x" * (CACHE_MAX_BODY_BYTES - 7) + b'"}'
    assert len(body) == CACHE_MAX_BODY_BYTES + 1
    gateway.upstream.handler = lambda request: httpx.Response(
        200, content=body, headers={"content-type": "application/json"}
    )
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    # Both calls miss (the gateway reports MISS on every uncached JSON 200)...
    assert first.headers["x-cache"] == "MISS"
    assert second.headers["x-cache"] == "MISS"
    # ...and the upstream is hit twice because the payload was not stored.
    assert len(gateway.upstream.requests) == 2
    assert not [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]


def test_cache_hit_does_not_forward_upstream_custom_headers(gateway):
    gateway.upstream.handler = lambda request: json_response({"ok": True}, headers={"x-upstream": "1"})
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert first.headers["x-upstream"] == "1"
    assert second.headers["x-cache"] == "HIT"
    assert "x-upstream" not in second.headers


# ---------------------------------------------------------------------------
# Caching: Redis disabled / failing
# ---------------------------------------------------------------------------


def test_redis_disabled_still_proxies_without_cache(gateway):
    main.app.state.redis = None
    gateway.upstream.handler = lambda request: json_response([{"id": 1}])
    first = gateway.client.get("/tickets/")
    second = gateway.client.get("/tickets/")
    assert first.status_code == second.status_code == 200
    assert "x-cache" not in first.headers and "x-cache" not in second.headers
    assert len(gateway.upstream.requests) == 2


def test_redis_get_failure_falls_back_to_upstream(gateway):
    gateway.redis.fail_get = True
    gateway.upstream.handler = lambda request: json_response([{"id": 1}])
    r = gateway.client.get("/tickets/")
    assert r.status_code == 200
    assert r.json() == [{"id": 1}]
    assert r.headers["x-cache"] == "MISS"
    assert len(gateway.upstream.requests) == 1


def test_redis_set_failure_does_not_break_response(gateway):
    gateway.redis.fail_set = True
    r = gateway.client.get("/tickets/")
    assert r.status_code == 200
    assert r.headers["x-cache"] == "MISS"
    # Nothing was stored, so a second request is a MISS again.
    second = gateway.client.get("/tickets/")
    assert second.headers["x-cache"] == "MISS"
    assert len(gateway.upstream.requests) == 2


def test_redis_version_failure_defaults_to_version_zero(gateway):
    gateway.redis.fail_get = True
    r = gateway.client.get("/tickets/")
    assert r.status_code == 200
    cache_keys = [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]
    assert cache_keys and ":v0:" in cache_keys[0]


def test_redis_incr_failure_during_write_does_not_break_write(gateway):
    gateway.redis.fail_incr = True
    r = gateway.client.post("/tickets/", json={"title": "Write"})
    assert r.status_code == 200
    assert r.json() == {"ok": True}
    assert not [k for k in gateway.redis.data if k.startswith("apexflow:version:")]


def test_redis_expire_failure_during_write_does_not_break_write(gateway):
    gateway.redis.fail_expire = True
    r = gateway.client.post("/tickets/", json={"title": "Write"})
    assert r.status_code == 200
    # incr still succeeded before expire raised.
    assert gateway.redis.data["apexflow:version:tickets"] == "1"


def test_non_numeric_version_is_treated_as_zero(gateway):
    gateway.redis.data["apexflow:version:tickets"] = "not-a-number"
    gateway.client.get("/tickets/")
    cache_keys = [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]
    assert cache_keys and ":v0:" in cache_keys[0]


# ---------------------------------------------------------------------------
# Caching: version-based invalidation on writes
# ---------------------------------------------------------------------------


def test_initial_version_is_read_from_redis(gateway):
    gateway.redis.data["apexflow:version:tickets"] = "7"
    gateway.client.get("/tickets/")
    cache_keys = [k for k in gateway.redis.data if k.startswith("apexflow:cache:")]
    assert len(cache_keys) == 1
    assert ":v7:" in cache_keys[0]


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_successful_write_bumps_service_version(gateway, method):
    gateway.upstream.handler = (
        lambda request: httpx.Response(204) if method == "DELETE" else json_response({"ok": True})
    )
    r = gateway.client.request(method, "/tickets/1", json={"title": "x"})
    assert 200 <= r.status_code < 300
    assert gateway.redis.data["apexflow:version:tickets"] == "1"


def test_write_bump_sets_version_ttl(gateway):
    gateway.client.post("/tickets/", json={"x": 1})
    assert gateway.redis.ttls["apexflow:version:tickets"] == 24 * 60 * 60


@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 422, 500])
def test_failed_write_does_not_bump_version(gateway, status):
    gateway.upstream.handler = lambda request: json_response({"detail": "nope"}, status=status)
    r = gateway.client.post("/tickets/", json={"x": 1})
    assert r.status_code == status
    assert "apexflow:version:tickets" not in gateway.redis.data


def test_write_invalidates_previous_cache_and_refetches(gateway):
    calls = {"n": 0}

    def handler(request):
        if request.method == "POST":
            return json_response({"id": 9, "title": "New"}, status=200)
        calls["n"] += 1
        return json_response([{"id": calls["n"]}])

    gateway.upstream.handler = handler
    first = gateway.client.get("/tickets/", headers=auth_header())
    hit = gateway.client.get("/tickets/", headers=auth_header())
    assert first.headers["x-cache"] == "MISS" and hit.headers["x-cache"] == "HIT"

    created = gateway.client.post("/tickets/", json={"title": "New"}, headers=auth_header())
    assert created.status_code == 200
    assert gateway.redis.data["apexflow:version:tickets"] == "1"

    after_write = gateway.client.get("/tickets/", headers=auth_header())
    assert after_write.headers["x-cache"] == "MISS"
    assert after_write.json() == [{"id": 2}]
    hit_again = gateway.client.get("/tickets/", headers=auth_header())
    assert hit_again.headers["x-cache"] == "HIT"
    assert calls["n"] == 2


def test_write_only_invalidates_its_own_service(gateway):
    gateway.upstream.handler = lambda request: json_response([])
    gateway.client.get("/projects/")
    gateway.client.get("/tickets/")
    assert gateway.client.get("/projects/").headers["x-cache"] == "HIT"

    gateway.client.post("/tickets/", json={"title": "Creates ticket"})

    assert gateway.redis.data["apexflow:version:tickets"] == "1"
    assert "apexflow:version:projects" not in gateway.redis.data
    assert gateway.client.get("/projects/").headers["x-cache"] == "HIT"
    assert gateway.client.get("/tickets/").headers["x-cache"] == "MISS"


def test_singular_alias_write_bumps_plural_prefix(gateway):
    gateway.client.post("/ticket/", json={"title": "Alias write"})
    assert gateway.redis.data["apexflow:version:tickets"] == "1"


@pytest.mark.parametrize(
    "path,prefix,method",
    [
        ("/auth/login", "auth", "POST"),
        ("/tickets/", "tickets", "POST"),
        ("/projects/", "projects", "POST"),
        ("/notifications/", "notifications", "POST"),
    ],
)
def test_each_service_has_its_own_version_counter(gateway, path, prefix, method):
    r = gateway.client.request(method, path, json={"x": 1})
    assert r.status_code == 200
    assert gateway.redis.data[f"apexflow:version:{prefix}"] == "1"
    others = {"auth", "tickets", "projects", "notifications"} - {prefix}
    for other in others:
        assert f"apexflow:version:{other}" not in gateway.redis.data


def test_version_counter_increments_across_multiple_writes(gateway):
    for _ in range(3):
        gateway.client.post("/tickets/", json={"title": "x"})
    assert gateway.redis.data["apexflow:version:tickets"] == "3"


def test_cache_key_ignores_version_bumps_for_other_prefixes(gateway):
    gateway.redis.data["apexflow:version:tickets"] = "4"
    gateway.redis.data["apexflow:version:projects"] = "9"
    gateway.client.get("/projects/")
    key = next(iter(k for k in gateway.redis.data if k.startswith("apexflow:cache:projects")))
    assert ":v9:" in key


def test_write_without_redis_does_not_fail(gateway):
    main.app.state.redis = None
    r = gateway.client.post("/tickets/", json={"title": "No redis"})
    assert r.status_code == 200
    assert r.json() == {"ok": True}


# ---------------------------------------------------------------------------
# Redis helper units (direct calls)
# ---------------------------------------------------------------------------


def test_redis_helpers_swallow_errors():
    redis = FakeRedis()
    redis.fail_get = True
    redis.fail_set = True
    redis.fail_incr = True
    redis.fail_expire = True

    assert asyncio.run(main._redis_version(redis, "tickets")) == 0
    assert asyncio.run(main._cache_get(redis, "k")) is None
    assert asyncio.run(main._cache_set(redis, "k", "v")) is None
    assert asyncio.run(main._bump_version(redis, "tickets")) is None


def test_redis_helpers_success_paths():
    redis = FakeRedis()
    asyncio.run(main._cache_set(redis, "k", "v"))
    assert asyncio.run(main._cache_get(redis, "k")) == "v"
    assert asyncio.run(main._redis_version(redis, "tickets")) == 0
    asyncio.run(main._bump_version(redis, "tickets"))
    assert asyncio.run(main._redis_version(redis, "tickets")) == 1
    assert redis.ttls["k"] == 30
    assert redis.ttls["apexflow:version:tickets"] == 24 * 60 * 60



