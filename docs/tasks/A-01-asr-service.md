# 任务卡：A-01 ASR sidecar（SenseVoice / sherpa-onnx）

## 1. 背景
- 原项目 ASR 是 Paraformer（2022）/ Whisper-1 API，中文口语和标点弱；
- 我们已装好仓库环境 `D:\AI_Pri_Ass\.envs\zlr`，但**不要**在这个环境里装 torch；
- ASR 服务独立 venv + HTTP，按契约 `docs/01` 接入原 pipeline。

## 2. 目标
- 起一个 FastAPI 服务，监听 `127.0.0.1:11001`；
- 用 **sherpa-onnx + SenseVoice-Small ONNX**（CPU）做中文识别；
- 实现 `POST /asr/predict`、`POST /asr/stream-predict`、`GET /health`；
- 10 条 5–10 秒中文音频能出转写，P50 ≤1.5 s（CPU）。

## 3. 输入
| 类型 | 路径/接口 | 说明 |
|---|---|---|
| 契约 | `docs/01_接口契约.md` | 字段不要改 |
| 环境 | `D:\AI_Pri_Ass\.envs\asr`（新建） | `sherpa-onnx fastapi uvicorn soundfile` |
| 音频 | `D:\AI_Pri_Ass\data\asr_clips\*.wav` | 16k/mono；没有就先生成静音测试 |
| 模型 | sherpa-onnx SenseVoice 预训练 | 从官方 release 下载，放 `course/models/sensevoice/` |

## 4. 输出
| 类型 | 路径 |
|---|---|
| 代码 | `course/services/asr_service/app.py`、`requirements.txt`、`README.md` |
| 启动 | `course/services/asr_service/run.ps1`（用 `.envs\asr`） |
| 文档 | `docs/modules/asr.md`（模型版本、延迟、CER） |

## 5. 验收
```powershell
curl.exe http://127.0.0.1:11001/health
curl.exe -X POST http://127.0.0.1:11001/asr/predict `
  -F "audio=@D:\AI_Pri_Ass\data\asr_clips\001.wav" `
  -F "json={\"audio_path\":\"\",\"channels\":1,\"sample_rate\":16000}"
```
- 返回 `{"id":"...","transcript":"..."}`；
- 日志含 `latency_ms`；
- 服务重启后 3 秒内可用。

## 6. 边界
- 不改 `ZerolanLiveRobot/` 任何文件；
- 不改 `docs/01` 的字段；
- 不把 sherpa-onnx 装进 `.envs\zlr`；
- 不做流式增量识别（先 final-only，`stream-predict` 复用同一逻辑）。

## 7. 备注
- 云端兜底（DashScope/SiliconFlow）放在第二个任务卡 A-04，不要在这张卡里做；
- 模型下载失败就先用 `sherpa-onnx` 自带的 tiny 模型跑通接口，再换 SenseVoice；
- 完成后把“模型名 + 文件大小 + P50/P95”写进 `docs/modules/asr.md`。
