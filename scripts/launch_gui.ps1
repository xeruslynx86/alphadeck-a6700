$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install -q -e .

$env:PYTHONUNBUFFERED = "1"
.\.venv\Scripts\python.exe -u -m a6700fw.gui
