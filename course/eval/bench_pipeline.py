"""Measure sidecar latencies for the G1 baseline.

Requires: ASR 11001, TTS 11004, LLM 11006 (mock) or a real LLM endpoint.
Writes docs/pipeline_latency.json.
"""
from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "pipeline_latency.json"
CLIPS = ROOT / "data" / "asr_clips"
TTS_TEXTS = [
    "今天也谢谢你来看我。",
    "这操作也太菜了吧，不过没关系。",
    "能唱首歌吗？",
]


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))]


def measure_asr(n=5):
    files = sorted(CLIPS.glob("[0-9][0-9][0-9].wav"))[:n]
    out = []
    for f in files:
        t0 = time.perf_counter()
        r = requests.post(
            "http://127.0.0.1:11001/asr/predict",
            files={"audio": open(f, "rb")},
            data={"json": json.dumps({"audio_path": "", "channels": 1, "sample_rate": 16000})},
            timeout=30,
        )
        out.append((time.perf_counter() - t0) * 1000)
        r.raise_for_status()
    return out


def measure_tts():
    out = []
    for text in TTS_TEXTS:
        t0 = time.perf_counter()
        r = requests.post(
            "http://127.0.0.1:11004/tts/predict",
            json={
                "text": text,
                "text_language": "zh",
                "refer_wav_path": str(ROOT / "ZerolanLiveRobot/resources/static/prompts/tts/zh/[zh][开心]ref.wav"),
                "prompt_text": "测试",
                "prompt_language": "zh",
                "audio_type": "wav",
            },
            timeout=60,
        )
        out.append((time.perf_counter() - t0) * 1000)
        r.raise_for_status()
    return out


def measure_llm():
    out = []
    for text in TTS_TEXTS:
        t0 = time.perf_counter()
        r = requests.post(
            "http://127.0.0.1:11006/llm/predict",
            json={"id": "bench", "text": text, "history": []},
            timeout=30,
        )
        out.append((time.perf_counter() - t0) * 1000)
        r.raise_for_status()
    return out


def summary(name, xs):
    return {
        "name": name,
        "n": len(xs),
        "p50_ms": round(statistics.median(xs), 1),
        "p95_ms": round(pct(xs, 0.95), 1),
        "min_ms": round(min(xs), 1),
        "max_ms": round(max(xs), 1),
    }


def main():
    result = {
        "asr": summary("asr", measure_asr()),
        "tts": summary("tts", measure_tts()),
        "llm": summary("llm", measure_llm()),
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
