param(
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$root = 'D:\AI_Pri_Ass'
$py = Join-Path $root '.envs\zlr\python.exe'
$launcher = Join-Path $root 'course\start_all.py'
$pyArgs = @($launcher)
if ($Stop) { $pyArgs += '--stop' }
& $py @pyArgs
