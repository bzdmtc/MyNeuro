# 本地 LLM 兜底（Qwen2.5-3B）

## 为什么选 3B

- 机器：RTX 5070 Ti 16 GB；CosyVoice2 已占一部分显存。
- 兜底模型要**快、稳、不抢显存**：Qwen2.5-3B-Instruct（bf16，约 5.9 GB）留出余量给 TTS/Live2D。
- 7B 质量更好但加载/首 token 更慢；如需升级，换 `OLLAMA_MODEL=qwen2.5:7b-instruct` 并装 Ollama 即可。

## 当前实现

- 模型目录：`course/models/Qwen2.5-3B-Instruct/`
- 服务：`course/services/local_llm_service/app.py`，端口 **11435**
- API 与 Ollama 兼容：
  - `POST /api/chat`：`{model, messages, stream:false, options}`
  - `GET /api/tags`
  - `GET /health`
- Web 的 `llm()`：DeepSeek → Ollama `11434` → 本地 `11435` → 固定道歉语。
- 桌面 `LLMSyncPipeline` 同样在 DeepSeek 异常时切本地。
- 返回字段 `llm_backend`：`deepseek` / `ollama` / `local` / `none`。

## 启动

`start_all.ps1` 会自动拉起（首次加载约 20 s + warmup）：

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\start.ps1
curl.exe http://127.0.0.1:11435/health
```

只重启本地 LLM：

```powershell
D:\AI_Pri_Ass\.envs\zlr\python.exe D:\AI_Pri_Ass\course\start_all.py --only local-llm
```

## 验证

```powershell
# 直接调本地
curl.exe -X POST http://127.0.0.1:11435/api/chat -H "Content-Type: application/json" `
  -d "{\"messages\":[{\"role\":\"user\",\"content\":\"你好\"}],\"stream\":false}"

# 强制走本地（临时）
$env:LLM_FORCE_OLLAMA='1'
D:\AI_Pri_Ass\.envs\zlr\python.exe D:\AI_Pri_Ass\course\start_all.py --only web
# 回复 JSON 里应出现 "llm_backend": "local"
```

实测：warm 单次 0.2–0.4 s；Web 文字端到端（含 TTS）约 3.9 s。

## 关于 Ollama

Ollama 安装包（1.86 GB）在这台机器网络下多次下载损坏（winget/Delivery Optimization、
代理都失败），因此先用**等价的本地 Transformers 服务**兜底；接口按 Ollama `/api/chat` 对齐。

以后网络正常时：

```powershell
winget install --id Ollama.Ollama -e
ollama pull qwen2.5:7b-instruct
ollama serve
```

代码会优先走 `11434`，无需改 Web。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `LOCAL_LLM_MODEL` | `course/models/Qwen2.5-3B-Instruct` | 模型目录 |
| `LOCAL_LLM_URL` | `http://127.0.0.1:11435` | 本地服务 |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | 可选 Ollama |
| `OLLAMA_MODEL` | `qwen2.5:7b-instruct` | Ollama 模型名 |
| `LLM_FORCE_OLLAMA` | `0` | 设为 1 可跳过 DeepSeek 强制本地 |
