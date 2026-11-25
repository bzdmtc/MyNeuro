$ErrorActionPreference = 'SilentlyContinue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 只结束小零桌宠（按窗口标题匹配），不要 taskkill 所有 electron，避免误杀其他 Electron 应用
$procs = Get-Process electron | Where-Object { $_.MainWindowTitle -like '*小零桌宠*' }
foreach ($p in $procs) { Stop-Process -Id $p.Id -Force }
Start-Sleep -Seconds 2

& (Join-Path $root 'start_pet.ps1') -SafeGpu
