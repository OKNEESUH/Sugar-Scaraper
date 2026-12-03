param(
    [Parameter(Mandatory = $true)][string]$AppDir,
    [Parameter(Mandatory = $true)][string]$UvExe
)

$ErrorActionPreference = "Stop"
$logPath = Join-Path $AppDir "setup.log"
try { Start-Transcript -Path $logPath -Force | Out-Null } catch { }

try {
    $appSource = Join-Path $AppDir "app"
    $venv = Join-Path $AppDir "venv"
    $pythonDir = Join-Path $AppDir "python"
    $cacheDir = Join-Path $AppDir "cache"
    $marker = Join-Path $AppDir "setup-ok.txt"

    if (Test-Path $marker) { Remove-Item -Force $marker }

    $env:UV_PYTHON_INSTALL_DIR = $pythonDir
    $env:UV_CACHE_DIR = $cacheDir
    $env:UV_NO_MODIFY_PATH = "1"

    foreach ($path in @($venv, $pythonDir, $cacheDir)) {
        if (Test-Path $path) { Remove-Item -Recurse -Force $path }
    }

    & $UvExe python install 3.12
    if ($LASTEXITCODE -ne 0) { throw "uv python install failed with exit code $LASTEXITCODE" }

    & $UvExe venv --python 3.12 --python-preference only-managed $venv
    if ($LASTEXITCODE -ne 0) { throw "uv venv failed with exit code $LASTEXITCODE" }

    $python = Join-Path $venv "Scripts\python.exe"
    & $UvExe pip install --python $python $appSource
    if ($LASTEXITCODE -ne 0) { throw "uv pip install failed with exit code $LASTEXITCODE" }

    & $python -c "import tkinter"
    if ($LASTEXITCODE -ne 0) { throw "The Python runtime is missing tkinter." }

    $pythonw = Join-Path $venv "Scripts\pythonw.exe"
    if (-not (Test-Path $pythonw)) { throw "pythonw.exe was not created." }

    & $python -m playwright install firefox
    if ($LASTEXITCODE -ne 0) { throw "playwright install failed with exit code $LASTEXITCODE" }

    $gui = Join-Path $venv "Scripts\sugar-gui.exe"
    if (-not (Test-Path $gui)) { throw "sugar-gui.exe was not created" }

    "ok $(Get-Date -Format o)" | Set-Content -Path $marker -Encoding UTF8
    Remove-Item -Recurse -Force $cacheDir -ErrorAction SilentlyContinue
} catch {
    Write-Error $_
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}

try { Stop-Transcript | Out-Null } catch { }
exit 0
