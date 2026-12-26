# Saathi — Windows PowerShell 5.1 One-Command Startup Script
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RepoRoot "logs\saathi-pids.json"
$LogDir = Join-Path $RepoRoot "logs"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir | Out-Null }

Write-Host "=== Starting SAATHI ===" -ForegroundColor Cyan

# 1. Check Python venv
$VenvPy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    throw "Python venv missing at .venv. Run .\scripts\setup.ps1 first."
}

# 2. Check frontend node_modules
if (-not (Test-Path (Join-Path $RepoRoot "frontend\node_modules"))) {
    throw "frontend\node_modules missing. Run .\scripts\setup.ps1 first."
}

# 3. Check .env
if (-not (Test-Path (Join-Path $RepoRoot ".env"))) {
    Copy-Item (Join-Path $RepoRoot ".env.example") (Join-Path $RepoRoot ".env")
    Write-Host "[INFO] Created .env from .env.example" -ForegroundColor Yellow
}

# 4. Check MongoDB connectivity
$MongoOpen = $false
try {
    $tcp = New-Object System.Net.Sockets.TcpClient
    $async = $tcp.BeginConnect("127.0.0.1", 27017, $null, $null)
    if ($async.AsyncWaitHandle.WaitOne(1500, $false) -and $tcp.Connected) {
        $MongoOpen = $true
    }
    $tcp.Close()
} catch {
    $MongoOpen = $false
}

if ($MongoOpen) {
    Write-Host "[OK] MongoDB reachable on 127.0.0.1:27017 — verifying schema & indexes..." -ForegroundColor Green
    & $VenvPy -m saathi_db.init_db --env-file (Join-Path $RepoRoot ".env") | Out-Null
} else {
    Write-Host "[WARN] MongoDB is NOT reachable on 127.0.0.1:27017 (database endpoints will return 503 until MongoDB is started or MONGODB_URI points to Atlas)." -ForegroundColor Yellow
}

# 5. Stop previous Saathi processes owned by this project if still running
if (Test-Path $PidFile) {
    & (Join-Path $PSScriptRoot "stop.ps1")
}

# 6. Start FastAPI backend
$BackendOut = Join-Path $LogDir "backend.out.log"
$BackendErr = Join-Path $LogDir "backend.err.log"
$BackendProc = Start-Process -FilePath $VenvPy `
    -ArgumentList "-m", "uvicorn", "saathi_api.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput $BackendOut `
    -RedirectStandardError $BackendErr `
    -PassThru -WindowStyle Hidden

# 7. Wait for backend health (allow >5s for MongoDB serverSelectionTimeout when MongoDB is offline)
$Healthy = $false
for ($i = 0; $i -lt 12; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 10
        if ($resp.content -eq "ok") {
            $Healthy = $true
            Write-Host ("[OK] Backend health: status={0} db={1} ai={2} content={3} alerts={4}" -f $resp.status, $resp.database, $resp.ai, $resp.content, $resp.alerts) -ForegroundColor Green
            break
        }
    } catch { }
}
if (-not $Healthy) {
    Write-Host "[WARN] Backend did not pass health check within 15s. Check logs\backend.err.log" -ForegroundColor Yellow
}

# 8. Start Vite React frontend
$FrontendOut = Join-Path $LogDir "frontend.out.log"
$FrontendErr = Join-Path $LogDir "frontend.err.log"
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $RepoRoot "frontend") `
    -RedirectStandardOutput $FrontendOut `
    -RedirectStandardError $FrontendErr `
    -PassThru -WindowStyle Hidden

@{
    backendPid  = $BackendProc.Id
    frontendPid = $FrontendProc.Id
    startedAt   = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Start-Sleep -Seconds 2
Write-Host ""
Write-Host "SAATHI is starting!" -ForegroundColor Cyan
Write-Host "  Frontend : http://localhost:5173"
Write-Host "  Backend  : http://127.0.0.1:8000"
Write-Host "  Swagger  : http://127.0.0.1:8000/docs"
Write-Host "  Health   : http://127.0.0.1:8000/health"
Write-Host "  Stop cmd : .\scripts\stop.ps1"
