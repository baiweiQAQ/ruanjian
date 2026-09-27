param(
    [int]$Days = 60,
    [double]$PollSec = 1.0,
    [string]$OutputRoot = (Join-Path $PSScriptRoot "output_daily"),
    [string]$PackageDir = (Join-Path $PSScriptRoot "packages"),
    [string]$LogDir = (Join-Path $PSScriptRoot "logs"),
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
if (-not (Test-Path -LiteralPath $VenvPython)) {
    throw "Virtual environment not found. Run .\install.ps1 first."
}

if ($HttpsProxy) {
    $env:POLY_HTTPS_PROXY = $HttpsProxy
}

New-Item -ItemType Directory -Path $OutputRoot -Force | Out-Null
New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$EndAt = (Get-Date).AddDays($Days)
Write-Host "Long-term recording started."
Write-Host "End time: $($EndAt.ToString('o'))"

while ((Get-Date) -lt $EndAt) {
    $Day = Get-Date -Format "yyyy-MM-dd"
    $DayOutput = Join-Path $OutputRoot $Day
    $DayLog = Join-Path $LogDir "$Day.log"
    New-Item -ItemType Directory -Path $DayOutput -Force | Out-Null

    $Tomorrow = (Get-Date).Date.AddDays(1)
    $SecondsUntilTomorrow = [int][Math]::Max(1, ($Tomorrow - (Get-Date)).TotalSeconds)
    $Iterations = [int][Math]::Max(1, [Math]::Ceiling($SecondsUntilTomorrow / [Math]::Max(0.1, $PollSec)))
    $RemainingSeconds = [int][Math]::Max(1, ($EndAt - (Get-Date)).TotalSeconds)
    $Iterations = [int][Math]::Min($Iterations, [Math]::Ceiling($RemainingSeconds / [Math]::Max(0.1, $PollSec)))

    $CmdArgs = @(
        "-m", "poly_recorder",
        "record-btc-5m",
        "--iterations", "$Iterations",
        "--poll-sec", "$PollSec",
        "--output-dir", $DayOutput,
        "--prefix", $Prefix,
        "--top-levels", "$TopLevels",
        "--gamma-refresh-sec", "$GammaRefreshSec",
        "--btc-candle-granularity", "$BtcCandleGranularity",
        "--btc-candle-limit", "$BtcCandleLimit"
    )

    if ($NoTrades) {
        $CmdArgs += "--no-trades"
    }

    Write-Host "Recording day $Day to $DayOutput"
    Write-Host "Iterations this segment: $Iterations"

    try {
        & $VenvPython @CmdArgs *>> $DayLog
    }
    catch {
        Add-Content -LiteralPath $DayLog -Value "$(Get-Date -Format o) segment error: $($_.Exception.Message)"
        Start-Sleep -Seconds 5
    }

    if (Test-Path -LiteralPath $DayOutput) {
        $PackageName = "poly_capture_$Day"
        try {
            .\pack_output.ps1 -OutputDir $DayOutput -PackageDir $PackageDir -Name $PackageName *>> $DayLog
        }
        catch {
            Add-Content -LiteralPath $DayLog -Value "$(Get-Date -Format o) package error: $($_.Exception.Message)"
        }
    }
}

Write-Host "Long-term recording finished."
