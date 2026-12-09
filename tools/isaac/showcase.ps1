param(
    [string]$IsaacHome = (Join-Path ([Environment]::GetFolderPath('Desktop')) 'isaac-sim-standalone-6.2.0-windows-x86_64'),
    [int]$Width = 1920,
    [int]$Height = 1080
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$output = Join-Path $repo 'build\closure\showcase'
$local = Join-Path $env:TEMP ("smartdrive-showcase-" + $PID)
$python = Join-Path $IsaacHome 'python.bat'
if (-not (Test-Path $python)) { throw "Isaac Sim Python launcher missing: $python" }
New-Item -ItemType Directory -Force -Path $local, $output | Out-Null
Copy-Item (Join-Path $repo 'assets\isaac\factory.usda') $local
Copy-Item (Join-Path $repo 'assets\isaac\robot') $local -Recurse
Copy-Item (Join-Path $PSScriptRoot 'showcase.py') $local
Push-Location $IsaacHome
try {
    & $python (Join-Path $local 'showcase.py') --scene (Join-Path $local 'factory.usda') `
        --output (Join-Path $local 'renders') --width $Width --height $Height
    $status = $LASTEXITCODE
    if (Test-Path (Join-Path $local 'renders')) {
        Copy-Item (Join-Path $local 'renders\*') $output -Force
    }
    if ($status -ne 0 -or -not (Test-Path (Join-Path $local 'renders\showcase.json'))) {
        throw "Showcase capture failed (exit $status)"
    }
    $sceneOutput = Join-Path $output 'scene'
    New-Item -ItemType Directory -Force -Path $sceneOutput | Out-Null
    foreach ($name in @('showcase.usda', 'showcase-wordmark.png', 'factory.usda', 'robot')) {
        Copy-Item (Join-Path $local $name) $sceneOutput -Recurse -Force
    }
} finally {
    Pop-Location
    Remove-Item $local -Recurse -Force -ErrorAction SilentlyContinue
}
