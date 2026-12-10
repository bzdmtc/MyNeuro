param(
    [string]$RepoUrl = "https://github.com/bzdmtc/MyNeuro.git",
    [string]$Target = "",
    [string]$Python = "",
    [switch]$WebOnly,
    [switch]$Full,
    [switch]$SkipInstall,
    [switch]$NoStart
)
$ErrorActionPreference = "Stop"
if (-not $Target) { $Target = Join-Path $HOME "Xiaoling" }

function Write-Step($text) { Write-Host "`n== $text ==" -ForegroundColor Cyan }

Write-Step "0. 检查 Git / Python"
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "未找到 git。请先安装 Git for Windows: https://git-scm.com/download/win"
}
$pyExe = $null
$pyPrefix = @()
$candidates = @()
if ($Python) { $candidates += @($Python) }
$candidates += @("python", "py -3.11", "py -3")
foreach ($candidate in $candidates) {
    try {
        if ($candidate -eq $Python -and $Python) {
            $exe = $Python
            $prefix = @()
        } else {
            $parts = $candidate.Split(" ")
            $exe = $parts[0]
            $prefix = @($parts | Select-Object -Skip 1)
        }
        $out = & $exe @prefix -c "import sys; print(str(sys.version_info[0])+'.'+str(sys.version_info[1]))" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out -match "^3\.(10|11|12)$") {
            $pyExe = $exe
            $pyPrefix = $prefix
            break
        }
    } catch { }
}
if (-not $pyExe) { throw "未找到 Python 3.10+。请安装 Python 3.11 x64，并勾选 Add Python to PATH；或加 -Python <python.exe 路径>。" }
Write-Host "Python: $pyExe $($pyPrefix -join ' ')"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and -not (Test-Path "tools\ffmpeg.exe")) {
    Write-Host "[warn] 未找到 ffmpeg；edge TTS 把 MP3 转 WAV 需要它。" -ForegroundColor Yellow
    Write-Host "       请先执行: winget install Gyan.FFmpeg   （或把 ffmpeg.exe 放到 tools\）"
    Write-Host "       Web 页面仍可启动，但语音会失败；装好后重启。"
}

Write-Step "1. 拉取项目"
if (Test-Path (Join-Path $Target ".git")) {
    Write-Host "目录已存在，执行 git pull --ff-only: $Target"
    git -C $Target pull --ff-only
} else {
    if (Test-Path $Target) { throw "目标目录已存在但不是 Git 仓库：$Target；请换一个 -Target。" }
    git clone --depth 1 $RepoUrl $Target
}
if (-not (Test-Path (Join-Path $Target "launch.ps1"))) { throw "克隆后仍找不到 launch.ps1；仓库地址或分支不对。" }
Set-Location $Target

if ($SkipInstall) {
    Write-Host "SkipInstall 已指定，只完成克隆/更新。"
    exit 0
}

Write-Step "2. 创建 .venv 并安装依赖（第一次约 3–10 分钟）"
$vpy = Join-Path $Target ".venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) {
    & $pyExe @pyPrefix -m venv ".venv"
}
if (-not (Test-Path $vpy)) { throw "创建 .venv 失败。" }
& $vpy -m pip install --upgrade pip
& $vpy -m pip install -r (Join-Path $Target "requirements-laptop.txt")

Write-Step "3. API Key 与启动"
$secrets = Join-Path $Target ".secrets"
New-Item -ItemType Directory -Force -Path $secrets | Out-Null
$key = Join-Path $secrets "deepseek.key"
if (-not (Test-Path $key)) {
    Write-Host "[action] 请把 DeepSeek Key 写入：$key" -ForegroundColor Yellow
    Write-Host "         没有 Key 时网页能打开，但文字生成会走失败/兜底。"
}

if ($NoStart) {
    Write-Host "NoStart 已指定；依赖安装完成。"
    exit 0
}

Write-Step "4. 启动（笔记本预览 = WebOnly）"
$launchArgs = @("-NoBrowser", "-NoPet")
if ($Full) { $launchArgs += "-Minimal" } else { $launchArgs += "-WebOnly" }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Target "launch.ps1") @launchArgs

Write-Step "完成"
Write-Host "打开：http://127.0.0.1:11040/register"
Write-Host "管理端：http://127.0.0.1:11040/admin （admin/admin123，首次请改密）"
Write-Host "停止：powershell -ExecutionPolicy Bypass -File D:\...\Xiaoling\launch.ps1 -Stop"
Write-Host ""
Write-Host "说明：GitHub 仓库不包含 ASR/Cosy/Qwen 大模型。WebOnly 不需要它们；"
Write-Host "要完整语音/情绪，请让项目负责人提供 models 包，再运行 launch.ps1 -Minimal。"
