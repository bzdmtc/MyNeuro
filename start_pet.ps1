param(
    [switch]$Electron
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = Join-Path $root 'desktop'
$exe = Join-Path $desktop 'node_modules\electron\dist\electron.exe'
$launcher = Join-Path $desktop 'launch.cmd'
$web = 'http://127.0.0.1:11040'

function Start-PetFallback {
    $edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
    if (-not (Test-Path $edge)) { $edge = 'C:\Program Files\Microsoft\Edge\Application\msedge.exe' }
    if (Test-Path $edge) {
        Start-Process $edge -ArgumentList "--app=$web/static/pet.html", '--window-size=300,420', '--window-position=1180,700'
        Write-Host '已用 Edge 应用窗口启动桌宠（同页面、可对话、可做表情）。' -ForegroundColor Green
    } else {
        Write-Host 'Electron 和 Edge 均不可用。' -ForegroundColor Red
    }
}

# 当前 Windows 会话里 Electron 33/30 都会在创建窗口前崩溃，默认走 Edge 应用窗口；
# 需要尝试原生 Electron 时加 -Electron。
if (-not $Electron) {
    Start-PetFallback
    Write-Host "Web 聊天：$web"
    exit 0
}

if (-not (Test-Path $exe)) {
    Write-Host '缺少 Electron，回退到 Edge 应用窗口。' -ForegroundColor Yellow
    Start-PetFallback
    exit 0
}

Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"$launcher`"" -WorkingDirectory $desktop -WindowStyle Hidden
Start-Sleep -Seconds 5
$petOk = $false
try {
    $status = Invoke-RestMethod "$web/api/status" -TimeoutSec 3
    if ($status.pet.status -eq 'ok') { $petOk = $true }
} catch {}
if (-not $petOk) {
    # Electron 在部分非交互/远程会话里无法创建窗口，用 Edge 应用窗口兜底。
    Start-PetFallback
} else {
    Write-Host '桌宠已启动：拖动移动，右键收起成球，点击小球展开。' -ForegroundColor Green
}
Write-Host "Web 聊天：$web"
