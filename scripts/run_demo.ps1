param(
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

if (-not (Test-Path ".env") -and -not $env:DEEPSEEK_API_KEY) {
    Write-Host ""
    Write-Host "Warning: DeepSeek API key is not set." -ForegroundColor Yellow
    Write-Host "Copy .env.example to .env and fill in DEEPSEEK_API_KEY:" -ForegroundColor Yellow
    Write-Host "  Copy-Item .env.example .env" -ForegroundColor Yellow
    Write-Host ""
}

Write-Host "Site: http://127.0.0.1:$Port  (DeepSeek, model from backend/.env or DEEPSEEK_MODEL)"
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port $Port
Pop-Location
