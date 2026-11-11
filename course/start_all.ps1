param(
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$root = 'D:\AI_Pri_Ass'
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
$py = Join-Path $root '.envs\zlr\python.exe'
$launcher = Join-Path $root 'course\start_all.py'
$pyArgs = @($launcher)
if ($Stop) { $pyArgs += '--stop' }
& $py @pyArgs
