from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import hashlib
import math
import threading
import time
from typing import Any


IGNORED_PREFIXES = (
    "/api/metrics",
    "/observability",
    "/static/",
    "/favicon.ico",
)


def parse_device_label(user_agent: str) -> str:
    ua = (user_agent or "").lower()
    if not ua:
        return "Unknown Client"
    if "testclient" in ua or "pytest" in ua or "httpx" in ua:
        return "Automated Test / API"
    if "curl" in ua or "postman" in ua or "python" in ua:
        return "CLI / API Client"

    if "iphone" in ua or "ipad" in ua:
        os_name = "iOS"
    elif "android" in ua:
        os_name = "Android"
    elif "mac os" in ua or "macintosh" in ua:
        os_name = "macOS"
    elif "windows" in ua:
        os_name = "Windows"
    elif "linux" in ua:
        os_name = "Linux"
    else:
        os_name = "Device"

    if "edg/" in ua:
        browser = "Edge"
    elif "chrome/" in ua and "safari/" in ua:
        browser = "Chrome"
    elif "firefox/" in ua:
        browser = "Firefox"
    elif "safari/" in ua:
        browser = "Safari"
    else:
        browser = "Browser"

    return f"{os_name} · {browser}"


def make_fallback_device_id(client_ip: str, user_agent: str) -> str:
    raw = f"{client_ip or 'local'}|{user_agent or 'unknown'}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:10]


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 2)


class ObservabilityStore:
    """Thread-safe in-memory store for real application HTTP telemetry."""

    def __init__(self, max_events: int = 2000, active_window_sec: int = 300) -> None:
        self._lock = threading.Lock()
        self._events: deque[dict[str, Any]] = deque(maxlen=max_events)
        self._started_at = time.time()
        self._active_window_sec = active_window_sec

    def should_track(self, path: str) -> bool:
        if not path:
            return False
        for prefix in IGNORED_PREFIXES:
            if path == prefix or path.startswith(prefix):
                return False
        return True

    def record(
        self,
        method: str,
        path: str,
        status_code: int,
        latency_ms: float,
        device_id: str,
        user_agent: str = "",
    ) -> dict[str, Any]:
        now = time.time()
        entry = {
            "ts": now,
            "iso_time": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
            "method": method.upper(),
            "path": path,
            "status_code": int(status_code),
            "is_error": int(status_code) >= 400,
            "latency_ms": round(float(latency_ms), 2),
            "device_id": device_id,
            "device_label": parse_device_label(user_agent),
        }
        with self._lock:
            self._events.append(entry)
        return entry

    def reset(self) -> dict[str, Any]:
        with self._lock:
            self._events.clear()
            self._started_at = time.time()
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        now = time.time()
        with self._lock:
            events = list(self._events)

        total_requests = len(events)
        failed_requests = sum(1 for e in events if e["is_error"])
        error_rate_pct = round((failed_requests / total_requests) * 100.0, 2) if total_requests else 0.0

        # 1. Request Traffic (RPM in last 60s + 10-minute per-minute buckets)
        last_60s = [e for e in events if (now - e["ts"]) <= 60.0]
        rpm = len(last_60s)

        current_min = int(now // 60)
        buckets_map = {
            current_min - i: {"minute_offset": -i, "ok": 0, "errors": 0, "total": 0}
            for i in range(9, -1, -1)
        }
        for e in events:
            m = int(e["ts"] // 60)
            if m in buckets_map:
                buckets_map[m]["total"] += 1
                if e["is_error"]:
                    buckets_map[m]["errors"] += 1
                else:
                    buckets_map[m]["ok"] += 1
        rpm_series = list(buckets_map.values())

        # 2. Latency (Avg, P95 bonus, P50, Max)
        latencies = sorted(e["latency_ms"] for e in events)
        avg_latency_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        p50_latency_ms = _percentile(latencies, 50.0)
        p95_latency_ms = _percentile(latencies, 95.0)
        max_latency_ms = round(latencies[-1], 2) if latencies else 0.0

        # 3. Active Users / Devices in sliding 5-minute window
        active_map: dict[str, dict[str, Any]] = {}
        for e in events:
            age = now - e["ts"]
            if age <= self._active_window_sec:
                did = e["device_id"]
                if did not in active_map:
                    active_map[did] = {
                        "device_id": did[:8],
                        "label": e["device_label"],
                        "hits": 0,
                        "last_seen_sec": round(age, 1),
                    }
                active_map[did]["hits"] += 1
                if age < active_map[did]["last_seen_sec"]:
                    active_map[did]["last_seen_sec"] = round(age, 1)
                    active_map[did]["label"] = e["device_label"]
        active_devices = sorted(active_map.values(), key=lambda x: x["last_seen_sec"])

        # 4. Per-endpoint stats
        ep_map: dict[str, dict[str, Any]] = {}
        for e in events:
            key = f"{e['method']} {e['path']}"
            if key not in ep_map:
                ep_map[key] = {
                    "route": key,
                    "hits": 0,
                    "errors": 0,
                    "latencies": [],
                    "last_status": e["status_code"],
                }
            ep_map[key]["hits"] += 1
            if e["is_error"]:
                ep_map[key]["errors"] += 1
            ep_map[key]["latencies"].append(e["latency_ms"])
            ep_map[key]["last_status"] = e["status_code"]

        endpoints = []
        for row in ep_map.values():
            lats = sorted(row["latencies"])
            endpoints.append(
                {
                    "route": row["route"],
                    "hits": row["hits"],
                    "errors": row["errors"],
                    "avg_ms": round(sum(lats) / len(lats), 2),
                    "p95_ms": _percentile(lats, 95.0),
                    "last_status": row["last_status"],
                }
            )
        endpoints.sort(key=lambda r: r["hits"], reverse=True)

        # 5. Recent latency points + recent request logs
        recent_events = list(reversed(events[-50:]))
        latency_series = [
            {
                "latency_ms": e["latency_ms"],
                "is_error": e["is_error"],
                "path": e["path"],
                "status_code": e["status_code"],
            }
            for e in events[-30:]
        ]

        # Overall health status
        if total_requests == 0:
            health = "IDLE"
        elif error_rate_pct >= 20.0:
            health = "DEGRADED"
        elif error_rate_pct > 0 or p95_latency_ms > 1500.0:
            health = "WARNING"
        else:
            health = "HEALTHY"

        return {
            "health": health,
            "uptime_sec": int(now - self._started_at),
            "generated_at": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
            "traffic": {
                "requests_per_minute": rpm,
                "total_requests": total_requests,
                "rpm_series": rpm_series,
            },
            "errors": {
                "failed_requests": failed_requests,
                "error_rate_pct": error_rate_pct,
            },
            "latency": {
                "avg_ms": avg_latency_ms,
                "p50_ms": p50_latency_ms,
                "p95_ms": p95_latency_ms,
                "max_ms": max_latency_ms,
                "series": latency_series,
            },
            "active_users": {
                "count": len(active_devices),
                "window_minutes": self._active_window_sec // 60,
                "devices": active_devices,
            },
            "endpoints": endpoints,
            "recent_logs": recent_events,
        }


observability_store = ObservabilityStore()
