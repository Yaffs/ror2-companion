@echo off
cd /d "%~dp0"
py -3 -m pip install pyinstaller
if errorlevel 1 goto fail
py -3 -m PyInstaller --noconfirm --onefile --windowed --name RoR2Companion app.py
if errorlevel 1 goto fail
echo EXE: dist\RoR2Companion.exe
pause
exit /b 0
:fail
echo Build failed. Install Python for Windows first.
pause
exit /b 1
