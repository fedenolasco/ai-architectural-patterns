param(
    [string]$SourcePath,
    [string]$DestinationPath = (Join-Path $PSScriptRoot '..\docs\enterprise-architectural-patterns-toc.md')
)

if ([string]::IsNullOrWhiteSpace($SourcePath)) {
    throw "SourcePath is required. Pass the private portfolio TOC path explicitly."
}

if (-not (Test-Path $SourcePath)) {
    throw "Source TOC not found: $SourcePath"
}

Copy-Item -Path $SourcePath -Destination $DestinationPath -Force
Write-Host "Synced TOC to $DestinationPath"
