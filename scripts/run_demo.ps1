param(
    [ValidateSet("pipeline", "qwen")]
    [string]$MlMode = "pipeline",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location "$root\frontend"
if (-not (Test-Path "node_modules")) { npm install }
npm run build
Pop-Location

Push-Location "$root\backend"
if (-not (Test-Path ".venv")) {
    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}

$env:ML_MODE = $MlMode
Write-Host "Сайт: http://127.0.0.1:$Port  (ML_MODE=$MlMode)"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port $Port
Pop-Location
