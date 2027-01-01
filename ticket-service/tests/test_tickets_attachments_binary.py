"""Tests for binary attachment upload/download/delete endpoints."""

import os
from pathlib import Path

import pytest

from app import access as access_module
from app.routes import tickets as ticket_routes


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(ticket_routes, "UPLOAD_DIR", tmp_path)
    return tmp_path


def test_upload_stores_binary_and_reports_metadata(client, make_ticket, upload_dir):
    ticket = make_ticket()
    r = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("report.bin", b"\x00\x01hello-binary\xff", "application/octet-stream")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["file_name"] == "report.bin"
    assert body["file_size"] == 15
    assert body["ticket_id"] == ticket["id"]
    assert body["uploaded_by_id"] == 1
    assert body["file_url"] == f"/tickets/attachments/{body['id']}/download"
    stored = list(upload_dir.iterdir())
    assert len(stored) == 1
    assert stored[0].read_bytes() == b"\x00\x01hello-binary\xff"


def test_download_returns_exact_bytes_and_filename(client, make_ticket, upload_dir):
    ticket = make_ticket()
    payload = b"binary\x00data\x01\x02" * 100
    uploaded = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("photo.png", payload, "image/png")},
    ).json()
    r = client.get(f"/tickets/attachments/{uploaded['id']}/download")
    assert r.status_code == 200
    assert r.content == payload
    assert "photo.png" in r.headers["content-disposition"]
    assert r.headers["content-type"] == "application/octet-stream"


def test_upload_list_shows_attachment(client, make_ticket, upload_dir):
    ticket = make_ticket()
    client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("a.txt", b"aaa", "text/plain")},
    )
    listing = client.get(f"/tickets/{ticket['id']}/attachments")
    assert listing.status_code == 200
    assert [item["file_name"] for item in listing.json()] == ["a.txt"]


def test_download_missing_attachment_returns_404(client, upload_dir):
    assert client.get("/tickets/attachments/999/download").status_code == 404


def test_download_returns_404_when_stored_file_is_missing(client, make_ticket, upload_dir):
    ticket = make_ticket()
    uploaded = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("gone.txt", b"data", "text/plain")},
    ).json()
    for path in upload_dir.iterdir():
        path.unlink()
    assert client.get(f"/tickets/attachments/{uploaded['id']}/download").status_code == 404


def test_delete_attachment_removes_row_and_file(client, make_ticket, upload_dir):
    ticket = make_ticket()
    uploaded = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("del.txt", b"data", "text/plain")},
    ).json()
    r = client.delete(f"/tickets/attachments/{uploaded['id']}")
    assert r.status_code == 204
    assert list(upload_dir.iterdir()) == []
    assert client.get(f"/tickets/attachments/{uploaded['id']}/download").status_code == 404
    assert client.delete("/tickets/attachments/999").status_code == 404


def test_delete_ticket_removes_attachment_files(client, make_ticket, upload_dir):
    ticket = make_ticket()
    client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("t.txt", b"data", "text/plain")},
    )
    assert client.delete(f"/tickets/{ticket['id']}").status_code == 204
    assert list(upload_dir.iterdir()) == []


def test_upload_rejects_oversized_file(client, make_ticket, upload_dir, monkeypatch):
    monkeypatch.setattr(ticket_routes, "MAX_UPLOAD_BYTES", 10)
    ticket = make_ticket()
    r = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("big.bin", b"x" * 11, "application/octet-stream")},
    )
    assert r.status_code == 413
    assert list(upload_dir.iterdir()) == []


def test_upload_empty_file_allowed(client, make_ticket, upload_dir):
    ticket = make_ticket()
    r = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert r.status_code == 200
    assert r.json()["file_size"] == 0


def test_upload_strips_directory_traversal_from_filename(client, make_ticket, upload_dir):
    ticket = make_ticket()
    r = client.post(
        f"/tickets/{ticket['id']}/attachments/upload",
        files={"file": ("../../etc/passwd", b"safe", "text/plain")},
    )
    assert r.status_code == 200
    assert r.json()["file_name"] == "passwd"
    assert [p.name for p in upload_dir.iterdir()] != ["passwd"]


def test_upload_missing_file_field_returns_422(client, make_ticket, upload_dir):
    ticket = make_ticket()
    assert client.post(f"/tickets/{ticket['id']}/attachments/upload").status_code == 422


def test_upload_missing_ticket_returns_404(client, upload_dir):
    r = client.post(
        "/tickets/9999/attachments/upload",
        files={"file": ("x.txt", b"x", "text/plain")},
    )
    assert r.status_code == 404
