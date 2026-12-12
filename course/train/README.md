# 训练与评测

## 回复模式（本项目主任务）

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
规则基线           acc 0.753  macro-F1 0.611
char TF-IDF + LR   acc 0.849±0.023  macro-F1 0.809±0.030
char TextCNN       acc 0.812±0.022  macro-F1 0.745±0.037
```

TextCNN 是从零训练，不是预训练模型微调；281 条小数据下没有超过 TF-IDF，这是真实 trade-off。

## 部署

```text
course/services/reply_mode_service
端口 11021
GET /health
POST /predict
```

## 数据

- 已复核 281 条；候选池 1,000 条（281 已复核 + 719 待审批）；
- 标注：`scripts/label_reply_mode_gui.py`；
- 数据：`course/eval/reply_mode_pool.csv`、`reply_mode_candidates.csv`。

完整说明见 [神经网络流程](../docs/神经网络流程_训练调参部署.md)。
