from fastapi.testclient import TestClient
import api
from mcp_server.observability import observability_store


def test_observability_tracks_real_traffic_errors_latency_and_devices():
    client = TestClient(api.app)

    before = client.get("/api/metrics/live").json()
    before_total = before["traffic"]["total_requests"]
    before_errors = before["errors"]["failed_requests"]

    # 1. Perform real successful actions
    r1 = client.get("/")
    assert r1.status_code == 200
    r2 = client.get("/api/case/CB-204")
    assert r2.status_code == 200
    r3 = client.post("/api/audit", json={})
    assert r3.status_code == 200

    # 2. Trigger a real 404 error so Error Monitoring is verified
    r4 = client.get("/api/does-not-exist-check")
    assert r4.status_code == 404

    # 3. Query metrics twice — polling /api/metrics/live must NOT inflate request count
    snap1 = client.get("/api/metrics/live").json()
    snap2 = client.get("/api/metrics/live").json()

    assert snap1["traffic"]["total_requests"] == before_total + 4
    assert snap2["traffic"]["total_requests"] == snap1["traffic"]["total_requests"]
    assert snap1["traffic"]["requests_per_minute"] >= 4
    assert snap1["errors"]["failed_requests"] == before_errors + 1
    assert snap1["errors"]["error_rate_pct"] > 0
    assert snap1["latency"]["avg_ms"] >= 0
    assert snap1["latency"]["p95_ms"] >= snap1["latency"]["p50_ms"]
    assert snap1["active_users"]["count"] >= 1


def test_observability_dashboard_html_serves():
    client = TestClient(api.app)
    resp = client.get("/observability")
    assert resp.status_code == 200
    assert "Live Application Observability" in resp.text


def test_observability_reset_clears_metrics_without_self_counting():
    client = TestClient(api.app)
    client.get("/api/case/CB-204")
    before = client.get("/api/metrics/live").json()
    assert before["traffic"]["total_requests"] >= 1

    reset_resp = client.post("/api/metrics/reset")
    assert reset_resp.status_code == 200
    after = reset_resp.json()
    assert after["traffic"]["total_requests"] == 0
    assert after["traffic"]["requests_per_minute"] == 0
    assert after["errors"]["failed_requests"] == 0
    assert after["active_users"]["count"] == 0
    assert after["health"] == "IDLE"
