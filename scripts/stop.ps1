param(
    [int]$Port = 8000
)

$conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $conns) {
    Write-Host "No server listening on port $Port."
    exit 0
}

foreach ($conn in $conns) {
    Stop-Process -Id $conn.OwningProcess -Force
    Write-Host "Stopped process $($conn.OwningProcess) on port $Port."
}
