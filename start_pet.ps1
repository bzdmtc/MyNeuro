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
        Start-Process $edge -ArgumentList "--app=$web/static/pet.html", '--window-size=300,420', '--window-position=900,320'
        Write-Host 'Pet window started with Edge (pet page, chat/expressions available).' -ForegroundColor Green
    } else {
        Write-Host 'Neither Electron nor Edge is available.' -ForegroundColor Red
    }
}

# Electron 33/30 crashes before creating a window in this Windows session.
# Default to the Edge app window; use -Electron to try native Electron.
if (-not $Electron) {
    Start-PetFallback
    Write-Host "Web: $web"
    exit 0
}

if (-not (Test-Path $exe)) {
    Write-Host 'Electron missing, falling back to Edge.' -ForegroundColor Yellow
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
    Start-PetFallback
} else {
    Write-Host 'Pet window started with Electron.' -ForegroundColor Green
}
Write-Host "Web: $web"


