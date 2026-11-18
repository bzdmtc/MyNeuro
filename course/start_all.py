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

MODELS = ROOT / "course" / "models"
SENSEVOICE_MODEL = MODELS / "sensevoice" / "model.int8.onnx"
ROBERTA4_MODEL = MODELS / "roberta4_affect.onnx"
COSY_MODEL = ROOT / "course" / "third_party" / "CosyVoice" / "pretrained_models" / "CosyVoice2-0.5B"
LOCAL_LLM_MODEL = MODELS / "Qwen2.5-3B-Instruct"

# Laptop/desktop share one template: use the repo-local .venv when present,
# otherwise keep the original per-service envs on the desktop machine.
def venv_python(env_name: str) -> Path:
    for candidate in (
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".envs" / env_name / "Scripts" / "python.exe",
        ROOT / ".envs" / env_name / "python.exe",
    ):
        if candidate.is_file():
            return candidate
    return ROOT / ".envs" / env_name / "Scripts" / "python.exe"


def service_available(name: str) -> bool:
    if name == "asr" and not SENSEVOICE_MODEL.is_file():
        print(f"[skip] asr: {SENSEVOICE_MODEL} not found; run download_model.py")
        return False
    if name == "tts-cosy" and not COSY_MODEL.is_dir():
        print(f"[skip] tts-cosy: {COSY_MODEL} not found")
        return False
    if name == "local-llm" and not LOCAL_LLM_MODEL.is_dir():
        print(f"[skip] local-llm: {LOCAL_LLM_MODEL} not found")
        return False
    return True

SERVICES = {
    "asr": {
        "exe": venv_python("asr"),
        "dir": ROOT / "course" / "services" / "asr_service",
        "port": 11001,
        "env": {},
        "timeout": 30,
    },
    "tts-edge": {
        "exe": venv_python("asr"),
        "dir": ROOT / "course" / "services" / "tts_service",
        "port": 11004,
        "env": {},
        "timeout": 30,
    },
    "tts-cosy": {
        "exe": venv_python("cosy"),
        "dir": ROOT / "course" / "services" / "tts_cosy_service",
        "port": 11005,
        "env": {
            "HF_HOME": str(ROOT / ".cache" / "hf"),
            "MODELSCOPE_CACHE": str(ROOT / ".cache" / "modelscope"),
        },
        "timeout": 90,
    },
    "local-llm": {
        "exe": venv_python("cosy"),
        "dir": ROOT / "course" / "services" / "local_llm_service",
        "port": 11435,
        "env": {
            "HF_HOME": str(ROOT / ".cache" / "hf"),
            "MODELSCOPE_CACHE": str(ROOT / ".cache" / "modelscope"),
        },
        "timeout": 180,
    },
    "emotion": {
        "exe": venv_python("asr"),
        "dir": ROOT / "course" / "services" / "emotion_service",
        "port": 11020,
        "env": {"EMOTION_BACKEND": "hybrid4"},
        "timeout": 30,
    },
    "dashboard": {
        "exe": venv_python("asr"),
        "dir": ROOT / "course" / "services" / "dashboard",
        "port": 11030,
        "env": {},
        "timeout": 30,
    },
    "web": {
        "exe": venv_python("zlr"),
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


def load_qq_env() -> None:
    path = ROOT / ".secrets" / "qq.env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def start_qq_ws(pids: dict) -> None:
    if not (os.environ.get("QQ_APP_ID") and os.environ.get("QQ_CLIENT_SECRET")):
        print("[skip] qq-ws: no QQ credentials")
        return
    bot = ROOT / "course" / "services" / "qq_ws_service" / "bot.py"
    if not bot.is_file():
        print("[skip] qq-ws: bot.py missing")
        return
    out = open(LOGS / "qq_ws.out.log", "ab")
    err = open(LOGS / "qq_ws.err.log", "ab")
    p = subprocess.Popen(
        [str(venv_python("zlr")), str(bot)],
        cwd=str(ROOT),
        env=os.environ.copy(),
        stdout=out,
        stderr=err,
        creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
    )
    pids["qq-ws"] = p.pid
    print(f"[start] qq-ws pid={p.pid}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stop", action="store_true")
    ap.add_argument("--only", default="", help="start one service, e.g. web")
    ap.add_argument("--no-dashboard", action="store_true", help="skip dashboard (laptop launcher)")
    args = ap.parse_args()
    load_qq_env()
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
    services = {
        k: v for k, v in SERVICES.items()
        if (not args.only or k == args.only) and not (args.no_dashboard and k == "dashboard")
    }
    for name, svc in services.items():
        if not service_available(name):
            continue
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

        if name == "emotion" and not ROBERTA4_MODEL.is_file():
            # No affect model on this machine: the sidecar falls back to rules.
            env["EMOTION_BACKEND"] = "rules"
            print("[skip] emotion: roberta4_affect.onnx not found, backend=rules")
        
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

    if not args.only:
        start_qq_ws(pids)
        PIDS.write_text(json.dumps(pids, ensure_ascii=False, indent=2), encoding="utf-8")

    print("dashboard: http://127.0.0.1:11030")
    print("stop: python course\\start_all.py --stop")


if __name__ == "__main__":
    main()

