param(
    [string]$ProjectRoot = ""
)

$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = '小零 一键启动'

function Find-ProjectRoot {
    param([string]$Hint)
    $candidates = @()
    if ($Hint) { $candidates += $Hint }
    if ($env:XIAOLING_ROOT) { $candidates += $env:XIAOLING_ROOT }
    $candidates += @('C:\AI_Pri_Ass', 'D:\AI_Pri_Ass')
    if ($PSScriptRoot) {
        $candidates += (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
        $candidates += $PSScriptRoot
    }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c 'launch.ps1'))) { return (Resolve-Path $c).Path }
    }
    return $null
}

function Test-Web {
    try {
        $r = Invoke-RestMethod 'http://127.0.0.1:11040/health' -TimeoutSec 2
        return ($r.status -eq 'ok')
    } catch { return $false }
}

Write-Host '============================================' -ForegroundColor DarkGray
Write-Host '  小零 · 一键启动（Minimal）' -ForegroundColor Cyan
Write-Host '  ASR / edge TTS / 情绪 / 回复模型 / Web' -ForegroundColor DarkGray
Write-Host '============================================' -ForegroundColor DarkGray
Write-Host ''

$root = Find-ProjectRoot -Hint $ProjectRoot
if (-not $root) {
    Write-Host '[错误] 没找到项目目录（缺少 launch.ps1）。' -ForegroundColor Red
    Write-Host '       把本脚本放回 <项目根目录>\deploy\，或设置 XIAOLING_ROOT 环境变量。'
    exit 1
}
Write-Host "项目目录：$root"
$launch = Join-Path $root 'launch.ps1'
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $root '.envs\zlr\python.exe' }

if (Test-Web) {
    Write-Host '[跳过] 服务已经在运行。' -ForegroundColor Yellow
} else {
    Write-Host '[1/3] 启动服务（首次约 15-25 秒）...'
    Start-Process -FilePath 'powershell.exe' `
        -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $launch, '-Minimal', '-NoBrowser' `
        -WorkingDirectory $root -WindowStyle Minimized | Out-Null

    Write-Host '[2/3] 等待 Web 就绪（最多 120 秒）...'
    $ok = $false
    for ($i = 0; $i -lt 160; $i++) {
        if (Test-Web) { $ok = $true; break }
        Start-Sleep -Milliseconds 750
    }
    if (-not $ok) {
        Write-Host ''
        Write-Host '[失败] Web 没起来，请看日志：' -ForegroundColor Red
        Write-Host "       $(Join-Path $root 'course\logs\web.err.log')"
        Write-Host "       $(Join-Path $root 'course\logs\launch.err.log')"
        Write-Host ''
        Write-Host '提示：模型是否已合并到项目根目录？.venv 是否已安装依赖？'
        exit 1
    }
}

Write-Host ''
Write-Host '[3/3] 服务状态：'
$allOk = $true
foreach ($p in 11001, 11004, 11020, 11021, 11040) {
    try {
        Invoke-RestMethod "http://127.0.0.1:$p/health" -TimeoutSec 3 | Out-Null
        Write-Host ("  {0}  OK" -f $p) -ForegroundColor Green
    } catch {
        Write-Host ("  {0}  FAIL" -f $p) -ForegroundColor Red
        $allOk = $false
    }
}

Write-Host ''
Write-Host '网页：http://127.0.0.1:11040/console' -ForegroundColor Cyan
Write-Host '  首次使用先注册；管理员 admin / admin123'
Write-Host '  桌面助手：登录后点页面上的「启动小零」，或双击「启动窗口助手.bat」'
Write-Host '  关闭全部：双击桌面的「小零一键关闭.bat」'
Write-Host ''

Start-Process 'http://127.0.0.1:11040/console'
if (-not $allOk) {
    Write-Host '有端口未就绪，请先看对应日志再演示。' -ForegroundColor Yellow
    exit 1
}
exit 0
