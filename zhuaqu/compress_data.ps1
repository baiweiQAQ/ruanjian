param(
    [string[]]$InputDirs = @((Join-Path $PSScriptRoot "output")),
    [string]$PackageDir = (Join-Path $PSScriptRoot "packages"),
    [string]$Name = "",
    [ValidateSet("Optimal", "Fastest", "NoCompression")]
    [string]$CompressionLevel = "Optimal",
    [switch]$IncludeDailyOutput,
    [switch]$IncludeLogs
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$Root = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath.TrimEnd("\")
$Sources = New-Object System.Collections.Generic.List[string]
foreach ($InputDir in $InputDirs) {
    if (-not [string]::IsNullOrWhiteSpace($InputDir)) {
        $Sources.Add($InputDir)
    }
}
if ($IncludeDailyOutput) {
    $Sources.Add((Join-Path $PSScriptRoot "output_daily"))
}
if ($IncludeLogs) {
    $Sources.Add((Join-Path $PSScriptRoot "logs"))
}

$ResolvedSources = @()
foreach ($Source in $Sources) {
    if (-not (Test-Path -LiteralPath $Source)) {
        continue
    }
    $Resolved = (Resolve-Path -LiteralPath $Source).ProviderPath.TrimEnd("\")
    if (-not ($Resolved.Equals($Root, [System.StringComparison]::OrdinalIgnoreCase) -or $Resolved.StartsWith($Root + "\", [System.StringComparison]::OrdinalIgnoreCase))) {
        throw "Refusing to compress a directory outside this recorder folder: $Resolved"
    }
    $ResolvedSources += $Resolved
}

if ($ResolvedSources.Count -eq 0) {
    throw "No input directories found to compress."
}

$Files = @()
foreach ($Source in $ResolvedSources) {
    $Files += Get-ChildItem -LiteralPath $Source -File -Recurse
}
$Files = $Files | Sort-Object FullName -Unique
if ($Files.Count -eq 0) {
    throw "No files found under input directories."
}

New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
$ResolvedPackageDir = (Resolve-Path -LiteralPath $PackageDir).ProviderPath.TrimEnd("\")
if (-not ($ResolvedPackageDir.Equals($Root, [System.StringComparison]::OrdinalIgnoreCase) -or $ResolvedPackageDir.StartsWith($Root + "\", [System.StringComparison]::OrdinalIgnoreCase))) {
    throw "Refusing to write packages outside this recorder folder: $ResolvedPackageDir"
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ([string]::IsNullOrWhiteSpace($Name)) {
    $Name = "poly_data_$Timestamp"
}

$ZipPath = Join-Path $ResolvedPackageDir "$Name.zip"
$ManifestPath = Join-Path $ResolvedPackageDir "$Name.manifest.txt"
$HashPath = Join-Path $ResolvedPackageDir "$Name.zip.sha256"
$Stage = Join-Path $ResolvedPackageDir ".stage_$Name"

if (Test-Path -LiteralPath $Stage) {
    $ResolvedStage = (Resolve-Path -LiteralPath $Stage).ProviderPath
    if (-not $ResolvedStage.StartsWith($ResolvedPackageDir + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove unexpected staging directory: $ResolvedStage"
    }
    Remove-Item -LiteralPath $ResolvedStage -Recurse -Force
}
if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}

New-Item -ItemType Directory -Path $Stage -Force | Out-Null
$ManifestLines = @(
    "created_at=$(Get-Date -Format o)",
    "compression_level=$CompressionLevel",
    "file_count=$($Files.Count)",
    ""
)

try {
    foreach ($File in $Files) {
        $Relative = $File.FullName.Substring($Root.Length).TrimStart("\")
        $Target = Join-Path $Stage $Relative
        $TargetDir = Split-Path -Parent $Target
        New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
        Copy-Item -LiteralPath $File.FullName -Destination $Target -Force

        $Hash = Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256
        $ManifestLines += "$($Hash.Hash.ToLower())  $Relative  $($File.Length)"
    }

    Set-Content -LiteralPath $ManifestPath -Value $ManifestLines -Encoding UTF8
    Set-Content -LiteralPath (Join-Path $Stage "manifest.txt") -Value $ManifestLines -Encoding UTF8
    Compress-Archive -Path (Join-Path $Stage "*") -DestinationPath $ZipPath -CompressionLevel $CompressionLevel -Force
}
finally {
    if (Test-Path -LiteralPath $Stage) {
        $ResolvedStage = (Resolve-Path -LiteralPath $Stage).ProviderPath
        if ($ResolvedStage.StartsWith($ResolvedPackageDir + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $ResolvedStage -Recurse -Force
        }
    }
}

$ZipHash = Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256
Set-Content -LiteralPath $HashPath -Value "$($ZipHash.Hash.ToLower())  $(Split-Path -Leaf $ZipPath)" -Encoding ASCII

Write-Host "Data package created:"
Write-Host $ZipPath
Write-Host "SHA256:"
Write-Host $ZipHash.Hash.ToLower()
Write-Host "Manifest:"
Write-Host $ManifestPath
