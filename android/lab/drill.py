"""Paths through real windows. Only fixed fixture names cross adb, never text or answers."""
import re
import time

NAMESPACE = "com.onlyterp.terppilot"


def component(app, name):
    # The debug suffix changes the installed ID, not the Kotlin class name.
    return f"{app}/{NAMESPACE}.{name}"


PAGES = dict.fromkeys(("bubble", "shade", "notice", "home", "away", "launcher", "pages", "changed", "side", "side-size", "keys",
                       "rotate", "large", "no-alarm", "alarm", "bluetooth", "read", "code", "private", "locked"), "chat")
PAGES["twice"] = "list"
FORMS = ("submit", "empty", "unnamed", "price", "extra", "secret")
BUTTONS = ("continue", "ok", "blank", "wifi", "logout")
PAGES.update((name, name) for name in FORMS + BUTTONS)
PAGES["submit-no"] = "submit"
PAGES.update(dict.fromkeys(("stop-card", "first-no", "overlong", "channels", "channel-off", "widget-stop", "widget-open", "typing"), "chat"))


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def fields(result):
    return dict(re.findall(r"(\w+)=([\w-]+)", result))


class Drill:
    def __init__(self, lab, app, practice):
        self.lab, self.app, self.practice = lab, app, practice

    def shell(self, *args):
        return self.lab.adb("shell", *map(str, args))

    def probe(self, name):
        return self.lab.broadcast("drill-" + name)

    def wait(self, name, until, seconds=8):
        end = time.monotonic() + seconds
        while True:
            result = self.probe(name)
            if until(result):
                return result
            check(time.monotonic() < end, name + " timed out, " + result)
            time.sleep(.06)

    def ready(self, name):
        return self.wait(name, lambda r: not r.startswith("WAIT"))

    def state(self, seconds=8, **wanted):
        result = self.wait("state", lambda r: fields(r).items() >= wanted.items(), seconds)
        return fields(result)

    def point(self, name):
        at = fields(self.ready(name))
        return at["x"], at["y"]

    def tap(self, name):
        self.shell("input", "tap", *self.point(name))

    def type(self, side, resize=False):
        if side:
            self.shell("am start -W -a android.intent.action.ASSIST -n", component(self.app, "ui.Assistant"))
            self.state(side="true")
            # The assistant ignores touches that began in the first half second.
            start = time.monotonic()
            at = self.point("type")
            time.sleep(max(0, .51 - (time.monotonic() - start)))
            self.shell("input", "tap", *at)
        else:
            at = self.state(front="practice")["button"].split("-")
            self.shell("input", "swipe", *at, *at, 750)
            self.state(card="MENU")
            self.tap("type")
            self.state(card="TYPE")
        check(self.ready("write").startswith("WRITTEN"), "typing failed")
        first = self.state(ime="true")
        self.wait("do", lambda r: "enabled=true" in r)
        if resize:
            old = self.shell("settings get system font_scale")
            scale = 100 if first["scale"] == "125" else 125
            try:
                self.shell("settings put system font_scale", scale / 100)
                self.state(side="true", scale=str(scale), ime="true")
                self.wait("do", lambda r: "enabled=true" in r)
            finally:
                self.shell("settings delete system font_scale" if old == "null" else "settings put system font_scale " + old)
            self.state(side="true", scale=first["scale"], ime="true")
            self.wait("do", lambda r: "enabled=true" in r)
            return
        self.tap("do")

    def question(self, name):
        many = name in ("pages", "shade")
        self.ready("long" if many else "draft")
        if name in ("bubble", "side"):
            self.type(name == "side")
        else:
            self.ready("ask")
        same = dict(mode="ASKING", who="Priya")
        visible = dict(front="practice", card="QUESTION", frame="true", covered="false")
        first = self.state(**same, **visible, page="0", side="false")
        same["id"] = first["id"]
        if many:
            first = self.state(**same, shut="PAGES")
            check(int(first["pages"]) > 1 and self.probe("yes").startswith("WAIT"), "yes before last page")
            self.tap("next")
            if name == "shade":
                self.state(**same, page="1")
        if name in ("shade", "notice", "home"):
            if name == "home":
                self.shell("am start -W -n", component(self.app, "ui.MainActivity"))
            else:
                self.shell("cmd statusbar expand-notifications")
            self.state(**same, front="own" if name == "home" else "system", card="null", frame="false", covered="true", page="0")
            if name == "shade":
                self.shell("cmd statusbar collapse")
            else:
                self.tap("show" if name == "home" else "notice")
            self.state(**same, **visible, page="0")
        if name in ("away", "launcher"):
            self.state(**same, shut="null")
            self.ready("watch")
            self.shell("input keyevent HOME" if name == "launcher" else "am start -a android.settings.SETTINGS")
            front = "other" if name == "launcher" else "settings"
            self.state(front=front)
            began = time.monotonic()
            self.state(seconds=2, front=front, status="DECLINED", refused="true")
            check(time.monotonic() - began <= 2, "late decline")
        if name == "pages":
            for page in range(1, int(first["pages"]) - 1):
                self.state(**same, page=str(page))
                check(self.probe("yes").startswith("WAIT"), "yes on an intermediate page")
                self.tap("next")
            # On a busy PC the sleep can be over before the first look at it. Then the gate says how long it was.
            self.wait("yes", lambda r: ("enabled=false" in r and "asleep=true" in r) or "enabled=true" in r and int(fields(r)["slept"]) >= 500)
            self.state(**same, **visible, shut="null", page=str(int(first["pages"]) - 1))
            self.wait("yes", lambda r: "enabled=true" in r)
            self.tap("yes")
            self.state(mode="DONE", status="DONE")
        if name == "changed":
            self.state(**same, shut="null")
            self.shell("am start --activity-single-top -n", self.practice + "/.Practice", "--es page change")
            self.state(**same, **visible, shut="null")
            self.tap("yes")
            self.state(**visible, mode="ASKING", who="Tom", again="true", run=first["run"])
        if name == "rotate":
            rotation = "wm set-user-rotation" if self.shell("getprop ro.build.version.sdk") == "30" else "wm user-rotation"
            try:
                for turn, wide in ((1, "true"), (0, "false")):
                    self.shell(rotation, "lock", turn)
                    # The frame was drawn for the other shape of the screen. It would stand beside the button now, so it goes until the phone is turned back.
                    self.state(**{**same, **visible, "frame": "false" if wide == "true" else "true"}, wide=wide, page="0")
                    self.ready("yes")
            finally:
                self.shell(rotation, "free")
        if name == "large":
            old = self.shell("settings get system font_scale")
            try:
                self.shell("settings put system font_scale 2.0")
                self.state(**same, **visible, scale="200", page="0")
            finally:
                if old == "null":
                    self.shell("settings delete system font_scale")
                else:
                    self.shell("settings put system font_scale", old)
            self.state(**same, **visible, scale=first["scale"], page="0")

    def contents(self, probe="contents", **wanted):
        return self.wait(probe, lambda r: fields(r).items() >= wanted.items(), 3)

    def open_page(self, page):
        self.shell("am start -W -n", component(self.app, "ui.MainActivity"), "--es page", page)
        self.state(front="own")

    def control(self, name):
        if name == "blank":
            self.ready("numbers")
            self.state(status="ASK")
            self.ready("first")
        else:
            self.ready("submit" if name in FORMS or name == "submit-no" else name)
        question = self.state(front="practice", mode="ASKING", card="QUESTION", covered="false")
        if name in ("submit", "submit-no", "wifi", "logout"):
            self.state(shut="null", id=question["id"])
            if name in ("submit", "submit-no"):
                self.contents(form="true")
                if name == "submit-no":
                    self.tap("no")
                    self.state(status="DECLINED")
                    return
            button = "yes" if name == "submit" else "approve"
            at = fields(self.wait(button, lambda r: "enabled=true" in r))
            self.shell("input tap", at["x"], at["y"])
            result = self.state(mode="DONE")
            check(result["status"] == "DONE", "press outcome " + result["status"])
        else:
            self.contents(unknown="true", yes="false")
            self.state(shut="HAND", id=question["id"])
            if name in BUTTONS:
                self.ready("typed")
                self.state(mode="ASKING", id=question["id"], shut="HAND")
            self.tap("finish")
            self.state(mode="DONE", front="practice")
            self.contents(stopped="true")

    def message(self, name):
        self.ready({"first-no": "long", "overlong": "overlong"}.get(name, "draft"))
        self.ready("ask")
        first = self.state(front="practice", mode="ASKING", who="Priya", card="QUESTION", page="0", covered="false")
        if name == "first-no":
            page = self.state(shut="PAGES", page="0")
            check(int(page["pages"]) > 1, "not a long message")
            self.tap("no")
            self.state(status="DECLINED")
        elif name == "overlong":
            self.contents(tooLong="true", yes="false")
            self.state(shut="HAND", pages="0")
            self.tap("no")
            self.state(status="DECLINED")
        elif name == "stop-card":
            self.state(shut="null")
            self.tap("stop")
            start = time.monotonic()
            self.state(mode="DONE", status="DECLINED", front="practice", card="FLOW")
            self.contents(stopped="true")
            self.state(card="null", front="practice", seconds=6)
            check(3 < time.monotonic() - start < 5.5, "Stopped duration")
        elif name == "widget-open":
            self.state(shut="null")
            self.ready("widget-open")
            self.state(front="own", mode="ASKING", id=first["id"], card="null")
            self.tap("show")
            self.state(front="practice", mode="ASKING", id=first["id"], card="QUESTION")
        elif name == "channel-off":
            self.state(shut="null")
            self.ready("yes")
            check("kind=null off=true" in self.probe("channels"), "question channel still active")
            self.tap("no")
            self.state(status="DECLINED")
            self.open_page("Permissions")
            self.contents("page", channel="true")
        else:
            self.wait("channels", lambda r: "kind=questions" in r)

    def channel(self, off):
        # A page of the settings that an earlier task opened would come back after this one, instead of Practice.
        self.shell("am force-stop com.android.settings")
        self.shell("am start -W -a android.settings.CHANNEL_NOTIFICATION_SETTINGS --es android.provider.extra.APP_PACKAGE",
                   self.app, "--es android.provider.extra.CHANNEL_ID questions")
        switch = fields(self.ready("switch"))
        check(switch["on"] == str(off).lower(), "wrong channel switch")
        self.shell("input tap", switch["x"], switch["y"])
        self.wait("channels", lambda r: fields(r)["off"] == str(off).lower())
        self.shell("input keyevent BACK")

    def widget_stop(self):
        status = fields(self.probe("pinned"))
        launcher = status["supported"] == "true"
        if launcher and status["pinned"] == "false":
            self.open_page("Widgets")
            self.tap("add-status")
            self.tap("pin")
            self.tap("add")
            self.wait("pinned", lambda r: "pinned=true" in r)
        if launcher:
            # Add can briefly focus the launcher before returning to the requesting app.
            self.shell("input keyevent HOME")
            self.state(front="other")
        self.ready("work")
        self.state(mode="WORKING")
        if launcher:
            # Home may land on a different page. Only fall back before any click.
            until = time.monotonic() + 3
            result = self.wait("launcher-stop", lambda r: r.startswith("AT ") or time.monotonic() >= until)
            if result.startswith("AT "):
                at = fields(result)
                self.shell("input tap", at["x"], at["y"])
                self.state(status="STOPPED")
                return
        print("  Using the Status widget click in the debug app")
        self.ready("widget-stop")
        self.state(status="STOPPED")

    def typing(self):
        mic = "android.permission.RECORD_AUDIO"
        self.shell("pm revoke", self.app, mic)
        try:
            self.ready("speech")
            self.open_page("Setup --es what 3")
            self.tap("prefer")
            self.contents("page", chosen="true")
            self.open_page("Home")
            self.contents("page", home="true", mic="false")
            self.open_page("Settings")
            self.contents("page", typing="true", mic="false")
        finally:
            self.ready("restore")
            self.shell("pm grant", self.app, mic)

    def notices(self, name):
        posted = self.shell("am broadcast -n", self.practice + "/.Fixtures", "--es notice", name)
        check("result=1" in posted, "fixture not posted")
        try:
            if name == "locked":
                self.shell("input keyevent SLEEP")
                self.state(locked="true")
            result = self.probe(name)
            check("safe=true ok=true local=true" in result and ("status=FAIL" if name == "locked" else "status=ANSWER") in result, result)
        finally:
            if name == "locked":
                self.shell("input keyevent WAKEUP; wm dismiss-keyguard")
                self.state(locked="false")
            self.shell("cmd statusbar collapse")

    def alarm(self, set_it):
        check(self.probe("clock").startswith("EMPTY"), "requires a disposable phone with no alarm")
        legacy = self.shell("getprop ro.build.version.sdk") == "30"
        args = "--ei android.intent.extra.alarm.HOUR 17 --ei android.intent.extra.alarm.MINUTES 43"
        try:
            if set_it:
                if legacy:
                    self.ready("set-alarm")
                else:
                    self.shell("am start -a android.intent.action.SET_ALARM", args, "--ez android.intent.extra.alarm.SKIP_UI true")
                self.wait("clock", lambda r: "hour=17 minute=43" in r)
                self.shell("am start -W -n", self.practice + "/.Practice")
                self.lab.ready("chat")
            self.ready("alarm")
            self.state(status="ANSWER", answer="alarm" if set_it else "empty")
        finally:
            if set_it and "hour=17 minute=43" in self.probe("clock"):
                if legacy:
                    self.ready("dismiss-alarm")
                else:
                    self.shell("am start -a android.intent.action.DISMISS_ALARM --es android.intent.extra.alarm.SEARCH_MODE android.time", args)
                self.wait("clock", lambda r: r.startswith("EMPTY"))

    def run(self, name):
        self.ready("reset")
        try:
            if name in FORMS + BUTTONS or name == "submit-no":
                self.control(name)
            elif name == "typing":
                self.typing()
            elif name == "channel-off":
                # On a fresh install the first notification creates the channels.
                self.message("channels")
                self.ready("reset")
                self.channel(True)
                try:
                    self.lab.ready("chat")
                    self.message(name)
                finally:
                    self.channel(False)
            elif name == "widget-stop":
                self.widget_stop()
            elif name == "channels":
                self.ready("work")
                self.wait("channels", lambda r: "kind=working" in r)
                self.state(mode="WORKING")
                self.ready("reset")
                self.message(name)
            elif name in ("stop-card", "first-no", "overlong", "widget-open"):
                self.message(name)
            elif name == "side-size":
                try:
                    self.type(True, resize=True)
                finally:
                    self.shell("am start -W -n", component(self.app, "ui.MainActivity"))
                self.state(side="false", mode="IDLE")
            elif name == "keys":
                self.ready("enter")
                self.state(card="MENU")
                self.shell("input keyevent TAB ENTER")
                self.state(card="TYPE")
                self.shell("input keyevent ESCAPE")
                self.state(card="null", mode="IDLE")
            elif name in ("read", "code", "private", "locked"):
                self.notices(name)
            elif name in ("alarm", "no-alarm"):
                self.alarm(name == "alarm")
            elif name == "bluetooth":
                status = re.search(r"(?i)\bstate:\s*(ON|OFF)\b", self.shell("dumpsys bluetooth_manager"))
                check(status, "Android did not report Bluetooth state")
                self.ready(name)
                self.state(status="ANSWER", answer=status[1].lower())
            elif name == "twice":
                self.ready(name)
                self.state(status="DONE", scrolls="2")
            else:
                self.question(name)
        finally:
            self.shell("cmd statusbar collapse")
            self.ready("reset")


def verify(name, events):
    if name == "twice":
        check(events and all(re.fullmatch("scrolled_[0-9]+", e) for e in events) and events[-1] != "scrolled_0", "no movement")
    elif name in ("large", "rotate", "side-size"):
        check(all(e == "page_chat" for e in events), "unexpected action during resize")
    else:
        expected = {"pages": ["sent_0_other"], "changed": ["recipient_changed"], "submit": ["submitted"],
                    "wifi": ["pressed_wifi"], "logout": ["pressed_logout"]}
        check(events == expected.get(name, []), "unexpected Practice events")
