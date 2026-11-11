"""Tiny mock LLM for end-to-end integration tests.

It follows the ZerolanData LLM contract:
POST /llm/predict {id, text, history} -> {id, response, history}
"""
from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="mock LLM", version="1.0")
started = time.time()


@app.post("/llm/predict")
async def predict(request: Request):
    q = await request.json()
    text = (q.get("text") or "").strip()
    history = q.get("history") or []
    response = f"我听到你说：{text}。今天也谢谢你来看我。"
    history = history + [
        {"role": "user", "content": text, "metadata": None},
        {"role": "assistant", "content": response, "metadata": None},
    ]
    return JSONResponse({"id": q.get("id") or str(uuid.uuid4()), "response": response, "history": history})


@app.get("/health")
async def health():
    return {"status": "ok", "backend": "mock", "uptime_s": round(time.time() - started, 1)}
