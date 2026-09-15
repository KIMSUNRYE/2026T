@echo off
setlocal
cd /d "%~dp0"
if not exist "NotepadBatchPrinter.ps1" (
    echo NotepadBatchPrinter.ps1 is missing.
    echo Extract every file from the ZIP into the same folder.
    pause
    exit /b 2
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0NotepadBatchPrinter.ps1" %*
if errorlevel 1 (
    echo.
    echo The app stopped because of an error.
    echo Please send the startup-error.txt file in this folder.
    pause
)
endlocal
