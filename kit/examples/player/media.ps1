# Windows' own media controls, kept warm. One question per line in, one line of JSON out. Nothing leaves the PC.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
# ---- windows (the test puts pretend players in the place of this part)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$as = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, [type]$type) { $t = $as.MakeGenericMethod($type).Invoke($null, @($op)); if (-not $t.Wait(2500)) { throw 'the player did not answer' }; $t.Result }
$M = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$P = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime]
$Repeat = [Windows.Media.MediaPlaybackAutoRepeatMode, Windows.Media, ContentType = WindowsRuntime]
$manager = Wait-Op ($M::RequestAsync()) $M
function Get-Players { @($manager.GetSessions()) }
# ---- the same for both
function Get-State($s, $n, $nameless) {
  $i = try { Wait-Op ($s.TryGetMediaPropertiesAsync()) $P } catch { if (-not $nameless) { throw } }      # in the list one player without a title must not hide the others
  $b = $s.GetPlaybackInfo(); $t = $s.GetTimelineProperties()
  $playing = [int]$b.PlaybackStatus -eq 4
  $now = $t.Position.TotalSeconds
  # a player reports where it is only now and then, so the time since is added
  if ($playing -and $t.LastUpdatedTime.Year -gt 2000) { $rate = if ($b.PlaybackRate) { $b.PlaybackRate } else { 1 }; $now += $rate * ([DateTimeOffset]::Now - $t.LastUpdatedTime).TotalSeconds }
  $length = $t.EndTime.TotalSeconds
  if ($length -gt 0) { $now = [Math]::Min($now, $length) }
  @{ n = $n; id = "$($s.SourceAppUserModelId)"; title = "$($i.Title)"; by = "$($i.Artist)"; playing = $playing; now = [Math]::Round($now, 1); length = [Math]::Round($length, 1)
     seek = [bool]$b.Controls.IsPlaybackPositionEnabled -and $length -gt 0; shuffles = [bool]$b.Controls.IsShuffleEnabled; repeats = [bool]$b.Controls.IsRepeatEnabled; shuffle = [bool]$b.IsShuffleActive; repeat = [int]$b.AutoRepeatMode }
}
while ($null -ne ($line = [Console]::In.ReadLine())) {
  try {
    $q = $line | ConvertFrom-Json
    $all = @(Get-Players)
    if ($q.act -eq 'list') { $out = @(for ($n = 0; $n -lt $all.Count; $n++) { Get-State $all[$n] $n $true }) }
    else {
      $s = $all[$q.at]
      if (-not $s -or $s.SourceAppUserModelId -ne $q.id) { throw 'the players just changed; ask me again' }
      $nameless = $q.act -notin 'next', 'previous'
      $was = Get-State $s $q.at $nameless
      $op = switch ($q.act) {
        'play' { $s.TryPlayAsync() } 'pause' { $s.TryPauseAsync() } 'next' { $s.TrySkipNextAsync() } 'previous' { $s.TrySkipPreviousAsync() }
        'jump' { $s.TryChangePlaybackPositionAsync([long]($q.to * 1e7)) } 'shuffle' { $s.TryChangeShuffleActiveAsync([bool]$q.on) } 'repeat' { $s.TryChangeAutoRepeatModeAsync([Enum]::ToObject($Repeat, [int]$q.to)) }
      }
      $took = Wait-Op $op ([bool])
      $good = $false
      for ($n = 0; $n -lt 30 -and -not $good; $n++) {         # taken is not done: look until it is so
        Start-Sleep -Milliseconds 60
        $is = Get-State $s $q.at $nameless
        $good = switch ($q.act) {
          'play' { $is.playing } 'pause' { -not $is.playing } 'next' { $is.title -ne $was.title } 'previous' { $is.title -ne $was.title -or ($was.now -ge 4 -and $is.now -lt 4) }
          'jump' { [Math]::Abs($is.now - $q.to) -lt 4 } 'shuffle' { $is.shuffle -eq [bool]$q.on } 'repeat' { $is.repeat -eq $q.to }
        }
      }
      if (-not $good) { throw "the player $(if ($took) { 'took it but did not do it' } else { 'did not take it' })" }
      $out = @($is)
    }
    $r = @{ ok = $true; players = $out }
  } catch { $r = @{ ok = $false; why = "$($_.Exception.Message)" } }
  [Console]::Out.WriteLine((ConvertTo-Json $r -Compress -Depth 4)); [Console]::Out.Flush()
}
