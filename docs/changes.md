# 对 ZerolanLiveRobot 的改动清单

> 原则：能旁路就旁路；必须改的，控制在 5 个文件、≤150 行。
> 版本：v2.3.0；改动以本文件为准，答辩时按此表讲“我做了什么”。

## 1. 代码改动

### 1.1 `common/utils/web_util.py`（约 30 行）
- 原实现依赖 `netifaces`，该包没有 cp311 Windows wheel，源码编译失败。
- 改为 `socket` 实现：UDP connect 取主网卡 IPv4；IPv6 用 `getaddrinfo`。
- 影响：只影响 ResServer/Playground 显示本机地址，不影响主链路。

### 1.2 `agent/api.py`（约 20 行）
- 在 `sentiment_analyse()` 开头加**本地 DanmakuAffect 服务**调用：
  `POST http://127.0.0.1:11020/emotion/predict`。
- 命中标签直接返回；服务不可用/标签不匹配时，回退到原 LLM 情感分析。
- 效果：TTS 情感选择从“一次 LLM 调用（0.6–1.5 s）”变为“本地 2–20 ms”。

### 1.3 `bot.py::on_danmaku` + `_danmaku_gate`（约 45 行）
- 弹幕不再全部送 LLM，先过本地门控：
  - 提问/指挥/求互动/攻击 → 必回；
  - 开心 → 35% 抽样（5 s 限流）；
  - 其他 → 8% 抽样。
- 服务不可用默认放行；`DANMAKU_GATE=0` 可一键关闭。
- 目的：弹幕洪峰时降 LLM 调用，同时不漏真问题。

### 1.4 `bot.py::_tts_without_block`（约 6 行）
- 分句后可能出现“。”这类纯标点片段，TTS 会返回 400。
- 加一个“必须含中文或字母数字”的判断，纯标点直接跳过。

### 1.5 `pipeline/llm/llm_sync.py`（约 5 行）
- DeepSeek 分支加 `max_tokens=160`、`temperature=0.7`、`timeout=20`。
- 原因：一次测试中模型输出 1058 字、耗时 7.5 s；限制后稳定在 0.7–2.1 s。
- 效果：端到端首句 2.28 s，长尾可控。

### 1.6 `devices/microphone.py`（约 25 行）
- 加 **300 ms pre-roll + 480 ms hangover**（30 ms 帧）。
- 原实现检测到语音结束立刻发事件，句首/句尾容易被切；现在保留触发前 300 ms、结束后 480 ms。
- 效果：真实麦克风 ASR 的吞字减少（待真人复测）。

### 1.7 `bot.py::asr_handler` + `_intent_of`（约 25 行）
- 语音输入先过模型意图：`提问/求互动` 直接走聊天，不再误触发命令分支。
- 例：“你会打开浏览器吗” → 提问 → 聊天；“打开浏览器” → 指挥 → 执行。
- 服务不可用时返回 None，沿用原关键词逻辑。

## 2. 配置改动

`resources/config.yaml` 由 `course/config/make_config.py` 生成，主要变化：

| 项 | 值 | 原因 |
|---|---|---|
| `pipeline.asr.predict_url` | `http://127.0.0.1:11001/asr/predict` | 自建 SenseVoice sidecar |
| `pipeline.tts.predict_url` | `http://127.0.0.1:11004/tts/predict` | 自建 TTS sidecar |
| `pipeline.llm` | `deepseek-chat` / `openai_format: true` | 真实 LLM（key 就绪后） |
| `pipeline.img_cap/ocr/vid_cap/vla/vec_db` | `enable: false` | 4 周范围裁剪 |
| `service.live_stream/game/playground/qqbot/browser/obs` | `enable: false` | 同上 |
| `service.live2d_viewer` | `enable: true`，Hiyori 模型 | 演示需要 |
| `system.enable_sentiment_analysis` | `true` | 触发本地情感 hook |
| `character.bot_name` | `小零` | 人设 |

## 3. 兼容性修补

- `qqbot.qq_num/root`：上游默认是 int `-1`，pydantic 要 str → 改为 `'-1'`。
- `webrtcvad` → `webrtcvad-wheels`（同模块名，预编译 wheel）。
- ASR sidecar 的 ONNX Runtime 预加载（见 `docs/modules/asr.md`），不改仓库。

## 4. 尚未改、计划改

| 文件 | 计划 |
|---|---|
| `bot.py::asr_handler` | 意图路由替代关键词 `in`（C-03，可砍） |

## 5. 回滚

```powershell
cd D:\AI_Pri_Ass\ZerolanLiveRobot
git diff -- .        # 查看改动
# 仓库是 zip 解压 + workspace git，如需回滚单文件：
# git checkout -- agent/api.py
```
