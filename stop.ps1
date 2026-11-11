# 一键停止所有 sidecar
# 用法：powershell -ExecutionPolicy Bypass -File .\stop.ps1
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
& (Join-Path $root 'course\start_all.ps1') -Stop
