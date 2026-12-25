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
rem some program's setup has damaged the PATH of this PC: the parts of Windows that this needs are still there
rem and it is started by its full name: cmd looks in the folder somebody stands in first, and that can be one full of downloads
set "ps="
for %%p in (powershell.exe) do set "ps=%%~$PATH:p"
if defined ps goto found
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "PATH=%PATH%;%SystemRoot%\System32;%SystemRoot%\System32\WindowsPowerShell\v1.0"
:found
"%ps%" -NoProfile -Command "foreach ($s in 'MachinePolicy', 'UserPolicy') { if ((Get-ExecutionPolicy -Scope $s) -in 'Restricted', 'AllSigned') { exit 9 } }"
if %errorlevel%==9 (
  echo.
  echo   Whoever manages this PC does not allow PowerShell scripts, and the installer is one, src\install.ps1.
  echo   Ask them about it, or follow "Setting it up by hand" in docs\PROBLEMS.md.
  echo.
  goto end
)
"%ps%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0src\install.ps1" %*
set code=%errorlevel%
:end
rem double-clicked: the window would close before anybody could read it
setlocal EnableDelayedExpansion
set "how=!cmdcmdline!"
if "%~1"=="" if not "!how:/c=!"=="!how!" pause
exit /b %code%
