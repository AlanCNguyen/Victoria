@echo off
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
if not defined UE_ROOT set "UE_ROOT=D:\Games\UE_5.9"
echo Close the Victoria editor before running this installer.
call "%UE_ROOT%\Engine\Build\BatchFiles\Build.bat" VictoriaEditor Win64 Development "%ROOT%\Victoria.uproject" -waitmutex
if errorlevel 1 exit /b 1
"%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "%ROOT%\Victoria.uproject" -run=pythonscript -script="%ROOT%\Tools\InstallWeaponProfiles.py" -unattended -nop4 -nullrhi -nosound -abslog="%ROOT%\Saved\Logs\ProfileInstall.log"
if errorlevel 1 exit /b 1
echo Weapon profiles installed.
