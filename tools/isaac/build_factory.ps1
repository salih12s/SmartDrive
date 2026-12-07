param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64')
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$python = Join-Path $IsaacHome 'python.bat'
$sourceRobot = Join-Path $repo 'assets\isaac\robot'
$scene = Join-Path $repo 'assets\isaac\factory.usda'
if (-not (Test-Path $python)) { throw "Isaac Python launcher missing: $python" }
if (-not (Test-Path (Join-Path $sourceRobot 'smartdrive_revf1.usda'))) { throw 'Run import_revf1.ps1 and copy the robot USD into assets/isaac/robot first.' }
$localRoot = Join-Path $env:TEMP ("smartdrive-scene-" + $PID)
$localRobot = Join-Path $localRoot 'robot'
New-Item -ItemType Directory -Force -Path $localRobot | Out-Null
Copy-Item -Path (Join-Path $sourceRobot '*') -Destination $localRobot -Recurse -Force
Copy-Item -Path (Join-Path $PSScriptRoot 'build_factory.py') -Destination $localRoot -Force
Push-Location $IsaacHome
try {
    & $python (Join-Path $localRoot 'build_factory.py') `
        --robot-usd (Join-Path $localRobot 'smartdrive_revf1.usda') `
        --output (Join-Path $localRoot 'factory.usda')
    if ($LASTEXITCODE -ne 0) { throw "Scene builder exited with $LASTEXITCODE" }
    if (-not (Test-Path (Join-Path $localRoot 'factory.usda'))) { throw 'Scene USD missing' }
    Copy-Item (Join-Path $localRoot 'factory.usda') $scene -Force
    Write-Host "Factory USD: $scene"
} finally {
    Pop-Location
    Remove-Item $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
