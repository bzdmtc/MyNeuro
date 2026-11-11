# 小零 Live2D 悬浮助手（可移植部件）

这是一个**自包含**的悬浮球 + Live2D + 文字/语音聊天前端。宿主项目只需要一行 `<script>`，
不会改宿主样式；收起时只留一个可拖动的小球，展开时显示 Live2D 和聊天面板。

## 目录

```
assistant/
├─ embed.js              # 宿主加载器：小球、拖动、展开/收起 iframe
├─ frame.html            # 展开面板（Live2D + 聊天 + 录音）
├─ frame.css
├─ frame.js              # 表情/口型/聊天/语音
├─ assets/
│  ├─ avatar.png         # 小球图标（Hiyori 头像裁剪）
│  ├─ live2d/Hiyori/     # 本地 Cubism 4 模型
│  └─ vendor/            # pixi.js / pixi-live2d-display / Cubism Core
└─ README.md
```

## 接入宿主项目

1. 把整个 `assistant/` 拷到宿主静态目录（例如 `public/assistant/`）。
2. 在宿主页面 `</body>` 前加：

```html
<script
  src="/assistant/embed.js"
  data-api="http://127.0.0.1:11040"
  data-panel-width="420"
  data-panel-height="640"></script>
```

3. 后端实现 `POST /api/chat`、`POST /api/voice_chat`、`GET /health`、静态 `/audio/*`。
   本项目的参考实现是 `web/app.py`；接口契约见 `docs/01_接口契约.md` 6.1。
4. 跨域时后端要允许宿主 origin（`web/app.py` 已对本地开发放开 `*`）。

## 交互

| 操作 | 行为 |
|---|---|
| 拖动小球 | 移动位置，`localStorage` 记忆 |
| 点击小球 | 展开 Live2D + 聊天 |
| 右键模型 / `Esc` / “—” | 收起为小球 |
| 输入文字 + 发送 | 情感/意图 → LLM → TTS |
| 按住说话 | iframe 内录音 → webm → 后端 ASR |
| 上传音频 | 没麦克风时的兜底 |

## 关键点

- **隔离**：展开面板是 iframe，宿主的 CSS/JS 不会污染小零，反之亦然。
- **麦克风**：iframe 必须带 `allow="microphone"`；页面需 HTTPS 或 localhost。
- **可移植**：模型、vendor JS、图标都在 `assets/`，不依赖本项目其他目录。
- **后端可选**：只换 `data-api` 就能接别的实现；接口返回字段见 `frame.js`。
- **球上图标**：`assets/avatar.png`，可直接替换成你的角色头像。

## 本地验证

```powershell
# 本项目：Web 服务会挂载 /assistant
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\start.ps1
# 打开 http://127.0.0.1:11040
```
