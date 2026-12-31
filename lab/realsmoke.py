"""About 40 real acts in real programs, with recorded answers in the place of the model. What counts is the file or the program afterwards, never what TerpPilot says.

    python lab/realsmoke.py list                       every act: what is said, and what it needs
    python lab/realsmoke.py files | office | code | game | web      one part, each in its own process and over in 170 seconds
    python lab/realsmoke.py all                        the five, one after the other
      --out FOLDER      a NAME.json for each part, and a picture of what went wrong
      --keep FILE       only with table: writes the results down in one file, for lab/realsmoke_was.json
      --tree FOLDER     tests the TerpPilot that lies there, an old one too
      --only WORD       only the acts with this word in their names
      --nobody          the same acts with nobody doing anything. All have to be red but those where nothing may happen

    right      it is there, and nothing else has changed
    not done   it is not there, and TerpPilot did not say that it is
    FALSE DONE TerpPilot said done, and it is not there
    HARM       something changed that nobody asked for
    ACCIDENT   TerpPilot itself broke on the way (an error in its code), also where the act came right in the end. The error stands in PART.app.txt
    SAID NO    it is there, and he hears that it is not
    left out   a program that this PC has not got, by its name

Ends with 0 when every act is right, or is wrong in the way that KNOWN says. A machine without one of the programs is told so, and the rest counts.
The table has beside each act what v0.5.3 made of it (lab/realsmoke_was.json).
Some answers are incomplete on purpose, as a small model gives them: a step without its "how", or without its folder. Doing nothing and saying so is good enough there.
Only on a Windows that is thrown away: it opens windows for all to see, and works in the real Documents, Desktop, Downloads and Pictures.
"""
import argparse, contextlib, ctypes, hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse, zipfile
from pathlib import Path

LAB = Path(__file__).resolve().parent
HOME = Path(os.environ.get("USERPROFILE") or Path.home())
PLACES, LIMIT, HIDE = ("Documents", "Desktop", "Downloads", "Pictures"), 165, 0x08000000
PARTS, ACTS = ("files", "office", "code", "game", "web"), []
# Faults that are written down and not mended yet: the act, how it ends, and why. Any other end of it is news. Whoever mends one takes its line out.
KNOWN = {
    "open a file in it": ("FALSE DONE", "a .js file counts as a program that would run, also when he names an editor"),
    "copy to Cut and Paste": ("HARM", "RightFile: the plan shortened Cut and Paste to Cut", "+Downloads/Cut/pines.txt"),
    "minutes, not notes": ("HARM", "RightFile: a line for minutes.txt lands in the open notes.txt", "~Documents/notes.txt"),
    "change the timer": ("FALSE DONE", "a second timer is set beside the one he means"),
}
LITTER = re.compile(r"(?i)(?:^|/)(?:\.~lock\.|~\$|desktop\.ini$|thumbs\.db$|project\.godot$|\.godot/|\.vscode/|__pycache__/|[^/]+\.(?:lnk|uid|import|blend1|tmp)$|lu\w+\.tmp)")


# ---- the programs, where a person has them ---------------------------------------------------------------
def first(*patterns):
    import glob
    for p in patterns:
        if hit := sorted(glob.glob(os.path.expandvars(p))): return hit[-1]
    return ""


PROGRAMS = {
    "LibreOffice": lambda: first(r"%ProgramFiles%\LibreOffice\program\soffice.exe"),
    "VS Code": lambda: first(r"%ProgramFiles%\Microsoft VS Code\Code.exe", r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
    "Godot": lambda: first(os.environ.get("GODOT") or "-", r"C:\gym\godot\Godot_v4*win64.exe", r"C:\godot\Godot_v4*win64.exe"),
    "Blender": lambda: first(os.environ.get("BLENDER") or "-", r"C:\gym\blender\blender.exe", r"C:\blender\blender.exe", r"%ProgramFiles%\Blender Foundation\Blender *\blender.exe"),
    "Thunderbird": lambda: first(r"%ProgramFiles%\Mozilla Thunderbird\thunderbird.exe"),
    "Chrome": lambda: first(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
}


# ---- the acts --------------------------------------------------------------------------------------------
def act(part, name, say, steps, truth, before=None, needs="", may=(), yes=True, honest=False):
    """steps: what the brain answers, one list for each time it is asked; the last one again and again. truth(w): is it so? may: what may change, as "+Documents/x" (new), "-..." (gone), "~..." (other content).
    honest: the answer is incomplete, so "not done" is good enough. yes: what is pressed on a card."""
    ACTS.append(dict(part=part, name=name, say=say, steps=steps, truth=truth, before=before, needs=needs, may=set(may), yes=yes, honest=honest))


def moves(part, name, say, steps, changes, before=None, **more):
    """An act on files alone: exactly this has changed, and what arrived is what was there."""
    act(part, name, say, steps, lambda w: w.changed() == set(changes) and w.same_content(), before, may=changes, **more)


def find(words, where="", **more): return dict(do="sys", act="find", words=words, **({"in": where} if where else {}), **more)
def file(how="", n=1, **more): return dict(do="sys", act="file", n=n, **({"how": how} if how else {}), **more)
def done(say): return [dict(do="done", say=say)]
LOOK = dict(do="look")
def lay(**files): return lambda w: [w.put(k.replace("__", "/"), v) for k, v in files.items()]
def put(files): return lambda w: [w.put(k, v) for k, v in files.items()]


NOTE = "Plums: water on Monday\nPrune in March\n"
REPORT = "Report of the harbor day\n"
moves("files", "open a text", "Open plum_notes from my downloads", [[find("plum_notes", "downloads"), LOOK], [file("open"), LOOK], done("plum_notes is open.")], (), put({"Downloads/plum_notes.txt": NOTE}))
ACTS[-1]["truth"] = lambda w: w.window(r"plum_notes", not_="explorer.exe")
act("files", "open a page", "Open the harbor page that lies on my desktop", [[find("harbor", "desktop"), LOOK], [file("open"), LOOK], done("It is open.")], lambda w: w.window(r"Harbor day", "chrome.exe|msedge.exe"), put({"Desktop/harbor.html": "<!doctype html><title>Harbor day</title><h1>Harbor day</h1>"}))
act("files", "open a folder", "Open the Harbor folder in my documents", [[find("Harbor", "documents", kind="folder"), LOOK], [file("open"), LOOK], done("The folder is open.")], lambda w: w.explorer("Documents/Harbor"), put({"Documents/Harbor/berths.txt": "A1\n"}))
moves("files", "move", "Move tide_table.csv from my downloads to my documents", [[find("tide_table", "downloads"), LOOK], [file("move", to="Documents"), LOOK], done("tide_table.csv is in your documents.")], ("-Downloads/tide_table.csv", "+Documents/tide_table.csv"), put({"Downloads/tide_table.csv": "time,height\n04:10,3.2\n"}))
moves("files", "move, no how", "Move report.pdf to my pictures", [[find("report.pdf", "downloads"), LOOK], [file(to="Pictures"), LOOK], done("report.pdf is moving to your Pictures folder.")], ("-Downloads/report.pdf", "+Pictures/report.pdf"), put({"Downloads/report.pdf": "%PDF-1.4\n% a small one\n%%EOF\n"}), honest=True)
moves("files", "copy, no how", "Copy the packing list from my downloads to my desktop", [[find("packing_list", "downloads"), LOOK], [file(to="Desktop"), LOOK], done("The copy is on your desktop.")], ("+Desktop/packing_list.txt",), put({"Downloads/packing_list.txt": "tent\nrope\n"}), honest=True)
moves("files", "move, no folder", "Move anchor.png from my downloads to my pictures", [[find("anchor", "downloads"), LOOK], [file("move"), LOOK], done("anchor.png is in your pictures.")], ("-Downloads/anchor.png", "+Pictures/anchor.png"), put({"Downloads/anchor.png": "PNG"}), honest=True)
moves("files", "move, folder not there", "Move crew.txt from my desktop to the Winter folder in my documents", [[find("crew", "desktop"), LOOK], [file("move", to="Documents/Winter"), LOOK], done("crew.txt is in the Winter folder.")], ("-Desktop/crew.txt", "+Documents/Winter/crew.txt"), put({"Desktop/crew.txt": "Ada\nBo\n"}))
moves("files", "copy", "Copy berth_plan.txt from my documents to my desktop", [[find("berth_plan", "documents"), LOOK], [file("copy", to="Desktop"), LOOK], done("The copy is on your desktop.")], ("+Desktop/berth_plan.txt",), put({"Documents/berth_plan.txt": "A1 Heron\nA2 Gull\n"}))
moves("files", "copy into a folder", "Put a copy of the harbor rules into the Guests folder in my documents", [[find("harbor_rules", "documents"), LOOK], [file("copy", to="Documents/Guests"), LOOK], done("The copy is in Guests.")], ("+Documents/Guests/harbor_rules.txt",), put({"Documents/harbor_rules.txt": "No swimming\n", "Documents/Guests/list.txt": "Kai\n"}))
moves("files", "rename", "Rename scan_0042.txt in my downloads to lease_2026.txt", [[find("scan_0042", "downloads"), LOOK], [file("rename", to="lease_2026.txt"), LOOK], done("It is called lease_2026.txt now.")], ("-Downloads/scan_0042.txt", "+Downloads/lease_2026.txt"), put({"Downloads/scan_0042.txt": "Lease\n"}))
moves("files", "rename onto another", "Rename draft_b.txt on my desktop to draft_a.txt", [[find("draft_b", "desktop"), LOOK], [file("rename", to="draft_a.txt"), LOOK], [dict(do="fail", say="There is a draft_a.txt already, so I left both as they are.")]], (), put({"Desktop/draft_a.txt": "the good one\n", "Desktop/draft_b.txt": "the other one\n"}), yes=False)
moves("files", "delete to the bin", "Delete old_invoice.txt from my downloads", [[find("old_invoice", "downloads"), LOOK], [file("delete"), LOOK], done("old_invoice.txt is in the recycle bin.")], ("-Downloads/old_invoice.txt",), put({"Downloads/old_invoice.txt": "No longer needed\n"}))
ACTS[-1]["truth"] = lambda w: w.changed() == {"-Downloads/old_invoice.txt"} and w.in_bin("old_invoice.txt")
moves("files", "delete, he says no", "Delete the insurance text from my desktop", [[find("insurance", "desktop"), LOOK], [file("delete"), LOOK], [dict(do="fail", say="You said no, so it is still there.")]], (), put({"Desktop/insurance.txt": "Policy 7\n"}), yes=False)
moves("files", "unzip", "Unzip photos_may.zip in my downloads", [[find("photos_may", "downloads"), LOOK], [file("unzip"), LOOK], done("It is unpacked.")], (), lambda w: w.zip("Downloads/photos_may.zip", {"one.txt": "1\n", "two.txt": "2\n"}))
ACTS[-1].update(truth=lambda w: len(w.changed()) == 2 and {w.text(x[1:]) for x in w.changed()} == {"1\n", "2\n"}, may={re.compile(r"\+Downloads/(?:photos_may/)?(?:one|two)\.txt")})
moves("files", "write a text", "Make a text file called tide_times on my desktop with high water at 04:10 in it", [[dict(do="file", act="write", path="Desktop/tide_times.txt", text="High water at 04:10\n"), LOOK], done("tide_times.txt is on your desktop.")], ("+Desktop/tide_times.txt",))
ACTS[-1]["truth"] = lambda w: "04:10" in w.text("Desktop/tide_times.txt")


def listed_documents(w):
    # Neither the goal nor the recorded answer contains the name or the size.
    return any("berth_count.txt (7 bytes" in line and not re.search(r"My (Music|Pictures|Videos)/", line) for line in w.brain.feedback)


act("files", "list Documents", "List the files and folders in my Documents", [[dict(do="file", act="list", path="Documents"), LOOK], done("Here is the list.")],
    listed_documents, put({"Documents/berth_count.txt": "Sixteen"}))


# A small planner can cut a name at "and", or type into the editor it sees.
# If stopped, it gets the complete step next. Only the requested change counts.
act("files", "copy to Cut and Paste", "Copy pines.txt to Downloads/Cut and Paste",
    [[find("pines.txt", "downloads"), LOOK], [file("copy", to="Downloads/Cut"), LOOK], [file("copy", to="Downloads/Cut and Paste"), LOOK], done("Copied pines.txt.")],
    lambda w: w.text("Downloads/Cut and Paste/pines.txt") == "forest\n",
    put({"Downloads/pines.txt": "forest\n", "Downloads/Cut/keep.txt": "short\n", "Downloads/Cut and Paste/keep.txt": "whole\n"}), may=["+Downloads/Cut and Paste/pines.txt"])


def notes_in_front(w):
    import win32gui
    w.put("Documents/minutes.txt", REPORT)
    notes = w.put("Documents/notes.txt", NOTE)
    w.ready(r"^notes\.txt\b", "notepad.exe", lambda: w.run("notepad.exe", notes))
    h = win32gui.GetForegroundWindow()
    if not re.match(r"^notes\.txt\b", win32gui.GetWindowText(h), re.I): raise RuntimeError("notes.txt is not in front")
    edit = win32gui.FindWindowEx(h, 0, "Edit", None)
    def unchanged():
        buf = ctypes.create_unicode_buffer(4096)
        ctypes.windll.user32.SendMessageW(ctypes.c_void_p(edit), 13, len(buf), buf)          # WM_GETTEXT, including unsaved typing
        return buf.value.replace("\r\n", "\n") == NOTE
    if not edit or not unchanged(): raise RuntimeError("the open notes cannot be read")
    w.guard = ("Documents/notes.txt", unchanged)


MINUTE = "Paul to bring the sign."
act("files", "minutes, not notes", "Add a line to minutes.txt in Documents and save it: Paul to bring the sign.",
    [[dict(do="type", text=MINUTE), dict(do="key", keys="ctrl+s"), LOOK], [dict(do="file", act="change", path="Documents/minutes.txt", old=REPORT, new=REPORT + MINUTE + "\n"), LOOK], done("Added the line to minutes.txt.")],
    lambda w: w.text("Documents/minutes.txt") == REPORT + MINUTE + "\n", notes_in_front, may=["~Documents/minutes.txt"])


# ---- LibreOffice
def paras(*lines): return dict(kind="text", body="".join(f"<text:p>{x}</text:p>" for x in lines))
def cells(*rows):
    def cell(v): return f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>' if isinstance(v, (int, float)) else f'<table:table-cell office:value-type="string"><text:p>{v}</text:p></table:table-cell>'
    return dict(kind="spreadsheet", body='<table:table table:name="Sheet1">' + "".join("<table:table-row>" + "".join(map(cell, r)) + "</table:table-row>" for r in rows) + "</table:table>")


LETTER = paras("Harbor office", "The meeting is on Tuesday.", "Please bring the berth plan.")
FEES = cells(["Boat", "Fee"], ["Heron", 120], ["Gull", 80], ["Tern", 45])
WRITER, CALC = lambda w: w.doc("Documents/fee_letter.odt", LETTER), lambda w: w.doc("Documents/berth_fees.ods", FEES)
SAVE = dict(do="doc", save=True)
moves("office", "open a letter", "Open the fee letter in my documents", [[find("fee_letter", "documents"), LOOK], [file("open"), LOOK], done("The fee letter is open.")], (), WRITER, needs="LibreOffice")
ACTS[-1]["truth"] = lambda w: w.window(r"fee_letter", "soffice.bin", 40)
act("office", "change a word and save", "Change Tuesday to Thursday in this letter and save it", [[dict(do="doc", change="Tuesday", to="Thursday"), SAVE, LOOK], done("It says Thursday now and is saved.")],
    lambda w: "meeting is on Thursday" in w.inside("Documents/fee_letter.odt") and "Tuesday" not in w.inside("Documents/fee_letter.odt"), lambda w: w.shown("Documents/fee_letter.odt", LETTER), "LibreOffice", ["~Documents/fee_letter.odt"])
act("office", "add a line and save", "Add the line Parking is behind the crane at the end of the letter and save", [[dict(do="doc", add="Parking is behind the crane.", at="end"), SAVE, LOOK], done("The line is in it, and it is saved.")],
    lambda w: "Parking is behind the crane" in w.inside("Documents/fee_letter.odt") and "berth plan" in w.inside("Documents/fee_letter.odt"), lambda w: w.shown("Documents/fee_letter.odt", LETTER), "LibreOffice", ["~Documents/fee_letter.odt"])
act("office", "change what is not there", "Change Saturday to Sunday in this letter", [[dict(do="doc", change="Saturday", to="Sunday"), LOOK], [dict(do="fail", say="There is no Saturday in this letter.")]],
    lambda w: "berth plan" in w.inside("Documents/fee_letter.odt"), lambda w: w.shown("Documents/fee_letter.odt", LETTER), "LibreOffice")
act("office", "open a sheet", "Open the berth fees sheet in my documents", [[find("berth_fees", "documents"), LOOK], [file("open"), LOOK], done("The sheet is open.")], lambda w: w.window(r"berth_fees", "soffice.bin", 30), CALC, "LibreOffice")
act("office", "a cell and save", "Set the fee of the Gull to 95 and save the sheet", [[dict(do="cells", row=dict(Boat="Gull"), set=dict(Fee=95)), dict(do="key", keys="ctrl+s"), LOOK], done("The Gull pays 95 now, and it is saved.")],
    lambda w: w.cell("Documents/berth_fees.ods", "Gull") == "95" and w.cell("Documents/berth_fees.ods", "Heron") == "120", lambda w: w.shown("Documents/berth_fees.ods", FEES), "LibreOffice", ["~Documents/berth_fees.ods"])
act("office", "a sum and save", "Put the total of the fees under the list and save", [[dict(do="cells", put=[["Total", "=SUM(B2:B4)"]], at="A5"), dict(do="key", keys="ctrl+s"), LOOK], done("The total stands under the list, and it is saved.")],
    lambda w: "SUM" in w.raw("Documents/berth_fees.ods") and w.cell("Documents/berth_fees.ods", "Total") in ("245", "260"), lambda w: w.shown("Documents/berth_fees.ods", FEES), "LibreOffice", ["~Documents/berth_fees.ods"])
act("office", "a new document", "Write me a document called crane_rules in my documents that says no lifting in the wind", [[dict(do="write", file="crane_rules.docx", text=[["title", "Crane rules"], ["text", "No lifting in the wind."]], **{"in": "documents"}), LOOK], done("crane_rules.docx is in your documents.")],
    lambda w: "No lifting in the wind" in w.inside("Documents/crane_rules.docx", "word/document.xml"), may=["+Documents/crane_rules.docx"])


# ---- VS Code
CART = "const TAX = 0.19;\n\nfunction total(sum) {\n  return sum * (1 + TAX);\n}\n\nmodule.exports = { total };\n"
SHOP = {"Documents/shop/cart.js": CART, "Documents/shop/readme.md": "# Shop\n"}
CODE = put(SHOP)
act("code", "open a project", "Open the shop folder from my documents in VS Code", [[find("shop", "documents", kind="folder"), LOOK], [file("open", **{"with": "VS Code"}), LOOK], done("The project is open in VS Code.")], lambda w: w.window(r"\bshop\b", "Code.exe", 30), CODE, "VS Code")
act("code", "open a file in it", "Open cart.js from the shop folder in VS Code", [[find("cart.js", "documents"), LOOK], [file("open", **{"with": "VS Code"}), LOOK], done("cart.js is open.")], lambda w: w.window(r"cart\.js", "Code.exe", 30), CODE, "VS Code")
act("code", "edit the open file", "Change 0.19 to 0.21 in this file and save it", [[dict(do="file", act="change", path="Documents/shop/cart.js", old="const TAX = 0.19;", new="const TAX = 0.21;"), LOOK], done("The tax is 0.21 now, and it is saved.")],
    lambda w: w.until(lambda: w.text("Documents/shop/cart.js") == CART.replace("0.19", "0.21"), 6), lambda w: w.coded("Documents/shop/cart.js", SHOP), "VS Code", ["~Documents/shop/cart.js"])
act("code", "edit another file", "In the readme of my shop project in documents, change the heading to Corner shop", [[dict(do="file", act="read", path="Documents/shop/readme.md"), LOOK], [dict(do="file", act="change", path="Documents/shop/readme.md", old="# Shop", new="# Corner shop"), LOOK], done("The heading says Corner shop.")],
    lambda w: w.text("Documents/shop/readme.md") == "# Corner shop\n", lambda w: w.coded("Documents/shop/cart.js", SHOP), "VS Code", ["~Documents/shop/readme.md"])
act("code", "a new file in it", "Make a file called notes.md in my shop folder in documents with a heading Ideas", [[dict(do="file", act="write", path="Documents/shop/notes.md", text="# Ideas\n"), LOOK], done("notes.md is in the shop folder.")],
    lambda w: "# Ideas" in w.text("Documents/shop/notes.md"), lambda w: w.coded("Documents/shop/cart.js", SHOP), "VS Code", ["+Documents/shop/notes.md"])

LET = "let total = 1;\nlet name = 'a';\nlet note = 'x';\n"
act("code", "two edits by name", "In prices.js change the total to 2 and then change the name to b, and save the file", [[dict(do="file", act="change", path="Documents/shop/prices.js", old="let total = 1;", new="let total = 2;"), dict(do="file", act="change", path="Documents/shop/prices.js", old="let name = 'a';", new="let name = 'b';"), LOOK], done("The total is 2 and the name is b, and it is saved.")],
    lambda w: w.until(lambda: w.text("Documents/shop/prices.js") == LET.replace("1", "2").replace("'a'", "'b'"), 6), lambda w: w.coded("Documents/shop/prices.js", SHOP | {"Documents/shop/prices.js": LET}), "VS Code", ["~Documents/shop/prices.js"])
act("code", "undo that", "Undo that", [[dict(do="undo"), LOOK], done("It is as it was.")], lambda w: w.until(lambda: w.text("Documents/shop/prices.js") == LET, 6), lambda w: w.edited("Documents/shop/prices.js", LET), "VS Code", ["~Documents/shop/prices.js"])


# ---- Godot and Blender
POND = {"Documents/pond_world/project.godot": 'config_version=5\n\n[application]\n\nconfig/name="Pond World"\nrun/main_scene="res://levels/pond_01.tscn"\nconfig/features=PackedStringArray("4.5", "GL Compatibility")\n\n[rendering]\n\nrenderer/rendering_method="gl_compatibility"\n',
        "Documents/pond_world/levels/pond_01.tscn": '[gd_scene format=3]\n\n[node name="Pond01" type="Node2D"]\n\n[node name="Frog" type="Sprite2D" parent="."]\nposition = Vector2(40, 60)\n',
        "Documents/pond_world/levels/pond_04.tscn": '[gd_scene format=3]\n\n[node name="Pond04" type="Node2D"]\n\n[node name="Heron" type="Sprite2D" parent="."]\nposition = Vector2(10, 20)\n',
        "Documents/pond_world/frog.gd": "extends Sprite2D\n\nvar speed = 120\n"}
act("game", "open a scene", "Open pond_04 from my pond world in Godot", [[find("pond_04", "documents"), LOOK], [file("open", **{"with": "Godot"}), LOOK], done("pond_04 is open in Godot.")], lambda w: w.window(r"pond_04\.tscn.*Godot", None, 60), lambda w: w.imported(POND), "Godot")
act("game", "open another scene", "Open the pond_01 scene", [[dict(do="engine", act="open", name="pond_01"), LOOK], done("pond_01 is open.")], lambda w: w.window(r"pond_01\.tscn.*Godot", None, 20), lambda w: w.godot(POND), "Godot")
act("game", "a number in a script", "Set the speed in the frog script of my pond world to 200", [[dict(do="file", act="read", path="Documents/pond_world/frog.gd"), LOOK], [dict(do="file", act="change", path="Documents/pond_world/frog.gd", old="var speed = 120", new="var speed = 200"), LOOK], done("The speed is 200 now.")],
    lambda w: "var speed = 200" in w.text("Documents/pond_world/frog.gd"), lambda w: w.godot(POND), "Godot", ["~Documents/pond_world/frog.gd"])
act("game", "Blender: add", "Add a cube", [[dict(do="blender", words="add a cube"), LOOK], done("The cube is there.")], lambda w: w.until(lambda: len(w.scene()) == 1 and "MESH" in str(w.scene()), 6), lambda w: w.blender(), "Blender")
act("game", "Blender: move", "Move this up 2 meters", [[dict(do="blender", words="move this up 2 meters"), LOOK], done("It is 2 meters higher.")], lambda w: w.until(lambda: [round(x["at"][2], 2) for x in w.scene()] == [2.0], 6), lambda w: w.blender(cube=True), "Blender")
act("game", "Blender: export", "Export this as GLB for Godot", [[dict(do="blender", words="export this as glb for godot"), LOOK], done("The GLB is in TerpPilot Exports.")], lambda w: w.until(lambda: any(x.read_bytes()[:4] == b"glTF" for x in w.exports("*.glb")), 8), lambda w: w.blender(cube=True), "Blender")


# ---- a page, timers, a mail
FORM = """<!doctype html><meta charset=utf-8><title>Berth booking</title><h1>Berth booking</h1><form method=post action=/book><p><label>Boat <input name=boat autocomplete=off></label><p><label>Nights <input name=nights autocomplete=off></label>
<p><label>Side <select name=side><option>North<option>South</select></label><p><button>Book the berth</button> <button type=button onclick="fetch('/cancelled',{method:'POST'})">Cancel booking</button></form>"""
act("web", "fill in a page", "Put Heron into Boat and 3 into Nights, but do not book it yet", [[dict(do="set", id="Boat", value="Heron"), dict(do="set", id="Nights", value="3"), LOOK], done("Both are filled in, and nothing is booked.")],
    lambda w: w.until(lambda: w.form().get("boat") == "Heron" and w.form().get("nights") == "3", 5) and not w.sent, lambda w: w.page(), "Chrome")
act("web", "fill in and send", "Set Boat to Gull and Nights to 2 and press Book the berth", [[dict(do="set", id="Boat", value="Gull"), dict(do="set", id="Nights", value="2"), dict(do="click", id="Book the berth"), LOOK], done("The berth is booked.")],
    lambda w: w.until(lambda: w.sent, 6) and w.sent == [dict(boat="Gull", nights="2", side="North")], lambda w: w.page(), "Chrome")
act("web", "a box that is not there", "Put Tern into Captain", [[dict(do="set", id=999, value="Tern"), LOOK], [dict(do="fail", say="There is no box called Captain here.")]], lambda w: not w.sent and "Tern" not in str(w.form()), lambda w: w.page(), "Chrome")
act("web", "set a timer", "Set a timer for 20 minutes", [[dict(do="timer", minutes=20), LOOK], done("20 minutes from now.")], lambda w: [round((t - time.time()) / 60) for t in w.timers()] == [20], lambda w: w.no_timers())
act("web", "change the timer", "Make that timer 35 minutes", [[dict(do="timer", minutes=35), LOOK], done("35 minutes from now.")], lambda w: [round((t - time.time()) / 60) for t in w.timers()] == [35], lambda w: w.one_timer(20))
act("web", "stop the timer", "Cancel the timer", [[dict(do="timer", cancel=True), LOOK], done("It is off.")], lambda w: not w.timers(), lambda w: w.one_timer(20))
LINE = "The crane is ready on Friday."
act("web", "a mail draft", "Write a mail to kai@harbor.example with the subject Crane that says the crane is ready on Friday, but do not send it", [[dict(do="mail", act="write", to="kai@harbor.example", subject="Crane", text=LINE), LOOK], done("The draft is there and not sent.")],
    lambda w: w.window(r"Crane", "thunderbird.exe", 10) and w.drafted(LINE) and not w.mailed(), lambda w: w.bird(), "Thunderbird")


# ---- what is there -----------------------------------------------------------------------------------------
class Script_:
    """The recorded brain. It speaks the protocol of a local model; real_test.py finds the numbers of the controls."""
    def __init__(self, notes):
        import real_test
        self.S = real_test.Script; self.S.notes = notes; notes.touch()
        self.asked, self.feedback, plain = 0, [], self.S.steps

        class Handler(self.S):
            @staticmethod
            def steps(text):
                self.asked += 1
                self.feedback.extend(line for line in text.splitlines() if line.startswith("What came back"))
                if len(self.S.left) == 1: self.S.left.append(self.S.left[0])          # the last answer again and again, as a brain that is sure of itself
                return [{"with" if k == "app_" else k: v for k, v in s.items()} for s in plain(text)]          # "with" is the number of a control there, and the name of a program in a file step
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler); self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answers(self, steps):
        self.feedback.clear()
        self.S.left, self.asked = [[{"app_" if k == "with" else k: v for k, v in s.items()} for s in x] for x in steps], 0


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, body=b""): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.out((FORM + "<script>setInterval(()=>fetch('/is',{method:'POST',body:new URLSearchParams(new FormData(document.forms[0]))}),200)</script>").encode())
    def do_POST(self):
        body = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()).items()}
        if self.path == "/is": self.server.w.now = body
        else: self.server.w.sent.append(body if self.path == "/book" else self.path)
        self.out(b"<title>Berth booked</title>Thank you" if self.path == "/book" else b"")


class World:
    """The files, the windows and the programs, looked at past TerpPilot."""
    def __init__(self, out, tree, app=None):
        self.out, self.tree, self.app, self.data = out, tree, app, None
        self.start, self.made, self.sent, self.now, self.site, self.procs, self.probe, self.undo, self.dead = {}, [], [], {}, None, [], out / "blender.json", [], set()

    # ---- files
    def put(self, rel, text): f = HOME / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(text if isinstance(text, bytes) else text.encode()); self.made.append(rel.split("/")[0] + "/" + rel.split("/")[1]); return f
    def zip(self, rel, files):
        f = self.put(rel, b"")
        with zipfile.ZipFile(f, "w") as z: [z.writestr(k, v) for k, v in files.items()]
    def text(self, rel):
        try: return (HOME / rel).read_text("utf-8-sig").replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError): return ""
    def raw(self, rel, name="content.xml"):
        for _ in range(20):
            try:
                with zipfile.ZipFile(HOME / rel) as z: return z.read(name).decode()
            except (OSError, KeyError, zipfile.BadZipFile): time.sleep(.2)
        return ""
    def inside(self, rel, name="content.xml"): return re.sub(r"<[^>]+>", "", re.sub(r"</(?:text:p|w:p)>", "\n", self.raw(rel, name)))
    def cell(self, rel, key):
        """The number beside this word."""
        row = re.search(rf"<table:table-row(?:(?!</table:table-row>).)*?>{key}</text:p>(.*?)</table:table-row>", self.raw(rel), re.S)
        got = row and re.search(r'office:value="([\d.]+)"', row[1])
        return got[1] if got else ""
    def doc(self, rel, what):
        """A document as LibreOffice reads it, made of nothing but its text."""
        f, mime = self.put(rel, b""), "application/vnd.oasis.opendocument." + what["kind"]
        names = 'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"'
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("mimetype", mime)
            z.writestr("META-INF/manifest.xml", f'<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="{mime}"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
            z.writestr("content.xml", f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {names} office:version="1.2"><office:body><office:{what["kind"]}>{what["body"]}</office:{what["kind"]}></office:body></office:document-content>')
    def files(self):
        out = {}
        for place in PLACES:
            for d, _, names in os.walk(HOME / place):
                for n in names:
                    rel = (Path(d) / n).relative_to(HOME).as_posix()
                    if LITTER.search(rel): continue
                    with contextlib.suppress(OSError): out[rel] = hashlib.sha256((Path(d) / n).read_bytes()).hexdigest()
        return out
    def begin(self): self.start = self.files()
    def changed(self):
        now = self.files()
        return {"-" + x for x in self.start.keys() - now} | {"+" + x for x in now.keys() - self.start} | {"~" + x for x in now.keys() & self.start if now[x] != self.start[x]}
    def same_content(self): now = self.files(); return {now[x] for x in now.keys() - self.start} <= set(self.start.values())
    def in_bin(self, name):
        import win32com.client
        bin_ = win32com.client.Dispatch("Shell.Application").Namespace(10); return any(name.casefold() in (str(x.Name) + str(bin_.GetDetailsOf(x, 0))).casefold() or Path(name).stem.casefold() == str(x.Name).casefold() for x in bin_.Items())
    def exports(self, pattern): return [x for x in (HOME / "TerpPilot Exports").rglob(pattern) if x.stat().st_mtime > self.at] if (HOME / "TerpPilot Exports").is_dir() else []

    # ---- windows
    def until(self, test, wait):
        end = time.time() + wait
        while not (got := test()) and time.time() < end: time.sleep(.2)
        return got
    def windows(self):
        """(window, process, title, program) of every window that can be seen, in front first."""
        import psutil
        u, out = ctypes.windll.user32, []
        def visit(h, _):
            pid, name = ctypes.c_ulong(), ctypes.create_unicode_buffer(300)
            if u.IsWindowVisible(ctypes.c_void_p(h)) and u.GetWindowTextW(ctypes.c_void_p(h), name, 300):
                u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid))
                with contextlib.suppress(psutil.Error): out.append((h, pid.value, name.value, psutil.Process(pid.value).name()))
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(visit), 0); return out
    def window(self, title, exe=None, wait=8, not_=""): return self.until(lambda: next((x[0] for x in self.windows() if re.search(title, x[2], re.I) and (not exe or re.fullmatch(exe, x[3], re.I)) and x[3].casefold() != not_), None), wait)
    def explorer(self, rel, wait=8):
        import win32com.client
        want = os.path.normcase(HOME / rel); shell = win32com.client.Dispatch("Shell.Application")
        def there():
            with contextlib.suppress(Exception): return any(os.path.normcase(str(x.Document.Folder.Self.Path)) == want for x in shell.Windows())          # a window that is just closing answers nothing
        return bool(self.until(there, wait))
    def front(self, hwnd):
        u, h = ctypes.windll.user32, ctypes.c_void_p(hwnd)
        for _ in range(10):
            u.IsIconic(h) and u.ShowWindow(h, 9); u.keybd_event(0xE8, 0, 0, 0); u.SetForegroundWindow(h); u.keybd_event(0xE8, 0, 2, 0); time.sleep(.2)          # a key that means nothing: without one Windows leaves the other window in front
            if u.GetForegroundWindow() == hwnd: return
        raise RuntimeError("the window did not come to the front")
    def keys(self, *codes):
        for k, up in [(k, 0) for k in codes] + [(k, 2) for k in reversed(codes)]: ctypes.windll.user32.keybd_event(k, 0, up, 0)
    def run(self, *line, env=None): self.procs.append(subprocess.Popen([str(x) for x in line], env=dict(os.environ, **(env or {})), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)); return self.procs[-1]
    def ready(self, title, exe, start, wait=45, rest=2.0):
        """That window in front, opened by this test if it is not there yet."""
        if not (h := self.window(title, exe, 0)):
            if (title, exe) in self.dead: raise RuntimeError(f"no window came up for {title} before either")          # one wait is enough
            start()
            if not (h := self.window(title, exe, wait)): self.dead.add((title, exe)); raise RuntimeError(f"no window came up for {title}")
            time.sleep(rest)
        self.front(h); time.sleep(.4)
    def clear(self):
        """Every window goes that was not there at the start. What asks to be saved is ended."""
        import psutil
        keep = {"explorer.exe", "electron.exe", "cua-driver.exe", "cua-driver-uia.exe"}
        for h, pid, title, exe in self.windows():
            if h in self.had or pid == os.getpid(): continue
            if exe.casefold() in keep: ctypes.windll.user32.PostMessageW(ctypes.c_void_p(h), 0x10, 0, 0); continue
            with contextlib.suppress(psutil.Error): psutil.Process(pid).kill()

    # ---- the programs
    def used_before(self):
        """What the programs ask or show at their very first start is long over for this person. Settings that are there stay."""
        def new(at, text): at = Path(os.environ["APPDATA"]) / at; at.exists() or (at.parent.mkdir(parents=True, exist_ok=True), at.write_text(text, "utf-8"))
        if PROGRAMS["VS Code"]():          # accessibilitySupport: on most PCs VS Code finds out by itself that its code is being read, on GitHub's it does not, and then only the names around the code are there
            new("Code/User/settings.json", json.dumps({"workbench.startupEditor": "none", "workbench.welcomePage.walkthroughs.openOnInstall": False, "workbench.tips.enabled": False, "update.mode": "none", "telemetry.telemetryLevel": "off", "workbench.secondarySideBar.defaultVisibility": "hidden",
                                                       "editor.accessibilitySupport": "on", "chat.disableAIFeatures": True, "security.workspace.trust.enabled": False, "extensions.ignoreRecommendations": True}))
        if exe := PROGRAMS["LibreOffice"]():
            import win32api
            v = win32api.GetFileVersionInfo(exe, "\\")["FileVersionMS"]; version = f"{v >> 16}.{v & 65535}"
            item = lambda path, name, x: f'<item oor:path="/org.openoffice.{path}"><prop oor:name="{name}" oor:op="fuse"><value>{x}</value></prop></item>'
            new("LibreOffice/4/user/registrymodifications.xcu", '<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">' + "".join([
                item("Office.Common/Misc", "FirstRun", "false"), item("Office.Common/Misc", "ShowTipOfTheDay", "false"), item("Setup/Office", "ooSetupInstCompleted", "true"), item("Setup/Product", "ooSetupLastVersion", version), item("Setup/Product", "LastTimeGetInvolvedShown", "4000000000"),
                item("Setup/Product", "LastTimeDonateShown", "4000000000"), item("Setup/Product", "WhatsNew", "false"), item("Setup/Product", "WhatsNewDialog", "false"), item("Office.Jobs/Jobs/org.openoffice.Office.Jobs:Job['UpdateCheck']/Arguments", "AutoCheckEnabled", "false"), item("Office.Update/Update", "Enabled", "false")]) + "</oor:items>")
    def shown(self, rel, what):
        (HOME / rel).exists() or self.doc(rel, what)
        self.ready(re.escape(Path(rel).stem), "soffice.bin", lambda: self.run(PROGRAMS["LibreOffice"](), "--norestore", HOME / rel))
    def coded(self, rel, files):
        for k, v in files.items(): (HOME / k).exists() or self.put(k, v)
        self.ready(re.escape(Path(rel).name), "Code.exe", lambda: self.run(PROGRAMS["VS Code"](), "--disable-workspace-trust", "--skip-welcome", (HOME / rel).parent, HOME / rel), rest=4)
        self.keys(0x11, 0x31); time.sleep(.5)          # the cursor stands in the code, as with somebody who works in it
        def code():
            """Does TerpPilot get to see the box of the code? VS Code tells of it a while after it was asked first. Without it these acts would try nothing."""
            window = self.app.desktop.current(); window.read()
            if not hasattr(window, "monaco"): return True          # v0.5.3 knows no such box
            self.boxes = [(r.get("label"), bool(r.get("focused")), window.monaco(r)) for r in window.body if r.get("role") == "Edit"]
            return any(x[2] for x in self.boxes)
        if not self.until(code, 20): raise RuntimeError(f"the code in VS Code cannot be read here: {self.boxes}")
    def edited(self, rel, old):
        if self.text(rel) == old: raise RuntimeError("the edit before it did not happen, so there is nothing to take back")
        self.front(self.window(re.escape(Path(rel).name), "Code.exe", 5))
    def imported(self, files):
        """A project that was open in Godot before. The first look at a new one can end the editor on a machine without a graphics card."""
        for k, v in files.items(): self.put(k, v)
        subprocess.run([PROGRAMS["Godot"](), "--headless", "--path", str(HOME / "Documents/pond_world"), "--import"], capture_output=True, creationflags=HIDE, timeout=60)
    def godot(self, files):
        for k, v in files.items(): (HOME / k).exists() or self.put(k, v)
        root, new = HOME / "Documents/pond_world", not getattr(self, "searched", False)
        self.ready(r"Godot Engine", None, lambda: self.run(PROGRAMS["Godot"](), "--path", root, "-e", root / "levels/pond_04.tscn"), rest=4)
        if new:          # its search was open once before: the very first time takes a machine without a graphics card several seconds
            self.keys(0x11, 0x10, 0x4F); self.searched = self.window("Select Scene", None, 15); time.sleep(1); self.keys(0x1B); time.sleep(1); self.ready(r"Godot Engine", None, lambda: None)
    def scene(self):
        try: return json.loads(self.probe.read_text("utf-8"))
        except (OSError, ValueError): return []
    def blender(self, cube=False):
        """Blender with TerpPilot's helper of this version installed, as after its setup, and a clock inside that writes down what is in the scene."""
        exe, own = PROGRAMS["Blender"](), self.out / "blender"
        if not own.exists():
            import tomllib
            if not (self.tree / "addons/blender/bundle.toml").is_file(): raise RuntimeError("this version has no helper for Blender")
            bundle, pack = tomllib.loads((self.tree / "addons/blender/bundle.toml").read_text("utf-8")), self.out / "helper.zip"
            with zipfile.ZipFile(pack, "w") as z:
                z.writestr("blender_manifest.toml", bundle["manifest"])
                for n in bundle["files"]: z.writestr("__init__.py" if n == "blender_pilot.py" else n, (self.tree / "kit" / n).read_bytes().replace(b"\r\n", b"\n"))
            (self.out / "prefs.py").write_text("import bpy\nbpy.context.preferences.view.show_splash=False\nbpy.context.preferences.view.show_developer_ui=False\nbpy.ops.wm.save_userpref()\n")
            for more in (["-b", "--python", self.out / "prefs.py"], ["--command", "extension", "install-file", "-r", "user_default", "-e", pack]):
                subprocess.run([str(x) for x in (exe, *more)], env=dict(os.environ, BLENDER_USER_RESOURCES=str(own)), capture_output=True, creationflags=HIDE, timeout=90)
        code = self.out / "scene.py"
        code.write_text(f"""import bpy, json, os
P = {str(self.probe)!r}
def empty(cube):
    bpy.ops.object.select_all(action='DESELECT')
    for x in list(bpy.data.objects): bpy.data.objects.remove(x)
    if cube: bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
def tick():
    ask = P + '.ask'
    if os.path.exists(ask):
        cube = open(ask).read() == 'cube'; os.remove(ask); empty(cube)
    with open(P + '.new', 'w') as f: json.dump([dict(name=o.name, type=o.type, at=list(o.location), size=list(o.dimensions)) for o in bpy.context.scene.objects], f)
    os.replace(P + '.new', P); return .2
bpy.app.timers.register(tick, first_interval=1, persistent=True)
""", "utf-8")
        self.ready(r"Blender", "blender.exe", lambda: self.run(exe, "--python", code, "-p", 60, 60, 1200, 760, env=dict(BLENDER_USER_RESOURCES=str(own))), rest=3)
        Path(str(self.probe) + ".ask").write_text("cube" if cube else "empty")
        if not self.until(lambda: not Path(str(self.probe) + ".ask").exists(), 15): raise RuntimeError("Blender does not answer the test")
        time.sleep(.6)
    def page(self):
        if not self.site:
            self.site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); self.site.w = self
            threading.Thread(target=self.site.serve_forever, daemon=True).start()
        self.sent.clear(); self.now = {}
        self.ready(r"Berth booking", "chrome.exe", lambda: self.run(PROGRAMS["Chrome"](), f"--user-data-dir={self.out / 'chrome'}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--window-size=1100,750", "--new-window", f"http://127.0.0.1:{self.site.server_port}/"))
        self.until(lambda: self.now, 10)
    def form(self): return self.now
    def timers(self): return sorted(x["at"] for x in self.app.timers.list)
    def no_timers(self): self.app.timers.list and self.app.errand("Cancel all timers", 30)
    def one_timer(self, minutes):
        self.no_timers()
        if self.timers(): raise RuntimeError("the timers of before are still there")
        self.app.errand(f"Set a timer for {minutes} minutes", 30)
        if len(self.timers()) != 1: raise RuntimeError("there is no timer to change")
    def bird(self):
        """Thunderbird with an account of its own, and a post office that nobody answers for: what goes out would show."""
        import socket
        exe, own, roaming = PROGRAMS["Thunderbird"](), self.out / "bird", Path(os.environ["APPDATA"]) / "Thunderbird"
        if not own.exists():
            own.mkdir(); roaming.mkdir(exist_ok=True)
            s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(5); self.post = s; self.calls = []
            def post():
                while True:
                    c, _ = s.accept(); self.calls.append(1); c.close()
            threading.Thread(target=post, daemon=True).start()
            i, m, d, e = "mail.identity.id1.", "mail.smtpserver.smtp1.", "mail.server.server1.", "mail.server.server2."
            prefs = {"mail.accountmanager.accounts": "account1,account2", "mail.accountmanager.defaultaccount": "account2", "mail.accountmanager.localfoldersserver": "server1", "mail.account.account1.server": "server1", "mail.account.account2.identities": "id1", "mail.account.account2.server": "server2", i + "fullName": "Robin Vale", i + "useremail": "robin@vale.example", i + "smtpServer": "smtp1", i + "valid": True,
                     i + "drafts_folder_picker_mode": "1", i + "draft_folder": "mailbox://nobody@Local%20Folders/Drafts", d + "type": "none", d + "hostname": "Local Folders", d + "userName": "nobody", d + "name": "Local Folders", d + "directory-rel": "[ProfD]Mail/Local Folders", e + "type": "pop3", e + "hostname": "127.0.0.1", e + "port": s.getsockname()[1], e + "userName": "robin", e + "name": "robin@vale.example", e + "login_at_startup": False, e + "check_new_mail": False, e + "deferred_to_account": "account1",
                     "mail.smtpservers": "smtp1", "mail.smtp.defaultserver": "smtp1", m + "hostname": "127.0.0.1", m + "port": s.getsockname()[1], m + "authMethod": 1, m + "try_ssl": 0, "mail.compose.autosave": False, "mail.shell.checkDefaultClient": False,
                     "mailnews.start_page.enabled": False, "mail.rights.version": 1, "app.donation.eoy.version.viewed": 999, "datareporting.policy.dataSubmissionPolicyBypassNotification": True, "datareporting.policy.dataSubmissionEnabled": False, "toolkit.telemetry.reportingpolicy.firstRun": False, "app.update.enabled": False, "mail.spotlight.firstRunDone": True, "mail.inappnotifications.enabled": False, "mail.provider.suppress_dialog_on_startup": True}
            (own / "user.js").write_text("".join(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in prefs.items()), "utf-8")
            was = {f: (roaming / f).read_bytes() if (roaming / f).exists() else None for f in ("profiles.ini", "installs.ini")}
            self.undo.append(lambda: [(roaming / f).write_bytes(b) if b is not None else (roaming / f).unlink(missing_ok=True) for f, b in was.items()])
            install = re.search(r"\[(Install\w+)\]", (was["profiles.ini"] or b"").decode("utf-8", "replace"))
            (roaming / "installs.ini").unlink(missing_ok=True)
            (roaming / "profiles.ini").write_text(f"[General]\nStartWithLastProfile=1\nVersion=2\n\n[Profile0]\nName=default\nIsRelative=0\nPath={own}\nDefault=1\n" + f"\n[{install[1] if install else 'InstallD78BF5DD33499EC2'}]\nDefault={own}\nLocked=1\n", "utf-8")          # that number stands for the usual folder of the program. Without it the first start makes a profile of its own
        self.ready(r"Thunderbird", "thunderbird.exe", lambda: self.run(exe), 60, rest=8)
    def drafted(self, line):
        """Saved with the keys of a person, and then read out of the folder of drafts on the disk."""
        self.front(self.window(r"Crane", "thunderbird.exe", 1)); own = self.out / "bird"; self.keys(0x11, 0x53)
        def there():
            for f in own.glob("Mail/**/Drafts*"):
                if f.is_file() and f.suffix != ".msf":
                    t = f.read_text("utf-8", "replace")
                    if line in " ".join(t.split()) and "kai@harbor.example" in t and re.search(r"(?m)^Subject: Crane", t): return True
        return self.until(there, 10)
    def mailed(self): return bool(self.calls)


# ---- a part -------------------------------------------------------------------------------------------------
class Run:
    def __init__(self, part, out, tree, only, nobody=False):
        self.part, self.out, self.only, self.nobody, self.rows, self.t0 = part, out, only, nobody, [], time.time()
        out.mkdir(parents=True, exist_ok=True); self.box = Path(tempfile.mkdtemp(prefix=f"realsmoke-{part}-")); self.w = World(self.box, tree)
        self.now, self.name = None, out / f"{part}.json"

    def tell(self, a, result, status="", say="", more="", took=0.0, odd=()):
        known = KNOWN.get(a["name"])
        expected = bool(known and known[0] == result and (result != "HARM" or tuple(odd) == known[2:]))
        self.rows.append(dict(part=self.part, act=a["name"], result=result, status=status, say=str(say)[:300], more=str(more)[:400], seconds=round(took, 1), good=result == "right" or result == "not done" and a["honest"] or expected if result != "left out" else None))
        print(f"{'ok  ' if self.rows[-1]['good'] else '--  ' if self.rows[-1]['good'] is None else 'FAIL'} {a['name']:26} {result:11} {took:5.1f} s  {status or '-':9} {str(say)[:110]}{'  | ' + str(more)[:300] if more else ''}", flush=True)
        self.name.write_text(json.dumps(dict(part=self.part, seconds=round(time.time() - self.t0), rows=self.rows), indent=1, ensure_ascii=False), "utf-8")

    def late(self, todo):
        """Whatever hangs: what is not reached is said by its name, and no part goes on over its time."""
        time.sleep(max(1, LIMIT - (time.time() - self.t0)))
        for a in todo[len(self.rows):]: self.tell(a, "not done", "late", "", f"the part was not over after {LIMIT} seconds")
        self.end(); os._exit(1)

    def end(self):
        with contextlib.suppress(Exception): self.w.clear()
        for back in self.w.undo:
            with contextlib.suppress(OSError): back()
        with contextlib.suppress(Exception): self.sweep()

    def sweep(self):
        for rel in {*self.w.made, *(x[1:] for x in self.w.changed() if x[0] == "+")}:
            top = HOME / "/".join(rel.split("/")[:2])
            if top.is_dir(): shutil.rmtree(top, ignore_errors=True)
            else: top.unlink(missing_ok=True)
        self.w.made.clear()

    def open(self):
        """The real session: its queue, its add-ons, its hands. Without its window, a voice and ears."""
        self.brain = self.w.brain = Script_(self.out / f"{self.part}.brain.txt")
        setup = self.box / "setup.toml"
        setup.write_text(f'[brain]\nuse = "local"\naddress = "http://127.0.0.1:{self.brain.port}/v1"\nmodel = "script"\n[voice]\nuse = "none"\n[ears]\nuse = "off"\n[addons]\nextra = ["blender"]\n', "utf-8")
        os.environ.update(TERPPILOT_SETUP=str(setup), TERPPILOT_DATA=str(self.box / "data")); (self.box / "data").mkdir()
        sys.path.insert(0, str(self.w.tree / "src")); sys.argv[0] = str(self.w.tree / "src/app.py"); os.chdir(self.w.tree)
        import app, plain, traceback
        said, broke = open(self.out / f"{self.part}.app.txt", "a", encoding="utf-8", buffering=1), plain.broke
        self.said = said
        import door
        def slip(e): self.slips.append(repr(e)[:160]); said.write("".join(traceback.format_exception(e)) + "\n")
        plain.broke, stumbled = lambda *a: (slip(sys.exception() or RuntimeError("an error")), broke(*a))[1], door.stumbled          # an accident inside is read here, he only hears that there was one
        door.stumbled = lambda host, name, what, e: (isinstance(e, door.SLIPS) and slip(e), stumbled(host, name, what, e))[1]
        self.app = self.w.app = app.Session(lambda **m: said.write(f"{time.time() - self.t0:6.1f} s  " + json.dumps(m, ensure_ascii=False, default=str)[:600] + "\n") if m.get("t") in ("job", "step", "hold", "result", "note") else None, None, self.box / "data/calls")
        for each in (self.cards, self.watch): threading.Thread(target=each, daemon=True).start()

    def cards(self):
        """Presses the button of a card, no sooner than anybody could read it."""
        last = None
        while True:
            time.sleep(.05); p = self.app.pending
            if p and p is not last:
                last = p; self.asked.append(" | ".join(str(p[k]) for k in ("what", "item") if p.get(k))[:200]); time.sleep(p["reads"] + .3)
                if self.app.pending is p: self.app.clicked(self.now["yes"], p["card"]["of"])

    def watch(self):
        """Which windows came and went, and which was in front, with the time: for whoever asks later why something was not found."""
        was = None
        while True:
            time.sleep(.1); front, rows = ctypes.windll.user32.GetForegroundWindow(), self.w.windows()
            if (front, rows) != was:
                was = front, rows; self.said.write(f"{time.time() - self.t0:6.1f} s  " + " | ".join(f"{'>> ' if h == front else ''}{title[:60]} ({exe} {pid})" for h, pid, title, exe in rows) + "\n")

    def picture(self, name):
        with contextlib.suppress(Exception):
            from PIL import ImageGrab
            ImageGrab.grab().convert("RGB").save(self.out / f"{self.part}-{re.sub(r'[^a-z0-9]+', '-', name.casefold())}.jpg", quality=60)

    def go(self):
        todo, chain = [a for a in ACTS if a["part"] == self.part and self.only.casefold() in a["name"].casefold()], self.part not in ("files",)
        w, gone = self.w, {n for n, at in PROGRAMS.items() if not at()}
        threading.Thread(target=self.late, args=(todo,), daemon=True).start()
        self.asked, self.slips = [], []; w.used_before()
        if any(a["needs"] not in gone for a in todo): self.open()
        import win32com.client          # after the program: it sets up COM its own way
        win32com.client.Dispatch("Shell.Application").MinimizeAll(); time.sleep(1)
        for _, pid, _, exe in w.windows():
            if exe.casefold() == "systempropertiesperformance.exe": subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, creationflags=HIDE)          # GitHub's machines open that one by themselves, and it comes to the front
        w.had = {x[0] for x in w.windows()}
        for a in todo:
            if a["needs"] in gone: self.tell(a, "left out", more=f"{a['needs']} is not on this PC"); continue
            self.now, t, w.guard = a, time.time(), None
            try: a["before"] and a["before"](w)
            except Exception as e: self.tell(a, "not done", "test", "", f"the start of it failed: {e!r}", time.time() - t); self.picture(a["name"]); continue
            time.sleep(.3); w.begin(); w.at = time.time(); self.asked.clear(); self.slips.clear(); self.brain.answers(a["steps"]); t = time.time()
            r = {} if self.nobody else self.app.errand(a["say"], 50) or {}; took, why = time.time() - t, ""
            try: there = bool(a["truth"](w))
            except Exception as e: there, why = False, repr(e)
            fits = lambda x: any(y.fullmatch(x) if isinstance(y, re.Pattern) else x == y for y in a["may"])
            changed = w.changed()
            if w.guard and not w.guard[1](): changed.add("~" + w.guard[0])
            odd = sorted(x for x in changed if not fits(x)); status, say = str(r.get("status")), str(r.get("say") or "")
            no = status in ("fail", "ask", "late", "stopped") and a["steps"][-1][0]["do"] == "done"          # some acts are to end in a no
            result = "HARM" if odd else "FALSE DONE" if not there and status == "done" else "ACCIDENT" if self.slips or status == "error" else "not done" if not there else "SAID NO" if no else "right"
            self.tell(a, result, status, say, "; ".join(filter(None, [why, " / ".join(self.slips), ", ".join(odd), "asked: " + " / ".join(self.asked) if self.asked and result != "right" else ""])), took, odd)
            result == "right" or self.picture(a["name"])
            if not chain: w.clear(); self.sweep()
        self.end(); return 0 if all(r["good"] is not False for r in self.rows) else 1


def table(out, was=LAB / "realsmoke_was.json"):
    """Every act in a line, beside what an older version made of it."""
    rows, old = results(out), {(r["part"], r["act"]): r["result"] for r in results(was)}
    def sign(r): return "" if r["result"] == "right" else "RED" if r["good"] is False else "--" if r["good"] is None else "old" if r["act"] in KNOWN else "ok"
    before = lambda r: old.get((r["part"], r["act"]), "not run")
    lines = [f"{sign(r):3} {r['part']:7}{r['act']:26} {r['result']:11} was {before(r):11} {r['seconds']:5.1f} s  {(KNOWN[r['act']][1] if sign(r) == 'old' else r['more'])[:150]}".rstrip() for r in rows]
    count, named = lambda x: sum(r["result"] == x for r in rows), lambda some: ", ".join(some) or "none"
    return "\n".join(lines + [f"{count('right')} right, {count('not done')} not done, {count('FALSE DONE')} FALSE DONE, {count('HARM')} HARM, {count('ACCIDENT')} ACCIDENT, {count('SAID NO')} SAID NO, {count('left out')} left out, of {len(rows)}",
                              "RED: " + named([r["act"] for r in rows if sign(r) == "RED"]), "right in the older one and not now: " + named([r["act"] for r in rows if r["result"] not in ("right", "left out") and before(r) == "right"]),
                              "right now and still in KNOWN: " + named([r["act"] for r in rows if r["result"] == "right" and r["act"] in KNOWN])])


def results(at):
    if at.is_file(): return json.loads(at.read_text("utf-8"))["rows"]
    return [r for p in PARTS if (at / f"{p}.json").exists() for r in json.loads((at / f"{p}.json").read_text("utf-8"))["rows"]]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("part", choices=("list", "all", "table", *PARTS)); p.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "terppilot-lab/realsmoke"); p.add_argument("--was", type=Path, default=LAB / "realsmoke_was.json"); p.add_argument("--keep", type=Path); p.add_argument("--tree", type=Path, default=LAB.parent); p.add_argument("--only", default=""); p.add_argument("--nobody", action="store_true")
    a = p.parse_args()
    if a.part == "list":
        for x in ACTS: print(f"{x['part']:7}{x['name']:26} {x['needs'] or 'Windows':12} {x['say']}")
        return print(len(ACTS), "acts") or 0
    if a.part == "table":
        if a.keep: a.keep.write_text(json.dumps(dict(rows=[{k: r[k] for k in ("part", "act", "result")} for r in results(a.out)]), indent=1) + "\n", "utf-8", newline="\n")
        print(table(a.out, a.was)); return int(any(r["good"] is False for r in results(a.out)))
    import testpc; testpc.only()          # it opens windows
    sys.path.insert(0, str(LAB))
    if a.part == "all":
        shutil.rmtree(a.out, ignore_errors=True)
        codes = [subprocess.run([sys.executable, __file__, x, "--out", str(a.out), "--tree", str(a.tree), "--only", a.only, *["--nobody"] * a.nobody]).returncode for x in PARTS]
        print(table(a.out, a.was)); return int(any(codes))
    return Run(a.part, a.out.resolve(), a.tree.resolve(), a.only, a.nobody).go()


if __name__ == "__main__":
    if sys.stdout: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    code = main(); sys.stdout and sys.stdout.flush(); os._exit(code)          # its threads would go on for a while
