@echo off
cd /d "%~dp0"

echo [0/3] 检查运行环境与模型…
".\.envs\zlr\python.exe" "scripts\doctor.py"
if errorlevel 1 (
  echo.
  echo 环境检查未通过，请按提示补齐模型/依赖。按任意键退出。
  pause
  exit /b 1
)

echo [1/3] 启动服务…
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1" -NoBrowser
if errorlevel 1 (
  echo Service startup failed. Check course\logs\web.err.log
  pause
  exit /b 1
)

echo.
echo Web: http://127.0.0.1:11040
pause
