param(
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64')
)
$ErrorActionPreference = 'Stop'
$stage = Join-Path $env:TEMP ('smartdrive-transfer-' + [guid]::NewGuid())
New-Item -ItemType Directory $stage | Out-Null
Push-Location $IsaacHome
try {
    Copy-Item (Join-Path $PSScriptRoot '..\..\assets\isaac\*') $stage -Recurse
    Copy-Item (Join-Path $PSScriptRoot '..\v4\mechanics.py') $stage
    Copy-Item (Join-Path $PSScriptRoot 'transfer.py') $stage
    Copy-Item (Join-Path $OutputPath 'mobile.urdf') $stage
    & .\python.bat (Join-Path $stage 'transfer.py') $OutputPath
    if ($LASTEXITCODE -ne 0) { throw "Isaac Sim exited with $LASTEXITCODE" }
    $report = Get-Content -Raw (Join-Path $stage 'transfer.json') | ConvertFrom-Json
    if (!$report.passed) {
        Copy-Item (Join-Path $stage 'transfer.json') (Join-Path $OutputPath 'failed-transfer.json')
        throw 'Transfer checks failed'
    }
    Copy-Item (Join-Path $stage 'physics.json') $OutputPath
    Copy-Item (Join-Path $stage 'transfer.json') $OutputPath
} finally {
    Pop-Location
    Remove-Item -LiteralPath $stage -Recurse -Force
}
