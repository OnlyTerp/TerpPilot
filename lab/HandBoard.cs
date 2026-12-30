// Disposable practice window. Measure receipt in the program, not return from a driver call.
using System;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;

class HandBoard : Form {
    readonly Label card = new Label { Text="Alpha", Size=new Size(88,48), BackColor=Color.Orange };
    readonly Label result = new Label { Location=new Point(240,22), AutoSize=true };
    readonly TextBox box = new TextBox { Location=new Point(12,62), Width=640 };
    readonly Button button = new Button { Text="Count", Location=new Point(12,14), Size=new Size(118,32) };
    readonly Timer jump = new Timer { Interval=45 };
    Point painted, first, last;
    Bitmap ink = new Bitmap(720,480);
    bool drawing, held;
    int mode, moves, drops, wheels;
    long started, delivered;

    void Reset(int action) {
        mode=action; jump.Stop(); drawing=held=false;
        card.Location=new Point(56,110); painted=new Point(100,245);
        box.Clear(); box.Focus(); result.Text="Waiting";
        using (var g=Graphics.FromImage(ink)) g.Clear(Color.White);
        last=Point.Empty; moves=drops=wheels=0; started=delivered=0; Refresh();
    }
    void Mark() { delivered=Stopwatch.GetTimestamp(); }
    void Begin() { held=true; started=Stopwatch.GetTimestamp(); }
    void Finish() { held=false; drops++; Mark(); if(mode==4 || mode==5) {result.Text="Checking";jump.Start();} }
    bool Continuous() {
        if(!drawing || last.X<=first.X) return false;
        for(int x=first.X; x<=last.X; x++){
            int y=first.Y+(int)Math.Round((double)(last.Y-first.Y)*(x-first.X)/(last.X-first.X));
            bool found=false;
            for(int j=y-2; j<=y+2; j++) if(ink.GetPixel(x,j).R==0) found=true;
            if(!found) return false;
        }
        return true;
    }
    protected override void OnPaint(PaintEventArgs e) {
        e.Graphics.DrawImageUnscaled(ink,0,0);
        e.Graphics.FillRectangle(Brushes.Teal,painted.X-44,painted.Y-24,88,48);
    }
    protected override void WndProc(ref Message m) {
        switch(m.Msg) {
        case 0x8001: Reset((int)m.WParam); break;
        case 0x8002:
            Console.WriteLine("{0} {1} {2} {3} {4} {5} {6} {7} {8} {9} {10} {11} {12}", started,delivered,card.Left+44,card.Top+24,painted.X,painted.Y,last.X,last.Y,moves,drops,wheels,Continuous()?1:0,box.Text); break;
        case 0x8003: result.Text="Changed"; Mark(); break;
        case 0x20a: wheels+=(short)((long)m.WParam >> 16); result.Text=wheels.ToString(); Mark(); break;
        default: base.WndProc(ref m); break;
        }
    }
    HandBoard() {
        StartPosition=FormStartPosition.Manual; Location=new Point(40,40); ClientSize=ink.Size;
        Text="Hand practice"; DoubleBuffered=true; Controls.AddRange(new Control[]{card,result,box,button});
        jump.Tick+=(s,e)=>{jump.Stop(); if(mode==4) card.Location=new Point(56,110); else painted=new Point(100,245); Invalidate();};
        button.Click+=(s,e)=>{result.Text="Counted"; drops++; Mark();}; box.TextChanged+=(s,e)=>Mark();
        card.MouseDown+=(s,e)=>Begin();
        card.MouseMove+=(s,e)=>{if(held){moves++;card.Location=new Point(card.Left+e.X-44,card.Top+e.Y-24);}};
        card.MouseUp+=(s,e)=>Finish();
        MouseDown+=(s,e)=>{drawing=e.Y>=300;first=last=e.Location;if(drawing || Math.Abs(e.X-painted.X)<44 && Math.Abs(e.Y-painted.Y)<24) Begin();};
        MouseMove+=(s,e)=>{if(!held)return; moves++; if(drawing){using(var g=Graphics.FromImage(ink))g.DrawLine(Pens.Black,last,e.Location);} else painted=e.Location; last=e.Location; Invalidate();};
        MouseUp+=(s,e)=>{if(held) Finish();};
        Shown+=(s,e)=>{Reset(0); var front=new Form { Text="Left alone", StartPosition=FormStartPosition.Manual, Bounds=new Rectangle(825,80,230,150) }; front.Show(); front.Activate(); Console.WriteLine("{0} {1} {2}",Handle,PointToScreen(Point.Empty).X,PointToScreen(Point.Empty).Y);};
    }
    [STAThread] static void Main() { Application.Run(new HandBoard()); }
}
