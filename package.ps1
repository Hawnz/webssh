# package.ps1
# Package front-end and back-end code into zip files
# Front-end will be rebuilt; back-end cache files will be cleaned
# Dependencies (node_modules / .venv) and runtime data (recordings) are excluded

param(
    [string]$OutputDir = "dist_packages"
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$FrontDir = Join-Path $RootDir "front"
$BackendDir = Join-Path $RootDir "backend"
$OutDir = Join-Path $RootDir $OutputDir

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

# 1. Build front-end
Write-Step "Building front-end..."
Set-Location $FrontDir
if (Test-Path "node_modules") {
    pnpm build
}
else {
    Write-Host "node_modules not found, skipping build. Run 'pnpm install' in front directory first." -ForegroundColor Yellow
}

# 2. Clean back-end cache
Write-Step "Cleaning back-end cache files..."
Set-Location $BackendDir
Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Get-ChildItem -Recurse -File -Include "*.pyc", "*.pyo", ".DS_Store" | Remove-Item -Force

# 3. Prepare output directory
Write-Step "Preparing output directory: $OutDir"
if (Test-Path $OutDir) {
    Remove-Item $OutDir -Recurse -Force
}
New-Item -ItemType Directory -Path $OutDir | Out-Null

Add-Type -AssemblyName System.IO.Compression.FileSystem

function New-ZipFromDirectory {
    param(
        [string]$SourceDir,
        [string]$ZipPath
    )
    if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
    [System.IO.Compression.ZipFile]::CreateFromDirectory($SourceDir, $ZipPath, "Optimal", $false)
}

# 4. Package front-end (只打包编译产物 dist)
Write-Step "Packaging front-end build output..."
$FrontZip = Join-Path $OutDir "front.zip"
$FrontDist = Join-Path $FrontDir "dist"
if (-not (Test-Path $FrontDist)) {
    throw "Front-end dist directory not found. Build may have failed."
}
$TempFront = Join-Path $OutDir "_temp_front"
if (Test-Path $TempFront) { Remove-Item $TempFront -Recurse -Force }
Copy-Item -Path $FrontDist -Destination $TempFront -Recurse -Force
New-ZipFromDirectory -SourceDir $TempFront -ZipPath $FrontZip
Remove-Item $TempFront -Recurse -Force

# 5. Package back-end (exclude .venv / recordings / __pycache__ / .git)
Write-Step "Packaging back-end code..."
$BackendZip = Join-Path $OutDir "backend.zip"
$TempBackend = Join-Path $OutDir "_temp_backend"
if (Test-Path $TempBackend) { Remove-Item $TempBackend -Recurse -Force }
Copy-Item -Path $BackendDir -Destination $TempBackend -Recurse -Force

$ExcludeBackend = @(".venv", "recordings", "__pycache__", ".git")
foreach ($name in $ExcludeBackend) {
    $path = Join-Path $TempBackend $name
    if (Test-Path $path) { Remove-Item $path -Recurse -Force }
}
Get-ChildItem -Path $TempBackend -Recurse -Include "*.pyc", "*.pyo" | Remove-Item -Force
New-ZipFromDirectory -SourceDir $TempBackend -ZipPath $BackendZip
Remove-Item $TempBackend -Recurse -Force

# 6. Done
Write-Step "Packaging complete"
Write-Host "Output files:"
Write-Host "  - $FrontZip" -ForegroundColor Green
Write-Host "  - $BackendZip" -ForegroundColor Green

Set-Location $RootDir
