"""End-to-end smoke test for the local Web + coach API.

Usage:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe scripts\\smoke_web.py
    ... --base http://127.0.0.1:11040 --no-chat

The GUI selection overlay cannot be automated safely here; the script verifies
the services, auth, chat, coach sources/preview APIs, account/admin pages and
pet heartbeat. For the GUI part, use `Ctrl+Alt+Q` / 框选截图 manually.
"""
from __future__ import annotations

import argparse
import os
import sys

import requests


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("ZLR_BASE", "http://127.0.0.1:11040"))
    ap.add_argument("--user", default=os.environ.get("ZLR_SMOKE_USER", "admin"))
    ap.add_argument("--password", default=os.environ.get("ZLR_SMOKE_PASSWORD", "admin123"))
    ap.add_argument("--no-chat", action="store_true", help="skip the paid LLM chat call")
    ap.add_argument("--no-voice", action="store_true", help="skip ASR voice round-trip")
    args = ap.parse_args()
    b = args.base.rstrip("/")
    s = requests.Session()
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {label}{(' — ' + detail) if detail else ''}")
        if not ok:
            failures.append(label)

    try:
        r = s.get(b + "/api/status", timeout=10)
        st = r.json() if r.ok else {}
        check("API /api/status", r.status_code == 200)
        r = s.get(b + "/health", timeout=10)
        health = r.json() if r.ok else {}
        check("health", r.status_code == 200 and health.get("status") == "ok",
              f"db={health.get('db')} cache={health.get('cache')}")
        for key in ("asr", "tts", "emotion", "web"):
            check(f"service {key}", bool(st.get(key, {}).get("status") == "ok"))
        if st.get("pet", {}).get("status") == "ok":
            check("service pet", True)
        else:
            print("[WARN] service pet — 可选虚拟人未启动（不影响窗口助手）")
        coach = st.get("coach", {})
        check("coach hotkey", bool(coach.get("hotkey_ok")), str(coach.get("hotkey", "")))
    except Exception as exc:
        check("API reachable", False, str(exc))
        return 1

    r = s.post(b + "/api/auth/login", json={"username": args.user, "password": args.password}, timeout=10)
    check("login", r.status_code == 200, str(r.status_code))
    if r.status_code != 200:
        return 1
    csrf = s.cookies.get("zlr_csrf", "")
    headers = {"X-CSRF-Token": csrf}
    r = s.get(b + "/api/auth/me", timeout=10)
    check("auth/me", r.status_code == 200)

    r = s.get(b + "/api/conversations", timeout=10)
    check("conversations", r.status_code == 200)

    if not args.no_chat:
        r = s.post(b + "/api/chat", json={"text": "全流程冒烟测试，请简短回复"}, headers=headers, timeout=120)
        data = r.json() if r.status_code == 200 else {}
        check("chat", r.status_code == 200, f"audio={bool(data.get('audio_url'))}")
        if not args.no_voice and data.get("audio_url"):
            audio = s.get(b + data["audio_url"], timeout=10)
            if audio.status_code == 200:
                r = s.post(
                    b + "/api/voice_chat",
                    files={"audio": ("smoke.wav", audio.content, "audio/wav")},
                    data={"client_id": "smoke"},
                    headers=headers,
                    timeout=180,
                )
                vd = r.json() if r.status_code == 200 else {}
                check("voice ASR→LLM→TTS", r.status_code == 200, f"reply={bool(vd.get('reply'))} audio={bool(vd.get('audio_url'))}")
            else:
                check("download chat audio", False, str(audio.status_code))
        elif not args.no_voice:
            check("voice ASR→LLM→TTS", False, "chat did not return audio")
    else:
        print("[SKIP] chat (--no-chat)")
        print("[SKIP] voice (--no-chat)")

    r = s.get(b + "/api/coach/sources", timeout=10)
    windows = r.json().get("windows", []) if r.ok else []
    check("coach sources", r.status_code == 200, f"{len(windows)} windows")
    r = s.get(b + "/api/coach/status", timeout=10)
    check("coach status", r.status_code == 200)

    for path in ("/account", "/admin"):
        r = s.get(b + path, timeout=10, allow_redirects=False)
        check(path, r.status_code == 200, str(r.status_code))

    r = s.get(b + "/api/pet/events?after=0", timeout=10)
    check("pet heartbeat/events", r.status_code == 200)

    print()
    if failures:
        print("FAILED:", ", ".join(failures))
        return 1
    print("All smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
