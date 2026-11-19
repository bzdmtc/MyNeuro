param(
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $root '.envs\zlr\python.exe' }
$launcher = Join-Path $root 'course\start_all.py'
$pyArgs = @($launcher)
if ($Stop) {
    $pyArgs += '--stop'
}
& $py @pyArgs
