param(
    [string]$InnoCompiler = ""
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$vendor = Join-Path $here "vendor"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

$uv = Join-Path $vendor "uv.exe"
if (-not (Test-Path $uv)) {
    Write-Host "Downloading uv.exe..."
    $zip = Join-Path $env:TEMP "uv-windows.zip"
    Invoke-WebRequest -Uri "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" -OutFile $zip
    $extract = Join-Path $env:TEMP "uv-windows"
    if (Test-Path $extract) { Remove-Item -Recurse -Force $extract }
    Expand-Archive -Path $zip -DestinationPath $extract -Force
    $found = Get-ChildItem -Path $extract -Filter "uv.exe" -Recurse | Select-Object -First 1
    if (-not $found) { throw "uv.exe was not found in the downloaded archive." }
    Copy-Item $found.FullName $uv -Force
}

if (-not $InnoCompiler) {
    $candidates = @()
    if ($env:LOCALAPPDATA) { $candidates += Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe" }
    if (${env:ProgramFiles(x86)}) { $candidates += Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe" }
    if ($env:ProgramFiles) { $candidates += Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe" }
    $InnoCompiler = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}

if (-not $InnoCompiler -or -not (Test-Path $InnoCompiler)) {
    throw "Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php and rerun."
}

$script = Join-Path $here "sugarScraper.iss"
Write-Host "Compiling $script"
& $InnoCompiler $script
if ($LASTEXITCODE -ne 0) { throw "ISCC failed with exit code $LASTEXITCODE" }

$setup = Join-Path $here "output\sugarScraper-Setup.exe"
if (-not (Test-Path $setup)) { throw "Installer was not created." }
$size = (Get-Item $setup).Length / 1MB
Write-Host ("Built {0} ({1:N1} MB)" -f $setup, $size)
