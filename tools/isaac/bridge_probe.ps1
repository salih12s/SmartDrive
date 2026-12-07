param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [int]$DomainId = 47,
    [int]$Seconds = 30
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$localRoot = Join-Path $env:TEMP ("smartdrive-bridge-" + $PID)
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
Copy-Item (Join-Path $repo 'build\isaac\fastdds.xml') $localRoot -Force
Copy-Item (Join-Path $repo 'assets\isaac\*') $localRoot -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot 'bridge_probe.py') $localRoot -Force
$env:ROS_DISTRO = 'jazzy'
$env:RMW_IMPLEMENTATION = 'rmw_fastrtps_cpp'
$env:ROS_DOMAIN_ID = [string]$DomainId
$env:FASTRTPS_DEFAULT_PROFILES_FILE = (Join-Path $localRoot 'fastdds.xml')
$env:PATH = (Join-Path $IsaacHome 'exts\isaacsim.ros2.core\jazzy\lib') + ';' + $env:PATH
Push-Location $IsaacHome
try {
    & (Join-Path $IsaacHome 'python.bat') (Join-Path $localRoot 'bridge_probe.py') `
        --scene (Join-Path $localRoot 'factory.usda') --seconds $Seconds
    if ($LASTEXITCODE -ne 0) { throw "Bridge probe exited with $LASTEXITCODE" }
} finally {
    Pop-Location
    Remove-Item $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
