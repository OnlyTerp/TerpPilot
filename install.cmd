@echo off
rem Sets TerpPilot up in this folder. Double-click it, or: install.cmd -Brain local -Voice local -Yes
setlocal DisableDelayedExpansion
rem started from PowerShell 7, the older PowerShell would look for its own parts in the wrong place
set "PSModulePath="
set code=1
if not exist "%~dp0src\install.ps1" (
  echo.
  echo   The rest of TerpPilot is not next to this file. If you opened it inside the ZIP: right-click the ZIP,
  echo   choose Extract All, and run install.cmd in the new folder.
  echo.
  goto end
)
rem RemoteSigned as a rule of the company stops only what is marked as coming from the internet, and Windows marks what it extracts from a downloaded ZIP
set "TERPPILOT_FILE=%~dp0src\install.ps1"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "foreach ($s in 'MachinePolicy', 'UserPolicy') { $p = Get-ExecutionPolicy -Scope $s; if ($p -in 'Restricted', 'AllSigned' -or ($p -eq 'RemoteSigned' -and (Get-Content -LiteralPath $env:TERPPILOT_FILE -Stream Zone.Identifier -ErrorAction SilentlyContinue) -match 'ZoneId=[34]')) { exit 9 } }"
if errorlevel 9 (
  echo.
  echo   Whoever manages this PC does not allow PowerShell scripts like the installer, src\install.ps1, to run here.
  echo   Ask them about it, or follow "Setting it up by hand" in docs\PROBLEMS.md.
  echo.
  goto end
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\install.ps1" %*
set code=%errorlevel%
:end
rem double-clicked: the window would close before anybody could read it
setlocal EnableDelayedExpansion
set "how=!cmdcmdline!"
if "%~1"=="" if not "!how:/c=!"=="!how!" pause
exit /b %code%
