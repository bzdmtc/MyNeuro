"""Fine-tune the existing Chinese RoBERTa encoder for reply-mode (chat/decision/special).

This is a *real* fine-tune experiment, separate from the from-scratch TextCNN.
It uses the local encoder at course/models/roberta4 as the starting point and
trains a new 3-class head on the reviewed reply-mode CSV.

Run with the CosyVoice env (contains torch + transformers):
  D:\\AI_Pri_Ass\\.envs\\cosy\\Scripts\\python.exe course\\train\\finetune_reply_roberta.py

Outputs:
  course/train/results/reply_mode_roberta_ft/
    head.pt, metrics.json, config.json
The full encoder is not duplicated; the config records the base path.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
DEFAULT_BASE = ROOT / "course" / "models" / "roberta4"
DEFAULT_OUT = ROOT / "course" / "train" / "results" / "reply_mode_roberta_ft"
LABELS = ["chat", "decision", "special"]
LABEL2ID = {x: i for i, x in enumerate(LABELS)}


class RobertaClassifier(nn.Module):
    def __init__(self, base: str, hidden: int = 768):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(base, local_files_only=True)
        self.drop = nn.Dropout(0.2)
        self.head = nn.Linear(hidden, len(LABELS))

    def forward(self, input_ids, attention_mask):
        out = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        # CLS pooling; the encoder already has a pooler, but CLS is stable.
        return self.head(self.drop(out.last_hidden_state[:, 0]))


def load_rows(path: Path):
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            label = (r.get("label") or "").strip().lower()
            if text and label in LABEL2ID:
                rows.append((text, label))
    return rows


def evaluate(model, loader, device):
    model.eval()
    gold, pred = [], []
    with torch.inference_mode():
        for batch in loader:
            ids = batch["input_ids"].to(device)
            mask = batch["attention_mask"].to(device)
            logits = model(ids, mask)
            pred.extend(logits.argmax(dim=1).cpu().tolist())
            gold.extend(batch["labels"].tolist())
    return gold, pred


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--base", default=str(DEFAULT_BASE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rows = load_rows(Path(args.csv))
    if len(rows) < 30:
        print("not enough rows", len(rows))
        return 1
    texts = [x[0] for x in rows]
    y = np.array([LABEL2ID[x[1]] for x in rows])
    tr_idx, te_idx = train_test_split(np.arange(len(rows)), test_size=0.2, random_state=args.seed, stratify=y)  # 20% 测试集，只在最后评估
    tr_idx, va_idx = train_test_split(tr_idx, test_size=0.15, random_state=args.seed + 1, stratify=y[tr_idx])  # 从剩余切 15% 验证集，用于早停
    tokenizer = AutoTokenizer.from_pretrained(args.base, local_files_only=True)
    model = RobertaClassifier(args.base).to(device)
    counts = np.bincount(y[tr_idx], minlength=3)
    weights = torch.tensor(counts.sum() / (3 * np.maximum(counts, 1)), dtype=torch.float32, device=device)
    lossf = nn.CrossEntropyLoss(weight=weights)  # 类别加权：special 少，给更高权重
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)

    def make_loader(indices, shuffle=False):
        ds = list(indices)
        if shuffle:
            random.shuffle(ds)
        for i in range(0, len(ds), args.batch):
            chunk = ds[i:i + args.batch]
            enc = tokenizer([texts[j] for j in chunk], padding=True, truncation=True,
                            max_length=64, return_tensors="pt")
            yield {"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"],
                   "labels": torch.tensor(y[chunk], dtype=torch.long)}

    best_f1, best_state = -1, None
    history = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        total = 0.0
        for batch in make_loader(tr_idx, shuffle=True):
            opt.zero_grad()
            logits = model(batch["input_ids"].to(device), batch["attention_mask"].to(device))
            loss = lossf(logits, batch["labels"].to(device))
            loss.backward()  # 反向传播：只更新编码器 + 新分类头
            opt.step()
            total += float(loss.item())
        gold, pred = evaluate(model, make_loader(va_idx), device)
        val_f1 = float(f1_score(gold, pred, average="macro", zero_division=0))
        history.append({"epoch": epoch, "loss": round(total, 4), "val_macro_f1": round(val_f1, 4)})
        print(f"epoch {epoch}: loss={total:.3f} val_f1={val_f1:.4f}", flush=True)
        if val_f1 > best_f1:
            best_f1 = val_f1
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    if best_state:
        model.load_state_dict(best_state)
    gold, pred = evaluate(model, make_loader(te_idx), device)  # 测试集只在最后评估一次
    metrics = {
        "n": len(rows), "n_train": len(tr_idx), "n_val": len(va_idx), "n_test": len(te_idx),
        "base_encoder": str(Path(args.base)),
        "model": "RoBERTa encoder + 3-class head, fine-tuned",
        "device": str(device), "epochs": args.epochs,
        "best_val_macro_f1": round(best_f1, 4),
        "accuracy": round(float(accuracy_score(gold, pred)), 4),
        "macro_f1": round(float(f1_score(gold, pred, average="macro", zero_division=0)), 4),
        "report": classification_report(gold, pred, labels=list(range(3)), target_names=LABELS,
                                        digits=3, zero_division=0),
        "history": history,
        "note": "real fine-tune on 281 reviewed reply-mode rows; base encoder is a historical asset",
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.save(model.head.state_dict(), out / "head.pt")  # 只保存新分类头；编码器来自 course/models/roberta4
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "config.json").write_text(json.dumps({
        "base_encoder": str(Path(args.base)), "labels": LABELS, "max_len": 64,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: metrics[k] for k in ("n", "n_train", "n_val", "n_test", "accuracy", "macro_f1")},
                     ensure_ascii=False, indent=2))
    print(metrics["report"])
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
