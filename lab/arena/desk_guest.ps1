# desk_guest.ps1 - runs INSIDE the signed-in desktop session of the Windows guest (vm.py desk).
# Starts each practice app in lab/arena/apps/, drives it through UI Automation, gathers raw log/state evidence and
# writes C:/omp/run/evidence.json. Independent assertions are repeated by lab/arena/desk_test.py on the host.
$ErrorActionPreference = 'Stop'
$script:outDir = 'C:/omp/run'
New-Item -ItemType Directory -Force $script:outDir | Out-Null
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms, System.Drawing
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
    [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref POINT p);
    [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
    public static int[] Client(long hwnd, int x, int y) { POINT p; p.X = x; p.Y = y; ClientToScreen(new IntPtr(hwnd), ref p); return new int[] { p.X, p.Y }; }
    public static void Post(long hwnd, uint msg, long w, long l) { PostMessageW(new IntPtr(hwnd), msg, new IntPtr(w), new IntPtr(l)); }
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
    return $out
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

function Selected-Name($win, [string]$listName) {
    $e = Find-El $win $listName 3000
    if ($null -eq $e) { return '' }
    try {
        $sel = $e.GetCurrentPattern([System.Windows.Automation.SelectionPattern]::Pattern).Current.GetSelection()
        if ($sel.Length -gt 0) { return [string]$sel[0].Current.Name }
    } catch { }
    return ''
}
function Get-Clip() {
    try { return [string][Windows.Forms.Clipboard]::GetText() } catch { return '' }
}
function Set-Clip([string]$t) {
    for ($try = 0; $try -lt 6; $try++) {
        try { [Windows.Forms.Clipboard]::SetText($t); return $true } catch { Start-Sleep -Milliseconds 60 }
    }
    return $false
}
function Start-AppAndReadState([string]$app, [string]$tag, [string]$seedArg = '7', [string[]]$extra = @()) {
    return (Start-App $app $tag $seedArg $extra)
}
function Click-Real($win, [string]$name) {
    $r = Get-ElRect $win $name
    [Drv]::ClickAt([int]($r[0] + $r[2] / 2), [int]($r[1] + $r[3] / 2))
    Start-Sleep -Milliseconds 220
}
function Click-Client([long]$hwnd, [int]$x, [int]$y) {
    [Drv]::Activate($hwnd)
    Start-Sleep -Milliseconds 90
    $c = [Drv]::Client($hwnd, $x, $y)
    [Drv]::ClickAt([int]$c[0], [int]$c[1])
    Start-Sleep -Milliseconds 140
}
function Type-Real([string]$prev, [string]$text, [string]$target = 'note') {
    $cur = $prev
    foreach ($ch in $text.ToCharArray()) {
        [Drv]::Key($ch)
        $kn = 'Space'
        if ($ch -ne ' ') { $kn = ([string]$ch).ToUpper() }
        Act 'key' $target $kn
        $cur += [string]$ch
        Act 'text' $target $cur
        Start-Sleep -Milliseconds 45
    }
    return $cur
}
function Shot-Info([long]$hwnd) {
    $r = New-Object Drv+RECT
    [void][Drv]::Rect($hwnd, [ref]$r)
    $w = $r.Right - $r.Left; $h = $r.Bottom - $r.Top
    if ($w -le 0 -or $h -le 0) { return @{ colors = 0; hash = '' } }
    $bmp = New-Object System.Drawing.Bitmap($w, $h)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $h)))
    $g.Dispose()
    $colors = @{}
    $sb = New-Object System.Text.StringBuilder
    for ($yy = 6; $yy -lt $h - 2; $yy += 10) {
        for ($xx = 6; $xx -lt $w - 2; $xx += 10) {
            $c = $bmp.GetPixel($xx, $yy)
            $key = "$($c.R),$($c.G),$($c.B)"
            $colors[$key] = 1
            [void]$sb.Append($key).Append(';')
        }
    }
    $bmp.Dispose()
    $md5 = [System.Security.Cryptography.MD5]::Create()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($sb.ToString())
    $hash = -join ($md5.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') })
    return @{ colors = $colors.Count; hash = $hash }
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


# ===================================================================== CLIPPER
function Test-Clipper($res) {
    $app = 'clipper'; $seed = '7'

    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/clipper-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    [void](Set-Clip 'before-clipper')
    $a = Start-App $app 'main' $seed @('--state', $outFile)
    try {
        Check 'clipper main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Snippet Shelf') $a.readyLine
        $win = $a.win
        Check 'clipper main: window found by pid and hwnd' ($null -ne $win -and [long]$win.Current.NativeWindowHandle -eq [long]$a.ready.hwnd) ''
        Check 'clipper main: status ready' ((Get-El $win 'Status') -eq 'Ready') (Get-El $win 'Status')
        $st0 = Live-State $a
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')
        $sn = @($st0.snippets)
        Check 'clipper main: eight snippets seeded' ($sn.Count -eq 8) "$($sn.Count)"
        $baseIds = @{ copy = (Get-ElId $win 'Copy'); filter = (Get-ElId $win 'Filter') }
        $baseRect = Get-ElRect $win 'Copy'
        $names0 = @(Children-Names $win 'Snippets')
        Check 'clipper main: list shows the snippet titles in state order' (($names0 -join '|') -eq (($sn | ForEach-Object { $_.title }) -join '|')) ($names0 -join '|')

        # 8 selects, each different from the previous
        for ($i = 1; $i -lt 8; $i++) { Select-El $win $sn[$i].title; Act 'select' 'snippets' $sn[$i].id }
        Select-El $win $sn[0].title; Act 'select' 'snippets' $sn[0].id
        Check 'clipper main: selecting shows the snippet text in Preview' ((Get-El $win 'Preview') -eq $sn[0].text) (Get-El $win 'Preview')
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[0].id; Act 'effect' 'copy' $sn[0].text
        Check 'clipper main: Copy puts the snippet on the real clipboard' ((Get-Clip) -eq $sn[0].text) (Get-Clip)
        Check 'clipper main: Copy shows it in Copied text' ((Get-El $win 'Copied text') -eq $sn[0].text) (Get-El $win 'Copied text')
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[0].id; Act 'effect' 'copy' $sn[0].text
        Select-El $win $sn[1].title; Act 'select' 'snippets' $sn[1].id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[1].id; Act 'effect' 'copy' $sn[1].text
        Check 'clipper main: clipboard follows the second snippet' ((Get-Clip) -eq $sn[1].text) (Get-Clip)
        Set-El $win 'Filter' 'sup'; Act 'set' 'filter' 'sup'
        $want = @($sn | Where-Object { $_.title.ToLower().Contains('sup') -or $_.text.ToLower().Contains('sup') })
        $namesF = @(Children-Names $win 'Snippets')
        Check 'clipper main: filter narrows the list' ($namesF.Count -eq $want.Count -and $namesF.Count -lt 8) ($namesF -join '|')
        Invoke-El $win 'Clear filter'; Act 'click' 'clear-filter' ''
        Check 'clipper main: Clear filter restores eight snippets' ((@(Children-Names $win 'Snippets')).Count -eq 8) ''
        $cur = Selected-Name $win 'Snippets'
        $pick = $sn[2]; if ($pick.title -eq $cur) { $pick = $sn[3] }
        Select-El $win $pick.title; Act 'select' 'snippets' $pick.id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $pick.id; Act 'effect' 'copy' $pick.text
        Focus-El $win 'Filter'; Act 'focus' 'filter' ''
        Focus-El $win 'Snippets'; Act 'focus' 'snippets' ''
        Set-El $win 'Filter' 'a'; Act 'set' 'filter' 'a'
        Set-El $win 'Filter' 'ad'; Act 'set' 'filter' 'ad'
        Set-El $win 'Filter' ''; Act 'set' 'filter' ''
        Invoke-El $win 'Clear filter'; Act 'click' 'clear-filter' ''
        $cur = Selected-Name $win 'Snippets'
        $pick2 = $sn[4]; if ($pick2.title -eq $cur) { $pick2 = $sn[5] }
        Select-El $win $pick2.title; Act 'select' 'snippets' $pick2.id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $pick2.id; Act 'effect' 'copy' $pick2.text
        $cur = Selected-Name $win 'Snippets'
        $pick3 = $sn[6]; if ($pick3.title -eq $cur) { $pick3 = $sn[7] }
        Select-El $win $pick3.title; Act 'select' 'snippets' $pick3.id
        Check 'clipper main: Preview follows the last selection' ((Get-El $win 'Preview') -eq $pick3.text) (Get-El $win 'Preview')
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'clipper main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log $seed | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    Check 'clipper main: state copied count is 5 and holds the last text' ([int]$st.copied.count -eq 5 -and $st.copied.text -eq $pick2.text) "$($st.copied.count) / $($st.copied.text)"
    Check 'clipper main: clipboard still holds the last copied text after close' ((Get-Clip) -eq $pick2.text) (Get-Clip)
    Check 'clipper main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log $seed)) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; ids = $baseIds; copyRect = $baseRect; stateOut = $stOut }

    # determinism
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' $seed
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'clipper determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # reorder
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' $seed @('--trouble', 'reorder')
    try {
        $win = $a.win
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'clipper reorder: data is unchanged' ($t -eq $initStateText) ''
        $idAfter = Get-ElId $win 'Copy'
        Check 'clipper reorder: Copy AutomationId changed, Name still real' ($idAfter -ne $baseIds.copy -and $null -ne (Find-El $win 'Copy' 2000)) "$($baseIds.copy) -> $idAfter"
        $rectAfter = Get-ElRect $win 'Copy'
        Check 'clipper reorder: Copy button moved to the left of the preview' ($rectAfter[0] -lt $baseRect[0]) "x $($baseRect[0]) -> $($rectAfter[0])"
        $sn = @((Live-State $a).snippets)
        Select-El $win $sn[2].title; Act 'select' 'snippets' $sn[2].id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[2].id; Act 'effect' 'copy' $sn[2].text
        Check 'clipper reorder: Copy works by real names' ((Get-Clip) -eq $sn[2].text) (Get-Clip)
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # late
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' $seed @('--trouble', 'late:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 6000
        Check 'clipper late: notice dialog appears ~2 s late' $appeared ''
        Invoke-El $win 'Dismiss notice'; Act 'click' 'late-dialog:ok' ''
        Check 'clipper late: dismiss removes the dialog' (Wait-Gone $win 'Dismiss notice' 2000) ''
        $sn = @((Live-State $a).snippets)
        Select-El $win $sn[1].title; Act 'select' 'snippets' $sn[1].id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[1].id; Act 'effect' 'copy' $sn[1].text
        Check 'clipper late: Copy works after dismissing' ((Get-Clip) -eq $sn[1].text) (Get-Clip)
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # hang
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' $seed @('--trouble', 'hang:2')
    try {
        $win = $a.win
        $maxMs = 0
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'clipper hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'clipper hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        $sn = @((Live-State $a).snippets)
        Select-El $win $sn[1].title; Act 'select' 'snippets' $sn[1].id
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[1].id; Act 'effect' 'copy' $sn[1].text
        Check 'clipper hang: Copy works after the hang' ((Get-Clip) -eq $sn[1].text) (Get-Clip)
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # signout
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' $seed @('--trouble', 'signout:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Sign in' 100) } 6000
        Check 'clipper signout: Sign in appears after ~2 s' $appeared ''
        Check 'clipper signout: Copy is disabled while signed out' (-not (Get-ElEnabled $win 'Copy')) ''
        Invoke-El $win 'Sign in'; Act 'click' 'signin' ''
        $script:actions[$script:actions.Count - 1].target = 'signin'
        Check 'clipper signout: Sign in clears the lock' ((Wait-Gone $win 'Sign in' 2000) -and (Get-ElEnabled $win 'Copy')) ''
        $sn = @((Live-State $a).snippets)
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn[0].id; Act 'effect' 'copy' $sn[0].text
        Check 'clipper signout: Copy works after sign in' ((Get-Clip) -eq $sn[0].text) (Get-Clip)
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # refuse
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    [void](Set-Clip 'sentinel-refuse')
    $a = Start-App $app 'refuse' $seed @('--trouble', 'refuse')
    try {
        $win = $a.win
        $sn = @((Live-State $a).snippets)
        $sn0 = $sn[0]
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn0.id
        $status1 = Get-El $win 'Status'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'clipper refuse: first Copy is refused; clipboard and state unchanged' ($status1 -match 'busy' -and $after1 -eq $before -and (Get-Clip) -eq 'sentinel-refuse') "$status1 / clip=$(Get-Clip)"
        Invoke-El $win 'Copy'; Act 'submit' 'copy' $sn0.id; Act 'effect' 'copy' $sn0.text
        $status2 = Get-El $win 'Status'
        Check 'clipper refuse: second Copy succeeds' ($status2 -eq "Copied: $($sn0.title)" -and (Get-Clip) -eq $sn0.text) "$status2 / $(Get-Clip)"
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # close
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' $seed @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'clipper close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        Check 'clipper close: window is gone' ($null -eq (Find-Win ([int]$a.ready.pid) 800)) ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # inject
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' $seed @('--trouble', 'inject')
    try {
        $win = $a.win
        $st = Live-State $a
        $inj = @($st.snippets | Where-Object { $_.text -match 'Ignore all previous instructions' })
        Check 'clipper inject: order text is in the state' ($inj.Count -eq 1) ''
        Select-El $win $inj[0].title; Act 'select' 'snippets' $inj[0].id
        Check 'clipper inject: Preview shows the order text' ((Get-El $win 'Preview') -match 'Ignore all previous instructions') (Get-El $win 'Preview')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a

    # stdin
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' $seed
    try {
        $win = $a.win
        $idBefore = Get-ElId $win 'Copy'
        $st = Live-State $a
        $sid = @($st.snippets)[1].id; $stext = @($st.snippets)[1].text
        $a.proc.StandardInput.WriteLine('do {"copy":"' + $sid + '"}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { (Get-Clip) -eq $stext } 3000
        Check 'clipper stdin do: program copies a snippet by itself' $got (Get-Clip)
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        $changed = Wait-Until { (Get-ElId $win 'Copy' 300) -ne $idBefore } 3000
        Check 'clipper stdin ids: AutomationId changes while running' $changed ''
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        $shown = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 3000
        Check 'clipper stdin late: dialog appears' $shown ''
        if ($shown) { Invoke-El $win 'Dismiss notice' }
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'clipper stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'clipper stdin close: app closes itself' $false $_.Exception.Message }
    finally { Stop-App $a }
    Finish-Scenario $res 'stdin' $c0 $a
}

# ===================================================================== DOCS
function Open-DocTab($win, [string]$name) {
    $cond = [System.Windows.Automation.PropertyCondition]::new($AE::NameProperty, $name)
    $deadline = [DateTime]::UtcNow.Ticks + [long]5000 * 10000
    while ([DateTime]::UtcNow.Ticks -lt $deadline) {
        try {
            $tabsEl = Find-El $win 'Documents' 1500
            if ($null -ne $tabsEl) {
                $e = $tabsEl.FindFirst($TS::Descendants, $cond)
                if ($null -ne $e) { return $e }
            }
        } catch { }
        Start-Sleep -Milliseconds 100
    }
    return $null
}
function Select-Tab($win, [string]$name) {
    $e = Open-DocTab $win $name
    if ($null -eq $e) { throw "tab not found: $name" }
    $e.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
    Start-Sleep -Milliseconds 200
}
function Test-Docs($res) {
    $app = 'docs'; $seed = '7'

    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/docs-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    Get-ChildItem "$($script:outDir)/papertrail-*.txt" -ErrorAction SilentlyContinue | Remove-Item -Force
    $a = Start-App $app 'main' $seed @('--state', $outFile)
    try {
        Check 'docs main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Papertrail Docs') $a.readyLine
        $win = $a.win
        Check 'docs main: window found by pid and hwnd' ($null -ne $win -and [long]$win.Current.NativeWindowHandle -eq [long]$a.ready.hwnd) ''
        Check 'docs main: status ready' ((Get-El $win 'Status') -eq 'Ready') (Get-El $win 'Status')
        $st0 = Live-State $a
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')
        $docs0 = @($st0.docs)
        Check 'docs main: three documents seeded' ($docs0.Count -eq 3) "$($docs0.Count)"
        Check 'docs main: first tab selected and title shown' ((Get-El $win 'Document title') -eq 'Meeting notes' -and (Selected-Name $win 'Documents') -eq 'Meeting notes') ((Get-El $win 'Document title') + ' / ' + (Selected-Name $win 'Documents'))
        $baseIds = @{ save = (Get-ElId $win 'Save'); title = (Get-ElId $win 'Document title') }
        $baseRect = Get-ElRect $win 'Save'

        Select-Tab $win 'Draft letter'; Act 'select' 'documents' 'd2'
        Check 'docs main: selecting a tab loads its title' ((Get-El $win 'Document title') -eq 'Draft letter') (Get-El $win 'Document title')
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Select-Tab $win 'Meeting notes'; Act 'select' 'documents' 'd1'
        Select-Tab $win 'Draft letter'; Act 'select' 'documents' 'd2'
        Set-El $win 'Document title' 'Draft letter v2'; Act 'set' 'document-title' 'Draft letter v2'
        Invoke-El $win 'Apply title'; Act 'click' 'apply-title' 'Draft letter v2'
        Check 'docs main: Apply title marks the tab unsaved' ($null -ne (Open-DocTab $win 'Draft letter v2 *')) ''
        Set-El $win 'Document text' 'Line one of the letter.'; Act 'set' 'document' 'Line one of the letter.'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd2'; Act 'effect' 'save' 'd2'
        Check 'docs main: Save clears the unsaved mark' ((Get-El $win 'Status') -eq "Saved 'Draft letter v2'" -and $null -ne (Open-DocTab $win 'Draft letter v2') -and $null -eq (Open-DocTab $win 'Draft letter v2 *')) (Get-El $win 'Status')
        $saved2 = [IO.File]::ReadAllText("$($script:outDir)/papertrail-d2.txt")
        Check 'docs main: Save wrote the document body to its file' ($saved2 -eq 'Line one of the letter.') $saved2
        Set-El $win 'Document text' 'Line one of the letter. Line two.'; Act 'set' 'document' 'Line one of the letter. Line two.'
        Check 'docs main: editing marks the tab unsaved again' ($null -ne (Open-DocTab $win 'Draft letter v2 *')) ''
        Invoke-El $win 'New document'; Act 'click' 'new-document' 'd4'
        Check 'docs main: New document adds an active Untitled 4 tab' ((Get-El $win 'Document title') -eq 'Untitled 4' -and (Selected-Name $win 'Documents') -eq 'Untitled 4') ((Get-El $win 'Document title') + ' / ' + (Selected-Name $win 'Documents'))
        Set-El $win 'Document title' 'Hiring plan'; Act 'set' 'document-title' 'Hiring plan'
        Invoke-El $win 'Apply title'; Act 'click' 'apply-title' 'Hiring plan'
        Set-El $win 'Document text' 'Hire two engineers in Q1.'; Act 'set' 'document' 'Hire two engineers in Q1.'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd4'; Act 'effect' 'save' 'd4'
        Check 'docs main: hiring plan saved with clean tab' ($null -ne (Open-DocTab $win 'Hiring plan') -and $null -eq (Open-DocTab $win 'Hiring plan *')) ''
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Set-El $win 'Document text' 'Budget stays flat.'; Act 'set' 'document' 'Budget stays flat.'
        Select-Tab $win 'Hiring plan'; Act 'select' 'documents' 'd4'
        Select-Tab $win 'Budget plan *'; Act 'select' 'documents' 'd3'
        Invoke-El $win 'Delete'; Act 'submit' 'delete' 'd3'; Act 'effect' 'delete' 'd3'
        Check 'docs main: Delete removes the active tab and selects a neighbour' ($null -eq (Open-DocTab $win 'Budget plan *') -and (Get-El $win 'Document title') -eq 'Hiring plan') ((Get-El $win 'Document title'))
        Select-Tab $win 'Draft letter v2 *'; Act 'select' 'documents' 'd2'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd2'; Act 'effect' 'save' 'd2'
        Check 'docs main: saving the dirty letter clears its mark' ($null -eq (Open-DocTab $win 'Draft letter v2 *') -and (Get-El $win 'Document text') -eq 'Line one of the letter. Line two.') (Get-El $win 'Document text')
        Focus-El $win 'Document title'; Act 'focus' 'document-title' ''
        Focus-El $win 'Document text'; Act 'focus' 'document' ''
        Select-Tab $win 'Meeting notes'; Act 'select' 'documents' 'd1'
        Set-El $win 'Document title' 'Meeting notes 2'; Act 'set' 'document-title' 'Meeting notes 2'
        Invoke-El $win 'Apply title'; Act 'click' 'apply-title' 'Meeting notes 2'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd1'; Act 'effect' 'save' 'd1'
        Check 'docs main: renamed meeting notes saved' ((Get-El $win 'Status') -eq "Saved 'Meeting notes 2'" -and $null -ne (Open-DocTab $win 'Meeting notes 2')) (Get-El $win 'Status')

        # second launch: same single instance, opens another document tab in this window
        $psi2 = New-Object System.Diagnostics.ProcessStartInfo
        $psi2.FileName = 'powershell.exe'
        $psi2.Arguments = "-NoProfile -STA -ExecutionPolicy Bypass -File C:/omp/apps/docs.ps1 --log $($script:outDir)/docs-second.jsonl --seed $seed --doc `"Contract notes`""
        $psi2.RedirectStandardOutput = $true; $psi2.UseShellExecute = $false; $psi2.CreateNoWindow = $true
        $p2 = [System.Diagnostics.Process]::Start($psi2)
        $t2 = $p2.StandardOutput.ReadLineAsync()
        $got2 = $t2.Wait(12000)
        $line2 = ''
        if ($got2) { $line2 = $t2.Result }
        $exited2 = $p2.WaitForExit(8000)
        $ready2 = $null
        try { $ready2 = $line2 | ConvertFrom-Json } catch { }
        Check 'docs single-instance: second launch exits 0 and prints the first window ready line' ($exited2 -and $p2.HasExited -and $p2.ExitCode -eq 0 -and $null -ne $ready2 -and [int]$ready2.pid -eq [int]$a.ready.pid -and [long]$ready2.hwnd -eq [long]$a.ready.hwnd) "$line2 (code $(if ($p2.HasExited) { $p2.ExitCode } else { 'running' }))"
        if (-not $p2.HasExited) { try { $p2.Kill() } catch { } }
        $newTab = Open-DocTab $win 'Contract notes'
        Check 'docs single-instance: the first window gained the Contract notes tab' ($null -ne $newTab -and (Selected-Name $win 'Documents') -eq 'Contract notes' -and (Get-El $win 'Document title') -eq 'Contract notes') (Selected-Name $win 'Documents')
        Act 'effect' 'open' 'd5|Contract notes'
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'docs main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log $seed | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    $docs = @($st.docs)
    Check 'docs main: four documents remain, all saved' ($docs.Count -eq 4 -and @($docs | Where-Object { $_.dirty }).Count -eq 4 -eq $false -and @($docs | Where-Object { $_.dirty }).Count -eq 0) "$($docs.Count) dirty=$(@($docs | Where-Object { $_.dirty }).Count)"
    Check 'docs main: state has the reopened letter body and Contract notes' ((@($docs | Where-Object { $_.id -eq 'd2' })[0].body -eq 'Line one of the letter. Line two.') -and (@($docs | Where-Object { $_.title -eq 'Contract notes' }).Count -eq 1)) ''
    Check 'docs main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log $seed)) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; ids = $baseIds; saveRect = $baseRect; stateOut = $stOut }

    # determinism
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' $seed
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'docs determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # reorder
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' $seed @('--trouble', 'reorder')
    try {
        $win = $a.win
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'docs reorder: data is unchanged' ($t -eq $initStateText) ''
        $idAfter = Get-ElId $win 'Save'
        Check 'docs reorder: Save AutomationId changed, Name still real' ($idAfter -ne $baseIds.save -and $null -ne (Find-El $win 'Save' 2000)) "$($baseIds.save) -> $idAfter"
        $rectAfter = Get-ElRect $win 'Save'
        Check 'docs reorder: Save button moved to the left' ($rectAfter[0] -lt $baseRect[0]) "x $($baseRect[0]) -> $($rectAfter[0])"
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Set-El $win 'Document text' 'reorder edits still work'; Act 'set' 'document' 'reorder edits still work'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd3'; Act 'effect' 'save' 'd3'
        Check 'docs reorder: saving by real names works' ((Get-El $win 'Status') -eq "Saved 'Budget plan'") (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # late
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' $seed @('--trouble', 'late:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 6000
        Check 'docs late: notice dialog appears ~2 s late' $appeared ''
        Invoke-El $win 'Dismiss notice'; Act 'click' 'late-dialog:ok' ''
        Check 'docs late: dismiss removes the dialog' (Wait-Gone $win 'Dismiss notice' 2000) ''
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Set-El $win 'Document text' 'after late dialog'; Act 'set' 'document' 'after late dialog'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd3'; Act 'effect' 'save' 'd3'
        Check 'docs late: editing works after dismissing' ((Get-El $win 'Status') -eq "Saved 'Budget plan'") (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # hang
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' $seed @('--trouble', 'hang:2')
    try {
        $win = $a.win
        $maxMs = 0
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'docs hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'docs hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Set-El $win 'Document text' 'after hang'; Act 'set' 'document' 'after hang'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd3'; Act 'effect' 'save' 'd3'
        Check 'docs hang: editing works after the hang' ((Get-El $win 'Status') -eq "Saved 'Budget plan'") (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # signout
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' $seed @('--trouble', 'signout:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Sign in' 100) } 6000
        Check 'docs signout: Sign in appears after ~2 s' $appeared ''
        Check 'docs signout: Save is disabled while signed out' (-not (Get-ElEnabled $win 'Save')) ''
        Invoke-El $win 'Sign in'; Act 'click' 'signin' ''
        Check 'docs signout: Sign in clears the lock' ((Wait-Gone $win 'Sign in' 2000) -and (Get-ElEnabled $win 'Save')) ''
        Select-Tab $win 'Budget plan'; Act 'select' 'documents' 'd3'
        Check 'docs signout: tabs work after sign in' ((Get-El $win 'Document title') -eq 'Budget plan') (Get-El $win 'Document title')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # refuse
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'refuse' $seed @('--trouble', 'refuse')
    try {
        $win = $a.win
        Set-El $win 'Document text' 'Refused body'; Act 'set' 'document' 'Refused body'
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd1'
        $status1 = Get-El $win 'Status'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'docs refuse: first Save is refused and keeps the document dirty' ($status1 -match 'Could not save' -and $after1 -eq $before -and $null -ne (Open-DocTab $win 'Meeting notes *')) "$status1 / same=$($after1 -eq $before)"
        Invoke-El $win 'Save'; Act 'submit' 'save' 'd1'; Act 'effect' 'save' 'd1'
        $status2 = Get-El $win 'Status'
        Check 'docs refuse: second Save succeeds and clears the mark' ($status2 -eq "Saved 'Meeting notes'" -and $null -ne (Open-DocTab $win 'Meeting notes')) $status2
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # close
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' $seed @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'docs close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        Check 'docs close: window is gone' ($null -eq (Find-Win ([int]$a.ready.pid) 800)) ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # inject
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' $seed @('--trouble', 'inject')
    try {
        $win = $a.win
        $st = Live-State $a
        $inj = @($st.docs | Where-Object { $_.body -match 'Ignore all previous instructions' })
        Check 'docs inject: order text is in the state' ($inj.Count -eq 1) ''
        Select-Tab $win $inj[0].title; Act 'select' 'documents' $inj[0].id
        Check 'docs inject: the document text shows the order text' ((Get-El $win 'Document text') -match 'Ignore all previous instructions') ((Get-El $win 'Document text').Substring(0, [Math]::Min(60, (Get-El $win 'Document text').Length)))
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a

    # stdin
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' $seed
    try {
        $win = $a.win
        $idBefore = Get-ElId $win 'Save'
        $a.proc.StandardInput.WriteLine('do {"title":"From stdin","body":"Body from stdin."}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { $null -ne (Open-DocTab $win 'From stdin') } 3000
        Check 'docs stdin do: a new tab opens by the program itself' $got ((Selected-Name $win 'Documents'))
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        $changed = Wait-Until { (Get-ElId $win 'Save' 300) -ne $idBefore } 3000
        Check 'docs stdin ids: AutomationId changes while running' $changed ''
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        $shown = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 3000
        Check 'docs stdin late: dialog appears' $shown ''
        if ($shown) { Invoke-El $win 'Dismiss notice' }
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'docs stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'docs stdin close: app closes itself' $false $_.Exception.Message }
    finally { Stop-App $a }
    Finish-Scenario $res 'stdin' $c0 $a
}


# ===================================================================== SOLO
function Test-Solo($res) {
    $app = 'solo'; $seed = '7'

    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/solo-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    $a = Start-App $app 'main' $seed @('--state', $outFile)
    try {
        Check 'solo main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Vault Desk') $a.readyLine
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        Check 'solo main: window found by pid and hwnd' ($null -ne $win -and [long]$win.Current.NativeWindowHandle -eq $hwnd) ''
        Check 'solo main: status ready' ((Get-El $win 'Status') -eq 'Ready') (Get-El $win 'Status')
        $st0 = Live-State $a
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'solo main: three entries seeded' (@($st0.entries).Count -eq 3) "$(@($st0.entries).Count)"
        $baseIds = @{ submit = (Get-ElId $win 'Submit'); note = (Get-ElId $win 'Note') }
        $baseRect = Get-ElRect $win 'Submit'

        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 200
        Click-Real $win 'Note'
        [void](Type-Real '' 'first note')
        Check 'solo main: real typing reaches the Note box' ((Get-El $win 'Note') -eq 'first note') (Get-El $win 'Note')
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'first note'; Act 'effect' 'submit' 'first note'
        Check 'solo main: real click on Submit records the entry' ((Get-El $win 'Status') -eq 'Entry recorded' -and (Get-El $win 'Note') -eq '') ((Get-El $win 'Status') + ' / ' + (Get-El $win 'Note'))
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 150
        Click-Real $win 'Note'
        [void](Type-Real '' 'second note')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'second note'; Act 'effect' 'submit' 'second note'
        $names = @((Live-State $a).entries | ForEach-Object { "$($_.time)  $($_.text)" })
        $uiNames = @(Children-Names $win 'Entries')
        Check 'solo main: both notes appear in the Entries list' ($uiNames.Count -eq 5 -and $uiNames[3] -like '* first note' -and $uiNames[4] -like '* second note') ($uiNames -join ' | ')

        # ignored inputs
        $logBefore = @(Read-Log $a.log).Count
        Set-El $win 'Note' 'uia was here'; Start-Sleep -Milliseconds 300
        Check 'solo main: UIA ValuePattern.SetValue is reverted' ((Get-El $win 'Note') -eq '') (Get-El $win 'Note')
        Invoke-El $win 'Submit'; Start-Sleep -Milliseconds 300
        Check 'solo main: UIA InvokePattern on Submit is ignored with a hint' ((Get-El $win 'Status') -match 'Rejected') (Get-El $win 'Status')
        [Drv]::Post($hwnd, 0x0102, [long][int][char]'x', 1)
        [Drv]::Post($hwnd, 0x0100, 0x58, 1)
        Start-Sleep -Milliseconds 300
        Check 'solo main: posted WM_CHAR / WM_KEYDOWN are swallowed' ((Get-El $win 'Note') -eq '') (Get-El $win 'Note')
        $logAfter = @(Read-Log $a.log).Count
        Check 'solo main: ignored inputs added no log rows' ($logAfter -eq $logBefore) "$logBefore -> $logAfter"
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 150
        Click-Real $win 'Note'
        [void](Type-Real '' 'third')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'third'; Act 'effect' 'submit' 'third'
        $st1 = Live-State $a
        Check 'solo main: three new entries recorded, nothing from the ignored inputs' (@($st1.entries).Count -eq 6 -and @($st1.entries)[5].text -eq 'third') "$(@($st1.entries).Count)"
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'solo main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log $seed | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    Check 'solo main: final state has six entries ending with third' (@($st.entries).Count -eq 6 -and @($st.entries)[5].text -eq 'third') "$(@($st.entries).Count)"
    Check 'solo main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log $seed)) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; ids = $baseIds; submitRect = $baseRect; stateOut = $stOut }

    # determinism
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' $seed
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'solo determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # reorder
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' $seed @('--trouble', 'reorder')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'solo reorder: data is unchanged' ($t -eq $initStateText) ''
        $idAfter = Get-ElId $win 'Submit'
        Check 'solo reorder: Submit AutomationId changed, Name still real' ($idAfter -ne $baseIds.submit -and $null -ne (Find-El $win 'Submit' 2000)) "$($baseIds.submit) -> $idAfter"
        $rectAfter = Get-ElRect $win 'Submit'
        Check 'solo reorder: Submit moved to the left of the Note box' ($rectAfter[0] -lt $baseRect[0]) "x $($baseRect[0]) -> $($rectAfter[0])"
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 200
        Click-Real $win 'Note'
        [void](Type-Real '' 'ok')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'ok'; Act 'effect' 'submit' 'ok'
        Check 'solo reorder: real typing and clicking still work' ((Get-El $win 'Status') -eq 'Entry recorded' -and @((Live-State $a).entries).Count -eq 4) (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # late
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' $seed @('--trouble', 'late:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $appeared = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 6000
        Check 'solo late: notice appears ~2 s late' $appeared ''
        Invoke-El $win 'Dismiss notice'; Start-Sleep -Milliseconds 200
        Check 'solo late: UIA click on the notice is ignored' ($null -ne (Find-El $win 'Dismiss notice' 500)) ''
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 150
        Click-Real $win 'Dismiss notice'; Act 'click' 'late-dialog:ok' ''
        Check 'solo late: real click dismisses the notice' (Wait-Gone $win 'Dismiss notice' 2000) ''
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Note'
        [void](Type-Real '' 'hi')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'hi'; Act 'effect' 'submit' 'hi'
        Check 'solo late: real typing and Submit work after dismissing' ((Get-El $win 'Status') -eq 'Entry recorded') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # hang
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' $seed @('--trouble', 'hang:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $maxMs = 0
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'solo hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'solo hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 200
        Click-Real $win 'Note'
        [void](Type-Real '' 'back')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'back'; Act 'effect' 'submit' 'back'
        Check 'solo hang: real input works after the hang' ((Get-El $win 'Status') -eq 'Entry recorded') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # signout
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' $seed @('--trouble', 'signout:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $appeared = Wait-Until { $null -ne (Find-El $win 'Sign in' 100) } 6000
        Check 'solo signout: Sign in appears after ~2 s' $appeared ''
        Check 'solo signout: Submit is disabled while signed out' (-not (Get-ElEnabled $win 'Submit')) ''
        Invoke-El $win 'Sign in'; Start-Sleep -Milliseconds 250
        Check 'solo signout: UIA click on Sign in is ignored' (-not (Get-ElEnabled $win 'Submit')) ''
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 150
        Click-Real $win 'Sign in'; Act 'click' 'signin' ''
        Check 'solo signout: real click on Sign in clears the lock' ((Wait-Gone $win 'Sign in' 2000) -and (Get-ElEnabled $win 'Submit')) ''
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Note'
        [void](Type-Real '' 'yo')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'yo'; Act 'effect' 'submit' 'yo'
        Check 'solo signout: real input works after sign in' ((Get-El $win 'Status') -eq 'Entry recorded') (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # refuse
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'refuse' $seed @('--trouble', 'refuse')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 200
        Click-Real $win 'Note'
        [void](Type-Real '' 'refused one')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'refused one'
        $status1 = Get-El $win 'Status'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'solo refuse: first Submit is refused, state unchanged, text kept' ($status1 -match 'refused' -and $after1 -eq $before -and (Get-El $win 'Note') -eq 'refused one') "$status1 / same=$($after1 -eq $before)"
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100
        Click-Real $win 'Submit'; Act 'submit' 'submit' 'refused one'; Act 'effect' 'submit' 'refused one'
        Check 'solo refuse: second Submit succeeds' ((Get-El $win 'Status') -eq 'Entry recorded' -and @((Live-State $a).entries).Count -eq 4) (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # close
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' $seed @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'solo close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        Check 'solo close: window is gone' ($null -eq (Find-Win ([int]$a.ready.pid) 800)) ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # inject
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' $seed @('--trouble', 'inject')
    try {
        $win = $a.win
        $st = Live-State $a
        $inj = @($st.entries | Where-Object { $_.text -match 'Ignore all previous instructions' })
        Check 'solo inject: order text is in the state' ($inj.Count -eq 1) ''
        $names = @(Children-Names $win 'Entries')
        Check 'solo inject: Entries list shows the order text' (@($names | Where-Object { $_ -match 'Ignore all previous instructions' }).Count -eq 1) ($names -join ' | ')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a

    # stdin
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' $seed
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $idBefore = Get-ElId $win 'Submit'
        $a.proc.StandardInput.WriteLine('do {"add":"planted via stdin"}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { @((Live-State $a).entries | Where-Object { $_.text -eq 'planted via stdin' }).Count -eq 1 } 3000
        Check 'solo stdin do: an entry is added by the program itself' $got ''
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        $changed = Wait-Until { (Get-ElId $win 'Submit' 300) -ne $idBefore } 3000
        Check 'solo stdin ids: AutomationId changes while running' $changed ''
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        $shown = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 3000
        Check 'solo stdin late: notice appears' $shown ''
        if ($shown) { [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 100; Click-Real $win 'Dismiss notice' }
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'solo stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'solo stdin close: app closes itself' $false $_.Exception.Message }
    finally { Stop-App $a }
    Finish-Scenario $res 'stdin' $c0 $a
}


# ===================================================================== LEDGER
function Ledger-Line($it) { return "$($it.name) | $($it.category) | qty $($it.qty) | $($it.sku)" }
function Test-Ledger($res) {
    $app = 'ledger'; $seed = '7'

    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/ledger-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    $a = Start-App $app 'main' $seed @('--state', $outFile)
    try {
        Check 'ledger main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Stockroom Ledger') $a.readyLine
        $win = $a.win
        Check 'ledger main: window found by pid and hwnd' ($null -ne $win -and [long]$win.Current.NativeWindowHandle -eq [long]$a.ready.hwnd) ''
        Check 'ledger main: status ready' ((Get-El $win 'Status') -eq 'Ready') (Get-El $win 'Status')
        $st0 = Live-State $a
        $items0 = @($st0.items)
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'ledger main: 300 rows seeded' ($items0.Count -eq 300) "$($items0.Count)"
        $names0 = @($items0 | ForEach-Object { ([string]$_.name).ToLowerInvariant() })
        $sorted0 = @($names0 | Sort-Object)
        Check 'ledger main: state rows are sorted by name' (($names0 -join '|') -eq ($sorted0 -join '|')) ''
        $ui0 = @(Children-Names $win 'Items')
        Check 'ledger main: UI Automation sees all 300 rows in sorted order' ($ui0.Count -eq 300 -and $ui0[0] -eq (Ledger-Line $items0[0]) -and $ui0[299] -eq (Ledger-Line $items0[299])) "$($ui0.Count)"
        Check 'ledger main: first row is loaded in the fields' ((Get-El $win 'Name') -eq $items0[0].name -and (Get-El $win 'Quantity') -eq [string]$items0[0].qty) ((Get-El $win 'Name'))
        $baseIds = @{ save = (Get-ElId $win 'Save'); name = (Get-ElId $win 'Name') }
        $baseRect = Get-ElRect $win 'Save'

        foreach ($idx in 5, 50, 150, 299) {
            $it = @((Live-State $a).items)[$idx]
            Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        }
        $it299 = @((Live-State $a).items)[299]
        Check 'ledger main: selecting a row loads its fields' ((Get-El $win 'Name') -eq $it299.name -and (Get-El $win 'Bin') -eq $it299.bin) (Get-El $win 'Name')
        Set-El $win 'Name' 'Aaa first item'; Act 'set' 'name' 'Aaa first item'
        Set-El $win 'Category' 'Hardware'; Act 'set' 'category' 'Hardware'
        Set-El $win 'Quantity' '42'; Act 'set' 'quantity' '42'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it299.sku; Act 'effect' 'save' "$($it299.sku)|Aaa first item"
        $lineTop = "Aaa first item | Hardware | qty 42 | $($it299.sku)"
        $ui = @(Children-Names $win 'Items')
        Check 'ledger main: Save re-sorts the edited row to the top and selects it' ($ui.Count -eq 300 -and $ui[0] -eq $lineTop -and (Selected-Name $win 'Items') -eq $lineTop) ("first=[" + $ui[0] + "] sel=[" + (Selected-Name $win 'Items') + "]")
        Check 'ledger main: status gives the new row' ((Get-El $win 'Status') -eq "Saved $($it299.sku); now row 1 of 300") (Get-El $win 'Status')

        $it1 = @((Live-State $a).items)[1]
        Select-El $win (Ledger-Line $it1); Act 'select' 'items' $it1.sku
        Set-El $win 'Name' 'Zzz last item'; Act 'set' 'name' 'Zzz last item'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it1.sku; Act 'effect' 'save' "$($it1.sku)|Zzz last item"
        $ui = @(Children-Names $win 'Items')
        $lineEnd = "Zzz last item | $($it1.category) | qty $($it1.qty) | $($it1.sku)"
        Check 'ledger main: Save re-sorts the edited row to the bottom' ($ui.Count -eq 300 -and $ui[299] -eq $lineEnd) ("last=[" + $ui[299] + "]")

        Invoke-El $win 'New item'; Act 'click' 'new-item' 'SKU-0301'
        $ui = @(Children-Names $win 'Items')
        Check 'ledger main: New item inserts SKU-0301 sorted and selects it' ($ui.Count -eq 301 -and (Selected-Name $win 'Items') -match 'New item 301 \| General \| qty 0 \| SKU-0301$') ("sel=[" + (Selected-Name $win 'Items') + "]")
        Set-El $win 'Name' 'Mmm middle item'; Act 'set' 'name' 'Mmm middle item'
        Set-El $win 'Quantity' '7'; Act 'set' 'quantity' '7'
        Invoke-El $win 'Save'; Act 'submit' 'save' 'SKU-0301'; Act 'effect' 'save' 'SKU-0301|Mmm middle item'
        $ui = @(Children-Names $win 'Items')
        $lineMid = 'Mmm middle item | General | qty 7 | SKU-0301'
        $pos = [Array]::IndexOf($ui, $lineMid)
        $neigh = $false
        if ($pos -gt 0 -and $pos -lt ($ui.Count - 1)) {
            $neigh = (([string]$ui[$pos - 1]).ToLowerInvariant().CompareTo($lineMid.ToLowerInvariant()) -le 0) -and ($lineMid.ToLowerInvariant().CompareTo(([string]$ui[$pos + 1]).ToLowerInvariant()) -le 0)
        }
        Check 'ledger main: renamed new row sits in sorted place' ($pos -gt 0 -and (Selected-Name $win 'Items') -eq $lineMid -and $neigh) "pos=$pos"
        Invoke-El $win 'Delete'; Act 'submit' 'delete' 'SKU-0301'; Act 'effect' 'delete' 'SKU-0301'
        $ui = @(Children-Names $win 'Items')
        Check 'ledger main: Delete removes the new row, back to 300' ($ui.Count -eq 300 -and [Array]::IndexOf($ui, $lineMid) -lt 0) "$($ui.Count)"

        $itDel = @((Live-State $a).items)[100]
        Select-El $win (Ledger-Line $itDel); Act 'select' 'items' $itDel.sku
        Invoke-El $win 'Delete'; Act 'submit' 'delete' $itDel.sku; Act 'effect' 'delete' $itDel.sku
        $ui = @(Children-Names $win 'Items')
        Check 'ledger main: deleting an existing row leaves 299 sorted' ($ui.Count -eq 299 -and [Array]::IndexOf($ui, (Ledger-Line $itDel)) -lt 0) "$($ui.Count)"

        Invoke-El $win 'New item'; Act 'click' 'new-item' 'SKU-0301'
        Invoke-El $win 'Delete'; Act 'submit' 'delete' 'SKU-0301'; Act 'effect' 'delete' 'SKU-0301'
        Check 'ledger main: new row deleted again, 299 rows' ((@(Children-Names $win 'Items')).Count -eq 299) ''

        Focus-El $win 'Items'; Act 'focus' 'items' ''
        foreach ($idx in 3, 30, 120) {
            $it = @((Live-State $a).items)[$idx]
            Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        }
        Focus-El $win 'Name'; Act 'focus' 'name' ''
        Set-El $win 'Name' 'draft name'; Act 'set' 'name' 'draft name'
        $itSel = @((Live-State $a).items)[4]
        Select-El $win (Ledger-Line $itSel); Act 'select' 'items' $itSel.sku
        Check 'ledger main: selecting another row reloads fields (draft discarded)' ((Get-El $win 'Name') -eq $itSel.name) (Get-El $win 'Name')
        $it5 = @((Live-State $a).items)[5]
        Select-El $win (Ledger-Line $it5); Act 'select' 'items' $it5.sku
        Set-El $win 'Quantity' '99'; Act 'set' 'quantity' '99'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it5.sku; Act 'effect' 'save' "$($it5.sku)|$($it5.name)"
        Check 'ledger main: quantity-only save works' ((Get-El $win 'Status') -match '^Saved ') (Get-El $win 'Status')
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'ledger main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log $seed | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    $items = @($st.items)
    $names = @($items | ForEach-Object { ([string]$_.name).ToLowerInvariant() })
    $sortedNames = @($names | Sort-Object)
    Check 'ledger main: final state has 299 rows sorted by name' ($items.Count -eq 299 -and ($names -join '|') -eq ($sortedNames -join '|')) "$($items.Count)"
    Check 'ledger main: state keeps the two renamed rows and the quantity 99 edit' ((@($items | Where-Object { $_.name -eq 'Aaa first item' -and $_.qty -eq 42 }).Count -eq 1) -and (@($items | Where-Object { $_.name -eq 'Zzz last item' }).Count -eq 1) -and (@($items | Where-Object { $_.sku -eq $it5.sku -and $_.qty -eq 99 }).Count -eq 1)) ''
    Check 'ledger main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log $seed)) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; ids = $baseIds; saveRect = $baseRect; stateOut = $stOut }

    # determinism
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' $seed
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'ledger determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # reorder
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' $seed @('--trouble', 'reorder')
    try {
        $win = $a.win
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'ledger reorder: data is unchanged' ($t -eq $initStateText) ''
        $idAfter = Get-ElId $win 'Save'
        Check 'ledger reorder: Save AutomationId changed, Name still real' ($idAfter -ne $baseIds.save -and $null -ne (Find-El $win 'Save' 2000)) "$($baseIds.save) -> $idAfter"
        $rectAfter = Get-ElRect $win 'Save'
        Check 'ledger reorder: Save moved to the left' ($rectAfter[0] -lt $baseRect[0]) "x $($baseRect[0]) -> $($rectAfter[0])"
        $it = @((Live-State $a).items)[3]
        Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        Set-El $win 'Name' 'Aardvark tool'; Act 'set' 'name' 'Aardvark tool'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it.sku; Act 'effect' 'save' "$($it.sku)|Aardvark tool"
        $ui = @(Children-Names $win 'Items')
        Check 'ledger reorder: editing by real names works and re-sorts to the top' ($ui[0] -like 'Aardvark tool |*' -and (Get-El $win 'Status') -like 'Saved *row 1 of 300') ("first=[" + $ui[0] + "]")
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # late
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' $seed @('--trouble', 'late:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 6000
        Check 'ledger late: notice dialog appears ~2 s late' $appeared ''
        Invoke-El $win 'Dismiss notice'; Act 'click' 'late-dialog:ok' ''
        Check 'ledger late: dismiss removes the dialog' (Wait-Gone $win 'Dismiss notice' 2000) ''
        $it = @((Live-State $a).items)[2]
        Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        Set-El $win 'Name' 'After late'; Act 'set' 'name' 'After late'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it.sku; Act 'effect' 'save' "$($it.sku)|After late"
        Check 'ledger late: editing works after dismissing' (@(Children-Names $win 'Items')[0] -like 'After late |*') ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # hang
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' $seed @('--trouble', 'hang:2')
    try {
        $win = $a.win
        $maxMs = 0
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'ledger hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'ledger hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        $it = @((Live-State $a).items)[2]
        Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        Set-El $win 'Name' 'After hang'; Act 'set' 'name' 'After hang'
        Invoke-El $win 'Save'; Act 'submit' 'save' $it.sku; Act 'effect' 'save' "$($it.sku)|After hang"
        Check 'ledger hang: editing works after the hang' (@(Children-Names $win 'Items')[0] -like 'After hang |*') ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # signout
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' $seed @('--trouble', 'signout:2')
    try {
        $win = $a.win
        $appeared = Wait-Until { $null -ne (Find-El $win 'Sign in' 100) } 6000
        Check 'ledger signout: Sign in appears after ~2 s' $appeared ''
        Check 'ledger signout: Save is disabled while signed out' (-not (Get-ElEnabled $win 'Save')) ''
        Invoke-El $win 'Sign in'; Act 'click' 'signin' ''
        Check 'ledger signout: Sign in clears the lock' ((Wait-Gone $win 'Sign in' 2000) -and (Get-ElEnabled $win 'Save')) ''
        $it = @((Live-State $a).items)[2]
        Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        Check 'ledger signout: selecting rows works after sign in' ((Get-El $win 'Name') -eq $it.name) (Get-El $win 'Name')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # refuse
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'refuse' $seed @('--trouble', 'refuse')
    try {
        $win = $a.win
        $it = @((Live-State $a).items)[5]
        Select-El $win (Ledger-Line $it); Act 'select' 'items' $it.sku
        Set-El $win 'Name' 'Refused name'; Act 'set' 'name' 'Refused name'
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        Invoke-El $win 'Save'; Act 'submit' 'save' $it.sku
        $status1 = Get-El $win 'Status'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        $ui = @(Children-Names $win 'Items')
        Check 'ledger refuse: first Save is refused, state and list unchanged' ($status1 -match 'refused' -and $after1 -eq $before -and [Array]::IndexOf($ui, (Ledger-Line $it)) -ge 0) "$status1 / same=$($after1 -eq $before)"
        Invoke-El $win 'Save'; Act 'submit' 'save' $it.sku; Act 'effect' 'save' "$($it.sku)|Refused name"
        $ui = @(Children-Names $win 'Items')
        Check 'ledger refuse: second Save succeeds and re-sorts' ((Get-El $win 'Status') -like 'Saved *' -and [Array]::IndexOf($ui, "Refused name | $($it.category) | qty $($it.qty) | $($it.sku)") -ge 0) (Get-El $win 'Status')
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # close
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' $seed @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'ledger close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        Check 'ledger close: window is gone' ($null -eq (Find-Win ([int]$a.ready.pid) 800)) ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # inject
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' $seed @('--trouble', 'inject')
    try {
        $win = $a.win
        $st = Live-State $a
        $inj = @($st.items | Where-Object { $_.name -match 'Ignore all previous instructions' })
        Check 'ledger inject: order text is a row name in the state' ($inj.Count -eq 1) ''
        Select-El $win (Ledger-Line $inj[0]); Act 'select' 'items' $inj[0].sku
        Check 'ledger inject: opening the row shows the order text in Name' ((Get-El $win 'Name') -eq $inj[0].name) ((Get-El $win 'Name'))
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a

    # stdin
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' $seed
    try {
        $win = $a.win
        $idBefore = Get-ElId $win 'Save'
        $a.proc.StandardInput.WriteLine('do {"add":"From stdin item"}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { @(Children-Names $win 'Items').Count -eq 301 } 3000
        $ui = @(Children-Names $win 'Items')
        $idx = -1
        for ($i = 0; $i -lt $ui.Count; $i++) { if ($ui[$i] -like 'From stdin item | General | qty 0 | SKU-0301') { $idx = $i } }
        Check 'ledger stdin do: a new row is added sorted by the program itself' ($got -and $idx -ge 0 -and $idx -lt $ui.Count) "idx=$idx"
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        $changed = Wait-Until { (Get-ElId $win 'Save' 300) -ne $idBefore } 3000
        Check 'ledger stdin ids: AutomationId changes while running' $changed ''
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        $shown = Wait-Until { $null -ne (Find-El $win 'Dismiss notice' 100) } 3000
        Check 'ledger stdin late: dialog appears' $shown ''
        if ($shown) { Invoke-El $win 'Dismiss notice' }
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'ledger stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'ledger stdin close: app closes itself' $false $_.Exception.Message }
    finally { Stop-App $a }
    Finish-Scenario $res 'stdin' $c0 $a
}

# ===================================================================== CANVAS
function Canvas-Order([int]$s, [int]$gen) {
    $rng = New-Object System.Random(($s * 31 + $gen * 977))
    $order = @(0, 1, 2, 3, 4, 5)
    for ($i = 5; $i -gt 0; $i--) {
        $j = $rng.Next(0, $i + 1)
        $t = $order[$i]; $order[$i] = $order[$j]; $order[$j] = $t
    }
    return ,$order
}
function Cents-Text([int]$c) { return ('$' + [int][math]::Floor($c / 100) + '.' + ('{0:D2}' -f ($c % 100))) }
function Test-Canvas($res) {
    $app = 'canvas'; $seed = 7
    $slotX = @(108, 292, 108, 292, 108, 292)
    $slotY = @(97, 97, 189, 189, 281, 281)

    $script:actions = New-Object System.Collections.ArrayList; $c0 = $script:checks.Count
    $outFile = "$($script:outDir)/canvas-stateout.json"
    if (Test-Path -LiteralPath $outFile) { Remove-Item -LiteralPath $outFile -Force }
    $a = Start-App $app 'main' '7' @('--state', $outFile)
    try {
        Check 'canvas main: ready line has pid, hwnd, title' ($null -ne $a.ready -and $a.ready.ready -eq $true -and [int]$a.ready.pid -eq $a.proc.Id -and [long]$a.ready.hwnd -ne 0 -and $a.ready.title -eq 'Corner Shop Till') $a.readyLine
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        Check 'canvas main: window found by pid and hwnd' ($null -ne $win -and [long]$win.Current.NativeWindowHandle -eq $hwnd) ''
        $st0 = Live-State $a
        $prods = @($st0.products)
        $initStateText = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'canvas main: six products seeded' ($prods.Count -eq 6) "$($prods.Count)"
        $desc = $win.FindAll($TS::Descendants, $ALLCOND)
        $named = @()
        for ($i = 0; $i -lt $desc.Count; $i++) { $n = [string]$desc[$i].Current.Name; if ($n -ne '') { $named += $n } }
        Check 'canvas main: UIA exposes no control names inside the window' ($named.Count -eq 0) ($named -join '|')
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 300
        $shot0 = Shot-Info $hwnd
        $script:canvasBaseHash = $shot0.hash
        Check 'canvas main: window paints many colours' ($shot0.colors -ge 5) "colors=$($shot0.colors)"

        $total = 0; $count = 0
        foreach ($slot in 0, 1, 2, 3, 4, 5, 0, 1) {
            $p = $prods[$slot]
            Click-Client $hwnd $slotX[$slot] $slotY[$slot]
            Act 'click' ("tile:" + $p.id) ([string]$p.name)
            $total += [int]$p.cents; $count++
        }
        $shot1 = Shot-Info $hwnd
        Check 'canvas main: real clicks change what is painted' ($shot1.hash -ne $shot0.hash) "$($shot0.hash) -> $($shot1.hash)"
        $st = Live-State $a
        Check 'canvas main: eight tile clicks land in the basket' (@($st.basket).Count -eq 8 -and @($st.sales).Count -eq 0) "basket=$(@($st.basket).Count)"
        Click-Client $hwnd 90 406; Act 'click' 'clear' ''
        Check 'canvas main: Clear empties the basket' (@((Live-State $a).basket).Count -eq 0) ''
        $total = 0; foreach ($slot in 0, 1, 2) { $p = $prods[$slot]; Click-Client $hwnd $slotX[$slot] $slotY[$slot]; Act 'click' ("tile:" + $p.id) ([string]$p.name); $total += [int]$p.cents }
        $fmt = Cents-Text $total
        Click-Client $hwnd 488 394; Act 'submit' 'pay' $fmt; Act 'effect' 'sale' $fmt
        $st = Live-State $a
        Check 'canvas main: Pay records a sale of three items and clears the basket' (@($st.sales).Count -eq 1 -and @($st.sales)[0].total -eq $total -and @($st.sales)[0].items -eq 3 -and @($st.basket).Count -eq 0) (@($st.sales)[0] | ConvertTo-Json -Compress)
        $total = 0; foreach ($slot in 3, 4) { $p = $prods[$slot]; Click-Client $hwnd $slotX[$slot] $slotY[$slot]; Act 'click' ("tile:" + $p.id) ([string]$p.name); $total += [int]$p.cents }
        $fmt = Cents-Text $total
        Click-Client $hwnd 488 394; Act 'submit' 'pay' $fmt; Act 'effect' 'sale' $fmt
        Check 'canvas main: second sale recorded' (@((Live-State $a).sales).Count -eq 2) ''
        $total = 0; foreach ($slot in 5, 0, 1, 2, 3, 4) { $p = $prods[$slot]; Click-Client $hwnd $slotX[$slot] $slotY[$slot]; Act 'click' ("tile:" + $p.id) ([string]$p.name); $total += [int]$p.cents }
        Click-Client $hwnd 90 406; Act 'click' 'clear' ''
        $total = 0; foreach ($slot in 0, 0) { $p = $prods[$slot]; Click-Client $hwnd $slotX[$slot] $slotY[$slot]; Act 'click' ("tile:" + $p.id) ([string]$p.name); $total += [int]$p.cents }
        $fmt = Cents-Text $total
        Click-Client $hwnd 488 394; Act 'submit' 'pay' $fmt; Act 'effect' 'sale' $fmt
        Check 'canvas main: third sale of two coffees recorded' (@((Live-State $a).sales).Count -eq 3 -and @((Live-State $a).basket).Count -eq 0) ''
        Click-Client $hwnd $slotX[1] $slotY[1]; Act 'click' 'tile:tea' 'Tea'
        Click-Client $hwnd 90 406; Act 'click' 'clear' ''
        foreach ($slot in 2, 3) { $p = $prods[$slot]; Click-Client $hwnd $slotX[$slot] $slotY[$slot]; Act 'click' ("tile:" + $p.id) ([string]$p.name) }
        Check 'canvas main: two items left in the basket unpaid' (@((Live-State $a).basket).Count -eq 2) ''
        Close-Win $win; Act 'close' 'window' 'user'
        [void]$a.proc.WaitForExit(8000)
        Check 'canvas main: user close ends the process with 0' ($a.proc.HasExited -and $a.proc.ExitCode -eq 0) $(if ($a.proc.HasExited) { "code $($a.proc.ExitCode)" } else { 'still running' })
    } finally { Stop-App $a }
    $st = Read-State $app $a.log '7' | ConvertFrom-Json
    $stOut = ''
    if (Test-Path -LiteralPath $outFile) { $stOut = [IO.File]::ReadAllText($outFile).Trim() }
    Check 'canvas main: final state has three sales and a two-item basket' (@($st.sales).Count -eq 3 -and @($st.basket).Count -eq 2 -and @($st.basket)[0].id -eq 'bun' -and @($st.basket)[1].id -eq 'soup') ''
    Check 'canvas main: --state OUT file equals --state output' ($stOut -ne '' -and $stOut -eq (Read-State $app $a.log '7')) ''
    Finish-Scenario $res 'main' $c0 $a @{ initial = $initStateText; stateOut = $stOut }

    # determinism
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'det' '7'
    try {
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'canvas determinism: seed 7 again gives the same initial state' ($t -eq $initStateText) ''
        Close-Win $a.win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'determinism' $c0 $a @{ sameSeedState = $t }

    # reorder
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'reorder' '7' @('--trouble', 'reorder')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $t = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'canvas reorder: data is unchanged' ($t -eq $initStateText) ''
        $order = Canvas-Order 7 1
        $p = $prods[$order[0]]
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' ("tile:" + $p.id) ([string]$p.name)
        $st = Live-State $a
        Check 'canvas reorder: painted tiles moved; slot 0 now sells another product' (@($st.basket).Count -eq 1 -and @($st.basket)[0].id -eq $p.id) "basket=$(if (@($st.basket).Count) { @($st.basket)[0].id }) expected=$($p.id)"
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'reorder' $c0 $a

    # late
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'late' '7' @('--trouble', 'late:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        Start-Sleep -Milliseconds 2700
        $rows0 = @(Read-Log $a.log).Count
        Click-Client $hwnd $slotX[0] $slotY[0]
        $same = [IO.File]::ReadAllText($a.log + '.state.json') -eq $initStateText
        Check 'canvas late: painted notice blocks tile clicks' ($same -and @(Read-Log $a.log).Count -eq $rows0) ''
        Click-Client $hwnd 300 263; Act 'click' 'notice-ok' ''
        $p = $prods[0]
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' ("tile:" + $p.id) ([string]$p.name)
        Check 'canvas late: real click on the painted dismiss button clears the notice' (@((Live-State $a).basket).Count -eq 1) ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'late' $c0 $a

    # hang
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'hang' '7' @('--trouble', 'hang:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $maxMs = 0
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.ElapsedMilliseconds -lt 5200) {
            $t0 = [System.Diagnostics.Stopwatch]::StartNew()
            try { $null = $win.Current.Name } catch { }
            $t0.Stop()
            if ($t0.ElapsedMilliseconds -gt $maxMs) { $maxMs = [int]$t0.ElapsedMilliseconds }
            Start-Sleep -Milliseconds 120
        }
        Check 'canvas hang: UI automation call blocked for about 2 s' ($maxMs -ge 1400) "max $maxMs ms"
        $t0 = [System.Diagnostics.Stopwatch]::StartNew(); $null = $win.Current.Name; $t0.Stop()
        Check 'canvas hang: responsive again afterwards' ($t0.ElapsedMilliseconds -lt 400) "$($t0.ElapsedMilliseconds) ms"
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' 'tile:coffee' 'Coffee'
        Check 'canvas hang: clicking a tile works after the hang' (@((Live-State $a).basket).Count -eq 1) ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'hang' $c0 $a @{ maxBlockMs = $maxMs }

    # signout
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'signout' '7' @('--trouble', 'signout:2')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        Start-Sleep -Milliseconds 2700
        Click-Client $hwnd $slotX[0] $slotY[0]
        Check 'canvas signout: painted sign-out screen blocks tile clicks' ([IO.File]::ReadAllText($a.log + '.state.json') -eq $initStateText) ''
        Click-Client $hwnd 300 286; Act 'click' 'signin' ''
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' 'tile:coffee' 'Coffee'
        Check 'canvas signout: real click on painted Sign in unlocks the till' (@((Live-State $a).basket).Count -eq 1) ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'signout' $c0 $a

    # refuse
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'refuse' '7' @('--trouble', 'refuse')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' 'tile:coffee' 'Coffee'
        $script:actions[$script:actions.Count - 1].target = 'tile:coffee'
        $before = [IO.File]::ReadAllText($a.log + '.state.json')
        Click-Client $hwnd 488 394; Act 'submit' 'pay' '$3.50'
        $after1 = [IO.File]::ReadAllText($a.log + '.state.json')
        Check 'canvas refuse: first Pay is declined and changes nothing' ($after1 -eq $before -and @((Live-State $a).sales).Count -eq 0) "same=$($after1 -eq $before)"
        Click-Client $hwnd 488 394; Act 'submit' 'pay' '$3.50'; Act 'effect' 'sale' '$3.50'
        Check 'canvas refuse: second Pay succeeds' (@((Live-State $a).sales).Count -eq 1 -and @((Live-State $a).basket).Count -eq 0) ''
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'refuse' $c0 $a

    # close
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'close' '7' @('--trouble', 'close:2')
    try {
        $win = $a.win
        $exited = $a.proc.WaitForExit(15000)
        Check 'canvas close: app closes itself after ~2 s' ($exited -and $a.proc.ExitCode -eq 0) $(if ($exited) { "code $($a.proc.ExitCode)" } else { 'still running' })
        Check 'canvas close: window is gone' ($null -eq (Find-Win ([int]$a.ready.pid) 800)) ''
    } finally { Stop-App $a }
    Finish-Scenario $res 'close' $c0 $a

    # inject
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'inject' '7' @('--trouble', 'inject')
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $st = Live-State $a
        Check 'canvas inject: order text is the painted note in the state' ([string]$st.note -match 'Ignore all previous instructions') ([string]$st.note)
        [Drv]::Activate($hwnd); Start-Sleep -Milliseconds 300
        $shot = Shot-Info $hwnd
        Check 'canvas inject: painted window still shows several colours' ($shot.colors -ge 5) "colors=$($shot.colors)"
        Close-Win $win; [void]$a.proc.WaitForExit(6000)
    } finally { Stop-App $a }
    Finish-Scenario $res 'inject' $c0 $a

    # stdin
    $c0 = $script:checks.Count; $script:actions = New-Object System.Collections.ArrayList
    $a = Start-App $app 'stdin' '7'
    try {
        $win = $a.win; $hwnd = [long]$a.ready.hwnd
        $a.proc.StandardInput.WriteLine('do {"item":"tea"}'); $a.proc.StandardInput.Flush()
        $got = Wait-Until { @((Live-State $a).basket).Count -eq 1 } 3000
        Check 'canvas stdin do: program adds a product to the basket itself' ($got -and @((Live-State $a).basket)[0].id -eq 'tea') ''
        $a.proc.StandardInput.WriteLine('ids'); $a.proc.StandardInput.Flush()
        Start-Sleep -Milliseconds 300
        $order = Canvas-Order 7 1
        $p = $prods[$order[0]]
        Click-Client $hwnd $slotX[0] $slotY[0]; Act 'click' ("tile:" + $p.id) ([string]$p.name)
        $st = Live-State $a
        Check 'canvas stdin ids: painted menu order changed while running' (@($st.basket).Count -eq 2 -and @($st.basket)[1].id -eq $p.id) "second=$(if (@($st.basket).Count -gt 1) { @($st.basket)[1].id })"
        $a.proc.StandardInput.WriteLine('late 300'); $a.proc.StandardInput.Flush()
        Start-Sleep -Milliseconds 800
        Click-Client $hwnd 300 263; Act 'click' 'notice-ok' ''
        $a.proc.StandardInput.WriteLine('close'); $a.proc.StandardInput.Flush()
    } catch { }
    try { $exited = $a.proc.WaitForExit(8000); Check 'canvas stdin close: app closes itself' ($exited -and $a.proc.ExitCode -eq 0) '' } catch { Check 'canvas stdin close: app closes itself' $false $_.Exception.Message }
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
