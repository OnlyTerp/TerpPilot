<#
Gets the newest release of TerpPilot, checks that it arrived as it was released, says which one it is, and sets it up. In PowerShell:

  irm https://raw.githubusercontent.com/OnlyTerp/TerpPilot/main/get.ps1 | iex

It goes to a folder called TerpPilot in your user folder ($env:TERPPILOT_HOME chooses another one) and then asks what you want to run on
($env:TERPPILOT_INSTALL = '-Brain local -Voice local -Yes' answers that beforehand, for scripts and agents;
$env:TERPPILOT_VERSION = '0.2.0' takes that release, and 'main' the newest state of the project, which nobody has released or checked). Run inside an existing copy, which is what
update.cmd does, it brings that copy up to date. Your settings, sign-ins and history in data/ and your own add-ons in addons/ are left alone.
#>
& {
    param($Here)
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $repo = 'https://github.com/OnlyTerp/TerpPilot'
    function Say($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Green }
    function Stop-Here($text) { Write-Host ''; Write-Host "  $text" -ForegroundColor Yellow; Write-Host ''; $global:LASTEXITCODE = 1 }
    $offline = 'That did not get through. Check the internet connection, and that https://github.com opens in your browser: some company networks block it. Then run this again.'
    function Get-Web($url, $to) {
        try { Invoke-WebRequest -UseBasicParsing $url -OutFile $to -ErrorAction Stop }
        catch {
            if ([int]$_.Exception.Response.StatusCode -eq 404) { throw [IO.FileNotFoundException]"$url is not there." }
            Write-Host "    $($_.Exception.Message)" -ForegroundColor DarkGray
            throw [ApplicationException]$offline
        }
    }
    function Get-Version($folder) {         # '' for a copy from before there were versions
        [regex]::Match("$(Get-Content -LiteralPath (Join-Path $folder 'VERSION') -ErrorAction SilentlyContinue)", '\d+(\.\d+)+').Value
    }
    function Get-Release($temp) {           # which one to take: its version, and the checksum that was released with its ZIP
        if ($want -eq 'main') { return @{ version = 'main' } }
        $sums = Join-Path $temp 'sums.txt'
        try { Get-Web $(if ($want) { "$repo/releases/download/v$want/SHA256SUMS.txt" } else { "$repo/releases/latest/download/SHA256SUMS.txt" }) $sums }
        catch [IO.FileNotFoundException] {
            if ($want) { throw [ApplicationException]"There is no release $want. All of them: $repo/releases" }
            # In the first minutes after a release GitHub's short way to the newest one can lead nowhere, and one day it may lead to one for the Mac. The list says which there are
            Get-Web 'https://api.github.com/repos/OnlyTerp/TerpPilot/releases' (Join-Path $temp 'all.txt')
            try { $all = @(ConvertFrom-Json "$(Get-Content -LiteralPath (Join-Path $temp 'all.txt') -Raw -Encoding UTF8)" | ForEach-Object { $_ }) } catch { throw [ApplicationException]$offline }
            if (-not $all) { return @{ version = 'main' } }         # only before the very first release
            $tag = $all | Where-Object { "$($_.tag_name)" -match '^v\d{1,6}(\.\d{1,6}){1,3}$' -and -not $_.draft -and -not $_.prerelease } | ForEach-Object { $_.tag_name } | Sort-Object { [version]$_.Substring(1) } | Select-Object -Last 1
            try { Get-Web $(if ($tag) { "$repo/releases/download/$tag/SHA256SUMS.txt" } else { throw [IO.FileNotFoundException]'none' }) $sums }
            catch [IO.FileNotFoundException] { throw [ApplicationException]"The newest release has no checksum, so it was not taken. Please tell us: $repo/issues" }
        }
        $line = [regex]::Match("$(Get-Content -LiteralPath $sums -Raw)", '(?m)^([0-9a-f]{64}) [ *]TerpPilot-(\d+(?:\.\d+)+)\.zip\s*$')
        if (-not $line.Success -or ($want -and $line.Groups[2].Value -ne $want)) { throw [ApplicationException]"The list of checksums cannot be read, so nothing was taken. Please tell us: $repo/issues" }
        return @{ version = $line.Groups[2].Value; sum = $line.Groups[1].Value }
    }
    function Get-Zip($temp, $to) {          # its files, into $to. Nothing is unpacked before the checksum is right
        $main, $zip = ($it.version -eq 'main'), (Join-Path $temp 'it.zip')
        Get-Web $(if ($main) { "$repo/archive/refs/heads/main.zip" } else { "$repo/releases/download/v$($it.version)/TerpPilot-$($it.version).zip" }) $zip
        if (-not $main -and (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $it.sum) {
            throw [ApplicationException]"What arrived is not what was released: its checksum is another one. Nothing was unpacked. Run this again, and if that does not help, please tell us: $repo/issues"
        }
        Expand-Archive -LiteralPath $zip (Join-Path $temp 'files') -ErrorAction Stop
        $null = New-Item -ItemType Directory -Force $to
        Get-ChildItem -LiteralPath (Join-Path $temp $(if ($main) { 'files\TerpPilot-main' } else { 'files\TerpPilot' })) -Force -ErrorAction Stop | Sort-Object { $_.Name -eq 'VERSION' } |
            Copy-Item -Destination $to -Recurse -Force -ErrorAction Stop            # VERSION last: a copy that was cut off does not say it is the new one
    }
    function Show-News($from) {             # what there is to try since the version $from, out of CHANGELOG.md
        $take, $new = $false, @()
        foreach ($line in Get-Content -LiteralPath (Join-Path $to 'CHANGELOG.md') -Encoding UTF8 -ErrorAction SilentlyContinue) {
            if ($line -match '^## (\d+(?:\.\d+)+)') { $take = if ($from) { [version]$Matches[1] -gt [version]$from } else { -not $new } }
            elseif ($take -and $line -match '^- \*\*(.+?)\*\*.*(Try this: ".+?")') { $new += "$($Matches[1]) $($Matches[2])" }
        }
        if (-not $new) { return }
        Write-Host '  New:' -ForegroundColor Green
        $new | Select-Object -First 5 | ForEach-Object { Write-Host "    $_" }
        Write-Host "    All of it: $(Join-Path $to 'CHANGELOG.md')" -ForegroundColor DarkGray; Write-Host ''
    }
    if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') { return Stop-Here 'Whoever manages this PC has limited PowerShell, and this cannot work with that. Ask them to allow it, or use another PC.' }

    $want = "$env:TERPPILOT_VERSION".Trim().TrimStart('v')
    if ($want -notmatch '^(main|\d+(\.\d+)+)?$') { return Stop-Here "TERPPILOT_VERSION is '$want'. It has to be a release such as 0.2.0, or main." }
    $new = -not ($Here -and (Test-Path -LiteralPath (Join-Path $Here 'src\app.py')))
    # not $HOME: on some company PCs that is a network drive
    $to = if (-not $new) { $Here } elseif ($env:TERPPILOT_HOME) { $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($env:TERPPILOT_HOME).TrimEnd('\') } else { Join-Path $env:USERPROFILE 'TerpPilot' }
    if ($new -and (Test-Path -LiteralPath (Join-Path $to 'src\app.py'))) { $new = $false }
    if ($new -and (Test-Path -LiteralPath $to) -and (Get-ChildItem -LiteralPath $to -Force | Select-Object -First 1)) {
        return Stop-Here "$to is there already and is not a whole TerpPilot. Rename or delete that folder, or choose another place, for example: `$env:TERPPILOT_HOME = '$to-2'. Then run this again."
    }
    $running = Get-Process python, pythonw -ErrorAction SilentlyContinue | Where-Object { "$($_.Path)".StartsWith((Join-Path $to '.venv\'), 'OrdinalIgnoreCase') }
    if ($running) { return Stop-Here 'TerpPilot is running, or another app such as Claude or Codex is using it. Right-click its icon next to the clock and choose Quit, or close that app, then run this again.' }
    try { [Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials } catch {}        # a company's proxy often wants the Windows sign-in

    $update = Join-Path $to '.update'               # it was updating itself, and that was cut off: first all files go back to where they were
    if (Test-Path -LiteralPath (Join-Path $update 'plan.json')) {
        $python = Join-Path $to '.venv\Scripts\python.exe'
        if ((Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath (Join-Path $update 'swap.py'))) {
            $ErrorActionPreference = 'Continue'; $null = & $python -I (Join-Path $update 'swap.py') settle 2>&1; $ErrorActionPreference = 'Stop'
        } else { $global:LASTEXITCODE = 0 }
        if ($LASTEXITCODE -ne 0) { return Stop-Here 'TerpPilot is updating itself this minute, or another program holds one of its files. Wait a minute, or restart the PC, then run this again.' }
    }
    if (Test-Path -LiteralPath $update) { Remove-Item -LiteralPath $update -Recurse -Force -ErrorAction SilentlyContinue }

    $had = if (-not $new) { Get-Version $to }
    $temp = Join-Path ([IO.Path]::GetTempPath()) ('terppilot-' + [Guid]::NewGuid().ToString('N'))
    $null = New-Item -ItemType Directory $temp
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $it = Get-Release $temp
        $name = if ($it.version -eq 'main') { 'the newest state of TerpPilot, which is not a release and has no checksum' } else { "TerpPilot $($it.version)" }
        if ($had -and -not $want -and $it.version -ne 'main' -and [version]$had -gt [version]$it.version) { Say "This copy is $had, newer than the newest release, $($it.version). It stays as it is" }
        elseif (-not $new -and (Test-Path -LiteralPath (Join-Path $to '.git'))) {
            if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return Stop-Here 'This copy was made with git, and git is not on this PC any more. Get it from https://git-scm.com/download/win and run this again.' }
            Say "Bringing $to to $name"
            $ErrorActionPreference = 'Continue'
            $ref = if ($it.version -eq 'main') { 'refs/heads/main' } else { "refs/tags/v$($it.version)" }
            git -C $to fetch --quiet "$repo.git" $ref           # git checks what it gets by itself
            if ($LASTEXITCODE -ne 0) { return Stop-Here $offline }
            $null = git -C $to merge-base HEAD FETCH_HEAD
            if ($LASTEXITCODE -ne 0 -and (Test-Path -LiteralPath (Join-Path $to '.git\shallow'))) { git -C $to fetch --quiet --unshallow "$repo.git" $ref }         # it came without its history, so git cannot tell which of the two is newer
            git -C $to merge --ff-only FETCH_HEAD
            if ($LASTEXITCODE -ne 0) {
                if (git -C $to status --porcelain --untracked-files=no) { return Stop-Here 'You changed files that the new version changes too. Commit them, or put them aside with: git stash. Then run this again.' }
                if ("$(git -C $to log 'FETCH_HEAD..' --oneline)") { return Stop-Here 'This copy has commits of its own, so it cannot simply take the new version. Bring them together with: git rebase FETCH_HEAD' }
                return Stop-Here 'Git could not update it. The lines above say what is in the way. Move that, then run this again.'
            }
        }
        else {
            Say "Getting $name into $to"
            # A new one arrives next to its place and is moved there when it is whole, so a cut-off download never stands in the way
            $part = if ($new) { "$to.part" } else { $to }
            if ($new) { Remove-Item -LiteralPath $part -Recurse -Force -ErrorAction SilentlyContinue }
            Get-Zip $temp $part
            if ($new) {
                try { if (Test-Path -LiteralPath $to) { Remove-Item -LiteralPath $to }; Move-Item -LiteralPath $part $to }
                catch { throw [ApplicationException]"It could not be moved to $to : $($_.Exception.Message) Close what uses that folder and run this again." }
            }
        }
    }
    catch {
        if ($_.Exception -is [ApplicationException] -or $_.Exception -is [IO.FileNotFoundException]) { return Stop-Here $_.Exception.Message }
        Write-Host "    $($_.Exception.Message)" -ForegroundColor DarkGray
        return Stop-Here "The files could not be written into $to. Make room on the disk, close what uses that folder, and run this again."
    }
    finally { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
    $ErrorActionPreference = 'Continue'
    $kept = -not $new -and (Test-Path -LiteralPath (Join-Path $to 'data\setup.toml'))
    $choice = @(if ($kept) { '-Keep' } elseif ($env:TERPPILOT_INSTALL) { -split $env:TERPPILOT_INSTALL } else { '-Shortcut' })          # an update asks before it installs a program that is missing
    $was = $env:PSModulePath; $env:PSModulePath = $null         # PowerShell 7 would send the older one to the wrong place
    powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $to 'src\install.ps1') @choice
    $code = $LASTEXITCODE; $env:PSModulePath = $was
    $now = Get-Version $to
    if ($it.version -eq 'main') { $now = "$now and later changes".Trim() }
    if ($new) { Write-Host "  It is TerpPilot $now, in $to. start.cmd in there starts it, install.cmd repairs or changes it, remove.cmd takes it away." -ForegroundColor Green; Write-Host '' }
    else {
        Write-Host "  This is TerpPilot $now$(if ($had -ne $now) { ". Before, it was $(if ($had) { $had } else { 'one without a number' })" })." -ForegroundColor Green; Write-Host ''
        if ($want -and $want -ne 'main' -and $now -ne $want) { Write-Host "  You asked for $want. This copy was made with git and is newer; go back with: git checkout FETCH_HEAD" -ForegroundColor Yellow; Write-Host '' }
        if ($had -ne $now) { Show-News $had }
    }
    $global:LASTEXITCODE = $code
} $PSScriptRoot
if ($PSScriptRoot) { exit $LASTEXITCODE }
