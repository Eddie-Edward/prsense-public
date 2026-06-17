# Run the full local verification suite: backend ruff + mypy + pytest, then
# frontend typecheck + build. Exits non-zero if any step fails.
# Usage:  powershell -File scripts/verify.ps1   (or: pwsh ./scripts/verify.ps1)

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venv = Join-Path $backend ".venv\Scripts"
$venvPy = Join-Path $venv "python.exe"

if (-not (Test-Path $venvPy)) {
    Write-Host "Backend venv not found. Run scripts/setup.ps1 first." -ForegroundColor Red
    exit 1
}

$env:PYTHONPATH = $backend
$failures = @()
$appPath = Join-Path $backend "app"

Write-Host "==> backend: ruff" -ForegroundColor Cyan
& (Join-Path $venv "ruff.exe") check $appPath
if ($LASTEXITCODE -ne 0) { $failures += "ruff" }

Write-Host "==> backend: mypy" -ForegroundColor Cyan
& (Join-Path $venv "mypy.exe") $appPath
if ($LASTEXITCODE -ne 0) { $failures += "mypy" }

Write-Host "==> backend: pytest" -ForegroundColor Cyan
& $venvPy -m pytest (Join-Path $appPath "tests")
if ($LASTEXITCODE -ne 0) { $failures += "pytest" }

Push-Location $frontend
Write-Host "==> frontend: typecheck" -ForegroundColor Cyan
npm run typecheck
if ($LASTEXITCODE -ne 0) { $failures += "typecheck" }

Write-Host "==> frontend: build" -ForegroundColor Cyan
npm run build
if ($LASTEXITCODE -ne 0) { $failures += "build" }
Pop-Location

Write-Host ""
if ($failures.Count -eq 0) {
    Write-Host "All verification steps passed." -ForegroundColor Green
    exit 0
}
Write-Host ("Failed: " + ($failures -join ", ")) -ForegroundColor Red
exit 1


