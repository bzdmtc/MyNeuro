"""Train, tune and export the neural reply-mode classifier.

This is the neural-network counterpart to the TF-IDF baseline:
  * char-level TextCNN (PyTorch)
  * stratified train/validation/test split
  * class weights for the rare `special` class
  * small hyper-parameter grid, selected on validation macro-F1
  * multi-seed final evaluation
  * final all-data model exported to ONNX for the FastAPI sidecar

Run with the CosyVoice environment (contains torch):
  D:\\AI_Pri_Ass\\.envs\\cosy\\Scripts\\python.exe course\\train\\train_reply_mode_nn.py

Outputs:
  course/train/results/reply_mode_nn/{model.pt,model.onnx,vocab.json,config.json,metrics.json,tuning.json}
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
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CSV = ROOT / "course" / "eval" / "reply_mode_pool.csv"
DEFAULT_OUT = ROOT / "course" / "train" / "results" / "reply_mode_nn"
LABELS = ["chat", "decision", "special"]
LABEL2ID = {x: i for i, x in enumerate(LABELS)}
MAX_LEN = 64


class TextCNN(nn.Module):
    def __init__(self, vocab_size: int, emb: int = 64, filters: int = 64, dropout: float = 0.3):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, emb, padding_idx=0)
        self.convs = nn.ModuleList([nn.Conv1d(emb, filters, k, padding=k // 2) for k in (2, 3, 4)])  # 2/3/4 三种卷积核：抓不同长度的字符片段
        self.drop = nn.Dropout(dropout)
        self.fc = nn.Linear(filters * 3, len(LABELS))  # 三种卷积各池化成一个向量，拼起来做三分类

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e = self.emb(x).transpose(1, 2)  # [batch, 字符数] → [batch, emb, 字符数]，Conv1d 需要通道在前
        pooled = [torch.max(torch.relu(c(e)), dim=2).values for c in self.convs]  # 每种卷积取最强响应
        return self.fc(self.drop(torch.cat(pooled, dim=1)))  # 拼接 + Dropout + 三分类


def load_rows(path: Path) -> list[tuple[str, str]]:
    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            label = (r.get("label") or "").strip().lower()
            if text and label in LABEL2ID:
                rows.append((text, label))
    return rows


def build_vocab(texts: list[str]) -> dict[str, int]:
    counter = Counter(ch for t in texts for ch in t)
    vocab = {"<pad>": 0, "<unk>": 1}
    for ch, _ in counter.most_common():
        vocab[ch] = len(vocab)
    return vocab


def encode(texts: list[str], vocab: dict[str, int]) -> torch.Tensor:
    out = np.zeros((len(texts), MAX_LEN), dtype=np.int64)
    for i, text in enumerate(texts):
        ids = [vocab.get(ch, 1) for ch in text[:MAX_LEN]]
        out[i, : len(ids)] = ids
    return torch.tensor(out, dtype=torch.long)


def class_weights(y: np.ndarray) -> torch.Tensor:
    counts = np.bincount(y, minlength=len(LABELS))
    weights = counts.sum() / (len(LABELS) * np.maximum(counts, 1))
    return torch.tensor(weights, dtype=torch.float32)


def fit_model(
    tr_texts: list[str],
    tr_y: np.ndarray,
    va_texts: list[str],
    va_y: np.ndarray,
    cfg: dict,
    seed: int,
    device: torch.device,
) -> tuple[TextCNN, dict[str, int], dict]:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    vocab = build_vocab(tr_texts)  # 只用训练集建词表，验证/测试集不参与，防止泄漏
    xtr = encode(tr_texts, vocab).to(device)
    xva = encode(va_texts, vocab).to(device)
    ytr = torch.tensor(tr_y, dtype=torch.long, device=device)
    yva = torch.tensor(va_y, dtype=torch.long, device=device)
    model = TextCNN(len(vocab), cfg["emb"], cfg["filters"], cfg["dropout"]).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=1e-4)
    lossf = nn.CrossEntropyLoss(weight=class_weights(tr_y).to(device))
    best_f1, best_state, best_epoch = -1.0, None, 0
    history = []
    for epoch in range(1, cfg["epochs"] + 1):
        model.train()
        opt.zero_grad()
        loss = lossf(model(xtr), ytr)  # 前向 + 交叉熵损失（类别加权）
        loss.backward()  # 反向传播：算每个参数的梯度
        opt.step()  # 优化器：按梯度更新参数
        model.eval()
        with torch.inference_mode():
            pred = model(xva).argmax(dim=1).cpu().tolist()
        val_f1 = float(f1_score(va_y, pred, average="macro", zero_division=0))
        history.append({"epoch": epoch, "loss": round(float(loss.item()), 4), "val_macro_f1": round(val_f1, 4)})
        if val_f1 > best_f1:  # 验证集 macro-F1 提升才保存，等价于 early stopping / best checkpoint
            best_f1, best_epoch = val_f1, epoch
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    if best_state:
        model.load_state_dict(best_state)
    return model, vocab, {"best_val_macro_f1": round(best_f1, 4), "best_epoch": best_epoch, "history": history}


def evaluate(model: TextCNN, texts: list[str], y: np.ndarray, vocab: dict[str, int], device: torch.device) -> dict:
    model.eval()
    with torch.inference_mode():
        pred = model(encode(texts, vocab).to(device)).argmax(dim=1).cpu().tolist()
    return {
        "accuracy": round(float(accuracy_score(y, pred)), 4),
        "macro_f1": round(float(f1_score(y, pred, average="macro", zero_division=0)), 4),
        "report": classification_report(y, pred, labels=list(range(len(LABELS))), target_names=LABELS,
                                        digits=3, zero_division=0),
        "confusion": confusion_matrix(y, pred, labels=list(range(len(LABELS)))).tolist(),
    }


def run_trial(rows: list[tuple[str, str]], seed: int, cfg: dict, device: torch.device) -> dict:
    texts = [x[0] for x in rows]
    y = np.array([LABEL2ID[x[1]] for x in rows])
    tr_idx, te_idx = train_test_split(np.arange(len(rows)), test_size=0.3, random_state=seed, stratify=y)  # 先切 30% 测试集，只在最后评估
    tr_idx, va_idx = train_test_split(tr_idx, test_size=0.15, random_state=seed + 1000, stratify=y[tr_idx])  # 再从剩余切 15% 验证集，用来早停/选模型
    model, vocab, fit = fit_model(
        [texts[i] for i in tr_idx], y[tr_idx],
        [texts[i] for i in va_idx], y[va_idx],
        cfg, seed, device,
    )
    test = evaluate(model, [texts[i] for i in te_idx], y[te_idx], vocab, device)  # 测试集只在训练/调参结束后用一次
    return {"seed": seed, "config": cfg, "val": fit, "test": test,
            "n_train": len(tr_idx), "n_val": len(va_idx), "n_test": len(te_idx)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(DEFAULT_CSV))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--tune-seeds", type=int, default=2)
    ap.add_argument("--epochs", type=int, default=28)
    ap.add_argument("--quick", action="store_true")
    args = ap.parse_args()
    rows = load_rows(Path(args.csv))
    if len(rows) < 30:
        print(f"只有 {len(rows)} 条有标签数据，至少 30 条")
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"device={device} n={len(rows)}")

    base = {"emb": 64, "filters": 64, "dropout": 0.3, "lr": 2e-3, "epochs": args.epochs}
    grid = [  # 调参网格：6 组超参数，C 负责看验证集选最佳
        base,
        {**base, "emb": 96, "filters": 96},
        {**base, "dropout": 0.5},
        {**base, "lr": 1e-3, "filters": 96},
        {**base, "emb": 96, "dropout": 0.5},
        {**base, "filters": 96, "dropout": 0.5},
    ]
    if args.quick:
        grid = grid[:2]
    tuning = []
    for i, cfg in enumerate(grid):
        vals = []
        for s in range(args.tune_seeds):
            r = run_trial(rows, s, cfg, device)
            vals.append(r["val"]["best_val_macro_f1"])
            tuning.append({"trial": i, "seed": s, "config": cfg, "val_macro_f1": vals[-1]})
            print(f"tune {i} seed {s}: val_f1={vals[-1]:.4f} cfg={cfg}")
        cfg["_mean_val_f1"] = round(float(np.mean(vals)), 4)
    best = max(grid, key=lambda c: c["_mean_val_f1"])
    best_cfg = {k: v for k, v in best.items() if not k.startswith("_")}
    print(f"best cfg={best_cfg} val={best['_mean_val_f1']}")

    runs = []
    for seed in range(args.seeds):
        r = run_trial(rows, seed, best_cfg, device)
        runs.append(r)
        print(f"seed={seed} test_acc={r['test']['accuracy']} test_f1={r['test']['macro_f1']}")
    accs = [r["test"]["accuracy"] for r in runs]
    f1s = [r["test"]["macro_f1"] for r in runs]
    summary = {
        "n": len(rows),
        "labels": LABELS,
        "class_counts": {LABELS[i]: int(v) for i, v in enumerate(np.bincount(
            [LABEL2ID[x[1]] for x in rows], minlength=len(LABELS)))},
        "model": "char TextCNN (PyTorch)",
        "device": str(device),
        "best_config": best_cfg,
        "tuning_best_val_macro_f1": best["_mean_val_f1"],
        "seeds": args.seeds,
        "accuracy_mean": round(float(np.mean(accs)), 4),
        "accuracy_std": round(float(np.std(accs)), 4),
        "macro_f1_mean": round(float(np.mean(f1s)), 4),
        "macro_f1_std": round(float(np.std(f1s)), 4),
        "runs": runs,
        "note": f"{len(rows)}-row reviewed training set; includes public Slim-LCCC / customer-service rows after review",
    }
    (out / "metrics.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "tuning.json").write_text(json.dumps(tuning, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "config.json").write_text(json.dumps({**best_cfg, "labels": LABELS, "max_len": MAX_LEN},
                                                ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "confusion.csv").write_text(
        "label," + ",".join(LABELS) + "\n" +
        "\n".join(LABELS[i] + "," + ",".join(str(v) for v in runs[-1]["test"]["confusion"][i])
                  for i in range(len(LABELS))),
        encoding="utf-8-sig",
    )

    # Final deployment model: retrain on all rows with the selected config.
    all_texts = [x[0] for x in rows]
    all_y = np.array([LABEL2ID[x[1]] for x in rows])
    final_model, final_vocab, _ = fit_model(all_texts, all_y, all_texts[-1:], all_y[-1:], best_cfg, 42, device)
    torch.save(final_model.state_dict(), out / "model.pt")
    (out / "vocab.json").write_text(json.dumps(final_vocab, ensure_ascii=False), encoding="utf-8")
    final_model.eval()
    dummy = encode(["测试"], final_vocab).to(device)
    try:
        torch.onnx.export(  # 导出 ONNX：部署时用 ONNX Runtime，不需要带 PyTorch
            final_model, dummy, str(out / "model.onnx"),
            input_names=["input_ids"], output_names=["logits"],
            dynamic_axes={"input_ids": {0: "batch"}, "logits": {0: "batch"}},
            opset_version=17,
        )
        print("exported", out / "model.onnx")
    except Exception as exc:  # noqa: BLE001
        print("onnx export failed:", str(exc)[:200])

    print("\n== summary ==")
    print(f"n={summary['n']} acc={summary['accuracy_mean']}±{summary['accuracy_std']} "
          f"macro-F1={summary['macro_f1_mean']}±{summary['macro_f1_std']}")
    print(runs[-1]["test"]["report"])
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
