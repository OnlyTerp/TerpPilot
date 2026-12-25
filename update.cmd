@echo off
rem Brings this copy of TerpPilot up to date. Your settings, sign-ins and history stay. All in one line, because this file may be replaced meanwhile.
setlocal & set "PSModulePath=" & "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0get.ps1" & call set code=%%errorlevel%% & pause & call exit /b %%code%%
