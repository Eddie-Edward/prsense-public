# Create the backend virtualenv, install dev dependencies, and install frontend deps.
# Usage:  powershell -File scripts/setup.ps1   (or: pwsh ./scripts/setup.ps1)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venvDir = Join-Path $backend ".venv"
$venvPy = Join-Path $venvDir "Scripts\python.exe"

Write-Host "==> Creating backend virtualenv (backend/.venv)" -ForegroundColor Cyan
if (-not (Test-Path $venvPy)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv $venvDir
    } else {
        & python -m venv $venvDir
    }
}

Write-Host "==> Installing backend dev dependencies" -ForegroundColor Cyan
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -r (Join-Path $backend "requirements-dev.txt")

Write-Host "==> Installing frontend dependencies" -ForegroundColor Cyan
Push-Location $frontend
try { npm install } finally { Pop-Location }

Write-Host "Setup complete. Run scripts/verify.ps1 to verify." -ForegroundColor Green


