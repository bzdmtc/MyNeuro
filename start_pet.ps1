param(
    [switch]$Edge,
    [switch]$SafeGpu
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
        Start-Process $edge -ArgumentList "--app=$web/static/pet.html", '--window-size=300,420', '--window-position=900,320'
        Write-Host 'Pet window started with Edge (browser window; drag-through/eye tracking limited).' -ForegroundColor Yellow
    } else {
        Write-Host 'Neither Electron nor Edge is available.' -ForegroundColor Red
    }
}

if ($Edge) { Start-PetFallback; exit 0 }

if (-not (Test-Path $exe)) {
    Write-Host 'Electron missing, falling back to Edge.' -ForegroundColor Yellow
    Start-PetFallback
    exit 0
}

if ($SafeGpu) { $env:PET_SAFE_GPU = '1'; Write-Host 'Safe GPU mode: software rendering.' -ForegroundColor Yellow }

# 关键：清掉可能继承的 ELECTRON_RUN_AS_NODE，否则 Electron 会以 Node 模式启动并立刻退出
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"$launcher`"" -WorkingDirectory $desktop -WindowStyle Hidden
Start-Sleep -Seconds 6

$petOk = $false
try {
    $status = Invoke-RestMethod "$web/api/status" -TimeoutSec 3
    if ($status.pet.status -eq 'ok') { $petOk = $true }
} catch {}

if ($petOk) {
    Write-Host 'Pet window started with Electron (transparent, drag, eye tracking).' -ForegroundColor Green
} else {
    Write-Host 'Electron pet did not come online; falling back to Edge app window.' -ForegroundColor Yellow
    Start-PetFallback
}
Write-Host "Web: $web"
