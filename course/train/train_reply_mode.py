"""Lightweight reply-mode classifier baseline (course experiment).

Labels: chat / decision / special.
This is deliberately a small, reproducible baseline, not the production gate:
the production tutor still uses the LLM + safety rules.

Run:
  python course/train/train_reply_mode.py
  python course/train/train_reply_mode.py --seeds 5
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
DEFAULT_OUT = ROOT / "course" / "train" / "results"
LABELS = ["chat", "decision", "special"]
SPECIAL_WORDS = ["喜欢你", "表白", "分手", "借钱", "隐私", "自杀", "不想活", "威胁", "举报", "违法"]
DECISION_WORDS = ["明天", "今晚", "几点", "去哪", "见面", "吃饭", "答应", "帮我", "可以吗", "要不要"]


def load(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            label = (r.get("label") or "").strip().lower()
            if text and label in LABELS:
                rows.append((text, label))
    return rows


def rules(text: str) -> str:
    if any(w in text for w in SPECIAL_WORDS):
        return "special"
    if any(w in text for w in DECISION_WORDS):
        return "decision"
    return "chat"


def metrics(y_true, y_pred) -> dict:
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "report": classification_report(y_true, y_pred, labels=list(range(len(LABELS))),
                                        target_names=LABELS, digits=3, zero_division=0),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--min", type=int, default=30)
    args = ap.parse_args()
    path = Path(args.csv)
    if not path.is_file():
        print(f"找不到 {path}")
        print("先运行: python scripts/collect_reply_pool.py")
        print("再运行: python scripts/label_reply_mode_gui.py")
        return 1
    rows = load(path)
    if len(rows) < 12:
        print(f"只有 {len(rows)} 条有标签数据；至少 12 条才能切分。")
        return 1
    if len(rows) < args.min:
        print(f"[warn] 只有 {len(rows)} 条；建议至少 {args.min} 条，否则指标波动很大。")
    texts = [x[0] for x in rows]
    y = np.array([LABELS.index(x[1]) for x in rows])
    counts = Counter(y.tolist())
    if min(counts.values()) < 2:
        print(f"类别样本太少，无法分层切分：{dict(counts)}")
        return 1

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_runs = []
    for seed in range(args.seeds):
        xtr, xte, ytr, yte = train_test_split(
            texts, y, test_size=0.3, random_state=seed, stratify=y
        )
        vec = TfidfVectorizer(analyzer="char", ngram_range=(1, 3), min_df=1, sublinear_tf=True)
        x_train = vec.fit_transform(xtr)
        x_test = vec.transform(xte)
        clf = LogisticRegression(max_iter=2000, class_weight="balanced", C=2.0, random_state=seed)
        clf.fit(x_train, ytr)
        pred = clf.predict(x_test)
        m = metrics(yte.tolist(), pred.tolist())
        m["seed"] = seed
        m["n_train"] = len(xtr)
        m["n_test"] = len(xte)
        m["confusion"] = confusion_matrix(yte, pred, labels=list(range(len(LABELS)))).tolist()
        all_runs.append(m)
        print(f"seed={seed} acc={m['accuracy']} macro_f1={m['macro_f1']}")

    rule = metrics(yte.tolist(), [LABELS.index(rules(t)) for t in xte])
    accs = [r["accuracy"] for r in all_runs]
    f1s = [r["macro_f1"] for r in all_runs]
    summary = {
        "n": len(rows),
        "labels": LABELS,
        "class_counts": {LABELS[i]: int(counts.get(i, 0)) for i in range(len(LABELS))},
        "seeds": args.seeds,
        "model": "char TF-IDF + class-weighted LogisticRegression",
        "accuracy_mean": round(float(np.mean(accs)), 4),
        "accuracy_std": round(float(np.std(accs)), 4),
        "macro_f1_mean": round(float(np.mean(f1s)), 4),
        "macro_f1_std": round(float(np.std(f1s)), 4),
        "rules_baseline": rule,
        "runs": all_runs,
        "note": "small course experiment; do not treat as production model",
    }
    (out / "reply_mode_metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "reply_mode_confusion.csv").write_text(
        "label," + ",".join(LABELS) + "\n" +
        "\n".join(LABELS[i] + "," + ",".join(str(v) for v in all_runs[-1]["confusion"][i])
                  for i in range(len(LABELS))),
        encoding="utf-8-sig",
    )
    print("\n== summary ==")
    print(f"n={summary['n']}  acc={summary['accuracy_mean']}±{summary['accuracy_std']}  "
          f"macro-F1={summary['macro_f1_mean']}±{summary['macro_f1_std']}")
    print("\n== rules baseline ==")
    print(rule["report"])
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
