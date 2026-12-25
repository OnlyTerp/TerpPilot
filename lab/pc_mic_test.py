"""Microphones and loudspeakers that are not like those of the PC this was made on: another one for calls, a Bluetooth headset that is there twice,
one that takes seconds to begin, an output that goes in the middle of a call.

    python lab/pc_mic_test.py          stand-ins only: no microphone is opened, nothing is played and no setting of this PC is changed
    python lab/pc_mic_test.py page     only what the bar does, which needs Node.js"""
from here import LAB, ROOT, SCRATCH
import json, os, re, shutil, subprocess, sys, types
from pathlib import Path
SRC = Path(__file__).resolve().parent.parent / "src"
SRC = SRC if SRC.is_dir() else SRC.parent
sys.path[:0] = [str(SRC)]; sys.stdout.reconfigure(encoding="utf-8")
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:900], flush=True)


def tried(do):
    try: return do()
    except Exception as e: return e


# ---- Windows' own list of devices ----------------------------------------------------------------
def devices():
    import comtypes, page, pc, system, undo
    from pycaw.utils import AudioUtilities

    class Mic:
        def __init__(s, id, muted=0): s.id, s.muted = id, muted
        def GetId(s): return s.id
        def Activate(s, *a): return s
        def QueryInterface(s, *a): return s
        def GetMute(s): return s.muted
        def SetMute(s, on, why): s.muted = int(on)
    def windows(*roles):
        """What Windows answers for its three roles: sound, media, calls."""
        def one(flow, role):
            if flow != 1 or roles[role] is None: raise comtypes.COMError(-2147023728, "Element not found", (None,) * 5)
            return roles[role]
        AudioUtilities.GetDeviceEnumerator = staticmethod(lambda: types.SimpleNamespace(GetDefaultAudioEndpoint=one))
        AudioUtilities.GetMicrophone = staticmethod(lambda: one(1, 1))
    kept = AudioUtilities.GetDeviceEnumerator, AudioUtilities.GetMicrophone, page.client
    page.client = lambda *a: None
    host, past = types.SimpleNamespace(addons={}), undo.Past(); host.terppilot = types.SimpleNamespace(past=past)
    me = types.SimpleNamespace(sound=system.Sound(), host=host)
    mic = lambda to=None: tried(lambda: system.System.do_mic(me, dict(to=to), None))
    back = lambda: tried(past.done.pop().back)
    try:
        cam, head = Mic("webcam"), Mic("headset"); windows(cam, cam, head)
        said = mic("mute"); check("the headset is the one for calls, the webcam's the usual one: mute means both", cam.muted and head.muted and "everywhere" in str(said), (cam.muted, head.muted, said))
        check("asked, it says muted", "is muted" in str(mic()), mic()); back(); check("taken back: both hear him again", not cam.muted and not head.muted, (cam.muted, head.muted))
        head.muted = 1; check("one of the two is open: it does not say muted", "is on" in str(mic()), mic()); mic("mute"); back(); check("taken back: the one that he had muted himself stays muted", not cam.muted and head.muted, (cam.muted, head.muted))
        cam.muted = 1; mic("unmute"); check("unmute opens both", not cam.muted and not head.muted, (cam.muted, head.muted))
        windows(cam, cam, cam); check("one for everything, as on most PCs", "everywhere" in str(mic("mute")) and cam.muted and mic("unmute") is None and not cam.muted, cam.muted)
        windows(None, None, None); e = mic("mute"); check("no microphone at all: he is told so", isinstance(e, pc.Trouble) and "no microphone" in str(e), e)

        # a Bluetooth headset on Windows 10: one for music, one that sounds like a telephone
        class Sound:
            def __init__(s, *names): s.names, s.now = names, {0: 0, 1: 10}
            def all(s, flow=0): return [(i, n, i == s.now[flow]) for i, n in enumerate(s.names, 10 * flow)]
            def use(s, id): s.now[id // 10] = id
        def out(to, *names, flow=0):
            me.sound = Sound(*names); e = tried(lambda: system.System.do_output(me, dict(to=to), None, flow)); return e or me.sound.names[me.sound.now[flow] % 10]
        TWICE = "Speakers (Realtek(R) Audio)", "Headset (WH-1000XM4 Hands-Free AG Audio)", "Headphones (WH-1000XM4 Stereo)"
        for to in ("headset", "WH-1000XM4", "headphones"): check(f"a Bluetooth headset that is there twice, {to!r}: the one for music", out(to, *TWICE) == TWICE[2], out(to, *TWICE))
        check("  the other one if he names it", out("hands-free", *TWICE) == TWICE[1], out("hands-free", *TWICE))
        check("  as a microphone it stays what it is", out("headset", "Microphone (Webcam)", TWICE[1], flow=1) == TWICE[1], out("headset", "Microphone (Webcam)", TWICE[1], flow=1))
        check("  only the telephone is there: then that", out("headset", *TWICE[:2]) == TWICE[1], out("headset", *TWICE[:2]))
        two = "Speakers (Realtek(R) Audio)", "Headset (Jabra Hands-Free AG Audio)", "Headphones (Jabra Stereo)", "Headset (Bose Hands-Free AG Audio)", "Headphones (Bose Stereo)"
        check("  two of them: it still asks which", isinstance(e := out("headset", *two), pc.Trouble) and "Jabra Stereo" in str(e) and "Bose Stereo" in str(e), e)
        past.done.clear(); out("headset", "Microphone (Webcam)", "Headset (Arctis)", flow=1); e = back()
        check("another microphone taken back: the first one again", not e and me.sound.now[1] == 10, (e, me.sound.now))
    finally:
        AudioUtilities.GetDeviceEnumerator, AudioUtilities.GetMicrophone, page.client = kept


if __name__ == "__main__":
    if "page" not in sys.argv: devices()
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))
