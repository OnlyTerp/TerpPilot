# The controls that are hard to use from outside, in one practice window: menus with submenus, right-click menus, long and editable drop-downs, dates and times,
# a tree that fills as it opens, a table with cells of every kind, tabs that do not fit, a slider, a number box, a split button. Writes its state to a JSON file after every change.
param([Parameter(Mandatory)][string]$State, [int]$X = 80, [int]$Y = 80, [switch]$Plant)
$Old = [bool]$env:CONTROLS_OLD         # menus of the kind that belongs to Windows itself, as in most older programs
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms, System.Drawing, System.ComponentModel.Primitives, System.Windows.Forms.Primitives, System.Runtime, System.Drawing.Primitives -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public class QuietForm : System.Windows.Forms.Form {
    protected override bool ShowWithoutActivation { get { return true; } }
    public event Action<int> Command;
    [DllImport("user32.dll")] public static extern IntPtr CreateMenu();
    [DllImport("user32.dll")] public static extern IntPtr CreatePopupMenu();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern bool AppendMenuW(IntPtr menu, uint flags, IntPtr id, string text);
    [DllImport("user32.dll")] public static extern bool SetMenu(IntPtr window, IntPtr menu);
    [DllImport("user32.dll")] public static extern int TrackPopupMenu(IntPtr menu, uint flags, int x, int y, int zero, IntPtr window, IntPtr none);
    [DllImport("user32.dll")] public static extern int CheckMenuItem(IntPtr menu, int id, int flags);
    protected override void WndProc(ref System.Windows.Forms.Message m) {
        if (m.Msg == 0x111 && m.LParam == IntPtr.Zero && Command != null) Command((int)m.WParam & 0xFFFF);
        base.WndProc(ref m);
    }
}
'@
$form = [QuietForm]::new(); $form.Text = 'Control Room'; $form.StartPosition = 'Manual'
$form.Location = [Drawing.Point]::new($X, $Y); $form.ClientSize = [Drawing.Size]::new(1040, 700)
$script:did = [System.Collections.ArrayList]@()
function Add-Control($type, $name, $x, $y, $w, $h, $to = $form) {
    $c = New-Object "System.Windows.Forms.$type"; $c.Name = $name; $c.AccessibleName = $name; $c.SetBounds($x, $y, $w, $h); $to.Controls.Add($c); $c }
function Write-Label($text, $x, $y) { $l = [Windows.Forms.Label]::new(); $l.Text = $text; $l.SetBounds($x, $y, 220, 18); $form.Controls.Add($l) }
function Note($what) { [void]$script:did.Add($what); $status.Text = $what; Save-State }
# a menu from nested names: "Export" = @("As PDF", "As CSV")
function Add-Items($to, $items, $path) { foreach ($i in $items) {
    if ($i -is [hashtable]) { foreach ($k in $i.Keys) { $m = [Windows.Forms.ToolStripMenuItem]::new($k); [void]$to.Add($m); Add-Items $m.DropDownItems $i[$k] "$path$k > " } }
    else { $m = [Windows.Forms.ToolStripMenuItem]::new($i); $m.Tag = "$path$i"; [void]$to.Add($m); $m.add_Click({ param($s) Note $s.Tag }) } } }
$menu = [Windows.Forms.MenuStrip]::new(); $form.MainMenuStrip = $menu
Add-Items $menu.Items @(@{'File' = @('New', @{'Export' = @('As PDF', 'As CSV', @{'More formats' = @('As XML', 'As text')})}, 'Close all')}, @{'View' = @('Compact', 'Wide', 'Ruler')}) ''
$menu.Items[1].DropDownItems[2].add_Click({ param($s) $s.Checked = !$s.Checked })
$bar = [Windows.Forms.ToolStrip]::new(); $split = [Windows.Forms.ToolStripSplitButton]::new('Save'); [void]$bar.Items.Add($split)
$split.add_ButtonClick({ Note 'Save' }); Add-Items $split.DropDownItems @('Save as draft', 'Save and close') 'Save > '
$form.Controls.Add($bar); if (!$Old) { $form.Controls.Add($menu) }
else { $script:ruler = 8; $top = [QuietForm]::CreateMenu(); $sub = [QuietForm]::CreatePopupMenu(); $deep = [QuietForm]::CreatePopupMenu()       # every number is a command
    [void][QuietForm]::AppendMenuW($deep, 0, 103, "As &PDF`tCtrl+P"); [void][QuietForm]::AppendMenuW($deep, 1, 104, 'As CSV')
    [void][QuietForm]::AppendMenuW($sub, 0, 101, '&New'); [void][QuietForm]::AppendMenuW($sub, 0x10, $deep, '&Export'); [void][QuietForm]::AppendMenuW($sub, 0x800, 0, $null); [void][QuietForm]::AppendMenuW($sub, 0, 102, 'Close all...'); [void][QuietForm]::AppendMenuW($sub, 8, 105, '&Ruler')
    [void][QuietForm]::AppendMenuW($top, 0x10, $sub, '&File'); [void][QuietForm]::SetMenu($form.Handle, $top)
    $form.add_Command({ param($id) Note @{101 = 'File > New'; 102 = 'File > Close all'; 103 = 'File > Export > As PDF'; 104 = 'should not happen: it is greyed'; 105 = 'File > Ruler'}[$id]; if ($id -eq 105) { $script:ruler = $script:ruler -bxor 8; [void][QuietForm]::CheckMenuItem($sub, 105, $script:ruler) } }) }

Write-Label 'Files' 16 56
$files = Add-Control ListBox 'Files' 16 76 200 130; $files.Items.AddRange(@('budget.xlsx', 'notes.txt', 'photo.png', 'plan.docx'))
$right = [Windows.Forms.ContextMenuStrip]::new(); Add-Items $right.Items @('Open', 'Rename', @{'Move to' = @('Archive', 'Inbox')}, 'Delete') ''
if (!$Old) { $files.ContextMenuStrip = $right }
else { $pop = [QuietForm]::CreatePopupMenu(); $to = [QuietForm]::CreatePopupMenu(); [void][QuietForm]::AppendMenuW($to, 0, 3, '&Archive'); [void][QuietForm]::AppendMenuW($to, 0, 4, '&Inbox')
    [void][QuietForm]::AppendMenuW($pop, 0, 1, '&Open'); [void][QuietForm]::AppendMenuW($pop, 1, 2, 'Rename'); [void][QuietForm]::AppendMenuW($pop, 0x800, 0, $null); [void][QuietForm]::AppendMenuW($pop, 0x10, $to, '&Move to'); [void][QuietForm]::AppendMenuW($pop, 0, 5, 'Delete')
    $files.add_MouseUp({ param($s, $e) if ($e.Button -eq 'Right') { $p = $files.PointToScreen($e.Location); $n = [QuietForm]::TrackPopupMenu($pop, 0x102, $p.X, $p.Y, 0, $form.Handle, [IntPtr]::Zero)
        if ($n) { Note @{1 = 'Open'; 3 = 'Move to > Archive'; 4 = 'Move to > Inbox'; 5 = 'Delete'}[$n] } } }) }
$files.add_MouseDown({ param($s, $e) if ($e.Button -eq 'Right') { $i = $files.IndexFromPoint($e.Location); if ($i -ge 0) { $files.SelectedIndex = $i } } })
Write-Label 'Country' 232 56
$country = Add-Control ComboBox 'Country' 232 76 200 24; $country.DropDownStyle = 'DropDownList'
$country.Items.AddRange(@([Globalization.CultureInfo]::GetCultures('SpecificCultures') | Where-Object { $_.Name -match '^[a-z]+-[A-Z]{2}$' } | ForEach-Object { try { [Globalization.RegionInfo]::new($_.Name).EnglishName } catch {} } | Sort-Object -Unique))
$country.SelectedIndex = 0
Write-Label 'City' 232 110
$city = Add-Control ComboBox 'City' 232 130 200 24; $city.Items.AddRange(@('Miami', 'Lisbon', 'Tokyo')); $city.Text = 'Miami'
Write-Label 'Due date' 232 164
$due = Add-Control DateTimePicker 'Due date' 232 184 200 24; $due.Value = [datetime]'2026-12-23'
Write-Label 'Start time' 448 56
$start = Add-Control DateTimePicker 'Start time' 448 76 120 24; $start.Format = 'Custom'; $start.CustomFormat = 'HH:mm'; $start.ShowUpDown = $true; $start.Value = [datetime]'2026-12-23 09:00'
Write-Label 'Copies' 448 110
$copies = Add-Control NumericUpDown 'Copies' 448 130 120 24; $copies.Minimum = 1; $copies.Maximum = 500; $copies.Value = 1
Write-Label 'Volume' 448 164
$volume = Add-Control TrackBar 'Volume' 448 184 160 40; $volume.Minimum = 0; $volume.Maximum = 200; $volume.Value = 20; $volume.TickFrequency = 20
Write-Label 'Extras' 640 56
$extras = Add-Control CheckedListBox 'Extras' 640 76 160 80; $extras.Items.AddRange(@('Gift wrap', 'Receipt', 'Express'))
Write-Label 'Balance' 640 164
$balance = Add-Control TrackBar 'Balance' 640 184 160 40; $balance.Minimum = -10; $balance.Maximum = 10
$grade = Add-Control DomainUpDown 'Grade' 16 662 120 24; $grade.Items.AddRange(@('Plain', 'Good', 'Best')); $grade.SelectedIndex = 0
$ok = Add-Control Button 'Send' 160 662 80 26; $ok.Text = 'Send'; $ok.add_Click({ Note 'Send' }); $form.AcceptButton = $ok        # Enter anywhere in the window would press it
Write-Label 'Folders' 16 220
$tree = Add-Control TreeView 'Folders' 16 240 240 380
foreach ($n in 'Clients', 'Projects', 'Private') { [void]$tree.Nodes.Add($n).Nodes.Add('...') }
$kids = @{'Clients' = @('Acme', 'Globex'); 'Projects' = @('2025', '2026'); '2026' = @('Spring', 'Winter'); 'Private' = @('Taxes')}
$tree.add_BeforeExpand({ param($s, $e) if ($e.Node.Nodes[0].Text -eq '...') { $e.Node.Nodes.Clear(); foreach ($k in $kids[$e.Node.Text]) { $n = $e.Node.Nodes.Add($k); if ($kids[$k]) { [void]$n.Nodes.Add('...') } } } })
Write-Label 'Stock' 272 220
$grid = Add-Control DataGridView 'Stock' 272 240 480 380; $grid.AllowUserToAddRows = $false; $grid.RowHeadersWidth = 24
[void]$grid.Columns.Add('Name', 'Name'); [void]$grid.Columns.Add('Price', 'Price')
$tick = [Windows.Forms.DataGridViewCheckBoxColumn]::new(); $tick.Name = $tick.HeaderText = 'Ready'; $tick.Width = 60; [void]$grid.Columns.Add($tick)
$size = [Windows.Forms.DataGridViewComboBoxColumn]::new(); $size.Name = $size.HeaderText = 'Size'; $size.Items.AddRange(@('S', 'M', 'L')); $size.Width = 80; [void]$grid.Columns.Add($size)
$names = 'Desk lamp', 'Monitor arm', 'Standing mat', 'Cable tray', 'Footrest', 'Webcam', 'Headset', 'Keyboard'
for ($i = 0; $i -lt 60; $i++) { [void]$grid.Rows.Add("$($names[$i % 8]) $($i + 1)", "$(10 + $i)", $false, 'M') }
Write-Label 'Pages' 768 220
$pages = Add-Control TabControl 'Pages' 768 240 256 380
foreach ($n in 'General', 'Appearance', 'Accounts', 'Privacy', 'Shortcuts', 'Languages', 'Network', 'Shipping', 'Advanced') { $p = [Windows.Forms.TabPage]::new($n); $pages.TabPages.Add($p)
    $b = [Windows.Forms.CheckBox]::new(); $b.Text = "Use $($n.ToLower()) defaults"; $b.Name = $n; $b.SetBounds(12, 12, 220, 24); $b.add_CheckedChanged({ param($s) Note "$($s.Text): $($s.Checked)" }); $p.Controls.Add($b) }
Write-Label 'People' 816 56
$people = Add-Control ListView 'People' 816 76 208 130; $people.View = 'Details'; $people.FullRowSelect = $true; $people.VirtualMode = $true; $people.VirtualListSize = 400; $people.HideSelection = $false
[void]$people.Columns.Add('Name', 110); [void]$people.Columns.Add('Seat', 60)
$people.add_RetrieveVirtualItem({ param($s, $e) $e.Item = [Windows.Forms.ListViewItem]::new([string[]]@("Person $($e.ItemIndex + 1)", "$($e.ItemIndex + 1)A")) })
$status = [Windows.Forms.Label]::new(); $status.Name = 'Status'; $status.Text = 'Ready'; $status.SetBounds(16, 636, 1000, 22); $form.Controls.Add($status)

function Save-State { if (!$script:up) { return }
    $cells = [ordered]@{}; foreach ($r in $grid.Rows) { if ($r.Index -lt 8 -or $r.Cells[1].Value -ne "$(10 + $r.Index)" -or $r.Cells[2].Value) { $cells["$($r.Index + 1)"] = @("$($r.Cells[0].Value)", "$($r.Cells[1].Value)", [bool]$r.Cells[2].Value, "$($r.Cells[3].Value)") } }
    $all = [ordered]@{late = $script:late; did = @($script:did); file = "$($files.SelectedItem)"; country = "$($country.SelectedItem)"; city = $city.Text; due = $due.Value.ToString('yyyy-MM-dd'); start = $start.Value.ToString('HH:mm'); copies = [int]$copies.Value; volume = $volume.Value; balance = $balance.Value; grade = $grade.Text
        extras = @($extras.CheckedItems); folder = $(if ($tree.SelectedNode) { $tree.SelectedNode.FullPath } else { '' }); open = @(foreach ($n in $tree.Nodes) { if ($n.IsExpanded) { $n.Text } }); page = $pages.SelectedTab.Text
        cells = $cells; person = $(if ($people.SelectedIndices.Count) { $people.SelectedIndices[0] + 1 } else { 0 })} | ConvertTo-Json -Depth 5
    for ($n = 0; $n -lt 100; $n++) { try { [IO.File]::WriteAllText($State, $all); return } catch { $script:late++; Start-Sleep -Milliseconds 10 } } }      # another program can hold the file for a moment, and what was done last would be written down nowhere
$files.add_SelectedIndexChanged({ Save-State }); $country.add_SelectedIndexChanged({ Save-State }); $city.add_TextChanged({ Save-State }); $due.add_ValueChanged({ Save-State }); $start.add_ValueChanged({ Save-State })
$copies.add_ValueChanged({ Save-State }); $volume.add_ValueChanged({ Save-State }); $balance.add_ValueChanged({ Save-State }); $grade.add_TextChanged({ Save-State }); $tree.add_AfterSelect({ Save-State }); $tree.add_AfterExpand({ Save-State }); $tree.add_AfterCollapse({ Save-State }); $pages.add_SelectedIndexChanged({ Save-State })
$grid.add_CellValueChanged({ Save-State }); $grid.add_CurrentCellDirtyStateChanged({ if ($grid.IsCurrentCellDirty -and $grid.CurrentCell.ColumnIndex -ge 2) { [void]$grid.CommitEdit('Commit') } }); $people.add_SelectedIndexChanged({ Save-State })
$extras.add_ItemCheck({ param($s, $e) [void]$form.BeginInvoke([Action]{ Save-State }) })
$form.add_Shown({ $grid.ClearSelection(); $script:up = $true; Save-State })
[void]$form.ShowDialog()
