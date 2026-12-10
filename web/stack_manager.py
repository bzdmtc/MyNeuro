"""Background job for one-click local stack startup.

The browser gets a job id immediately and polls progress; it never waits on a
PowerShell process inside a request. This is deliberately small and local-only.
"""
from __future__ import annotations

import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from monitor import snapshot
from desktop_launcher import start_desktop

ROOT = Path(__file__).resolve().parents[1]
JOBS: dict[str, dict] = {}
LOCK = threading.RLock()
MAX_AGE = 10 * 60


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_steps() -> list[dict]:
    return [
        {"key": "preflight", "label": "检查运行环境", "status": "running"},
        {"key": "services", "label": "启动模型服务", "status": "pending"},
        {"key": "web", "label": "等待 Web 就绪", "status": "pending"},
        {"key": "desktop", "label": "打开桌面窗口", "status": "pending"},
        {"key": "ready", "label": "完成", "status": "pending"},
    ]


def _prune() -> None:
    cutoff = time.time() - MAX_AGE
    with LOCK:
        for jid, job in list(JOBS.items()):
            if job["ended_ts"] and job["ended_ts"] < cutoff:
                JOBS.pop(jid, None)


def get_job(job_id: str) -> dict | None:
    _prune()
    with LOCK:
        job = JOBS.get(job_id)
        return dict(job) if job else None


def active_job() -> dict | None:
    with LOCK:
        for job in JOBS.values():
            if job["status"] == "starting":
                return dict(job)
    return None


def start_stack(handoff_token: str = "", web: str = "http://127.0.0.1:11040") -> dict:
    snap = snapshot()
    if all(x["ok"] for x in snap["services"]):
        jid = uuid.uuid4().hex[:12]
        job = {
            "id": jid, "status": "ready", "message": "全部模型服务已在运行",
            "started_at": _now(), "ended_at": _now(), "started_ts": time.time(),
            "ended_ts": time.time(), "steps": _new_steps(), "pid": None,
        }
        for idx in (0, 1, 2):
            job["steps"][idx]["status"] = "done"
        desktop = start_desktop(handoff_token, web)
        job["steps"][3]["status"] = "done" if desktop.get("ok") else "failed"
        job["steps"][4]["status"] = "done"
        job["message"] = desktop.get("message") or "服务已就绪"
        with LOCK:
            JOBS[jid] = job
        return dict(job)

    current = active_job()
    if current:
        return current

    jid = uuid.uuid4().hex[:12]
    job = {
        "id": jid, "status": "starting", "message": "正在启动本地服务…",
        "started_at": _now(), "ended_at": "", "started_ts": time.time(),
        "ended_ts": 0, "steps": _new_steps(), "pid": None,
    }
    with LOCK:
        JOBS[jid] = job
    threading.Thread(target=_run, args=(jid, handoff_token, web), name="stack-start", daemon=True).start()
    return dict(job)


def _run(jid: str, handoff_token: str = "", web: str = "http://127.0.0.1:11040") -> None:
    with LOCK:
        job = JOBS.get(jid)
    if not job:
        return
    script = ROOT / "launch.ps1"
    log_dir = ROOT / "course" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = open(log_dir / "stack-start.log", "ab")
    try:
        if not script.is_file():
            _fail(job, "launch.ps1 not found")
            return
        proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-NoBrowser", "-NoPet"]
            + (["-Minimal"] if os.environ.get("ZLR_MINIMAL") == "1" else []),
            cwd=str(ROOT), stdout=log, stderr=log, creationflags=0x08000000,
        )
        job["pid"] = proc.pid
        job["steps"][0]["status"] = "done"
        job["steps"][1]["status"] = "running"
        deadline = time.time() + 120
        while time.time() < deadline:
            time.sleep(2)
            snap = snapshot()
            services = snap["services"]
            by_key = {s["key"]: s for s in services}
            done_services = [s for s in services if s["ok"]]
            if len(done_services) == len(services):
                job["steps"][1]["status"] = "done"
                job["steps"][2]["status"] = "done"
                desktop = start_desktop(handoff_token, web)
                job["steps"][3]["status"] = "done" if desktop.get("ok") else "failed"
                job["steps"][4]["status"] = "done"
                job["status"] = "ready"
                job["message"] = desktop.get("message") or "全部服务已就绪"
                job["ended_at"] = _now()
                job["ended_ts"] = time.time()
                return
            if by_key.get("web", {}).get("ok"):
                job["steps"][1]["status"] = "done"
                job["steps"][2]["status"] = "running"
                job["message"] = f"Web 已就绪，等待模型服务 {len(done_services)}/{len(services)}"
            else:
                job["message"] = f"正在启动，已就绪 {len(done_services)}/{len(services)}"
        _fail(job, "120 秒内仍有服务未就绪，请查看 course/logs/stack-start.log")
    except Exception as exc:  # noqa: BLE001
        _fail(job, f"启动失败：{str(exc)[:160]}")
    finally:
        log.close()


def _fail(job: dict, message: str) -> None:
    job["status"] = "failed"
    job["message"] = message
    job["ended_at"] = _now()
    job["ended_ts"] = time.time()
    for step in job["steps"]:
        if step["status"] == "running":
            step["status"] = "failed"
