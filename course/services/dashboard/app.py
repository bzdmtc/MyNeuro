"""Minimal live dashboard for the demo (port 11030)."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

ROOT = Path(__file__).resolve().parents[3]
SERVICES = {
    "asr": "http://127.0.0.1:11001/health",
    "tts": "http://127.0.0.1:11004/health",
    "emotion": "http://127.0.0.1:11020/health",
}
app = FastAPI(title="ZLR dashboard")
started = time.time()

PAGE = """<!doctype html><html lang="zh"><head><meta charset="utf-8">
<title>小零 · 直播中控</title>
<style>
body{background:#0f1117;color:#e6e6e6;font-family:system-ui;margin:0;padding:24px}
h1{font-size:20px;margin:0 0 16px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.card{background:#181b24;border:1px solid #262b38;border-radius:10px;padding:14px}
.k{color:#8b93a7;font-size:12px}.v{font-size:22px;margin-top:6px}
.ok{color:#38d996}.down{color:#ff5c7a}
pre{background:#11141c;padding:12px;border-radius:8px;overflow:auto;font-size:12px}
</style></head><body>
<h1>小零 · 直播中控</h1>
<div class="grid" id="cards"></div>
<h3 style="margin-top:20px">原始指标</h3><pre id="raw"></pre>
<script>
async function tick(){
  const r=await fetch('/api/metrics'); const d=await r.json();
  const names={asr:'ASR',tts:'TTS',emotion:'Emotion',llm:'LLM'};
  document.getElementById('cards').innerHTML=Object.entries(d.services).map(([k,v])=>{
    const ok=v.status==='ok';
    return `<div class="card"><div class="k">${names[k]||k}</div>
      <div class="v ${ok?'ok':'down'}">${ok?'ONLINE':'DOWN'}</div>
      <div class="k" style="margin-top:8px">${v.backend||v.model||''}</div></div>`;
  }).join('');
  document.getElementById('raw').textContent=JSON.stringify(d,null,2);
}
tick(); setInterval(tick,2000);
</script></body></html>"""


def probe(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=1) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        return {"status": "down", "error": str(exc)}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/health")
def health():
    return {"status": "ok", "service": "dashboard"}


@app.get("/api/metrics")
def metrics():
    services = {name: probe(url) for name, url in SERVICES.items()}
    key_ok = (ROOT / ".secrets" / "deepseek.key").is_file()
    services["llm"] = {
        "status": "ok" if key_ok else "down",
        "backend": "deepseek-chat",
        "note": "API key configured" if key_ok else "missing .secrets/deepseek.key",
    }
    return JSONResponse(
        {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "uptime_s": round(time.time() - started, 1),
            "services": services,
        }
    )
