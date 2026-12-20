param(
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64')
)
$ErrorActionPreference = 'Stop'
$stage = Join-Path $env:TEMP ('smartdrive-mechanics-' + [guid]::NewGuid())
New-Item -ItemType Directory $stage | Out-Null
Push-Location $IsaacHome
try {
    Copy-Item (Join-Path $PSScriptRoot '..\..\assets\isaac\*') $stage -Recurse
    Copy-Item (Join-Path $PSScriptRoot 'mechanics.py') $stage
    Copy-Item (Join-Path $PSScriptRoot 'twin.py') $stage
    Copy-Item (Join-Path $OutputPath 'trace.json') $stage
    Copy-Item (Join-Path $OutputPath 'mobile.urdf') $stage
    & .\python.bat (Join-Path $stage 'mechanics.py') $stage
    if ($LASTEXITCODE -ne 0) { throw "Isaac Sim exited with $LASTEXITCODE" }
    $report = Get-Content -Raw (Join-Path $stage 'mechanics.json') | ConvertFrom-Json
    if (!$report.passed) {
        Copy-Item (Join-Path $stage 'mechanics.json') (Join-Path $OutputPath 'failed-mechanics.json')
        throw 'Mechanical checks failed'
    }
    Copy-Item (Join-Path $stage 'revf1-fleet.usdc') $OutputPath
    Copy-Item (Join-Path $stage 'factory-replay.usdc') $OutputPath
    Copy-Item (Join-Path $stage 'replay.json') $OutputPath
    Copy-Item (Join-Path $stage 'mechanics.json') $OutputPath
} finally {
    Pop-Location
    Remove-Item -LiteralPath $stage -Recurse -Force
}
