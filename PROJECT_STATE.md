# PROJECT_STATE

> 唯一跨窗口状态文件。新窗口先读它，再读 `docs/窗口分工.md`。
> 最后更新：2026-11-11 11:25

## 1. 当前状态

**主链路已全部跑通，服务当前在线。**

| 服务 | 端口 | 状态 |
|---|---|---|
| ASR（SenseVoice int8） | 11001 | ✅ |
| TTS 网关（Cosy 优先 / edge 兜底） | 11004 | ✅ |
| CosyVoice2-0.5B | 11005 | ✅ |
| 情感/意图（RoBERTa4 + hybrid4） | 11020 | ✅ |
| 看板 | 11030 | ✅ |
| **Web / 悬浮助手** | **11040** | ✅ |
| **本地 LLM 兜底（Qwen2.5-3B）** | **11435** | ✅ |
| DeepSeek API | 外网 | ✅ 余额可用 |

一键启动（根目录）：

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\start.ps1
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\stop.ps1
```

## 2. 已验证

- ASR 50 条合成：CER **2.11%**，P50 **78.5 ms**
- 情感模型 20k：测试 **0.689 / 0.695 / 0.704**（sent/intent/toxic）
- ONNX 407 MB，CPU **15–21 ms**；`hybrid4` 低置信回退规则
- 端到端：ASR 59 ms → LLM 1502 ms → 情感 29 ms → Cosy 首句 1.8 s，总 **3.38 s**
- edge 缓存命中首句 **1.15 s**
- TTS 网关：Cosy 正常返回 `X-Backend: cosyvoice2`；杀掉 Cosy 后自动回退 `edge`
- **悬浮助手（assistant/）**：右下角小球可拖动/记忆位置；点击展开 420×640 面板；右键模型 / Esc / “—” 收起；iframe 隔离，宿主样式不受影响
- **Live2D**：Hiyori 全身模型；情感驱动表情；TTS 音频 RMS 驱动口型（0.03–0.75）
- **LLM 双路**：DeepSeek 优先；失败自动切本地 Qwen2.5-3B（11435）；`llm_backend` 返回 deepseek/local 已实测
- 文字 3.0 s、语音 3.5 s；音频返回并可播放
- 启动/停止脚本实测通过，服务在父进程退出后存活
- **B 站/弹幕已删除**：`services/live_stream`、事件、bot 回调、配置、语料、训练脚本、回放 demo 全部移除；运行时不依赖

## 3. 未验证 / 待办

| 优先级 | 事项 | 说明 |
|---|---|---|
| **P0** | 真实麦克风授权 | Edge 直接打开可用；DSH 内嵌预览会拒绝。用 Edge 新标签页打开即可 |
| **P1** | 看板实时指标 | 现在只显示 health，没有 P50/P99/调用率 |
| **P1** | 悬浮球 UI 细化 | 图标/大小/展开动画/主题，等用户后续定 |
| **P2** | 演示录屏 | 3 分钟视频未录 |
| **P2** | 提交打包 | zip 未打；模型 407 MB / Cosy 5.3 GB 需单列 |

## 4. 关键路径与命令

```powershell
# 启动全部
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\start.ps1

# 主入口：浏览器打开
# http://127.0.0.1:11040

# 只重启 Web
D:\AI_Pri_Ass\.envs\zlr\python.exe D:\AI_Pri_Ass\course\start_all.py --only web

# 语音注入
D:\AI_Pri_Ass\.envs\zlr\python.exe D:\AI_Pri_Ass\course\eval\e2e_test.py
```

## 5. 窗口分工（详见 docs/窗口分工.md）

| 窗口 | 负责 | 独占目录 |
|---|---|---|
| 主控 | 架构、验收、合并、最终打包 | `PROJECT_STATE.md`、`docs/` |
| A 运行时 | 启动/兜底/浏览器录音/LLM 兜底 | `course/services/*`、`course/start_all.*`、`web/` |
| B 模型 | 模型服务维护（已冻结，不做新训练） | `course/models/`、`course/services/emotion_service/` |
| C 演示 | 悬浮助手 UI / 看板 / 录屏（UI 待后续定） | `assistant/`、`web/static/`、`course/services/dashboard/` |

**规则：** 一个文件一个 owner；改接口先改 `docs/01_接口契约.md`；每个窗口结束必须更新本文件 + git commit。

## 6. 决策记录

- 不做多 Agent：单 Agent + 小模型路由
- ASR：sherpa-onnx SenseVoice，CPU
- TTS：CosyVoice2 本地优先，edge 兜底（网关 11004）
- 模型：4 类情感 + 4 类意图 + 2 类攻击，hybrid4
- 文档/报告：**暂缓**，先把系统跑稳（用户 11/11 指示）


