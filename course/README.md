# course/ —— 旁路增强层

这里放**不侵入原仓库**的代码：模型服务、训练/评估脚本、配置与演示工具。
原仓库只改 5 个文件、约 150 行（见 `docs/changes.md`）。

## 端口分配

| 服务 | 端口 | 说明 |
|---|---|---|
| asr_service | 11001 | SenseVoice 本地 / 云端 API 兜底 |
| tts_service（网关） | 11004 | CosyVoice2 优先，edge 兜底 |
| tts_cosy_service | 11005 | CosyVoice2-0.5B |
| emotion_service | 11020 | RoBERTa4 ONNX（CPU） |
| dashboard | 11030 | 延迟/调用率/情感分布 |
| web | 11040 | Web + 悬浮助手 API |
| local-llm | 11435 | Qwen2.5-3B 本地兜底（Ollama 兼容） |
| Ollama（可选） | 11434 | 装了 Ollama 时优先走它 |

> 原 ZerolanCore 默认 11000；我们不再启动它，全部用 sidecar 替代。

## 接口契约

### ASR（对齐 ZerolanData）

`POST /asr/predict`，`multipart/form-data`：

- `json`: `{"audio_path": "...", "channels": 1, "sample_rate": 16000, ...}`
- `audio`: wav 文件

返回：

```json
{"id": "...", "transcript": "你好，小零"}
```

`POST /asr/stream-predict`：同上，`json` 里带 `is_final`，`audio` 为二进制。
返回单行 JSON（不要 NDJSON，原 pipeline 按整块解析）。

### TTS（对齐 ZerolanData）

`POST /tts/predict`，`application/json`：

```json
{
  "text": "今天也谢谢你来看我",
  "text_language": "auto",
  "refer_wav_path": ".../zh/[开心]ref.wav",
  "prompt_text": "参考音频的转写",
  "prompt_language": "zh",
  "audio_type": "wav"
}
```

返回：`audio/wav` 原始字节。

**情感映射**：从 `refer_wav_path` 文件名解析 `[开心]`，转成 CosyVoice2 的 instruct 文本；
参考音频可以用同一音色的 5 份拷贝，避免录 5 种情绪。

### Emotion（自定义）

`POST /emotion/predict`：

```json
{"text": "这操作也太菜了吧", "tasks": ["sentiment", "intent", "toxic"]}
```

返回：

```json
{
  "sentiment": {"label": "生气", "score": 0.91},
  "intent": {"label": "吐槽", "score": 0.84},
  "toxic": {"label": "攻击", "score": 0.77}
}
```

`GET /health` 返回模型版本、延迟、阈值。

## 目录

```
course/
├─ services/
│  ├─ asr_service/      # FastAPI + SenseVoice/云端
│  ├─ tts_service/      # 网关：Cosy 优先、edge 兜底
│  ├─ tts_cosy_service/ # CosyVoice2
│  ├─ emotion_service/  # FastAPI + onnxruntime
│  ├─ dashboard/        # 看板
│  └─ mock_llm/         # 离线联调
├─ eval/                # 基线测速、CER、端到端
├─ config/              # 端口/阈值/开关
└─ models/              # roberta4 + sensevoice（运行必需）
```

B 站/弹幕语料与训练脚本已删除，不再属于本项目；悬浮助手在根 `assistant/`。

## 原则

1. 能用 HTTP 旁路解决的，不改原仓库；
2. 每个服务独立 venv，依赖隔离；
3. 任何服务挂掉都要有降级，不允许演示中断；
4. 所有指标可复现：固定 seed、记录版本、保存日志。
