"""The start cut off a recording: when only the first pictures are made again, when all of it is, and that nothing wrong gets through.

    python lab/cutstart_test.py          with a pretend ffmpeg that knows what it was told; then, where there is a real one, small clips as well
"""
import json, os, re, shutil, subprocess, sys, tempfile, types
from pathlib import Path
from unittest import mock
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import media
HOME, bad = Path(tempfile.mkdtemp(prefix="cut-start-")), []
def check(name, ok, seen=""): print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:700], flush=True); ok or bad.append(name)
HEX = bytes.fromhex
SPS, PPS = HEX("67640020 acd94050 05bb0110 00000300 10000007 80f18319 60"), HEX("68ef8fcb")            # x264's: 1280x720, four pictures at hand
OWN, ITS = HEX("67640020 4b365014 016ec044 00000300 04000003 01e03c60 c658"), HEX("684af8fc")          # the same under the number 1
box = lambda s, p, top=b"\1\x64\0\x20\xff": top + bytes([0xE0 | len(s)]) + b"".join(len(x).to_bytes(2, "big") + x for x in s) + bytes([len(p)]) + b"".join(len(x).to_bytes(2, "big") + x for x in p) + b"\xfd\xf8\xf8\0"
def atom(name, inside, before=b""): return (8 + len(before) + len(inside)).to_bytes(4, "big") + name + before + inside
def piece(avcc):
    """An mp4 as ffmpeg leaves it, with the index at the end."""
    for name in (b"avcC", b"avc1", b"stsd", b"stbl", b"minf", b"mdia", b"trak", b"moov"): avcc = atom(name, avcc, bytes(78 if name == b"avc1" else 8 if name == b"stsd" else 0)) + (atom(b"stts", b"after") if name == b"stsd" else b"")
    return atom(b"mdat", b"pictures, and the word avcC") + avcc


SCALE, STEP, N, GOP = 15360, 256, 900, 60
def reading(delay):
    """In which order the pictures are read: a key frame every second, and in between pictures that look ahead."""
    order = list(range(N))
    if delay:
        for g in range(0, N, GOP):
            for k in range(g + 1, g + GOP - 1, 2): order[k:k + 2] = k + 1, k
    return order


class Pretend:
    """A job, and an ffmpeg that does what the list and the line say. `spoil` changes what came out."""
    def __init__(s, spoil=None, fail=None, stop=None, **o):
        s.spoil, s.fail, s.stop, s.ran, s.asked, s.halted, s.after, s.lead, s.files = spoil, fail, stop, [], [], False, None, "", []
        s.delay = o.get("delay", 1); s.v = dict(codec_type="video", index=0, codec_name="h264", codec_tag_string="avc1", profile="High", level=32, width=1280, height=720, pix_fmt="yuv420p", field_order="progressive", color_space="bt709", r_frame_rate="60/1", time_base=f"1/{SCALE}")
        s.a = dict(codec_type="audio", index=1, codec_name="aac", profile="LC", time_base="1/48000", sample_rate="48000", channels=2)
        s.form = dict(format_name="mov,mp4,m4a,3gp,3g2,mj2", start_time="0.000000", tags=dict(major_brand="isom")); s.avcc, s.more = box([SPS], [PPS]), []
        s.pictures = [[p * STEP, (n - s.delay) * STEP, 0, 100 * n, "K__" if n % GOP == 0 else "___"] for n, p in enumerate(reading(s.delay))]
        s.sound = [[1024 * k, 1024 * k, 200 + k % 37, 0, "K__"] for k in range(-1, 703)]; s.sound[0][4] = "KD_,Skip Samples"; s.inside = {n: [b"\x41" + bytes(20 + n % 47)] if n % GOP else [b"\x65" + bytes(20)] for n in range(N)}
        for k in o.get("change", lambda s: None),: k(s)
        s.path = HOME / "his 'last' recording ü.mp4"
        with open(s.path, "wb") as f:
            for n, units in s.inside.items(): f.seek(100 * n); s.pictures[n][2] = f.write(b"".join(len(u).to_bytes(4, "big") + u for u in units))
            for n, size in o.get("hole", {}).items(): f.seek(100 * n); f.write(size.to_bytes(4, "big") + b"\x41")
        s.was = s.path.read_bytes()
    def check(s):
        if s.halted: raise RuntimeError("stopped")
    def note(s, *a): pass
    def at(s, what):
        s.ran.append(what); s.check()
        if s.stop == what: s.halted = True; s.check()
        if s.fail == what: raise RuntimeError(f"ffmpeg: {what}")
    def ffmpeg(s, args, seconds, step, folder=None):
        arg = lambda name: args[args.index(name) + 1]; out = Path(args[-1]); s.asked.append(args)
        if "-/filter_complex" in args: s.at("today"); out.write_bytes(b"today"); return
        if "concat" not in args:
            s.at(out.stem); x = round(float(arg("-ss")) * 60 + .25); s.encoded[out.name] = [x + k for k in range(int(arg("-frames:v")))]; out.write_bytes(piece(box([OWN], [ITS]))); return
        s.at("joined"); text = (folder / "list.txt").read_text("utf-8"); s.text = text; parts, shown, base = re.split(r"(?m)^file ", text)[1:], [], 0
        for p in parts:
            get = lambda name, other: float(m[1]) if (m := re.search(name + r" (\S+)", p)) else other
            if p.startswith(("start", "end")): rows = [[(n - s.encoded[p.split()[0]][0]) * STEP, (k - s.delay) * STEP, 5, 0, ("own", n)] for k, n in enumerate(s.encoded[p.split()[0]])]
            else:
                lo, hi = get("inpoint", 0) * SCALE, get("outpoint", 1e9) * SCALE; first = next(k for k, r in enumerate(s.pictures) if r[0] >= lo - 1 and "K" in r[4])
                rows = [[r[0] - lo, r[1] - lo, r[2], 0, ("his", round(r[0] / STEP))] for r in s.pictures[first:] if r[1] < hi]
            shown += [[round(r[0] + base), round(r[1] + base), *r[2:]] for r in rows]; base += get("duration", 0) * SCALE
        a, t = float(arg("-ss")) * 48000, float(arg("-t")) * 48000; late = "-copypriorss" not in args
        s.out = dict(v=dict(s.v), a=dict(s.a), pictures=shown, sound=[[round(r[0] - a), round(r[1] - a), *r[2:]] for r in s.sound if r[0] - a < t and (late or r[0] >= a - 1e-6)]); out.write_bytes(b"short")
        if s.spoil: s.spoil(s.out)
    def read(s, line):
        mine = str(line[-1]) == str(s.path)
        if line[0] == "ffmpeg":
            src = Path(line[line.index("-i") + 1]); at = round(float(line[line.index("-ss") + 1]) * 60 + .25) if "-ss" in line else 0; n = int(line[line.index("-frames:v") + 1]) if "-frames:v" in line else 10 ** 6; s.ran.append("looked")
            ids = [("his", k) for k in range(N)] if src == s.path else [("own", k) for k in s.encoded[src.name]] if src.name in s.encoded else [r[4] for r in sorted(s.out["pictures"])]
            return "#format\n" + "".join(f"0,{k},{k},1,9,{x[0]}{x[1]}\n" for k, x in enumerate(ids[at:at + n]))
        if "-show_data" in line:
            dump = "\n" + "".join(f"{k:08x}: {' '.join(s.avcc[k:k + 16][x:x + 2].hex() for x in range(0, 16, 2)):39}  ................\n" for k in range(0, len(s.avcc), 16))
            return json.dumps(dict(format=s.form, streams=[dict(s.v, extradata=dump), s.a, *s.more] if mine else [s.out["v"], s.out["a"]]))
        rows = {0: s.pictures, 1: s.sound} if mine else {0: [[*r[:4], "___"] for r in s.out["pictures"]], 1: s.out["sound"]}
        return "".join(f"{n},{','.join(map(str, r))}\n" for n, x in rows.items() for r in x)


def make(e=None, **o):
    """One request, the whole way through make(): the job, and what he hears."""
    job = Pretend(**o); job.encoded = {}; log = []; tmp = Path(tempfile.mkdtemp(dir=HOME)); m = media.Media(types.SimpleNamespace(data=tmp, log=lambda k, **d: log.append(d.get("text", ""))), tmp)
    i = dict(path=str(job.path), seconds=N / 60, size=9, video=True, sound="aac", w=1280, h=720, fps="60/1", rate=60.0, even=o.get("even", True), same=[]); e = e or dict(first=1.5); job.known = o.get("known")
    with mock.patch.object(media, "probe", lambda p: dict(i, seconds=sum(b - a for a, b in m.plan(e, i)[0]) / m.plan(e, i)[2])):
        try: job.said, job.made = m.make(job, e, i, *m.plan(e, i), job.path, tmp, job.known)
        except Exception as x: job.said, job.made = x, []
    job.log = log; job.left = [p.name for p in HOME.iterdir() if p.name.startswith("~")]; job.kind = job.made and job.made[0].read_bytes()
    for p in job.made: p.unlink()
    return job


def ways():
    j = make(); line = j.asked[0]
    check("fifteen seconds, the first one and a half go: only the pictures to the next key frame are made again", j.ran[:2] == ["start", "joined"] and "today" not in j.ran and j.kind == b"short" and j.encoded == {"start.mp4": list(range(90, 120))}, (j.ran, j.encoded, j.log, j.said))
    check("he hears what he always hears", j.said == "Your video is ready: 14 seconds.", j.said)
    check("the new pictures are like the recording's", [line[line.index(x) + 1] for x in ("-profile:v", "-level", "-refs", "-r", "-video_track_timescale")] == ["high", "3.2", "4", "60/1", "15360"] and "sps-id=1:bframes=2:b-pyramid=none" in line, line)
    check("a name with odd letters", "file '" + str(j.path).replace("\\", "/").replace("'", "'\\''") + "'\n" in j.text, j.text)
    for name, e, encoded in (("just before a key frame: x264 gets the pictures up to the one after it", dict(first="1.984"), {"start.mp4": list(range(120, 180))}), ("on it", dict(first=2), {"start.mp4": list(range(120, 180))}), ("just after it", dict(first="2.01"), {"start.mp4": list(range(121, 180))}),
                             ("three before it", dict(first="1.95"), {"start.mp4": list(range(117, 120))}), ("two before it", dict(first="1.96"), {"start.mp4": list(range(118, 180))}),
                             ("the end too, where no picture looks past it", dict(first=1.5, last="1.45"), {"start.mp4": list(range(90, 120))}), ("the end too, where one does", dict(first=1.5, last="1.4666"), {"start.mp4": list(range(90, 120)), "end.mp4": list(range(780, 812))}),
                             ("the end just after a key frame", dict(first=1.5, last=".9666"), {"start.mp4": list(range(90, 120)), "end.mp4": list(range(780, 842))})):
        j = make(e); check(name, "today" not in j.ran and j.encoded == encoded, (j.ran, {k: (v[:1], len(v)) for k, v in j.encoded.items()}, j.log))
    j = make(delay=0); check("no pictures that look ahead", "today" not in j.ran and "sps-id=1:bframes=0" in j.asked[0], (j.ran, j.log))
    def twice(s): s.pictures = [[p[0], p[1] - STEP, *p[2:]] for p in s.pictures]; s.delay = 2
    j = make(change=twice); check("two pictures of delay", "today" not in j.ran and "sps-id=1:bframes=3:b-pyramid=normal" in j.asked[0], (j.ran, j.log))
    j = make(change=lambda s: setattr(s, "avcc", box([SPS, OWN], [PPS, ITS]))); check("a recording that was cut like this before: a third number", "today" not in j.ran and "sps-id=2:bframes=2:b-pyramid=none" in j.asked[0], (j.ran, j.log))
    j = make(change=lambda s: s.inside.update({n: [SPS, PPS, b"\x65" + bytes(20)] for n in range(0, N, GOP)})); check("its settings said again at every key frame", "today" not in j.ran, (j.ran, j.log))
    for name, says, short in (("plain AAC", "1190 56e5 00", True), ("plain AAC, said briefly", "1190", True), ("HE-AAC", "2b11 8800", False), ("HE-AAC behind a plain one", "1310 56e5 98", False), ("nothing", "", False)):
        j = make(change=lambda s: (s.a.pop("profile"), s.a.update(extradata=f"\n00000000: {says:39}  ................\n"))); check(f"a quiet track, of which ffprobe does not know the kind, and its settings say {name}: {'short' if short else 'as ever'}", ("today" not in j.ran) == short and not j.log, (j.ran, j.log))
    def shaky(s): s.pictures = [[p[0] + p[0] // STEP % 3 - 1 if p[0] else 0, *p[1:]] for p in s.pictures]
    j = make(change=shaky); check("times rounded to a millisecond are even enough", "today" not in j.ran, (j.ran, j.log))
    j = make(dict(first=1.5, cut="0:04-0:05")); check("a piece out of the middle as well: as ever", j.ran == ["today"], j.ran)
    for e in (dict(first=1.5, vertical=False, speed=2), dict(first=1.5, small=True)): j = make(e); check(f"{e}: as ever", j.ran == ["today"], (j.ran, j.said))
    j = make(known=dict(hear=dict(keep=[(1.5, 15)]))); check("a clip of the best parts: as ever", j.ran == ["today"], j.ran)


def not_these():
    """Each of these goes the way it always went, and nothing else is tried first."""
    v = lambda **k: lambda s: s.v.update(k); hevc = v(codec_name="hevc", codec_tag_string="hvc1", profile="Main")
    def mark(k, what):
        def f(s): s.pictures[k][4] = what
        return f
    def unit(n, *units): return lambda s: s.inside.update({n: list(units)})
    def late(s): s.pictures = [[p[0] + STEP * (p[0] > 300 * STEP), *p[1:]] for p in s.pictures]
    def slower(s): s.pictures = [[p[0] - 3 * (p[0] // STEP), *p[1:]] for p in s.pictures]
    def wait(s): s.pictures = [[p[0], p[1] - 2 * STEP, *p[2:]] for p in s.pictures]
    def rare(s): [s.pictures[n].__setitem__(4, "___") for n in range(60, 300, 60)]
    IDR = b"\x65" + bytes(20)
    for name, change in dict(hevc=hevc, av1=v(codec_name="av1", codec_tag_string="av01", profile="Main"), **{"parameter sets in the stream (avc3)": v(codec_tag_string="avc3"), "10 bit": v(pix_fmt="yuv420p10le", profile="High 10"), "4:4:4": v(pix_fmt="yuv444p", profile="High 4:4:4 Predictive"), "a profile x264 does not make": v(profile="Extended"),
                             "full range": v(pix_fmt="yuvj420p"), "half pictures": v(field_order="tt"), "nothing known about half pictures": v(field_order="unknown"), "HDR (PQ)": v(color_transfer="smpte2084"), "HDR (HLG)": v(color_transfer="arib-std-b67"), "turned, or in 3D": v(side_data_list=[dict(side_data_type="Display Matrix")]),
                             "two videos in it": lambda s: s.more.append(dict(s.v, index=2)), "the sound comes first in the file": v(index=1), "an MKV": lambda s: s.form.update(format_name="matroska,webm"), "a MOV": lambda s: s.form.update(tags=dict(major_brand="qt  ")), "an mp4 that does not say what it is": lambda s: s.form.pop("tags"),
                             "a clock that does not begin at zero": lambda s: s.form.update(start_time="0.500000"), "Opus": lambda s: s.a.update(codec_name="opus", profile=None), "HE-AAC": lambda s: s.a.update(profile="HE-AAC"),
                             "a picture missing": late, "a rate that is not quite what it says": slower, "pictures hidden by an edit list": mark(3, "_D_"), "damaged pictures": mark(300, "__C"), "other settings from the middle on": mark(300, "K__,New Extradata"),
                             "a key frame that is none": unit(120, b"\x41" + bytes(20)), "other settings at a later key frame": unit(300, HEX("67640028") + SPS[4:], PPS, IDR), "other settings where the end is made again": (unit(780, SPS, PPS + b"\1", IDR), dict(first=1.5, last="1.4666")), "other settings in the middle": unit(333, PPS + b"\1", b"\x41" + bytes(9)), "more pictures of delay than x264 makes": wait, "key frames too far apart": rare,
                             "lengths of another size": lambda s: setattr(s, "avcc", b"\1\x64\0\x20\xfd" + s.avcc[5:])}).items():
        change, e = change if isinstance(change, tuple) else (change, None); j = make(e, change=change); check(f"as ever: {name}", j.ran == ["today"] and j.kind == b"today" and not j.log, (j.ran, j.log, j.said))
    def begins(at): return lambda s: setattr(s, "pictures", [[p[0] + at * STEP, p[1] + at * STEP, *p[2:]] for p in s.pictures])
    for name, at, e in (("long after the cut", 300, dict(first=2, last=1)), ("one picture after it", 91, dict(first=1.5, last=1)), ("exactly at it", 90, dict(first=1.5, last=1)), ("long after it, and only the start goes", 300, dict(first=2))):
        j = make(e, change=begins(at)); check(f"as ever: the picture begins {name}", j.ran == ["today"] and not j.log, (j.ran, j.log, j.said))
    j = make(dict(first=13.5)); check("as ever: too little is left for it to be quicker", j.ran == ["today"] and not j.log, (j.ran, j.log))
    j = make(dict(first="14.1")); check("as ever: in the last piece, with no key frame after it", j.ran == ["today"] and not j.log, (j.ran, j.log))
    for n, what in ((0, "a hole in the recording"), (900, "a unit longer than its picture")): j = make(hole={400: n}); check(f"{what}: as ever", j.ran == ["today"] and len(j.log) == 1, (j.ran, j.log))
    j = make(delay=1, change=lambda s: setattr(s, "avcc", b"nonsense")); check("a file that cannot be understood: as ever, and it is in the log", j.ran == ["today"] and len(j.log) == 1, (j.ran, j.log))


def not_through():
    """What came out is wrong: it is thrown away, he gets what he always got, and hears nothing of it."""
    def sound(by): return lambda o: o.update(sound=[[r[0] + by, *r[1:]] for r in o["sound"]])
    def swap(o): p = o["pictures"]; p[29][4], p[30][4] = p[30][4], p[29][4]
    def size(o): o["pictures"][200][2] += 1
    def early(o): o["pictures"][31][1] -= 100
    def louder(o): o["sound"][50][2] += 1
    def uneven(o): o["pictures"][300][0] += 100
    def end(o): o["pictures"][-3][4] = ("his", 7)
    for name, spoil, e in (("a picture lost", lambda o: o["pictures"].pop(100), None), ("one too many", lambda o: o["pictures"].append([810 * STEP, 809 * STEP, 5, 0, ("his", 899)]), None), ("two swapped at the join", swap, None), ("a taken picture is not the same", size, None), ("shown at another time", uneven, None), ("read at another time", early, None),
                           ("the sound 3 ms late", sound(144), None), ("a bit of sound lost", lambda o: o["sound"].pop(0), None), ("the last bit of sound lost", lambda o: o["sound"].pop(), None), ("sound from before the cut still in it", lambda o: o["sound"].insert(0, [-900, -900, 210, 0, "KD_"]), None), ("another bit of sound", louder, None),
                           ("another profile", lambda o: o["v"].update(profile="Main"), None), ("another colour space", lambda o: o["v"].update(color_space="smpte170m"), None), ("another size", lambda o: o["v"].update(height=718), None), ("the pictures at the end are other ones", end, dict(first=1.5, last="1.4666"))):
        j = make(e, spoil=spoil); check(f"not given to him: {name}", j.ran[:2] == ["start", "end" if e else "joined"] and j.ran[-1] == "today" and j.kind == b"today" and len(j.log) == 1 and not j.left, (j.ran, j.log, j.left))
    for what in ("start", "end", "joined"):
        j = make(dict(first=1.5, last="1.4666"), fail=what); check(f"ffmpeg fails at {what}: as ever", j.ran[-2:] == [what, "today"] and j.kind == b"today" and len(j.log) == 1 and not j.left, (j.ran, j.log))
        j = make(dict(first=1.5, last="1.4666"), stop=what); check(f"he says stop at {what}: nothing more is done, nothing is left", j.ran[-1] == what and str(j.said) == "stopped" and not j.made and not j.left and not j.log and j.path.read_bytes() == j.was, (j.ran, j.said, j.log))


def boxes():
    f = HOME / "start.mp4"; f.write_bytes(piece(box([OWN], [ITS]))); was = f.read_bytes(); media.beside(f, box([SPS], [PPS])); now = f.read_bytes(); s = media.sets(box([SPS], [PPS]))
    check("what a parameter set says of itself", [media.numbers(x) for x in (SPS, PPS, OWN, ITS)] == [(0, 4), (0, 0), (1, 4), (1, 0)], [media.numbers(x) for x in (SPS, PPS, OWN, ITS)])
    check("both sets in the box, in the order of their numbers, and every length around it right", now == piece(box([SPS, OWN], [PPS, ITS])) and len(now) > len(was) and s == ([[SPS], [PPS]], b"\xfd\xf8\xf8\0"), now)


def real():
    """Small clips, a real ffmpeg, the real job but for the start of a process."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"): print("     no ffmpeg here, so nothing was really cut"); return
    room = HOME / "real"; room.mkdir(); log, lines = [], []
    def ff(*a): return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], capture_output=True, creationflags=media.NOWINDOW if os.name == "nt" else 0)
    def start(s, line, **more): s.check(); lines.append(list(map(str, line))); return subprocess.Popen(lines[-1], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, **more, **(dict(creationflags=media.NOWINDOW) if os.name == "nt" else {}))
    def pictures(f, *a): return [x.split(",")[-1] for x in ff(*a, "-i", f, "-map", "0:v", "-fps_mode", "passthrough", "-f", "framemd5", "-").stdout.decode().splitlines() if x[0] != "#"]
    def packets(f, kind): return [(float(t), int(n), int(p)) for t, n, p in (x.split(",")[:3] for x in subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "packet=pts_time,size,pos", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.split())]
    src = room / "it's ünusual.mp4"; r = ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=60:d=18,noise=alls=9:allf=t", "-f", "lavfi", "-i", "anoisesrc=d=18:r=48000:a=0.1", "-c:v", "libx264", "-preset", "veryfast", "-x264-params", "keyint=90:scenecut=0", "-c:a", "aac", src)
    if r.returncode: print("     this ffmpeg has no x264, so nothing was really cut"); return
    m = media.Media(types.SimpleNamespace(data=room, log=lambda k, **d: log.append(d)), room); job = types.SimpleNamespace(check=lambda: None, note=lambda *a: None, halted=False, after=None, lead="", files=[]); job.start = types.MethodType(start, job)
    for n in ("read", "ffmpeg"): setattr(job, n, types.MethodType(getattr(media.Job, n), job))
    was, all_ = src.read_bytes(), pictures(src)
    with mock.patch.object(media, "leftovers", lambda *a: None):
        for e, first, stop, again in ((dict(first=2), 120, 1080, 60), (dict(first=1.5), 90, 1080, 90), (dict(first=2, last=1.5), 120, 990, 60), (dict(first=2, last=1.4), 120, 996, 60)):
            log.clear(); lines.clear(); say, (f,) = m.edit(job, dict(e), [src]); got, data = pictures(f), f.read_bytes(); tail = max([int(x[x.index("-frames:v") + 1]) for x in lines if x[-1].endswith("end.mp4")], default=0)
            check(f"{e}: every picture there, in order, all but the new ones the same to the bit", len(got) == stop - first and got[again:len(got) - tail] == all_[first + again:stop - tail] and not log and "graph.txt" not in str(lines), (len(got), log))
            gone = [(p, n) for kind in ("v:0", "a:0") for t, n, p in packets(src, kind) if t + 1024 / 48000 < first / 60]
            check("  what was cut off is not in the file any more", len(gone) > 100 and not [p for p, n in gone if n > 60 and was[p + n - 40:p + n] in data])
            a, b = packets(src, "a:0"), packets(f, "a:0"); k = next(k for k, x in enumerate(a) if x[0] >= first / 60 - 1e-6); check("  the sound begins where it should", [x[1] for x in b] == [x[1] for x in a[k:k + len(b)]] and abs(b[0][0] - a[k][0] + first / 60) < .0011, (b[0], a[k])); f.unlink()
        log.clear(); f = src
        for k in range(3): f = m.edit(job, dict(first=1.5, name=f"again {k}"), [f])[1][0]
        got = pictures(f); check("cut three times, each time what came out the time before", len(got) == 1080 - 270 and got[90:] == all_[360:] and not log, (len(got), log)); check("  and it plays without a word", not ff("-i", f, "-f", "null", "-").stderr); [p.unlink() for p in room.glob("again*")]
        # The sound begins at 0 and the picture a second later. Before that there is no picture from which the cut could be measured, so all of it is made again
        late = room / "late.mp4"; r = ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=60:d=17,noise=alls=9:allf=t", "-f", "lavfi", "-i", "anoisesrc=d=18:r=48000:a=0.1", "-filter_complex", "[0:v]setpts=PTS+1/TB[v]", "-map", "[v]", "-map", "1:a", "-fps_mode", "passthrough", "-c:v", "libx264", "-preset", "veryfast", "-x264-params", "keyint=90:scenecut=0", "-c:a", "aac", late)
        check("a picture that begins late", not r.returncode and abs(min(packets(late, "v:0"))[0] - 1) < .001 and packets(late, "a:0")[0][0] < .001, r.stderr)
        for name, e, short in (("before it", dict(first=.5, last=2.5), False), ("exactly there", dict(first=1, last=2), False), ("after it", dict(first=2, last=2), True)):
            log.clear(); lines.clear(); say, (f,) = m.edit(job, dict(e), [late]); check(f"  the cut is {name}: {'only the first pictures' if short else 'all of it'} made again", ("graph.txt" not in str(lines)) == short and ("concat" in str(lines)) == short and not log, (lines[-1][:9], log))
            if short:
                a, b = packets(late, "a:0"), packets(f, "a:0"); k = next(k for k, x in enumerate(a) if x[0] >= e["first"] - 1e-6); check("  and the sound is the right piece, to its end", [x[1] for x in b] == [x[1] for x in a[k:k + len(b)]] and abs(a[k + len(b) - 1][0] - 16) < .03, (b[0], a[k]))
            f.unlink()
        late.unlink()
    check("the recording is as it was", src.read_bytes() == was and sorted(os.listdir(room)) == sorted({src.name, *(p.name for p in room.glob("media*"))}), os.listdir(room))


def fixit_dropping_helps():
    import fixit
    from types import SimpleNamespace as S
    val = [-1]
    card = dict(id="{w}", index=4, kind="wifi", state=2)
    p = S(drops=lambda: [1700000000], saving=lambda cid: val[0], cards=lambda: [card], put_saving=lambda *a: None)
    found = fixit.dropping(p, card)
    check("dropping() returns saving fix when PnPCapabilities is unset (-1)", len(found) == 1 and found[0].kind == "saving", found)
    check("dropping() helps() is false when saving() is still -1", not found[0].helps(), found[0].helps())
    val[0] = 0
    check("dropping() helps() is false when saving() is 0", not found[0].helps(), found[0].helps())
    val[0] = None
    check("dropping() helps() is false when saving() is None", not found[0].helps(), found[0].helps())
    val[0] = 24
    check("dropping() helps() is true when bit 8 is set (24)", bool(found[0].helps()), found[0].helps())


for f in (fixit_dropping_helps, boxes, ways, not_these, not_through, real): f()
shutil.rmtree(HOME, ignore_errors=True)
print(f"{len(bad)} failed" + (": " + "; ".join(bad) if bad else "")); sys.exit(bool(bad))
