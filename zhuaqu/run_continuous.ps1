param(
    [double]$PollSec = 1.0,
    [string]$OutputDir = (Join-Path $PSScriptRoot "output"),
    [string]$Prefix = "poly_btc_5m_capture",
    [int]$TopLevels = 5,
    [double]$GammaRefreshSec = 1.0,
    [int]$BtcCandleGranularity = 60,
    [int]$BtcCandleLimit = 120,
    [string]$HttpsProxy = "",
    [switch]$NoTrades
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$VenvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment not found. Run .\install.ps1 first."
}

if ($HttpsProxy) {
    $env:POLY_HTTPS_PROXY = $HttpsProxy
}

$CmdArgs = @(
    "-m", "poly_recorder",
    "record-btc-5m",
    "--iterations", "0",
    "--poll-sec", "$PollSec",
    "--output-dir", $OutputDir,
    "--prefix", $Prefix,
    "--top-levels", "$TopLevels",
    "--gamma-refresh-sec", "$GammaRefreshSec",
    "--btc-candle-granularity", "$BtcCandleGranularity",
    "--btc-candle-limit", "$BtcCandleLimit"
)

if ($NoTrades) {
    $CmdArgs += "--no-trades"
}

& $VenvPython @CmdArgs
