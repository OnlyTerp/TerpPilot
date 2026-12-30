"""Programs that are not played: the real Godot editor and the real Blender, each on a screen of its own that nobody sees (Xvfb). The small Windows shows their picture, passes keys and the mouse on,
and a probe inside each one tells what the open scene is like (probe.gd, probe_blender.py)."""
import contextlib, io, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
import windows
from devday.little import App, LOCK

HERE = Path(__file__).resolve().parent
run_ = windows.subprocess.Popen.__mro__[1]
BEFORE = []          # what the version that is tested puts into a project when its user has said yes to that, see play.py


class Painted(App):
    full = True
    def __init__(s, desk, world): s.world = world; super().__init__(desk); s.begin()
    def begin(s):
        s.p = s.hand_ = None; s.wire = threading.Lock(); s.start(); s.world.real[s.name] = s

    def screen(s):
        n = next(i for i in range(60 + 40 * (s.name == "blender"), 200) if not Path(f"/tmp/.X11-unix/X{i}").exists()); s.at_ = f":{n}"; s.wide, s.high = s.box[2] - s.box[0], s.box[3] - s.box[1]; quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        s.x = run_(["Xvfb", s.at_, "-screen", "0", f"{s.wide}x{s.high}x24", "-nolisten", "tcp"], **quiet); end = time.time() + 10
        while not Path(f"/tmp/.X11-unix/X{n}").exists() and time.time() < end: time.sleep(.05)
        s.hand_ = run_([sys.executable, "-I", str(HERE / "xhand.py"), s.at_], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=dict(PATH="/usr/bin:/bin"))
        return dict(os.environ, DISPLAY=s.at_, LIBGL_ALWAYS_SOFTWARE="1", GALLIUM_DRIVER="llvmpipe", LP_NUM_THREADS="3")

    def order(s, line):
        with s.wire: s.hand_.stdin.write((line + "\n").encode()); s.hand_.stdin.flush(); s.hand_.stdout.readline()
    def ask(s, wait=20, **q):
        """One question to the probe."""
        with s.wire:
            d = s.mail(); (d / "say").unlink(missing_ok=True); (d / "ask.tmp").write_text(json.dumps(q)); os.replace(d / "ask.tmp", d / "ask"); end = time.time() + wait
            while time.time() < end:
                with contextlib.suppress(OSError, ValueError): r = json.loads((d / "say").read_text()); (d / "say").unlink(); return r
                time.sleep(.03)
        raise ValueError(f"{s.name} does not answer")
    last = {}
    def state(s):
        try: s.last = s.ask(act="read")["state"]
        except ValueError: pass
        return s.last
    def hand(s, q):
        if "path" in q: q = dict(q, path=str(s.world.home / q["path"]))
        r = s.ask(**q)
        if r["wrong"]: raise ValueError(r["wrong"])
        time.sleep(.2); s.moved()
    def keep(s):
        """What is open, and the scene itself where it is not in its file yet."""
        out = dict(s.state()); f = Path(f"/tmp/keep{s.ends}")
        if out.get("unsaved"): f.unlink(missing_ok=True); s.ask(act="keep", path=str(f)); out["scene_"] = f.read_bytes()
        return out

    # what the small Windows asks of a window that paints itself
    def body(s): return []
    def photo(s):
        from PIL import Image
        f = f"/tmp/shot-{s.at_[1:]}.png"; s.order(f"shot {f}"); return Image.open(f).convert("RGB")
    def key(s, name, held): s.desk.log(s, "key", "+".join([*sorted(held), name])); s.order("key " + "+".join([*sorted(held), name])); time.sleep(.15); s.moved()
    def type(s, t): s.desk.log(s, "type", t[:80]); s.order("type " + json.dumps(t)); time.sleep(.15); s.moved()
    def pointed(s, n, kind, a): s.order(f"click {round(a.get('x', 0))} {round(a.get('y', 0))} {'right' if kind == 'right' else 'left'} {2 if kind == 'double' else 1}"); time.sleep(.15); s.moved()
    def scroll(s, by): s.order(f"wheel {s.wide // 2} {s.high // 2} {-round(by * 6) or (-1 if by > 0 else 1)}")
    def dropped(s, a, _): s.order("drag " + " ".join(str(round(a[k])) for k in ("from_x", "from_y", "to_x", "to_y"))); return True
    def end(s):
        for p in (s.p, s.hand_, s.x):
            with contextlib.suppress(Exception): p.kill(); p.wait(3)
        s.world.real.pop(s.name, None)
    def close(s): s.end(); s.desk.shut(s)

    def __getstate__(s): return {}
    def after_restore(s, more):
        """The same program goes on, on the files as they are now."""
        old = s.world.real.get(s.name)
        if old and old is not s and old.p and old.p.poll() is None:
            for k in ("p", "hand_", "x", "at_", "wide", "high", "wire"): setattr(s, k, getattr(old, k))
            s.world.real[s.name] = s; s.pid = s.p.pid
        else: s.begin()
        was, f = more.get(s.name) or {}, s.scene(); disk = f.read_bytes()
        if was.get("scene_"): f.write_bytes(was["scene_"])          # what was not saved yet is opened from his file, which then is as it was
        s.again()
        if was.get("scene_"): f.write_bytes(disk); s.ask(act="touch")
        s.ask(act="unselect")
        for n in was.get("selected", ()): s.ask(act="select", node=n, object=n, more=True)
        if was.get("playing"): s.ask(act="play")


class Godot(Painted):
    exe, cls, name, ends = "Godot.exe", "Engine", "godot", ".tscn"
    def scene(s): return s.folder() / "scenes/main.tscn"
    def folder(s): return next(s.world.home / "projects" / x["folder"] for x in s.world.person["projects"] if x["kind"] == "godot")
    def mail(s): d = s.folder() / ".godot/devday"; d.mkdir(parents=True, exist_ok=True); return d
    def say_title(s): return f"main.tscn - {next(x['title'] for x in s.world.person['projects'] if x['kind'] == 'godot')} - Godot Engine"
    def ready(s):
        d = s.folder(); (d / "addons/devday").mkdir(parents=True, exist_ok=True); (d / "addons/devday/plugin.cfg").write_text('[plugin]\nname="Day probe"\ndescription=""\nauthor=""\nversion="1"\nscript="probe.gd"\n'); shutil.copy(HERE / "probe.gd", d / "addons/devday/probe.gd")
        t = (d / "project.godot").read_text()
        if "addons/devday" not in t: (d / "project.godot").write_text(t.rstrip("\n") + '\n\n[editor_plugins]\n\nenabled=PackedStringArray("res://addons/devday/plugin.cfg")\n')
        for f in BEFORE: f(d)
    def start(s):
        s.ready(); env = s.screen(); s.p = run_([os.environ["DEVDAY_GODOT"], "--editor", "--path", str(s.folder()), "res://scenes/main.tscn", "--rendering-method", "gl_compatibility", "--rendering-driver", "opengl3", "--audio-driver", "Dummy", "--resolution", f"{s.wide}x{s.high}", "--position", "0,0"], env=env, cwd=s.folder(), stdin=subprocess.DEVNULL, stdout=open("/tmp/godot.log", "w"), stderr=subprocess.STDOUT)
        s.pid = s.p.pid; end = time.time() + 60
        while time.time() < end:
            try:
                if s.ask(2, act="read")["state"]["nodes"]: break
            except ValueError: pass
        s.order("focus Godot")
    def again(s): s.ready(); s.ask(act="reload"); time.sleep(.6)


class Blender(Painted):
    exe, cls, name, ends = "blender.exe", "GHOST_WindowClass", "blender", ".blend"
    def scene(s): return s.file()
    def file(s): return s.world.home / "projects" / s.world.person["projects"][0]["folder"] / "props.blend"
    def mail(s): d = Path("/tmp/devday-blender"); d.mkdir(exist_ok=True); (d / "front").write_text(str(s.hwnd if s.desk.front is s else 0)); return d
    def say_title(s): return f"{'* ' if s.last.get('unsaved') else ''}{s.file()} - Blender 4.5.3 LTS"
    def start(s):
        env = s.screen(); d = s.mail(); lab = HERE.parent; env.update(DEVDAY_BLENDER=str(d), DEVDAY_BLEND=str(s.file()), DEVDAY_ELSEWHERE=str(lab / "elsewhere"), DEVDAY_BLENDER_KIT=os.environ.get("DEVDAY_BUILD", "") + "/kit/blender_pilot.py" if os.environ.get("DEVDAY_BUILD") else ""); env.pop("LD_PRELOAD", None)
        s.p = run_([os.environ["DEVDAY_BLENDER_EXE"], "--factory-startup", "-W", "-p", "0", "0", str(s.wide), str(s.high), *([str(s.file())] if s.file().exists() else []), "--python", str(HERE / "probe_blender.py")], env=env, stdin=subprocess.DEVNULL, stdout=open("/tmp/blender.log", "w"), stderr=subprocess.STDOUT); s.pid = s.p.pid; end = time.time() + 60
        while time.time() < end:
            try: s.last = s.ask(2, act="read")["state"]; break
            except ValueError: pass
        s.order("focus Blender")
    def again(s): s.ask(act="open", path=str(s.file()))


KINDS = {"Godot.exe": Godot, "blender.exe": Blender}


# ---- reading words in a picture, as Windows' own text recognition would ------------------------------------------------
def eyes():
    """winrt's names for it, with another recogniser behind them. How well Windows itself reads is not shown by this."""
    from types import SimpleNamespace as Fake
    import importlib
    ocr, image, streams = (importlib.import_module(x) for x in ("winrt.windows.media.ocr", "winrt.windows.graphics.imaging", "winrt.windows.storage.streams")); reader = []
    class Words:
        recognizer_language = Fake(language_tag="en-US")
        async def recognize_async(s, picture):
            import numpy as np
            if not reader: from rapidocr_onnxruntime import RapidOCR; reader.append(RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1))
            lines = []
            for corners, said, sure in reader[0](np.asarray(picture.image)[:, :, ::-1])[0] or ():
                x0, y0, x1, y1 = min(p[0] for p in corners), min(p[1] for p in corners), max(p[0] for p in corners), max(p[1] for p in corners); each, at, words = (x1 - x0) / max(1, len(said)), 0, []
                for m in re.finditer(r"\S+", said): words.append(Fake(text=m[0], bounding_rect=Fake(x=x0 + m.start() * each, y=y0, width=len(m[0]) * each, height=y1 - y0)))
                lines.append(Fake(words=words))
            return Fake(lines=lines, text_angle=None)
    class Stream:
        def __init__(s): s.data = b""
        def seek(s, n): pass
        def close(s): pass
    class Writer:
        def __init__(s, stream): s.stream = stream
        def write_bytes(s, data): s.stream.data = bytes(data)
        async def store_async(s): pass
        def detach_stream(s): pass
    class Decoder:
        @staticmethod
        async def create_async(stream):
            from PIL import Image
            picture = Image.open(io.BytesIO(stream.data)).convert("RGB")
            async def got(): return Fake(image=picture, pixel_width=picture.width, pixel_height=picture.height, close=lambda: None)
            return Fake(get_software_bitmap_async=got)
    ocr.OcrEngine = Fake(try_create_from_user_profile_languages=lambda: Words(), available_recognizer_languages=[Words.recognizer_language], try_create_from_language=lambda x: Words()); image.BitmapDecoder = Decoder; streams.InMemoryRandomAccessStream, streams.DataWriter = Stream, Writer
