param(
    [string]$OutputDir = (Join-Path $PSScriptRoot "output"),
    [string]$PackageDir = (Join-Path $PSScriptRoot "packages"),
    [string]$Name = ""
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path -LiteralPath $OutputDir)) {
    throw "Output directory not found: $OutputDir"
}

$ResolvedOutput = (Resolve-Path -LiteralPath $OutputDir).ProviderPath.TrimEnd("\")
$Root = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath.TrimEnd("\")
if (-not $ResolvedOutput.StartsWith($Root + "\", [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to package an output directory outside this recorder folder: $ResolvedOutput"
}

New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
$Timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
if ([string]::IsNullOrWhiteSpace($Name)) {
    $Name = "poly_capture_$Timestamp"
}

$ZipPath = Join-Path $PackageDir "$Name.zip"
$ManifestPath = Join-Path $PackageDir "$Name.manifest.txt"
$HashPath = Join-Path $PackageDir "$Name.zip.sha256"

if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}

$Files = Get-ChildItem -LiteralPath $ResolvedOutput -File -Recurse | Sort-Object FullName
if ($Files.Count -eq 0) {
    throw "No files found under output directory: $ResolvedOutput"
}

$ManifestLines = @(
    "created_at=$(Get-Date -Format o)",
    "source_output=output",
    "file_count=$($Files.Count)",
    ""
)

foreach ($File in $Files) {
    $Relative = $File.FullName.Substring($ResolvedOutput.Length).TrimStart("\")
    $Hash = Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256
    $ManifestLines += "$($Hash.Hash.ToLower())  $Relative  $($File.Length)"
}

Set-Content -LiteralPath $ManifestPath -Value $ManifestLines -Encoding UTF8
Compress-Archive -LiteralPath $Files.FullName -DestinationPath $ZipPath -Force
$ZipHash = Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256
Set-Content -LiteralPath $HashPath -Value "$($ZipHash.Hash.ToLower())  $(Split-Path -Leaf $ZipPath)" -Encoding ASCII

Write-Host "Package created:"
Write-Host $ZipPath
Write-Host "SHA256:"
Write-Host $ZipHash.Hash.ToLower()
Write-Host "Send these files together:"
Write-Host $ZipPath
Write-Host $HashPath
Write-Host $ManifestPath
