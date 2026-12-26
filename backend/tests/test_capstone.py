import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest
from fastapi.testclient import TestClient

from app.main import app
from security_utils import assert_ssrf_safe, normalize_indicator

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_normalization_url_domain_phone():
    norm_url, _ = normalize_indicator("url", "HTTPS://Example.TEST:443/login?a=1")
    assert norm_url == "https://example.test/login?a=1"

    norm_domain, _ = normalize_indicator("domain", "HTTPS://Example.TEST/path")
    assert norm_domain == "example.test"

    norm_phone, _ = normalize_indicator("phone", "98765 43210")
    assert norm_phone == "+919876543210"


@pytest.mark.parametrize("unsafe_host", ["localhost", "127.0.0.1", "0.0.0.0", "192.168.1.1", "10.0.0.1"])
def test_ssrf_blocks_private_and_loopback_hosts(unsafe_host):
    with pytest.raises(ValueError):
        assert_ssrf_safe(unsafe_host)


def test_trustcheck_blocks_ssrf_url():
    res = client.get("/trustcheck/search", params={"type": "url", "value": "http://127.0.0.1/admin"})
    assert res.status_code == 400
    assert "blocked" in res.json()["detail"].lower()


def test_public_trustcheck_works_without_login_and_matches_official_directory():
    res = client.get("/trustcheck/search", params={"type": "phone", "value": "18001234"})
    assert res.status_code == 200
    body = res.json()
    assert body["indicator"]["normalized_value"] == "+9118001234"
    assert body["official_directory_match"] is not None
    assert "State Bank of India" in body["official_directory_match"]["organization"]
    assert "coverage_note" in body["history"]


def test_official_directory_endpoint():
    res = client.get("/trustcheck/official-directory")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) >= 4


def test_admin_routes_reject_unauthenticated_requests():
    for path in ("/admin/import-jobs", "/admin/audit-events"):
        res = client.get(path)
        assert res.status_code in (401, 403)


def test_graph_indicator_endpoint_returns_metrics_and_disclaimer():
    res = client.get("/graph/indicator", params={"type": "domain", "value": "example.test"})
    assert res.status_code == 200
    body = res.json()
    assert "nodes" in body
    assert "edges" in body
    assert "metrics" in body
    assert "disclaimer" in body