"""Thorough tests for the notification-service API.

Covers validation, listing/filtering/pagination, read state transitions, unread
counts, CORS behaviour, authentication/ownership and preferences.
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Notification

BASE = "/notifications"


def create(client, **overrides):
    payload = {
        "user_id": 1,
        "title": "Ticket assigned",
        "message": "You were assigned ticket #1",
    }
    payload.update(overrides)
    return client.post(f"{BASE}/", json=payload)


def create_ok(client, **overrides):
    response = create(client, **overrides)
    assert response.status_code == 200, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Health & wiring
# ---------------------------------------------------------------------------


def test_health_route(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"service": "notification", "status": "ok"}


def test_prefixed_health_route(client):
    r = client.get(f"{BASE}/health")
    assert r.status_code == 200
    assert r.json() == {"service": "notification", "status": "ok"}


def test_openapi_lists_notification_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for expected in [
        f"{BASE}/",
        f"{BASE}/{{notification_id}}/read",
        f"{BASE}/{{notification_id}}/unread",
        f"{BASE}/{{user_id}}/unread-count",
        f"{BASE}/health",
        f"{BASE}/preferences",
    ]:
        assert expected in paths, expected


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


def test_create_returns_defaults_and_generated_id(client):
    body = create_ok(client)
    assert body["id"] >= 1
    assert body["user_id"] == 1
    assert body["title"] == "Ticket assigned"
    assert body["message"] == "You were assigned ticket #1"
    assert body["is_read"] is False
    assert body["created_at"]


def test_create_without_message(client):
    body = create_ok(client, message=None)
    assert body["message"] is None


def test_create_ignores_client_supplied_id_and_read_state(client):
    body = create_ok(client, id=999, is_read=True, created_at="2020-01-01T00:00:00Z")
    assert body["id"] != 999
    assert body["is_read"] is False


def test_create_persists_row(client, db_session, actor):
    actor["id"] = 7
    body = create_ok(client, user_id=7, title="Persisted")
    db_session.expire_all()
    row = db_session.query(Notification).filter(Notification.id == body["id"]).first()
    assert row is not None
    assert row.user_id == 7
    assert row.title == "Persisted"
    assert row.is_read is False


def test_create_accepts_unicode_title_and_message(client):
    body = create_ok(client, title="TÃ¯ckÃªt â€” Ã¼nÃ¯code", message="DÃ©tails âœ“")
    assert body["title"] == "TÃ¯ckÃªt â€” Ã¼nÃ¯code"
    assert body["message"] == "DÃ©tails âœ“"


@pytest.mark.parametrize("field", ["user_id", "title"])
def test_create_requires_required_fields(client, field):
    payload = {"user_id": 1, "title": "Hello"}
    payload.pop(field)
    assert client.post(f"{BASE}/", json=payload).status_code == 422


@pytest.mark.parametrize("user_id", [0, -1, -999])
def test_create_rejects_non_positive_user_id(client, user_id):
    assert create(client, user_id=user_id).status_code == 422


@pytest.mark.parametrize("title", ["", "t" * 201])
def test_create_title_length_validation(client, title):
    assert create(client, title=title).status_code == 422


def test_create_title_boundaries(client):
    assert create(client, title="t").status_code == 200
    assert create(client, title="t" * 200).status_code == 200


@pytest.mark.parametrize("message", ["m" * 1001])
def test_create_message_length_validation(client, message):
    assert create(client, message=message).status_code == 422


def test_create_message_boundary_1000_allowed(client):
    assert create(client, message="m" * 1000).status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        [],
        "text",
        {"user_id": "abc", "title": "x"},
        {"user_id": 1, "title": 123},
        {"user_id": 1, "title": "x", "message": ["not", "text"]},
    ],
)
def test_create_rejects_malformed_payloads(client, payload):
    assert client.post(f"{BASE}/", json=payload).status_code == 422


def test_create_requires_json_body(client):
    assert client.post(f"{BASE}/").status_code == 422


# ---------------------------------------------------------------------------
# List
# ---------------------------------------------------------------------------


def test_list_requires_user_id(client):
    assert client.get(f"{BASE}/").status_code == 422
    assert client.get(f"{BASE}/?user_id=abc").status_code == 422


def test_list_only_returns_matching_user(client, db_session):
    mine = create_ok(client, user_id=1, title="Mine")
    db_session.add(Notification(user_id=2, title="Theirs", is_read=False))
    db_session.commit()
    r = client.get(f"{BASE}/?user_id=1")
    assert r.status_code == 200
    assert [n["id"] for n in r.json()] == [mine["id"]]
    # Reading somebody else's notifications is forbidden.
    assert client.get(f"{BASE}/?user_id=2").status_code == 403


def test_list_empty_for_new_user(client):
    assert client.get(f"{BASE}/?user_id=1").json() == []


def test_list_orders_newest_first(client, db_session, actor):
    actor["id"] = 5
    base = datetime(2026, 1, 1, 12, 0, 0)
    rows = []
    for idx, offset_hours in enumerate([0, 1, 2]):
        row = Notification(
            user_id=5,
            title=f"N{idx}",
            message=None,
            is_read=False,
            created_at=base + timedelta(hours=offset_hours),
        )
        db_session.add(row)
        rows.append(row)
    db_session.commit()
    listing = client.get(f"{BASE}/?user_id=5").json()
    assert [n["title"] for n in listing] == ["N2", "N1", "N0"]


def test_list_pagination_skip_and_limit(client):
    created = [create_ok(client, title=f"N{i}") for i in range(5)]
    first = client.get(f"{BASE}/?user_id=1&skip=0&limit=2").json()
    second = client.get(f"{BASE}/?user_id=1&skip=2&limit=2").json()
    third = client.get(f"{BASE}/?user_id=1&skip=4&limit=2").json()
    assert len(first) == 2 and len(second) == 2 and len(third) == 1
    assert {n["id"] for n in first + second + third} == {n["id"] for n in created}
    assert client.get(f"{BASE}/?user_id=1&skip=10").json() == []


@pytest.mark.parametrize("query", ["skip=-1", "limit=0", "limit=1001", "limit=abc", "skip=abc"])
def test_list_pagination_validation(client, query):
    assert client.get(f"{BASE}/?user_id=1&{query}").status_code == 422


def test_list_limit_bounds_accepted(client):
    assert client.get(f"{BASE}/?user_id=1&limit=1").status_code == 200
    assert client.get(f"{BASE}/?user_id=1&limit=1000").status_code == 200


def test_list_unread_only_filters_read(client):
    unread = create_ok(client, title="Unread")
    read = create_ok(client, title="Read")
    client.put(f"{BASE}/{read['id']}/read")
    r = client.get(f"{BASE}/?user_id=1&unread_only=true")
    assert [n["id"] for n in r.json()] == [unread["id"]]
    all_items = client.get(f"{BASE}/?user_id=1&unread_only=false").json()
    assert {n["id"] for n in all_items} == {unread["id"], read["id"]}


def test_list_unread_only_accepts_numeric_boolean(client):
    create_ok(client)
    read = create_ok(client, title="Read")
    client.put(f"{BASE}/{read['id']}/read")
    r = client.get(f"{BASE}/?user_id=1&unread_only=1")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["is_read"] is False


@pytest.mark.parametrize("value", ["maybe", "2"])
def test_list_unread_only_rejects_invalid_boolean(client, value):
    assert client.get(f"{BASE}/?user_id=1&unread_only={value}").status_code == 422


# ---------------------------------------------------------------------------
# Read / unread transitions
# ---------------------------------------------------------------------------


def test_mark_read_and_unread_round_trip(client):
    created = create_ok(client)
    assert created["is_read"] is False

    marked = client.put(f"{BASE}/{created['id']}/read")
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True
    assert client.get(f"{BASE}/?user_id=1").json()[0]["is_read"] is True

    unmarked = client.put(f"{BASE}/{created['id']}/unread")
    assert unmarked.status_code == 200
    assert unmarked.json()["is_read"] is False


def test_mark_read_is_idempotent(client):
    created = create_ok(client)
    first = client.put(f"{BASE}/{created['id']}/read").json()
    second = client.put(f"{BASE}/{created['id']}/read").json()
    assert first["is_read"] is True and second["is_read"] is True
    assert first["id"] == second["id"]


def test_mark_unread_is_idempotent(client):
    created = create_ok(client)
    for _ in range(2):
        r = client.put(f"{BASE}/{created['id']}/unread")
        assert r.status_code == 200
        assert r.json()["is_read"] is False


def test_mark_read_does_not_touch_other_notifications(client):
    first = create_ok(client, title="First")
    second = create_ok(client, title="Second")
    client.put(f"{BASE}/{first['id']}/read")
    listing = {n["id"]: n for n in client.get(f"{BASE}/?user_id=1").json()}
    assert listing[first["id"]]["is_read"] is True
    assert listing[second["id"]]["is_read"] is False


def test_mark_read_missing_returns_404(client):
    r = client.put(f"{BASE}/424242/read")
    assert r.status_code == 404
    assert r.json()["detail"] == "Notification not found"


def test_mark_unread_missing_returns_404(client):
    r = client.put(f"{BASE}/424242/unread")
    assert r.status_code == 404
    assert r.json()["detail"] == "Notification not found"


@pytest.mark.parametrize("action", ["read", "unread"])
def test_mark_invalid_id_returns_422(client, action):
    assert client.put(f"{BASE}/abc/{action}").status_code == 422


# ---------------------------------------------------------------------------
# Unread count
# ---------------------------------------------------------------------------


def test_unread_count_zero_for_new_user(client):
    r = client.get(f"{BASE}/1/unread-count")
    assert r.status_code == 200
    assert r.json() == {"user_id": 1, "unread_count": 0}
    assert client.get(f"{BASE}/123/unread-count").status_code == 403


def test_unread_count_counts_only_users_unread(client, actor, db_session):
    first = create_ok(client, user_id=1)
    create_ok(client, user_id=1, title="Second")
    read = create_ok(client, user_id=1, title="Third")
    db_session.add(Notification(user_id=2, title="Other user", is_read=False))
    db_session.commit()
    client.put(f"{BASE}/{read['id']}/read")

    assert client.get(f"{BASE}/1/unread-count").json() == {"user_id": 1, "unread_count": 2}
    assert client.get(f"{BASE}/2/unread-count").status_code == 403
    actor["id"] = 2
    assert client.get(f"{BASE}/2/unread-count").json() == {"user_id": 2, "unread_count": 1}
    actor["id"] = 1

    client.put(f"{BASE}/{first['id']}/read")
    assert client.get(f"{BASE}/1/unread-count").json() == {"user_id": 1, "unread_count": 1}


def test_unread_count_reflects_unread_transition(client, actor):
    actor["id"] = 3
    created = create_ok(client, user_id=3)
    before = client.get(f"{BASE}/3/unread-count").json()["unread_count"]
    client.put(f"{BASE}/{created['id']}/read")
    after_read = client.get(f"{BASE}/3/unread-count").json()["unread_count"]
    client.put(f"{BASE}/{created['id']}/unread")
    after_unread = client.get(f"{BASE}/3/unread-count").json()["unread_count"]
    assert (before, after_read, after_unread) == (1, 0, 1)


@pytest.mark.parametrize("user_id", ["abc", ""])
def test_unread_count_requires_integer_user_id(client, user_id):
    assert client.get(f"{BASE}/{user_id}/unread-count").status_code in (404, 422)


# ---------------------------------------------------------------------------
# Unsupported methods
# ---------------------------------------------------------------------------


def test_delete_notification_not_implemented(client):
    created = create_ok(client)
    assert client.delete(f"{BASE}/{created['id']}").status_code in (404, 405)
    assert client.delete(f"{BASE}/").status_code == 405
    # The row is still there because deletion is not supported.
    rows = client.get(f"{BASE}/?user_id=1").json()
    assert [n["id"] for n in rows] == [created["id"]]


def test_root_without_slash_redirects(client):
    r = client.get(f"{BASE}", follow_redirects=False)
    assert r.status_code in (307, 308)
    assert r.headers["location"].endswith(f"{BASE}/")


# ---------------------------------------------------------------------------
# Security: authentication and per-user ownership
# ---------------------------------------------------------------------------

import base64 as _base64
import hashlib as _hashlib
import hmac as _hmac
import json as _json
import time as _time
from datetime import timedelta

from jose import jwt as _jwt

from app.auth import ALGORITHM as _ALG, SECRET_KEY as _KEY


def _make_token(uid=1, email="user1@test.com", secret=_KEY, exp_delta=timedelta(minutes=30), **extra):
    claims = {"sub": email, "uid": uid, "exp": datetime.now(timezone.utc) + exp_delta}
    claims.update(extra)
    return _jwt.encode(claims, secret, algorithm=_ALG)


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", f"{BASE}/"),
        ("GET", f"{BASE}/?user_id=1"),
        ("GET", f"{BASE}/preferences"),
        ("PUT", f"{BASE}/preferences"),
        ("PUT", f"{BASE}/1/read"),
        ("PUT", f"{BASE}/1/unread"),
        ("GET", f"{BASE}/1/unread-count"),
    ],
)
def test_all_routes_require_authentication(raw_client, method, path):
    r = raw_client.request(method, path)
    assert r.status_code == 401
    assert r.headers.get("www-authenticate") == "Bearer"


def test_garbage_authorization_header_is_rejected(raw_client):
    r = raw_client.get(f"{BASE}/?user_id=1", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


def test_expired_and_wrong_secret_tokens_are_rejected(raw_client):
    expired = _make_token(exp_delta=timedelta(minutes=-5))
    wrong = _make_token(secret="not-the-secret")
    assert raw_client.get(f"{BASE}/?user_id=1", headers=_bearer(expired)).status_code == 401
    assert raw_client.get(f"{BASE}/?user_id=1", headers=_bearer(wrong)).status_code == 401


def test_token_missing_uid_or_with_invalid_uid_is_rejected(raw_client):
    no_uid = _jwt.encode(
        {"sub": "user1@test.com", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        _KEY,
        algorithm=_ALG,
    )
    assert raw_client.get(f"{BASE}/?user_id=1", headers=_bearer(no_uid)).status_code == 401
    bad_uid = _make_token(uid=0)
    assert raw_client.get(f"{BASE}/?user_id=1", headers=_bearer(bad_uid)).status_code == 401
    blank_sub = _make_token(uid=1, email="   ")
    assert raw_client.get(f"{BASE}/?user_id=1", headers=_bearer(blank_sub)).status_code == 401


def test_valid_token_scopes_routes_to_token_user(raw_client):
    headers = _bearer(_make_token(uid=1))
    created = raw_client.post(f"{BASE}/", headers=headers, json={"user_id": 1, "title": "Mine"})
    assert created.status_code == 200
    listing = raw_client.get(f"{BASE}/?user_id=1", headers=headers)
    assert listing.status_code == 200
    assert [n["title"] for n in listing.json()] == ["Mine"]
    assert raw_client.get(f"{BASE}/?user_id=2", headers=headers).status_code == 403
    assert raw_client.get(f"{BASE}/1/unread-count", headers=headers).json()["unread_count"] == 1
    assert raw_client.put(f"{BASE}/{created.json()['id']}/read", headers=headers).status_code == 200


def test_health_stays_public(raw_client):
    assert raw_client.get("/health").status_code == 200
    assert raw_client.get(f"{BASE}/health").status_code == 200


def test_caller_cannot_create_notification_for_another_user(client):
    r = client.post(f"{BASE}/", json={"user_id": 200, "title": "Spoofed"})
    assert r.status_code == 403
    assert r.json()["detail"] == "Cannot create notifications for another user"


def test_any_caller_cannot_mark_another_users_notification_read(client, db_session):
    victim = Notification(user_id=100, title="Victim", is_read=False)
    db_session.add(victim)
    db_session.commit()
    db_session.refresh(victim)
    hijack = client.put(f"{BASE}/{victim.id}/read")
    assert hijack.status_code == 404
    assert client.put(f"{BASE}/{victim.id}/unread").status_code == 404
    db_session.expire_all()
    assert db_session.query(Notification).filter(Notification.id == victim.id).first().is_read is False


def test_caller_cannot_read_another_users_unread_count(client):
    assert client.get(f"{BASE}/200/unread-count").status_code == 403


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------


def test_preferences_defaults(client):
    r = client.get(f"{BASE}/preferences")
    assert r.status_code == 200
    assert r.json() == {"assigned": True, "comments": True, "status": False, "digest": True}


def test_preferences_partial_update_and_persistence(client):
    r = client.put(f"{BASE}/preferences", json={"status": True, "digest": False})
    assert r.status_code == 200
    assert r.json() == {"assigned": True, "comments": True, "status": True, "digest": False}
    assert client.get(f"{BASE}/preferences").json() == {
        "assigned": True,
        "comments": True,
        "status": True,
        "digest": False,
    }


def test_preferences_are_per_user(client, actor):
    client.put(f"{BASE}/preferences", json={"assigned": False})
    assert client.get(f"{BASE}/preferences").json()["assigned"] is False
    actor["id"] = 2
    assert client.get(f"{BASE}/preferences").json()["assigned"] is True


def test_preferences_reject_invalid_types(client):
    assert client.put(f"{BASE}/preferences", json={"assigned": "maybe"}).status_code == 422

# ---------------------------------------------------------------------------
# CORS (app-level middleware)
# ---------------------------------------------------------------------------


def test_cors_allows_any_origin_without_credentials(client):
    r = client.get("/health", headers={"Origin": "http://example.com"})
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "*"
    assert "access-control-allow-credentials" not in r.headers


def test_cors_preflight_is_answered(client):
    r = client.options(
        f"{BASE}/",
        headers={
            "Origin": "http://example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, authorization",
        },
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == "*"
    assert "POST" in r.headers.get("access-control-allow-methods", "")


# ---------------------------------------------------------------------------
# Model / schema invariants
# ---------------------------------------------------------------------------


def test_model_table_has_expected_indexes():
    table = Notification.__table__
    assert table.name == "notifications"
    index_names = {index.name for index in table.indexes}
    assert "ix_notification_user_read" in index_names
    assert {"user_id", "is_read"}.issubset({column.name for column in table.columns})


def test_database_rejects_notification_without_title(db_session):
    db_session.add(Notification(user_id=1, title=None))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_database_rejects_notification_without_user(db_session):
    db_session.add(Notification(user_id=None, title="No owner"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

