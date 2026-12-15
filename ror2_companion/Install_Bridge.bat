@echo off
cd /d "%~dp0"
echo Close the game before installing. Requires .NET SDK and BepInEx 5.
set /p "GAME=Game folder (contains Risk of Rain 2_Data): "
set /p "BEP=BepInEx folder (game or mod manager profile): "
set "GAME=%GAME:"=%"
set "BEP=%BEP:"=%"
if not exist "%GAME%\Risk of Rain 2_Data\Managed\RoR2.dll" goto fail
if not exist "%BEP%\core\BepInEx.dll" goto fail
if not exist "%GAME%\Risk of Rain 2_Data\Managed\com.unity.multiplayer-hlapi.Runtime.dll" (
    echo Missing game networking DLL: com.unity.multiplayer-hlapi.Runtime.dll
    goto fail
)
if exist "bridge\obj" rmdir /s /q "bridge\obj"
if exist "bridge\bin" rmdir /s /q "bridge\bin"
if not exist "%LOCALAPPDATA%\Yaffs\RoR2Companion" mkdir "%LOCALAPPDATA%\Yaffs\RoR2Companion"
echo Building bridge v0.2.17...
dotnet build bridge\Bridge.csproj -c Release "-p:GameRoot=%GAME%" "-p:BepRoot=%BEP%" > "%LOCALAPPDATA%\Yaffs\RoR2Companion\bridge-build.log" 2>&1
set "BUILD_RESULT=%ERRORLEVEL%"
type "%LOCALAPPDATA%\Yaffs\RoR2Companion\bridge-build.log"
if not "%BUILD_RESULT%"=="0" goto fail
mkdir "%BEP%\plugins\YaffsCompanion" 2>nul
copy /y "bridge\bin\Release\netstandard2.1\YaffsRoR2Bridge.dll" "%BEP%\plugins\YaffsCompanion\" || goto fail
fc /b "bridge\bin\Release\netstandard2.1\YaffsRoR2Bridge.dll" "%BEP%\plugins\YaffsCompanion\YaffsRoR2Bridge.dll" >nul || goto fail
echo Bridge v0.2.17 installed and file copy verified. Launch the modded game.
pause
exit /b 0
:fail
echo Installation failed. Check paths, SDK, and build output.
pause
exit /b 1
