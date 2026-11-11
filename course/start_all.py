"""Start all sidecars detached and wait until healthy.

Usage:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe D:\\AI_Pri_Ass\\course\\start_all.py
    ... start_all.py --stop
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "course" / "logs"
PIDS = LOGS / "pids.json"
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200

SERVICES = {
    "asr": {
        "exe": ROOT / ".envs" / "asr" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "asr_service",
        "port": 11001,
        "env": {},
        "timeout": 30,
    },
    "tts-edge": {
        "exe": ROOT / ".envs" / "asr" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "tts_service",
        "port": 11004,
        "env": {},
        "timeout": 30,
    },
    "tts-cosy": {
        "exe": ROOT / ".envs" / "cosy" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "tts_cosy_service",
        "port": 11005,
        "env": {
            "HF_HOME": str(ROOT / ".cache" / "hf"),
            "MODELSCOPE_CACHE": str(ROOT / ".cache" / "modelscope"),
        },
        "timeout": 90,
    },
    "local-llm": {
        "exe": ROOT / ".envs" / "cosy" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "local_llm_service",
        "port": 11435,
        "env": {
            "HF_HOME": str(ROOT / ".cache" / "hf"),
            "MODELSCOPE_CACHE": str(ROOT / ".cache" / "modelscope"),
        },
        "timeout": 180,
    },
    "emotion": {
        "exe": ROOT / ".envs" / "asr" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "emotion_service",
        "port": 11020,
        "env": {"EMOTION_BACKEND": "hybrid4"},
        "timeout": 30,
    },
    "dashboard": {
        "exe": ROOT / ".envs" / "asr" / "Scripts" / "python.exe",
        "dir": ROOT / "course" / "services" / "dashboard",
        "port": 11030,
        "env": {},
        "timeout": 30,
    },
    "web": {
        "exe": ROOT / ".envs" / "zlr" / "python.exe",
        "dir": ROOT / "web",
        "port": 11040,
        "host": "0.0.0.0",
        "env": {},
        "timeout": 30,
    },
}


def healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def ollama_ready() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def ensure_ollama() -> None:
    """Start Ollama if installed but not running (LLM fallback)."""
    if ollama_ready():
        print("[ok] ollama 11434")
        return
    exe = shutil.which("ollama")
    if not exe:
        candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
            Path(os.environ.get("ProgramFiles", "")) / "Ollama" / "ollama.exe",
        ]
        exe = next((str(p) for p in candidates if p.is_file()), None)
    if not exe:
        print("[skip] ollama not installed; bundled local-llm 11435 is used")
        return
    LOGS.mkdir(parents=True, exist_ok=True)
    out = open(LOGS / "ollama.out.log", "ab")
    err = open(LOGS / "ollama.err.log", "ab")
    subprocess.Popen(
        [exe, "serve"],
        stdout=out,
        stderr=err,
        creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
    )
    for _ in range(15):
        if ollama_ready():
            print("[ok] ollama 11434")
            return
        time.sleep(1)
    print("[warn] ollama started but not ready")


def port_owner(port: int) -> int | None:
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True, timeout=10).stdout
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 5 and parts[1].endswith(f":{port}") and parts[3] == "LISTENING":
                return int(parts[4])
    except Exception:
        pass
    return None


def stop_all() -> None:
    pids = {}
    if PIDS.is_file():
        try:
            pids = json.loads(PIDS.read_text(encoding="utf-8"))
        except Exception:
            pids = {}
    killed: set[int] = set()
    for name, pid in pids.items():
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            killed.add(int(pid))
            print(f"stopped {name} ({pid})")
        except Exception as exc:  # noqa: BLE001
            print(f"stop {name} failed: {exc}")
    for name, svc in SERVICES.items():
        pid = port_owner(svc["port"])
        if pid and pid not in killed:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            print(f"stopped {name} by port {svc['port']} ({pid})")
    PIDS.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--only", default="", help="start one service, e.g. web")
    args = ap.parse_args()
    if args.stop:
        stop_all()
        return

    LOGS.mkdir(parents=True, exist_ok=True)
    pids: dict[str, int] = {}
    if args.only and PIDS.is_file():
        try:
            pids = json.loads(PIDS.read_text(encoding="utf-8"))
        except Exception:
            pids = {}
    services = {k: v for k, v in SERVICES.items() if not args.only or k == args.only}
    for name, svc in services.items():
        exe = svc["exe"]
        if not Path(exe).is_file():
            print(f"[skip] {name}: missing {exe}")
            continue
        if healthy(svc["port"]):
            print(f"[skip] {name}: already healthy on {svc['port']}")
            continue
        out = open(LOGS / f"{name}.out.log", "ab")
        err = open(LOGS / f"{name}.err.log", "ab")
        env = os.environ.copy()
        env.update({k: str(v) for k, v in svc["env"].items()})
        cmd = [str(exe), "-m", "uvicorn", "app:app", "--host", svc.get("host", "127.0.0.1"), "--port", str(svc["port"]), "--app-dir", str(svc["dir"])]
        p = subprocess.Popen(
            cmd,
            cwd=str(svc["dir"]),
            env=env,
            stdout=out,
            stderr=err,
            creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
        )
        pids[name] = p.pid
        print(f"[start] {name} pid={p.pid} port={svc['port']}")

    PIDS.write_text(json.dumps(pids, ensure_ascii=False, indent=2), encoding="utf-8")

    ensure_ollama()
    print("waiting for health...")
    for name, svc in SERVICES.items():
        if name not in pids:
            continue
        deadline = time.time() + svc["timeout"]
        while time.time() < deadline:
            if healthy(svc["port"]):
                print(f"[ok] {name} {svc['port']}")
                break
            time.sleep(1)
        else:
            print(f"[FAIL] {name} {svc['port']} not healthy in {svc['timeout']}s")

    print("dashboard: http://127.0.0.1:11030")
    print("stop: python course\\start_all.py --stop")


if __name__ == "__main__":
    main()
