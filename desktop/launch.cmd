@echo off
rem clear inherited ELECTRON_RUN_AS_NODE (otherwise Electron runs as Node)
set ELECTRON_RUN_AS_NODE=
start "" "%~dp0node_modules\electron\dist\electron.exe" "%~dp0."
