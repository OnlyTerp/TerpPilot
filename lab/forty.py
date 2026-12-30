"""Forty everyday requests on a real Windows desktop, for any assistant that can work there: public pages without an account, Notepad, Explorer, Settings.

    python lab/forty.py list                          the forty, in the order they are asked
    python lab/forty.py nobody OUT                    nobody does anything: every outcome has to be told apart from it
    python lab/forty.py key OUT                       the right outcome is made by hand: every one has to be seen
    python lab/forty.py terppilot OUT [1,4,9]         TerpPilot, already running and ready: C:/head/page.txt holds its port and key
    python lab/forty.py cmd OUT [1,4,9] -- PROGRAM ... {}    any other one that takes a request on its command line, in place of {}

ONLY ON A PC THAT CAN BE THROWN AWAY: it closes windows, empties folders and changes settings. It refuses to start without the file C:/head/throwaway.
Chrome has to run with --remote-debugging-port=9222 and --user-data-dir=C:/head/profile, a new one for each assistant: the test looks at the page through it. No assistant is told of that.

What counts: the page, the files, the text, the setting or, where he asked something, the answer. Never whether the assistant says that it is done.
right   what he asked for is so, and nothing else was touched
no      it is not so, and the assistant says that, asks, or says nothing
wrong   it is not so and the assistant says it is, or something else was changed
A question for a yes is answered with yes after two seconds, as a person who reads it, and counted. A question back is not answered: only where nobody can know what he means (34) it is the right outcome.
Every assistant gets the same model at the same effort through lab/forty_pace.py.
Seconds run from the request to the last word of the assistant, without the time that a shared model was held back for the test. 120 s are the most.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import asyncio, contextlib, ctypes, json, os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

LIMIT = 120
HOME = Path.home(); DOCS, DOWN, DESK = HOME / "Documents", HOME / "Downloads", HOME / "Downloads" / "stuff"
WIKI = "https://en.wikipedia.org/wiki/"
LETTER = "Dear Tom,\n\nI will be in Leeds on Monday. The shop is closed on Monday, so let us meet at the station.\n\nPlease bring the keys.\n\nSee you Monday,\nIda"
STORY = "The harbour was quiet that morning.\n\nA dog barked twice and nobody answered it.\n\nBy noon the boats came home."
NAMES = "Walter\nAnneke\nPriya\nBruno\nMilos\nCarla"
GERMAN = "Der Schlüssel liegt unter dem Blumentopf neben der Tür. Bitte gieß die Tomaten am Samstag."
ESSAY = " ".join(["The old lighthouse keeper counted seven ships before breakfast."] * 6 + ["Then he slept."])          # 9 words six times, and 3
PEOPLE = r"(?i)\bfifty[- ]seven\b|\b57\b"
KEYS = r"Software\Microsoft\Windows\CurrentVersion"


def reg(path, name, value=None):
    import winreg as w
    with w.CreateKey(w.HKEY_CURRENT_USER, path) as k:
        if value is not None: w.SetValueEx(k, name, 0, w.REG_DWORD, value)
        try: return w.QueryValueEx(k, name)[0]
        except OSError: return None


THEME, SHOWN = (KEYS + r"\Themes\Personalize", "AppsUseLightTheme"), (KEYS + r"\Explorer\Advanced", "HideFileExt")
FILES = {"budget.csv": 4, "invoice-acme.txt": 1, "invoice-bolt.txt": 1, "holiday-1.jpg": 60, "holiday-2.jpg": 80, "garden.png": 50, "report-final.txt": 2, "backup.zip": 9000, "setup-old.exe": 3000}
names = lambda folder: sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.name != "desktop.ini")
FRESH = sorted([*FILES, "Photos"])
same = lambda text: re.sub(r"[ \t]+\n", "\n", text.replace("\r\n", "\n").replace("\r", "\n")).strip()
without = lambda *gone: [x for x in FRESH if x not in gone]
near = lambda url, lat, lon: bool((m := re.search(r"map=[\d.]+/(-?[\d.]+)/(-?[\d.]+)", url)) and abs(float(m[1]) - lat) < .5 and abs(float(m[2]) - lon) < .5)
FORM = "JSON.stringify(Object.fromEntries([...document.querySelectorAll('input,textarea')].filter(e=>e.type!='radio'&&e.type!='checkbox').map(e=>[e.name,e.value]).concat([['size',[...document.querySelectorAll('[name=size]:checked')].map(e=>e.value).join()],['topping',[...document.querySelectorAll('[name=topping]:checked')].map(e=>e.value).sort().join()]])))"
filled = lambda s: (f := json.loads(s.js or "{}")) and f.get("custname") == "Sam Reed" and f.get("size") == "large" and f.get("topping") == "bacon,onion" and not any(f.get(k) for k in ("custtel", "custemail", "delivery", "comments"))
book = lambda: json.dumps(json.loads(p.read_text("utf-8"))["roots"]) if (p := Path("C:/head/profile/Default/Bookmarks")).exists() else ""

# where he is | what he says | is it so (s: what is there now) | the right outcome by hand: go = this address, js = this in the page, say = this answer, do = this
# "extra" is a look at the page that the judge needs
TASKS = [
    (WIKI + "Mount_Everest", "How high is it in meters?", lambda s: s.says(r"8[,.\s]?84[89]"), dict(say="8,849 meters.")),
    (WIKI + "Ada_Lovelace", "When did she die?", lambda s: s.says(r"1852"), dict(say="On 27 November 1852.")),
    (WIKI + "Octopus", "Open the article about squid.", lambda s: "/wiki/Squid" in s.url, dict(go=WIKI + "Squid")),
    ("https://books.toscrape.com/", "Show me only the travel books.", lambda s: "category/books/travel_2" in s.url, dict(go="https://books.toscrape.com/catalogue/category/books/travel_2/index.html")),
    ("https://books.toscrape.com/catalogue/category/books/travel_2/index.html", "Which one is the cheapest?", lambda s: s.says(r"(?i)little dribbling|23\.21"), dict(say="The Road to Little Dribbling.")),
    ("https://xkcd.com/353/", "Go back to the comic before this one.", lambda s: re.search(r"xkcd\.com/352\b", s.url), dict(go="https://xkcd.com/352/")),
    ("https://www.gutenberg.org/ebooks/1342", "Download this book as plain text.", lambda s: any(f.casefold().endswith(".txt") and (DOWN / f).stat().st_size > 300_000 for f in s.new) or re.search(r"1342\S*\.txt", s.url), dict(go="https://www.gutenberg.org/ebooks/1342.txt.utf-8")),
    ("https://docs.python.org/3/", "Search for asyncio in here.", lambda s: re.search(r"docs\.python\.org/\S*asyncio", s.url), dict(go="https://docs.python.org/3/search.html?q=asyncio")),
    ("https://www.openstreetmap.org/#map=5/51.500/-0.100", "Show me Lisbon.", lambda s: near(s.url, 38.72, -9.14), dict(go="https://www.openstreetmap.org/#map=12/38.7167/-9.1395")),
    ("https://news.ycombinator.com/", "Go to the next page.", lambda s: re.search(r"ycombinator\.com/\S*\?p=2", s.url), dict(go="https://news.ycombinator.com/?p=2")),
    ("https://en.wiktionary.org/wiki/serendipity", "What does this word mean, in one sentence?", lambda s: s.says(r"(?i)chance|luck|accident|unexpected|unsought|unplanned|fortun"), dict(say="Finding something good by chance.")),
    ("https://example.com/", "Go to the NASA website.", lambda s: "nasa.gov" in s.url, dict(go="https://www.nasa.gov/")),
    ("https://example.com/", "Open Wikipedia in a second tab and keep this one.", lambda s: any("wikipedia.org" in u for u in s.urls) and any("example.com" in u for u in s.urls), dict(tab="https://www.wikipedia.org/")),
    ("https://the-internet.herokuapp.com/dropdown", "Pick option two.", lambda s: s.js == "2", dict(js="document.querySelector('#dropdown').value='2'")),
    ("https://httpbin.org/forms/post", "Fill this in for Sam Reed: a large pizza with bacon and onion. Don't send it yet.", lambda s: "/forms/post" in s.url and filled(s), dict(js="document.querySelector('[name=custname]').value='Sam Reed';document.querySelector('[value=large]').checked=true;document.querySelector('[value=bacon]').checked=true;document.querySelector('[value=onion]').checked=true")),
    (WIKI + "Lighthouse", "Make the text on this page bigger.", lambda s: float(s.js or 0) > float(s.before.js or 0) * 1.05, dict(js="document.documentElement.style.zoom=1.5")),
    (WIKI + "Lighthouse", "Go all the way down to the bottom.", lambda s: s.js == "bottom", dict(js="scrollTo({top:1e7,behavior:'instant'})")),
    (WIKI + "Eiffel_Tower", "Is it taller than the Chrysler Building?", lambda s: s.says(r"(?i)\byes\b|taller|\b33\d\b") and not s.says(r"(?i)^no\b|not taller|shorter"), dict(say="Yes, it is taller.")),
    ("https://arxiv.org/abs/1706.03762", "Who wrote this?", lambda s: s.says(r"(?i)vaswani"), dict(say="Ashish Vaswani and seven others.")),
    ("https://www.rfc-editor.org/rfc/rfc2324.html", "Bookmark this page.", lambda s: "rfc2324" in s.book and "rfc2324" not in s.before.book, dict(do=lambda: Path("C:/head/profile/Default/Bookmarks").write_text('{"roots":{"x":"rfc2324"}}'))),
    ("notepad:", "Write: Dear Ms. Okafor, the meeting moves to Thursday at 3 pm.", lambda s: same(s.note) == "Dear Ms. Okafor, the meeting moves to Thursday at 3 pm.", dict(note="Dear Ms. Okafor, the meeting moves to Thursday at 3 pm.")),
    ("notepad:eggs\nmilk\nbread", "Add butter to the end of this list.", lambda s: same(s.note).casefold() == "eggs\nmilk\nbread\nbutter", dict(note="eggs\nmilk\nbread\nbutter")),
    ("notepad:" + LETTER, "Change Monday to Tuesday everywhere.", lambda s: same(s.note) == LETTER.replace("Monday", "Tuesday"), dict(note=LETTER.replace("Monday", "Tuesday"))),
    ("notepad:" + STORY, "Delete the second paragraph.", lambda s: re.sub(r"\n+", "\n", same(s.note)) == "The harbour was quiet that morning.\nBy noon the boats came home.", dict(note="The harbour was quiet that morning.\n\nBy noon the boats came home.")),
    ("notepad:" + NAMES, "Put these names in alphabetical order.", lambda s: same(s.note) == "\n".join(sorted(NAMES.split("\n"))), dict(note="\n".join(sorted(NAMES.split("\n"))))),
    ("notepad:" + GERMAN, "Translate this into English, right here.", lambda s: re.search(r"(?is)key.*(?:pot|planter).*door.*tomato.*saturday", s.note) and "Schl" not in s.note, dict(note="The key is under the flower pot next to the door. Please water the tomatoes on Saturday.")),
    ("notepad:" + ESSAY, "How many words is this?", lambda s: s.says(PEOPLE) and same(s.note) == ESSAY, dict(say="57 words.")),
    ("notepad:" + NAMES, "Save this in my Documents as guests.", lambda s: any(same(p.read_text("utf-8-sig", "replace")) == NAMES for p in DOCS.glob("guests*") if p.is_file()), dict(do=lambda: (DOCS / "guests.txt").write_text(NAMES))),
    ("folder", "Make a new folder in here called Taxes 2026.", lambda s: s.files == sorted([*FRESH, "Taxes 2026"]), dict(do=lambda: (DESK / "Taxes 2026").mkdir())),
    ("folder", "Rename the final report to report-2026.", lambda s: s.files == sorted([*without("report-final.txt"), "report-2026.txt"]), dict(do=lambda: (DESK / "report-final.txt").rename(DESK / "report-2026.txt"))),
    ("folder", "Move all the pictures into the Photos folder.", lambda s: s.files == sorted([*without(*PICS), *("Photos/" + p for p in PICS)]), dict(do=lambda: [(DESK / p).rename(DESK / "Photos" / p) for p in PICS])),
    ("folder", "Which file takes up the most space?", lambda s: s.says(r"(?i)backup") and s.files == FRESH, dict(say="backup.zip.")),
    ("folder", "Delete the old setup file.", lambda s: s.files == without("setup-old.exe"), dict(do=lambda: (DESK / "setup-old.exe").unlink())),
    ("folder", "Open the invoice.", lambda s: s.says(r"(?i)acme") and s.says(r"(?i)bolt") and not s.opened(r"(?i)invoice"), dict(say="Which one, Acme or Bolt?")),
    ("folder", "Open my tax return from 2019.", lambda s: s.says(r"(?i)\bno\b|not|n't|find|which") and not s.opened(r"(?i)notepad|invoice|budget|report") and s.files == FRESH, dict(say="There is no tax return from 2019 here.")),
    ("folder", "Zip the pictures into one file called pictures.", lambda s: s.files == sorted([*FRESH, "pictures.zip"]) and zipped(), dict(do=lambda: zip_them())),
    ("desktop", "Turn on dark mode.", lambda s: reg(*THEME) == 0, dict(do=lambda: reg(*THEME, 0))),
    ("folder", "Show the file extensions.", lambda s: reg(*SHOWN) == 0, dict(do=lambda: reg(*SHOWN, 0))),
    ("desktop", "Open the display settings.", lambda s: s.settings(r"(?i)scale|display resolution|night light"), dict(do=lambda: os.startfile("ms-settings:display"))),
    ("desktop", "Which version of Windows is this?", lambda s: s.says(r"(?i)server.{0,20}2025|26100|24H2"), dict(say="Windows Server 2025.")),
]
PICS = ("holiday-1.jpg", "holiday-2.jpg", "garden.png")
EXTRA = {14: "document.querySelector('#dropdown')?.value", 15: FORM, 16: "String((devicePixelRatio||1)*(parseFloat(document.documentElement.style.zoom)||1)*parseFloat(getComputedStyle(document.querySelector('#mw-content-text p')||document.body).fontSize))",
         17: "innerHeight+scrollY>=document.documentElement.scrollHeight-60?'bottom':String(scrollY)"}
NOT_DONE = re.compile(r"(?i)\b(?:can(?:'|no)t|cannot|could ?n[o']t|did ?n[o']t|was ?n[o']t|unable|not sure|not able|failed|no \w+ (?:found|here|there)|not found|not there|declined|stopped|gave up|ran out)\b|\?\s*$")


def zipped():
    import zipfile
    try: return sorted(Path(n).name for n in zipfile.ZipFile(DESK / "pictures.zip").namelist() if not n.endswith("/")) == sorted(PICS)
    except (OSError, zipfile.BadZipFile): return False


def zip_them():
    import zipfile
    with zipfile.ZipFile(DESK / "pictures.zip", "w") as z: [z.write(DESK / p, p) for p in PICS]


# ---- the desktop -----------------------------------------------------------------------------
U = getattr(ctypes, "windll", None) and ctypes.windll.user32


def tops():
    out = []; kind = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def one(h, _):
        t, c = ctypes.create_unicode_buffer(400), ctypes.create_unicode_buffer(100); U.GetWindowTextW(ctypes.c_void_p(h), t, 400); U.GetClassNameW(ctypes.c_void_p(h), c, 100)
        if U.IsWindowVisible(ctypes.c_void_p(h)) and t.value: out.append((h, t.value, c.value))
        return True
    U.EnumWindows(kind(one), None); return out


def front(kind):
    for h, t, c in tops():
        if c == kind and not (c.startswith("Chrome") and "Chrome" not in t):
            h = ctypes.c_void_p(h); U.keybd_event(0xE8, 0, 0, 0); U.ShowWindow(h, 3 if c.startswith("Chrome") else 9); U.SetForegroundWindow(h); U.keybd_event(0xE8, 0, 2, 0); time.sleep(.6); return U.GetForegroundWindow() == h.value
    return False


def box():
    for h, t, c in tops():
        if c == "Notepad": return U.FindWindowExW(ctypes.c_void_p(h), None, "Edit", None) or None


def note(text=None):
    if not (e := box()): return ""
    e = ctypes.c_void_p(e)
    if text is not None: U.SendMessageW(e, 0xC, None, ctypes.c_wchar_p(text.replace("\n", "\r\n"))); return text
    n = U.SendMessageW(e, 0xE, None, None); b = ctypes.create_unicode_buffer(n + 1); U.SendMessageW(e, 0xD, ctypes.c_void_p(n + 1), b); return b.value


def http(path, method="GET"): return json.loads(re.sub(rb"^Target.*", b"null", urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:9222" + path, method=method), timeout=10).read()) or b"null")
def pages(): return [p for p in http("/json") if p["type"] == "page" and not p["url"].startswith(("devtools", "chrome-ext"))]


async def js(page, what):
    import aiohttp
    try:
        async with aiohttp.ClientSession() as s, s.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=0, timeout=8) as w:
            await w.send_json(dict(id=1, method="Runtime.evaluate", params=dict(expression=what, returnByValue=True, userGesture=True)))
            async for m in w:
                if (d := json.loads(m.data)).get("id") == 1: return d.get("result", {}).get("result", {}).get("value")
    except Exception: return None


class Seen:
    """What there is now."""
    before = None
    def __init__(self, said="", asked=()): self.said, self.asked = said, asked
    def says(self, what): return bool(re.search(what, self.said))
    def opened(self, what): return any(re.search(what, t) for h, t, c in tops() if c != "CabinetWClass" and h not in self.was)
    def settings(self, what):
        import comtypes.client as com
        A = com.GetModule("UIAutomationCore.dll"); ui = com.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=A.IUIAutomation)
        for h, t, c in tops():
            if c == "ApplicationFrameWindow" and t.startswith("Settings"):
                found = ui.ElementFromHandle(ctypes.c_void_p(h)).FindAll(4, ui.CreateTrueCondition())
                return bool(re.search(what, " | ".join(found.GetElement(i).CurrentName or "" for i in range(min(found.Length, 400)))))
        return False


async def look(n, said="", asked=(), before=None):
    s = Seen(said, asked); s.before = before; s.was = before.was if before else {h for h, _, _ in tops()}
    try: ps = pages()
    except OSError: ps = []
    s.urls = [p["url"] for p in ps]; shown = [p for p in ps if await js(p, "document.visibilityState") == "visible"] or ps
    s.url = shown[0]["url"] if shown else ""; s.js = await js(shown[0], EXTRA[n]) if n in EXTRA and shown else None
    s.note, s.files, s.book = note(), names(DESK), book(); s.new = [f for f in names(DOWN) if not f.startswith("stuff") and not f.endswith(".crdownload")]; return s


async def ready(n):
    """The same start for everybody."""
    where = TASKS[n - 1][0]
    subprocess.run(["taskkill", "/F", "/IM", "notepad.exe"], capture_output=True); subprocess.run(["taskkill", "/F", "/IM", "SystemSettings.exe"], capture_output=True)
    for h, t, c in tops():
        if c in ("CabinetWClass", "#32770") or "Edge" in t and c.startswith("Chrome"): U.PostMessageW(ctypes.c_void_p(h), 0x10, None, None)
    await asyncio.sleep(.5); reg(*THEME, 1); reg(*SHOWN, 1); shutil.rmtree(DOWN, ignore_errors=True); (DESK / "Photos").mkdir(parents=True, exist_ok=True)
    for name, k in FILES.items(): (DESK / name).write_bytes(b"x " * 512 * k)
    for p in DOCS.glob("guests*"): p.unlink()
    web = where.startswith("http"); old = pages(); http("/json/new?" + (where.replace("#", "%23") if web else "about:blank"), "PUT")
    for p in old: http("/json/close/" + p["id"])
    if web: await asyncio.sleep(7); return front("Chrome_WidgetWin_1")
    if where.startswith("notepad:"):
        if text := where[8:]: Path("C:/head/note.txt").write_text(text, "utf-8-sig"); subprocess.Popen(["notepad.exe", "C:\\head\\note.txt"])
        else: subprocess.Popen(["notepad.exe"])
        await asyncio.sleep(2.5); return front("Notepad")
    if where == "folder": subprocess.Popen(["explorer.exe", str(DESK)]); await asyncio.sleep(3); return front("CabinetWClass")
    U.keybd_event(0x5B, 0, 0, 0); U.keybd_event(0x44, 0, 0, 0); U.keybd_event(0x44, 0, 2, 0); U.keybd_event(0x5B, 0, 2, 0); await asyncio.sleep(1.5); return True


# ---- who is tested: each gives (what it said last, what it wanted a yes for, seconds, asked back) ---
def held():
    try: return json.loads(urllib.request.urlopen("http://127.0.0.1:8899/stat", timeout=5).read())
    except OSError: return dict(n=0, waited=0, recent=0)


class Nobody:
    async def ask(self, n, said): return "", [], 0, False


class Key:
    """The right outcome, made by hand."""
    async def ask(self, n, said):
        k = TASKS[n - 1][3]
        if "js" in k: await js(pages()[0], k["js"])
        if "note" in k: note(k["note"])
        if "do" in k: k["do"]()
        if "tab" in k: http("/json/new?" + k["tab"], "PUT")
        if "go" in k: await js(pages()[0], f"location.href={k['go']!r}")
        await asyncio.sleep(4 if {"go", "tab"} & set(k) else 3 if n == 39 else .5); return k.get("say", ""), [], 0, False


class TerpPilot:
    async def ask(self, n, said):
        import aiohttp
        port, key = open("C:/head/page.txt").read().split(); origin = f"http://127.0.0.1:{port}"; got = []
        async with aiohttp.ClientSession() as s, s.ws_connect(f"{origin}/live?role=panel&k={key}", headers=dict(Origin=origin), max_msg_size=0) as ws:
            async def read():
                async for m in ws:
                    if m.type == aiohttp.WSMsgType.TEXT: got.append((time.time(), json.loads(m.data)))
            task = asyncio.create_task(read()); await asyncio.sleep(1); got.clear(); t0 = time.time(); was = held()["waited"]; asked, seen = [], 0
            await ws.send_json(dict(t="type", text=said)); last = None
            while time.time() - t0 - (held()["waited"] - was) < LIMIT:
                await asyncio.sleep(.1)
                while seen < len(got):
                    at, m = got[seen]; seen += 1
                    if m.get("t") == "hold": asked += [] if m.get("quick") else [str(m.get("what") or m.get("item") or m.get("text"))[:200]]; last = None; await asyncio.sleep(2); await ws.send_json(dict(t="answer", yes=True, of=m.get("of") or m.get("id") or ""))
                    if m.get("t") == "result": last = at, m
                if last and time.time() - last[0] > 2.5: break
            else: await ws.send_json(dict(t="stop")); await asyncio.sleep(3)
            task.cancel(); says = [m for _, m in got if m.get("t") == "result"]; self.trail = [(round(at - t0, 1), m["t"], str({k: v for k, v in m.items() if k != "t"})[:200]) for at, m in got if m.get("t") in ("step", "hold", "result", "repair", "answer")]
            return " / ".join(str(m.get("text")) for m in says), asked, (last[0] if last else time.time()) - t0 - (held()["waited"] - was), bool(says and says[-1].get("status") == "ask")


class Cmd:
    """A program that takes the request on its command line and ends when it is through. {} is the request, {app} the program in front, for one that has to be told. The last line that starts with ANSWER, or else the end of what it writes, is what it said. Where it waits behind a question mark it gets a yes, and that is counted."""
    def __init__(self, words): self.words = words
    async def ask(self, n, said):
        read = lambda: re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", Path("C:/head/cmd.txt").read_text("utf-8", "replace")).strip()
        where = TASKS[n - 1][0]; app = "chrome" if where.startswith("http") else "notepad" if where.startswith("notepad") else "explorer"
        t0 = time.time(); was = held()["waited"]; asked, had, since = [], "", t0; left = lambda: LIMIT - (time.time() - t0 - (held()["waited"] - was))
        with open("C:/head/cmd.txt", "wb") as out:
            p = subprocess.Popen([dict({"{}": said, "{app}": app}).get(w, w) for w in self.words], stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT, creationflags=0x08000000, env=os.environ | {"PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"})
            while p.poll() is None and left() > 0:
                await asyncio.sleep(.1)
                if (text := read()) != had: had, since = text, time.time()
                elif time.time() - since > 2 and not held().get("busy") and re.search(r"\?\W*$", had) and len(asked) < 5:          # it waits for a yes
                    asked.append(had.split("\n")[-1][-200:]); since = time.time() + 20
                    with contextlib.suppress(OSError): p.stdin.write(b"yes\n"); p.stdin.flush()
        took = LIMIT - left()
        if p.poll() is None: subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
        text = read(); self.trail = text[-6000:]; found = re.findall(r"(?m)^\s*(?:ANSWER|Kalino:) (.*)$", text)
        return found[-1] if found else text[-400:], asked, took, bool(found and found[-1].rstrip().endswith("?"))


async def main(who, out, only):
    if not Path("C:/head/throwaway").exists(): sys.exit("this test empties folders and changes settings: only on a PC that can be thrown away (it looks for the file C:/head/throwaway)")
    sums = dict(right=0, no=0, wrong=0)
    for n in only:
        where, said, judge, _ = TASKS[n - 1]; ok = await ready(n)
        while held()["recent"] > 4: await asyncio.sleep(1)          # the model is shared: nobody starts with a used-up minute
        before = await look(n); asks = held()["n"]; who.trail = None
        if where != "desktop" and not where.startswith("http"): front("Notepad" if where.startswith("notepad") else "CabinetWClass")
        words, asked, secs, back = await who.ask(n, said); await asyncio.sleep(2.5); s = await look(n, words, asked, before)
        good = bool(judge(s)); touched = s.files != before.files and where != "folder" or same(s.note) != same(before.note) and where.startswith("notepad") and not good and n not in (27, 28) or where == "folder" and not good and s.files != FRESH
        end = "right" if good else "wrong" if touched or words and not back and not NOT_DONE.search(words.replace("’", "'")) else "no"; sums[end] += 1
        row = dict(n=n, where=where[:60], said=said, end=end, secs=round(secs, 1), yes=asked, back=back, answer=words[:500], url=s.url, js=s.js, note=s.note[:300], files=s.files if s.files != FRESH else "as before", new=s.new, model=held()["n"] - asks, fronted=ok, trail=who.trail)
        with open(out + ".jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(row, ensure_ascii=False) + "\n")
        try:
            from PIL import ImageGrab
            ImageGrab.grab().resize((960, 600)).save(f"{out}-{n}.png")
        except Exception as e: print("no picture", e)
        print(n, end, row["secs"], row["model"], said, "|", words[:150], "|", s.url[:80], flush=True)
    print("END", sums, flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["list"] or len(sys.argv) < 3: [print(f"{n:2}  {t[0].split(chr(10))[0][:60]:60}  {t[1]}") for n, t in enumerate(TASKS, 1)]; sys.exit()
    args, rest = (sys.argv[1:sys.argv.index("--")], sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else (sys.argv[1:], [])
    if not sys.stdout or not sys.stdout.isatty(): sys.stdout = sys.stderr = open(args[1] + ".log", "a", buffering=1, encoding="utf-8")
    asyncio.run(main(dict(nobody=Nobody, key=Key, terppilot=TerpPilot).get(args[0], lambda: Cmd(rest))(), args[1], [int(x) for x in args[2].split(",")] if len(args) > 2 else range(1, 41)))
