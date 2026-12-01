param(
    [switch]$SkipIsaac,
    [switch]$SkipLongPaths,
    [string]$IsaacSimVersion = "",
    [string]$BskVersion = ""
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

# Two Pythons on purpose, same as install.sh:
#   uv sync              -> repo .venv (fallback, tests, record; .python-version)
#   .venv-isaac with pip -> Isaac Sim 4.5's own CPython 3.10 (isaacsim is not a uv dep)

function Write-Step {
    param([string]$Message)
    Write-Host "[install] $Message" -ForegroundColor Cyan
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[install] $Message" -ForegroundColor Yellow
}

function Die {
    param([string]$Message)
    Write-Host "[install] $Message" -ForegroundColor Red
    exit 1
}

function Test-IsWindows {
    return ([System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT)
}

function Test-IsAdmin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object -TypeName Security.Principal.WindowsPrincipal -ArgumentList $identity
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Enable-LongPathSupport {
    $regPath = "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem"
    $current = 0
    try {
        $item = Get-ItemProperty -Path $regPath -Name "LongPathsEnabled" -ErrorAction Stop
        if ($null -ne $item.LongPathsEnabled) { $current = [int]$item.LongPathsEnabled }
    } catch {
        $current = 0
    }
    if ($current -eq 1) {
        Write-Step "Windows long path support is already enabled."
        return
    }

    Write-Step "Enabling Windows long path support (needs administrator)."
    $enabled = $false
    try {
        if (Test-IsAdmin) {
            Set-ItemProperty -Path $regPath -Name "LongPathsEnabled" -Value 1 -Type DWord -ErrorAction Stop
            $enabled = $true
        } else {
            $regScript = "Set-ItemProperty -Path '$regPath' -Name 'LongPathsEnabled' -Value 1 -Type DWord"
            $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($regScript))
            $proc = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encoded) -Verb RunAs -Wait -PassThru
            if ($null -ne $proc -and $proc.ExitCode -eq 0) { $enabled = $true }
        }
    } catch {
        Write-Warn "Could not enable long paths automatically: $($_.Exception.Message)"
    }

    if (-not $enabled) {
        Write-Warn "Enable it manually from an elevated PowerShell, then reboot:"
        Write-Host "  Set-ItemProperty -Path '$regPath' -Name 'LongPathsEnabled' -Value 1 -Type DWord"
        return
    }

    $after = 0
    try {
        $item = Get-ItemProperty -Path $regPath -Name "LongPathsEnabled" -ErrorAction Stop
        if ($null -ne $item.LongPathsEnabled) { $after = [int]$item.LongPathsEnabled }
    } catch {
        $after = 0
    }
    if ($after -eq 1) {
        Write-Step "Long path support enabled. Restart Windows (or at least the terminal) before installing Isaac Sim."
    } else {
        Write-Warn "Long path support still reads as disabled. Enable it manually from an elevated PowerShell:"
        Write-Host "  Set-ItemProperty -Path '$regPath' -Name 'LongPathsEnabled' -Value 1 -Type DWord"
    }
}

function Resolve-Uv {
    $cmd = Get-Command uv -ErrorAction SilentlyContinue
    if ($null -ne $cmd) {
        if (-not [string]::IsNullOrEmpty($cmd.Source)) { return $cmd.Source }
        return $cmd.Name
    }
    $localUv = Join-Path $HOME ".local\bin\uv.exe"
    if (Test-Path -LiteralPath $localUv) { return $localUv }
    $cargoUv = Join-Path $HOME ".cargo\bin\uv.exe"
    if (Test-Path -LiteralPath $cargoUv) { return $cargoUv }
    return $null
}

if ([string]::IsNullOrWhiteSpace($IsaacSimVersion)) {
    if (-not [string]::IsNullOrEmpty($env:ISAAC_SIM_VERSION)) {
        $IsaacSimVersion = $env:ISAAC_SIM_VERSION
    } else {
        $IsaacSimVersion = "4.5.0"
    }
}
if ([string]::IsNullOrWhiteSpace($BskVersion)) {
    if (-not [string]::IsNullOrEmpty($env:BSK_VERSION)) {
        $BskVersion = $env:BSK_VERSION
    } else {
        $BskVersion = "2.12.2"
    }
}

if ([string]::IsNullOrEmpty($env:OMNI_KIT_ACCEPT_EULA)) { $env:OMNI_KIT_ACCEPT_EULA = "YES" }
if ([string]::IsNullOrEmpty($env:NVIDIA_DRIVER_CAPABILITIES)) { $env:NVIDIA_DRIVER_CAPABILITIES = "all" }

Write-Step "ADCS CubeSat 2U - Isaac Sim $IsaacSimVersion (own Python 3.10) + uv (repo)"
Write-Step "folder: $PSScriptRoot"

$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($null -ne $smi) {
    & nvidia-smi -L
    if ($LASTEXITCODE -ne 0) { Write-Warn "nvidia-smi -L failed (exit $LASTEXITCODE)." }
    & nvidia-smi "--query-gpu=name,memory.total,driver_version" "--format=csv,noheader"
    if ($LASTEXITCODE -ne 0) { Write-Warn "nvidia-smi GPU query failed (exit $LASTEXITCODE)." }
} else {
    Write-Warn "nvidia-smi not found. Isaac Sim needs an NVIDIA GPU and driver."
    Write-Warn "The numpy/WebGL fallback (.\run_fallback.ps1) runs without a GPU."
}

if (-not $SkipIsaac -and -not $SkipLongPaths) {
    if (Test-IsWindows) {
        Enable-LongPathSupport
    }
}

# Get-PSDrive.Free is null on some providers; never let this check abort the install.
try {
    $driveName = (Get-Item -LiteralPath $PSScriptRoot -ErrorAction Stop).PSDrive.Name
    $drive = Get-PSDrive -Name $driveName -ErrorAction Stop
    if ($null -ne $drive.Free) {
        $freeGb = [math]::Round($drive.Free / 1GB, 1)
        if ($freeGb -lt 35) {
            Write-Warn "Only $freeGb GB free on ${driveName}: Isaac Sim and its caches want about 40 GB. Continuing."
        } else {
            Write-Step "Free disk on ${driveName}: $freeGb GB"
        }
    }
} catch {
    Write-Warn "Could not check free disk space; continuing."
}

$uv = Resolve-Uv
if ($null -eq $uv) {
    Write-Step "Installing uv from https://astral.sh/uv"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if ($LASTEXITCODE -ne 0) { Write-Warn "The uv installer exited with code $LASTEXITCODE." }
    $uv = Resolve-Uv
}
if ($null -eq $uv) {
    Die "uv is still not available. Open a new terminal and rerun .\install.ps1, or install uv manually: irm https://astral.sh/uv/install.ps1 | iex"
}

$uvVersion = & $uv --version
if ($LASTEXITCODE -ne 0) { Die "uv --version failed (exit $LASTEXITCODE)." }
Write-Step "uv $uvVersion"

$pythonVersionFile = Join-Path $PSScriptRoot ".python-version"
if (-not (Test-Path -LiteralPath $pythonVersionFile)) { Die ".python-version not found in $PSScriptRoot." }
$PyVer = ((Get-Content -LiteralPath $pythonVersionFile -Raw) -replace "\s", "")
if ([string]::IsNullOrEmpty($PyVer)) { Die ".python-version is empty." }

Write-Step "uv python install $PyVer (needed when python-downloads is manual)"
& $uv python install $PyVer
if ($LASTEXITCODE -ne 0) { Die "uv python install $PyVer failed (exit $LASTEXITCODE)." }

Write-Step "uv sync - Python $PyVer (fallback, tests, record)"
& $uv sync
if ($LASTEXITCODE -ne 0) {
    Write-Warn "uv sync with Basilisk failed; retrying without bsk (in-repo PD controller)."
    & $uv sync --no-install-package bsk
    if ($LASTEXITCODE -ne 0) { Die "uv sync failed (exit $LASTEXITCODE)." }
}

if ($SkipIsaac) {
    Write-Step "Skipping Isaac Sim (-SkipIsaac)."
    Write-Step "Next steps:"
    Write-Host "  .\run_fallback.ps1"
    Write-Host "  uv run --no-sync python tests\test_controller.py"
    exit 0
}

$venv = $env:ISAAC_VENV
if ([string]::IsNullOrWhiteSpace($venv)) {
    $venv = Join-Path $PSScriptRoot ".venv-isaac"
} elseif (-not [System.IO.Path]::IsPathRooted($venv)) {
    $venv = Join-Path $PSScriptRoot $venv
}
$py = Join-Path $venv "Scripts\python.exe"

if (-not (Test-Path -LiteralPath $py)) {
    Write-Step "Provisioning CPython 3.10 for Isaac Sim in $venv"
    & $uv python install 3.10
    if ($LASTEXITCODE -ne 0) { Write-Warn "uv python install 3.10 failed (exit $LASTEXITCODE)." }

    & $uv venv --python 3.10 --seed $venv
    if ($LASTEXITCODE -ne 0) { Write-Warn "uv venv failed (exit $LASTEXITCODE); trying the py launcher." }

    if (-not (Test-Path -LiteralPath $py)) {
        $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
        if ($null -eq $pyLauncher) {
            Write-Warn "The Python py launcher was not found."
        } else {
            & py -3.10 -m venv $venv
            if ($LASTEXITCODE -ne 0) { Write-Warn "py -3.10 -m venv failed (exit $LASTEXITCODE)." }
        }
    }

    if (-not (Test-Path -LiteralPath $py)) {
        Die "Could not create the Isaac venv at $venv. Install Python 3.10 and retry (Isaac Sim 4.x does not run on 3.11/3.12)."
    }
}

$isaacPyVersion = & $py -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { Die "Failed to query Python at $py (exit $LASTEXITCODE)." }
$isaacPyVersion = ([string]$isaacPyVersion).Trim()
if ($isaacPyVersion -ne "3.10") {
    Die "Isaac Sim 4.5 needs Python 3.10 in this venv; found $isaacPyVersion at $py."
}
Write-Step "Isaac Python: $isaacPyVersion ($py)"

& $py -m pip install --upgrade pip wheel setuptools
if ($LASTEXITCODE -ne 0) { Die "pip/setuptools upgrade failed (exit $LASTEXITCODE)." }

Write-Step "pip install isaacsim[all,extscache]==$IsaacSimVersion (Isaac Python, not uv)"
& $py -m pip install "isaacsim[all,extscache]==$IsaacSimVersion" --extra-index-url https://pypi.nvidia.com
if ($LASTEXITCODE -ne 0) { Die "isaacsim $IsaacSimVersion install failed (exit $LASTEXITCODE)." }

Write-Step "pip install numpy/matplotlib/pillow in the Isaac Python"
& $py -m pip install "numpy>=1.26,<2.3" "matplotlib>=3.8" "pillow>=10.0"
if ($LASTEXITCODE -ne 0) { Die "numpy/matplotlib/pillow install failed (exit $LASTEXITCODE)." }

Write-Step "pip install bsk==$BskVersion"
& $py -m pip install "bsk==$BskVersion"
if ($LASTEXITCODE -ne 0) {
    Write-Warn "pip install bsk==$BskVersion failed in the Isaac Python (numpy/protobuf conflict is typical)."
    Write-Warn "The demo will use the in-repo PD controller."
}

$isaacImport = & $py -c "import isaacsim; print('isaacsim', getattr(isaacsim, '__file__', 'ok'))"
if ($LASTEXITCODE -ne 0) { Die "isaacsim does not import in $venv." }
Write-Step ([string]$isaacImport)

Write-Step "Done. Next steps:"
Write-Host "  .\run_demo.ps1"
Write-Host "  .\run_demo.ps1 --record"
Write-Host "  .\run_demo.ps1 --livestream"
Write-Host "  .\run_fallback.ps1"
Write-Host "  uv run --no-sync python tests\test_controller.py"
