"""Small latency baseline for the local demo profile.

Run with the stack up:
  .\\.envs\\zlr\\python.exe scripts\\bench_light.py
"""
from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:11040"


def timed(fn, n=5):
    vals = []
    for _ in range(n):
        t0 = time.perf_counter()
        try:
            fn()
            vals.append((time.perf_counter() - t0) * 1000)
        except Exception:
            pass
    if not vals:
        return None
    return {"p50_ms": round(statistics.median(vals), 1), "min_ms": round(min(vals), 1), "max_ms": round(max(vals), 1)}


def main() -> int:
    out = {}
    for name, url in {
        "web_health": BASE + "/health",
        "asr_health": "http://127.0.0.1:11001/health",
        "tts_health": "http://127.0.0.1:11004/health",
        "emotion_health": "http://127.0.0.1:11020/health",
    }.items():
        out[name] = timed(lambda u=url: requests.get(u, timeout=3))

    s = requests.Session()
    s.post(BASE + "/api/auth/login", json={"username": "demo", "password": "demo12345"}, timeout=10)
    csrf = s.cookies.get("zlr_csrf", "")
    out["suggest"] = timed(lambda: s.post(
        BASE + "/api/assistant/suggest",
        json={"text": "今天好累", "incoming": "今天好累", "contact": "小美"},
        headers={"X-CSRF-Token": csrf}, timeout=90,
    ), n=1)
    out["chat"] = timed(lambda: s.post(
        BASE + "/api/chat",
        json={"text": "在吗", "client_id": "bench"},
        headers={"X-CSRF-Token": csrf}, timeout=90,
    ), n=1)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (ROOT / "docs" / "results").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "results" / "bench_light.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
