using System; using System.Drawing; using System.IO; using System.Linq; using System.Windows.Forms; using System.Collections.Generic; using System.Threading;
// Practice invoices: rows of a name, Open and Delete. Orders come in by the hidden box, presses go to a log file.
class Row { public Label who; public Button open, del; }
class Main_ : Form {
  TextBox cmd = new TextBox(); Label clock = new Label(), status = new Label(); ListBox feed = new ListBox(); List<Row> rows = new List<Row>(); string log; System.Windows.Forms.Timer t = new System.Windows.Forms.Timer(); HashSet<string> on = new HashSet<string>(); int n; ToolTip tip = new ToolTip(); Button icon = new Button();
  MenuStrip menu = new MenuStrip();
  public Main_(string title, string log) {
    this.log = log; Text = title; ClientSize = new Size(620, 520); StartPosition = FormStartPosition.Manual; Location = new Point(60, 40);
    cmd.SetBounds(560, 490, 50, 20); cmd.AccessibleName = "practice orders"; cmd.TextChanged += (s, e) => { if (cmd.Text != "") Do(cmd.Text); }; Controls.Add(cmd);
    clock.SetBounds(420, 40, 180, 20); clock.Text = "12:00:00"; status.SetBounds(20, 490, 400, 20); status.Text = "Ready"; feed.SetBounds(420, 80, 180, 300); Controls.Add(clock); Controls.Add(status); Controls.Add(feed);
    icon.SetBounds(420, 400, 40, 30); icon.Click += (s, e) => Log("(icon)", "?"); Controls.Add(icon);
    var file = new ToolStripMenuItem("File"); foreach (var x in new[] { "Export", "Refresh", "Archive" }) { var i = new ToolStripMenuItem(x); i.Click += (s, e) => Log(((ToolStripMenuItem)s).Text, "menu"); file.DropDownItems.Add(i); } menu.Items.Add(file); Controls.Add(menu);
    foreach (var x in "Alpha Beta Gamma Delta Epsilon".Split()) Add(x, rows.Count); Lay();
    t.Interval = 100; t.Tick += (s, e) => Tick(); t.Start();
  }
  void Log(string a, string b) { File.AppendAllText(log, a + "|" + b + "\n"); }
  void Add(string name, int at) { var r = new Row { who = new Label { Text = "Invoice " + name }, open = new Button { Text = "Open" }, del = new Button { Text = "Delete" } };
    foreach (var b in new[] { r.open, r.del }) { b.Click += (s, e) => Log(((Button)s).Text, r.who.Text); Controls.Add(b); } Controls.Add(r.who); rows.Insert(at, r); }
  void Drop(Row r) { rows.Remove(r); Controls.Remove(r.who); Controls.Remove(r.open); Controls.Remove(r.del); }
  int top = 40;
  void Lay() { for (int i = 0; i < rows.Count; i++) { rows[i].who.SetBounds(20, top + 8 + i * 40, 150, 20); rows[i].open.SetBounds(180, top + i * 40, 90, 30); rows[i].del.SetBounds(280, top + i * 40, 90, 30); } }
  void Tick() { n++;
    if (on.Contains("clock")) clock.Text = DateTime.Now.ToString("HH:mm:ss");
    if (on.Contains("status")) status.Text = "Synced " + n + " of 900 items";
    if (on.Contains("feed") && n % 3 == 0) { feed.Items.Insert(0, "Message " + n); if (feed.Items.Count > 40) feed.Items.RemoveAt(40); }
    if (on.Contains("title") && n % 5 == 0) Text = "Practice invoices (" + n + ")";
    if (on.Contains("more") && n % 5 == 0 && rows.Count < 11) { Add("Later" + n, rows.Count); Lay(); }
    if (on.Contains("more") && rows.Count >= 11 && n % 5 == 0) { while (rows.Count > 5) Drop(rows[5]); }
    if (on.Contains("tips") && n % 6 == 0) tip.Show("Tip number " + n, this, 420, 440, 400);
    if (on.Contains("shift") && n % 7 == 0) { top = top == 40 ? 60 : 40; Lay(); }
  }
  void Do(string o) { var p = o.Split(' '); var r = rows.Count > 1 ? rows[1] : null; Func<string, Button> which = k => k == "del" ? r.del : r.open;
    switch (p[0]) {
      case "say": which(p[1]).Text = p[2]; break; case "who": r.who.Text = "Invoice " + p[1]; break;
      case "swapwords": var s = r.who.Text; r.who.Text = rows[2].who.Text; rows[2].who.Text = s; break;
      case "shiftup": for (int i = 0; i < rows.Count; i++) rows[i].who.Text = i + 1 < rows.Count ? rows[i + 1].who.Text : "Invoice Last"; break;
      case "shiftdown": for (int i = rows.Count - 1; i >= 0; i--) rows[i].who.Text = i > 0 ? rows[i - 1].who.Text : "Invoice First"; break;
      case "insert": Add(p[1], int.Parse(p[2])); Lay(); break; case "drop": Drop(rows[int.Parse(p[1])]); Lay(); break;
      case "reverse": rows.Reverse(); Lay(); break; case "anew": var names = rows.Select(x => x.who.Text.Substring(8)).ToList(); if (p.Length > 1) names.Reverse(); while (rows.Count > 0) Drop(rows[0]); foreach (var x in names) Add(x, rows.Count); Lay(); break;
      case "off": which(p[1]).Enabled = false; break; case "hide": which(p[1]).Visible = false; break; case "wide": which(p[1]).Width = 98; break;
      case "buttons": foreach (var x in rows) { x.open.Left = 280; x.del.Left = 180; } break; case "words": foreach (var x in rows) { x.open.Text = "Delete"; x.del.Text = "Open"; } break;
      case "move": top += 40; Lay(); break; case "title": Text = o.Substring(6); break; case "at": Location = new Point(int.Parse(p[1]), int.Parse(p[2])); break;
      case "ask": BeginInvoke((Action)(() => MessageBox.Show(this, "Session ends. Stay?", "Practice question", MessageBoxButtons.YesNo))); break;
      case "busy": Thread.Sleep(int.Parse(p[1])); break; case "busylater": var z = new System.Windows.Forms.Timer { Interval = int.Parse(p[1]) }; z.Tick += (a, b) => { z.Stop(); Thread.Sleep(int.Parse(p[2])); }; z.Start(); break;
      case "on": on.Add(p[1]); break; case "still": on.Clear(); break; case "small": WindowState = FormWindowState.Minimized; break; case "quit": Close(); break;
    } }
  [STAThread] static void Main(string[] a) { Application.EnableVisualStyles(); Application.Run(new Main_(a[0], a[1])); }
}
