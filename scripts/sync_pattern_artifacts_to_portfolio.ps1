param(
    [string]$SourcePath = (Join-Path $PSScriptRoot '..\artifacts'),
    [string]$DestinationPath = $env:PATTERN_ARTIFACTS_PORTFOLIO_DIR
)

if ([string]::IsNullOrWhiteSpace($DestinationPath)) {
    throw "DestinationPath is required. Set PATTERN_ARTIFACTS_PORTFOLIO_DIR or pass -DestinationPath."
}

if (-not (Test-Path $SourcePath)) {
    throw "Source artifact directory not found: $SourcePath"
}

if (-not (Test-Path $DestinationPath)) {
    New-Item -ItemType Directory -Path $DestinationPath -Force | Out-Null
}

$sourceDirectories = Get-ChildItem -Path $SourcePath -Directory | Sort-Object Name
$destinationDirectories = Get-ChildItem -Path $DestinationPath -Directory | Sort-Object Name

$sourceNames = $sourceDirectories | Select-Object -ExpandProperty Name
$destinationNames = $destinationDirectories | Select-Object -ExpandProperty Name

foreach ($directory in $sourceDirectories) {
    $target = Join-Path $DestinationPath $directory.Name
    if (Test-Path $target) {
        Remove-Item -Path $target -Recurse -Force
    }

    Copy-Item -Path $directory.FullName -Destination $target -Recurse -Force
    Write-Output ("Synced artifact folder: {0}" -f $directory.Name)
}

$extraDirectories = Compare-Object -ReferenceObject $sourceNames -DifferenceObject $destinationNames -PassThru |
    Where-Object { $_ -in $destinationNames } |
    Sort-Object -Unique

foreach ($extraDirectory in $extraDirectories) {
    $target = Join-Path $DestinationPath $extraDirectory
    if (Test-Path $target) {
        Remove-Item -Path $target -Recurse -Force
        Write-Output ("Removed extra artifact folder: {0}" -f $extraDirectory)
    }
}

$finalCount = (Get-ChildItem -Path $DestinationPath -Directory).Count
Write-Output ("Final portfolio artifact folder count: {0}" -f $finalCount)