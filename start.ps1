# 一键启动：ASR / TTS 网关 / Cosy / emotion / dashboard / web
# 用法：powershell -ExecutionPolicy Bypass -File .\start.ps1
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
& (Join-Path $root 'course\start_all.ps1')
