"""Add importance and move emotional 'special' rows to chat+high.

This is a *suggested* migration, not a silent relabel:
  python scripts/migrate_importance.py            # dry-run report
  python scripts/migrate_importance.py --apply    # write CSV
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"

RISK = ("借钱", "借我点钱", "借点钱", "周转", "转账", "分手", "告诉我", "别告诉", "隐私", "自杀", "不想活", "威胁",
        "举报", "违法", "生病", "丧事", "家暴", "打我", "安全")
EMOTION = ("喜欢", "爱你", "想你", "开心", "依赖", "吃醋", "牵手", "抱", "亲", "情侣",
           "情话", "约定", "变好", "幸运", "遇见", "照片", "新鲜感", "真诚", "站你这边",
           "一时兴起", "一直这样", "晚安", "第一次注意到", "希望我们")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    path = Path(args.csv)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        rows = list(reader)
    if "importance" not in fields:
        fields.append("importance")
    changes = []
    for r in rows:
        text = r.get("text") or ""
        label = (r.get("label") or "").strip()
        old = (r.get("importance") or "").strip()
        importance = "high" if any(w in text for w in EMOTION) else "normal"
        if label == "special":
            if any(w in text for w in RISK):
                importance = "high"
            else:
                # The old taxonomy conflated "emotionally important" with risk.
                r["label"] = "chat"
                importance = "high"
                r["note"] = (r.get("note") or "") + ("; " if r.get("note") else "") + "auto: emotional special -> chat/high"
                r["reviewed"] = ""
                changes.append((r.get("id"), text, "special", "chat"))
        r["importance"] = importance
        if old and old != importance:
            r["reviewed"] = ""
    print("labels before:", Counter((r.get("label") or "未标") for r in rows))
    print("importance:", Counter((r.get("importance") or "normal") for r in rows))
    print("moved:", len(changes))
    for row in changes[:12]:
        print("  ", row)
    if args.apply:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print("written", path)
    else:
        print("dry-run only; add --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
