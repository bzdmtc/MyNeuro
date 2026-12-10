"""Real health snapshot for the admin console.

The browser-facing UI must not fake green dots: every call here performs a
short-timeout HTTP check and measures latency.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

SERVICES = [
    ("web", "Web API", "http://127.0.0.1:11040/health", 11040),
    ("asr", "语音识别", "http://127.0.0.1:11001/health", 11001),
    ("tts", "语音合成网关", "http://127.0.0.1:11004/health", 11004),
    ("tts_cosy", "CosyVoice2", "http://127.0.0.1:11005/health", 11005),
    ("emotion", "情绪模型", "http://127.0.0.1:11020/health", 11020),
    ("local_llm", "本地 Qwen", "http://127.0.0.1:11435/health", 11435),
]


def check_service(key: str, label: str, url: str, port: int) -> dict:
    t0 = time.perf_counter()
    checked = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        r = requests.get(url, timeout=1.8)
        latency = round((time.perf_counter() - t0) * 1000, 1)
        data = {}
        try:
            data = r.json()
        except Exception:
            pass
        ok = bool(r.ok)
        return {
            "key": key, "label": label, "port": port, "ok": ok,
            "status": "ok" if ok else "error", "http": r.status_code,
            "latency_ms": latency, "checked_at": checked,
            "detail": data if isinstance(data, dict) else {},
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "key": key, "label": label, "port": port, "ok": False,
            "status": "down", "http": 0,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
            "checked_at": checked, "detail": {"error": str(exc)[:120]},
        }


def snapshot() -> dict:
    services = SERVICES
    if os.environ.get("ZLR_MINIMAL") == "1":
        # Optional heavy services are not part of the light demo profile.
        services = [s for s in SERVICES if s[0] not in {"tts_cosy", "local_llm"}]
    with ThreadPoolExecutor(max_workers=len(services)) as pool:
        rows = list(pool.map(lambda item: check_service(*item), services))
    return {"services": rows, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
