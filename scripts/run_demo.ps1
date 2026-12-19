# ANKH dashboard demo on Windows, from a fresh clone, in one command.
# Run from anywhere inside the repository:
#   powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
# What it does (each step is skipped when it is already done):
#   1. installs uv 0.13.9 if it is missing
#   2. installs Python 3.11 and the locked environment (CPU torch)
#   3. installs the dashboard packages (FastAPI, uvicorn)
#   4. downloads the 3 imaging-v1.0 weights into local\models (SHA-256 checked)
#   5. downloads the public ClinVar/TCGA genomics examples into local\genomics-public
#   6. prepares local\demo-models (redone from scratch if an earlier run stopped half way)
#   7. starts the dashboard on http://127.0.0.1:8000 and opens the browser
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
    if (Test-Path "$genomics\*") {
        Write-Host "already in $genomics"
    } else {
        uv run --no-sync python -m genomics.acquire_public_demo --out-dir $genomics
        Check 'uv run --no-sync python -m genomics.acquire_public_demo --out-dir $genomics'
    }

    Step '6/7 prepare the demo folder'
    $demo = 'local\demo-models'
    if ($Fresh -or -not (Test-Path "$demo\setup.json")) {
        if (Test-Path $demo) { Remove-Item -Recurse -Force $demo }
        uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir $genomics --models-dir local/models --out $demo
        Check 'uv run --no-sync python -m dashboard.supervisor_demo prepare --genomics-dir $genomics --models-dir local/models --out $demo'
    } else {
        Write-Host "already prepared in $demo (use -Fresh to redo)"
    }

    Step "7/7 dashboard on http://127.0.0.1:$Port"
    Write-Host 'Upload the sample mammograms in docs\demo\. The first upload loads the models and can take about a minute.'
    Write-Host 'Press Ctrl+C here to stop the server.'
    Start-Job -ScriptBlock { param($p) Start-Sleep 8; Start-Process "http://127.0.0.1:$p" } -ArgumentList $Port | Out-Null
    uv run --no-sync python -m dashboard.supervisor_demo serve --out $demo --port $Port
}
catch {
    Write-Host ""
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'Fix the problem above, then run the same command again; finished steps are skipped.'
    exit 1
}
