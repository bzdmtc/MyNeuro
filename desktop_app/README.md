# 桌面窗口回复助手（PoC）

主链路：

```text
选择窗口源 → WGC 跟随捕获（被覆盖可以，最小化不行）
→ 帧差异 + OCR → 只处理新文字
→ POST /api/assistant/suggest → 3 条回复
→ 默认复制第 1 条 + 语音播报
→ Ctrl+Alt+1/2/3 选择复制；Ctrl+Alt+Space 重播；Ctrl+Alt+S 发送（默认关）
```

## 启动前提

1. 先启动 Web/模型服务：

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\launch.ps1 -NoBrowser -NoPet
```

2. 打开一个聊天窗口（微信/QQ/测试窗口均可），**最大化但不要最小化**。
3. 启动助手：

```powershell
D:\AI_Pri_Ass\.envs\zlr\python.exe D:\AI_Pri_Ass\desktop_app\window_assistant.py
```

或在项目根目录运行 `启动窗口助手.bat`。

4. 在“窗口源”里选择目标窗口 → 开始跟随。
5. 把聊天窗口切到后台，用其他窗口覆盖它；WGC 仍会捕获。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `ZLR_WEB` | `http://127.0.0.1:11040` | Web 服务 |
| `ZLR_USER` / `ZLR_PASSWORD` | `admin` / `admin123` | 登录 |
| `ZLR_SOURCE_TITLE` | 空 | 自动匹配窗口标题，便于测试 |
| `ZLR_AUTO_START` | `0` | 登录后自动开始跟随 |
| `ZLR_AUTO_COPY` | `1` | 生成后自动复制第 1 条 |
| `ZLR_AUTO_SEND` | `0` | 允许 `Ctrl+Alt+S` 粘贴+发送 |
| `ZLR_CAPTURE_INTERVAL` | `2.0` | 捕获周期（秒） |
| `ZLR_DIFF_THRESHOLD` | `2.0` | 帧差异阈值 |

## 文件

- `window_assistant.py`：HUD、窗口源、OCR 节流、快捷键、复制/发送；
- `wgc_capture.py`：Windows Graphics Capture 包装；
- `web/app.py`：`/api/assistant/suggest`、`/api/assistant/speak`；
- `web/window_capture.py`：窗口枚举/兜底抓取；
- `web/ocr_engine.py`：RapidOCR 共用引擎。

## 数据闭环

- HUD 的「保存样本」把当前聊天文本追加到 `course/data/window_samples.csv`（label 留空）；
- 用 `scripts/label_emotion_gui.py` 标注 4 类情绪；
- `course/train/train_textcnn.py` 是可跑通的训练 pipeline smoke（40 条 seed 不代表最终效果）；
- 生产模型仍是 `roberta4_affect.onnx`（20k 银标训练），见 `docs/04_实验记录.md`。

## 必须掌握的基础

- **WGC**：Windows Graphics Capture，按 HWND 抓窗口；被覆盖可抓，最小化不行。
- **帧差异**：先比较画面，变化才 OCR，避免每帧都跑模型。
- **OCR**：截图 → 文字；本项目用 RapidOCR。
- **LLM**：把新文字发给 DeepSeek，返回 3 条候选回复。
- **TTS**：edge-tts / CosyVoice 把摘要念出来；语音是旁路，不阻塞复制。
- **剪贴板 + 热键**：不是坐标点击；`Ctrl+V` / `Enter` 发送。

## 已知限制

- 还没有做聊天 ROI 自动裁剪，当前 OCR 整个窗口；
- 还没有做“对方/自己”气泡方向识别，可能把自己发的话也算新文字；
- 微信若只有一个主窗口，必须保证不切换会话；
- 游戏独占全屏可能看不到 HUD，建议无边框窗口化；
- 发送要求输入框有焦点，默认只复制。
