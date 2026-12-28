@echo off
setlocal
if "%~1"=="" goto usage
if "%~2"=="" goto usage
if not "%~4"=="" if /i not "%~4"=="vendor" goto usage
if not "%~5"=="" goto usage
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
if not defined UE_ROOT set "UE_ROOT=D:\Games\UE_5.9"
set "VICTORIA_ASSET_ROOT=%~1"
set "VICTORIA_ASSET_PROFILE=%~2"
set "VICTORIA_ASSET_MAP=%~3"
set "VICTORIA_ASSET_VENDOR=%~4"
"%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "%ROOT%\Victoria.uproject" -run=pythonscript -script="%ROOT%\Tools\ValidateAssets.py" -unattended -nop4 -nullrhi -nosound -abslog="%ROOT%\Saved\Logs\AssetValidation.log"
exit /b %errorlevel%

:usage
echo Usage: ValidateAssets.bat /Game/FolderOrPackage environment^|prop^|hero^|character^|general [MapOrDash] [vendor]
exit /b 2
