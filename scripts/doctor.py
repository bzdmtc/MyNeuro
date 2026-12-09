"""Preflight doctor for a portable install.

Run:
    .\\.envs\\zlr\\python.exe scripts\\doctor.py
    ... --json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
CHECKS = []


def add(name: str, ok: bool, detail: str, critical: bool = False) -> None:
    CHECKS.append({"name": name, "ok": ok, "detail": detail, "critical": critical})


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.6)
        return s.connect_ex(("127.0.0.1", port)) == 0


def http_ok(url: str) -> bool:
    try:
        return requests.get(url, timeout=1.5).ok
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    add("Python", sys.version_info >= (3, 10), sys.version.split()[0], True)
    add("项目目录", (ROOT / "web" / "app.py").is_file(), str(ROOT), True)
    add("主 Python 环境", (ROOT / ".envs" / "zlr" / "python.exe").is_file() or (ROOT / ".venv" / "Scripts" / "python.exe").is_file(),
        "找到 .envs/zlr 或 .venv", True)
    add("ffmpeg", (ROOT / "tools" / "ffmpeg.exe").is_file(), "tools/ffmpeg.exe", True)

    models = {
        "SenseVoice": ROOT / "course" / "models" / "sensevoice" / "model.int8.onnx",
        "RoBERTa4": ROOT / "course" / "models" / "roberta4_affect.onnx",
        "CosyVoice2": ROOT / "course" / "third_party" / "CosyVoice" / "pretrained_models" / "CosyVoice2-0.5B",
        "Qwen2.5-3B": ROOT / "course" / "models" / "Qwen2.5-3B-Instruct",
    }
    for name, path in models.items():
        add(f"模型 {name}", path.exists(), str(path), name in ("SenseVoice", "RoBERTa4"))

    free_gb = round(shutil.disk_usage(ROOT).free / (1024 ** 3), 1)
    add("磁盘剩余", free_gb >= 5, f"{free_gb} GB", False)

    for port, name in ((11001, "ASR"), (11004, "TTS"), (11005, "Cosy"), (11020, "emotion"), (11040, "Web"), (11435, "Qwen")):
        add(f"端口 {port} {name}", port_open(port), "监听中" if port_open(port) else "未监听", False)

    for name, url in (("Web /health", "http://127.0.0.1:11040/health"), ("ASR /health", "http://127.0.0.1:11001/health")):
        add(name, http_ok(url), url, False)

    if args.json:
        print(json.dumps({"checks": CHECKS, "ok": all(c["ok"] for c in CHECKS if c["critical"])}, ensure_ascii=False, indent=2))
    else:
        for c in CHECKS:
            mark = "PASS" if c["ok"] else ("FAIL" if c["critical"] else "WARN")
            print(f"[{mark}] {c['name']}: {c['detail']}")
        critical_fail = [c for c in CHECKS if c["critical"] and not c["ok"]]
        print()
        print("关键项全部通过。" if not critical_fail else f"有 {len(critical_fail)} 个关键项未通过。")
    return 0 if all(c["ok"] for c in CHECKS if c["critical"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
