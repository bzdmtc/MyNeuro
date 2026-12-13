$ErrorActionPreference = 'Stop'
# Portable: use the repo-local .venv, fall back to the legacy per-service env.
$root = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $root '.envs\asr\Scripts\python.exe' }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
& $py -m uvicorn app:app --host 127.0.0.1 --port 11001 --app-dir $here
