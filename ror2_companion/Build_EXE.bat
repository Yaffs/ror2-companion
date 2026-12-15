@echo off
cd /d "%~dp0"
py -3 -m pip install pyinstaller==6.16.0 -r requirements.txt
if errorlevel 1 goto fail
set ICON=
if exist RoR2Companion.ico set ICON=--icon=RoR2Companion.ico --add-data=RoR2Companion.ico;.
py -3 -m PyInstaller %ICON% --noconfirm --onefile --windowed --hidden-import=pystray._win32 --name RoR2Companion app.py
if errorlevel 1 goto fail
copy /y Install_Bridge.bat dist\Install_Bridge.bat >nul
xcopy /e /i /y bridge dist\bridge >nul
echo EXE: dist\RoR2Companion.exe
pause
exit /b 0
:fail
echo Build failed. Install Python for Windows first.
pause
exit /b 1
