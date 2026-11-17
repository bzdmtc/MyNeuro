# 小零桌宠（assistant 资源 + desktop 启动器）

`assistant/` 现在只提供 Live2D 模型、vendor JS 和头像，供**桌面桌宠**使用：

- 桌宠入口：`desktop/`（Electron），启动脚本 `start_pet.ps1` / `desktop/launch.cmd`
- 网页聊天：`web/static/`（11040），不再内嵌角色
- 详细说明：[`docs/桌宠与聊天界面.md`](../docs/桌宠与聊天界面.md)

旧的 `embed.js`（网页内嵌悬浮球 + 聊天面板）保留但已不接入首页，仅作兼容参考。
