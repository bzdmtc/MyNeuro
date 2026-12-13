# 桌面窗口回复助手（PoC）

主链路：

```text
选择窗口源 → WGC 跟随捕获（被覆盖可以，最小化不行）
→ 帧差异 + OCR → 左右气泡分栏（只把对方一侧当上下文）
→ 日常 chat：POST /api/assistant/suggest → 1 条回复
→ 默认复制 + 语音播报（对方说… / 建议回复… / 按快捷键确认）
→ Ctrl+Alt+Enter 确认发送；Ctrl+Alt+Space 重播
```

## 两条流程

日常对话：

```text
chat → 生成 1 条短回复 → 复制 → 语音 → 用户确认发送
```

需要用户决定 / 特殊事件（如“明天出来吃饭吗”“我生病了”“帮我转两百”）：

```text
decision / special → 不生成、不复制、不自动发送
→ HUD 显示提示 + 语音播报
→ 用户自己处理
```

规则兜底在 `web/event_detector.py`；LLM 返回 `mode=chat|decision|special`，冲突时安全规则优先。

## 左右气泡识别

`web/chat_parser.py` 会综合：

- OCR 框横坐标；
- 自己气泡的绿色 / 浅蓝色背景；
- 最近一条自己的消息作为截断点；
- 只把最后一条自己消息之后的**对方消息**作为 pending；
- 低置信度 OCR 丢弃；
- 自己的消息不进入 LLM 上下文。

这不是 100%：换肤、群聊、引用消息、图片消息仍可能误判，需要样本和更强 OCR。

每次检测到新消息都会写一份本地追踪：

```text
course/logs/desktop-ocr.log
```

里面记录 `other / self / pending / unknown / new`。如果界面再次出现乱码式内容，先看这里：
- `other` 是“对方”文本；
- `self` 是“自己”文本；
- `pending` 是真正发给模型的上下文；
- 如果工具栏图标被 OCR 成 `□~ / Q`，它不应该出现在 `pending` 里。

连续消息按一个“话轮”处理：从最近一条自己的消息之后，到当前为止的对方消息全部合并；不会逐句生成，也不会把自己之前的话带进去。

### 等待用户动作时

生成一次建议后，桌面端进入 `awaiting_user`：

- 同样的建议不会每隔 2 秒重复复制/播报；
- 对方**又发来新消息**时，会把它并入当前待回复话轮，更新一次建议；
- OCR 只改变标点/噪声时，不会重复调用 LLM；
- 检测到你自己的新回复，或你按下发送/确认后，才解除等待；
- 解除等待后，对方的新消息进入下一轮。

即：

```text
同一条消息 + 用户没动作 → 不重复
对方真的又发一句       → 更新建议
用户已回复 / 已发送    → 进入下一轮
```

### 可疑 OCR 的校验

- 低置信度、工具栏图标、`安 Q` 这类“中文夹单字母”的残缺文本会被标记为可疑；
- 可疑时先做一次 2x 放大 OCR 重试；
- 仍然可疑则暂停生成，提示框选聊天区/重试，而不是编一个回复。

## 语音播报格式

```text
（对方称呼）说：（识别到的新消息）。
建议回复：（AI 生成的一条回复）。
确认回复，按下快捷键。
```

decision/special 时会改成：

```text
（对方称呼）说：（识别到的消息）。
这件事需要你自己决定，我先不替你回复。
```


## 登录

桌面端**不再单独登录**。

推荐流程：

```text
1. 浏览器登录 Web
2. Web 里点击「启动小零」
3. 桌面窗口直接进入，无需再输入账号密码
```

如果直接双击桌面端启动，会显示：

```text
请先登录
[打开网页登录]
```

打开网页登录后，Web 会通过一次性 handoff token 把登录状态交给桌面端；直接点击启动也可以。

开发自动化测试仍可临时设置 `ZLR_AUTO_LOGIN=1`（不要把密码写进代码/仓库）。

1. 先启动 Web/模型服务（在**项目根目录**执行，例如 `C:\AI_Pri_Ass` 或 `D:\AI_Pri_Ass`）：

```powershell
$ProjectRoot = "C:\AI_Pri_Ass"      # 台式机上改成 D:\AI_Pri_Ass
cd $ProjectRoot
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser
```

2. 打开一个聊天窗口（微信/QQ/测试窗口均可），**最大化但不要最小化**。
   - 本机微信路径：`D:\DailyUtils\Weixin\Weixin.exe`（4.2.0.53）；
   - 本机 QQNT 路径：`C:\Program Files\Tencent\QQNT\QQ.exe`；
   - 两个应用共用同一套“窗口源 + ROI + OCR + 快捷键”逻辑，不需要为 QQ 单独写一套；
   - 先进入目标单聊/群聊，并尽量保持不切换。
3. 启动助手：

```powershell
# 在项目根目录下（.venv 不存在时自动回退到 .envs\zlr）
.\.venv\Scripts\python.exe desktop_app\window_assistant.py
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
| `ZLR_AUTO_START` | `0` | 预留；当前默认仍由用户点“开始跟随” |
| `ZLR_AUTO_COPY` | `1` | 生成后自动复制回复 |
| `ZLR_CONFIRM_SEND` | `1` | 允许 `Ctrl+Alt+Enter` 确认发送 |
| `ZLR_CONFIRM_HOTKEY` | `Ctrl+Alt+Enter` | 语音提示里的确认键 |
| `ZLR_AUTO_LOGIN` | `0` | 开发时自动登录（生产不要开） |
| `ZLR_HANDOFF_TOKEN` | 空 | Web 启动桌面端时注入的一次性 token，通常不用手填 |
| `ZLR_CONTACT_NAME` | `对方` | 语音里的对方称呼，可在 HUD 修改 |
| `ZLR_TTS_VOICE` | `zh-CN-YunxiNeural` | edge-tts 音色，如 `zh-CN-YunyangNeural` |
| `ZLR_CAPTURE_INTERVAL` | `2.0` | 捕获周期（秒） |
| `ZLR_DIFF_THRESHOLD` | `2.0` | 帧差异阈值 |
| `ZLR_ROI` | 空 | 测试用，格式 `x1,y1,x2,y2`（0–1） |
| `ZLR_OCR_ENGINE` | `rapid` | `rapid` 或 `paddle`（需安装 paddleocr/paddlepaddle） |

## 文件

- `window_assistant.py`：HUD、窗口源、OCR 节流、快捷键、复制/发送；
- `wgc_capture.py`：Windows Graphics Capture 包装；
- `web/app.py`：`/api/assistant/suggest`、`/api/assistant/speak`；
- `web/window_capture.py`：窗口枚举/兜底抓取；
- `web/ocr_engine.py`：RapidOCR 共用引擎；
- `web/chat_parser.py`：按 OCR 框左右分栏，只把左侧（对方）当新消息；右侧（自己）忽略；日期分隔线以上不参与当前消息。

## 数据闭环

- HUD 的「保存样本」把当前聊天文本追加到 `course/data/window_samples.csv`（label 留空）；
- 用 `scripts/label_reply_mode_gui.py` 标注 chat / decision / special；
- 训练与部署见 `course/train/train_reply_mode_nn.py` 和 `course/services/reply_mode_service/`；
- 回复模式指标见 `docs/神经网络流程_训练调参部署.md`。

## 必须掌握的基础

- **WGC**：Windows Graphics Capture，按 HWND 抓窗口；被覆盖可抓，最小化不行。
- **帧差异**：先比较画面，变化才 OCR，避免每帧都跑模型。
- **OCR**：截图 → 文字；本项目用 RapidOCR。
- **LLM**：把新文字发给 DeepSeek，返回 1 条可编辑建议。
- **TTS**：edge-tts / CosyVoice 把摘要念出来；语音是旁路，不阻塞复制。
- **剪贴板 + 热键**：不是坐标点击；`Ctrl+V` / `Enter` 发送。

## 已知限制

- 还没有做聊天 ROI 自动裁剪，当前 OCR 整个窗口；建议手动“框选聊天区”；
- 左右气泡识别已做，但换肤/群聊/引用消息/图片消息仍可能误判；
- 微信若只有一个主窗口，必须保证不切换会话；
- 游戏独占全屏可能看不到 HUD，建议无边框窗口化；
- 发送要求输入框有焦点，默认只复制；
- 默认 OCR 是 RapidOCR；可在安装 PaddleOCR 后设置 `ZLR_OCR_ENGINE=paddle` 使用更强的中文识别，但包体和显存占用更大。

