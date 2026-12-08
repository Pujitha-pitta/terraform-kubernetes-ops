import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_home_lists_next_steps():
    body = client.get("/").json()
    assert body["service"]
    assert "/metrics" in body["next"]


def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_readyz_ready_by_default(monkeypatch):
    monkeypatch.delenv("APP_READY", raising=False)
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.parametrize("value", ["false", "FALSE", "no"])
def test_readyz_unready_when_disabled(monkeypatch, value):
    monkeypatch.setenv("APP_READY", value)
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "not ready"}


def test_info_reports_environment(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("HOSTNAME", "pod-123")
    body = client.get("/info").json()
    assert body["environment"] == "test"
    assert body["hostname"] == "pod-123"


def test_error_endpoint_returns_500():
    response = client.get("/error")
    assert response.status_code == 500


def test_metrics_exposes_request_counters():
    client.get("/healthz")
    client.get("/error")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    text = response.text
    assert 'http_requests_total{method="GET",route="/healthz",status_code="200"}' in text
    assert 'http_requests_total{method="GET",route="/error",status_code="500"}' in text
    assert "http_request_duration_seconds_bucket" in text
    assert "app_build_info" in text


def test_unknown_paths_do_not_create_new_route_labels():
    client.get("/does-not-exist-abc")
    client.get("/does-not-exist-xyz")
    text = client.get("/metrics").text
    assert "does-not-exist" not in text
    assert 'route="unmatched",status_code="404"' in text


def test_request_log_is_structured_json(caplog):
    caplog.set_level("INFO", logger="ops-demo")
    client.get("/info")
    assert any('"route": "/info"' in record.getMessage() for record in caplog.records)
