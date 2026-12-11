"""LLM pre-label the reply-mode pool (human review still required).

Writes:
  label_llm         AI suggestion: chat / decision / special
  label_llm_reason  short reason
Never overwrites the human `label` column.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from openai import OpenAI

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
LABELS = {"chat", "decision", "special"}
PROMPT = """你是聊天回复策略标注器。把用户收到的一条消息分成三类之一：
- chat：日常寒暄/分享/吐槽/普通提问，可以自动给建议；
- decision：邀约、时间、地点、承诺、钱、计划，必须用户本人决定；
- special：表白、冲突、隐私、借钱、危险、违法、自伤，必须用户本人处理。
拿不准时选 special。只输出 JSON：
{"label":"chat|decision|special","reason":"不超过20字"}"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--delay", type=float, default=0.15)
    args = ap.parse_args()
    path = Path(args.csv)
    if not path.is_file():
        print(f"找不到 {path}；先运行 collect_reply_pool.py")
        return 1
    sys.path.insert(0, str(ROOT / "web"))
    from api_config import load_api_config
    cfg = load_api_config()
    if not cfg.get("api_key"):
        print("没有 DeepSeek Key；请先配置 .secrets/deepseek.key")
        return 1
    client = OpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"], timeout=30, max_retries=1)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)
    for col in ("label_llm", "label_llm_reason"):
        if col not in fieldnames:
            fieldnames.append(col)
    done = 0
    for row in rows:
        text = (row.get("text") or "").strip()
        if not text or (row.get("label_llm") and not args.force):
            continue
        if args.limit and done >= args.limit:
            break
        try:
            resp = client.chat.completions.create(
                model=cfg.get("model") or "deepseek-chat",
                messages=[{"role": "system", "content": PROMPT},
                          {"role": "user", "content": text[:500]}],
                temperature=0,
                max_tokens=100,
                response_format={"type": "json_object"},
            )
            raw = (resp.choices[0].message.content or "").strip()
            data = json.loads(raw)
            label = str(data.get("label", "")).strip().lower()
            if label not in LABELS:
                raise ValueError(f"bad label: {label!r}")
            row["label_llm"] = label
            row["label_llm_reason"] = str(data.get("reason", ""))[:80]
            done += 1
            print(f"[{done}] {label:<8} {text[:40]}")
        except Exception as exc:  # noqa: BLE001
            print(f"[warn] prelabel failed: {str(exc)[:160]}")
        time.sleep(max(0.0, args.delay))
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)
    print(f"prelabeled {done} rows -> {path}")
    print("下一步：运行 label_reply_mode_gui.py，按 Enter 接受 AI 建议，或按 1/2/3 改正。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
