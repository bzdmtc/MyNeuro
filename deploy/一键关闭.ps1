param(
    [string]$ProjectRoot = ""
)

$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = '小零 一键关闭'

Write-Host '============================================' -ForegroundColor DarkGray
Write-Host '  小零 · 关闭全部服务与桌面助手' -ForegroundColor Cyan
Write-Host '============================================' -ForegroundColor DarkGray
Write-Host ''

$root = $null
$candidates = @()
if ($ProjectRoot) { $candidates += $ProjectRoot }
if ($env:XIAOLING_ROOT) { $candidates += $env:XIAOLING_ROOT }
$candidates += @('C:\AI_Pri_Ass', 'D:\AI_Pri_Ass')
if ($PSScriptRoot) {
    $candidates += (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
    $candidates += $PSScriptRoot
}
foreach ($c in $candidates) {
    if ($c -and (Test-Path (Join-Path $c 'launch.ps1'))) { $root = (Resolve-Path $c).Path; break }
}
if (-not $root) {
    Write-Host '[错误] 没找到项目目录（缺少 launch.ps1）。' -ForegroundColor Red
    exit 1
}
Write-Host "项目目录：$root"

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'launch.ps1') -Stop

Write-Host ''
Write-Host '关闭桌面助手...'
$killed = 0
Get-CimInstance Win32_Process |
    Where-Object {
        ($_.Name -eq 'python.exe' -or $_.Name -eq 'pythonw.exe') -and
        $_.CommandLine -like '*window_assistant.py*'
    } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        $killed++
    }
Write-Host ("  已结束 {0} 个桌面助手进程" -f $killed)

Write-Host ''
Write-Host '端口检查：'
foreach ($p in 11001, 11004, 11020, 11021, 11040) {
    $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($c) { Write-Host ("  {0}  仍在监听" -f $p) -ForegroundColor Yellow }
    else { Write-Host ("  {0}  已释放" -f $p) -ForegroundColor Green }
}
Write-Host ''
Write-Host '完成。' -ForegroundColor Green
exit 0
