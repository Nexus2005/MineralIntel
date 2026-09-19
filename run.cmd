@echo off
REM MineralIntel - unified runner for cmd.exe and double-click use.
REM Delegates to run.ps1 with Bypass so it works regardless of execution policy.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1" %*
exit /b %ERRORLEVEL%
