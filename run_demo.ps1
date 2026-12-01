$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONUTF8 = "1"

# Launch the Isaac Sim ADCS viewport demo with Isaac's own Python in .venv-isaac
# (pip isaacsim), not the uv project env.

function Write-Step {
    param([string]$Message)
    Write-Host "[run_demo] $Message" -ForegroundColor Cyan
}

function Write-Warn {
    param([string]$Message)
    Write-Host "[run_demo] $Message" -ForegroundColor Yellow
}

$venv = $env:ISAAC_VENV
if ([string]::IsNullOrWhiteSpace($venv)) {
    $venv = Join-Path $PSScriptRoot ".venv-isaac"
} elseif (-not [System.IO.Path]::IsPathRooted($venv)) {
    $venv = Join-Path $PSScriptRoot $venv
}
$py = Join-Path $venv "Scripts\python.exe"

if (-not (Test-Path -LiteralPath $py)) {
    Write-Host "[run_demo] Isaac venv not found at $venv. Run .\install.ps1 first." -ForegroundColor Red
    exit 1
}

if ([string]::IsNullOrEmpty($env:OMNI_KIT_ACCEPT_EULA)) { $env:OMNI_KIT_ACCEPT_EULA = "YES" }
if ([string]::IsNullOrEmpty($env:NVIDIA_DRIVER_CAPABILITIES)) { $env:NVIDIA_DRIVER_CAPABILITIES = "all" }

$pythonPathParts = @(
    (Join-Path $PSScriptRoot "src"),
    $PSScriptRoot
)
if (-not [string]::IsNullOrEmpty($env:PYTHONPATH)) { $pythonPathParts += $env:PYTHONPATH }
$env:PYTHONPATH = ($pythonPathParts -join ";")

$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($null -ne $smi) {
    & nvidia-smi -L
    if ($LASTEXITCODE -ne 0) { Write-Warn "nvidia-smi -L failed (exit $LASTEXITCODE); continuing." }
} else {
    Write-Warn "nvidia-smi not found; Isaac Sim needs an NVIDIA GPU and driver."
}

$wantsRecord = $false
foreach ($arg in $args) {
    if ([string]$arg -match '^--record(=|$)') { $wantsRecord = $true }
}
if ($wantsRecord) {
    $ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($null -eq $ffmpeg) {
        Write-Warn "ffmpeg is not on PATH. --record keeps the PNG frames, but the mp4 will not be produced."
    }
}

Write-Step "class keys: D S A modes | 1-3 T disturbance | C 7-0 camera | Esc reset | M more"
Write-Step "professor: .\run_demo.ps1 --livestream   or   .\run_demo.ps1 --record"
Write-Step "auto sequence: about 30 s detumble, then sun pointing (A resumes)"

& $py (Join-Path $PSScriptRoot "isaac\run_adcs_demo.py") @args
exit $LASTEXITCODE
