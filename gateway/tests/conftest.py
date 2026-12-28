"""Fixtures for the gateway test suite.

The gateway is tested in isolation:

* ``app.state.http`` is replaced by a real ``httpx.AsyncClient`` backed by
  ``httpx.MockTransport`` so request/response handling (headers, body, status,
  content-type) goes through the same code paths as production.
* ``app.state.redis`` is replaced by an in-memory async fake that records TTLs
  and can be switched into failure modes to prove cache errors never break a
  request.
"""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main


class FakeRedis:
    """Minimal async Redis double covering the commands the gateway uses."""

    def __init__(self):
        self.data = {}
        self.ttls = {}
        self.fail_get = False
        self.fail_set = False
        self.fail_incr = False
        self.fail_expire = False
        self.closed = False

    async def get(self, key):
        if self.fail_get:
            raise RuntimeError("redis get failed")
        return self.data.get(key)

    async def set(self, key, value, ex=None):
        if self.fail_set:
            raise RuntimeError("redis set failed")
        self.data[key] = value
        self.ttls[key] = ex
        return True

    async def incr(self, key):
        if self.fail_incr:
            raise RuntimeError("redis incr failed")
        value = int(self.data.get(key, "0")) + 1
        self.data[key] = str(value)
        return value

    async def expire(self, key, ttl):
        if self.fail_expire:
            raise RuntimeError("redis expire failed")
        self.ttls[key] = ttl
        return True

    async def aclose(self):
        self.closed = True


class UpstreamStub:
    """Programmable upstream used as an ``httpx.MockTransport`` handler."""

    def __init__(self):
        self.requests = []
        self.handler = lambda request: json_response({"ok": True})

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        await request.aread()
        self.requests.append(request)
        result = self.handler(request)
        if asyncio.iscoroutine(result):
            result = await result
        return result

    @property
    def urls(self):
        return [str(request.url) for request in self.requests]


def json_response(payload, status=200, headers=None):
    return httpx.Response(
        status,
        content=json.dumps(payload).encode(),
        headers={"content-type": "application/json", **(headers or {})},
    )


@pytest.fixture
def gateway(monkeypatch):
    stub = UpstreamStub()
    redis = FakeRedis()
    async_client = httpx.AsyncClient(transport=httpx.MockTransport(stub))

    monkeypatch.setattr(main, "CACHE_TTL_SECONDS", 30)
    main.app.state.http = async_client
    main.app.state.redis = redis
    client = TestClient(main.app)

    try:
        yield SimpleNamespace(
            client=client,
            upstream=stub,
            redis=redis,
            http=async_client,
        )
    finally:
        main.app.state.http = None
        main.app.state.redis = None
        asyncio.run(async_client.aclose())
