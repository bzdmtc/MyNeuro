"""Pre-generate the four phrases used in the defense demo.

Run before the demo so the first decision/special line does not wait for
edge-tts. It only warms the local TTS cache; it does not change data.
"""
from __future__ import annotations

import requests

BASE = "http://127.0.0.1:11040"
PHRASES = [
    ("对方说：今天好累，建议回复：辛苦啦，早点歇着，别硬撑，确认回复，按下快捷键。", "平静"),
    ("对方说：明天你能陪我去青城山玩吗，这件事需要你自己决定，我先不替你回复。", "平静"),
    ("对方说：我今天跟你在一起很开心，希望一直这样，建议回复：我也很开心，跟你待着特别舒服，就这么一直下去吧，确认回复，按下快捷键。", "开心"),
    ("对方说：能不能借我两百块钱，这条消息比较特殊，我不自动回复，请你自己处理。", "平静"),
]


def main() -> int:
    s = requests.Session()
    if s.post(BASE + "/api/auth/login", json={"username": "demo", "password": "demo12345"}, timeout=10).status_code != 200:
        print("login failed")
        return 1
    csrf = s.cookies.get("zlr_csrf") or ""
    for text, senti in PHRASES:
        try:
            r = s.post(BASE + "/api/assistant/speak",
                       json={"text": text, "sentiment": senti},
                       headers={"X-CSRF-Token": csrf}, timeout=120)
            print(r.status_code, (r.json() or {}).get("latency_ms"), (r.json() or {}).get("audio_url"))
        except Exception as exc:  # noqa: BLE001
            print("failed", str(exc)[:120])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
