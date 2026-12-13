@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 小零 一键关闭
echo ============================================
echo   小零 · 关闭全部服务与桌面助手
echo ============================================
echo.

set "ROOT="
if defined XIAOLING_ROOT if exist "%XIAOLING_ROOT%\launch.ps1" set "ROOT=%XIAOLING_ROOT%"
if not defined ROOT if exist "C:\AI_Pri_Ass\launch.ps1" set "ROOT=C:\AI_Pri_Ass"
if not defined ROOT if exist "D:\AI_Pri_Ass\launch.ps1" set "ROOT=D:\AI_Pri_Ass"
if not defined ROOT if exist "%~dp0launch.ps1" set "ROOT=%~dp0"
if not defined ROOT (
  echo [错误] 没找到项目目录（launch.ps1）。
  pause
  exit /b 1
)
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
echo 项目目录：%ROOT%

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\launch.ps1" -Stop
echo.
echo 关闭桌面助手（如果开着）...
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*window_assistant.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo.
echo 检查端口：
for %%P in (11001 11004 11020 11021 11040) do (
  powershell -NoProfile -Command "$c=Get-NetTCPConnection -LocalPort %%P -State Listen -ErrorAction SilentlyContinue; if($c){ Write-Host '  %%P  仍在监听' } else { Write-Host '  %%P  已释放' }"
)
echo.
echo 完成。
ping -n 5 127.0.0.1 >nul
exit /b 0