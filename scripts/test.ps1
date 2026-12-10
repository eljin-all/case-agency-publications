$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location "$root\backend"
Write-Host "=== backend tests ==="
.\.venv\Scripts\python.exe -m pytest -q
Pop-Location

Push-Location "$root\frontend"
Write-Host "=== frontend build ==="
npm run build
Pop-Location

Write-Host "Done: tests and build passed."
