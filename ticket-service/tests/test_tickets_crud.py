"""Ticket CRUD, validation, filters, pagination and lifecycle tests."""

from datetime import datetime, timezone

import pytest


VALID_STATUSES = ["TODO", "IN_PROGRESS", "IN_REVIEW", "TESTING", "DONE", "BLOCKED", "CANCELLED"]
VALID_TYPES = ["IT", "DEV", "BUG"]
VALID_PRIORITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL", "BLOCKER"]
VALID_SEVERITIES = ["Trivial", "Minor", "Major", "Critical", "Blocker"]
VALID_RESOLUTIONS = ["Fixed", "Won't Fix", "Duplicate", "Cannot Reproduce", "By Design", "Invalid"]


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

def test_create_ticket_applies_defaults_and_reporter(client, actor, ticket_payload):
    r = client.post("/tickets/", json={"title": "Minimal", "project_id": 3})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] >= 1
    assert body["title"] == "Minimal"
    assert body["description"] is None
    assert body["ticket_type"] == "DEV"
    assert body["status"] == "TODO"
    assert body["priority"] == "MEDIUM"
    assert body["severity"] is None
    assert body["project_id"] == 3
    assert body["reporter_id"] == actor["id"]
    assert body["comments"] == []
    assert body["closed_at"] is None
    assert body["resolution"] is None
    assert body["created_at"]


def test_create_ticket_all_fields(client, ticket_payload):
    payload = ticket_payload(
        title="Full ticket",
        description="Long description",
        ticket_type="BUG",
        status="IN_REVIEW",
        priority="CRITICAL",
        severity="Major",
        sprint_id=2,
        assignee_id=7,
        story_points=8,
        due_date="2026-12-31T00:00:00Z",
    )
    r = client.post("/tickets/", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["ticket_type"] == "BUG"
    assert body["status"] == "IN_REVIEW"
    assert body["priority"] == "CRITICAL"
    assert body["severity"] == "Major"
    assert body["sprint_id"] == 2
    assert body["assignee_id"] == 7
    assert body["story_points"] == 8
    assert body["due_date"].startswith("2026-12-31")


@pytest.mark.parametrize("status", VALID_STATUSES)
def test_create_accepts_each_status(client, status, ticket_payload):
    r = client.post("/tickets/", json=ticket_payload(status=status))
    assert r.status_code == 200
    assert r.json()["status"] == status


@pytest.mark.parametrize("ticket_type", VALID_TYPES)
def test_create_accepts_each_type(client, ticket_type, ticket_payload):
    r = client.post("/tickets/", json=ticket_payload(ticket_type=ticket_type))
    assert r.status_code == 200
    assert r.json()["ticket_type"] == ticket_type


@pytest.mark.parametrize("priority", VALID_PRIORITIES)
def test_create_accepts_each_priority(client, priority, ticket_payload):
    r = client.post("/tickets/", json=ticket_payload(priority=priority))
    assert r.status_code == 200
    assert r.json()["priority"] == priority


@pytest.mark.parametrize("severity", VALID_SEVERITIES)
def test_create_accepts_each_severity(client, severity, ticket_payload):
    r = client.post("/tickets/", json=ticket_payload(ticket_type="BUG", severity=severity))
    assert r.status_code == 200
    assert r.json()["severity"] == severity


def test_created_ticket_does_not_record_closed_at_for_done(client, ticket_payload):
    # closed_at is only set by the update handler.
    r = client.post("/tickets/", json=ticket_payload(status="DONE"))
    assert r.status_code == 200
    assert r.json()["closed_at"] is None


def test_create_ignores_client_supplied_id_reporter_closed_at(client, actor, ticket_payload):
    payload = ticket_payload()
    payload.update({"id": 999, "reporter_id": 555, "closed_at": "2026-01-01T00:00:00Z"})
    r = client.post("/tickets/", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["id"] != 999
    assert body["reporter_id"] == actor["id"]
    assert body["closed_at"] is None


@pytest.mark.parametrize("title", ["", "t" * 201])
def test_create_title_length_validation(client, title):
    r = client.post("/tickets/", json={"title": title, "project_id": 1})
    assert r.status_code == 422


def test_create_title_boundaries_accepted(client):
    assert client.post("/tickets/", json={"title": "t", "project_id": 1}).status_code == 200
    assert client.post("/tickets/", json={"title": "t" * 200, "project_id": 1}).status_code == 200


def test_create_requires_title(client):
    assert client.post("/tickets/", json={"project_id": 1}).status_code == 422


def test_create_requires_positive_project_id(client):
    assert client.post("/tickets/", json={"title": "No project"}).status_code == 422
    assert client.post("/tickets/", json={"title": "Zero", "project_id": 0}).status_code == 422
    assert client.post("/tickets/", json={"title": "Neg", "project_id": -1}).status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("description", "d" * 5001),
        ("ticket_type", "TASK"),
        ("ticket_type", "dev"),
        ("status", "OPEN"),
        ("status", "in_progress"),
        ("priority", "URGENT"),
        ("priority", "medium"),
        ("severity", "critical"),
        ("severity", "Unknown"),
        ("sprint_id", 0),
        ("sprint_id", -5),
        ("assignee_id", 0),
        ("assignee_id", -1),
        ("story_points", -1),
        ("story_points", 101),
        ("due_date", "not-a-date"),
    ],
)
def test_create_field_validation(client, ticket_payload, field, value):
    r = client.post("/tickets/", json=ticket_payload(**{field: value}))
    assert r.status_code == 422


def test_create_field_boundaries_accepted(client, ticket_payload):
    assert client.post("/tickets/", json=ticket_payload(description="d" * 5000)).status_code == 200
    assert client.post("/tickets/", json=ticket_payload(story_points=0)).status_code == 200
    assert client.post("/tickets/", json=ticket_payload(story_points=100)).status_code == 200
    assert client.post("/tickets/", json=ticket_payload(assignee_id=1, sprint_id=1)).status_code == 200
    assert client.post("/tickets/", json=ticket_payload(description=None, severity=None)).status_code == 200


# ---------------------------------------------------------------------------
# List / filters / pagination
# ---------------------------------------------------------------------------

@pytest.fixture
def seeded(make_ticket, actor):
    def create(reporter, **overrides):
        actor["id"] = reporter
        return make_ticket(**overrides)

    tickets = [
        create(1, title="A1", project_id=1, status="TODO", ticket_type="DEV", priority="LOW", assignee_id=10),
        create(2, title="A2", project_id=1, status="DONE", ticket_type="BUG", priority="HIGH", assignee_id=11),
        create(1, title="B1", project_id=2, status="IN_PROGRESS", ticket_type="IT", priority="CRITICAL"),
        create(2, title="B2", project_id=2, status="TODO", ticket_type="BUG", priority="HIGH"),
        create(1, title="C1", project_id=3, status="BLOCKED", ticket_type="DEV", priority="MEDIUM", assignee_id=10),
    ]
    actor["id"] = 1
    return tickets


def _titles(response):
    assert response.status_code == 200
    return sorted(item["title"] for item in response.json())


def test_list_all_tickets(client, seeded):
    r = client.get("/tickets/")
    assert len(r.json()) == 5
    assert _titles(r) == ["A1", "A2", "B1", "B2", "C1"]


def test_filter_by_project(client, seeded):
    assert _titles(client.get("/tickets/?project_id=1")) == ["A1", "A2"]
    assert _titles(client.get("/tickets/?project_id=2")) == ["B1", "B2"]
    assert _titles(client.get("/tickets/?project_id=99")) == []


def test_filter_by_status(client, seeded):
    assert _titles(client.get("/tickets/?status=TODO")) == ["A1", "B2"]
    assert _titles(client.get("/tickets/?status=DONE")) == ["A2"]
    assert _titles(client.get("/tickets/?status=CANCELLED")) == []


def test_filter_by_type(client, seeded):
    assert _titles(client.get("/tickets/?ticket_type=BUG")) == ["A2", "B2"]
    assert _titles(client.get("/tickets/?ticket_type=IT")) == ["B1"]


def test_filter_by_priority(client, seeded):
    assert _titles(client.get("/tickets/?priority=HIGH")) == ["A2", "B2"]
    assert _titles(client.get("/tickets/?priority=LOW")) == ["A1"]


def test_filter_by_assignee(client, seeded):
    assert _titles(client.get("/tickets/?assignee_id=10")) == ["A1", "C1"]
    assert _titles(client.get("/tickets/?assignee_id=11")) == ["A2"]


def test_filter_by_reporter(client, seeded):
    assert _titles(client.get("/tickets/?reporter_id=2")) == ["A2", "B2"]


def test_combined_filters(client, seeded):
    assert _titles(client.get("/tickets/?project_id=2&status=TODO&ticket_type=BUG&priority=HIGH")) == ["B2"]
    assert _titles(client.get("/tickets/?project_id=1&status=TODO&ticket_type=BUG")) == []


def test_unknown_query_params_are_ignored(client, seeded):
    r = client.get("/tickets/?bogus=ignored")
    assert r.status_code == 200
    assert len(r.json()) == 5


@pytest.mark.parametrize(
    "query",
    [
        "project_id=0",
        "project_id=abc",
        "status=OPEN",
        "status=todo",
        "ticket_type=TASK",
        "priority=NONE",
        "assignee_id=0",
        "reporter_id=-1",
        "skip=-1",
        "limit=0",
        "limit=1001",
        "limit=abc",
    ],
)
def test_invalid_filters_return_422(client, query):
    assert client.get(f"/tickets/?{query}").status_code == 422


def test_pagination(client, seeded):
    first = client.get("/tickets/?limit=2&skip=0").json()
    second = client.get("/tickets/?limit=2&skip=2").json()
    third = client.get("/tickets/?limit=2&skip=4").json()
    assert len(first) == 2 and len(second) == 2 and len(third) == 1
    ids = {t["id"] for t in first + second + third}
    assert len(ids) == 5
    assert client.get("/tickets/?skip=10").json() == []


def test_list_embeds_comments(client, make_ticket):
    ticket = make_ticket(title="With comments")
    client.post(f"/tickets/{ticket['id']}/comments", json={"content": "First"})
    client.post(f"/tickets/{ticket['id']}/comments", json={"content": "Second"})
    r = client.get("/tickets/")
    assert len(r.json()[0]["comments"]) == 2
    assert [c["content"] for c in r.json()[0]["comments"]] == ["First", "Second"]


def test_list_returns_cancelled_and_blocked_tickets(client, make_ticket):
    make_ticket(title="Blocked", status="BLOCKED")
    make_ticket(title="Cancelled", status="CANCELLED")
    r = client.get("/tickets/")
    assert len(r.json()) == 2


# ---------------------------------------------------------------------------
# Get / update / delete
# ---------------------------------------------------------------------------

def test_get_ticket_includes_comments(client, make_ticket):
    ticket = make_ticket(title="Detail")
    client.post(f"/tickets/{ticket['id']}/comments", json={"content": "Hello"})
    r = client.get(f"/tickets/{ticket['id']}")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == ticket["id"]
    assert [c["content"] for c in body["comments"]] == ["Hello"]


def test_get_missing_ticket_404(client):
    r = client.get("/tickets/424242")
    assert r.status_code == 404
    assert r.json()["detail"] == "Ticket not found"


def test_get_invalid_ticket_id_422(client):
    assert client.get("/tickets/not-a-number").status_code == 422


def test_update_ticket_title_and_fields(client, make_ticket):
    ticket = make_ticket(title="Before")
    r = client.put(
        f"/tickets/{ticket['id']}",
        json={
            "title": "After",
            "description": "New description",
            "ticket_type": "BUG",
            "priority": "BLOCKER",
            "severity": "Critical",
            "assignee_id": 5,
            "story_points": 13,
            "resolution": "Fixed",
            "sprint_id": 4,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "After"
    assert body["description"] == "New description"
    assert body["ticket_type"] == "BUG"
    assert body["priority"] == "BLOCKER"
    assert body["severity"] == "Critical"
    assert body["assignee_id"] == 5
    assert body["story_points"] == 13
    assert body["resolution"] == "Fixed"
    assert body["sprint_id"] == 4


@pytest.mark.parametrize("status", VALID_STATUSES)
def test_update_accepts_each_status(client, make_ticket, status):
    ticket = make_ticket()
    r = client.put(f"/tickets/{ticket['id']}", json={"status": status})
    assert r.status_code == 200
    assert r.json()["status"] == status


def test_update_to_done_sets_closed_at(client, make_ticket):
    ticket = make_ticket()
    assert ticket["closed_at"] is None
    r = client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"})
    assert r.status_code == 200
    closed = r.json()["closed_at"]
    assert closed is not None
    parsed = datetime.fromisoformat(closed.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        # SQLite drops the timezone offset, so the API returns a naive UTC timestamp.
        parsed = parsed.replace(tzinfo=timezone.utc)
    assert abs((datetime.now(timezone.utc) - parsed).total_seconds()) < 60


def test_reopening_clears_closed_at(client, make_ticket):
    ticket = make_ticket()
    client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"})
    r = client.put(f"/tickets/{ticket['id']}", json={"status": "IN_PROGRESS"})
    assert r.status_code == 200
    assert r.json()["closed_at"] is None


@pytest.mark.parametrize("status", ["BLOCKED", "CANCELLED", "IN_REVIEW", "TESTING", "TODO"])
def test_non_done_status_clears_closed_at(client, make_ticket, status):
    ticket = make_ticket()
    client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"})
    r = client.put(f"/tickets/{ticket['id']}", json={"status": status})
    assert r.json()["closed_at"] is None


def test_updating_other_fields_keeps_closed_at(client, make_ticket):
    ticket = make_ticket()
    closed = client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"}).json()["closed_at"]
    r = client.put(f"/tickets/{ticket['id']}", json={"title": "Renamed"})
    assert r.status_code == 200
    assert r.json()["closed_at"] == closed


def test_setting_done_twice_keeps_first_closed_at(client, make_ticket):
    ticket = make_ticket()
    first = client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"}).json()["closed_at"]
    second = client.put(f"/tickets/{ticket['id']}", json={"status": "DONE"}).json()["closed_at"]
    assert second == first


def test_explicit_closed_at_without_status_is_persisted(client, make_ticket):
    ticket = make_ticket()
    r = client.put(f"/tickets/{ticket['id']}", json={"closed_at": "2026-02-03T04:05:06Z"})
    assert r.status_code == 200
    assert r.json()["closed_at"].startswith("2026-02-03T04:05:06")


def test_update_accepts_each_resolution(client, make_ticket):
    ticket = make_ticket()
    for value in VALID_RESOLUTIONS:
        r = client.put(f"/tickets/{ticket['id']}", json={"resolution": value})
        assert r.status_code == 200, value
        assert r.json()["resolution"] == value


def test_update_ignores_unknown_fields(client, make_ticket):
    ticket = make_ticket(title="Keep")
    r = client.put(f"/tickets/{ticket['id']}", json={"title": "Kept", "project_id": 999, "id": 777})
    assert r.status_code == 200
    assert r.json()["title"] == "Kept"
    assert r.json()["project_id"] == ticket["project_id"]
    assert r.json()["id"] == ticket["id"]


def test_update_can_reassign_reporter(client, make_ticket):
    ticket = make_ticket()
    r = client.put(f"/tickets/{ticket['id']}", json={"reporter_id": 9})
    assert r.status_code == 200
    assert r.json()["reporter_id"] == 9


@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},
        {"title": "t" * 201},
        {"description": "d" * 5001},
        {"ticket_type": "BAD"},
        {"status": "BAD"},
        {"priority": "BAD"},
        {"severity": "bad"},
        {"sprint_id": 0},
        {"assignee_id": 0},
        {"reporter_id": 0},
        {"story_points": 101},
        {"story_points": -1},
        {"resolution": "Unknown"},
        {"due_date": "nope"},
        {"closed_at": "nope"},
    ],
)
def test_update_validation_errors(client, make_ticket, payload):
    ticket = make_ticket()
    assert client.put(f"/tickets/{ticket['id']}", json=payload).status_code == 422


def test_update_missing_ticket_404(client):
    r = client.put("/tickets/99999", json={"title": "Nope"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Ticket not found"


def test_update_with_empty_payload_is_noop(client, make_ticket):
    ticket = make_ticket(title="Same")
    r = client.put(f"/tickets/{ticket['id']}", json={})
    assert r.status_code == 200
    assert r.json()["title"] == "Same"
    assert r.json()["status"] == ticket["status"]


def test_delete_ticket(client, make_ticket):
    ticket = make_ticket(title="Delete me")
    r = client.delete(f"/tickets/{ticket['id']}")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get(f"/tickets/{ticket['id']}").status_code == 404
    assert client.delete(f"/tickets/{ticket['id']}").status_code == 404
    assert client.get("/tickets/").json() == []


def test_delete_ticket_removes_comments(client, make_ticket, db_session):
    from app.models import Comment

    ticket = make_ticket()
    client.post(f"/tickets/{ticket['id']}/comments", json={"content": "Bye"})
    assert db_session.query(Comment).count() == 1
    client.delete(f"/tickets/{ticket['id']}")
    db_session.expire_all()
    assert db_session.query(Comment).count() == 0


def test_delete_missing_ticket_404(client):
    r = client.delete("/tickets/88888")
    assert r.status_code == 404
    assert r.json()["detail"] == "Ticket not found"


def test_openapi_exposes_ticket_routes(client):
    schema = client.get("/openapi.json").json()
    for path in [
        "/tickets/",
        "/tickets/{ticket_id}",
        "/tickets/{ticket_id}/comments",
        "/tickets/comments/{comment_id}",
        "/tickets/{ticket_id}/attachments",
        "/comments/{comment_id}",
    ]:
        assert path in schema["paths"], path
