"""Evaluate the ASR sidecar on the synthetic 50-clip set.

Computes character error rate (CER) after punctuation/space normalization,
plus latency P50/P95. Writes docs/asr_eval.json.
"""
from __future__ import annotations

import json
import re
import statistics
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "asr_clips" / "manifest.jsonl"
OUT = ROOT / "docs" / "asr_eval.json"
URL = "http://127.0.0.1:11001/asr/predict"
PUNCT = re.compile(r"[\s，。！？、；：,.!?;:\"'“”‘’（）()【】\[\]…—-]")


def norm(s: str) -> str:
    return PUNCT.sub("", s).lower()


def lev(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def main() -> None:
    rows = [json.loads(line) for line in MANIFEST.read_text(encoding="utf-8").splitlines()]
    results = []
    for row in rows:
        t0 = time.perf_counter()
        with open(row["path"], "rb") as f:
            r = requests.post(
                URL,
                files={"audio": f},
                data={"json": json.dumps({"audio_path": "", "channels": 1, "sample_rate": 16000})},
                timeout=30,
            )
        ms = (time.perf_counter() - t0) * 1000
        r.raise_for_status()
        hyp = r.json()["transcript"]
        ref = row["text"]
        dist = lev(norm(hyp), norm(ref))
        cer = dist / max(1, len(norm(ref)))
        results.append({"id": row["id"], "ref": ref, "hyp": hyp, "cer": round(cer, 4), "ms": round(ms, 1)})
        print(f"{row['id']} cer={cer:.3f} ms={ms:.0f} hyp={hyp}")

    cers = [x["cer"] for x in results]
    lat = [x["ms"] for x in results]
    summary = {
        "n": len(results),
        "cer_mean": round(statistics.mean(cers), 4),
        "cer_median": round(statistics.median(cers), 4),
        "exact_match": round(sum(1 for c in cers if c == 0) / len(cers), 4),
        "latency_p50_ms": round(statistics.median(lat), 1),
        "latency_p95_ms": round(sorted(lat)[int(len(lat) * 0.95) - 1], 1),
        "worst": sorted(results, key=lambda x: -x["cer"])[:5],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
