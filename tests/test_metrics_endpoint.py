import pytest

# Use Flask's test client so CI doesn't need a live server listening on :8080
from app import app

def test_metrics_endpoint():
    client = app.test_client()
    r = client.get("/metrics")
    assert r.status_code == 200
    body = r.data.decode("utf-8", errors="ignore")
    assert "http_requests_total" in body
