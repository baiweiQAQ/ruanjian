param(
    [string]$OutputDir = (Join-Path $PSScriptRoot "output"),
    [string]$Prefix = "poly_btc_5m_capture",
    [int]$Limit = 0,
    [string]$HttpsProxy = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "Virtual environment not found. Run .\install.ps1 first."
}

if ($HttpsProxy) {
    $env:POLY_HTTPS_PROXY = $HttpsProxy
}

$CmdArgs = @(
    "-m", "poly_recorder",
    "backfill-final-settlements",
    "--output-dir", $OutputDir,
    "--prefix", $Prefix,
    "--limit", "$Limit"
)

& $VenvPython @CmdArgs
