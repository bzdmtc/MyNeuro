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
if ($Stop) {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like '*qq_ws_service*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    $pyArgs += '--stop'
}
& $py @pyArgs

if (-not $Stop -and (Test-Path $qqEnv)) {
    $running = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like '*qq_ws_service*' }
    if (-not $running) {
        $logs = Join-Path $root 'course\logs'
        New-Item -ItemType Directory -Force -Path $logs | Out-Null
        Start-Process $py -ArgumentList (Join-Path $root 'course\services\qq_ws_service\bot.py') `
            -RedirectStandardOutput (Join-Path $logs 'qq_ws.out.log') `
            -RedirectStandardError (Join-Path $logs 'qq_ws.err.log') `
            -WindowStyle Hidden
        Write-Output '[start] qq-ws (WebSocket)'
    } else {
        Write-Output '[skip] qq-ws already running'
    }
}
