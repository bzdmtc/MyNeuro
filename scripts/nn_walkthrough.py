"""Guided, file-by-file walkthrough of the reply-mode neural pipeline.

Run:
    .\.envs\zlr\python.exe scripts\nn_walkthrough.py
It prints real data stats, code excerpts, metrics and live /predict results.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]


def section(title: str) -> None:
    print("\n" + "=" * 76)
    print(title)
    print("=" * 76)


def show(path: Path, start: int, end: int) -> None:
    print(f"\n--- {path.relative_to(ROOT)}  L{start}-L{end} ---")
    lines = path.read_text(encoding="utf-8").splitlines()
    for n in range(start, min(end, len(lines)) + 1):
        print(f"{n:4d} | {lines[n - 1]}")


section("STEP 1 数据：课程集 768 条")
data = ROOT / "course" / "eval" / "reply_mode_pool.csv"
rows = list(csv.DictReader(data.open(encoding="utf-8-sig")))
print("文件:", data.relative_to(ROOT), "总行数:", len(rows))
print("标签分布:", dict(Counter(r["label"] for r in rows)))
print("来源分布:", dict(Counter(r.get("source", "") for r in rows)))
print("前三条:")
for r in rows[:3]:
    print(" ", r.get("text"), "|", r.get("label"), "|", r.get("source"))

section("STEP 2 代码：字符级 TextCNN 定义")
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 40, 52)

section("STEP 3 代码：词表、编码、类别权重")
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 54, 85)

section("STEP 4 代码：训练循环（前向/损失/反向/AdamW）")
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 87, 126)

section("STEP 5 代码：切分与验证集选择")
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 141, 155)

section("STEP 6 代码：调参、全数据重训、ONNX 导出")
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 156, 202)
show(ROOT / "course" / "train" / "train_reply_mode_nn.py", 225, 249)

section("STEP 7 结果：真实 metrics.json")
metrics = json.loads((ROOT / "course" / "train" / "results" / "reply_mode_nn" / "metrics.json").read_text(encoding="utf-8"))
for key in ("n", "model", "best_config", "accuracy_mean", "accuracy_std", "macro_f1_mean", "macro_f1_std", "tuning_best_val_macro_f1"):
    print(f"{key}: {metrics.get(key)}")
print("class_counts:", metrics.get("class_counts"))

section("STEP 8 部署：ONNX 服务 11021")
show(ROOT / "course" / "services" / "reply_mode_service" / "app.py", 36, 47)
show(ROOT / "course" / "services" / "reply_mode_service" / "app.py", 67, 83)
for text in ["今天好累", "明天能陪我去青城山吗？", "能不能借我两百块钱？"]:
    try:
        r = requests.post("http://127.0.0.1:11021/predict", json={"text": text}, timeout=5)
        print(f"predict({text!r}) -> {r.text}")
    except Exception as exc:
        print(f"predict({text!r}) -> service unavailable: {exc}")

section("STEP 9 Web 接入：本地模型是前置预检")
show(ROOT / "web" / "app.py", 550, 568)
show(ROOT / "web" / "app.py", 625, 628)

section("STEP 10 修正闭环：用户改回复后的记忆与候选")
show(ROOT / "web" / "app.py", 575, 598)
show(ROOT / "web" / "app.py", 852, 879)

section("STEP 11 对比：RoBERTa fine-tune")
show(ROOT / "course" / "train" / "finetune_reply_roberta.py", 39, 50)
show(ROOT / "course" / "train" / "finetune_reply_roberta.py", 96, 104)
print("\n（完整训练/调参命令见脚本顶部 docstring；本次走读不重新训练，避免覆盖已有模型。）")
