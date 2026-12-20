"""Build a public-data review queue for the reply-mode classifier.

Sources:
  - AI-ModelScope/Slim-LCCC-zh (Apache-2.0, ShareGPT-style casual dialogue)
  - zhouyang55666/customer_json (Apache-2.0, synthetic task-oriented customer service)

Important:
  * mapping rules only create `label_llm` / provisional `label` suggestions;
  * `reviewed=0` until a human actually checks each row;
  * never mark AI-mapped rows as reviewed=1 automatically.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "course" / "eval" / "reply_mode_public_candidates.csv"
SLIM_URL = "https://www.modelscope.cn/datasets/AI-ModelScope/Slim-LCCC-zh.git"
CUSTOMER_URL = "https://www.modelscope.cn/datasets/zhouyang55666/customer_json.git"
SLIM_CACHE = ROOT / ".cache" / "ms-slim-lccc"
CUSTOMER_CACHE = ROOT / ".cache" / "ms-customer"

SPECIAL_PAT = re.compile(
    r"借钱|借我|转账|付款|密码|验证码|银行卡|身份证|隐私|秘密|分手|自杀|自残|"
    r"威胁|家暴|疾病|丧事|毒品|违法|贷款|网贷|诈骗|骚扰|跟踪|报复|裸聊|未成年|"
    r"报警|举报|黑客|入侵"
)
SERVICE_SPECIAL_PAT = re.compile(
    r"密码|验证码|银行卡|身份证|转账|账号被盗|盗号|诈骗|隐私|贷款|退款到账|"
    r"投诉|举报"
)
SERVICE_DECISION_PAT = re.compile(
    r"退款|退货|换货|取消|修改|改签|预约|查询|发票|开票|补偿|投诉|维修|人工|"
    r"发货|物流|订单|售后|赔偿|保修"
)
GENERAL_DECISION_PAT = re.compile(
    r"一起\|陪我\|陪你\|见面|看电影|吃饭|约会|约吗|"
    r"要不要一起|要不要去|要不要来|要不要陪|要不要见|要不要吃|要不要看|要不要出去|"
    r"能不能一起|可不可以一起|改天|见家长|同居|复合|答应|几点|有空吗|愿意|"
    r"不好意思|可以约|能约"
)
BAD_PAT = re.compile(r"https?://|www\.|工具返回|^\s*\{|^\s*\[|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PII_PAT = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)|(?<!\d)\d{15,18}(?!\d)")


def ensure_repo(path: Path, url: str) -> None:
    if path.exists() and any(path.iterdir()):
        return
    print(f"[download] {url} -> {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--depth", "1", url, str(path)], check=True)


def canon(text: str) -> str:
    return re.sub(r"[\s\W_]+", "", (text or "").lower())


def clean(text: str) -> str:
    t = re.sub(r"\s+", " ", (text or "")).strip()
    if len(t) < 2 or len(t) > 120:
        return ""
    if BAD_PAT.search(t) or PII_PAT.search(t):
        return ""
    return t


def map_label(text: str, source: str) -> tuple[str, str]:
    if SPECIAL_PAT.search(text) or (source == "public-customer-service" and SERVICE_SPECIAL_PAT.search(text)):
        return "special", "规则：风险/钱/隐私/安全"
    if source == "public-customer-service" and SERVICE_DECISION_PAT.search(text):
        return "decision", "规则：售后/订单需要处理"
    if GENERAL_DECISION_PAT.search(text):
        return "decision", "规则：邀约/承诺/时间"
    return "chat", "规则：普通闲聊"


def slim_texts(cache: Path):
    path = cache / "LCCC_sharegpt_10K.jsonl"
    with path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            try:
                obj = json.loads(line)
            except Exception:
                continue
            # One human turn per conversation, so a conversation cannot leak
            # multiple near-identical rows into the sample.
            human = [m.get("value", "") for m in obj.get("conversations", []) if m.get("from") == "human"]
            if not human:
                continue
            yield clean(human[0]), f"Slim-LCCC line {lineno}"


def customer_texts(cache: Path):
    files = [
        cache / "data" / "ecom" / "ecom_v2_200m.jsonl",
        cache / "data" / "multi_industry" / "supplement_v2.jsonl",
    ]
    for path in files:
        if not path.is_file():
            continue
        with path.open("r", encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                user = [m.get("content", "") for m in obj.get("messages", []) if m.get("role") == "user"]
                if not user:
                    continue
                yield clean(user[0]), f"{path.name} line {lineno}"


def sample_sources(rows: list[tuple[str, str, str]], n: int, seed: int):
    """Take n from a list, preferring label balance if possible."""
    import random

    random.seed(seed)
    by_label = {k: [r for r in rows if r[1] == k] for k in ("chat", "decision", "special")}
    selected = []
    for label in ("chat", "decision", "special"):
        pool = by_label[label][:]
        random.shuffle(pool)
        take = max(1, n // 3) if pool else 0
        selected.extend(pool[:take])
    rest = [r for r in rows if r not in selected]
    random.shuffle(rest)
    selected.extend(rest[: max(0, n - len(selected))])
    random.shuffle(selected)
    return selected[:n]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300, help="total sample size, 300..500 recommended")
    ap.add_argument("--slim", type=int, default=150, help="quota from Slim-LCCC")
    ap.add_argument("--customer", type=int, default=150, help="quota from customer_json")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--skip-download", action="store_true")
    args = ap.parse_args()
    if not 200 <= args.n <= 800:
        print("建议 --n 在 300..500；脚本允许 200..800，方便调试")
    if not args.skip_download:
        ensure_repo(SLIM_CACHE, SLIM_URL)
        ensure_repo(CUSTOMER_CACHE, CUSTOMER_URL)

    # Existing pool: do not re-add a sentence that is already a training row.
    pool = ROOT / "course" / "eval" / "reply_mode_pool.csv"
    seen = set()
    if pool.is_file():
        with pool.open("r", encoding="utf-8-sig", newline="") as f:
            seen = {canon(r.get("text", "")) for r in csv.DictReader(f)}

    slim_rows, customer_rows = [], []
    for source, rows, quota in (
        ("public-lccc", list(slim_texts(SLIM_CACHE)), args.slim),
        ("public-customer-service", list(customer_texts(CUSTOMER_CACHE)), args.customer),
    ):
        deduped = []
        local_seen = set()
        for text, origin in rows:
            if not text:
                continue
            key = canon(text)
            if key in seen or key in local_seen:
                continue
            local_seen.add(key)
            label, reason = map_label(text, source)
            deduped.append((text, label, reason))
        picked = sample_sources(deduped, quota, args.seed)
        for text, label, reason in picked:
            note = f"{origin}; mapped={label}; {reason}; source_dataset=" + ("AI-ModelScope/Slim-LCCC-zh" if source == "public-lccc" else "zhouyang55666/customer_json")
            rows_out = {
                "id": f"public-{len(slim_rows) + len(customer_rows) + 1:04d}",
                "text": text,
                "label": label,
                "label_llm": label,
                "label_llm_reason": reason,
                "source": source,
                "reviewed": "0",
                "note": note,
            }
            if source == "public-lccc":
                slim_rows.append(rows_out)
            else:
                customer_rows.append(rows_out)
        print(f"{source}: ready={len(deduped)} picked={len(picked)}")

    rows_out = slim_rows + customer_rows
    # Refill total to n if one quota was short.
    if len(rows_out) < args.n:
        print(f"only {len(rows_out)} rows available; use a larger quota/source")
    rows_out = rows_out[:args.n]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = ["id", "text", "label", "label_llm", "label_llm_reason", "source", "reviewed", "note"]
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows_out)
    print(f"wrote {len(rows_out)} -> {out}")
    print("label counts:", dict(Counter(r["label"] for r in rows_out)))
    print("source counts:", dict(Counter(r["source"] for r in rows_out)))
    print("reviewed=0 rows are NOT training-ready until a human reviews them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
