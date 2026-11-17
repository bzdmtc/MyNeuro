$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktop = Join-Path $root 'desktop'
$exe = Join-Path $desktop 'node_modules\electron\dist\electron.exe'
$launcher = Join-Path $desktop 'launch.cmd'

if (-not (Test-Path $exe)) {
    Write-Host "缺少 Electron，请先执行： cd desktop; npm install" -ForegroundColor Yellow
    exit 1
}

Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "`"$launcher`"" -WorkingDirectory $desktop -WindowStyle Hidden
Write-Host "桌宠已启动：拖动移动，右键收起成球，点击小球展开。" -ForegroundColor Green
Write-Host "Web 聊天：http://127.0.0.1:11040"
