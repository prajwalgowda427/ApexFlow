"""ApexFlow API gateway.

Single public entry point for the browser. Responsibilities:

* Route ``/{service}/{path}`` to the matching microservice (O(1) dict lookup).
* Cache successful ``GET`` responses in Redis for a short TTL using
  versioned keys, so a write to a service invalidates its cached reads in
  O(1) without scanning the keyspace.
* Strip hop-by-hop and CORS headers coming from upstream services.

All per-request work is O(1) in the number of services / headers; cached
payloads are bounded by ``CACHE_TTL_SECONDS`` and a maximum body size.
"""

import hashlib
import os
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

try:  # Redis is optional at import time (keeps local dev without Redis possible)
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
CACHE_TTL_SECONDS = max(0, int(os.getenv("CACHE_TTL_SECONDS", "30")))
CACHE_MAX_BODY_BYTES = 1_000_000  # 1 MB - keeps Redis memory bounded
_VERSION_TTL_SECONDS = 24 * 60 * 60

# Service registry: gateway path segment -> upstream base URL + path prefix.
# Both singular (used by older clients / docs) and plural (used by the
# frontend) segments resolve to the same upstream, so lookups stay O(1).
_AUTH = {"url": os.getenv("AUTH_SERVICE_URL", "http://auth-service:8001").rstrip("/"), "prefix": "auth"}
_TICKET = {"url": os.getenv("TICKET_SERVICE_URL", "http://ticket-service:8002").rstrip("/"), "prefix": "tickets"}
_PROJECT = {"url": os.getenv("PROJECT_SERVICE_URL", "http://project-service:8003").rstrip("/"), "prefix": "projects"}
_SPRINT = {"url": _PROJECT["url"], "prefix": "sprints"}
_COMMENT = {"url": _TICKET["url"], "prefix": "comments"}
_NOTIFICATION = {"url": os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8004").rstrip("/"), "prefix": "notifications"}

SERVICES = {
    "auth": _AUTH,
    "ticket": _TICKET,
    "tickets": _TICKET,
    "comments": _COMMENT,
    "project": _PROJECT,
    "projects": _PROJECT,
    "sprints": _SPRINT,
    "notification": _NOTIFICATION,
    "notifications": _NOTIFICATION,
}

# Simple fixed-window rate limiting (Redis-backed with an in-process fallback).
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "600"))
AUTH_RATE_LIMIT_PER_MINUTE = int(os.getenv("AUTH_RATE_LIMIT_PER_MINUTE", "60"))
_MEMORY_RATE_WINDOWS: dict = {}

# Request headers that must not be forwarded to upstream services.
_SKIP_REQUEST_HEADERS = frozenset({
    "host", "content-length", "connection", "keep-alive",
    "proxy-authenticate", "proxy-authorization", "te", "trailer",
    "transfer-encoding", "upgrade", "accept-encoding",
})

# Response headers that must not be copied back to the browser:
# hop-by-hop headers, headers recomputed by Starlette, and CORS headers
# (the gateway's own CORSMiddleware emits those).
_SKIP_RESPONSE_HEADERS = frozenset({
    "content-length", "content-encoding", "connection", "keep-alive",
    "proxy-authenticate", "proxy-authorization", "te", "trailer",
    "transfer-encoding", "upgrade", "access-control-allow-origin",
    "access-control-allow-credentials", "access-control-allow-methods",
    "access-control-allow-headers", "access-control-expose-headers",
    "access-control-max-age",
})

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create shared HTTP/Redis clients once and close them on shutdown."""
    app.state.http = httpx.AsyncClient(
        timeout=httpx.Timeout(15.0),
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
    )
    app.state.redis = None
    if aioredis is not None:
        try:
            app.state.redis = aioredis.from_url(
                REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
        except Exception:  # pragma: no cover - invalid URL etc.
            app.state.redis = None
    try:
        yield
    finally:
        await app.state.http.aclose()
        if app.state.redis is not None:
            try:
                await app.state.redis.aclose()
            except Exception:  # pragma: no cover
                pass


app = FastAPI(title="ApexFlow Gateway", version="1.0.0", lifespan=lifespan)

# CORS: origins are configured through CORS_ORIGINS (comma separated).
_origins = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    ).split(",")
    if o.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Redis helpers - every helper is O(1) and never lets a cache failure break
# a request (errors are swallowed and the gateway falls back to proxying).
# ---------------------------------------------------------------------------

async def _redis_version(redis, service_prefix: str) -> int:
    try:
        version = await redis.get(f"apexflow:version:{service_prefix}")
        return int(version) if version is not None else 0
    except Exception:
        return 0


async def _cache_get(redis, key: str):
    try:
        return await redis.get(key)
    except Exception:
        return None


async def _cache_set(redis, key: str, value: str) -> None:
    try:
        await redis.set(key, value, ex=max(1, CACHE_TTL_SECONDS))
    except Exception:
        pass


async def _bump_version(redis, service_prefix: str) -> None:
    """Invalidate cached GETs for a service in O(1) (old keys expire by TTL)."""
    try:
        version_key = f"apexflow:version:{service_prefix}"
        await redis.incr(version_key)
        await redis.expire(version_key, _VERSION_TTL_SECONDS)
    except Exception:
        pass


def _cache_key(service_prefix: str, version: int, upstream_path: str, query: str, authorization: str) -> str:
    # The token hash keeps per-user responses isolated inside the shared cache.
    token_hash = hashlib.sha256(authorization.encode("utf-8")).hexdigest()[:16]
    return f"apexflow:cache:{service_prefix}:v{version}:{token_hash}:{upstream_path}?{query}"


def _forwardable_headers(headers) -> dict:
    return {k: v for k, v in headers.items() if k.lower() not in _SKIP_REQUEST_HEADERS}


async def _check_rate_limit(request: Request, service: str) -> None:
    """Fixed one-minute window per client IP; returns None or raises 429."""
    is_auth = service == "auth"
    limit = AUTH_RATE_LIMIT_PER_MINUTE if is_auth else RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return
    forwarded = request.headers.get("x-forwarded-for", "")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
    bucket = "auth" if is_auth else "api"
    window = int(time.time() // 60)
    key = f"apexflow:ratelimit:{bucket}:{client_ip}:{window}"
    redis = request.app.state.redis
    count = None
    if redis is not None:
        try:
            count = await redis.incr(key)
            if count == 1:
                await redis.expire(key, 60)
        except Exception:
            count = None
    if count is None:
        count = _MEMORY_RATE_WINDOWS.get(key, 0) + 1
        _MEMORY_RATE_WINDOWS[key] = count
        if len(_MEMORY_RATE_WINDOWS) > 10000:
            _MEMORY_RATE_WINDOWS.clear()
            _MEMORY_RATE_WINDOWS[key] = count
    if count > limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={"Retry-After": "60"},
        )


@app.get("/health")
async def health():
    # Time Complexity: O(1) | Space Complexity: O(1)
    return {
        "status": "ok",
        "service": "gateway",
        "redis": "configured" if app.state.redis is not None else "disabled",
    }


@app.api_route(
    "/{service}/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def proxy(service: str, path: str, request: Request):
    # Time Complexity: O(1) routing + O(H) header filtering (H = header count)
    # Space Complexity: O(1) extra metadata + O(B) request/response body (B bytes)
    config = SERVICES.get(service)
    if config is None:
        raise HTTPException(status_code=404, detail="Unknown service")

    await _check_rate_limit(request, service)

    service_prefix = config["prefix"]
    # ``path`` is "" for requests ending in "/" (e.g. /tickets/), which keeps
    # the upstream trailing slash and avoids a redirect to an internal host.
    upstream_path = f"{service_prefix}/{path}"
    upstream_url = f"{config['url']}/{upstream_path}"
    query = request.url.query
    if query:
        upstream_url = f"{upstream_url}?{query}"

    redis = request.app.state.redis
    cache_key = None
    if (
        request.method == "GET"
        and redis is not None
        and CACHE_TTL_SECONDS > 0
    ):
        version = await _redis_version(redis, service_prefix)
        cache_key = _cache_key(
            service_prefix,
            version,
            upstream_path,
            query,
            request.headers.get("authorization", ""),
        )
        cached = await _cache_get(redis, cache_key)
        if cached is not None:
            return Response(
                content=cached,
                media_type="application/json",
                headers={"X-Cache": "HIT"},
            )

    body = await request.body()
    try:
        upstream = await request.app.state.http.request(
            method=request.method,
            url=upstream_url,
            content=body,
            headers=_forwardable_headers(request.headers),
        )
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail=f"Service {service} unavailable")

    content_type = upstream.headers.get("content-type", "")
    media_type = content_type.split(";")[0].strip().lower()

    if (
        cache_key is not None
        and upstream.status_code == 200
        and media_type == "application/json"
        and len(upstream.content) <= CACHE_MAX_BODY_BYTES
    ):
        await _cache_set(redis, cache_key, upstream.text)

    # Any successful write makes older cached reads for that service stale.
    if redis is not None and request.method in _WRITE_METHODS and 200 <= upstream.status_code < 300:
        await _bump_version(redis, service_prefix)

    response_headers = {
        k: v for k, v in upstream.headers.items() if k.lower() not in _SKIP_RESPONSE_HEADERS
    }
    if cache_key is not None and upstream.status_code == 200 and media_type == "application/json":
        response_headers["X-Cache"] = "MISS"

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
        media_type=content_type or None,
    )

