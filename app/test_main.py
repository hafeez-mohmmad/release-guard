"""Tests for the Release Guard app."""
from fastapi.testclient import TestClient

import main

client = TestClient(main.app)


def test_home():
    assert client.get("/").status_code == 200


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_version():
    assert client.get("/version").json()["version"] == main.APP_VERSION


def test_metrics():
    client.get("/health")
    text = client.get("/metrics").text
    assert 'http_requests_total{path="/health",status="200"}' in text
    assert "http_request_duration_seconds" in text


def test_fail_rate_in_production(monkeypatch):
    monkeypatch.setattr(main, "APP_ENV", "production")
    monkeypatch.setattr(main, "FAIL_RATE", 1.0)
    assert client.get("/").status_code == 500
    assert client.get("/health").status_code == 200


def test_fail_rate_ignored_outside_production(monkeypatch):
    monkeypatch.setattr(main, "APP_ENV", "development")
    monkeypatch.setattr(main, "FAIL_RATE", 1.0)
    assert client.get("/").status_code == 200


def test_demo_failure():
 assert False
