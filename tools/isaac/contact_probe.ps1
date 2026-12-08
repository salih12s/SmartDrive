param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [string]$ReportPath = ''
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if (-not $ReportPath) { $ReportPath = Join-Path $repo 'build\isaac\contact-report.json' }
$localRoot = Join-Path $env:TEMP ("smartdrive-contact-" + $PID)
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
Copy-Item (Join-Path $repo 'assets\isaac\*') $localRoot -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot 'contact_probe.py') $localRoot -Force
Push-Location $IsaacHome
try {
    & (Join-Path $IsaacHome 'python.bat') (Join-Path $localRoot 'contact_probe.py') `
        --scene (Join-Path $localRoot 'factory.usda') `
        --report (Join-Path $localRoot 'contact.json')
    $code = $LASTEXITCODE
    if (Test-Path (Join-Path $localRoot 'contact.json')) {
        New-Item -ItemType Directory -Force -Path (Split-Path $ReportPath -Parent) | Out-Null
        Copy-Item (Join-Path $localRoot 'contact.json') $ReportPath -Force
    }
    if ($code -ne 0) { throw "Contact probe exited with $code" }
} finally {
    Pop-Location
    Remove-Item $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
