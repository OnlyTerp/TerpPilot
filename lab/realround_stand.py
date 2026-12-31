"""Stand-ins for the programs that realround.py works with, for a test machine: Roblox Studio and its server, Excel, Word, PowerPoint. OBS is the real one there.

They are found and started the way the real ones are: from the folder, the registry entry and the batch file of the real ones. They are not the real ones: what
Studio, Excel or Word themselves do with what they are told is seen only on a PC that has them.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import winreg
import zipfile
import re
from pathlib import Path

import testpc

HOME = Path(os.environ["LOCALAPPDATA"], "Roblox")
STATE = HOME / "stand.json"
OFFICE = {"excel": ("Excel.Application", "{00024500-0000-0000-C000-000000000046}", "EXCEL.EXE"), "word": ("Word.Application", "{000209FF-0000-0000-C000-000000000046}", "WINWORD.EXE"),
          "deck": ("PowerPoint.Application", "{91493441-5A91-11CF-8700-00AA0060263B}", "POWERPNT.EXE")}
EMPTY = dict(place=0, game=0, kids=["Baseplate", "Camera", "SpawnLocation", "Terrain"], jumps=0, finish=False, script=False, playing=False)
# A window with the title of the program. Closing it asks, as they all do, and its automatic copy lies where Studio puts one
WINDOW = """using System; using System.IO; using System.Windows.Forms;
class P { [STAThread] static void Main(string[] a) {
  string name = a.Length > 0 ? Path.GetFileName(a[0]) : "%TITLE%";
  var f = new Form { Text = name + "%TAIL%", Width = 900, Height = 600 };
  if (a.Length > 0) { File.WriteAllText(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Roblox", "stand.txt"), name);
    var d = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "ROBLOX", "AutoSaves"); Directory.CreateDirectory(d); File.WriteAllText(Path.Combine(d, name + "_AutoRecovery_0.rbxl"), "x"); }
  f.FormClosing += (s, e) => { if (MessageBox.Show(f, "Save changes?", "Save", MessageBoxButtons.YesNoCancel) == DialogResult.Cancel) e.Cancel = true; };
  Application.Run(f); } }"""


def program(path, title, tail=""):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    source = path.with_suffix(".cs")
    source.write_text(WINDOW.replace("%TITLE%", title).replace("%TAIL%", tail), "utf-8")
    subprocess.run([os.environ["WINDIR"] + r"\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/target:winexe", f"/out:{path}", str(source)], check=True, stdout=subprocess.DEVNULL)
    source.unlink()
    return path


def install():
    program(HOME / "Versions/version-stand/RobloxStudioBeta.exe", "My live place", " - Roblox Studio")
    (HOME / "mcp.bat").write_text(f'@"{sys.executable}" -B "{__file__}" mcp\n')
    for name, (com, clsid, exe) in OFFICE.items():
        own = renamed(exe)
        for path, value in ((com + r"\CLSID", clsid), (rf"CLSID\{clsid}\LocalServer32", f'"{own}" -B "{__file__}" {name}'), (rf"CLSID\{clsid}\ProgID", com)):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{path}") as key:
                winreg.SetValueEx(key, None, 0, winreg.REG_SZ, value)


def renamed(exe):
    """Python under another name. It finds its parts by the folder it lies in."""
    own = Path(sys.base_prefix, exe)
    if not own.is_file():
        shutil.copy(Path(sys.base_prefix, "pythonw.exe"), own)
    return own


def share():
    """The bar that Zoom shows while others see the screen."""
    import win32gui
    kind = win32gui.WNDCLASS()
    kind.lpszClassName, kind.lpfnWndProc = "ZPFloatToolbarClass", {}
    win32gui.RegisterClass(kind)
    win32gui.CreateWindow(kind.lpszClassName, "Sharing control bar", 0x10C00000, 200, 0, 500, 60, 0, 0, 0, None)
    win32gui.PumpMessages()


def state(**new):
    """The place as it stands. Read by the server below, written by the test, which does here what TerpPilot does in Studio."""
    for _ in range(50):
        try:
            now = json.loads(STATE.read_text("utf-8")) if STATE.is_file() else dict(EMPTY)
            if new:
                now.update(new)
                side = STATE.with_suffix(".new")
                side.write_text(json.dumps(now), "utf-8")
                os.replace(side, STATE)
            return now
        except (OSError, ValueError):
            time.sleep(.02)
    raise OSError("the state of the stand-in is held")


def mcp():
    """Studio's own server, as far as it is asked here. create.roblox.com/docs/studio/mcp"""
    text = dict(studio_id=dict(type="string"))
    tools = {"list_roblox_studios": {}, "get_studio_state": text, "execute_luau": dict(text, code=dict(type="string"), datamodel_type=dict(type="string"))}
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m:
            continue
        out = {}
        if m["method"] == "initialize":
            out = dict(protocolVersion=m["params"]["protocolVersion"], capabilities=dict(tools={}), serverInfo=dict(name="stand", version="1"))
        elif m["method"] == "tools/list":
            out = dict(tools=[dict(name=n, inputSchema=dict(type="object", properties=p, required=list(p))) for n, p in tools.items()])
        elif m["method"] == "tools/call":
            now, name = state(), m["params"]["name"]
            if name == "list_roblox_studios":
                said = json.dumps(dict(studios=[dict(id="s1", name=(HOME / "stand.txt").read_text("utf-8"))]))
            elif name == "get_studio_state":
                said = json.dumps(dict(playState="Playing" if now["playing"] else "Edit", availableDataModels=["Client", "Server", "Edit"] if now["playing"] else ["Edit"]))
            else:
                said = "TP:" + json.dumps({k: v for k, v in now.items() if k != "playing"})
            out = dict(content=[dict(type="text", text=said)])
        print(json.dumps(dict(jsonrpc="2.0", id=m["id"], result=out)), flush=True)


def office(kind):
    """lab/office_stand.py with a door for whoever starts it, as Office has one, and with the file that is opened in it."""
    import ctypes as c
    import pythoncom
    import win32com.server.policy as policy
    import office_stand as stand
    u, clsid = c.WinDLL("user32"), OFFICE[kind][1]
    inside = stand.Book() if kind == "excel" else stand.Paper()
    stand.Book = stand.Paper = lambda: inside
    frame = lambda: u.FindWindowW("XLMAIN" if kind == "excel" else "OpusApp", None)

    class Files(stand.Thing):
        open_ = 0
        Count = property(lambda s: s.open_)

        def Open(self, path, *more):
            if kind == "excel":
                import openpyxl
                for row in openpyxl.load_workbook(path).active.iter_rows():
                    for cell in row:
                        inside.ActiveSheet.raw[cell.row, cell.column] = float(cell.value) if isinstance(cell.value, int) else cell.value
            else:
                xml = zipfile.ZipFile(path).read("word/document.xml").decode()
                inside.t = [x for p in re.findall(r"<w:p>(.*?)</w:p>", xml) for x in [[ch, False, -1] for ch in re.search(r"<w:t>(.*?)</w:t>", p)[1]] + [["\r", False, -49 if "numId" in p else -1]]]
            u.SetWindowTextW(frame(), Path(path).name + (" - Excel" if kind == "excel" else " - Word"))
            self.open_ = 1
            return inside

    files = Files()

    class Program(stand.Thing):
        Workbooks = Documents = files
        Hwnd = property(lambda s: frame())
        Visible = property(lambda s: True, lambda s, v: u.ShowWindow(frame(), 5 if v else 0))

        def Quit(self):
            u.PostQuitMessage(0)

    def shut(*a):
        files.open_ = 0
        u.ShowWindow(frame(), 0)
    inside.Close = shut

    policy.CreateInstance = lambda clsid, iid: stand.wrap(Program())        # what the factory of pywin32 asks
    pump = pythoncom.PumpMessages

    def run():
        u.ShowWindow(frame(), 0)                # started by a program, Office shows itself only when it is told to
        cookie = pythoncom.CoRegisterClassObject(clsid, pythoncom.MakePyFactory(clsid), pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.REGCLS_SINGLEUSE)
        pump()
        return cookie
    stand.pythoncom.PumpMessages = run
    stand.main(kind)


def deck():
    """PowerPoint as far as it is asked here: there once on a PC, found by its name, without a window until it shows a file. A file that is no presentation makes it ask."""
    import pythoncom
    import win32com.server.policy as policy
    import win32gui
    import office_stand as stand
    if (HOME / "hangs").exists():
        time.sleep(600)
    clsid = OFFICE["deck"][1]
    kind = win32gui.WNDCLASS()
    kind.lpszClassName, kind.lpfnWndProc = "PPTFrameClass", {}
    win32gui.RegisterClass(kind)
    there = []

    class Slide(stand.Thing):
        def __init__(self, title):
            self.Shapes = stand.bag(HasTitle=-1 if title else 0)

    class File(stand.Thing):
        Saved = True

        def __init__(self, path, shown):
            with zipfile.ZipFile(path) as z:
                self.shown = [bool(re.search(rb'type="(?:title|ctrTitle)"', z.read(n))) for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
            self.FullName = path
            self.h = win32gui.CreateWindow("PPTFrameClass", Path(path).name + " - PowerPoint", 0x10CF0000, 60, 60, 900, 600, 0, 0, 0, None) if shown else 0
            self.Windows = stand.bag(Count=int(shown))
            self.Slides = stand.bag(Count=len(self.shown), Item=lambda i: Slide(self.shown[i - 1]))

        def Close(self):
            self.h and win32gui.DestroyWindow(self.h)
            there.remove(self)

    def opened(path, only=False, untitled=False, window=True):
        if not zipfile.is_zipfile(path):
            win32gui.MessageBox(0, "PowerPoint found a problem with content. PowerPoint can attempt to repair the presentation.", "Microsoft PowerPoint", 1)
            raise stand.COMException("no")
        there.append(File(path, bool(window)))
        return there[-1]

    class Files(stand.Thing):
        Count = property(lambda s: len(there))

        def Open(self, *more):
            return opened(*more)

        def Item(self, i):
            return there[i - 1]

    app = stand.bag(Visible=True, Presentations=Files(), Quit=lambda: win32gui.PostQuitMessage(0))
    policy.CreateInstance = lambda clsid, iid: stand.wrap(app)
    held = pythoncom.RegisterActiveObject(stand.wrap(app), clsid, 0), pythoncom.CoRegisterClassObject(clsid, pythoncom.MakePyFactory(clsid), pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.REGCLS_MULTIPLEUSE)
    pythoncom.PumpMessages()
    return held


if __name__ == "__main__":
    testpc.only()
    dict(install=install, mcp=mcp, share=share, deck=deck).get(sys.argv[1], lambda: office(sys.argv[1]))()
