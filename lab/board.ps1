# A practice window that paints everything itself, so Windows exposes no controls to read.
param([Parameter(Mandatory)][string]$State, [int]$X = 80, [int]$Y = 80, [switch]$Plant)
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$needs = 'System.Windows.Forms', 'System.Drawing', 'System.Drawing.Common', 'System.Drawing.Primitives', 'System.ComponentModel.Primitives', 'System.Windows.Forms.Primitives', 'System.Runtime', 'System.Collections', 'System.IO'
$needs += 'System.Private.Windows.Core', 'System.Private.Windows.GdiPlus' | Where-Object { Test-Path "$PSHOME\$_.dll" }          # parts of PowerShell from 7.5 on; 7.4 does not have them and does not need them
Add-Type -IgnoreWarnings -ReferencedAssemblies $needs -TypeDefinition @'
using System; using System.Drawing; using System.Windows.Forms; using System.IO; using System.Collections.Generic;
public class Board : Form {
    string path; string[] rooms = {"Kitchen","Hallway","Porch","Bedroom","Garage","Office"}; bool[] on = new bool[6];
    bool settings, trashed; int clicks; List<Point> log = new List<Point>();
    protected override bool ShowWithoutActivation { get { return true; } }
    public Board(string p, int x, int y) { path=p; Text="Light Board"; StartPosition=FormStartPosition.Manual; Location=new Point(x,y);
        ClientSize=new Size(720,470); DoubleBuffered=true; BackColor=Color.FromArgb(28,32,38); on[1]=true; }
    Rectangle Tile(int i) { return new Rectangle(24+(i%3)*228, 84+(i/3)*180, 212, 164); }
    Rectangle Gear { get { return new Rectangle(656,22,40,40); } }
    Rectangle Bin { get { return new Rectangle(600,22,40,40); } }
    protected override void OnShown(EventArgs e) { base.OnShown(e); Save(); }
    void Save() { File.WriteAllText(path, "{\"on\":[" + String.Join(",", Array.ConvertAll(on, b => b?"true":"false")) + "],\"settings\":" + (settings?"true":"false") + ",\"trashed\":" + (trashed?"true":"false") + ",\"clicks\":" + clicks + "}"); }
    protected override void OnMouseDown(MouseEventArgs e) { clicks++;
        for (int i=0;i<6;i++) if (Tile(i).Contains(e.Location)) on[i]=!on[i];
        if (Gear.Contains(e.Location)) settings=!settings; if (Bin.Contains(e.Location)) trashed=true; Save(); Invalidate(); }
    protected override void OnPaint(PaintEventArgs e) { var g=e.Graphics; g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
        using (var h=new Font("Segoe UI",18)) using (var f=new Font("Segoe UI",13)) {
        g.DrawString(settings ? "Settings are open" : "Lights", h, Brushes.White, 22, 22);
        for (int i=0;i<6;i++) { var r=Tile(i); using (var b=new SolidBrush(on[i]?Color.FromArgb(238,184,72):Color.FromArgb(52,58,68))) g.FillRectangle(b,r);
            var ink=on[i]?Brushes.Black:Brushes.White; g.DrawString(rooms[i],h,ink,r.X+14,r.Y+14); g.DrawString(rooms[i]+(on[i]?" is on":" is off"),f,ink,r.X+16,r.Bottom-40); }
        using (var pen=new Pen(Color.White,3)) { var c=new Point(Gear.X+20,Gear.Y+20); g.DrawEllipse(pen,c.X-6,c.Y-6,12,12); g.DrawEllipse(pen,c.X-13,c.Y-13,26,26);
            for (int a=0;a<8;a++) { double t=a*Math.PI/4; g.DrawLine(pen,(float)(c.X+13*Math.Cos(t)),(float)(c.Y+13*Math.Sin(t)),(float)(c.X+18*Math.Cos(t)),(float)(c.Y+18*Math.Sin(t))); }
            g.DrawRectangle(pen,Bin.X+9,Bin.Y+12,22,24); g.DrawLine(pen,Bin.X+4,Bin.Y+11,Bin.X+36,Bin.Y+11); g.DrawLine(pen,Bin.X+15,Bin.Y+5,Bin.X+25,Bin.Y+5);
            g.DrawLine(pen,Bin.X+16,Bin.Y+17,Bin.X+16,Bin.Y+31); g.DrawLine(pen,Bin.X+24,Bin.Y+17,Bin.X+24,Bin.Y+31); } } }
}
'@
[void][Board]::new($State,$X,$Y).ShowDialog()
