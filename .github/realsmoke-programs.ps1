# The programs that lab/realsmoke.py works in, on a Windows that is thrown away. PART: office, code, game or web; the others need nothing. Elevated.
param([Parameter(Mandatory)][string]$Part)
$ProgressPreference = 'SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $since = Get-Date
$here = 'C:\realsmoke-programs'; New-Item -ItemType Directory -Force $here | Out-Null; Set-Location $here
$menu = "$env:ProgramData\Microsoft\Windows\Start Menu\Programs"; $shell = New-Object -ComObject WScript.Shell
function Fetch($file, $addresses) {
    foreach ($address in $addresses) {
        if ((Get-Item $file -ErrorAction SilentlyContinue).Length -gt 1MB) { return }
        curl.exe -fsSL --retry 3 -A curl/8 $address -o $file
    }
    if ((Get-Item $file -ErrorAction SilentlyContinue).Length -le 1MB) { throw "$file could not be fetched" }
}
function Start-Entry($name, $exe) { $s = $shell.CreateShortcut("$menu\$name.lnk"); $s.TargetPath = $exe; $s.WorkingDirectory = Split-Path $exe; $s.Save() }
function Msi($file) { "$file $((Start-Process msiexec.exe -ArgumentList "/i $here\$file /qn /norestart REBOOT=ReallySuppress" -Wait -PassThru).ExitCode)" }
$tar = "$env:SystemRoot\System32\tar.exe"
if ($Part -eq 'office') {
    $v = '26.8.4'; Fetch lo.msi "https://download.documentfoundation.org/libreoffice/stable/$v/win/x86_64/LibreOffice_${v}_Win_x86-64.msi", "https://downloadarchive.documentfoundation.org/libreoffice/old/$v.2/win/x86_64/LibreOffice_$v.2_Win_x86-64.msi"
    Msi lo.msi
    Remove-Item "$env:ProgramFiles\LibreOffice\program\updat*.exe" -ErrorAction SilentlyContinue          # it renews itself at its first start, and nothing else opens for minutes
}
if ($Part -eq 'code' -and -not (Test-Path "$env:ProgramFiles\Microsoft VS Code\Code.exe")) {
    Fetch code.exe 'https://code.visualstudio.com/sha/download?build=stable&os=win32-x64'
    "code $((Start-Process .\code.exe -ArgumentList '/VERYSILENT /NORESTART /MERGETASKS=!runcode' -Wait -PassThru).ExitCode)"
}
if ($Part -eq 'web') {
    Fetch tb.msi 'https://download.mozilla.org/?product=thunderbird-esr-msi-latest-ssl&os=win64&lang=en-US'
    Msi tb.msi
}
if ($Part -eq 'game') {
    Fetch mesa.7z 'https://github.com/pal1000/mesa-dist-win/releases/download/25.2.7/mesa3d-25.2.7-release-msvc.7z'          # there is no graphics card here
    Fetch godot.zip 'https://github.com/godotengine/godot/releases/download/4.5.1-stable/Godot_v4.5.1-stable_win64.exe.zip'
    Fetch blender.zip 'https://mirrors.ocf.berkeley.edu/blender/release/Blender4.5/blender-4.5.5-windows-x64.zip', 'https://mirror.clarkson.edu/blender/release/Blender4.5/blender-4.5.5-windows-x64.zip', 'https://download.blender.org/release/Blender4.5/blender-4.5.5-windows-x64.zip'
    New-Item -ItemType Directory -Force C:\godot, mesa, unpacked | Out-Null
    & $tar -xf godot.zip -C C:\godot; & $tar -xf mesa.7z -C mesa x64; & $tar -xf blender.zip -C unpacked
    if (-not (Test-Path C:\blender)) { Move-Item (Get-ChildItem unpacked -Directory)[0].FullName C:\blender }
    Copy-Item mesa\x64\*.dll C:\blender -Force          # Godot draws with Direct3D here and wants none of it
    Get-ChildItem C:\godot, C:\blender\*.dll | Select-Object -First 12 -ExpandProperty Name
    [Environment]::SetEnvironmentVariable('GALLIUM_DRIVER', 'llvmpipe', 'Machine')
    Start-Entry 'Godot Engine' (Get-ChildItem C:\godot\Godot*win64.exe)[0].FullName; Start-Entry 'Blender 4.5' 'C:\blender\blender-launcher.exe'
    icacls C:\godot /grant 'Users:(OI)(CI)F' /T /Q | Out-Null; icacls C:\blender /grant 'Users:(OI)(CI)F' /T /Q | Out-Null
}
foreach ($x in @('HKLM:\SOFTWARE\Policies\Microsoft\Edge', 'HideFirstRunExperience', 1), @('HKLM:\SOFTWARE\Policies\Google\Chrome', 'DefaultBrowserSettingEnabled', 0)) { New-Item $x[0] -Force | Out-Null; Set-ItemProperty $x[0] $x[1] $x[2] -Type DWord }
"done, $([int]((Get-Date) - $since).TotalSeconds) s"
