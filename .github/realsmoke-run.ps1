# Runs a program in the desktop of whoever is signed in, with the rights of a normal user, and waits for its end. What this script starts itself would be an administrator.
param([Parameter(Mandatory)][string]$Python, [Parameter(Mandatory)][string]$Line, [int]$Seconds = 260)
$at = 'C:\realsmoke-run'; Remove-Item $at -Recurse -Force -ErrorAction SilentlyContinue; New-Item -ItemType Directory $at | Out-Null
$marks = 'GITHUB_ACTIONS', 'RUNNER_ENVIRONMENT' | ForEach-Object { "`$env:$_='$([Environment]::GetEnvironmentVariable($_))'" }
@($marks; "`$env:PYTHONUTF8='1'; `$env:PYTHONUNBUFFERED='1'; `$env:GALLIUM_DRIVER='llvmpipe'; [Console]::OutputEncoding=[Text.Encoding]::UTF8"
  "& '$Python' $Line 2>&1 | ForEach-Object { `"`$_`" } | Out-File $at\log.txt -Encoding utf8"
  "Set-Content $at\code.txt `$LASTEXITCODE") | Set-Content "$at\run.ps1" -Encoding utf8
icacls $at /grant "${env:USERNAME}:(OI)(CI)F" /T /Q | Out-Null
$do = New-ScheduledTaskAction -Execute powershell.exe -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File $at\run.ps1"
Register-ScheduledTask -Force realsmoke -Action $do -Principal (New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited) | Out-Null
Start-ScheduledTask realsmoke
$end = (Get-Date).AddSeconds($Seconds); while (-not (Test-Path "$at\code.txt") -and (Get-Date) -lt $end) { Start-Sleep 1 }
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Get-Content "$at\log.txt" -Encoding utf8 -ErrorAction SilentlyContinue
if (-not (Test-Path "$at\code.txt")) { "it was not over after $Seconds seconds"; exit 2 }
exit [int](Get-Content "$at\code.txt")
