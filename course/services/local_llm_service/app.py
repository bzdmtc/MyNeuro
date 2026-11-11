"""Local LLM fallback for the assistant (Ollama-compatible API).

Serves Qwen2.5-3B-Instruct on port 11435:
    POST /api/chat   {"model": ..., "messages": [...], "stream": false}
    GET  /api/tags
    GET  /health

The Web/desktop LLM code tries Ollama 11434 first, then this service.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import torch
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = Path(os.environ.get("LOCAL_LLM_MODEL", ROOT / "course" / "models" / "Qwen2.5-3B-Instruct"))

print(f"loading local LLM from {MODEL_DIR} ...", flush=True)
t0 = time.time()
tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), use_fast=False)
model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_DIR),
    torch_dtype=torch.bfloat16,
    device_map="auto",
)
model.eval()
print(f"loaded in {time.time() - t0:.1f}s device={model.device}", flush=True)
# Warm up CUDA kernels so the first fallback request is not 15 s.
print("warming up...", flush=True)
_warm = tokenizer("你好", return_tensors="pt").to(model.device)
with torch.inference_mode():
    model.generate(**_warm, max_new_tokens=8, do_sample=False, pad_token_id=tokenizer.eos_token_id)
print("ready", flush=True)

app = FastAPI(title="Local LLM fallback", version="1.0")
_lock = threading.Lock()
_started = time.time()


class ChatIn(BaseModel):
    model: str | None = None
    messages: list[dict]
    stream: bool = False
    options: dict | None = None


@app.post("/api/chat")
def chat(body: ChatIn):
    opts = body.options or {}
    max_new = int(opts.get("num_predict", 160))
    temperature = float(opts.get("temperature", 0.7))
    text = tokenizer.apply_chat_template(body.messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    with _lock:
        with torch.inference_mode():
            out = model.generate(
                **inputs,
                max_new_tokens=max_new,
                do_sample=temperature > 0,
                temperature=max(temperature, 0.01),
                top_p=0.9,
                repetition_penalty=1.05,
                pad_token_id=tokenizer.eos_token_id,
            )
    reply = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    return {
        "model": body.model or "qwen2.5:3b-instruct",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "message": {"role": "assistant", "content": reply},
        "done": True,
        "done_reason": "stop",
    }


@app.get("/api/tags")
def tags():
    return {"models": [{"name": "qwen2.5:3b-instruct", "model": "qwen2.5:3b-instruct", "size": 0}]}


@app.get("/health")
def health():
    return {"status": "ok", "backend": "transformers", "model": str(MODEL_DIR), "device": str(model.device), "uptime_s": round(time.time() - _started, 1)}


@app.exception_handler(Exception)
async def on_error(_, exc):
    return JSONResponse({"error": str(exc)[:300]}, status_code=500)
