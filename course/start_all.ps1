param(
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$qqEnv = Join-Path $root '.secrets\qq.env'
if (Test-Path $qqEnv) {
    Get-Content $qqEnv -Encoding UTF8 | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith('#')) {
            $kv = $line -split '=', 2
            if ($kv.Count -eq 2) { Set-Item -Path ("Env:" + $kv[0].Trim()) -Value $kv[1].Trim() }
        }
    }
}
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = Join-Path $root '.envs\zlr\python.exe' }
$launcher = Join-Path $root 'course\start_all.py'
$pyArgs = @($launcher)
if ($Stop) {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like '*qq_ws_service*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    $pyArgs += '--stop'
}
& $py @pyArgs
