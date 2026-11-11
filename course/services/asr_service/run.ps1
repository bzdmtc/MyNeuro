$ErrorActionPreference = 'Stop'
$py = 'D:\AI_Pri_Ass\.envs\asr\Scripts\python.exe'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
& $py -m uvicorn app:app --host 127.0.0.1 --port 11001 --app-dir $here
