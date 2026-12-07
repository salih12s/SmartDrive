param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64')
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$python = Join-Path $IsaacHome 'python.bat'
$source = Join-Path $repo 'assets\isaac'
$localRoot = Join-Path $env:TEMP ("smartdrive-run-" + $PID)
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $localRoot -Recurse -Force
Copy-Item -Path (Join-Path $PSScriptRoot 'run_factory.py') -Destination $localRoot -Force
Push-Location $IsaacHome
try {
    & $python (Join-Path $localRoot 'run_factory.py') `
        --scene (Join-Path $localRoot 'factory.usda') `
        --report (Join-Path $localRoot 'drive-report.json')
    $result = $LASTEXITCODE
    $target = Join-Path $repo 'build\isaac\drive-report.json'
    if (Test-Path (Join-Path $localRoot 'drive-report.json')) {
        Copy-Item (Join-Path $localRoot 'drive-report.json') $target -Force
        Write-Host "Drive report: $target"
    }
    if ($result -ne 0) { throw "Isaac drive check exited with $result" }
} finally {
    Pop-Location
    Remove-Item $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
