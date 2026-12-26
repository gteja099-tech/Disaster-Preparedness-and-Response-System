# Saathi — Windows PowerShell 5.1 Setup Script
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "=== Saathi Setup ===" -ForegroundColor Cyan

# Choose Python 3.12 or 3.11 if available, otherwise python
$PyExe = $null
$Candidates = @(
    "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
)
foreach ($c in $Candidates) {
    if (Test-Path $c) { $PyExe = $c; break }
}
if (-not $PyExe) { $PyExe = "python" }

if (-not (Test-Path "$RepoRoot\.venv\Scripts\python.exe")) {
    Write-Host "Creating .venv using $PyExe ..."
    & $PyExe -m venv "$RepoRoot\.venv"
}

$VenvPy = "$RepoRoot\.venv\Scripts\python.exe"
Write-Host "Installing editable Python packages (database, backend, ai-features — lightweight core) ..."
& $VenvPy -m pip install --upgrade pip
& $VenvPy -m pip install -e "$RepoRoot\database[dev]" -e "$RepoRoot\backend[dev]" -e "$RepoRoot\ai-features[dev]"
Write-Host "Tip: To enable local dense FAISS embeddings (PyTorch, ~1.3 GB disk), run:" -ForegroundColor DarkGray
Write-Host "  .venv\Scripts\python.exe -m pip install -e ai-features[embeddings]" -ForegroundColor DarkGray

if (-not (Test-Path "$RepoRoot\.env")) {
    Copy-Item "$RepoRoot\.env.example" "$RepoRoot\.env"
    Write-Host "Created .env from .env.example (edit as needed; never commit .env)."
}
if (-not (Test-Path "$RepoRoot\frontend\.env")) {
    Copy-Item "$RepoRoot\frontend\.env.example" "$RepoRoot\frontend\.env"
    Write-Host "Created frontend\.env from frontend\.env.example."
}

Write-Host "Installing frontend npm dependencies ..."
npm ci --prefix "$RepoRoot\frontend"

Write-Host "Setup complete. Run .\scripts\start.ps1 to start Saathi." -ForegroundColor Green
