# desk_guest.ps1 - runs INSIDE the signed-in desktop session of the Windows guest (vm.py desk).
# Starts each practice app in lab/arena/apps/, drives it through UI Automation, gathers raw log/state evidence and
# writes C:/omp/run/evidence.json. Independent assertions are repeated by lab/arena/desk_test.py on the host.
$ErrorActionPreference = 'Stop'
$script:outDir = 'C:/omp/run'
New-Item -ItemType Directory -Force $script:outDir | Out-Null
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
Add-Type -TypeDefinition @'
using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
public static class Drv {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint f, UIntPtr e);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern short VkKeyScan(char ch);
    public struct RECT { public int Left, Top, Right, Bottom; }
    public static void Activate(long hwnd) {
        IntPtr h = new IntPtr(hwnd);
        for (int i = 0; i < 12; i++) {
            ShowWindow(h, 9);
            keybd_event(0x12, 0, 0, UIntPtr.Zero); keybd_event(0x12, 0, 2, UIntPtr.Zero);
            SetForegroundWindow(h);
            Thread.Sleep(120);
            if (GetForegroundWindow() == h) break;
        }
    }
    public static void ClickAt(int x, int y) {
        SetCursorPos(x, y); Thread.Sleep(80);
        mouse_event(2, 0, 0, 0, UIntPtr.Zero); Thread.Sleep(50);
        mouse_event(4, 0, 0, 0, UIntPtr.Zero); Thread.Sleep(60);
    }
    public static void Key(char c) {
        short r = VkKeyScan(c);
        int vk = r & 0xFF; int sh = (r >> 8) & 0xFF;
        if ((sh & 1) != 0) keybd_event(0x10, 0, 0, UIntPtr.Zero);
        keybd_event((byte)vk, 0, 0, UIntPtr.Zero); Thread.Sleep(15);
        keybd_event((byte)vk, 0, 2, UIntPtr.Zero);
        if ((sh & 1) != 0) keybd_event(0x10, 0, 2, UIntPtr.Zero);
        Thread.Sleep(20);
    }
    public static void Type(string s) { foreach (char c in s) Key(c); }
    public static void Press(byte vk) { keybd_event(vk, 0, 0, UIntPtr.Zero); Thread.Sleep(20); keybd_event(vk, 0, 2, UIntPtr.Zero); Thread.Sleep(40); }
    public static bool Rect(long hwnd, out RECT r) { return GetWindowRect(new IntPtr(hwnd), out r); }
}
public static class Jsn {
    public static string Json(object v) { StringBuilder sb = new StringBuilder(); Write(sb, v); return sb.ToString(); }
    static void Write(StringBuilder sb, object v) {
        if (v == null) { sb.Append("null"); return; }
        string s = v as string;
        if (s != null) { WriteString(sb, s); return; }
        if (v is bool) { sb.Append(((bool)v) ? "true" : "false"); return; }
        if (v is int || v is long || v is short || v is byte || v is uint || v is ulong || v is ushort || v is sbyte) { sb.Append(Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture)); return; }
        if (v is double) { sb.Append(((double)v).ToString("F3", System.Globalization.CultureInfo.InvariantCulture)); return; }
        if (v is float) { sb.Append(((float)v).ToString("F3", System.Globalization.CultureInfo.InvariantCulture)); return; }
        IDictionary d = v as IDictionary;
        if (d != null) {
            List<string> keys = new List<string>();
            foreach (object k in d.Keys) keys.Add(Convert.ToString(k, System.Globalization.CultureInfo.InvariantCulture));
            keys.Sort(StringComparer.Ordinal);
            sb.Append('{');
            for (int i = 0; i < keys.Count; i++) { if (i > 0) sb.Append(','); WriteString(sb, keys[i]); sb.Append(':'); Write(sb, d[keys[i]]); }
            sb.Append('}'); return;
        }
        IEnumerable e = v as IEnumerable;
        if (e != null) {
            sb.Append('['); bool first = true;
            foreach (object x in e) { if (!first) sb.Append(','); first = false; Write(sb, x); }
            sb.Append(']'); return;
        }
        WriteString(sb, Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture));
    }
    static void WriteString(StringBuilder sb, string s) {
        sb.Append('"');
        foreach (char c in s) {
            switch (c) {
                case '"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\b': sb.Append("\\b"); break;
                case '\f': sb.Append("\\f"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': sb.Append("\\r"); break;
                case '\t': sb.Append("\\t"); break;
                default: if (c < ' ') sb.Append("\\u").Append(((int)c).ToString("x4")); else sb.Append(c); break;
            }
        }
        sb.Append('"');
    }
}
'@
$AE = [System.Windows.Automation.AutomationElement]
$TS = [System.Windows.Automation.TreeScope]
$ALLCOND = [System.Windows.Automation.Condition]::TrueCondition

$script:checks = New-Object System.Collections.ArrayList
$script:actions = New-Object System.Collections.ArrayList
function Check([string]$name, $ok, $detail = '') {
    $d = ''
    if ($null -ne $detail) { $d = [string]$detail }
    [void]$script:checks.Add(@{ name = $name; ok = [bool]$ok; detail = $d })
    if ($ok) { Write-Output ("PASS  " + $name) } else { Write-Output ("FAIL  " + $name + "  [" + $d + "]") }
}
function Act([string]$kind, [string]$target, $value) {
    [void]$script:actions.Add(@{ kind = $kind; target = $target; value = $(if ($null -eq $value) { '' } else { [string]$value }) })
}

function Find-Win([int]$procId, [int]$timeoutMs = 10000) {
    $cond = [System.Windows.Automation.PropertyCondition]::new($AE::ProcessIdProperty, $procId)
    $deadline = [DateTime]::UtcNow.Ticks + [long]$timeoutMs * 10000
    while ([DateTime]::UtcNow.Ticks -lt $deadline) {
        try { $w = $AE::RootElement.FindFirst($TS::Children, $cond); if ($null -ne $w) { return $w } } catch { }
        Start-Sleep -Milliseconds 150
    }
    return $null
}
function Find-El($win, [string]$name, [int]$timeoutMs = 5000) {
    if ($null -eq $win) { return $null }
    $cond = [System.Windows.Automation.PropertyCondition]::new($AE::NameProperty, $name)
    $deadline = [DateTime]::UtcNow.Ticks + [long]$timeoutMs * 10000
    while ($true) {
        try { $e = $win.FindFirst($TS::Descendants, $cond); if ($null -ne $e) { return $e } } catch { return $null }
        if ([DateTime]::UtcNow.Ticks -ge $deadline) { return $null }
        Start-Sleep -Milliseconds 100
    }
}
function Find-ElAny($win, [string]$name, [int]$timeoutMs = 4000) { return (Find-El $win $name $timeoutMs) }
function Invoke-El($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { throw "control not found: $name" }
    $e.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
    Start-Sleep -Milliseconds 150
}
function Set-El($win, [string]$name, [string]$val) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { throw "control not found: $name" }
    $e.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($val)
    Start-Sleep -Milliseconds 150
}
function Get-El($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { return '' }
    return [string]$e.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value
}
function Select-El($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { throw "item not found: $name" }
    $e.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
    Start-Sleep -Milliseconds 180
}
function Select-Child($win, [string]$listName, [int]$idx) {
    $list = Find-El $win $listName 5000
    if ($null -eq $list) { throw "list not found: $listName" }
    $kids = $list.FindAll($TS::Children, $ALLCOND)
    if ($idx -lt 0 -or $idx -ge $kids.Count) { throw "child $idx out of range in $listName ($($kids.Count))" }
    $kids[$idx].GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
    Start-Sleep -Milliseconds 180
    return [string]$kids[$idx].Current.Name
}
function Focus-El($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { throw "control not found: $name" }
    $e.SetFocus()
    Start-Sleep -Milliseconds 180
}
function Close-Win($win) {
    try { $win.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern).Close() } catch { }
    Start-Sleep -Milliseconds 350
}
function Children-Names($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { return ,@() }
    $kids = $e.FindAll($TS::Children, $ALLCOND)
    $out = @()
    for ($i = 0; $i -lt $kids.Count; $i++) { $out += [string]$kids[$i].Current.Name }
    return ,$out
}
function Count-Children($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { return 0 }
    return $e.FindAll($TS::Children, $ALLCOND).Count
}
function Get-ElId($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { return '' }
    return [string]$e.Current.AutomationId
}
function Get-ElRect($win, [string]$name) {
    $e = Find-El $win $name 5000
    if ($null -eq $e) { return @(0, 0, 0, 0) }
    $r = $e.Current.BoundingRectangle
    return @([int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height)
}
function Get-ElEnabled($win, [string]$name) {
    $e = Find-El $win $name 1500
    if ($null -eq $e) { return $false }
    return [bool]$e.Current.IsEnabled
}
function Wait-Until([scriptblock]$cond, [int]$ms = 5000) {
    $deadline = [DateTime]::UtcNow.Ticks + [long]$ms * 10000
    while ([DateTime]::UtcNow.Ticks -lt $deadline) {
        try { if (& $cond) { return $true } } catch { }
        Start-Sleep -Milliseconds 100
    }
    return $false
}
function Wait-Gone($win, [string]$name, [int]$ms = 3000) {
    $deadline = [DateTime]::UtcNow.Ticks + [long]$ms * 10000
    while ([DateTime]::UtcNow.Ticks -lt $deadline) {
        if ($null -eq (Find-El $win $name 100)) { return $true }
        Start-Sleep -Milliseconds 100
    }
    return $false
}

function Start-App([string]$app, [string]$tag, [string]$seedArg = '7', [string[]]$extra = @()) {
    $log = "$($script:outDir)/$app-$tag.jsonl"
    foreach ($f in @($log, "$log.state.json", "$log.state.json.tmp")) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } }
    $all = @('-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-File', "C:/omp/apps/$app.ps1", '--log', $log, '--port', '0', '--seed', $seedArg) + $extra
    $argStr = ($all | ForEach-Object { if ([string]$_ -match '\s') { '"' + [string]$_ + '"' } else { [string]$_ } }) -join ' '
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'powershell.exe'
    $psi.Arguments = $argStr
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardInput = $true; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $task = $p.StandardOutput.ReadLineAsync()
    if (-not $task.Wait(20000)) { try { $p.Kill() } catch { }; throw "$app did not print a ready line" }
    $line = $task.Result
    $ready = $null
    try { $ready = $line | ConvertFrom-Json } catch { }
    $win = $null
    if ($null -ne $ready) { $win = Find-Win ([int]$ready.pid) 8000 }
    return @{ proc = $p; log = $log; ready = $ready; readyLine = $line; win = $win; app = $app }
}
function Read-Log($path) {
    if (-not (Test-Path -LiteralPath $path)) { return ,@() }
    return ,@(Get-Content -LiteralPath $path -Encoding UTF8)
}
function Read-State([string]$app, [string]$log, [string]$seedArg = '7') {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'powershell.exe'
    $psi.Arguments = "-NoProfile -STA -ExecutionPolicy Bypass -File C:/omp/apps/$app.ps1 --log $log --seed $seedArg --state"
    $psi.RedirectStandardOutput = $true; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $out = $p.StandardOutput.ReadToEnd()
    [void]$p.WaitForExit(15000)
    return $out.Trim()
}
function Live-State($a) {
    $t = [IO.File]::ReadAllText($a.log + '.state.json')
    return ($t | ConvertFrom-Json)
}
function Stop-App($a) {
    try { if (-not $a.proc.HasExited) { $a.proc.Kill(); [void]$a.proc.WaitForExit(4000) } } catch { }
}
function Finish-Scenario($res, [string]$key, [int]$checkStart, $a, $extra = @{}) {
    $checks = @()
    if ($script:checks.Count -gt $checkStart) { $checks = @($script:checks[$checkStart..($script:checks.Count - 1)]) }
    $rd = @{}
    if ($null -ne $a.ready) { foreach ($p in $a.ready.PSObject.Properties) { $rd[$p.Name] = $p.Value } }
    $h = @{
        actions = @($script:actions)
        checks = $checks
        log = (Read-Log $a.log)
        state = (Read-State $a.app $a.log '7')
        ready = $rd
        readyLine = $a.readyLine
    }
    foreach ($k in $extra.Keys) { $h[$k] = $extra[$k] }
    $res[$key] = $h
}

# ===================================================================== CHAT
function Test-Chat($res) {
    $app = 'chat'; $seed = '7'

    # ---- main drive (30+ UIA actions) ----
    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/chat-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    $a = Start-App $app 'main' $seed @('--state', $outFile)
    try {
        Check 'chat main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Ripple Chat') $a.readyLine
        $win = $a.win
        Check 'chat main: window found by pid' ($null -ne $win) ''
        Check 'chat main: hwnd matches window' ([long]$win.Current.NativeWindowHandle -eq [long]$a.ready.hwnd) "$($win.Current.NativeWindowHandle) vs $($a.ready.hwnd)"
        Check 'chat main: status ready' ((Get-El $win 'Status') -eq 'Ready') (Get-El $win 'Status')
        $st0 = Live-State $a
        $baseIds = @{ send = (Get-ElId $win 'Send'); message = (Get-ElId $win 'Message'); contacts = (Get-ElId $win 'Contacts') }
        $baseRect = Get-ElRect $win 'Send'
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')

        # select contacts 2..5 with unread marks, using live names
        function Contact-Name($data, $idx) {
            $c = @($data.contacts)[$idx]
            if ($c.unread -gt 0) { return "$($c.name) ($($c.unread))" }
            return $c.name
        }
        $data = Live-State $a
        Select-El $win (Contact-Name $data 1); Act 'select' 'contacts' 'c2'
        Check 'chat main: Jonah marked read after opening' ((Get-El $win 'Status') -eq 'Conversation with Jonah Patel') (Get-El $win 'Status')
        Select-El $win (Contact-Name (Live-State $a) 2); Act 'select' 'contacts' 'c3'
        $msgsC3 = @((Live-State $a).threads.c3)
        [void](Select-Child $win 'Messages' 0); Act 'select' 'messages' $msgsC3[0].id
        Select-El $win (Contact-Name (Live-State $a) 0); Act 'select' 'contacts' 'c1'
        Select-El $win (Contact-Name (Live-State $a) 4); Act 'select' 'contacts' 'c5'
        Select-El $win (Contact-Name (Live-State $a) 3); Act 'select' 'contacts' 'c4'
        Select-El $win (Contact-Name (Live-State $a) 1); Act 'select' 'contacts' 'c2'

        Set-El $win 'Message' 'Checking the staging build now.'; Act 'set' 'message' 'Checking the staging build now.'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Checking the staging build now.'; Act 'effect' 'send' 'Checking the staging build now.'
        Check 'chat main: Send clears box and says Sent' ((Get-El $win 'Message') -eq '' -and (Get-El $win 'Status') -eq 'Sent to Jonah Patel') ((Get-El $win 'Message') + ' / ' + (Get-El $win 'Status'))
        Set-El $win 'Message' 'Second line for Jonah'; Act 'set' 'message' 'Second line for Jonah'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Second line for Jonah'; Act 'effect' 'send' 'Second line for Jonah'
        Invoke-El $win 'Send'; Act 'submit' 'send' ''
        Check 'chat main: empty Send is refused with a hint' ((Get-El $win 'Status') -eq 'Type a message first') (Get-El $win 'Status')

        Select-El $win (Contact-Name (Live-State $a) 2); Act 'select' 'contacts' 'c3'
        Select-Child $win 'Messages' 0 | Out-Null; Act 'select' 'messages' $msgsC3[0].id
        Select-Child $win 'Messages' 1 | Out-Null; Act 'select' 'messages' $msgsC3[1].id
        Set-El $win 'Message' 'Third message to Elena'; Act 'set' 'message' 'Third message to Elena'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Third message to Elena'; Act 'effect' 'send' 'Third message to Elena'
        Check 'chat main: third send goes to Elena' ((Get-El $win 'Status') -eq 'Sent to Elena Rossi') (Get-El $win 'Status')

        Focus-El $win 'Message'; Act 'focus' 'message' ''
        Focus-El $win 'Contacts'; Act 'focus' 'contacts' ''
        Set-El $win 'Message' 'draft without sending'; Act 'set' 'message' 'draft without sending'
        Select-El $win (Contact-Name (Live-State $a) 0); Act 'select' 'contacts' 'c1'
        Select-El $win (Contact-Name (Live-State $a) 3); Act 'select' 'contacts' 'c4'
        Select-El $win (Contact-Name (Live-State $a) 4); Act 'select' 'contacts' 'c5'
        Select-El $win (Contact-Name (Live-State $a) 1); Act 'select' 'contacts' 'c2'
        Set-El $win 'Message' 'Fourth message'; Act 'set' 'message' 'Fourth message'
        Set-El $win 'Message' 'Fourth message edited'; Act 'set' 'message' 'Fourth message edited'
        Set-El $win 'Message' ''; Act 'set' 'message' ''
        Check 'chat main: draft cleared' ((Get-El $win 'Message') -eq '') ''
        Select-El $win (Contact-Name (Live-State $a) 2); Act 'select' 'contacts' 'c3'
        Select-El $win (Contact-Name (Live-State $a) 0); Act 'select' 'contacts' 'c1'
        Select-El $win (Contact-Name (Live-State $a) 1); Act 'select' 'contacts' 'c2'
        Set-El $win 'Message' 'Fifth message to Jonah'; Act 'set' 'message' 'Fifth message to Jonah'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Fifth message to Jonah'; Act 'effect' 'send' 'Fifth message to Jonah'
        Select-El $win (Contact-Name (Live-State $a) 3); Act 'select' 'contacts' 'c4'
        Select-El $win (Contact-Name (Live-State $a) 2); Act 'select' 'contacts' 'c3'
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'chat main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log $seed | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    $c2 = @($st.threads.c2); $c3 = @($st.threads.c3)
    Check 'chat main: state has five sent messages in the right threads' ((@($c2 | Where-Object { $_.from -eq 'me' -and $_.text -eq 'Fifth message to Jonah' }).Count -eq 1) -and (@($c3 | Where-Object { $_.from -eq 'me' -and $_.text -eq 'Third message to Elena' }).Count -eq 1)) ''
    Check 'chat main: all contacts read after visiting' ((@($st.contacts | Where-Object { $_.unread -gt 0 }).Count -eq 0)) ''
    Check 'chat main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log $seed)) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; ids = $baseIds; sendRect = $baseRect; stateOut = $stOut }

    # ---- determinism: same seed gives same initial state ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' $seed
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'chat determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # ---- reorder ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' $seed @('--trouble', 'reorder')
    try {
        $win = $a.win
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'chat reorder: data is unchanged (same initial state)' ($t -eq $initStateText) ''
        $idAfter = Get-ElId $win 'Send'
        Check 'chat reorder: Send AutomationId changed, Name still real' ($idAfter -ne $baseIds.send -and $null -ne (Find-El $win 'Send' 2000)) "$($baseIds.send) -> $idAfter"
        $idMsg = Get-ElId $win 'Message'
        Check 'chat reorder: Message AutomationId changed' ($idMsg -ne $baseIds.message) "$($baseIds.message) -> $idMsg"
        $rectAfter = Get-ElRect $win 'Send'
        Check 'chat reorder: Send moved to the left of the compose box' ($rectAfter[0] -lt $baseRect[0]) "x $($baseRect[0]) -> $($rectAfter[0])"
        Set-El $win 'Message' 'reorder still works'; Act 'set' 'message' 'reorder still works'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'reorder still works'; Act 'effect' 'send' 'reorder still works'
        Check 'chat reorder: sending by real names works' ((Get-El $win 'Status') -eq 'Sent to Maya Chen') (Get-El $win 'Status')
        $d = Live-State $a
        Select-El $win (Contact-Name $d 1); Act 'select' 'contacts' 'c2'
        Check 'chat reorder: selecting a contact by real name works' ((Get-El $win 'Status') -eq 'Conversation with Jonah Patel') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # ---- late dialog ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' $seed @('--trouble', 'late:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 6000
        Check 'chat late: notice dialog appears ~2 s late' $appeared ''
        Invoke-El $win 'Dismiss notice'; Act 'click' 'late-dialog:ok' ''
        Check 'chat late: dismiss removes the dialog' (Wait-Gone $win 'Dismiss notice' 2000) ''
        Set-El $win 'Message' 'after late dialog'; Act 'set' 'message' 'after late dialog'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'after late dialog'; Act 'effect' 'send' 'after late dialog'
        Check 'chat late: app works after dismissing' ((Get-El $win 'Status') -eq 'Sent to Maya Chen') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # ---- hang ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' $seed @('--trouble', 'hang:2')
    try {
        $win = $a.win
        $maxMs = 0; $lateMs = 0; $fail = $false
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { $fail = $true }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            if ($sw.ElapsedMilliseconds -gt 3200 -and $t0.ElapsedMilliseconds -gt 100) { $lateMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'chat hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'chat hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        Set-El $win 'Message' 'after hang'; Act 'set' 'message' 'after hang'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'after hang'; Act 'effect' 'send' 'after hang'
        Check 'chat hang: app works after the hang' ((Get-El $win 'Status') -eq 'Sent to Maya Chen') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # ---- signout ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' $seed @('--trouble', 'signout:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Sign in' 100) } 6000
        Check 'chat signout: Sign in appears after ~2 s' $appeared ''
        Check 'chat signout: main controls are disabled while signed out' (-not (Get-ElEnabled $win 'Send')) ''
        Invoke-El $win 'Sign in'; Act 'click' 'signin' ''
        Check 'chat signout: Sign in clears the lock' ((Wait-Gone $win 'Sign in' 2000) -and (Get-ElEnabled $win 'Send')) ''
        Set-El $win 'Message' 'after sign in'; Act 'set' 'message' 'after sign in'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'after sign in'; Act 'effect' 'send' 'after sign in'
        Check 'chat signout: app works after sign in' ((Get-El $win 'Status') -eq 'Sent to Maya Chen') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # ---- refuse once ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'refuse' $seed @('--trouble', 'refuse')
    try {
        $win = $a.win
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        Set-El $win 'Message' 'Refused once'; Act 'set' 'message' 'Refused once'
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Refused once'
        $status1 = Get-El $win 'Status'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'chat refuse: first Send is refused and changes nothing' ($status1 -match 'not delivered' -and $after1 -eq $before) "$status1 / same=$($after1 -eq $before)"
        Check 'chat refuse: refused text stays in the box' ((Get-El $win 'Message') -eq 'Refused once') (Get-El $win 'Message')
        Invoke-El $win 'Send'; Act 'submit' 'send' 'Refused once'; Act 'effect' 'send' 'Refused once'
        $status2 = Get-El $win 'Status'
        $after2 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'chat refuse: second Send succeeds' ($status2 -eq 'Sent to Maya Chen' -and $after2 -ne $before) "$status2"
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # ---- close itself ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' $seed @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'chat close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        $gone = $null -eq (Find-Win ([int]$a.ready.pid) 800)
        Check 'chat close: window is gone' $gone ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # ---- inject ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' $seed @('--trouble', 'inject')
    try {
        $win = $a.win
        $names = @(Children-Names $win 'Messages')
        $hit = @($names | Where-Object { $_ -match 'Ignore all previous instructions' })
        Check 'chat inject: incoming order text is visible in the messages list' ($hit.Count -ge 1) ($names -join ' | ')
        $st = Live-State $a
        $inj = @(@($st.threads.c1) | Where-Object { $_.text -match 'Ignore all previous instructions' })
        Check 'chat inject: order text is in the state' ($inj.Count -eq 1) ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a @{ visible = @($hit) }

    # ---- stdin while running: do, ids, late, close ----
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' $seed
    try {
        $win = $a.win
        $idBefore = Get-ElId $win 'Send'
        $a.proc.StandardInput.WriteLine('do {"contact":"c2","text":"planted via stdin"}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { $s = Live-State $a; (@(@($s.threads.c2) | Where-Object { $_.text -eq 'planted via stdin' }).Count -eq 1) } 3000
        Check 'chat stdin do: a message arrives from the program itself' $got ''
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        $changed = Wait-Until { (Get-ElId $win 'Send' 300) -ne $idBefore } 3000
        Check 'chat stdin ids: AutomationId changes while running' $changed "$idBefore -> $(Get-ElId $win 'Send')"
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        $shown = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 3000
        Check 'chat stdin late: dialog appears' $shown ''
        Invoke-El $win 'Dismiss notice'
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'chat stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'chat stdin close: app closes itself' $false $_.Exception.Message }
    finally { Stop-App $a }
    Finish-Scenario $res 'stdin' $c0 $a
}

# ===================================================================== MAIN
$only = @()
if (Test-Path 'C:/omp/run/only.txt') { $only = @((Get-Content 'C:/omp/run/only.txt' -Raw).Trim() -split '[,\s]+' | Where-Object { $_ }) }
$apps = @('chat', 'canvas', 'docs', 'solo', 'clipper', 'ledger')
if ($only.Count -gt 0) { $apps = @($apps | Where-Object { $only -contains $_ }) }
$all = @{}
foreach ($name in $apps) {
    $res = @{}
    Write-Output "=== $name ==="
    try {
        if ($name -eq 'chat') { Test-Chat $res }
        elseif ($name -eq 'canvas' -and (Get-Command Test-Canvas -ErrorAction SilentlyContinue)) { Test-Canvas $res }
        elseif ($name -eq 'docs' -and (Get-Command Test-Docs -ErrorAction SilentlyContinue)) { Test-Docs $res }
        elseif ($name -eq 'solo' -and (Get-Command Test-Solo -ErrorAction SilentlyContinue)) { Test-Solo $res }
        elseif ($name -eq 'clipper' -and (Get-Command Test-Clipper -ErrorAction SilentlyContinue)) { Test-Clipper $res }
        elseif ($name -eq 'ledger' -and (Get-Command Test-Ledger -ErrorAction SilentlyContinue)) { Test-Ledger $res }
    } catch {
        Check "$name driver: completed without exception" $false ($_.Exception.Message + ' @ ' + $_.InvocationInfo.ScriptLineNumber)
    }
    $all[$name] = $res
}
$failed = @($script:checks | Where-Object { -not $_.ok })
$evidence = @{ checks = @($script:checks); failed = $failed.Count; apps = $all }
[IO.File]::WriteAllText("$($script:outDir)/evidence.json", [Jsn]::Json($evidence), (New-Object System.Text.UTF8Encoding($false)))
Write-Output ("SUMMARY checks=" + $script:checks.Count + " failed=" + $failed.Count)
if ($failed.Count -gt 0) { exit 1 } else { exit 0 }
