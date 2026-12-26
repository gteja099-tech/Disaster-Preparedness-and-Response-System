# Saathi — Run all automated test suites (frontend, backend, database, AI, integration)
$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$Failed = 0

Write-Host "=== 1. Frontend typecheck / test / build ===" -ForegroundColor Cyan
npm run --prefix (Join-Path $RepoRoot "frontend") typecheck
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
npm run --prefix (Join-Path $RepoRoot "frontend") test
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
npm run --prefix (Join-Path $RepoRoot "frontend") build
if ($LASTEXITCODE -ne 0) { $Failed = 1 }

Write-Host "=== 2. Backend pytest ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "backend")
& $VenvPy -m pytest -ra
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
Pop-Location

Write-Host "=== 3. Database pytest ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "database")
& $VenvPy -m pytest -ra
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
Pop-Location

Write-Host "=== 4. AI pytest & evaluation ===" -ForegroundColor Cyan
Push-Location (Join-Path $RepoRoot "ai-features")
& $VenvPy -m pytest -ra
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
& $VenvPy -m saathi_ai.evaluate | Out-Null
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
Pop-Location

Write-Host "=== 5. Cross-module integration tests ===" -ForegroundColor Cyan
Push-Location $RepoRoot
& $VenvPy -m pytest integration-tests/test_end_to_end_integration.py -ra
if ($LASTEXITCODE -ne 0) { $Failed = 1 }
Pop-Location

if ($Failed -ne 0) {
    Write-Host "One or more test suites FAILED." -ForegroundColor Red
    exit 1
}
Write-Host "All test suites PASSED." -ForegroundColor Green
exit 0
