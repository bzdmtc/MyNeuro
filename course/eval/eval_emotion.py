"""Evaluate the local emotion service on the manual gold CSV.

Usage:
    D:\\AI_Pri_Ass\\.envs\\zlr\\python.exe course\\eval\\eval_emotion.py
    ... --csv course\\eval\\emotion_gold.csv --out course\\eval\\results\\emotion_gold.json

The CSV columns are: text,label,source. Labels should be one of
开心 / 平静 / 生气 / 惊讶 (the 4-class model used by roberta4/hybrid4).
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import requests
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "course" / "eval" / "emotion_gold.csv"
DEFAULT_OUT = ROOT / "course" / "eval" / "results" / "emotion_gold.json"
LABELS = ["开心", "平静", "生气", "惊讶"]


def load_rows(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            text = (row.get("text") or "").strip()
            label = (row.get("label") or "").strip()
            if text and label in LABELS:
                rows.append({"text": text, "label": label, "source": row.get("source", "")})
    return rows


def predict(url: str, text: str) -> tuple[str | None, float, float]:
    t0 = time.perf_counter()
    r = requests.post(url, json={"text": text, "tasks": ["sentiment"]}, timeout=15)
    elapsed = (time.perf_counter() - t0) * 1000
    if not r.ok:
        return None, 0.0, elapsed
    data = r.json().get("sentiment", {})
    return data.get("label"), float(data.get("score") or 0), elapsed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--url", default="http://127.0.0.1:11020/emotion/predict")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    rows = load_rows(Path(args.csv))
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        print("没有带标签的样本；先运行 scripts/label_emotion.py 或用 CSV 标注。")
        return 1

    gold, pred, scores, latencies, misses = [], [], [], [], []
    for i, row in enumerate(rows, 1):
        label, score, ms = predict(args.url, row["text"])
        gold.append(row["label"])
        pred.append(label or "ERROR")
        scores.append(score)
        latencies.append(ms)
        if label != row["label"]:
            misses.append({"text": row["text"], "gold": row["label"], "pred": label, "score": round(score, 3)})
        print(f"\r{i}/{len(rows)}", end="", file=sys.stderr)
    print(file=sys.stderr)

    labels_present = [x for x in LABELS if x in set(gold) | set(pred)]
    acc = accuracy_score(gold, pred)
    report = classification_report(gold, pred, labels=labels_present, digits=3, zero_division=0)
    matrix = confusion_matrix(gold, pred, labels=labels_present).tolist()
    covered = [(g, p, s) for g, p, s in zip(gold, pred, scores) if s >= 0.6]
    covered_acc = (sum(g == p for g, p, _s in covered) / len(covered)) if covered else 0.0
    p50 = statistics.median(latencies)
    p95 = sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]

    out = {
        "csv": str(args.csv),
        "url": args.url,
        "n": len(rows),
        "labels": labels_present,
        "accuracy": round(acc, 4),
        "macro_f1": round(float(f1_score(gold, pred, labels=labels_present, average="macro", zero_division=0)), 4),
        "confusion_matrix": matrix,
        "classification_report": report,
        "confidence_0_6": {"covered": len(covered), "coverage": round(len(covered) / len(rows), 3), "accuracy": round(covered_acc, 4)},
        "latency_ms": {"p50": round(p50, 2), "p95": round(p95, 2), "max": round(max(latencies), 2)},
        "errors": misses,
        "label_counts": dict(Counter(gold)),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("n", "accuracy", "macro_f1", "confidence_0_6", "latency_ms")}, ensure_ascii=False, indent=2))
    print("report:\n" + report)
    print("saved:", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
