# Installs the dashboard as a Windows service using NSSM (https://nssm.cc/).
# Download nssm.exe and put it on PATH (or pass -NssmPath) before running.
# Usage (as Administrator): ./deploy/windows/install-service.ps1 -NssmPath C:\tools\nssm.exe
param(
    [string]$NssmPath = "nssm",
    [string]$ServiceName = "DashboardSystem",
    [int]$Port = 8000
)

$RepoRoot = (Resolve-Path "$PSScriptRoot/../..").Path

if (-not (Get-Command $NssmPath -ErrorAction SilentlyContinue)) {
    Write-Error "nssm not found at '$NssmPath'. Download from https://nssm.cc/ and pass -NssmPath, or add it to PATH."
    exit 1
}

if (-not (Test-Path "$RepoRoot\.venv")) {
    python -m venv "$RepoRoot\.venv"
}
& "$RepoRoot\.venv\Scripts\python.exe" -m pip install --no-cache-dir -r "$RepoRoot\requirements.txt"

$envFile = "$RepoRoot\.env.ps1"
if (-not (Test-Path $envFile)) {
    @'
$env:DASHBOARD_SECRET_KEY = "change-me-in-prod"
$env:DASHBOARD_ADMIN_EMAIL = "admin@example.com"
$env:DASHBOARD_ADMIN_PASSWORD = "admin1234"
'@ | Set-Content -Encoding utf8 $envFile
    Write-Host "Created $envFile with defaults — edit it (especially DASHBOARD_SECRET_KEY) before starting the service."
}

& $NssmPath install $ServiceName "$RepoRoot\.venv\Scripts\python.exe" "-m uvicorn app.main:app --host 0.0.0.0 --port $Port"
& $NssmPath set $ServiceName AppDirectory $RepoRoot
& $NssmPath set $ServiceName AppEnvironmentExtra (Get-Content $envFile | ForEach-Object {
    if ($_ -match '\$env:(\w+)\s*=\s*"([^"]*)"') { "$($Matches[1])=$($Matches[2])" }
}) -join "`n"
& $NssmPath set $ServiceName Start SERVICE_AUTO_START
& $NssmPath set $ServiceName AppStdout "$RepoRoot\dashboard-service.log"
& $NssmPath set $ServiceName AppStderr "$RepoRoot\dashboard-service.log"

& $NssmPath start $ServiceName

Write-Host "Installed and started Windows service '$ServiceName'. Manage with: nssm status $ServiceName / nssm stop $ServiceName / nssm remove $ServiceName confirm"
