param(
    [Parameter(Mandatory = $true)][string]$AppDir
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$logPath = Join-Path $AppDir "setup.log"
try { Start-Transcript -Path $logPath -Force | Out-Null } catch { }

try {
    $appSource = Join-Path $AppDir "app"
    $venv = Join-Path $AppDir "venv"
    $pythonDir = Join-Path $AppDir "python"
    $cacheDir = Join-Path $AppDir "cache"
    $marker = Join-Path $AppDir "setup-ok.txt"

    if (Test-Path $marker) { Remove-Item -Force $marker }
    foreach ($path in @($venv, $pythonDir, $cacheDir)) {
        if (Test-Path $path) { Remove-Item -Recurse -Force $path }
    }

    $pythonVersion = "3.12.8"
    $pythonInstaller = Join-Path $cacheDir "python-$pythonVersion-amd64.exe"
    $pythonUrl = "https://www.python.org/ftp/python/$pythonVersion/python-$pythonVersion-amd64.exe"
    New-Item -ItemType Directory -Force -Path $cacheDir | Out-Null

    Write-Host "Downloading Python $pythonVersion from $pythonUrl"
    Invoke-WebRequest -Uri $pythonUrl -OutFile $pythonInstaller -UseBasicParsing

    Write-Host "Installing Python $pythonVersion to $pythonDir"
    $installArgs = "/quiet InstallAllUsers=0 TargetDir=`"$pythonDir`" Include_pip=1 Include_tcltk=1 Include_launcher=0 InstallLauncherAllUsers=0 PrependPath=0 AppendPath=0 Shortcuts=0 AssociateFiles=0 Include_test=0 Include_doc=0"
    $process = Start-Process -FilePath $pythonInstaller -ArgumentList $installArgs -Wait -PassThru
    if ($process.ExitCode -notin @(0, 3010)) {
        throw "Python installer failed with exit code $($process.ExitCode)"
    }

    $python = Join-Path $pythonDir "python.exe"
    if (-not (Test-Path $python)) { throw "Python was not installed at $pythonDir" }

    & $python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed with exit code $LASTEXITCODE" }

    $venvPython = Join-Path $venv "Scripts\python.exe"
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed with exit code $LASTEXITCODE" }

    & $venvPython -m pip install $appSource
    if ($LASTEXITCODE -ne 0) { throw "pip install failed with exit code $LASTEXITCODE" }

    & $venvPython -c "import tkinter"
    if ($LASTEXITCODE -ne 0) { throw "The Python runtime is missing tkinter." }

    $pythonw = Join-Path $venv "Scripts\pythonw.exe"
    if (-not (Test-Path $pythonw)) { throw "pythonw.exe was not created." }

    & $venvPython -m playwright install firefox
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
