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
    finally:
        AudioUtilities.GetDeviceEnumerator, AudioUtilities.GetMicrophone, page.client = kept


if __name__ == "__main__":
    if "page" not in sys.argv: devices()
    print(f"{good}/{good + bad}"); sys.exit(bool(bad))
