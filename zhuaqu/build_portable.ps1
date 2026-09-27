param(
    [string]$PackageDir = (Join-Path $PSScriptRoot "dist"),
    [string]$Name = "",
    [ValidateSet("Optimal", "Fastest", "NoCompression")]
    [string]$CompressionLevel = "Optimal"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$Root = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath.TrimEnd("\")
New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
$ResolvedPackageDir = (Resolve-Path -LiteralPath $PackageDir).ProviderPath.TrimEnd("\")
if (-not ($ResolvedPackageDir.Equals($Root, [System.StringComparison]::OrdinalIgnoreCase) -or $ResolvedPackageDir.StartsWith($Root + "\", [System.StringComparison]::OrdinalIgnoreCase))) {
    throw "Refusing to write portable packages outside this recorder folder: $ResolvedPackageDir"
}

$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ([string]::IsNullOrWhiteSpace($Name)) {
    $Name = "poly_recorder_portable_$Timestamp"
}

$ZipPath = Join-Path $ResolvedPackageDir "$Name.zip"
$ManifestPath = Join-Path $ResolvedPackageDir "$Name.manifest.txt"
$HashPath = Join-Path $ResolvedPackageDir "$Name.zip.sha256"
$StageRoot = Join-Path $ResolvedPackageDir ".stage_$Name"
$StageApp = Join-Path $StageRoot "zhuaqu"

if (Test-Path -LiteralPath $StageRoot) {
    $ResolvedStage = (Resolve-Path -LiteralPath $StageRoot).ProviderPath
    if (-not $ResolvedStage.StartsWith($ResolvedPackageDir + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove unexpected staging directory: $ResolvedStage"
    }
    Remove-Item -LiteralPath $ResolvedStage -Recurse -Force
}
if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}

New-Item -ItemType Directory -Path $StageApp -Force | Out-Null

$Files = @(
    "README.md",
    "requirements.txt",
    "capture.py",
    "config.example.env",
    "build_portable.ps1",
    "install.ps1",
    "run_once.ps1",
    "run_continuous.ps1",
    "run_long_term.ps1",
    "backfill_settlements.ps1",
    "compress_data.ps1",
    "pack_output.ps1"
)

$Files += Get-ChildItem -LiteralPath (Join-Path $Root "poly_capture") -File -Filter "*.py" | ForEach-Object {
    $_.FullName.Substring($Root.Length).TrimStart("\")
}
$Files += Get-ChildItem -LiteralPath (Join-Path $Root "poly_recorder") -File | Where-Object {
    $_.Name -in @("__init__.py", "__main__.py", "cli.py", "README.md", "config.example.env")
} | ForEach-Object {
    $_.FullName.Substring($Root.Length).TrimStart("\")
}

$Files = $Files | Sort-Object -Unique
$ManifestLines = @(
    "created_at=$(Get-Date -Format o)",
    "package_name=$Name",
    "compression_level=$CompressionLevel",
    "file_count=$($Files.Count)",
    ""
)

try {
    foreach ($Relative in $Files) {
        $Source = Join-Path $Root $Relative
        if (-not (Test-Path -LiteralPath $Source)) {
            throw "Portable package source file missing: $Relative"
        }
        $Target = Join-Path $StageApp $Relative
        $TargetDir = Split-Path -Parent $Target
        New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Target -Force

        $Hash = Get-FileHash -LiteralPath $Source -Algorithm SHA256
        $Length = (Get-Item -LiteralPath $Source).Length
        $ManifestLines += "$($Hash.Hash.ToLower())  $Relative  $Length"
    }

    Set-Content -LiteralPath $ManifestPath -Value $ManifestLines -Encoding UTF8
    Set-Content -LiteralPath (Join-Path $StageApp "PORTABLE_MANIFEST.txt") -Value $ManifestLines -Encoding UTF8
    Compress-Archive -Path $StageApp -DestinationPath $ZipPath -CompressionLevel $CompressionLevel -Force
}
finally {
    if (Test-Path -LiteralPath $StageRoot) {
        $ResolvedStage = (Resolve-Path -LiteralPath $StageRoot).ProviderPath
        if ($ResolvedStage.StartsWith($ResolvedPackageDir + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
            Remove-Item -LiteralPath $ResolvedStage -Recurse -Force
        }
    }
}

$ZipHash = Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256
Set-Content -LiteralPath $HashPath -Value "$($ZipHash.Hash.ToLower())  $(Split-Path -Leaf $ZipPath)" -Encoding ASCII

Write-Host "Portable package created:"
Write-Host $ZipPath
Write-Host "SHA256:"
Write-Host $ZipHash.Hash.ToLower()
Write-Host "Manifest:"
Write-Host $ManifestPath
