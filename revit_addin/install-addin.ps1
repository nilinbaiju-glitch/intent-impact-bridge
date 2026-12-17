# Writes IntentImpactBridge.addin into the current user's Revit add-ins folder, pointing at the built DLL.
# Usage: .\install-addin.ps1 -RevitVersion 2026 [-Configuration Release]
param(
    [ValidateSet('2024', '2025', '2026')][string]$RevitVersion = '2026',
    [string]$Configuration = 'Release'
)
$ErrorActionPreference = 'Stop'
$dll = Join-Path $PSScriptRoot "bin\$Configuration\$RevitVersion\IntentImpactBridge.dll"
if (-not (Test-Path $dll)) {
    throw "Build first: dotnet build -c $Configuration -p:RevitVersion=$RevitVersion (no DLL at $dll)"
}
$target = Join-Path $env:APPDATA "Autodesk\Revit\Addins\$RevitVersion"
New-Item -ItemType Directory -Force -Path $target | Out-Null
$xml = (Get-Content (Join-Path $PSScriptRoot 'IntentImpactBridge.addin') -Raw).Replace('ASSEMBLY_PATH', $dll)
$out = Join-Path $target 'IntentImpactBridge.addin'
[System.IO.File]::WriteAllText($out, $xml, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Wrote $out"
Write-Host "Restart Revit $RevitVersion and look for the Intent Impact tab."
