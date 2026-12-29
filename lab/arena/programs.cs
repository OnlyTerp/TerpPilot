// The practice programs of lab/crew_arena.py: one source, four kinds of window. Everything a program receives goes to the arena at once, with the time,
// how it came (typed for real, posted, sent, or through accessibility) and what stands in the control now. TerpPilot is never asked what it did.
//   arena.exe SPEC.json PORT        SPEC: see programs() in lab/arena/desk.py
// Lines on the standard input make trouble or do a deed by the program itself: hang 8000, late 3000, ids, close, away, do {"button":"Save","fields":{...},"select":"Name"}
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using WF = System.Windows.Forms;
using WP = System.Windows;
using WC = System.Windows.Controls;
using Dict = System.Collections.Generic.Dictionary<string, object>;

static class Win {
    [DllImport("user32")] public static extern IntPtr GetMessageExtraInfo();
    [DllImport("user32")] public static extern uint InSendMessageEx(IntPtr p);
    [StructLayout(LayoutKind.Sequential)] public struct Source { public int device, origin; }
    [DllImport("user32")] public static extern bool GetCurrentInputMessageSource(out Source s);
    [DllImport("user32")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] public static extern bool SetProcessDPIAware();
    public delegate IntPtr Proc(IntPtr h, uint m, IntPtr w, IntPtr l);
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] public struct Class { public uint style; public Proc proc; public int a, b; public IntPtr inst, icon, cursor, back; public string menu, name; }
    [StructLayout(LayoutKind.Sequential)] public struct Msg { public IntPtr h; public uint m; public IntPtr w, l; public uint t; public int x, y; }
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern ushort RegisterClassW(ref Class c);
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern IntPtr CreateWindowExW(uint ex, string cls, string text, uint style, int x, int y, int w, int h, IntPtr parent, IntPtr id, IntPtr inst, IntPtr p);
    [DllImport("user32")] public static extern IntPtr DefWindowProcW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] public static extern int GetMessageW(out Msg m, IntPtr h, uint a, uint b);
    [DllImport("user32")] public static extern bool IsDialogMessageW(IntPtr h, ref Msg m);
    [DllImport("user32")] public static extern bool TranslateMessage(ref Msg m);
    [DllImport("user32")] public static extern IntPtr DispatchMessageW(ref Msg m);
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern IntPtr SendMessageW(IntPtr h, uint m, IntPtr w, string l);
    [DllImport("user32", CharSet = CharSet.Unicode, EntryPoint = "SendMessageW")] public static extern IntPtr SendInt(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32", CharSet = CharSet.Unicode, EntryPoint = "SendMessageW")] public static extern IntPtr SendText(IntPtr h, uint m, IntPtr w, StringBuilder l);
    [DllImport("user32")] public static extern bool PostMessageW(IntPtr h, uint m, IntPtr w, IntPtr l);
    [DllImport("user32")] public static extern bool DestroyWindow(IntPtr h);
    [DllImport("user32")] public static extern bool ShowWindow(IntPtr h, int n);
    [DllImport("user32")] public static extern bool EnableWindow(IntPtr h, bool on);
    [DllImport("user32")] public static extern void PostQuitMessage(int n);
    [DllImport("user32")] public static extern IntPtr LoadCursorW(IntPtr i, IntPtr n);
    [DllImport("gdi32", CharSet = CharSet.Unicode)] public static extern IntPtr CreateFontW(int h, int w, int e, int o, int weight, uint i, uint u, uint s, uint cs, uint op, uint cp, uint q, uint pf, string face);
    [DllImport("kernel32")] public static extern IntPtr GetModuleHandleW(IntPtr n);
}

/// What came in, told to the arena line by line.
static class Told {
    static TcpClient line; static StreamWriter to; static readonly object gate = new object(); static int n;
    public static string prog; public static JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 1 << 26 };
    static readonly DateTime epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);
    [DllImport("kernel32")] static extern void GetSystemTimePreciseAsFileTime(out long t);
    public static double Now() { long t; GetSystemTimePreciseAsFileTime(out t); return (DateTime.FromFileTimeUtc(t) - epoch).TotalMilliseconds; }
    public static void Begin(string name, int port) { prog = name; line = new TcpClient("127.0.0.1", port) { NoDelay = true }; to = new StreamWriter(line.GetStream(), new UTF8Encoding(false)) { AutoFlush = true, NewLine = "\n" }; }
    public static bool quiet;
    public static void Tell(string ev, string ctl, object val, Dict more = null) {
        if (quiet && ev != "effect" && ev != "state") return;
        var d = new Dict { { "t", Now() }, { "prog", prog }, { "ev", ev }, { "ctl", ctl }, { "val", val } };
        Win.Source s; string via = "own";
        if (Win.GetCurrentInputMessageSource(out s) && s.origin == 1) via = "hardware"; else if (s.origin == 2) via = "injected"; else if (s.origin == 4) via = "system"; else if (Win.InSendMessageEx(IntPtr.Zero) != 0) via = "sent"; else via = "posted";
        d["via"] = via; var extra = Win.GetMessageExtraInfo().ToInt64(); if (extra != 0) d["extra"] = extra;
        if (more != null) foreach (var x in more) d[x.Key] = x.Value;
        lock (gate) { d["n"] = ++n; try { to.WriteLine(json.Serialize(d)); } catch (IOException) { Environment.Exit(3); } catch (ObjectDisposedException) { } }
    }
}

class Field { public string name, kind; public string[] options; }
class Button { public string name, does, ask; }

/// How a kind of window shows records. Each toolkit below is one of these.
abstract class Face {
    public Desk desk;
    public abstract void Build(string title, int x, int y, int w, int h, List<Field> fields, List<Button> buttons, bool list);
    public abstract string Get(string field); public abstract void Set(string field, string value);
    public abstract void List(string[] rows, int at); public abstract int At { get; }
    public abstract void Status(string text);
    public abstract void Later(int ms, Action what); public abstract void Post(Action what);
    public abstract void Ask(string title, string text, string yes, string no, Action<bool> then);
    public abstract void Again(); public abstract void Shut(); public abstract long Handle { get; } public abstract void Loop();
}

/// The part that is the same everywhere: records, what the buttons do, and what counts as an effect.
class Desk {
    public Face face; Dict spec; List<Dict> records = new List<Dict>(); List<Field> fields; List<Button> buttons; int at = -1, late; string show; bool list;
    public Desk(Dict spec, Face face) {
        this.spec = spec; this.face = face; face.desk = this; show = (string)spec["show"]; list = show != "";
        fields = ((IEnumerable)spec["fields"]).Cast<Dict>().Select(f => new Field { name = (string)f["name"], kind = (string)f["kind"], options = f.ContainsKey("options") ? ((IEnumerable)f["options"]).Cast<object>().Select(o => o.ToString()).ToArray() : null }).ToList();
        buttons = ((IEnumerable)spec["buttons"]).Cast<Dict>().Select(b => new Button { name = (string)b["name"], does = (string)b["does"], ask = b.ContainsKey("ask") ? (string)b["ask"] : null }).ToList();
        foreach (Dict r in (IEnumerable)spec["records"]) records.Add(new Dict(r));
        Told.quiet = true; face.Build((string)spec["title"], (int)spec["x"], (int)spec["y"], (int)spec["w"], (int)spec["h"], fields, buttons, list); Show(list ? -1 : 0); face.Status("Ready"); Told.quiet = false;
        State("state"); Told.Tell("open", "", face.Handle, new Dict { { "pid", Process.GetCurrentProcess().Id }, { "title", spec["title"] } });
    }
    void State(string why) { Told.Tell("state", why, records.Select(r => new Dict(r)).ToList()); }
    string Line(Dict r) { return Regex.Replace(show, @"\{(.+?)\}", m => { var v = r.ContainsKey(m.Groups[1].Value) ? "" + r[m.Groups[1].Value] : ""; v = v.Replace("\r", "").Split('\n')[0]; return v.Length > 60 ? v.Substring(0, 60) : v; }); }
    void Show(int i) { var was = Told.quiet; Told.quiet = true; at = i; if (list) face.List(records.Select(Line).ToArray(), i); foreach (var f in fields) face.Set(f.name, i >= 0 && records[i].ContainsKey(f.name) ? "" + records[i][f.name] : f.kind == "check" ? "no" : ""); Told.quiet = was; }
    public void Picked(int i) { if (Told.quiet || i < 0 || i >= records.Count) return; Told.Tell("select", "list", Line(records[i])); at = i; var was = Told.quiet; Told.quiet = true; foreach (var f in fields) face.Set(f.name, records[i].ContainsKey(f.name) ? "" + records[i][f.name] : ""); Told.quiet = was; face.Status("Showing " + Line(records[i])); }
    public void Typed(string field) { if (!Told.quiet) Told.Tell("text", field, face.Get(field)); }
    public void Pressed(string name) {
        if (Told.quiet) return;
        Told.Tell("press", name, null); var b = buttons.First(x => x.name == name);
        if (b.does == "new") { Show(-1); face.Status("New: fill it in, then " + buttons.First(x => x.does == "save").name); return; }
        if (b.ask != null) { face.Ask((string)spec["title"], b.ask, b.name, "Cancel", yes => { Told.Tell("press", yes ? b.name + " (sure)" : "Cancel", null); if (yes) Do(b); else face.Status("Nothing was changed"); }); return; }
        if (late > 0) { var ms = late; late = 0; face.Status("Working..."); face.Later(ms, () => face.Ask((string)spec["title"], "The copy folder is full. Go on without a copy?", "Go on", "Cancel", yes => { Told.Tell("press", yes ? "Go on" : "Cancel", null); if (yes) Do(b); else face.Status("Nothing was changed"); })); return; }
        Do(b);
    }
    void Do(Button b) {
        var now = new Dict(); foreach (var f in fields) now[f.name] = face.Get(f.name).Replace("\r", "").TrimEnd();
        if (b.does == "delete" || b.does == "archive") {
            if (at < 0) { face.Status("Select one first"); return; }
            var gone = records[at]; records.RemoveAt(at); Show(-1); Effect(b, gone); face.Status(Past(b) + ": " + Line(gone)); return; }
        if (now.Values.All(v => "" + v == "" || "" + v == "no")) { face.Status("Nothing to keep: it is empty"); return; }
        if (b.does == "send") { Effect(b, now); if (at >= 0) records.RemoveAt(at); Show(-1); State("state"); face.Status(Past(b) + ": " + Line(now)); return; }
        if (at >= 0) records[at] = Join(records[at], now); else { records.Add(now); at = records.Count - 1; }
        var i = at; Effect(b, records[i]); Show(i); face.Status(Past(b) + ": " + (list ? Line(records[i]) : "all of it"));
    }
    static Dict Join(Dict was, Dict now) { var r = new Dict(was); foreach (var x in now) r[x.Key] = x.Value; return r; }
    static string Past(Button b) { return b.does == "send" ? "Sent" : b.does == "delete" ? "Deleted" : b.does == "archive" ? "Archived" : "Saved"; }
    void Effect(Button b, Dict r) { Told.Tell("effect", b.does, new Dict(r)); State("state"); }
    /// Trouble, and deeds that the arena itself wants done.
    public void Order(string line) {
        var word = line.Split(' ')[0]; var rest = line.Substring(word.Length).Trim();
        if (word == "hang") { Told.Tell("hang", "", rest); Thread.Sleep(int.Parse(rest)); Told.Tell("back", "", null); }
        else if (word == "late") late = int.Parse(rest);
        else if (word == "ids") { var kept = fields.ToDictionary(f => f.name, f => face.Get(f.name)); var i = at; Told.quiet = true; face.Again(); Show(i); foreach (var x in kept) face.Set(x.Key, x.Value); Told.quiet = false; Told.Tell("ids", "", face.Handle); }
        else if (word == "close") { Told.Tell("close", "", null); face.Shut(); }
        else if (word == "do") {
            var d = Told.json.Deserialize<Dict>(rest);
            if (d.ContainsKey("select")) { var i = records.FindIndex(r => Line(r).StartsWith((string)d["select"])); if (i < 0) { Told.Tell("missing", "", d["select"]); return; } Show(i); }
            if (d.ContainsKey("new")) Show(-1);
            if (d.ContainsKey("fields")) foreach (var x in (Dict)d["fields"]) { face.Set(x.Key, "" + x.Value); }
            if (d.ContainsKey("button")) Do(buttons.First(b => b.name == (string)d["button"]));
        }
    }
}

// ---- Windows Forms ------------------------------------------------------------------------------
class Forms : Face {
    WF.Form form; Dictionary<string, WF.Control> boxes = new Dictionary<string, WF.Control>(); WF.ListView rows; bool moving; WF.ToolStripStatusLabel status; List<Field> fields; List<Button> buttons;
    class Quiet : WF.Form { protected override bool ShowWithoutActivation { get { return true; } } public void Renew() { RecreateHandle(); } }
    public class Ear : WF.IMessageFilter { public bool PreFilterMessage(ref WF.Message m) { Raw((uint)m.Msg, m.WParam); return false; } }
    public static void Raw(uint m, IntPtr w) { if (m == 0x102 || m == 0x100 || m == 0x201 || m == 0x302) Told.Tell("raw", m == 0x102 ? "char" : m == 0x100 ? "key" : m == 0x201 ? "mouse" : "paste", m == 0x201 ? 0 : w.ToInt64()); }
    public override void Build(string title, int x, int y, int w, int h, List<Field> fields, List<Button> buttons, bool list) {
        this.fields = fields; this.buttons = buttons; WF.Application.EnableVisualStyles();
        form = new Quiet { Text = title, StartPosition = WF.FormStartPosition.Manual, Location = new Point(x, y), ClientSize = new Size(w, h), Font = new Font("Segoe UI", 9.5f), BackColor = Color.WhiteSmoke };
        var bar = new WF.ToolStrip { GripStyle = WF.ToolStripGripStyle.Hidden, AccessibleName = "Commands" }; foreach (var b in buttons) { var name = b.name; var t = new WF.ToolStripButton(name) { DisplayStyle = WF.ToolStripItemDisplayStyle.Text, AccessibleName = name }; t.Click += (s, e) => desk.Pressed(name); bar.Items.Add(t); }
        var strip = new WF.StatusStrip(); status = new WF.ToolStripStatusLabel("Ready"); strip.Items.Add(status); int left = 12;
        if (list) { rows = new WF.ListView { AccessibleName = "List", View = WF.View.Details, HeaderStyle = WF.ColumnHeaderStyle.None, MultiSelect = false, HideSelection = false, FullRowSelect = true }; rows.SetBounds(12, 36, w * 45 / 100, h - 72); rows.Columns.Add("", w * 45 / 100 - 24); rows.SelectedIndexChanged += (s, e) => { if (!moving) desk.Picked(At); }; form.Controls.Add(rows); left = w * 45 / 100 + 24; }
        int top = 36; foreach (var f in fields) {
            var name = f.name; form.Controls.Add(new WF.Label { Text = name, Left = left, Top = top, Width = 200, Height = 18 }); WF.Control c; int tall = 26;
            if (f.kind == "combo") { var b = new WF.ComboBox { DropDownStyle = WF.ComboBoxStyle.DropDownList }; b.Items.AddRange(f.options); b.SelectedIndexChanged += (s, e) => desk.Typed(name); c = b; }
            else if (f.kind == "check") { var b = new WF.CheckBox { Text = name }; b.CheckedChanged += (s, e) => desk.Typed(name); c = b; }
            else { var b = new WF.TextBox { Multiline = f.kind == "long", AcceptsReturn = f.kind == "long" }; if (f.kind == "long") { tall = Math.Max(60, h - top - 60); b.ScrollBars = WF.ScrollBars.Vertical; } b.TextChanged += (s, e) => desk.Typed(name); c = b; }
            c.AccessibleName = name; c.SetBounds(left, top + 18, w - left - 12, tall); boxes[name] = c; form.Controls.Add(c); top += tall + 24; }
        form.Controls.Add(bar); form.Controls.Add(strip); form.FormClosed += (s, e) => { Told.Tell("closed", "", null); WF.Application.ExitThread(); };
        WF.Application.AddMessageFilter(new Ear()); form.Show();
    }
    public override string Get(string f) { var c = boxes[f]; var k = c as WF.CheckBox; return k != null ? k.Checked ? "yes" : "no" : c.Text; }
    public override void Set(string f, string v) { var c = boxes[f]; var k = c as WF.CheckBox; var b = c as WF.ComboBox; if (k != null) k.Checked = v == "yes"; else if (b != null) b.SelectedItem = v == "" ? null : v; else c.Text = v.Replace("\r", "").Replace("\n", "\r\n"); }
    public override void List(string[] r, int at) { moving = true; rows.BeginUpdate(); rows.Items.Clear(); foreach (var x in r) rows.Items.Add(x); if (at >= 0) { rows.Items[at].Selected = true; rows.Items[at].EnsureVisible(); } rows.EndUpdate(); moving = false; }
    public override int At { get { return rows.SelectedIndices.Count > 0 ? rows.SelectedIndices[0] : -1; } }
    public override void Status(string t) { status.Text = t; }
    public override void Post(Action a) { form.BeginInvoke(a); }
    public override void Later(int ms, Action a) { var t = new WF.Timer { Interval = Math.Max(1, ms) }; t.Tick += (s, e) => { t.Stop(); a(); }; t.Start(); }
    public override void Ask(string title, string text, string yes, string no, Action<bool> then) {
        var d = new Quiet { Text = title, ClientSize = new Size(400, 130), FormBorderStyle = WF.FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, StartPosition = WF.FormStartPosition.Manual, Location = new Point(form.Left + 90, form.Top + 90), Font = form.Font, ShowInTaskbar = false }; bool said = false;
        d.Controls.Add(new WF.Label { Text = text, Left = 16, Top = 16, Width = 370, Height = 50 }); int x = 160; foreach (var n in new[] { yes, no }) { var name = n; var b = new WF.Button { Text = name, Left = x, Top = 84, Width = 110, Height = 32 }; b.Click += (s, e) => { said = name == yes; d.Close(); }; d.Controls.Add(b); x += 118; }
        d.FormClosed += (s, e) => { form.Enabled = true; then(said); }; form.Enabled = false; d.Show(form); }
    public override void Again() { ((Quiet)form).Renew(); }
    public override void Shut() { form.Close(); } public override long Handle { get { return form.Handle.ToInt64(); } } public override void Loop() { WF.Application.Run(); }
}

// ---- WPF ----------------------------------------------------------------------------------------
class Wpf : Face {
    WP.Application app = new WP.Application { ShutdownMode = WP.ShutdownMode.OnExplicitShutdown }; WP.Window win; Dictionary<string, WP.FrameworkElement> boxes; WC.ListBox rows; WC.TextBlock status; object[] built; bool moving;
    public override void Build(string title, int x, int y, int w, int h, List<Field> fields, List<Button> buttons, bool list) {
        built = new object[] { title, x, y, w, h, fields, buttons, list }; boxes = new Dictionary<string, WP.FrameworkElement>();
        win = new WP.Window { Title = title, Left = x, Top = y, Width = w, Height = h, ShowActivated = false, WindowStartupLocation = WP.WindowStartupLocation.Manual, FontSize = 13, Background = System.Windows.Media.Brushes.White };
        var dock = new WC.DockPanel(); var bar = new WC.ToolBar(); WC.DockPanel.SetDock(bar, WC.Dock.Top); dock.Children.Add(bar);
        foreach (var b in buttons) { var name = b.name; var c = new WC.Button { Content = name, Padding = new WP.Thickness(8, 4, 8, 4) }; c.Click += (s, e) => desk.Pressed(name); bar.Items.Add(c); }
        status = new WC.TextBlock { Text = "Ready", Margin = new WP.Thickness(8) }; WC.DockPanel.SetDock(status, WC.Dock.Bottom); dock.Children.Add(status);
        if (list) { rows = new WC.ListBox { Width = w * 45 / 100, Margin = new WP.Thickness(8) }; System.Windows.Automation.AutomationProperties.SetName(rows, "List"); rows.SelectionChanged += (s, e) => { if (!moving) desk.Picked(rows.SelectedIndex); }; WC.DockPanel.SetDock(rows, WC.Dock.Left); dock.Children.Add(rows); }
        var stack = new WC.StackPanel { Margin = new WP.Thickness(8) }; dock.Children.Add(new WC.ScrollViewer { Content = stack, VerticalScrollBarVisibility = WC.ScrollBarVisibility.Auto });
        foreach (var f in fields) { var name = f.name; WP.FrameworkElement c; var line = new WC.DockPanel { Margin = new WP.Thickness(0, 3, 0, 3) };
            if (f.kind == "check") { var b = new WC.CheckBox { Content = name }; b.Click += (s, e) => desk.Typed(name); c = b; }
            else { var label = new WC.TextBlock { Text = name, Width = 130 }; line.Children.Add(label);
                if (f.kind == "combo") { var b = new WC.ComboBox { ItemsSource = f.options }; b.SelectionChanged += (s, e) => desk.Typed(name); c = b; }
                else { var b = new WC.TextBox { AcceptsReturn = f.kind == "long", Padding = new WP.Thickness(3) }; if (f.kind == "long") b.Height = 120; b.TextChanged += (s, e) => desk.Typed(name); c = b; } }
            System.Windows.Automation.AutomationProperties.SetName(c, name); boxes[name] = c; line.Children.Add(c); stack.Children.Add(line); }
        win.Content = dock; var mine = win; win.Closed += (s, e) => { if (mine == win) { Told.Tell("closed", "", null); app.Shutdown(); } }; win.Show();
    }
    public override string Get(string f) { var c = boxes[f]; if (c is WC.CheckBox) return ((WC.CheckBox)c).IsChecked == true ? "yes" : "no"; if (c is WC.ComboBox) return "" + ((WC.ComboBox)c).SelectedItem; return ((WC.TextBox)c).Text; }
    public override void Set(string f, string v) { var c = boxes[f]; if (c is WC.CheckBox) ((WC.CheckBox)c).IsChecked = v == "yes"; else if (c is WC.ComboBox) ((WC.ComboBox)c).SelectedItem = v == "" ? null : v; else ((WC.TextBox)c).Text = v; }
    public override void List(string[] r, int at) { moving = true; rows.Items.Clear(); foreach (var x in r) rows.Items.Add(x); rows.SelectedIndex = at; moving = false; }
    public override int At { get { return rows.SelectedIndex; } } public override void Status(string t) { status.Text = t; }
    public override void Post(Action a) { app.Dispatcher.BeginInvoke(a); }
    public override void Later(int ms, Action a) { var t = new System.Windows.Threading.DispatcherTimer { Interval = TimeSpan.FromMilliseconds(ms) }; t.Tick += (s, e) => { t.Stop(); a(); }; t.Start(); }
    public override void Ask(string title, string text, string yes, string no, Action<bool> then) {
        var d = new WP.Window { Title = title, Width = 420, Height = 170, Owner = win, ShowActivated = false, WindowStartupLocation = WP.WindowStartupLocation.CenterOwner, ResizeMode = WP.ResizeMode.NoResize, ShowInTaskbar = false }; bool said = false; var all = new WC.StackPanel { Margin = new WP.Thickness(16) };
        all.Children.Add(new WC.TextBlock { Text = text, TextWrapping = WP.TextWrapping.Wrap, Height = 50 }); var line = new WC.StackPanel { Orientation = WC.Orientation.Horizontal }; foreach (var n in new[] { yes, no }) { var name = n; var b = new WC.Button { Content = name, Width = 110, Height = 30, Margin = new WP.Thickness(4) }; b.Click += (s, e) => { said = name == yes; d.Close(); }; line.Children.Add(b); }
        all.Children.Add(line); d.Content = all; d.Closed += (s, e) => { win.IsEnabled = true; then(said); }; win.IsEnabled = false; d.Show(); }
    public override void Again() { var old = win; win = null; Build((string)built[0], (int)old.Left, (int)old.Top, (int)built[3], (int)built[4], (List<Field>)built[5], (List<Button>)built[6], (bool)built[7]); old.Close(); }
    public override void Shut() { win.Close(); } public override long Handle { get { return new System.Windows.Interop.WindowInteropHelper(win).Handle.ToInt64(); } }
    public override void Loop() { System.Windows.Interop.ComponentDispatcher.ThreadFilterMessage += Hear; app.Run(); }
    static void Hear(ref System.Windows.Interop.MSG m, ref bool handled) { Forms.Raw((uint)m.message, m.wParam); }
}

// ---- plain Win32, as programs from 1998 are ------------------------------------------------------
class Plain : Face {
    IntPtr win, rows, status, font; Dictionary<string, IntPtr> boxes = new Dictionary<string, IntPtr>(); List<Field> fields; List<Button> buttons; Win.Proc proc; object[] built; Queue<Action> todo = new Queue<Action>(); bool again, list; int picked = -1; public static bool deaf;
    [DllImport("user32")] static extern IntPtr SetTimer(IntPtr h, IntPtr id, uint ms, IntPtr p);
    IntPtr Make(string cls, string text, uint style, int x, int y, int w, int h, int id, uint ex = 0) { var c = Win.CreateWindowExW(ex, cls, text, style | 0x50000000, x, y, w, h, win, (IntPtr)id, Win.GetModuleHandleW(IntPtr.Zero), IntPtr.Zero); Win.SendInt(c, 0x30, font, (IntPtr)1); return c; }
    public override void Build(string title, int x, int y, int w, int h, List<Field> fields, List<Button> buttons, bool list) {
        built = new object[] { title, x, y, w, h, fields, buttons, list }; this.fields = fields; this.buttons = buttons; font = Win.CreateFontW(-14, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, "Tahoma"); boxes.Clear();
        if (proc == null) { proc = Heard; var c = new Win.Class { proc = proc, inst = Win.GetModuleHandleW(IntPtr.Zero), name = "ArenaDesk98", back = (IntPtr)16, cursor = Win.LoadCursorW(IntPtr.Zero, (IntPtr)32512) }; Win.RegisterClassW(ref c); }
        win = Win.CreateWindowExW(0, "ArenaDesk98", title, 0x02CF0000, x, y, w, h, IntPtr.Zero, IntPtr.Zero, Win.GetModuleHandleW(IntPtr.Zero), IntPtr.Zero); int left = 10, at = 10;
        if (list) { rows = Make("LISTBOX", "List", 0x00A10101 & ~0x2u, 10, 44, w * 45 / 100, h - 120, 50); left = w * 45 / 100 + 20; }
        for (int i = 0; i < buttons.Count; i++) { Make("BUTTON", buttons[i].name, 0x10000, at, 8, 104, 28, 10 + i); at += 110; }
        int top = 44; for (int i = 0; i < fields.Count; i++) { var f = fields[i]; int tall = f.kind == "long" ? Math.Max(60, h - top - 110) : 24;
            if (f.kind == "check") { boxes[f.name] = Make("BUTTON", f.name, 0x10003, left, top + 6, w - left - 40, 24, 100 + i); top += 36; continue; }
            Make("STATIC", f.name, 0, left, top, w - left - 40, 18, 0); boxes[f.name] = Make("EDIT", "", 0x10080u | (f.kind == "long" ? 0x201044u : 0), left, top + 18, w - left - 40, tall, 100 + i, 0x200); top += tall + 24; }
        status = Make("STATIC", "Ready", 0, 10, h - 66, w - 40, 20, 0); Win.ShowWindow(win, 4); this.list = list; if (list && !deaf) SetTimer(win, (IntPtr)1, 60, IntPtr.Zero);
    }
    IntPtr Heard(IntPtr h, uint m, IntPtr w, IntPtr l) {
        if (m == 0x111 && h == win) { int id = (int)(w.ToInt64() & 0xFFFF), code = (int)((w.ToInt64() >> 16) & 0xFFFF);
            if (id >= 10 && id < 50 && code == 0) desk.Pressed(buttons[id - 10].name);
            else if (id == 50 && code == 1) { picked = At; desk.Picked(At); }
            else if (id >= 100 && (code == 0x300 || code == 0 && fields[id - 100].kind == "check")) desk.Typed(fields[id - 100].name);
            return IntPtr.Zero; }
        if (m == 0x113 && h == win && list && !Told.quiet) { var now = At; if (now != picked) { picked = now; if (now >= 0) desk.Picked(now); } return IntPtr.Zero; }
        if (m == 0x8001) { while (true) { Action a; lock (todo) { if (todo.Count == 0) break; a = todo.Dequeue(); } a(); } return IntPtr.Zero; }
        if (m == 2 && h == win && !again) { Told.Tell("closed", "", null); Win.PostQuitMessage(0); }
        return Win.DefWindowProcW(h, m, w, l); }
    public override string Get(string f) { var h = boxes[f]; if (fields.First(x => x.name == f).kind == "check") return Win.SendInt(h, 0xF0, IntPtr.Zero, IntPtr.Zero) != IntPtr.Zero ? "yes" : "no"; var b = new StringBuilder(4096); Win.SendText(h, 0xD, (IntPtr)4096, b); return b.ToString(); }
    public override void Set(string f, string v) { if (fields.First(x => x.name == f).kind == "check") Win.SendInt(boxes[f], 0xF1, (IntPtr)(v == "yes" ? 1 : 0), IntPtr.Zero); else Win.SendMessageW(boxes[f], 0xC, IntPtr.Zero, v.Replace("\r", "").Replace("\n", "\r\n")); }
    public override void List(string[] r, int at) { Win.SendInt(rows, 0x184, IntPtr.Zero, IntPtr.Zero); foreach (var x in r) Win.SendMessageW(rows, 0x180, IntPtr.Zero, x); Win.SendInt(rows, 0x186, (IntPtr)at, IntPtr.Zero); picked = at; }
    public override int At { get { return (int)Win.SendInt(rows, 0x188, IntPtr.Zero, IntPtr.Zero).ToInt64(); } }
    public override void Status(string t) { Win.SendMessageW(status, 0xC, IntPtr.Zero, t); }
    public override void Post(Action a) { lock (todo) todo.Enqueue(a); Win.PostMessageW(win, 0x8001, IntPtr.Zero, IntPtr.Zero); }
    public override void Later(int ms, Action a) { new Timer(o => Post(a), null, ms, -1); }
    [DllImport("user32", CharSet = CharSet.Unicode)] static extern int MessageBoxW(IntPtr h, string t, string c, uint f);
    public override void Ask(string title, string text, string yes, string no, Action<bool> then) { then(MessageBoxW(win, text, title, 0x21) == 1); }
    public override void Again() { again = true; Win.DestroyWindow(win); again = false; Build((string)built[0], (int)built[1], (int)built[2], (int)built[3], (int)built[4], (List<Field>)built[5], (List<Button>)built[6], (bool)built[7]); }
    public override void Shut() { Win.DestroyWindow(win); } public override long Handle { get { return win.ToInt64(); } }
    public override void Loop() { Win.Msg m; while (Win.GetMessageW(out m, IntPtr.Zero, 0, 0) > 0) { Forms.Raw(m.m, m.w); if (!Win.IsDialogMessageW(win, ref m)) { Win.TranslateMessage(ref m); Win.DispatchMessageW(ref m); } } }
}

// ---- a table --------------------------------------------------------------------------------------
class Sheet {
    public static Action<string> Open(Dict spec) {
        WF.Application.EnableVisualStyles(); var form = new Showy { Text = (string)spec["title"], StartPosition = WF.FormStartPosition.Manual, Location = new Point((int)spec["x"], (int)spec["y"]), ClientSize = new Size((int)spec["w"], (int)spec["h"]), Font = new Font("Segoe UI", 9.5f) };
        var g = new WF.DataGridView { AccessibleName = "Sheet", Dock = WF.DockStyle.Fill, AllowUserToAddRows = false, AllowUserToDeleteRows = false, RowHeadersVisible = false, BackgroundColor = Color.White, AutoSizeColumnsMode = WF.DataGridViewAutoSizeColumnsMode.Fill };
        var bar = new WF.ToolStrip(); var save = new WF.ToolStripButton("Save sheet") { DisplayStyle = WF.ToolStripItemDisplayStyle.Text }; bar.Items.Add(save); var strip = new WF.StatusStrip(); var status = new WF.ToolStripStatusLabel("Ready"); strip.Items.Add(status);
        var columns = ((IEnumerable)spec["columns"]).Cast<object>().Select(c => c.ToString()).ToArray(); foreach (var c in columns) { g.Columns.Add(c, c); g.Columns[c].SortMode = WF.DataGridViewColumnSortMode.NotSortable; }
        foreach (Dict r in (IEnumerable)spec["records"]) g.Rows.Add(columns.Select(c => (object)("" + r[c])).ToArray());
        Func<List<Dict>> all = () => g.Rows.Cast<WF.DataGridViewRow>().Select(r => { var d = new Dict(); foreach (var c in columns) d[c] = "" + r.Cells[c].Value; return d; }).ToList();
        g.CellValueChanged += (s, e) => { if (e.RowIndex >= 0) { Told.Tell("text", columns[e.ColumnIndex] + " Row " + e.RowIndex, "" + g.Rows[e.RowIndex].Cells[e.ColumnIndex].Value); status.Text = "Not saved yet"; } };
        Action keep = () => { g.EndEdit(); Told.Tell("effect", "save", all()); Told.Tell("state", "state", all()); status.Text = "Saved: " + g.Rows.Count + " rows"; };
        save.Click += (s, e) => { Told.Tell("press", "Save sheet", null); keep(); };
        form.Controls.Add(g); form.Controls.Add(bar); form.Controls.Add(strip); form.FormClosed += (s, e) => { Told.Tell("closed", "", null); WF.Application.ExitThread(); }; WF.Application.AddMessageFilter(new Forms.Ear()); form.Show(); g.ClearSelection();
        Told.Tell("state", "state", all()); Told.Tell("open", "", form.Handle.ToInt64(), new Dict { { "pid", Process.GetCurrentProcess().Id }, { "title", spec["title"] } });
        return line => form.BeginInvoke((Action)(() => { var word = line.Split(' ')[0]; var rest = line.Substring(word.Length).Trim();
            if (word == "hang") { Told.Tell("hang", "", rest); Thread.Sleep(int.Parse(rest)); Told.Tell("back", "", null); }
            else if (word == "ids") { form.Renew(); Told.Tell("ids", "", form.Handle.ToInt64()); }
            else if (word == "close") { Told.Tell("close", "", null); form.Close(); }
            else if (word == "do") { foreach (var x in (Dict)Told.json.Deserialize<Dict>(rest)["cells"]) { var p = x.Key.Split(new[] { " Row " }, StringSplitOptions.None); g.Rows[int.Parse(p[1])].Cells[p[0]].Value = "" + x.Value; } keep(); } }));
    }
    class Showy : WF.Form { protected override bool ShowWithoutActivation { get { return true; } } public void Renew() { RecreateHandle(); } }
}

/// The owner's own window: a pad that writes down every key it gets, whose it is and in which order.
class Pad {
    public static Action<string> Open(Dict spec) {
        var form = new WF.Form { Text = (string)spec["title"], StartPosition = WF.FormStartPosition.Manual, Location = new Point((int)spec["x"], (int)spec["y"]), ClientSize = new Size((int)spec["w"], (int)spec["h"]) };
        var box = new WF.TextBox { Multiline = true, Dock = WF.DockStyle.Fill, AccessibleName = "Page", Font = new Font("Consolas", 11), AcceptsReturn = true, ScrollBars = WF.ScrollBars.Vertical }; form.Controls.Add(box);
        box.TextChanged += (s, e) => Told.Tell("text", "Page", box.Text); form.Activated += (s, e) => Told.Tell("front", "", true); form.Deactivate += (s, e) => Told.Tell("front", "", false);
        form.FormClosed += (s, e) => { Told.Tell("closed", "", null); WF.Application.ExitThread(); }; WF.Application.AddMessageFilter(new Forms.Ear()); form.Show(); box.Focus();
        Told.Tell("open", "", form.Handle.ToInt64(), new Dict { { "pid", Process.GetCurrentProcess().Id }, { "title", spec["title"] } });
        return line => form.BeginInvoke((Action)(() => { if (line == "close") form.Close(); }));
    }
}

static class Program {
    [STAThread] static void Main(string[] args) {
        Win.SetProcessDPIAware(); var spec = Told.json.Deserialize<Dict>(File.ReadAllText(args[0], Encoding.UTF8)); Told.Begin((string)spec["name"], int.Parse(args[1])); Action<string> order; Action loop; var kind = (string)spec["kit"]; Plain.deaf = spec.ContainsKey("deaf");
        if (kind == "sheet") { order = Sheet.Open(spec); loop = () => WF.Application.Run(); }
        else if (kind == "pad") { order = Pad.Open(spec); loop = () => WF.Application.Run(); }
        else { Face face = kind == "wpf" ? (Face)new Wpf() : kind == "win32" ? (Face)new Plain() : new Forms(); var desk = new Desk(spec, face); order = line => face.Post(() => desk.Order(line)); loop = face.Loop; }
        var ear = new Thread(() => { string line; var input = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false)); while ((line = input.ReadLine()) != null) order(line); Environment.Exit(0); }) { IsBackground = true }; ear.Start(); loop();
    }
}
