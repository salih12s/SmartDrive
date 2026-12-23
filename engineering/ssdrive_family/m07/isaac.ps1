param([string]$OutputPath,
      [string]$IsaacHome=(Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'))
$ErrorActionPreference='Stop'
$stage=Join-Path $env:TEMP ('ssdrive-m07-'+[guid]::NewGuid())
New-Item -ItemType Directory $stage | Out-Null
Push-Location $IsaacHome
try {
    Copy-Item (Join-Path $PSScriptRoot 'isaac.py') $stage
    foreach ($file in 'mission.json','scene.json','..\lifted.json') {
        Copy-Item (Join-Path $OutputPath $file) $stage
    }
    & .\python.bat (Join-Path $stage 'isaac.py')
    if ($LASTEXITCODE -ne 0) { throw "Isaac exited with $LASTEXITCODE" }
    foreach ($file in 'M07.usdc','isaac.json','factory.png') {
        Copy-Item (Join-Path $stage $file) $OutputPath
    }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $stage -Recurse -Force
}
