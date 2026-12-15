@echo off
cd /d "%~dp0"
if exist RoR2Companion.exe (start "" "%~dp0RoR2Companion.exe" & exit /b 0)
where py >nul 2>&1
if not errorlevel 1 (py -3 app.py) else (python app.py)
if errorlevel 1 pause
