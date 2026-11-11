# Web 宿主页（11040）

`web/` 只做两件事：

1. 提供 `assistant/` 悬浮助手需要的 API：
   - `POST /api/chat`（JSON 文本）
   - `POST /api/voice_chat`（multipart webm/wav）
   - `GET /health`
   - `/audio/*` TTS 结果
2. 提供一个宿主示例页（`static/index.html`），演示“页面右下角小球 → 展开 Live2D”。

## 启动

```powershell
powershell -ExecutionPolicy Bypass -File D:\AI_Pri_Ass\start.ps1
# http://127.0.0.1:11040
```

悬浮助手本体在根目录 `assistant/`，接入其他项目见 `assistant/README.md`。

## 说明

- `assistant/` 通过 `/assistant` 静态挂载，展开面板是 iframe，宿主 CSS/JS 互不影响。
- 跨域复用已开 CORS（本地开发 `*`），生产请收紧。
- 原来的整页聊天 UI 已删除；现在只有宿主页 + 悬浮球。
