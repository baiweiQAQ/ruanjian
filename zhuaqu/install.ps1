param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

& $Python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.10 or newer is required. Install Python, or rerun with -Python <path-to-python.exe>."
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & $Python -m venv .venv
}

$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $VenvPython -m pip install -r requirements.txt
& $VenvPython -m poly_recorder --help | Out-Host

Write-Host ""
Write-Host "poly_recorder is ready."
Write-Host "Run one capture: .\run_once.ps1"
Write-Host "Run continuously: .\run_continuous.ps1 -PollSec 1 -GammaRefreshSec 1"
Write-Host "Backfill final settlements: .\backfill_settlements.ps1"
Write-Host "Compress captured data: .\compress_data.ps1"
