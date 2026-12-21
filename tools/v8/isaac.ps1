param(
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [ValidateSet('replay','live','check')][string]$Mode = 'replay',
    [int]$Port = 3018,
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64')
)
$ErrorActionPreference = 'Stop'
$stage = Join-Path $env:TEMP ('smartdrive-hall-' + [guid]::NewGuid())
New-Item -ItemType Directory $stage | Out-Null
Push-Location $IsaacHome
try {
    Copy-Item (Join-Path $PSScriptRoot '..\..\assets\isaac\ssdrive_revf2.usdc') $stage
    Copy-Item (Join-Path $PSScriptRoot 'isaac.py') $stage
    $env:SMARTDRIVE_HALL_MODE = $Mode
    $env:SMARTDRIVE_HALL_PORT = $Port
    if ($Mode -eq 'replay') { Copy-Item (Join-Path $OutputPath 'trace.json') $stage }
    & .\python.bat (Join-Path $stage 'isaac.py')
    if ($LASTEXITCODE -ne 0) { throw "Isaac Sim exited with $LASTEXITCODE" }
    if ($Mode -eq 'live') { return }
    if ($Mode -eq 'check') {
        Copy-Item (Join-Path $stage 'live.json') $OutputPath
        return
    }
    foreach ($item in 'hall.usdc','overview.png','aisle.png','isaac.json') {
        Copy-Item (Join-Path $stage $item) $OutputPath
    }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $stage -Recurse -Force
}
