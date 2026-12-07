@echo off
chcp 65001 >nul
cd /d D:\AI_Pri_Ass
echo 请先确保 Web/模型服务已启动：launch.ps1 -NoBrowser -NoPet
echo 选择窗口源后，点“开始跟随”；窗口可被覆盖但不要最小化。
".\.envs\zlr\python.exe" "desktop_app\window_assistant.py"
if errorlevel 1 pause
