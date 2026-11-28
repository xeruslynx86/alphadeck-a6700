$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$stamp = Get-Date -Format "yyyyMMddTHHmmssZ"
$out = "workspace\snapshots\fdat_$stamp.bin"
New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
.\.venv\Scripts\python tools\vendor\decrypt_fdat.py BODYDATA.DAT $out
Write-Host "Wrote $out"