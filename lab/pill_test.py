"""The bar can always be clicked: near it, on it, after it was dragged, dropped on another screen, or let go of where its page could not see it, and after a fault in the window code itself.
    TERPPILOT_LAB=pill python lab/aside.py lab/pill_test.py"""
import ctypes, ctypes.wintypes, shutil, sys, tempfile, threading, time
from pathlib import Path
from unittest.mock import patch
TOP = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(TOP / "src"), str(TOP), str(TOP / "lab")]
import app, app_test, bar_test, native, stage
from bar_test import ask, check, failed
OUT = Path(tempfile.gettempdir()) / "terppilot-pill-test"; u = ctypes.windll.user32
LIVE = "clearTimeout(leave);window.hung=0;hang=()=>{hung++};pc={close(){}};mood='listening';busy='';holding=typing=over=false;say('','','quiet');1"


def main():
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "data").mkdir(parents=True); server = app.Server(port=app_test.port(47655), logs=OUT / "data/calls"); server.run()
    p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test"); js = lambda code: ask(server, window="capsule", js=code); state = lambda: ask(server, state=True)
    end = time.time() + 15
    while not (getattr(server, "windows", None) and server.socket) and time.time() < end: time.sleep(.02)
    h = server.windows["capsule"]; style = lambda: u.GetWindowLongW(ctypes.c_void_p(h), -20); away = lambda: (ask(server, cursor=dict(x=5, y=5)), time.sleep(.9))

    def spot(what="cap"):
        """Where it is: in the window, in real pixels, and on the screen, as Electron counts."""
        x, y, k = js(f"(()=>{{const r=$('{what}').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2,devicePixelRatio]}})()"); a = state()["at"]
        return (round(y * k) << 16) | round(x * k), dict(x=round(a["x"] - 380 + x), y=round(a["y"] + 64 - 760 + y))

    def mouse(lp, *what):
        for m, held in what: u.PostMessageW(ctypes.c_void_p(h), m, held, lp)
    MOVE, DOWN, UP, PULL = (0x200, 0), (0x201, 1), (0x202, 0), (0x200, 1)

    def over(what="cap"):
        lp, at = spot(what); ask(server, cursor=at); time.sleep(.2); return lp           # no move of a real mouse: Windows would see that the real one is elsewhere, and say so to the page

    def clicks(name):
        """The mouse comes from far away, the bar opens up under it, and End ends the call."""
        away(); js("hung=0;1"); over(); s, solid, tools = state(), style(), js("$('tools').offsetWidth>0&&$('end').offsetWidth>0")
        if tools: mouse(over("end"), MOVE, DOWN, UP); time.sleep(.2)
        n = js("hung"); check(name, s["solid"] and not solid & 0x20 and tools and n == 1, dict(solid=s["solid"], through=bool(solid & 0x20), opens=tools, ended=n, held=s.get("held"), drag=s.get("drag")))

    def drag(*way, drop=True, what="cap", during=None):
        lp = over(what); mouse(lp, MOVE, DOWN, PULL); mouse(lp + 12, PULL); time.sleep(.1)
        for q in way: ask(server, cursor=q); time.sleep(.12); mouse(lp + 12, PULL)
        if during: js(during); time.sleep(.1)
        if drop: mouse(lp + 12, UP); time.sleep(.3)
    try:
        bar_test.time.sleep(.3); server.push(t="ready"); time.sleep(.2); js(LIVE); time.sleep(.5)
        clicks("at the start"); drag(dict(x=1300, y=900)); clicks("dragged on the main screen")
        drag(dict(x=1200, y=700), what="mute"); clicks("a drag that begins on a button does nothing")
        drag(dict(x=1500, y=950), during="say('Sure thing.','','it');say('Something else that is longer','','it');1"); clicks("its words changed while he dragged it")
        drag(dict(x=-900, y=800)); clicks("dropped on the other screen"); drag(dict(x=700, y=700), dict(x=1570, y=960)); clicks("and back")
        drag(dict(x=1400, y=800), drop=False); time.sleep(.2); clicks("let go of where the page did not see it")
        server.push(t="job", text="Open Chrome on my right monitor"); time.sleep(.2); drag(dict(x=1500, y=900)); server.push(t="result", status="done", text="Done: Chrome is on your right monitor.", ms=3500); time.sleep(.3); clicks("dragged while it worked")
        told = lambda: [m["why"] for _, m in list(server.seen.queue) if m.get("t") == "shell trouble"]
        drag(dict(x=1500, y=900)); away(); lp, at = spot(); ask(server, fault=3, then=at); time.sleep(.5); clicks("a look at the mouse that fails three times"); check("and what it was is told", any("made for a test" in x for x in told()), told())
        away(); lp, at = spot(); ask(server, cursor=at); time.sleep(.2); u.SetWindowLongW(ctypes.c_void_p(h), -20, style() | 0x20); time.sleep(1.1); check("something else let the clicks fall through: it takes them again within a second", not style() & 0x20, hex(style()))
        # Stop just after a reminder. Just before it, the bar recovers too soon to report a stall.
        away()
        shell = next(ws for ws, role in server.others.items() if role == "shell")
        send, beat = shell.send_json, threading.Event()
        async def watch(message, *args, **kwargs):
            await send(message, *args, **kwargs)
            if message.get("do") == "look": beat.set()
        with patch.object(shell, "send_json", watch):
            assert beat.wait(3.2), "no reminder from the server"
            beat.clear()
            ask(server, stop=True)
            assert beat.wait(3.3), "no reminder after the bar stopped looking"
        clicks("it had stopped looking for the mouse: back after three seconds, by itself"); check("and that is told as well", any("stopped looking" in x for x in told()), told())
        # from here on with what Windows says about the button, looked up all the time as in the app
        r, down, at_ = ctypes.wintypes.RECT(), [0], [0, 0]

        class Windows:
            def __getattr__(self, n): return getattr(u_, n)
            def GetAsyncKeyState(self, k): return 0x8000 if down[0] else 0
            def GetCursorPos(self, p): p._obj.x, p._obj.y = at_; return 1
        u_, native.u, stop = native.u, Windows(), threading.Event()
        def looks():
            while not stop.wait(.05): server.pressed()
        threading.Thread(target=looks, daemon=True).start(); n = len(told())

        def there(lp): u.GetWindowRect(ctypes.c_void_p(h), ctypes.byref(r)); at_[:] = [r.left + (lp & 0xFFFF), r.top + (lp >> 16)]
        def carry(secs, way=(200, 0), still=0., up=True):
            """He takes the bar, waits, carries it for so long, and lets go. How far it came along, and whether it was ever taken out of his hand."""
            lp, a = over(), state()["at"]; c = spot()[1]; there(lp); down[0] = 1; mouse(lp, MOVE, DOWN); time.sleep(still); mouse(lp + 12, PULL); t, cut, seen = time.time(), None, True
            while (k := (time.time() - t) / secs) < 1:
                ask(server, cursor=dict(x=round(c["x"] + way[0] * k), y=round(c["y"] + way[1] * k))); there(lp); mouse(lp + 12, PULL); time.sleep(.03); s = state(); seen = seen and bool(u.IsWindowVisible(ctypes.c_void_p(h)))
                if time.time() - t > .2 and not s["drag"] and cut is None: cut = round(time.time() - t, 2)
            b = state()["at"]; down[0] = 0
            if up: mouse(lp + 12, UP)
            time.sleep(.6); s = state(); return dict(cut=cut, seen=seen, came=round(b["x"] - a["x"]), held=s["held"], drag=s["drag"])
        good = lambda g, dx: g["cut"] is None and g["seen"] and abs(g["came"] - dx) < .25 * abs(dx) + 12 and not g["held"] and not g["drag"]
        away(); drag(dict(x=1000, y=800))
        for secs, way, still in ((.15, (150, 0), 0), (.6, (-150, 40), 0), (3, (260, -60), 0), (6, (-200, 90), 0), (1.5, (180, 0), 2.5)):
            g = carry(secs, way, still); check(f"held still {still} s and carried {secs} s: it stays in his hand", good(g, way[0]) and len(told()) == n, (g, told()[n:])); clicks("  and takes clicks after it")
        g = carry(.8, (120, 0), up=False); check("its page never heard that he let go: it does not hang on the mouse", not g["held"] and not g["drag"] and told()[n:] == ["the bar did not hear that the button was let go"], (g, told()[n:])); n = len(told()); clicks("  and takes clicks after it")
        def press(lp, arrives):
            there(lp); down[0] = 1; arrives and mouse(lp, MOVE, DOWN); time.sleep(.12); down[0] = 0; arrives and mouse(lp, UP); time.sleep(.6)
        away(); press(over(), True); check("a click that arrived is no trouble", len(told()) == n, told()[n:])
        time.sleep(.8); there(0x001E001E); down[0] = 1; time.sleep(.15); down[0] = 0; time.sleep(.6); check("nor is one beside the bar", len(told()) == n, told()[n:])
        looks_ = lambda: ask(server, state=True)["solid"]; press(over(), False); check("one that never arrived is told, and the bar stays as it is", told()[n:] == ["a click did not reach the bar"] and u.IsWindowVisible(ctypes.c_void_p(h)), told()[n:])
        press(over(), False); check("the second in a row: its window is there", u.IsWindowVisible(ctypes.c_void_p(h)) and style() & 8, hex(style()))
        for _ in range(6): away(); press(over(), False)
        # A message that is posted, as here, arrives without this inner window. The click of a hand does not
        over(); u.FindWindowExW.restype = ctypes.c_void_p; inner = u.FindWindowExW(ctypes.c_void_p(h), None, "Chrome_RenderWidgetHostHWND", None)
        check("after many of them the part of it that takes the real mouse is still there", inner and u.IsWindowVisible(ctypes.c_void_p(inner)), inner)
        clicks("  and takes clicks after it"); stop.set(); native.u = u_
        log = (OUT / "data/trouble.txt"); check("all of it is written down", log.exists() and log.read_text("utf-8").count("shell trouble") >= 3, log.exists())
    finally:
        server.push(t="shell", do="quit"); time.sleep(.5); p.poll() is None and p.kill()
    print("all good" if not failed else f"{len(failed)} failed: {failed}"); sys.exit(bool(failed))


if __name__ == "__main__":
    main()
