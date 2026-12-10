"""Optional Alibaba Model Studio Qwen-Audio-TTS provider.

Credentials are read from environment or .secrets/dashscope.key:
  DASHSCOPE_API_KEY
  DASHSCOPE_WORKSPACE
  DASHSCOPE_REGION=cn-beijing (or ap-southeast-1)

This module is optional: if the SDK/key is missing, the caller falls back to
the local edge-tts service so a demo does not lose its voice entirely.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY_FILE = ROOT / ".secrets" / "dashscope.key"
WORKSPACE_FILE = ROOT / ".secrets" / "dashscope.workspace"
DEFAULT_MODEL = os.environ.get("QWEN_TTS_MODEL", "qwen-audio-3.0-tts-flash")
DEFAULT_VOICE = os.environ.get("QWEN_TTS_VOICE", "longanxiaoxin")


def _workspace() -> str:
    value = os.environ.get("DASHSCOPE_WORKSPACE", "").strip()
    if value:
        return value
    try:
        return WORKSPACE_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _key() -> str:
    key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if key:
        return key
    try:
        return KEY_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def available() -> bool:
    return bool(_key())


def synthesize(text: str, voice: str | None = None, model: str | None = None) -> bytes | None:
    """Return WAV bytes, or None if unavailable/failed. Never raises to caller."""
    key = _key()
    if not key:
        print("qwen_tts: no DASHSCOPE_API_KEY / .secrets/dashscope.key", flush=True)
        return None
    try:
        import dashscope
    except Exception as exc:  # noqa: BLE001
        print(f"qwen_tts: dashscope SDK missing: {exc}", flush=True)
        return None
    try:
        client = dashscope.Client(
            api_key=key,
            workspace=_workspace() or None,
            region=os.environ.get("DASHSCOPE_REGION", "cn-beijing").strip(),
        )
        audio = client.audio.tts.synthesize(
            text,
            model=model or DEFAULT_MODEL,
            voice=voice or DEFAULT_VOICE,
            format="wav",
            sample_rate=24000,
        )
        if not audio or len(audio) < 100:
            print("qwen_tts: empty audio", flush=True)
            return None
        return bytes(audio)
    except Exception as exc:  # noqa: BLE001
        # DashScope 401 is usually a wrong/missing key, wrong workspace, or a
        # key from a different region; the caller falls back to edge-tts.
        print(f"qwen_tts failed: {str(exc)[:240]}", flush=True)
        return None
