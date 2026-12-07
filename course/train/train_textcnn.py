"""Small reproducible TextCNN training pipeline (course evidence).

This is a *pipeline* demo, not the production model: 40 gold seed samples are
too few to compete with the 20k-silver RoBERTa4. Use it to show data loading,
label mapping, train/validation split, class weights, training and metrics.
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

ROOT = Path(__file__).resolve().parents[2]
LABELS = ["开心", "平静", "生气", "惊讶"]
LABEL2ID = {x: i for i, x in enumerate(LABELS)}


class TextCNN(nn.Module):
    def __init__(self, vocab: int, emb: int = 64, filters: int = 64):
        super().__init__()
        self.emb = nn.Embedding(vocab, emb, padding_idx=0)
        self.convs = nn.ModuleList([nn.Conv1d(emb, filters, k, padding=k // 2) for k in (2, 3, 4)])
        self.drop = nn.Dropout(0.3)
        self.fc = nn.Linear(filters * 3, len(LABELS))

    def forward(self, x):
        e = self.emb(x).transpose(1, 2)
        pooled = [torch.max(torch.relu(c(e)), dim=2).values for c in self.convs]
        return self.fc(self.drop(torch.cat(pooled, dim=1)))


def load(path: Path):
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            label = (r.get("label") or "").strip()
            if text and label in LABEL2ID:
                rows.append((text, LABEL2ID[label]))
    return rows


def encode(texts, vocab, max_len=64):
    out = np.zeros((len(texts), max_len), dtype=np.int64)
    for i, text in enumerate(texts):
        ids = [vocab.get(ch, 1) for ch in text[:max_len]]
        out[i, : len(ids)] = ids
    return torch.tensor(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(ROOT / "course" / "eval" / "emotion_gold.csv"))
    ap.add_argument("--out", default=str(ROOT / "course" / "train" / "out"))
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    rows = load(Path(args.csv))
    if len(rows) < 12:
        print("样本太少；先标注至少 12 条。")
        return 1
    texts = [x[0] for x in rows]
    y = np.array([x[1] for x in rows])
    # Keep all classes in both splits for this tiny seed set.
    train_idx, test_idx = train_test_split(
        np.arange(len(rows)), test_size=0.25, random_state=args.seed, stratify=y
    )
    # Char vocab built from training text only.
    counter = Counter(ch for i in train_idx for ch in texts[i])
    vocab = {"<pad>": 0, "<unk>": 1}
    for ch, n in counter.items():
        if n >= 1:
            vocab[ch] = len(vocab)
    xtr = encode([texts[i] for i in train_idx], vocab)
    xte = encode([texts[i] for i in test_idx], vocab)
    ytr = torch.tensor(y[train_idx], dtype=torch.long)
    yte = torch.tensor(y[test_idx], dtype=torch.long)
    counts = np.bincount(y[train_idx], minlength=len(LABELS))
    weights = torch.tensor((counts.sum() / (len(LABELS) * np.maximum(counts, 1))), dtype=torch.float32)
    model = TextCNN(len(vocab))
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    lossf = nn.CrossEntropyLoss(weight=weights)
    for epoch in range(1, args.epochs + 1):
        model.train()
        opt.zero_grad()
        loss = lossf(model(xtr), ytr)
        loss.backward()
        opt.step()
        if epoch % 10 == 0 or epoch == 1:
            print(f"epoch {epoch:02d} loss={loss.item():.4f}", flush=True)
    model.eval()
    with torch.inference_mode():
        pred = model(xte).argmax(dim=1).tolist()
    gold = y[test_idx].tolist()
    metrics = {
        "n": len(rows),
        "train": len(train_idx),
        "test": len(test_idx),
        "epochs": args.epochs,
        "accuracy": round(accuracy_score(gold, pred), 4),
        "macro_f1": round(float(f1_score(gold, pred, average="macro", zero_division=0)), 4),
        "report": classification_report(gold, pred, labels=list(range(len(LABELS))),
                                        target_names=LABELS, digits=3, zero_division=0),
        "note": "seed-set pipeline smoke; not the deployed model",
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out / "textcnn.pt")
    (out / "vocab.json").write_text(json.dumps(vocab, ensure_ascii=False), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: metrics[k] for k in ("n", "train", "test", "accuracy", "macro_f1")}, ensure_ascii=False, indent=2))
    print(metrics["report"])
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
