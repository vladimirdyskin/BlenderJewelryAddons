@echo off
setlocal
set "ENTRY=%~dp0review_start.py"
if not exist "%ENTRY%" set "ENTRY=%~dp0..\tools\jewel\review_start.py"
if not defined BLENDER set "BLENDER=%ProgramFiles%\Blender Foundation\Blender 5.2\blender.exe"
if not exist "%BLENDER%" (
    where blender.exe >nul 2>nul
    if errorlevel 1 (
        echo Set BLENDER to the Blender 5.2 executable or install the add-on from the included ZIP.
        pause
        exit /b 1
    )
    set "BLENDER=blender.exe"
)
"%BLENDER%" --factory-startup --disable-autoexec "%~dp0Soul.blend" --python "%ENTRY%"
