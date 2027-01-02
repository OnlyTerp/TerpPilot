"""Spoken game asset jobs with real files, Explorer and the Recycle Bin standing in."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import wave
import zipfile

import numpy as np
from PIL import Image, ImageChops, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import chores, host, pc, pilot, system, undo, carry, door, words as speech


# Four ways of asking for each result. The folder and the selection come only from Explorer.
CASES = [
    ("size", ["Make all of these 1024 and power of two", "Resize these textures to 1024 by 1024", "Make these images 1K square", "Scale the selected textures to 1024 pixels"]),
    ("cut", ["Cut the background out", "Remove the white background from this sprite", "Make the background transparent", "Get rid of the background on this picture"]),
    ("sheet", ["Turn these into a sprite sheet", "Merge these PNGs into one spritesheet", "Make a sprite sheet from the selected frames", "Pack these animation frames into a sprite sheet"]),
    ("loop", ["Trim the silence and make it loop", "Make this sound loop seamlessly", "Trim the silence off this sound and loop it", "Make a seamless loop from this sample"]),
    ("ogg", ["Convert these to OGG", "Batch convert these WAVs to Ogg Vorbis", "Export these sounds as OGG files", "Turn these audio files into OGG"]),
    ("audit", ["Which textures are too big for Roblox?", "Check these textures for Roblox", "Which images in this folder are over 4K?", "Show me the textures larger than 4096"]),
    ("names", ["Rename them like the others", "Name these models like the other ones", "Match the other file names in this folder", "Rename the selected files to match the rest"]),
    ("zip", ["Compress this folder", "Zip up this folder", "Put this folder in a zip file", "Make a zip of this folder"]),
    ("thumb", ["Make a thumbnail from this screenshot with the title Last Stand", "Turn this screenshot into a thumbnail called Last Stand", "Make me a thumbnail that says Last Stand", "Create a thumbnail titled Last Stand"]),
    ("uses", ["Where is this sound used?", "Find references to this sound", "What uses this audio file?", "Which files use this sound?"]),
]


# Unscripted variants, kept here as regressions after the blind run.
OTHER = [
    "Hey, can you resize all the selected textures to 1024 by 1024?",
    "Could you remove the plain background from this image for me?",
    "Please combine the selected frames into one sprite sheet.",
    "Trim the silence off this sound and make it loop, would you?",
    "Convert these selected sounds over to OGG format.",
    "Find any textures in this folder that are too big for Roblox.",
    "Rename the selected models so they match the naming of the other models here.",
    "Zip up this whole folder for me, please.",
    "Make a thumbnail out of this screenshot and put the title Last Stand on it.",
    "Where is this selected sound actually used in the project?",
]


class Host(host.Host):
    def __init__(self):
        self.me = SimpleNamespace(past=undo.Past(), report="")
        self.addons, self.cards, self.failed, self.yes, self.during = {}, [], {}, True, None
        self.addons["chores"] = chores.Chores(self)
        self.log = lambda *a, **kw: None

    terppilot = property(lambda self: self.me)
    order = said = property(lambda self: self.words)

    def approve(self, what, item="", **kwargs):
        self.cards.append((what, item, kwargs.get("many")))
        if self.during:
            self.during()
        return self.yes

    def ask(self, text, window=None):
        self.words = speech.order(text)
        window = window or win
        step = self.quick(text, window)
        assert step, f"no direct chore: {text}"
        return door.step(self, self.owner(step["do"]), step, window, lambda: False)


win = SimpleNamespace(app="explorer.exe", title="Art", at=dict(window_id=23))


def folder(d, action):
    def sprite(n):
        p = d / f"walk_{n}.png"
        im = Image.new("RGB", (48, 32), "white")
        draw = ImageDraw.Draw(im)
        draw.rectangle((10, 8, 38, 24), (n, 70, 150))
        draw.rectangle((21, 12, 25, 16), "white")
        im.save(p)
        return p

    def sound(n):
        p = d / f"rain{n}.wav"
        x = np.linspace(0, 1, 24000, endpoint=False)
        samples = np.stack([np.sin(2*np.pi*f*x)*10000 for f in (322.5, 413.25)], axis=1)
        with wave.open(str(p), "wb") as out:
            out.setparams((2, 2, 24000, 0, "NONE", ""))
            out.writeframes(np.pad(samples, ((4800, 7200), (0, 0))).astype("<i2").tobytes())
        return p

    if action == "zip":
        (d / "models").mkdir()
        (d / "models" / "box.obj").write_text("v 1 2 3\n" * 300)
        (d / "idle.anim").write_text("anim Idle\n")
        return []
    if action == "names":
        for i, name in enumerate(("Rock_009", "Rock_010", "import2", "import1")):
            (d / (name + ".obj")).write_text(f"v {i} 0 0\n")
        return [d / "import2.obj", d / "import1.obj"]
    if action == "audit":
        for n in (1024, 4096, 4097):
            Image.new("RGB", (8, n)).save(d / f"map{n}.png")
        return []
    if action == "uses":
        (d / "scenes").mkdir()
        (d / "scenes" / "world.tscn").write_text('[ext_resource path="res://rain1.wav"]')
        (d / "unused.gd").write_text('load("res://train1.wav")')
        return [sound(1)]
    if action in ("loop", "ogg"):
        return [sound(1)] if action == "loop" else [sound(1), sound(2)]
    return [sprite(n) for n in ([10, 2, 1, 3] if action in ("sheet", "size") else [1])]


def snapshot(d):
    return {p: hashlib.sha256(p.read_bytes()).digest() for p in d.rglob("*") if p.is_file()}


def check(action, selected, files, reply):
    if action in ("uses", "audit"):
        assert not files and (("world.tscn" in reply and "unused.gd" not in reply) if action == "uses" else ("map4097.png" in reply and "map4096.png" not in reply)), reply
    elif action == "zip":
        assert len(files) == 1
        with zipfile.ZipFile(files[0]) as z:
            assert not z.testzip() and set(z.namelist()) == {"Art/idle.anim", "Art/models/box.obj"}
            for name in z.namelist():
                assert z.read(name) == (files[0].parent / name).read_bytes()
    elif action == "names":
        assert [p.name for p in files] == ["Rock_011.obj", "Rock_012.obj"]
        assert [p.read_bytes() for p in files] == [p.read_bytes() for p in reversed(selected)]
    elif action in ("loop", "ogg"):
        assert len(files) == len(selected)
        for p in files:
            if action == "ogg":
                assert p.read_bytes().startswith(b"OggS") and b"vorbis" in p.read_bytes()[:100]
            decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "s16le", "-"], cwd=p.parent, timeout=10, check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            samples = np.frombuffer(decoded.stdout, "<i2").astype(float).reshape(-1, 2)
            rms = np.mean(samples**2, axis=0)**.5
            assert np.all((rms > 5100) & (rms < 7600)), rms
            print(p.name, len(samples), "frames, stereo RMS", rms.round().astype(int), "seam delta", np.max(abs(samples[0] - samples[-1])))
            if action == "loop":
                assert 21000 < len(samples) <= 24000 and np.max(abs(samples[0] - samples[-1])) < 1300
                assert np.max(abs(samples[:50])) > 5000 and np.max(abs(samples[-50:])) > 5000
            else:
                assert abs(len(samples) - 36000) < 1024
    else:
        assert len(files) == (len(selected) if action == "size" else 1), files
        for p in files:
            with Image.open(p) as im:
                im.load()
                print(p.name, im.size, im.mode, "alpha", im.getchannel("A").getextrema() if "A" in im.getbands() else "opaque")
                if action == "size":
                    assert im.size == (1024, 1024) and im.getpixel((360, 500))[1:3] == (70, 150)
                if action == "cut":
                    alpha = im.getchannel("A")
                    assert alpha.getpixel((0, 0)) == 0 and alpha.getpixel((22, 13)) == alpha.getpixel((11, 10)) == 255
                if action == "sheet":
                    assert im.size == (96, 64) and [im.getpixel((x, y))[0] for y in (10, 42) for x in (11, 59)] == [1, 2, 3, 10]
                if action == "thumb":
                    assert im.size == (1920, 1080) and im.info.get("Title") == "Last Stand", im.info.get("Title")
                    tile = im.convert("RGB").resize((320, 180))
                    assert ImageChops.difference(tile.crop((0, 0, 320, 40)), Image.new("RGB", (320, 40), "white")).getbbox()
                    assert tile.crop((0, 0, 320, 40)).getextrema()[0][0] < 100


def trial(action, words):
    with tempfile.TemporaryDirectory() as base:
        d = Path(base) / "Art"
        d.mkdir()
        selected = folder(d, action)
        carry.shows = lambda *a, **kw: (str(d), list(map(str, selected)))
        h, before = Host(), snapshot(Path(base))
        reply = h.ask(words)
        after = snapshot(Path(base))
        assert before.items() <= after.items(), "original changed"
        files = sorted(after.keys() - before.keys())
        check(action, selected, files, reply)
        if not files:
            assert not h.cards and not h.me.past.done
            return
        if len(selected) > 1 or action == "zip":
            assert len(h.cards) == 1 and all(p.name in str(h.cards) for p in selected or before), h.cards
        assert len(h.me.past.done) == 1
        h.cards.clear()
        h.me.past.done[-1].back()
        assert len(h.cards) == 1 and before == snapshot(Path(base)), "undo missed a file"


def safeguards():
    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        selected = folder(d, "size")
        carry.shows = lambda *a, **kw: (str(d), list(map(str, selected)))
        h = Host()
        for text in ("Zip this folder and upload it", "Don't turn these into a sprite sheet", "How do I convert these to OGG?", "Resize these to 512 by 256"):
            assert not h.quick(text, win), text
        assert not h.quick("Turn these into a sprite sheet", SimpleNamespace(app="excel.exe"))
        assert h.quick("Compress these images", win)["act"] == "small"
        before = snapshot(d)
        for change in ("no", "stop", "selection", "missing"):
            h = Host()
            if change == "no":
                h.yes = False
            if change == "stop":
                h.during = h.addons["chores"].stop
            if change == "selection":
                h.during = selected.pop
            if change == "missing":
                selected.clear()
            try:
                h.ask("Turn the selected frames into a sprite sheet")
            except (pc.Trouble, pilot.No):
                pass
            else:
                raise AssertionError(change)
            assert before == snapshot(d) and not h.me.past.done and len(h.cards) == int(change != "missing"), change

        selected.extend([d / "walk_1.png", d / "walk_2.png"])
        h = Host()
        h.ask("Resize these textures to 512 square")
        results = sorted(snapshot(d).keys() - before.keys())
        results[0].write_bytes(b"my changes")
        h.yes = False
        try:
            h.me.past.done[-1].back()
        except PermissionError:
            pass
        assert results[1].is_file()
        h.yes = True
        h.me.past.done[-1].back()
        assert results[0].read_bytes() == b"my changes" and not results[1].exists() and before.items() <= snapshot(d).items()

    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        frames = [Image.new("RGB", (12, 8), c) for c in ("red", "blue", "green")]
        gif = d / "idle.gif"
        frames[0].save(gif, save_all=True, append_images=frames[1:])
        carry.shows = lambda *a, **kw: (str(d), [str(gif)])
        before = snapshot(d)
        Host().ask("Turn this animation into a sprite sheet")
        result, = snapshot(d).keys() - before.keys()
        with Image.open(result) as im:
            assert im.size == (24, 16)
            assert [im.getpixel(xy) for xy in ((0, 0), (12, 0), (0, 8), (12, 8))] == [(255, 0, 0, 255), (0, 0, 255, 255), (0, 128, 0, 255), (0, 0, 0, 0)]
        assert before.items() <= snapshot(d).items()
    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        photo = d / "portrait.png"
        im = Image.new("RGB", (96, 72), "steelblue")
        draw = ImageDraw.Draw(im)
        draw.rectangle((0, 36, 96, 72), fill="darkgreen")
        draw.ellipse((22, 10, 72, 64), fill="orange")
        im.save(photo)
        carry.shows = lambda *a, **kw: (str(d), [str(photo)])
        before = snapshot(d)
        Host().ask("Cut out the background")
        result, = snapshot(d).keys() - before.keys()
        with Image.open(result) as im:
            assert [im.getpixel(xy)[3] for xy in ((2, 2), (2, 65), (46, 32))] == [0, 0, 255]
        assert before.items() <= snapshot(d).items()

    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        selected = folder(d, "names")
        carry.shows = lambda *a, **kw: (str(d), list(map(str, selected)))
        h = Host()
        h.during = lambda: selected[0].write_text("new")
        try:
            h.ask("Rename them like the others")
        except pc.Trouble as e:
            assert "changed" in str(e)
        else:
            raise AssertionError("used a stale approval")
        assert not (d / "Rock_011.obj").exists()
        h.words = ""
        try:
            h.addons["chores"].serve(dict(do="chore", act="assets", file=str(selected[0])), win)
        except pc.Trouble:
            pass
        else:
            raise AssertionError("a step without the user's words picked files")
    print("ok scope, refusal, stop, changed or empty selection, guarded undo, animated source")


def properties():
    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        pic = d / "Hero idle.png"
        im = Image.new("RGBA", (8, 6), (1, 2, 3, 0))
        im.paste((200, 80, 0, 255), (2, 1, 6, 5))
        im.save(pic)
        song = folder(d, "loop")[0]
        selected = [pic]
        carry.shows = lambda *a, **kw: (str(d), list(map(str, selected)))
        h, before = Host(), snapshot(d)
        assert "8 by 6" in h.ask("How big is this sprite?")
        assert "8 by 6" in h.ask("Selected picture dimensions")
        assert "transparent" in h.ask("Is the background transparent?")
        colors = h.ask("Which colours does it use?")
        assert "#C85000" in colors and "#010203" not in colors
        assert "1.5 seconds" in h.ask("How long is rain1.wav?")
        viewer = SimpleNamespace(app="mspaint.exe", title=f"{pic} - Paint")
        assert "8 by 6" in h.ask("What are its dimensions?", viewer)
        assert "8 by 6" in h.ask("What are the dimensions of the sprite image I have open?", viewer)
        assert "#C85000" in h.ask("What palette is this sprite using?", viewer)
        assert "8 by 6" in h.ask('What size is "Hero idle.png"?')
        assert "1.5 seconds" in h.ask(f'How long is "{song}"?', viewer)
        player = SimpleNamespace(app="vlc.exe", title=f"{song} - VLC media player")
        assert "stereo" in h.ask("What channels does the open sound file use?", player)
        assert not h.quick("Make the open sound file louder", viewer)
        assert not h.quick("Open sprite sheet from these eight", win)
        indexed = Host()
        catalog = system.Files({})
        indexed.addons["system"] = SimpleNamespace(files=catalog, DO=set())
        catalog.dirs[str(d)] = [(pic.name, "png", 0, 0, 0), (song.name, "wav", 0, 0, 0)]
        paint = SimpleNamespace(app="mspaint.exe", title=f"{pic.name} - Paint")
        assert "8 by 6" in indexed.ask("How big is this picture?", paint)
        assert "1.5 seconds" in indexed.ask("What's the duration of rain1 dot wav?", paint)
        catalog.dirs[str(d / "other")] = catalog.dirs[str(d)]
        try:
            indexed.ask("Crop to the content", paint)
        except pc.Trouble as e:
            assert "location" in str(e)
        else:
            raise AssertionError("guessed between two files with the same name")
        assert not h.cards and not h.me.past.done and snapshot(d) == before
        h.ask("Crop to the content")
        h.ask("Make it 512 by 512")
        copies = snapshot(d).keys() - before.keys()
        assert len(copies) == 2
        for p in copies:
            with Image.open(p) as saved:
                assert saved.size in [(4, 4), (512, 512)]
                assert saved.getcolors() and all(pixel in [(200, 80, 0, 255), (1, 2, 3, 0)] for _, pixel in saved.getcolors())
                assert saved.getbbox() == ((0, 0, 4, 4) if saved.width == 4 else (128, 85, 384, 427))
        selected[:] = [song]
        assert "stereo" in h.ask("Is it stereo?")
        assert "stereo" in h.ask("Channel count for this sound?")
        assert "no full-scale" in h.ask("Does it clip?").lower()
        for text in ("Cut the silence at the start", "Make it louder"):
            was = snapshot(d)
            h.ask(text)
            result, = snapshot(d).keys() - was.keys()
            with wave.open(str(result)) as f:
                data = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2)
                assert f.getframerate() == 24000 and np.all(data[-7200:] == 0)
                if "louder" in text:
                    assert len(data) == 36000 and 10000 < data.max() < 32767
                else:
                    assert 31199 <= len(data) <= 31200 and data.max() == 10000
        assert before.items() <= snapshot(d).items()
        selected[:] = [pic]
        for text in ("Make it louder", "How do I crop this sprite to the content?", "Is it stereo in my headphones?",
                     "Resize this and send it to Sam", "How big is this folder?", "Don't crop this", "Crop to the content and overwrite it"):
            assert not h.quick(text, win), text
        web = SimpleNamespace(app="chrome.exe", title="Hero idle.png - Google Chrome")
        assert not h.quick("How big is this sprite?", web)
        print("ok file facts, exact name, content crop, pixel edges, leading silence and gain")


def checked_files():
    with tempfile.TemporaryDirectory() as base:
        d = Path(base)
        pics = []
        for i in range(8):
            p = d / f"frame_{i}.png"
            Image.new("RGB", (5, 4), (i, 2, 3)).save(p)
            pics.append(p)
        Image.new("RGB", (1, 1)).save(d / "leave.jpg")
        selected = pics.copy()
        carry.shows = lambda *a, **kw: (str(d), list(map(str, selected)))
        h, before = Host(), snapshot(d)
        h.ask("Sprite sheet from these 8")
        sheet, = snapshot(d).keys() - before.keys()
        with Image.open(sheet) as im:
            assert im.size == (15, 12) and [im.getpixel((i % 3 * 5, i // 3 * 4))[0] for i in range(8)] == list(range(8))
        assert len(h.cards) == 1 and len(h.cards[0][2]) == 8
        selected.pop()
        was = snapshot(d)
        try:
            h.ask("Sprite sheet from these eight")
        except pc.Trouble as e:
            assert "7" in str(e)
        else:
            raise AssertionError("made a sheet from fewer files than asked")
        assert snapshot(d) == was
        selected.clear()
        h = Host()
        h.ask("Resize all PNGs in this folder to 32 by 32")
        assert len(h.cards) == 1 and len(h.cards[0][2]) == 9 and "leave.jpg" not in str(h.cards)
        for p in snapshot(d).keys() - was.keys():
            with Image.open(p) as im:
                assert im.size == (32, 32)
        assert was.items() <= snapshot(d).items()
        h = Host()
        added = d / "late.png"
        h.during = lambda: Image.new("RGB", (3, 3)).save(added)
        before = snapshot(d)
        try:
            h.ask("Resize all PNGs in this folder to 48 by 48")
        except pc.Trouble as e:
            assert "changed" in str(e)
        else:
            raise AssertionError("used an obsolete folder list")
        assert snapshot(d).keys() - before.keys() == {added} and not h.me.past.done
        for name, text in (("empty.png", "Which colors?"), ("broken.wav", "Is it stereo?"), ("bad.jpg", "Crop to the content")):
            bad = d / name
            bad.write_bytes(b"broken file")
            selected[:] = [bad]
            was, h = snapshot(d), Host()
            try:
                h.ask(text)
            except pc.Trouble:
                pass
            else:
                raise AssertionError("claimed to read a damaged file")
            assert snapshot(d) == was and not h.me.past.done
        for width in range(1, 5):
            path = d / f"rail{width}.wav"
            with wave.open(str(path), "wb") as out:
                out.setparams((1, width, 8000, 0, "NONE", ""))
                out.writeframes((2 ** (width * 8 - 1) - 1 if width > 1 else 255).to_bytes(width, "little") * 100)
            selected[:] = [path]
            assert "possible clipping" in h.ask("Does this sound clip?")
        print("ok counted sheet, single folder review, unreadable files and full scale at four bit depths")


def export_sets():
    """The planner names the result, never an input or a path. Check the files, not the reply."""
    with tempfile.TemporaryDirectory() as base:
        root = Path(base)
        selected = folder(root, "sheet")
        carry.shows = lambda *a, **kw: (str(root), list(map(str, selected)))
        h = Host()

        def make(order, job, **args):
            h.words = order
            step = dict(do="chore", act="set", job=job, **args)
            return door.step(h, h.owner("chore"), step, win, lambda: False)

        def sprites():
            return make("Strip the white background from these four frames, make a two-column sprite sheet Walk in a new Art folder",
                        "sheet", folder="Art", prefix="Walk", columns=2, count=4, cut=True)

        original = snapshot(root)
        sprites()
        assert len(h.cards) == 1 and all(p.name in str(h.cards) for p in selected)
        assert original.items() <= snapshot(root).items()
        with Image.open(root / "Art" / "Walk.png") as im:
            assert im.size == (96, 64) and im.getpixel((1, 2))[3] == 0
            assert [im.getpixel((x, y)) for y in (10, 42) for x in (11, 59)] == [(n, 70, 150, 255) for n in (1, 2, 3, 10)]
            assert im.getpixel((22, 13)) == (255, 255, 255, 255)
        selected[:] = [root / "walk_1.png"]
        # A virus scanner has a new folder open for a moment: the set is finished all the same.
        rename, tries = Path.rename, []
        def held(path, to):
            tries.append(path)
            if len(tries) < 4:
                raise PermissionError(13, "Access is denied", str(path))
            return rename(path, to)
        Path.rename = held
        try:
            make("Export walk drawing to square 48 pixel icons in Held", "icons", folder="Held", sizes=[48])
        finally:
            Path.rename = rename
        assert len(tries) == 4 and list((root / "Held").iterdir()) and not list(root.glob(".terp-set-*"))
        order = "Make PNG icons at 32, 64 and 128 from the selected drawing, remove the white background, prefix key_, new folder Icons"
        icons = dict(folder="Icons", prefix="key_", sizes=[32, 64, 128], cut=True)
        was = snapshot(root)
        for change in ("no", "stop", "selection", "number", "path", "other", "source"):
            h = Host()
            args = icons.copy()
            if change == "no":
                h.yes = False
            elif change == "stop":
                h.during = h.addons["chores"].stop
            elif change == "selection":
                h.during = lambda: selected.append(root / "walk_2.png")
            elif change == "number":
                args["sizes"] = [32, 64, 512]
            elif change == "path":
                args["folder"] = "../Icons"
            elif change == "other":
                args["folder"] = "Other"
            else:
                args["file"] = "walk_2.png"
            try:
                make(order, "icons", **args)
            except (pc.Trouble, pilot.No, pilot.Unsure):
                pass
            else:
                raise AssertionError(change)
            selected[:] = selected[:1]
            assert snapshot(root) == was and not (root / "Icons").exists() and not h.me.past.done
        h = Host()
        make(order, "icons", **icons)
        for n in icons["sizes"]:
            with Image.open(root / "Icons" / f"key_{n}.png") as im:
                assert im.size == (n, n) and im.getpixel((0, 0))[3] == 0 and im.getpixel((n//2, n//2))[3] == 255
        try:
            make(order, "icons", **icons)
        except pc.Trouble:
            pass
        else:
            raise AssertionError("used an existing folder")
        make("Three channel thumbnails 160x90, 80x45, 32x18, prefix take, in Small", "thumbs", folder="Small",
             prefix="take", sizes=[[160, 90], [80, 45], [32, 18]])
        for size in ((160, 90), (80, 45), (32, 18)):
            with Image.open(root / "Small" / f"take_{size[0]}x{size[1]}.png") as im:
                assert im.size == size and im.getpixel((size[0]//3, size[1]//2))[:3] == (1, 70, 150)
        # Saved drawings: the merged PNG is the visible canvas. Never read a layer or thumbnail as the artwork.
        import zipfile
        for suffix in ("kra", "ora"):
            project = root / f"Badge.{suffix}"
            selected[:] = [project]
            with zipfile.ZipFile(project, "w") as pack:
                pack.write(root / "walk_2.png", "Thumbnails/thumbnail.png")
            try:
                make(order, "icons", prefix="key_", sizes=[32])
            except (pc.Trouble, pilot.Unsure):
                assert not (root / "Exports").exists()
            else:
                raise AssertionError("used a preview instead of the canvas")
            with zipfile.ZipFile(project, "a") as pack:
                pack.write(root / "walk_1.png", "mergedimage.png")
            before = project.read_bytes()
            make(f"Export {suffix} drawing to square 48 pixel icons in Set{suffix}", "icons", folder=f"Set{suffix}", sizes=[48])
            with Image.open(root / f"Set{suffix}" / "Icon_48.png") as art:
                assert art.getpixel((11, 18)) == (1, 70, 150, 255)
            assert project.read_bytes() == before
        # Five different takes, including above-threshold negative samples and short pauses inside a line.
        wav = root / "Voice.wav"
        selected[:] = [wav]
        data = np.zeros((40000, 2), dtype="<i2")
        for i in range(5):
            data[8000*i+800:8000*i+4800] = [-1000*(i+1), 1000]
            data[8000*i+1600:8000*i+1800] = 0
        with wave.open(str(wav), "wb") as out:
            out.setparams((2, 2, 8000, 0, "NONE", ""))
            out.writeframes(data)
        before = snapshot(root)
        for count in (4, 5):
            try:
                make(f"Trim silence and normalize the selected voice WAV; split on pauses into {count} clips, prefix cue, in VO",
                     "clips", count=count, prefix="cue", folder="VO")
            except pc.Trouble:
                if count != 4:
                    raise
                assert snapshot(root) == before and not (root / "VO").exists()
            else:
                assert count == 5
        for n in range(1, 6):
            with wave.open(str(root / "VO" / f"cue_{n:02}.wav")) as saved:
                assert saved.getframerate() == 8000 and saved.getnchannels() == 2 and saved.getnframes() == 4000
                pcm = np.frombuffer(saved.readframes(4000), "<i2").reshape(-1, 2)
                assert -32767 < pcm[0, 0] < -28000 and abs(int(pcm[0, 0]) + int(pcm[0, 1])*n) <= 3
                assert not pcm[800:1000].any() and pcm[-1].any()
        selected.extend([root / "walk_2.png", root / "walk_1.png"])
        make("Copy and sort these exports by type into Pack, numbered with prefix kit", "sort", folder="Pack", prefix="kit")
        for sub, name, source in [("audio", "kit_01.wav", wav), ("images", "kit_01.png", selected[2]), ("images", "kit_02.png", selected[1])]:
            assert (root / "Pack" / sub / name).read_bytes() == source.read_bytes()
        assert before.items() <= snapshot(root).items()
        print("ok export sets: contents and order, corrected sizes, denial, stop, changed selection, collision, no invented path, pause count")


if __name__ == "__main__":
    properties()
    checked_files()
    export_sets()
    system.bin_takes = lambda paths: None
    system.recycle = lambda *paths: [Path(p).unlink() for p in paths]
    failed = []
    checks = [(act, words) for act, phrases in CASES for words in phrases]
    checks.extend(zip((act for act, _ in CASES), OTHER, strict=True))
    for action, words in checks:
        if action in ("loop", "ogg") and not shutil.which("ffmpeg"):
            print("SKIP needs ffmpeg:", words)
            continue
        try:
            trial(action, words)
        except Exception as e:
            failed.append(words)
            print("FAIL", words, type(e).__name__, e, flush=True)
        else:
            print("ok", words, flush=True)
    safeguards()
    assert not failed, len(failed)
