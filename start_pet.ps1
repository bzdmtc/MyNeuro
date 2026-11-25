param(
    [switch]$SafeGpu
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = Join-Path $root 'desktop'
$exe = Join-Path $desktop 'node_modules\electron\dist\electron.exe'
$launcher = Join-Path $desktop 'launch.cmd'
$web = 'http://127.0.0.1:11040'

if (-not (Test-Path $exe)) {
    Write-Host 'Electron is not installed. Run npm install in desktop first.' -ForegroundColor Red
    exit 1
}

if ($SafeGpu) {
    $env:PET_SAFE_GPU = '1'
    Write-Host 'Safe GPU mode: software rendering.' -ForegroundColor Yellow
}

# Clear inherited ELECTRON_RUN_AS_NODE, otherwise Electron starts in Node mode and exits.
Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue
Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', "`"$launcher`"" -WorkingDirectory $desktop -WindowStyle Hidden

# Electron cold start + Live2D can take 8-15 seconds.
$petOk = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    try {
        $status = Invoke-RestMethod "$web/api/status" -TimeoutSec 2
        if ($status.pet.status -eq 'ok') {
            $petOk = $true
            break
        }
    } catch {}
}

if ($petOk) {
    Write-Host 'Pet window started with Electron (transparent, drag, eye tracking).' -ForegroundColor Green
} else {
    Write-Host 'Electron pet did not come online.' -ForegroundColor Red
    Write-Host 'Try Safe GPU mode: powershell -ExecutionPolicy Bypass -File .\start_pet.ps1 -SafeGpu' -ForegroundColor Yellow
    exit 1
}
Write-Host "Web: $web"
