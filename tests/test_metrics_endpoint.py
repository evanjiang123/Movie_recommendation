import os
import requests


def test_metrics_endpoint():
    base = os.getenv("APP_BASE_URL", "http://localhost:8080")
    r = requests.get(f"{base}/metrics", timeout=5)
    assert r.status_code == 200
    assert "http_requests_total" in r.text
