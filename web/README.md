# Web 控制台与 API（11040）

当前 Web 端是**窗口回复助手的控制台**：回复记录、重要消息、人设、反馈和桌面连接。

## 页面

- `/console`：回复台、回复记录、重要消息、语气人设、反馈、桌面连接
- `/important`：高重要度消息回看
- `/admin`：管理员后台（用户/反馈/审计/服务状态）
- `/account`：账号与安全
- `/chat`：旧聊天页（仅保留文字/语音对话演示，无虚拟人）

## 主要 API

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/health` | Web 健康 |
| GET | `/api/health/services` | ASR/TTS/emotion 等 sidecar 状态 |
| POST | `/api/auth/login` | 登录 |
| POST | `/api/assistant/suggest` | 回复模式 / 建议 / 重要度 |
| POST | `/api/assistant/speak` | TTS |
| GET | `/api/persona` | 读取人设 |
| PUT | `/api/persona` | 保存人设 |
| GET | `/api/important-events` | 重要消息 |
| PATCH/DELETE | `/api/important-events/{id}` | 备注、收藏、删除 |

## 启动

```powershell
$ProjectRoot = "C:\AI_Pri_Ass"      # 台式机改成 D:\AI_Pri_Ass
cd $ProjectRoot
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -NoBrowser
# http://127.0.0.1:11040/console
```

## 说明

- Web 前端不再挂载 `/assistant`，也没有 `/pet-settings`；
- 快捷键偏好目前只保存在浏览器 localStorage，用于界面演示；
- 桌面 HUD 的真实热键仍由 `desktop_app/window_assistant.py` 读取默认配置。

