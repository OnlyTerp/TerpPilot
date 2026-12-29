// Stands where Cua Driver stands on a practice PC, passes every line on to the real one, and writes down who asked for what, when, in which window. So the record of who did what does not come from TerpPilot.
//   beside it: tap.real (the path of the real driver), tap.log (written), tap.do (read at each call: "delay 300", "kill crew-2", "hang crew-1")
using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
static class Tap {
    [DllImport("kernel32")] static extern IntPtr CreateJobObjectW(IntPtr a, string n);
    [DllImport("kernel32")] static extern bool SetInformationJobObject(IntPtr j, int c, long[] i, int n);
    [DllImport("kernel32")] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
    [DllImport("kernel32")] static extern void GetSystemTimePreciseAsFileTime(out long t);
    static string here = AppDomain.CurrentDomain.BaseDirectory; static int me = Process.GetCurrentProcess().Id; static object gate = new object();
    static double Now() { long t; GetSystemTimePreciseAsFileTime(out t); return (t - 116444736000000000L) / 10000.0; }
    static void Note(string way, byte[] line, int n) {
        var text = Encoding.UTF8.GetString(line, 0, Math.Min(n, way == ">" ? 4000 : 300)).TrimEnd('\n', '\r');
        var row = Encoding.UTF8.GetBytes(Now().ToString("0.000", System.Globalization.CultureInfo.InvariantCulture) + "\t" + me + "\t" + way + "\t" + text + "\n");
        lock (gate) for (int i = 0; i < 50; i++) try { using (var f = new FileStream(here + "tap.log", FileMode.Append, FileAccess.Write, FileShare.ReadWrite)) f.Write(row, 0, row.Length); return; } catch (IOException) { Thread.Sleep(1); } }
    static void Pump(Stream from, Stream to, string way, Process p) {
        var line = new byte[1 << 16]; int n = 0; var chunk = new byte[1 << 16]; int got;
        while ((got = from.Read(chunk, 0, chunk.Length)) > 0) for (int i = 0; i < got; ) {
            int end = Array.IndexOf(chunk, (byte)10, i, got - i); int k = (end < 0 ? got : end + 1) - i;
            if (n + k > line.Length) Array.Resize(ref line, Math.Max(2 * line.Length, n + k)); Buffer.BlockCopy(chunk, i, line, n, k); n += k; i += k;
            if (end >= 0) { if (way == ">") Trouble(Encoding.UTF8.GetString(line, 0, Math.Min(n, 4000)), p); Note(way, line, n); to.Write(line, 0, n); to.Flush(); n = 0; } } }
    static void Trouble(string text, Process p) {
        string[] orders; try { orders = File.ReadAllLines(here + "tap.do"); } catch (IOException) { return; }
        foreach (var o in orders) { var w = o.Split(' '); if (w[0] == "delay") Thread.Sleep(int.Parse(w[1])); else if (w.Length > 1 && text.Contains("\"" + w[1] + "\"")) { try { File.Delete(here + "tap.do"); } catch (IOException) { } if (w[0] == "kill") { p.Kill(); Environment.Exit(9); } if (w[0] == "hang") Thread.Sleep(600000); } } }
    static int Main(string[] args) {
        var real = File.ReadAllText(here + "tap.real").Trim(); var line = new StringBuilder(); foreach (var a in args) line.Append('"').Append(a).Append("\" ");
        var p = Process.Start(new ProcessStartInfo(real, line.ToString()) { UseShellExecute = false, RedirectStandardInput = true, RedirectStandardOutput = true, CreateNoWindow = true });
        var job = CreateJobObjectW(IntPtr.Zero, null); var limits = new long[18]; limits[2] = 0x2000; SetInformationJobObject(job, 9, limits, 144); AssignProcessToJobObject(job, p.Handle);
        var back = new Thread(() => Pump(p.StandardOutput.BaseStream, Console.OpenStandardOutput(), "<", p)); back.Start();
        try { Pump(Console.OpenStandardInput(), p.StandardInput.BaseStream, ">", p); } catch (IOException) { }
        try { p.StandardInput.Close(); } catch (IOException) { } p.WaitForExit(); back.Join(2000); return p.ExitCode; }
}
