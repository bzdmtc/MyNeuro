param([int]$Port = 11040)
$ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object -ExpandProperty IPAddress
Write-Host "Local Web port: $Port"
foreach ($ip in $ips) {
    $url = "http://$ip`:$Port/console"
    try {
        $ok = (Invoke-WebRequest "http://$ip`:$Port/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200
    } catch { $ok = $false }
    Write-Host ("{0}  {1}  {2}" -f $url, $(if ($ok) { "OK" } else { "UNREACHABLE" }), $ip)
}
Write-Host ""
Write-Host "Allow LAN Web only (run elevated PowerShell if needed):"
Write-Host "New-NetFirewallRule -DisplayName 'Xiaoling Web $Port' -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow -Profile Private"
Write-Host ""
Write-Host "Do NOT expose 11001/11004/11005/11020/11435 to the LAN."
