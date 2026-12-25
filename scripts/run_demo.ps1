# ANKH dashboard demo on Windows, from a fresh clone, in one command.
# Run from anywhere inside the repository:
#   powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
# What it does (each step is skipped when it is already done):
#   1. installs uv 0.13.9 if it is missing
#   2. installs Python 3.11 and the locked environment (CPU torch)
#   3. installs the dashboard packages (FastAPI, uvicorn)
#   4. downloads the 4 imaging-v1.0 weights into local\models (SHA-256 checked)
#   5. downloads the public ClinVar/TCGA genomics examples into local\genomics-public
#      (if this fails, e.g. no internet, the dashboard still starts with imaging only)
#   6. prepares local\demo-models (redone from scratch if an earlier run stopped half way,
#      or when the genomics examples were missing last time and are present now)
#   7. starts the dashboard on http://127.0.0.1:8000, loads the AI models in the
#      background, and opens the browser once the server answers
# Stop the server with Ctrl+C. Run the script again any time: finished steps are skipped.
# Options: -Port 8001   use another port
#          -Fresh       delete local\demo-models and prepare it again
param([int]$Port = 8000, [switch]$Fresh)
$ErrorActionPreference = 'Stop'

$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo
$env:PYTHONPATH = 'src'
$env:PYTHONUTF8 = '1'

function Step($text) { Write-Host ""; Write-Host "== $text ==" -ForegroundColor Cyan }
function Check($what) {
    # Stops the script with a clear message if the native command just run failed.
    # (Commands are called directly: PowerShell 5.1 mangles "--flags" passed through a function.)
    if ($LASTEXITCODE -ne 0) { throw "Step failed (exit code $LASTEXITCODE): $what" }
}

try {
    Step '1/7 uv'
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host 'uv not found; installing uv 0.13.9'
        Invoke-RestMethod https://astral.sh/uv/0.13.9/install.ps1 | Invoke-Expression
        $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    }
    uv --version
    Check 'uv --version'

    Step '2/7 Python 3.11 and locked environment (first time: several minutes)'
    uv python install 3.11
    Check 'uv python install 3.11'
    uv sync --locked
    Check 'uv sync --locked'

    Step '3/7 dashboard packages'
    uv pip install --python .venv -r src/dashboard/requirements.txt
    Check 'uv pip install --python .venv -r src/dashboard/requirements.txt'

    Step '4/7 model weights (about 115 MB the first time)'
    uv run --no-sync python -m vision.download_weights
    Check 'uv run --no-sync python -m vision.download_weights'

    Step '5/7 public genomics examples'
    $genomics = 'local\genomics-public'
    if (Test-Path "$genomics\clinvar_demo.vcf") {
        Write-Host "already in $genomics"
    } else {
        uv run --no-sync python -m genomics.acquire_public_demo --out-dir $genomics
        if ($LASTEXITCODE -ne 0) {
            # Not fatal: the mammogram part works without it. Run the script again later to retry.
            Write-Host 'WARNING: could not download the ClinVar examples (internet or NCBI problem).' -ForegroundColor Yellow
            Write-Host 'The dashboard will start without genomics. Run this script again later to retry.' -ForegroundColor Yellow
        }
    }

    Step '6/7 prepare the demo folder'
    $demo = 'local\demo-models'
    $redo = $Fresh -or -not (Test-Path "$demo\setup.json")
    if (-not $redo -and (Test-Path "$genomics\clinvar_demo.vcf")) {
        # Prepared earlier without genomics, and the examples are here now: prepare again.
        $redo = -not (Get-Content "$demo\setup.json" -Raw | ConvertFrom-Json).genomics_ready
    }
    if ($redo) {
        if (Test-Path $demo) { Remove-Item -Recurse -Force $demo }
        uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir $genomics --models-dir local/models --out $demo
        Check 'uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir $genomics --models-dir local/models --out $demo'
    } else {
        Write-Host "already prepared in $demo (use -Fresh to redo)"
    }

    Step "7/7 dashboard on http://127.0.0.1:$Port"
    $busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) { throw "Port $Port is already in use (is the dashboard already running in another window?). Close it, or run again with -Port 8001" }
    Write-Host 'The browser opens by itself. Pick a sample mammogram and VCF, then press Analyze case.'
    Write-Host 'The AI models load in the background (about a minute); the top bar shows when they are ready.'
    Write-Host 'Keep this window open. Press Ctrl+C here to stop the server.'
    # Open the browser only once the server answers (up to 2 minutes).
    Start-Job -ScriptBlock {
        param($p)
        for ($i = 0; $i -lt 120; $i++) {
            try { Invoke-WebRequest "http://127.0.0.1:$p/health" -UseBasicParsing -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 1 }
        }
        Start-Process "http://127.0.0.1:$p"
    } -ArgumentList $Port | Out-Null
    uv run --no-sync python -m dashboard.supervisor_demo serve --out $demo --port $Port
}
catch {
    Write-Host ""
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Fix the problem above, then run the same command again; finished steps are skipped.'
    exit 1
}
