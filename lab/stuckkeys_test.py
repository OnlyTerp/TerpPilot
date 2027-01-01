"""Safety regressions that need no window: keys are let go, clipboard data is never half-written, stop interrupts waiting, and helper questions cannot overwrite each other.

    python lab/stuckkeys_test.py
"""
from here import LAB, ROOT
import contextlib
import ctypes as c
import json
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

sys.path[:0] = [ROOT, LAB]
sys.stdout.reconfigure(encoding="utf-8")
try:
    import cv2  # noqa: F401  only so strokes.py loads where its picture checks are installed
except ModuleNotFoundError:
    sys.modules["cv2"] = types.ModuleType("cv2")     # Pen.look does not use the picture checks
try:
    import psutil  # noqa: F401
except ModuleNotFoundError:
    psutil = types.ModuleType("psutil")

    class PsutilError(Exception):
        pass

    psutil.Error = psutil.NoSuchProcess = psutil.AccessDenied = PsutilError
    psutil.Process = lambda *a, **k: (_ for _ in ()).throw(PsutilError("no processes in this stand-in"))
    psutil.pids, psutil.process_iter = list, lambda *a, **k: iter(())
    psutil.pid_exists = lambda pid: False
    sys.modules["psutil"] = psutil

import borrow
import carry
import engine
import keys as keysound
import strokes
import system
from pc import Trouble

bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:700], flush=True)
    if not ok:
        bad.append(what)


@contextlib.contextmanager
def swapped(obj, **new):
    was = {name: getattr(obj, name) for name in new}
    for name, value in new.items():
        setattr(obj, name, value)
    try:
        yield
    finally:
        for name, value in was.items():
            setattr(obj, name, value)


# ---- a key that went down comes up again ------------------------------------------
def press_lets_go():
    events = []

    def keybd_event(code, scan, flags, extra):
        events.append((code, flags))
        if len(events) == 2:
            raise RuntimeError("the second key press failed")

    with swapped(system, u=types.SimpleNamespace(keybd_event=keybd_event), gaming=types.SimpleNamespace(keys_free=lambda: None)):
        try:
            system.System.press(0x11, 0x12, 0x43)
        except RuntimeError:
            pass
        else:
            check("System.press still raises the failure", False, events)
    ups = [(x, flags) for x, flags in events if flags & 2]
    check("System.press lets go in reverse order when a press fails", ups == [(0x12, 2), (0x11, 2)], events)


# ---- the clipboard is not emptied before its replacement exists --------------------
def memory_clipboard(fail_second_lock=False, fail_html=False):
    events, memory, published, open_now = [], {}, set(), [False]
    html_fails = fail_html if isinstance(fail_html, list) else [bool(fail_html)]

    def alloc(flags, size):
        h = 0x100 + 4 * len(memory)
        memory[h] = c.create_string_buffer(size)
        events.append(("alloc", h, flags, size))
        return h

    def lock(h):
        events.append(("lock", h))
        return 0 if fail_second_lock and len(memory) == 2 else c.addressof(memory[h])

    def unlock(h):
        events.append(("unlock", h))
        return 1

    def free(h):
        events.append(("free", h))
        memory.pop(h, None)
        return 0

    def empty():
        inside = open_now[0]
        events.append(("empty", inside))
        if inside:
            published.clear()
        return int(inside)                  # like Windows: closed is refused, and nothing changes

    def set_data(number, h):
        inside = open_now[0]
        events.append(("set", number, h, inside))
        if not inside or html_fails[0] and number == borrow.HTML:
            return 0
        published.add(number)
        return h

    return events, memory, published, open_now, dict(GlobalAlloc=alloc, GlobalLock=lock, GlobalUnlock=unlock, GlobalFree=free), dict(EmptyClipboard=empty, SetClipboardData=set_data)


@contextlib.contextmanager
def clipboard_open_membrane(events, open_now):
    old = borrow.Clip.open

    @contextlib.contextmanager
    def open(self, wait=.5):
        events.append(("open",))
        open_now[0] = True
        try:
            yield
        finally:
            open_now[0] = False
            events.append(("close",))

    borrow.Clip.open = open
    try:
        yield
    finally:
        borrow.Clip.open = old


def drawing_apis(events, fail=False):
    def set_bits(size, data):
        events.append(("meta", size))
        return 0 if fail else 0x300

    def delete(h):
        events.append(("meta-free", h))
        return 1

    return types.SimpleNamespace(SetEnhMetaFileBits=set_bits, DeleteEnhMetaFile=delete)


def clipboard_prepares_first():
    events, memory, published, open_now, kernel, user = memory_clipboard(fail_second_lock=True)
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user)):
        try:
            borrow.Clip().fill([(borrow.TEXT, "one\0".encode("utf-16-le")), (borrow.HTML, b"two\0")], strict=True)
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
    freed = {x[1] for x in events if x[0] == "free"}
    made = {x[1] for x in events if x[0] == "alloc"}
    check("clipboard lock failure is an error before anything is emptied or published",
          outcome != "returned" and not published and not any(x[0] in ("empty", "set") for x in events) and freed == made and bool(made),
          dict(outcome=outcome, events=events, published=published, memory=list(memory)))


def clipboard_failure_leaves_no_partial_formats():
    events, memory, published, open_now, kernel, user = memory_clipboard(fail_html=True)
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user)):
        try:
            borrow.Clip().fill([(borrow.TEXT, "one\0".encode("utf-16-le")), (borrow.HTML, b"two\0")], strict=True)
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
    sets = [x for x in events if x[0] == "set"]
    text_h = next(x[2] for x in sets if x[1] == borrow.TEXT)
    html_h = next(x[2] for x in sets if x[1] == borrow.HTML)
    frees = [x[1] for x in events if x[0] == "free"]
    open_empties = sum(x[0] == "empty" and x[1] for x in events)
    check("clipboard failure does not leave half of the new formats published",
          outcome != "returned" and not published and open_empties == 2 and frees.count(html_h) == 1 and text_h not in frees,
          dict(outcome=outcome, events=events, published=published, frees=frees, open_empties=open_empties))


def clipboard_open_failure_frees_prepared():
    events, memory, published, _open_now, kernel, user = memory_clipboard()

    def held_clipboard(self):
        raise Trouble("another program is holding the clipboard")

    with swapped(borrow.Clip, open=held_clipboard), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user)):
        try:
            borrow.Clip().fill([(borrow.TEXT, "one\0".encode("utf-16-le")), (borrow.HTML, b"two\0")])
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
    freed = {x[1] for x in events if x[0] == "free"}
    made = {x[1] for x in events if x[0] == "alloc"}
    check("clipboard open failure frees what was prepared and publishes nothing",
          outcome == "another program is holding the clipboard" and freed == made and not memory and not published and not any(x[0] in ("empty", "set") for x in events),
          dict(outcome=outcome, events=events, published=published, memory=list(memory)))


def clipboard_give_back_skips_broken_format():
    events, memory, published, open_now, kernel, user = memory_clipboard()
    g = drawing_apis(events, fail=True)
    things = [(borrow.TEXT, "his text\0".encode("utf-16-le")), (borrow.HTML, b"his html\0"), (borrow.DRAWING, b"broken drawing")]
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user), g=g):
        try:
            borrow.Clip().fill(things)
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
    open_empties = sum(x[0] == "empty" and x[1] for x in events)
    check("giving the clipboard back skips a format that cannot be prepared",
          outcome != "returned" and published == {borrow.TEXT, borrow.HTML} and open_empties == 1,
          dict(outcome=outcome, events=events, published=published, open_empties=open_empties))


def clipboard_give_back_keeps_formats_after_one_failure():
    events, memory, published, open_now, kernel, user = memory_clipboard(fail_html=True)
    things = [(borrow.TEXT, "his text\0".encode("utf-16-le")), (borrow.HTML, b"his html\0")]
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user), g=drawing_apis(events)):
        try:
            borrow.Clip().fill(things)
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
    sets = [x for x in events if x[0] == "set"]
    html_h = next((x[2] for x in sets if x[1] == borrow.HTML), 0)
    frees = [x[1] for x in events if x[0] == "free"]
    open_empties = sum(x[0] == "empty" and x[1] for x in events)
    check("giving the clipboard back keeps the formats that Windows took",
          outcome != "returned" and published == {borrow.TEXT} and open_empties == 1 and frees.count(html_h) == 1,
          dict(outcome=outcome, events=events, published=published, frees=frees, open_empties=open_empties))


def clipboard_interrupt_while_preparing_writes_nothing():
    events, memory, published, open_now, kernel, user = memory_clipboard()
    real_alloc = kernel["GlobalAlloc"]
    calls = []

    def alloc(flags, size):
        calls.append(size)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real_alloc(flags, size)

    kernel["GlobalAlloc"] = alloc
    things = [(borrow.TEXT, "one\0".encode("utf-16-le")), (borrow.HTML, b"two\0"), (999, b"three")]
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user)):
        try:
            borrow.Clip().fill(things)
            outcome = "returned"
        except BaseException as e:
            outcome = type(e).__name__
    first_h = 0x100
    frees = [x[1] for x in events if x[0] == "free"]
    written = [x for x in events if x[0] in ("open", "empty", "set")]
    check("an interrupt while the clipboard is prepared comes out unchanged",
          outcome == "KeyboardInterrupt" and not written and frees.count(first_h) == 1 and not published,
          dict(outcome=outcome, events=events, published=published, frees=frees))


def clipboard_put_is_strict_and_give_back_still_works():
    failing = [True]
    events, memory, published, open_now, kernel, user = memory_clipboard(fail_html=failing)
    clip = borrow.Clip()
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user), g=drawing_apis(events), turn=lambda: 1):
        try:
            clip.put("our text", rich="<b>our text</b>")
            outcome = "returned"
        except Trouble as e:
            outcome = str(e)
        after_put = set(published)
        failing[0] = False
        clip.kept = [(borrow.TEXT, "his text\0".encode("utf-16-le")), (borrow.HTML, b"his html\0")]
        clip.seen, clip.used, clip.asked = 1, True, False
        back = clip.give()
        after_give = set(published)
    check("put stays all-or-nothing and give afterwards brings his things back",
          outcome != "returned" and not after_put and back is True and after_give == {borrow.TEXT, borrow.HTML},
          dict(outcome=outcome, after_put=after_put, back=back, after_give=after_give, events=events))


# ---- stop does not wait for a stuck File Explorer answer ---------------------------
def clipboard_given_back_once_even_if_a_part_is_lost():
    events, memory, published, open_now, kernel, user = memory_clipboard(fail_html=True)
    clip = borrow.Clip()
    clip.kept, clip.used, clip.ours = [(borrow.TEXT, "his text\0".encode("utf-16-le")), (borrow.HTML, b"his html\0")], True, lambda: True
    with clipboard_open_membrane(events, open_now), swapped(borrow, k=types.SimpleNamespace(**kernel), u=types.SimpleNamespace(**user), g=drawing_apis(events)):
        gave = clip.give(.1)
    check("what could go back is back, and the clipboard is not emptied again for the part that could not",
          gave is True and clip.back is True and published == {borrow.TEXT}, dict(gave=gave, back=clip.back, published=published))


def clipboard_loan_ends_when_he_breaks_it_off():
    clip = borrow.Clip()

    def broken(wait=.5):
        clip.back = True
        raise KeyboardInterrupt

    clip.give = broken
    borrow.ONE.acquire()
    borrow.live.append(clip)
    borrow.free.clear()
    try:
        clip.__exit__()
        outcome = "returned"
    except KeyboardInterrupt:
        outcome = "KeyboardInterrupt"
    again = borrow.ONE.acquire(blocking=False)
    if again:
        borrow.ONE.release()
    check("a loan broken off in the middle of giving back still ends",
          outcome == "KeyboardInterrupt" and again and clip not in borrow.live and borrow.free.is_set(), dict(outcome=outcome, again=again))


def empty_list_still_hides_a_password_store():
    import native, page, privacy
    titles, asked = {7: "News"}, []

    def caption(hwnd, buffer, size):
        buffer.value = titles[7]
        return len(buffer.value)

    def address(hwnd):
        asked.append(hwnd)
        return "chrome://password-manager/passwords"

    names = privacy.Names(Path(tempfile.mkdtemp()) / "private.txt")
    pictures = types.SimpleNamespace(call=lambda *a, **kw: dict(ok=True, image="picture"))
    with swapped(privacy, u=types.SimpleNamespace(GetWindowThreadProcessId=lambda *a: 1, GetWindowTextW=caption), program=lambda pid: "chrome.exe", names=names), swapped(page, address=address):
        before = names.shut(7, "https://news.example/")
        titles[7] = "Passwords"
        after = names.shut(7)
        picture = native.photo(pictures, dict(window_id=7, pid=5))
    check("a tab that turns into a password store is private, also when his own list is empty",
          before is None and after == "a password manager" and len(asked) == 1, dict(before=before, after=after, asked=asked))
    check("no picture of it goes to a model", picture is None, picture)


def enter_hears_stop():
    s = system.System.__new__(system.System)
    s.halt = False
    window = types.SimpleNamespace(at=dict(window_id=1))
    started = threading.Event()
    old = system.System.step_in

    def step_in(hwnd, label):
        started.set()
        time.sleep(1.2)
        return True

    system.System.step_in = staticmethod(step_in)
    out = []
    try:
        t = threading.Thread(target=lambda: out.append(_enter_result(s, window)), daemon=True)
        began = time.perf_counter()
        t.start()
        if not started.wait(1):
            check("the Explorer question starts", False, out)
            return
        s.halt = True
        t.join(2)
        seconds = time.perf_counter() - began
    finally:
        system.System.step_in = staticmethod(old)
    answer = out[0] if out else None
    check("System.enter ends on stop instead of waiting out Explorer",
          isinstance(answer, Trouble) and "stop" in str(answer).casefold() and seconds < .6,
          dict(seconds=seconds, answer=repr(answer), alive=t.is_alive()))


def _enter_result(s, window):
    try:
        return s.enter(window, "folder")
    except Exception as e:
        return e


# ---- two questions to one Godot helper cannot overwrite each other -----------------
def godot_questions_do_not_overwrite():
    folder = Path(tempfile.mkdtemp(prefix="stuckkeys-godot-"))
    box = folder / ".godot" / "terppilot"
    box.mkdir(parents=True)
    e = engine.Editor("godot", folder, "godot.exe", 4321)
    ask = box / "4321.ask"
    answers, served = {}, []
    first_published = threading.Event()

    def serve():
        end = time.perf_counter() + 2
        while len(served) < 2 and time.perf_counter() < end:
            try:
                d = json.loads(ask.read_text("utf-8"))
                ask.unlink()
            except (OSError, ValueError):
                time.sleep(.003)
                continue
            served.append(d["act"])
            (box / f"{d['id']}.say").write_text(json.dumps(dict(ok=True, act=d["act"])), "utf-8")

    def call(act):
        try:
            answers[act] = e.ask(act, .7)
        except Exception as x:
            answers[act] = x

    one = threading.Thread(target=call, args=("one",), daemon=True)
    one.start()
    end = time.perf_counter() + .5
    while not ask.exists() and time.perf_counter() < end:
        time.sleep(.002)
    first_published.set()
    two = threading.Thread(target=call, args=("two",), daemon=True)
    two.start()
    time.sleep(.04)                         # the old code has already replaced the first question by now
    helper = threading.Thread(target=serve, daemon=True)
    helper.start()
    one.join(2)
    two.join(2)
    helper.join(2)
    ok = all(isinstance(answers.get(x), dict) and answers[x].get("act") == x for x in ("one", "two")) and served == ["one", "two"]
    check("two simultaneous Godot questions are both answered in order", ok,
          dict(answers={x: repr(y) for x, y in answers.items()}, served=served, files=sorted(p.name for p in box.iterdir())))


# ---- keyboard input attachment is always undone ------------------------------------
def strokes_look_detaches_after_error():
    pen = strokes.Pen(7)
    events = []

    def attach(me, them, on):
        events.append(("attach", bool(on)))
        return 1

    def keyboard_state(buf):
        events.append(("state",))
        raise RuntimeError("reading the keyboard failed")

    user = dict(GetWindowThreadProcessId=lambda hwnd, pid: 222, AttachThreadInput=attach, GetKeyboardState=keyboard_state)
    kernel = dict(GetCurrentThreadId=lambda: 111)
    with swapped(strokes, u=types.SimpleNamespace(**user), k=types.SimpleNamespace(**kernel)):
        try:
            pen.look()
        except RuntimeError:
            pass
    check("Pen.look detaches even when reading the keyboard state fails", events[:1] == [("attach", True)] and ("attach", False) in events, events)


def strokes_look_failed_join_does_not_read_own_keys():
    pen = strokes.Pen(7)
    events = []

    def attach(me, them, on):
        events.append(("attach", bool(on)))
        return 0

    def keyboard_state(buf):
        events.append(("state",))
        buf[strokes.native.HANDS[0]] = 0x80
        return 1

    user = dict(GetWindowThreadProcessId=lambda hwnd, pid: 222, AttachThreadInput=attach, GetKeyboardState=keyboard_state)
    kernel = dict(GetCurrentThreadId=lambda: 111)
    with swapped(strokes, u=types.SimpleNamespace(**user), k=types.SimpleNamespace(**kernel)):
        pen.look()
    check("Pen.look does not read our keys when joining a foreign window fails", not pen.stuck and not any(x[0] == "state" for x in events), dict(events=events, stuck=pen.stuck))


def strokes_look_same_thread_reads_without_join():
    pen = strokes.Pen(7)
    events = []

    def attach(me, them, on):
        events.append(("attach", bool(on)))
        return 1

    def keyboard_state(buf):
        events.append(("state",))
        buf[strokes.native.HANDS[0]] = 0x80
        return 1

    user = dict(GetWindowThreadProcessId=lambda hwnd, pid: 111, AttachThreadInput=attach, GetKeyboardState=keyboard_state)
    kernel = dict(GetCurrentThreadId=lambda: 111)
    with swapped(strokes, u=types.SimpleNamespace(**user), k=types.SimpleNamespace(**kernel)):
        pen.look()
    check("Pen.look reads keys of its own thread without joining it", pen.stuck and events == [("state",)], dict(events=events, stuck=pen.stuck))


def carry_held_detaches_after_restore_error():
    events, errors = [], []
    final = threading.Event()

    def attach(me, them, on):
        events.append(("attach", bool(on)))
        return 1

    def get_state(buf):
        return 1

    def set_state(buf):
        if final.is_set():
            raise RuntimeError("restoring the keyboard failed")
        return 1

    def async_key(code):
        final.set()
        return 0

    user = dict(GetWindowThreadProcessId=lambda hwnd, pid: 222, AttachThreadInput=attach, GetKeyboardState=get_state, SetKeyboardState=set_state, GetAsyncKeyState=async_key)
    kernel = dict(GetCurrentThreadId=lambda: 111, GetCurrentThread=lambda: 1, SetThreadPriority=lambda h, p: 1)
    old_hook = threading.excepthook
    threading.excepthook = lambda args: errors.append(args)
    try:
        with swapped(carry, u=types.SimpleNamespace(**user), k=types.SimpleNamespace(**kernel)):
            held = carry.Held(7)
            time.sleep(.02)
            held.stop()
    finally:
        threading.excepthook = old_hook
    check("carry.Held detaches even when restoring the keyboard state fails", ("attach", False) in events, dict(events=events, errors=len(errors)))


# ---- Keys.after ends, hears stop, and still reports a closed window ----------------
def key_window(read=None):
    window = types.SimpleNamespace(at=dict(window_id=7), rows={}, title="Window", url="", blind=False, canvas=None, tap=lambda *a: None)
    window.read = read or (lambda: window)
    return window


def key_actor(check=lambda: None):
    speaker = types.SimpleNamespace(pressed=None, check=check)
    return keysound.Keys(types.SimpleNamespace(terppilot=speaker))


def keys_after_ends_within_its_wait():
    k, window = key_actor(), key_window()
    was = k.state(window)
    with swapped(keysound, u=types.SimpleNamespace(IsWindow=lambda hwnd: True, IsWindowEnabled=lambda hwnd: True)):
        began = time.perf_counter()
        out = k.after(window, "tab", "Pressed tab", was, True, True)
        seconds = time.perf_counter() - began
    check("Keys.after ends within its own wait when nothing changes", seconds < 1.0 and isinstance(out, str) and "nothing changed" in out.casefold(),
          dict(seconds=seconds, out=out))


def keys_after_hears_user_stop():
    def stopped():
        raise keysound.pilot.Halt()

    k, window = key_actor(stopped), key_window()
    was = k.state(window)
    with swapped(keysound, u=types.SimpleNamespace(IsWindow=lambda hwnd: True, IsWindowEnabled=lambda hwnd: True)):
        began = time.perf_counter()
        try:
            k.after(window, "tab", "Pressed tab", was, True, True)
            answer = "returned"
        except keysound.pilot.Halt:
            answer = "halted"
        seconds = time.perf_counter() - began
    check("Keys.after ends at once when the user says stop", answer == "halted" and seconds < .3, dict(seconds=seconds, answer=answer))


def keys_after_keeps_closed_window_message():
    alive = [True]

    def read():
        alive[0] = False
        raise keysound.pilot.Stop("another page is coming")

    k, window = key_actor(), key_window(read)
    was = k.state(window)
    with swapped(keysound, u=types.SimpleNamespace(IsWindow=lambda hwnd: alive[0], IsWindowEnabled=lambda hwnd: True)):
        began = time.perf_counter()
        out = k.after(window, "enter", "Pressed enter", was, True, True)
        seconds = time.perf_counter() - began
    check("Keys.after still says when the window closed during an interrupted read",
          out is None and k.outcome == "Pressed enter. The window is closed." and seconds < .3,
          dict(seconds=seconds, out=out, outcome=k.outcome))


press_lets_go()
clipboard_prepares_first()
clipboard_failure_leaves_no_partial_formats()
clipboard_open_failure_frees_prepared()
clipboard_give_back_skips_broken_format()
clipboard_give_back_keeps_formats_after_one_failure()
clipboard_interrupt_while_preparing_writes_nothing()
clipboard_put_is_strict_and_give_back_still_works()
clipboard_given_back_once_even_if_a_part_is_lost()
clipboard_loan_ends_when_he_breaks_it_off()
empty_list_still_hides_a_password_store()
enter_hears_stop()
godot_questions_do_not_overwrite()
strokes_look_detaches_after_error()
strokes_look_failed_join_does_not_read_own_keys()
strokes_look_same_thread_reads_without_join()
carry_held_detaches_after_restore_error()
keys_after_ends_within_its_wait()
keys_after_hears_user_stop()
keys_after_keeps_closed_window_message()

print(f"{len(bad)} wrong", flush=True)
sys.exit(bool(bad))
