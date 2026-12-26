# Saathi — Stop ONLY processes owned by this project
$ErrorActionPreference = "SilentlyContinue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RepoRoot "logs\saathi-pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No active Saathi PID file found at logs\saathi-pids.json."
    exit 0
}

$data = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($prop in @("backendPid", "frontendPid")) {
    $pidVal = $data.$prop
    if ($pidVal) {
        $proc = Get-Process -Id $pidVal -ErrorAction SilentlyContinue
        if ($proc) {
            # Stop process tree cleanly using taskkill /T /F on Windows
            & taskkill.exe /PID $pidVal /T /F | Out-Null
            Write-Host "Stopped $prop (PID $pidVal)."
        }
    }
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Saathi project processes stopped."
