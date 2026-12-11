# 会“读空气”的 AI 虚拟主播（期末大作业）

基于 [ZerolanLiveRobot](https://github.com/AkagawaTsurunaki/ZerolanLiveRobot) v2.3.0 的改造：
**SenseVoice ASR + DeepSeek + CosyVoice2 TTS + 自训练 DanmakuAffect（RoBERTa 多任务）+ Web Live2D 对话页**。

## 功能

- **悬浮球 + Live2D**：右下角小球可拖动/记忆位置；点击展开 Live2D 面板，打字或“按住说话” → ASR → 情感/意图 → DeepSeek → TTS；右键模型 / Esc 收起
- 表情随用户情绪变化；TTS 播放时口型同步（音频 RMS 驱动）
- ONNX 部署（CPU 15–21 ms），hybrid4 低置信回退规则
- TTS 网关：CosyVoice2 本地优先，edge-tts 自动兜底
- **LLM 双路**：DeepSeek 优先，失败自动切本地 Qwen2.5-3B（Ollama 兼容 API，11435）

> B 站直播/弹幕功能及语料、训练脚本、回放 demo **已从项目中删除**，运行时不依赖。

## 快速开始

```powershell
# 启动全部：ASR / TTS 网关 / Cosy / emotion / dashboard / web
powershell -ExecutionPolicy Bypass -File .\start.ps1

# 浏览器打开
# http://127.0.0.1:11040/console（回复台，旧聊天页在 /chat）

# 停止
powershell -ExecutionPolicy Bypass -File .\stop.ps1
```

## 窗口回复助手（新主链路）

首次启动会显示登录页；用户可自助注册，管理员账号为 `admin / admin123`（请及时修改）。

```powershell
# 1. 启动服务（不启桌宠）
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser -NoPet

# 2. 打开一个聊天窗口，最大化但不要最小化

# 3. 启动桌面 HUD（登录后选择窗口源）
.\启动窗口助手.bat
```

选择窗口源 → 开始跟随。窗口被其他程序覆盖也可以捕获；有新文字才 OCR/调用 LLM；默认复制推荐回复并语音播报，`Ctrl+Alt+Enter` 确认发送，`Ctrl+Alt+Space` 重播。

详细说明：[desktop_app/README.md](desktop_app/README.md)

## 上线/缓存/数据库

- 登录、RBAC、CSRF、审计：`web/auth.py`、`web/routes_auth.py`；
- SQLite 开发 / PostgreSQL 生产：`ZLR_DB_URL`；
- Redis 可选，故障自动回退内存：`web/cache.py`、`REDIS_URL`；
- 部署依赖：`deploy/docker-compose.yml`；
- 一键启动/分发方案：[部署与一键启动](docs/部署与一键启动.md)；
- 新用户流程：[新用户使用手册](docs/新用户使用手册.md)；
- 神经网络/评分标准补充：[神经网络实验补充](docs/神经网络实验补充_评分标准.md)；
- 组员一键部署（给 AI 的提示词）：[组员一键部署](docs/组员一键部署_AI提示词.md)；
- 轻量部署/性能：[轻量部署与性能](docs/轻量部署与性能.md)；
- 性能/功耗实测：[性能与功耗报告](docs/性能与功耗报告.md)；
- 管理后台：`/admin`（仅管理员，真实服务监控 + 一键启动 + 用户/反馈/审计）；
- 完整手册：[上线架构与运行手册](docs/上线架构与运行手册.md)。

## 目录

```
desktop_app/         # 窗口源回复助手（WGC + HUD + 热键）
assistant/           # 可移植：悬浮球 + Live2D + 文字/语音（独立复用）
web/                 # 宿主页 + API（11040）
course/services/     # ASR / TTS / Cosy / emotion / dashboard
course/eval/         # 情感标注/评测、ASR、延迟
data/asr_clips/      # ASR 回归音频
docs/                # 状态、排障、接口、历史实验
scripts/             # 环境依赖清单
```

## 文档

- [当前状态](PROJECT_STATE.md)
- [悬浮助手接入](assistant/README.md)
- [窗口分工](docs/窗口分工.md)
- [运行排障](docs/运行排障.md)
- [接口契约](docs/01_接口契约.md)
- [部署手册](docs/部署手册.md)

## 关键指标

| 项 | 结果 |
|---|---|
| ASR CER | 2.11%（50 条合成），P50 78.5 ms |
| 情感/意图/攻击 F1 | 0.689 / 0.695 / 0.704 |
| 情感选择延迟 | 15–21 ms |
| Web 端到端 | 文字 **3.0 s** / 语音 **3.5 s**（含 TTS） |

## 模型/环境文件（不在 git 中）

GitHub 仓库只放代码和网页资源（约 10 MB），以下大文件/私密文件未上传：

- .envs/、.cache/、.secrets/（DeepSeek key）
- course/models/（SenseVoice、RoBERTa、Qwen2.5-3B，共约 6.5 GB）
- course/third_party/CosyVoice/（模型 5.3 GB）
- tools/ffmpeg.exe（本地工具）

部署时按 docs/部署手册.md 与 docs/本地LLM兜底.md 放置模型；key 放 .secrets/deepseek.key。

## 许可与合规

- 原仓库 MIT；Live2D Hiyori 示例模型遵循 Live2D 官方许可，仅课程演示；
- 历史弹幕语料仅公开文本，不含用户标识，不二次分发；已归档；
- DeepSeek key 存于 `.secrets/`，已被 gitignore，请勿提交。

