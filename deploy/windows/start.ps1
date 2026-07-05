# Foreground run for local/manual deploy on Windows.
# Usage: ./deploy/windows/start.ps1 [-Port 8000]
param(
    [int]$Port = 8000
)

$RepoRoot = Resolve-Path "$PSScriptRoot/../.."
Set-Location $RepoRoot

if (-not (Test-Path "$RepoRoot/.venv")) {
    python -m venv "$RepoRoot/.venv"
}

& "$RepoRoot/.venv/Scripts/python.exe" -m pip install --no-cache-dir -r "$RepoRoot/requirements.txt"

if (Test-Path "$RepoRoot/.env.ps1") {
    . "$RepoRoot/.env.ps1"
}

& "$RepoRoot/.venv/Scripts/python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port $Port
