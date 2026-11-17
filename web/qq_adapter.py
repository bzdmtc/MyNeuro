"""QQ official-bot adapter (webhook + reply) for the Web app.

Configure with env:
    QQ_APP_ID=...
    QQ_CLIENT_SECRET=...

Without credentials the adapter runs in mock mode: parse/reply functions are
no-ops, so the phone -> /qq/mock -> Web Live2D path can be tested offline.

Official API:
    POST https://bots.qq.com/app/getAppAccessToken
    POST https://api.sgroup.qq.com/v2/groups/{group_openid}/messages
    POST https://api.sgroup.qq.com/v2/users/{user_openid}/messages
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

import requests
try:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
except ImportError:  # QQ webhook validation needs cryptography; mock still works
    InvalidSignature = Exception
    Ed25519PrivateKey = None

def _load_env_file() -> None:
    """Load .secrets/qq.env (KEY=VALUE) before reading credentials."""
    env_file = Path(__file__).resolve().parents[1] / ".secrets" / "qq.env"
    if not env_file.is_file():
        return
    try:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except Exception as exc:  # noqa: BLE001
        print(f"qq env load failed: {exc}", flush=True)


_load_env_file()

APP_ID = os.environ.get("QQ_APP_ID", "").strip()
CLIENT_SECRET = os.environ.get("QQ_CLIENT_SECRET", "").strip()
API_BASE = os.environ.get("QQ_API_BASE", "https://api.sgroup.qq.com").rstrip("/")
TOKEN_URL = os.environ.get("QQ_TOKEN_URL", "https://bots.qq.com/app/getAppAccessToken")

_token = ""
_token_exp = 0.0
_lock = threading.Lock()


def configured() -> bool:
    return bool(APP_ID and CLIENT_SECRET)


def _private_key():
    """QQ uses botSecret repeated/truncated to 32 bytes as the Ed25519 seed."""
    if Ed25519PrivateKey is None:
        raise RuntimeError("install cryptography for QQ webhook validation")
    seed = CLIENT_SECRET
    while len(seed) < 32:
        seed = seed * 2
    return Ed25519PrivateKey.from_private_bytes(seed[:32].encode())


def validation_response(event_ts: str, plain_token: str) -> dict:
    sig = _private_key().sign((event_ts + plain_token).encode()).hex()
    return {"plain_token": plain_token, "signature": sig}


def verify_webhook(timestamp: str, body: bytes, signature_hex: str) -> bool:
    try:
        pub = _private_key().public_key()
        pub.verify(bytes.fromhex(signature_hex), timestamp.encode() + body)
        return True
    except Exception:
        return False


def _access_token() -> str:
    global _token, _token_exp
    with _lock:
        if _token and time.time() < _token_exp - 60:
            return _token
        r = requests.post(TOKEN_URL, json={"appId": APP_ID, "clientSecret": CLIENT_SECRET}, timeout=10)
        r.raise_for_status()
        data = r.json()
        _token = data.get("access_token", "")
        _token_exp = time.time() + int(data.get("expires_in", 7200))
        return _token


def _headers() -> dict:
    return {"Authorization": f"QQBot {_access_token()}", "Content-Type": "application/json"}


def _content(payload: dict) -> str:
    text = (payload.get("content") or "").strip()
    # strip <@!123> / <@123> mention markers
    return re.sub(r"<@!?\d+>", "", text).strip()


def parse_event(payload: dict) -> dict | None:
    """Return {platform, group, user, text, msg_id, kind} or None."""
    t = payload.get("t") or ""
    d = payload.get("d") or {}
    text = _content(d)
    if not text:
        return None
    if t == "GROUP_AT_MESSAGE_CREATE":
        author = d.get("author") or {}
        return {
            "platform": "qq_group",
            "group": d.get("group_openid", ""),
            "user": author.get("member_openid") or author.get("id", "群友"),
            "text": text,
            "msg_id": d.get("id", ""),
            "kind": "group",
        }
    if t == "C2C_MESSAGE_CREATE":
        author = d.get("author") or {}
        return {
            "platform": "qq_private",
            "group": "",
            "user": author.get("user_openid") or author.get("id", "QQ用户"),
            "text": text,
            "msg_id": d.get("id", ""),
            "kind": "private",
        }
    if t == "AT_MESSAGE_CREATE":  # QQ channel
        author = d.get("author") or {}
        return {
            "platform": "qq_channel",
            "group": d.get("channel_id", ""),
            "user": author.get("id", "频道用户"),
            "text": text,
            "msg_id": d.get("id", ""),
            "kind": "channel",
        }
    return None


def reply(msg: dict, content: str) -> bool:
    """Passive reply to the message; returns False when not configured/failed."""
    if not configured() or not content.strip():
        return False
    body = {"content": content[:1800], "msg_type": 0}
    if msg.get("msg_id"):
        body["msg_id"] = msg["msg_id"]
    try:
        if msg["kind"] == "group" and msg.get("group"):
            url = f"{API_BASE}/v2/groups/{msg['group']}/messages"
        elif msg["kind"] == "private":
            url = f"{API_BASE}/v2/users/{msg['user']}/messages"
        elif msg["kind"] == "channel":
            url = f"{API_BASE}/channels/{msg['group']}/messages"
        else:
            return False
        r = requests.post(url, headers=_headers(), json=body, timeout=10)
        if r.status_code >= 300:
            print(f"qq reply failed {r.status_code}: {r.text[:200]}", flush=True)
            return False
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"qq reply error: {exc}", flush=True)
        return False
