@echo off
REM Projenin kendi Python ortamini baslatir. Sistem Python surumunu degistirmez.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0WEBI_BASLAT.ps1"
pause
