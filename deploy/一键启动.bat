@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 小零 一键启动
echo ============================================
echo   小零 · 一键启动（Minimal：ASR / TTS / 情绪 / 回复模型 / Web）
echo ============================================
echo.

rem ---- 找项目根目录（不写死盘符，按顺序探测）----
set "ROOT="
if defined XIAOLING_ROOT if exist "%XIAOLING_ROOT%\launch.ps1" set "ROOT=%XIAOLING_ROOT%"
if not defined ROOT if exist "C:\AI_Pri_Ass\launch.ps1" set "ROOT=C:\AI_Pri_Ass"
if not defined ROOT if exist "D:\AI_Pri_Ass\launch.ps1" set "ROOT=D:\AI_Pri_Ass"
if not defined ROOT if exist "%~dp0launch.ps1" set "ROOT=%~dp0"
if not defined ROOT (
  echo [错误] 没找到项目目录。
  echo        请把本脚本放到项目根目录，或设置环境变量 XIAOLING_ROOT 指向它。
  echo        预期文件：<项目根目录>\launch.ps1
  echo.
  pause
  exit /b 1
)
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
echo 项目目录：%ROOT%

rem ---- 1. 已经在跑就直接开网页 ----
powershell -NoProfile -Command "try{ $r=Invoke-RestMethod 'http://127.0.0.1:11040/health' -TimeoutSec 2; if($r.status -eq 'ok'){ exit 0 } }catch{}; exit 1" >nul 2>&1
if not errorlevel 1 goto :alive

rem ---- 2. 启动服务 ----
echo [1/3] 启动服务（首次约 15-25 秒）...
start "" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\launch.ps1" -Minimal -NoBrowser

echo [2/3] 等待 Web 就绪（最多 120 秒）...
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 160;$i++){ try{ $r=Invoke-RestMethod 'http://127.0.0.1:11040/health' -TimeoutSec 2; if($r.status -eq 'ok'){ $ok=$true; break } }catch{}; Start-Sleep -Milliseconds 750 }; if($ok){ exit 0 } else { exit 1 }"
if errorlevel 1 (
  echo.
  echo [失败] Web 没起来。日志：
  echo        %ROOT%\course\logs\web.err.log
  echo        %ROOT%\course\logs\launch.err.log
  echo.
  pause
  exit /b 1
)

:alive
echo.
echo [3/3] 服务状态：
for %%P in (11001 11004 11020 11021 11040) do (
  powershell -NoProfile -Command "try{ Invoke-RestMethod 'http://127.0.0.1:%%P/health' -TimeoutSec 3 | Out-Null; Write-Host '  %%P  OK' }catch{ Write-Host '  %%P  FAIL' }"
)
echo.
echo 打开网页：http://127.0.0.1:11040/console
echo 首次使用先注册；管理员 admin / admin123
echo 桌面助手：登录后点页面上的「启动小零」，或双击「启动窗口助手.bat」
echo 关闭全部服务：双击桌面的「小零一键关闭.bat」
echo.
start "" "http://127.0.0.1:11040/console"
ping -n 7 127.0.0.1 >nul
exit /b 0