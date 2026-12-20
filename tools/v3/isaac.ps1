param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [switch]$Serve,
    [ValidateRange(1,100)][int]$Jobs = 100
)
$ErrorActionPreference = 'Stop'
$localRoot = Join-Path $env:TEMP ("smartdrive-shift-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $localRoot | Out-Null
Push-Location $IsaacHome
try {
    foreach ($name in 'isaac_shift.py','traffic.py','..\..\src\smartdrive_manipulation\scripts\shift_control.py') {
        Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $localRoot
    }
    $params = @((Join-Path $localRoot 'isaac_shift.py'), $OutputPath)
    if ($Serve) { $params += '--serve' } else { $params += @('--jobs', [string]$Jobs) }
    & (Join-Path $IsaacHome 'python.bat') @params
    if ($LASTEXITCODE -ne 0) { throw "Isaac worker exited with $LASTEXITCODE" }
    if (!$Serve -and !(Test-Path (Join-Path $OutputPath 'summary.json'))) { throw "Missing PhysX acceptance report" }
} finally {
    Pop-Location
    Remove-Item -LiteralPath $localRoot -Recurse -Force
}
