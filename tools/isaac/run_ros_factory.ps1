param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [int]$DomainId = 47,
    [int]$Seconds = 20,
    [double]$ScanCutoffS = -1.0,
    [switch]$NoCamera,
    [switch]$MotionBVH,
    [switch]$ProximityGuard,
    [switch]$TestLowBlocks,
    [switch]$NoMovingCart,
    [string]$ReportPath = '',
    [string]$ViewportCapturePath = '',
    [double]$ViewportCaptureS = 24.0,
    [string]$ProfilePath = ''
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
if (-not $ProfilePath) { $ProfilePath = Join-Path $repo 'build\isaac\fastdds.xml' }
if (-not (Test-Path -LiteralPath $ProfilePath -PathType Leaf)) { throw "Fast DDS profile missing: $ProfilePath" }
if (-not $ReportPath) { $ReportPath = Join-Path $repo 'build\isaac\backend-performance.json' }
elseif (-not [System.IO.Path]::IsPathRooted($ReportPath)) {
    $ReportPath = Join-Path $repo $ReportPath
}
$localRoot = Join-Path $env:TEMP ("smartdrive-sensors-" + $PID)
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null
Copy-Item -LiteralPath $ProfilePath -Destination (Join-Path $localRoot 'fastdds.xml') -Force
Copy-Item (Join-Path $repo 'assets\isaac\*') $localRoot -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot 'run_ros_factory.py') $localRoot -Force
$env:ROS_DISTRO = 'jazzy'
$env:RMW_IMPLEMENTATION = 'rmw_fastrtps_cpp'
$env:ROS_DOMAIN_ID = [string]$DomainId
$env:FASTRTPS_DEFAULT_PROFILES_FILE = (Join-Path $localRoot 'fastdds.xml')
$env:PATH = (Join-Path $IsaacHome 'exts\isaacsim.ros2.core\jazzy\lib') + ';' + $env:PATH
Push-Location $IsaacHome
try {
    $arguments = @((Join-Path $localRoot 'run_ros_factory.py'), '--scene',
                   (Join-Path $localRoot 'factory.usda'), '--seconds', [string]$Seconds,
                   '--scan-cutoff-s', [string]$ScanCutoffS,
                   '--performance-report', (Join-Path $localRoot 'performance.json'))
    if ($NoCamera) { $arguments += '--no-camera' }
    if ($MotionBVH) { $arguments += '--motion-bvh' }
    if ($ProximityGuard) { $arguments += '--proximity-guard' }
    if ($TestLowBlocks) { $arguments += '--test-low-blocks' }
    if ($NoMovingCart) { $arguments += '--no-moving-cart' }
    if ($ViewportCapturePath) {
        $arguments += @('--viewport-capture', (Join-Path $localRoot 'viewport.png'),
                        '--viewport-capture-s', $ViewportCaptureS.ToString([Globalization.CultureInfo]::InvariantCulture))
    }
    & (Join-Path $IsaacHome 'python.bat') @arguments
    $status = $LASTEXITCODE
    if (Test-Path (Join-Path $localRoot 'performance.json')) {
        New-Item -ItemType Directory -Force -Path (Split-Path $ReportPath -Parent) | Out-Null
        Copy-Item (Join-Path $localRoot 'performance.json') $ReportPath -Force
    }
    if ($ViewportCapturePath -and (Test-Path (Join-Path $localRoot 'viewport.png'))) {
        Copy-Item (Join-Path $localRoot 'viewport.png') $ViewportCapturePath -Force
    }
    if ($status -ne 0) { throw "Sensor probe exited with $status" }
} finally {
    Pop-Location
    Remove-Item $localRoot -Recurse -Force -ErrorAction SilentlyContinue
}
