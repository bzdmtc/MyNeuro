# course/：模型服务与实验

当前主链路：

```text
ASR 11001
TTS 网关 11004（edge 优先，Cosy 可选）
emotion 11020
reply-mode ONNX 11021（辅助分类器）
Web 11040
```

## 目录

```text
services/asr_service       SenseVoice ASR
services/tts_service       edge-tts / Cosy 网关
services/emotion_service   RoBERTa4 ONNX 情感
services/reply_mode_service TextCNN ONNX 回复模式
train/                     TF-IDF / TextCNN 训练、调参、导出
eval/                      评测与数据
assets/tts_prompts         TTS 参考音频
```

## 训练与部署

```powershell
# TF-IDF 基线
.\.envs\zlr\python.exe course\train\train_reply_mode.py --seeds 5

# TextCNN + 调参 + ONNX
.\.envs\cosy\Scripts\python.exe course\train\train_reply_mode_nn.py
```

结果：

```text
规则基线      acc 0.753  macro-F1 0.611
TF-IDF + LR   acc 0.849±0.023  macro-F1 0.809±0.030
TextCNN       acc 0.812±0.022  macro-F1 0.745±0.037
```

## 数据

- 已复核：281 条（人工 189 / 合成 79 / OCR 13）
- 候选池：1,000 条（281 已复核 + 719 待人工审批）

详见根 [README](../README.md) 和 [神经网络流程](../docs/神经网络流程_训练调参部署.md)。
