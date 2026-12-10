# 组员一键部署：把这份文档直接交给 AI

> 用法：把本文档整段发给组员的 AI（或组员自己照着做）。  
> 目标：在 **Windows 笔记本** 上把 GitHub 项目拉下来，先跑 **Web 预览模式**，不下载 11 GB 大模型。

---

## 给 AI 的角色

```text
你是 Windows 部署助手。请一步一步执行，不要跳步，不要猜路径。
目标机器是普通 Windows 10/11 笔记本，性能一般。
只做“拉代码 + 建 Python 环境 + Web 预览”，不要下载 CosyVoice/Qwen 大模型。
每一步执行后检查退出码；失败就停下来报告，不要继续猜。
```

---

## 项目信息

```text
仓库：https://github.com/bzdmtc/MyNeuro.git
分支：main
默认安装目录：C:\Users\<用户名>\Xiaoling
Web：http://127.0.0.1:11040
```

**注意：GitHub 仓库只有代码，不包含模型文件。**
所以第一次只跑 Web 预览，不要执行完整模型下载。

---

## 0. 检查环境

在 PowerShell 执行：

```powershell
$PSVersionTable.PSVersion
git --version
python --version
```

期望：

```text
PowerShell 5.1 或 7
git 已安装
Python 3.10–3.12（推荐 3.11）
```

### 缺 Python

任选一种：

```powershell
winget install Python.Python.3.11
```

或从：

```text
https://www.python.org/downloads/windows/
```

安装时勾选 **Add Python to PATH**。

### 缺 Git

```powershell
winget install Git.Git
```

或：

```text
https://git-scm.com/download/win
```

### ffmpeg

edge-tts 生成 MP3 后需要 ffmpeg 转 WAV：

```powershell
winget install Gyan.FFmpeg
```

或把 `ffmpeg.exe` 放到项目的 `tools\ffmpeg.exe`。

检查：

```powershell
ffmpeg -version
```

---

## 1. 拉取项目

```powershell
$target = Join-Path $HOME "Xiaoling"
git clone --depth 1 https://github.com/bzdmtc/MyNeuro.git $target
Set-Location $target
```

如果目录已存在：

```powershell
Set-Location $target
git pull --ff-only
```

---

## 2. 一键脚本

项目里已经带了：

```text
deploy\bootstrap.ps1
requirements-laptop.txt
```

执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\bootstrap.ps1 `
  -Target $target
```

它会：

```text
[1] 检查 Git/Python
[2] 创建 .venv
[3] 安装 requirements-laptop.txt
[4] 提示你放 DeepSeek Key
[5] 用 WebOnly 模式启动
```

如果只想先装环境、不启动：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy\bootstrap.ps1 -Target $target -NoStart
```

---

## 3. 配置 DeepSeek Key

没有 Key 时网页能打开，但文字生成会失败/兜底。

```powershell
New-Item -ItemType Directory -Force .secrets | Out-Null
notepad .secrets\deepseek.key
```

把 **DeepSeek API Key** 一行粘进去，保存。

不要把 Key 发到群里，也不要提交 Git。

---

## 4. Web 预览启动

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\launch.ps1 -WebOnly -NoBrowser -NoPet
```

打开：

```text
http://127.0.0.1:11040/register
```

注册一个普通用户，进入 `/console`。  
管理端：

```text
http://127.0.0.1:11040/admin
```

默认管理员：

```text
admin / admin123
```

第一次登录后请在账号页修改密码。

---

## 5. 验证

### 5.1 服务

```powershell
Invoke-RestMethod http://127.0.0.1:11040/health
```

应返回：

```json
{"status":"ok","db":"ok"}
```

### 5.2 页面

```text
/register   200
/login      200
/console    200（登录后）
/admin      200（管理员）
```

### 5.3 语音

```powershell
$body = @{text="你好，我是小零"; sentiment="开心"} | ConvertTo-Json
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:11040/api/assistant/speak `
  -ContentType application/json -Body $body
```

需要先登录拿 Cookie/CSRF；更简单是在网页里点语音测试。

如果返回 `audio_url`，说明 edge TTS 正常。

---

## 6. 这个模式下哪些服务会显示离线

WebOnly 只启动：

```text
Web 11040
edge TTS 11004
emotion 11020（规则兜底）
```

不启动：

```text
ASR 11001
CosyVoice2 11005
本地 Qwen 11435
```

所以网页显示 ASR/Cosy/Qwen 离线是**预期**，不是部署失败。

要完整档，才需要模型包：

```text
ASR 模型（SenseVoice）
RoBERTa4 情绪模型
CosyVoice2（可选）
Qwen（可选）
```

这些不在 GitHub 仓库里，**不要自己编造下载地址**。  
让项目负责人提供 `models.zip` / 模型包，再运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\launch.ps1 -Minimal -NoBrowser -NoPet
```

---

## 7. 常见问题

### PowerShell 禁止运行脚本

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

### `python` 不是内部命令

重新安装 Python，勾选 **Add Python to PATH**，然后重开 PowerShell。

### 端口 11040 被占用

```powershell
Get-NetTCPConnection -LocalPort 11040
```

找到 PID 后：

```powershell
Stop-Process -Id <PID> -Force
```

或先执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Stop
```

### TTS 没有声音

```powershell
ffmpeg -version
```

没有 ffmpeg 就安装，或把 `ffmpeg.exe` 放到 `tools\`。

### 网页 401

先确认是登录过期还是 HUD 会话：

- 浏览器重新登录；
- 桌面 HUD 重新从网页点「启动小零」；
- 不要把 DeepSeek 401 和 HUD 401 混为一谈。

### 文字生成失败

```text
.secrets\deepseek.key 是否存在
Key 是否有效/有余额
Web 是否重启过
```

---

## 8. 组员第一次只需要看到这些

```text
[ ] /register 能打开
[ ] 注册后能进 /console
[ ] /admin 能进，能看到用户/反馈/服务监控
[ ] 网页能生成一条文字回复
[ ] 能听到 edge 女声
[ ] CosyVoice2/本地 Qwen 显示未启用（正常）
```

达到这些，就说明“项目能在笔记本上跑起来”。

---

## 9. 安全

```text
[ ] 改掉 admin/admin123
[ ] 不把 .secrets 提交 Git
[ ] 不把 11040 映射到公网
[ ] 不在公共 Wi-Fi 开“允许局域网访问”
```

---

## 10. 如果 AI 执行失败

把以下信息发回：

```text
PowerShell 版本
Python 版本
执行到第几步
完整报错
目录：$target
```

不要只发“打不开”，也不要让 AI 自行删除项目目录。
