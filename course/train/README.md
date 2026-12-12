# 训练/评测说明

## 生产模型

线上情感模型是 `course/models/roberta4_affect.onnx`，训练数据约 20k 条银标，
4 类情感（开心/平静/生气/惊讶），指标见 `docs/04_实验记录.md` 的 E5c/E5d：

```text
sentiment accuracy 0.767 / macro-F1 0.689
```

它是**已经训练并导出 ONNX** 的生产模型；本项目主要做推理部署与人工金标评测。

## 本轮新增的 TextCNN pipeline smoke

`course/train/train_textcnn.py` 用来证明“数据加载 → 标签映射 → 划分 →
类别权重 → 训练 → 指标”这条代码链路可跑通，不是生产模型。

```powershell
D:\AI_Pri_Ass\.envs\cosy\Scripts\python.exe course\train\train_textcnn.py --epochs 20
```

注意：`course/eval/emotion_gold.csv` 只有 40 条 seed，训练/测试各 30/10，
指标没有统计意义；**不要把它写进最终模型效果**。

## 数据闭环

```text
窗口源助手“保存样本” → course/data/window_samples.csv（label 空）
  → scripts/label_emotion_gui.py 人工标注（1/2/3/4）
  → 合并进 emotion_gold.csv 或训练 CSV
  → train_textcnn.py / 既有 RoBERTa4 训练
  → ONNX / API 部署
  → eval_emotion.py 人工金标评测
```

## 部署

- 情感：`course/services/emotion_service/app.py`，11020；
- Web/建议/TTS：`web/app.py`，11040；
- 桌面窗口源：`desktop_app/window_assistant.py`；
- 冒烟：`scripts/smoke_web.py`。

## Reply-mode neural pipeline（2026-12）

```powershell
# 轻量基线
.\.envs\zlr\python.exe course\train\train_reply_mode.py --seeds 5

# TextCNN 训练 + 调参 + ONNX
.\.envs\cosy\Scripts\python.exe course\train\train_reply_mode_nn.py
```

产物：

```text
course/train/results/reply_mode_nn/
  model.pt / model.onnx / model.onnx.data
  vocab.json / config.json
  metrics.json / tuning.json / confusion.csv
```

结果：

```text
规则基线              acc 0.753  macro-F1 0.611
char TF-IDF + LR      acc 0.849±0.023  macro-F1 0.809±0.030
char TextCNN          acc 0.812±0.022  macro-F1 0.745±0.037
```

部署：`course/services/reply_mode_service`，端口 11021；生产回复仍由 LLM + 安全规则决定。
