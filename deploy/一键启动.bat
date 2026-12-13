@echo off
chcp 65001 >nul
setlocal EnableExtensions
title 小零 一键启动
set "ROOT="
if defined XIAOLING_ROOT if exist "%XIAOLING_ROOT%\launch.ps1" set "ROOT=%XIAOLING_ROOT%"
if not defined ROOT if exist "C:\AI_Pri_Ass\launch.ps1" set "ROOT=C:\AI_Pri_Ass"
if not defined ROOT if exist "D:\AI_Pri_Ass\launch.ps1" set "ROOT=D:\AI_Pri_Ass"
if not defined ROOT if exist "%~dp0launch.ps1" set "ROOT=%~dp0"
if not defined ROOT if exist "%~dp0..\launch.ps1" set "ROOT=%~dp0.."
if not defined ROOT (
  echo [错误] 没找到项目目录（launch.ps1）。
  echo        可以把本文件放到项目根目录，或设置环境变量 XIAOLING_ROOT 指向它。
  pause
  exit /b 1
)
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\deploy\一键启动.ps1" -ProjectRoot "%ROOT%"
if errorlevel 1 pause
exit /b 0