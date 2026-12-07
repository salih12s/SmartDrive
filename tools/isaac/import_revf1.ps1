param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [string]$OutputDirectory = ''
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$urdf = Join-Path $repo 'build\isaac\revf1\smartdrive_revf1.urdf'
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $repo 'build\isaac\usd' }
$python = Join-Path $IsaacHome 'python.bat'
$importer = Join-Path $IsaacHome 'standalone_examples\api\isaacsim.asset.importer.urdf\urdf_import.py'
if (-not (Test-Path $python)) { throw "Isaac Python launcher missing: $python" }
if (-not (Test-Path $importer)) { throw "Isaac 6.2 URDF importer missing: $importer" }
if (-not (Test-Path $urdf)) { throw "Run tools/revf1/prepare_isaac.py first: $urdf" }
$localRoot = Join-Path $env:TEMP ("smartdrive-isaac-" + $PID)
$localBundle = Join-Path $localRoot 'revf1'
$localOutput = Join-Path $localRoot 'usd'
New-Item -ItemType Directory -Force -Path $localBundle,$localOutput,$OutputDirectory | Out-Null
Copy-Item -Path (Join-Path (Split-Path $urdf -Parent) '*') -Destination $localBundle -Recurse -Force
Write-Host "URDF source: $urdf"
Write-Host "Windows-local staging: $localRoot"
Write-Host "Final USD output: $OutputDirectory"
Push-Location $IsaacHome
try {
    $importText = @()
    & $python $importer --urdf (Join-Path $localBundle 'smartdrive_revf1.urdf') `
        --usd-path $localOutput --robot-type Wheeled `
        --merge-mesh --no-collision-from-visuals --no-allow-self-collision --no-fix-base |
        Tee-Object -Variable importText
    if ($LASTEXITCODE -ne 0) { throw "Isaac importer exited with $LASTEXITCODE" }
    if (-not (($importText | Out-String) -match 'Import complete - 1 succeeded, 0 failed')) {
        throw 'Isaac importer reported a failed import; intermediate USD files are not a success.'
    }
    $files = @(Get-ChildItem -Path $localOutput -Recurse -File -Include '*.usd','*.usda','*.usdc' |
        Where-Object { $_.FullName -notmatch '\\.asset-transformer-' })
    if ($files.Count -eq 0) { throw "Isaac importer produced no final USD asset in $localOutput" }
    Copy-Item -Path (Join-Path $localOutput '*') -Destination $OutputDirectory -Recurse -Force
    $files | Select-Object FullName,Length | Format-Table -AutoSize
} finally {
    Pop-Location
    Remove-Item -Path $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
