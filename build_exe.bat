@echo off
REM RemoteCam exe derleme - proje kokunde calistir: build_exe.bat
setlocal
cd /d "%~dp0"

echo PyInstaller kontrol ediliyor...
python -c "import PyInstaller" 2>nul || (
    echo PyInstaller yok. Yukleniyor: pip install pyinstaller
    pip install pyinstaller
)

echo.
echo Derleme basliyor (birkac dakika surebilir)...
python -m PyInstaller --noconfirm RemoteCam.spec

if exist "dist\RemoteCam.exe" (
    echo.
    echo [OK] Exe hazir: dist\RemoteCam.exe
    echo Cift tiklayarak calistirabilirsin.
) else (
    echo.
    echo [HATA] dist\RemoteCam.exe olusturulamadi. Yukaridaki hatalari kontrol et.
    exit /b 1
)
endlocal
