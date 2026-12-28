"""Tests for login and request checks (no database needed)."""
from fastapi.testclient import TestClient

import api

client = TestClient(api.app)


def test_health_is_open():
    assert client.get("/health").json() == {"status": "ok"}


def test_login_required(monkeypatch):
    monkeypatch.setenv("AGENT_PASSWORD", "test-only")
    assert client.get("/").status_code == 401
    assert client.get("/releases", auth=("admin", "wrong")).status_code == 401


def test_no_password_set_blocks_everyone(monkeypatch):
    monkeypatch.delenv("AGENT_PASSWORD", raising=False)
    assert client.get("/releases", auth=("admin", "")).status_code == 401


def test_incomplete_release_is_rejected(monkeypatch):
    monkeypatch.setenv("AGENT_PASSWORD", "test-only")
    reply = client.post("/assess", json={"version": "1"}, auth=("admin", "test-only"))
    assert reply.status_code == 422


def test_dashboard_escapes_text(monkeypatch):
    from datetime import datetime

    row = dict(id=1, created_at=datetime(2026, 1, 1), version="<script>", score=0,
               decision="deploy", status="approved", outcome=None,
               details=dict(reasons=[], llm_points=0, llm_reason="ok"))
    monkeypatch.setenv("AGENT_PASSWORD", "test-only")
    monkeypatch.setattr(api.db, "latest", lambda: [row])
    page = client.get("/", auth=("admin", "test-only")).text
    assert "<script>" not in page and "&lt;script&gt;" in page
