# RemoteCam - PyInstaller ile tek exe oluşturma
# Kullanım: .\scripts\build_exe.ps1
# Not: MediaPipe hand_landmarker modeli ilk çalıştırmada indirilir.

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location $projectRoot

pip install pyinstaller
pyinstaller --noconfirm --onefile --console `
  --name RemoteCam `
  -m app.main
