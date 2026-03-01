# WiLoR-mini ve chumpy kurulumu (chumpy build hatasini atlamak icin --no-build-isolation gerekli)
# Kullanim: .\scripts\install_wilor.ps1
# Once: pip install -r requirements.txt

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $projectRoot

Write-Host "0/3 wheel ve setuptools..." -ForegroundColor Cyan
pip install --upgrade wheel setuptools
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "1/3 Chumpy (--no-build-isolation ile)..." -ForegroundColor Cyan
pip install --no-build-isolation "git+https://github.com/mattloper/chumpy"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "2/3 WiLoR-mini..." -ForegroundColor Cyan
pip install "git+https://github.com/warmshao/WiLoR-mini"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "WiLoR-mini kuruldu." -ForegroundColor Green
