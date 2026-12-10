param(
    [switch]$NoBrowser,
    [switch]$NoPet,
    [switch]$Minimal,
    [switch]$WebOnly,
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $root '.envs\zlr\python.exe' }
$startAll = Join-Path $root 'course\start_all.py'
$desktop = Join-Path $root 'desktop'
$electron = Join-Path $desktop 'node_modules\electron\dist\electron.exe'
$petLauncher = Join-Path $desktop 'launch.cmd'

function Test-Url([string]$url, [int]$timeout = 2) {
    try {
        $r = Invoke-WebRequest $url -UseBasicParsing -TimeoutSec $timeout
        return $r.StatusCode -eq 200
    } catch { return $false }
}

if ($Stop) {
    Write-Host "停止小零…" -ForegroundColor Yellow
    if (Test-Path $startAll) { & $py $startAll --stop }
    Get-Process electron -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Write-Host "已停止服务与桌宠。" -ForegroundColor Green
    exit 0
}

if (-not (Test-Path $py)) {
    Write-Host "找不到 Python 环境（.venv 或 .envs\zlr），请先按文档安装。" -ForegroundColor Red
    exit 1
}

Write-Host "[1/4] 启动服务（ASR / TTS / emotion / web，跳过 dashboard）…" -ForegroundColor Cyan
$startArgs = @($startAll, '--no-dashboard')
if ($Minimal) { $startArgs += '--minimal'; $env:ZLR_MINIMAL = '1' }
if ($WebOnly) { $startArgs += '--web-only'; $env:ZLR_MINIMAL = '1' }
& $py @startArgs

Write-Host "[2/4] 等待 Web 就绪…" -ForegroundColor Cyan
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    if (Test-Url 'http://127.0.0.1:11040/health') { $ok = $true; break }
    Start-Sleep -Seconds 1
}
if (-not $ok) {
    Write-Host "Web 未能在 30 秒内就绪，请查看 course\logs\web.err.log" -ForegroundColor Red
    exit 1
}

Write-Host "[3/4] 启动桌宠（SafeGpu）…" -ForegroundColor Cyan
if (-not $NoPet) {
    $startPet = Join-Path $root 'start_pet.ps1'
    if (Test-Path $startPet) {
        Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$startPet`"", '-SafeGpu' -WindowStyle Hidden
        Write-Host '桌宠已用 SafeGpu 模式启动（当前 N 卡兼容模式）。' -ForegroundColor Green
    } else {
        Write-Host '缺少 start_pet.ps1，跳过桌宠。' -ForegroundColor Yellow
    }
}

Write-Host "[4/4] 地址" -ForegroundColor Cyan
$lan = ''
try {
    # 取默认路由所在网卡的 IPv4，避免拿到 VPN/虚拟网卡地址
    $route = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    if ($route) {
        $lan = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceIndex $route.ifIndex -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -notlike '169.254.*' } |
            Select-Object -First 1 -ExpandProperty IPAddress)
    }
    if (-not $lan) {
        $lan = (Get-NetIPAddress -AddressFamily IPv4 |
            Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
            Select-Object -First 1 -ExpandProperty IPAddress)
    }
} catch { }
Write-Host "  Web 聊天      http://127.0.0.1:11040"
if (-not $NoBrowser) {
    try { Start-Process 'msedge.exe' 'http://127.0.0.1:11040' } catch {
        try { Start-Process 'http://127.0.0.1:11040' } catch { }
    }
}

Write-Host "完成。停止：powershell -ExecutionPolicy Bypass -File .\launch.ps1 -Stop" -ForegroundColor Green
