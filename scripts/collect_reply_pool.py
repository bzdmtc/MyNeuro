"""Collect candidate chat lines into the reply-mode labelling pool.

Local-only helper: it reads OCR logs / a plain text file and writes a CSV with
empty labels. It does not upload anything.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "course" / "eval" / "reply_mode_pool.csv"
DEFAULT_OCR = ROOT / "course" / "logs" / "desktop-ocr.log"


def clean(text: str) -> str:
    text = " ".join((text or "").split()).strip()
    # Drop obvious UI noise; keep normal punctuation.
    if len(text) < 2 or len(text) > 120:
        return ""
    if not any(ch.isalnum() or "\u4e00" <= ch <= "\u9fff" for ch in text):
        return ""
    return text


def collect_ocr(path: Path) -> list[str]:
    rows: list[str] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            obj = json.loads(line)
        except Exception:
            continue
        pending = obj.get("pending") or obj.get("other") or []
        if not isinstance(pending, list):
            continue
        # Last few pending lines form one conversational turn.
        text = clean(" / ".join(str(x) for x in pending[-3:]))
        if text:
            rows.append(text)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="", help="one message per line")
    ap.add_argument("--ocr-log", default=str(DEFAULT_OCR))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    texts: list[str] = []
    if args.input:
        p = Path(args.input)
        texts += [clean(x) for x in p.read_text(encoding="utf-8", errors="ignore").splitlines()]
    texts += collect_ocr(Path(args.ocr_log))
    texts = [x for x in texts if x]
    seen: set[str] = set()
    unique: list[str] = []
    for t in texts:
        key = hashlib.sha1(t.encode("utf-8")).hexdigest()
        if key not in seen:
            seen.add(key)
            unique.append(t)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "text", "label", "source", "note"])
        w.writeheader()
        for i, text in enumerate(unique, 1):
            w.writerow({"id": f"m{i:04d}", "text": text, "label": "",
                        "source": "ocr-log", "note": ""})
    print(f"wrote {len(unique)} unlabeled rows -> {out}")
    print("next: python scripts/label_reply_mode_gui.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
