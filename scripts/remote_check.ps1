Write-Host "=== Remote demo readiness ==="
$web = Get-NetTCPConnection -LocalPort 11040 -State Listen -ErrorAction SilentlyContinue
if ($web) { Write-Host "Web 11040: listening on $($web.LocalAddress)" }
else { Write-Host "Web 11040: NOT listening; run launch.ps1 -Minimal" }

$tail = Get-Command tailscale -ErrorAction SilentlyContinue
if ($tail) {
    Write-Host "Tailscale: installed"
    try { Write-Host ("Tailscale IP: " + ((& tailscale ip -4) -join ", ")) } catch { Write-Host "Tailscale IP: unavailable" }
} else {
    Write-Host "Tailscale: not installed"
}

foreach ($name in @("todesk", "sunloginclient", "SunloginClient", "AnyDesk", "parsec")) {
    $p = Get-Command $name -ErrorAction SilentlyContinue
    if ($p) { Write-Host "Remote desktop: $name -> $($p.Source)" }
}
if (Get-Command mstsc.exe -ErrorAction SilentlyContinue) { Write-Host "RDP: mstsc available" }

Write-Host ""
Write-Host "Same-LAN browser URL candidates:"
Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    ForEach-Object { Write-Host "  http://$($_.IPAddress):11040/console" }

Write-Host ""
Write-Host "For mobile-data laptop: use ToDesk/Sunlogin/Parsec, or Tailscale + RDP."
Write-Host "Do not open model ports to the internet."
