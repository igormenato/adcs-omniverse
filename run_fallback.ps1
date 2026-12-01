param(
    [string]$BindHost = "",
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = "1"

# Numpy + WebGL fallback (no NVIDIA GPU / no Isaac): serves the class HUD in a browser.
# Uses the uv project env (.python-version), not Isaac's .venv-isaac.

function Write-Step {
    param([string]$Message)
    Write-Host "[fallback] $Message" -ForegroundColor Cyan
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[fallback] $Message" -ForegroundColor Yellow
}

function Die {
    param([string]$Message)
    Write-Host "[fallback] $Message" -ForegroundColor Red
    exit 1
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

if ([string]::IsNullOrEmpty($BindHost)) {
    if (-not [string]::IsNullOrEmpty($env:HOST)) {
        $BindHost = $env:HOST
    } else {
        $BindHost = "127.0.0.1"
    }
}
if ($Port -eq 0) {
    if (-not [string]::IsNullOrEmpty($env:PORT)) {
        $Port = [int]$env:PORT
    } else {
        $Port = 8060
    }
}

$uv = Resolve-Uv
if ($null -eq $uv) {
    Die "uv not found. Run .\install.ps1 first, or install uv: irm https://astral.sh/uv/install.ps1 | iex"
}

$src = Join-Path $PSScriptRoot "src"
if ([string]::IsNullOrEmpty($env:PYTHONPATH)) {
    $env:PYTHONPATH = $src
} else {
    $env:PYTHONPATH = "$src;$($env:PYTHONPATH)"
}

$pythonVersionFile = Join-Path $PSScriptRoot ".python-version"
if (-not (Test-Path -LiteralPath $pythonVersionFile)) { Die ".python-version not found in $PSScriptRoot." }
$PyVer = ((Get-Content -LiteralPath $pythonVersionFile -Raw) -replace "\s", "")
if ([string]::IsNullOrEmpty($PyVer)) { Die ".python-version is empty." }

Write-Step "uv python install $PyVer (needed when python-downloads is manual)"
& $uv python install $PyVer
if ($LASTEXITCODE -ne 0) { Die "uv python install $PyVer failed (exit $LASTEXITCODE)." }

Write-Step "uv sync (repo Python; Isaac Sim is not involved)"
& $uv sync
if ($LASTEXITCODE -ne 0) {
    Write-Warn "uv sync with Basilisk failed; retrying without bsk (in-repo PD controller)."
    & $uv sync --no-install-package bsk
    if ($LASTEXITCODE -ne 0) { Die "uv sync failed (exit $LASTEXITCODE)." }
}

Write-Step "FSW: Basilisk if bsk is available, otherwise the in-repo PD controller"
Write-Step "http://${BindHost}:${Port}/"
Write-Step "class keys: D S A modes | 1-3 T disturbance | C 7-0 camera | Esc reset | M more"

$serveArgs = @()
if ($null -ne $args -and $args.Count -gt 0) { $serveArgs += $args }
$serveArgs += @("--host", $BindHost, "--port", [string]$Port)

# The explicit sync above already converged the env; --no-sync keeps uv from
# retrying the bsk install that the fallback path deliberately skipped.
& $uv run --no-sync python (Join-Path $PSScriptRoot "fallback\serve.py") @serveArgs
exit $LASTEXITCODE
