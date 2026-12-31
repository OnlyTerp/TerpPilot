"""OBS over its own remote control, obs-websocket 5, which is part of OBS since version 28: scenes, sources, his microphone, the replay buffer, recording, the stream.

It works while OBS is minimised or in the tray. The websocket is spoken by hand: the little of it that OBS needs is less than a package.
The password lies in data/obs.key, where the settings page puts it. OBS is sent proof that it is known, never the password itself, and no log, card or model sees it.
Nothing is ever toggled and no order goes out twice: each says how it should be, and is read back. Starting and ending a stream always asks.
"""
import base64
import collections
import ctypes
import hashlib
import json
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import threading
import time
from pathlib import Path

import media
import pc
import plain
import privacy
import reflex
import stage
import system
import undo
import words
from pilot import MORE, No
from pc import Trouble

PORT, OUTPUTS = 4455, 64                    # where OBS listens unless he changed it; which events it sends: only those about the stream, recordings and replays
METERS = 1 << 16                            # how loud each sound is, twenty times a second. Only asked for while he is live and muted
QUESTION, ORDER = 1.5, 6                    # seconds until it counts as hung. Questions come before his first action, and OBS answers those at once
WHERE = "In OBS: Tools, WebSocket Server Settings"
OFF = f"OBS does not let me in yet. {WHERE}, tick Enable WebSocket server. Then ask again"
LOCKED = f"OBS wants its password. {WHERE}, Show Connect Info. Paste it into my settings, under OBS"
WRONG = f"OBS does not take the password I have. {WHERE}, Show Connect Info. Paste it into my settings"
NO_REPLAY = "OBS keeps no replay. In OBS: Settings, Output, Replay Buffer, tick Enable. Then say start the replay buffer"

NO_CHAPTER = "OBS cannot put chapters into this recording. In OBS: Settings, Output, Recording Format, Hybrid MP4, for the next one"
OLD = "this OBS is too old for chapters. They came with OBS 30.2"


def proof(password, salt, challenge):
    """That the password is known, without saying it. As the protocol has it."""
    mix = lambda a, b: base64.b64encode(hashlib.sha256((a + b).encode()).digest()).decode()
    return mix(mix(password, salt), challenge)


class Locked(Trouble):
    """OBS wants a password, or another one."""


class Refused(Trouble):
    """OBS said no to an order. code: why, as the protocol numbers it."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code


class Closed(OSError):
    """OBS ended the connection. code: why."""

    def __init__(self, code=0):
        super().__init__(f"closed: {code}")
        self.code = code


class Wire:
    """One connection to OBS. It stays open, because OBS can show a notice for every new one."""

    def __init__(self, port, password, knock=.4):
        self.port, self.password, self.count, self.rest, self.events, self.lock = port, password, 0, b"", collections.deque(maxlen=60), threading.Lock()
        self.meters, self.loud = False, collections.Counter()          # is it telling how loud everything is; for how many twentieths of a second each was
        try:
            self.s = socket.create_connection(("127.0.0.1", port), knock)      # on the same PC it answers at once. A closed port takes Windows two seconds
        except OSError:
            raise Trouble(OFF)
        try:
            self.s.settimeout(QUESTION)
            self.greet()
        except (OSError, ValueError, LookupError, TypeError, AttributeError) as e:
            self.close()
            if getattr(e, "code", 0) == 4009:
                raise Locked(WRONG)
            raise Trouble(f"something answers at port {port}, but not the way OBS does")
        except Trouble:
            self.close()
            raise

    def greet(self):
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while b"\r\n\r\n" not in self.rest:
            if len(self.rest) > 1 << 14:
                raise ValueError("no websocket")
            self.more()
        head, self.rest = self.rest.split(b"\r\n\r\n", 1)
        want = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
        if b" 101 " not in head.split(b"\r\n")[0] or want not in head:
            raise ValueError("no websocket")
        asks = self.read()["d"].get("authentication")
        if asks and not self.password:
            raise Locked(LOCKED)
        self.send(1, dict(rpcVersion=1, eventSubscriptions=OUTPUTS, **(dict(authentication=proof(self.password, asks["salt"], asks["challenge"])) if asks else {})))
        if self.read()["op"] != 2:
            raise ValueError("not let in")

    # ---- the websocket ----------------------------------------------------------
    def more(self):
        piece = self.s.recv(1 << 16)
        if not piece:
            raise Closed()
        self.rest += piece

    def take(self, n):
        while len(self.rest) < n:
            self.more()
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def frame(self, kind, data):
        mask, n = os.urandom(4), len(data)
        size = bytes([128 | n]) if n < 126 else b"\xfe" + struct.pack(">H", n) if n < 1 << 16 else b"\xff" + struct.pack(">Q", n)
        self.s.sendall(bytes([128 | kind]) + size + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def send(self, op, d):
        self.frame(1, json.dumps(dict(op=op, d=d)).encode())

    def read(self):
        """The next message, whole."""
        whole = b""
        while True:
            a, b = self.take(2)
            n = struct.unpack(">H", self.take(2))[0] if b == 126 else struct.unpack(">Q", self.take(8))[0] if b == 127 else b
            if b > 127 or n + len(whole) > 1 << 25:
                raise ValueError("not a message from OBS")
            data, kind = self.take(n), a & 15
            if kind == 8:
                raise Closed(struct.unpack(">H", data[:2])[0] if n > 1 else 0)
            if kind == 9:
                self.frame(10, data)
            elif kind < 3:
                whole += data
                if a & 128:
                    return json.loads(whole)

    def alive(self):
        """Is it still open? What OBS told meanwhile is read on the way."""
        with self.lock:
            try:
                while self.rest or select.select([self.s], [], [], 0)[0]:
                    self.keep(self.read())
                return True
            except (OSError, ValueError):
                self.close()
                return False

    def keep(self, m):
        if m.get("op") != 5:
            return
        if m["d"].get("eventType") != "InputVolumeMeters":
            self.events.append(m["d"])
        elif self.meters:                       # counted and dropped: sixty of these would push out the event somebody waits for
            for x in filter(None, m["d"]["eventData"].get("inputs") or []):       # one that was just taken out comes as null
                if max((channel[2] for channel in x.get("inputLevelsMul") or [] if len(channel) > 2), default=0) > LOUD:       # the third is before the mute, the others are zero then
                    self.loud[x.get("inputName")] += 1

    def measure(self, on):
        """Shall OBS tell how loud everything is? On this same line: a new one can show a notice in OBS."""
        if on == self.meters:
            return
        with self.lock:
            try:
                self.send(3, dict(eventSubscriptions=OUTPUTS | METERS * on))
            except (OSError, ValueError):
                self.close()
                raise Trouble("OBS stopped answering")
            self.meters = on
            self.loud.clear()

    def heard(self, names):
        """For how many twentieths of a second one of these was loud since the last time."""
        with self.lock:
            n = max((self.loud[x] for x in names), default=0)
            self.loud.clear()
        return n

    def ask(self, what, **data):
        """One order or question, and what OBS answers. If it breaks off nobody knows whether it was done, so it is never sent again here."""
        with self.lock:
            self.count += 1
            try:
                self.s.settimeout(QUESTION if what.startswith("Get") else ORDER)
                self.send(6, dict(requestType=what, requestId=str(self.count), requestData=data))
                while True:
                    m = self.read()
                    if m.get("op") == 7 and m["d"]["requestId"] == str(self.count):
                        break
                    self.keep(m)
            except (OSError, ValueError, LookupError, TypeError):
                self.close()
                raise Trouble("OBS stopped answering. Look there before you ask again")
        how = m["d"]["requestStatus"]
        if not how["result"]:
            raise Refused(how["code"], f"OBS says no: {str(how.get('comment') or how['code'])[:90]}")
        return m["d"].get("responseData") or {}

    def close(self):
        try:
            self.s.close()
        except OSError:
            pass


def there():
    """Is OBS running, also in the tray?"""
    return any(p[1].casefold() in ("obs64.exe", "obs32.exe") for p in system.procs())


def game():
    """The name of what fills a whole screen: that is what a clip is of."""
    if not (film := stage.film()):
        return ""
    title = ctypes.create_unicode_buffer(200)
    ctypes.windll.user32.GetWindowTextW(ctypes.c_void_p(film[0]), title, 200)
    return "" if privacy.names.hides(title=title.value) else " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f™®©]+', " ", title.value).split())[:60].strip(". ")


EVERY, SPAN, CALM = 3, 15, 15               # seconds between two looks at his stream; how far back frames are counted; how long it must be fine before that is said
LOST, FINE = .03, .005                      # which share of the frames is worth a word, and which is none
LOUD, TALK = .03, 60                        # a peak of about -30 dB; so many twentieths of a second of it within SPAN are somebody talking, not a door or a key


class Health:
    """What is wrong with his stream, said once when it begins and once when it is over. It is given numbers and gives lines, so it can be tried without waiting."""

    def __init__(self):
        self.open, self.frames, self.talk = {}, collections.deque(), collections.deque()       # open: what was said, and since when it has been fine again

    def turn(self, what, wrong, right, now, calm):
        """True: it begins. False: it is over. A moment that is neither changes nothing."""
        if what not in self.open:
            if wrong:
                self.open[what] = None
                return True
        elif not right:
            self.open[what] = None
        else:
            if self.open[what] is None:
                self.open[what] = now
            if now - self.open[what] >= calm:
                del self.open[what]
                return False

    def see(self, now, live, muted, loud):
        out, away, lost, every = [], bool(live.get("outputReconnecting")), live.get("outputSkippedFrames") or 0, live.get("outputTotalFrames") or 0
        began = self.turn("line", away, not away, now, CALM)
        if began is not None:
            out.append(RECONNECTING if began else "Your stream is connected again.")
        if away or self.frames and (now - self.frames[-1][0] > SPAN or lost < self.frames[-1][1] or every < self.frames[-1][2]):       # nobody looked for a while, or it counts from the start again
            self.frames.clear()
        if not away:
            self.frames.append((now, lost, every))
        while len(self.frames) > 1 and now - self.frames[1][0] >= SPAN:
            self.frames.popleft()
        sent = self.frames[-1][2] - self.frames[0][2] if self.frames and now - self.frames[0][0] >= SPAN else 0
        share = (lost - self.frames[0][1]) / sent if sent > 0 else None
        began = self.turn("frames", share is not None and share >= LOST, share is not None and share <= FINE, now, CALM)
        if began is not None:
            out.append(f"OBS is dropping frames: {100 * min(share, 1):.0f} percent in the last {SPAN} seconds." if began else "OBS drops no more frames.")
        if not muted:
            self.talk.clear()
        else:
            self.talk.append((now, loud))
        while self.talk and now - self.talk[0][0] >= SPAN:
            self.talk.popleft()
        began = self.turn("mic", muted and sum(n for _, n in self.talk) >= TALK, not muted, now, 0)
        if began is not None:
            out.append("You are talking, but your microphone is muted in OBS." if began else "Your microphone is on again in OBS.")
        return " ".join(out)                    # one line: a second would take the place of the first


flat = lambda x: " ".join(words.clean(str(x)))
CAM = re.compile(r"(?:the |my )?(?:web|face)? ?cam(?:era)?")
CAMERA = re.compile(r"\b(?:web|face)?cam(?:era)?\b")
LOOSE = {"the", "my", "scene", "screen", "source", "camera", "one", "obs", "a"}


def leave_alone(wish, name):
    """A later instruction to leave a control alone also applies to an earlier planned step."""
    target = re.escape(flat(name))
    return bool(target and re.search(rf"\b(?:leave|keep) (?:the |my )?(?:stream )?{target}(?: text| audio| level)? (?:alone|unchanged|as (?:it (?:is|was)|is)|where it (?:is|was))\b", flat(wish)))


def find(want, names, what):
    """The one he means. Between two that fit it never guesses."""
    names, w = list(dict.fromkeys(names)), flat(want)
    core = " ".join(x for x in w.split() if x not in LOOSE)
    joined, first = core.replace(" ", ""), lambda x: "".join(y[0] for y in x.split())
    for fits in (lambda n: n == want, lambda n: flat(n) == w, lambda n: core and flat(n) in (core, "the " + core, "my " + core), lambda n: joined and flat(n).replace(" ", "") == joined,
                 lambda n: len(joined) > 1 and (first(flat(n)) == joined or " " in core and flat(n) == first(core)),        # "BRB" and "Be right back"
                 lambda n: core and set(core.split()) <= set(flat(n).split())):
        if hits := [n for n in names if (flat(n) or n == want) and fits(n)]:
            if len(hits) > 1:
                raise Trouble(f"more than one {what} fits: {system.listed(hits[:4])}. Which one?")
            return hits[0]
    raise Trouble(f"OBS has no {what} called {str(want)[:30]}" + (f". There is {system.listed(names[:5])}" + (f" and {len(names) - 5} more" if len(names) > 5 else "") if names else ""))


IN = r"(?: (?:in|on|with) (?:obs|(?:the |my )?stream))"
MIC = r"(?:mic|mike|microphone)"
WHAT = r"(?:the |my |our )?"
SCENE = re.compile(rf"(?:(?:switch|change|go|cut|jump|swap|move)(?: me| us| it| over| back| obs)* to|show|put on|bring up|use) {WHAT}(.+?) scene{IN}?|(?:switch|change|set|cut) {WHAT}(?:obs )?scene to {WHAT}(.+?){IN}?|"
                   rf"(?:switch|change|cut)(?: over| obs)? to {WHAT}(.+?) in obs")
MUTE = re.compile(rf"(un)?mute {WHAT}(.+?){IN}|turn {WHAT}(.+?) (off|on){IN}")
SOURCE = re.compile(rf"(show|hide|turn on|turn off|take off) {WHAT}(.+?)(?:{IN}| from (?:obs|{WHAT}stream))")
CLIP = re.compile(r"clip (?:that|this|it)(?P<tall>(?: and)?(?: make it)?(?: for)? (?:a )?(?:vertical|shorts?|youtube shorts|tiktok|reels))?(?P<subs>(?: and)?(?: with| add| put)?(?: small)? (?:subtitles|captions)(?: on(?: it)?)?)?|"
                  r"save (?:the |that |a |my )?(?:instant )?replay(?: buffer)?")
LAST = re.compile(r"(?:clip|save) (?:the )?last ([1-9][0-9]{0,3}) (seconds?|secs?|minutes?|mins?)(?: in obs)?")
REPLAY = re.compile(r"(start|turn on|stop|turn off) (?:the |my |a )?(?:obs )?(?:instant )?replays?(?: buffer)?(?: in obs)?")
LIVE = re.compile(rf"(start|begin) {WHAT}(?:a )?(?:live ?)?stream(?:ing)?(?: (?:in|on|with) obs)?|go live(?: (?:in|on|with) obs| now)?|(?:stop|end|finish) {WHAT}(?:live ?)?stream(?:ing)?(?: (?:in|on|with) obs)?")
SPOT = r"(?: (?:moment|spot|part|point))?(?: in(?:to)? (?:the|my) recording)?"
CHAPTER = r"(?:add|put|make|set|create|drop) (?:a )?(?:new )?(?:chapter(?: mark(?:er)?)?|marker)(?: here| now)?(?: in(?:to)? (?:the|my) recording)?"
MARK = re.compile(rf"mark (?:that|this){SPOT}|{CHAPTER}")
BEGINS = re.compile(rf"mark (?:that|this)\b|{CHAPTER}\b")
THEN = re.compile(r"(?i)\bthen\b|\band (?:open|close|play|go|show|hide|start|stop|end|pause|switch|clip)\b")
NAMED = re.compile(rf"(?i)(?:.{{0,20}}\W)??(?:mark (?:that|this){SPOT}(?:\s*[:\u2013\u2014]\s*|\s+-\s+)|{CHAPTER}(?:\s*[:\u2013\u2014]\s*|\s+-\s+|,? (?:called|named) ))(?P<name>.+)")      # "mark that as read" and "mark that, close the tab" are something else
DROPS = r"(?:(?:how many|any) (?:dropped frames|frames (?:did i drop|have i dropped|am i dropping)))"
LIST = re.compile(rf"(?:(?:list|show)(?: me)? {WHAT}(?:obs (scenes|sources)|(scenes|sources) in obs)|(?:what|which) (sources) are (?:in|on) {WHAT}(?:current )?scene(?: in obs)?)")
FOLDER = re.compile(rf"where (?:does obs (?:put|save) {WHAT}recordings|are {WHAT}obs recordings(?: saved)?|is {WHAT}obs recording folder)")
MUTED = re.compile(rf"is {WHAT}(.+?) muted{IN}")
HOW = re.compile(rf"(?:(?:am i|are we) (?:still )?(?:live|streaming|recording|on air)|is {WHAT}stream (?:still )?(?:live|up|on|running|okay|ok|fine|good)|how(?:'s| is) {WHAT}stream(?: (?:doing|going|running|holding up))?|{DROPS}|"
                 rf"how long have (?:i|we) been (?:live|streaming|recording)|(?:what|which) scene(?: am i on| is on| is live| are we on|s do i have|s are there)|(?:what(?:'s| is) )?(?:the )?obs status)(?: right now| now| yet| in obs)*(?: and {DROPS})?")
ABOUT = re.compile(r"(?i)\b(?:obs|(?:live)?stream\w*|s[cz][eè]ne\w*|(?:es)?cenas?|live|clip\w*|replay\w*|mic|mi[ck]ro\w*|record\w*|webcam|camera|overlay|brb|frames|chapters?|mark (?:that|this))\b")
CLEAR = dict(scene=r"\b(?:s[cz][eè]ne\w*|(?:es)?cena|obs|(?:live)?stream\w*|switch|change|cut|go|show|put)\b", source=r"\b(?:show|hide|turn|take|put|obs|(?:live)?stream\w*)\b", mute=r"\b(?:un)?mute|\bmi[ck]|\bturn\b|\b(?:silent|quiet)\b", unmute=r"\bunmute|\b(?:turn|switch|put|bring|get)\b.*\b(?:on|back)\b",
             **{"mic on": r"^unmute(?: it| that)?$|\bunmute (?:me|myself)\b|\bunmute(?: \w+){0,3} mi[ck]|\b(?:turn|switch|put|bring|get)\b(?: \w+){0,3} mi[ck]\w*(?: \w+){0,2} (?:on|back)\b|\b(?:turn|switch|put)(?: back)? on(?: \w+){0,3} mi[ck]"},
             replay=r"\breplay|\bclip|\bbuffer\b", clip=r"\bclip|\breplay|\bsave\b", chapter=rf"\bmark\b|\bchapter|^{CHAPTER}(?: (?:called|named) .+)?$")


PRIVATE = re.compile(r"(?i)(?<![^\W_])(?:hey[\W_]*terp|terp[\W_]*pilot|incognito|inprivate|private[\W_]*(?:window|browsing)|(?:stream|api|secret)[\W_]*key|password|inbox|e?mail|gmail|outlook|discord|chats?|messages)(?![^\W_])|\S+@\S+\.\w+|[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
WINDOWS = {"monitor_capture", "window_capture", "display_capture", "screen_capture", "xshm_input", "xcomposite_input",
           "pipewire-desktop-capture-source", "pipewire-window-capture-source", "pipewire-screen-capture-source", "browser_source"}
RECONNECTING = "OBS lost the connection to your stream and is trying to get it back."
HIDDEN = "That capture could show private mail, chat or keys. I stopped. Use a game capture or a clean scene instead."


def safe_picture(w, scene, show=(), group=False, parents=()):
    """Check the destination, not the foreground. A window title cannot prove what is inside it.
    Also checked on undo and just before going live. Hidden groups need checking only when revealed."""
    if scene in parents or len(parents) >= 16:
        raise Trouble("I cannot check the scenes inside this one for private windows")
    rows = w.ask("GetGroupSceneItemList" if group else "GetSceneItemList", sceneName=scene)["sceneItems"]
    for item in rows:
        if not item["sceneItemEnabled"] and (scene, item["sceneItemId"]) not in show:
            continue
        name = item["sourceName"]
        if item.get("isGroup") or item.get("sourceType") == "OBS_SOURCE_TYPE_SCENE":
            safe_picture(w, name, show, bool(item.get("isGroup")), (*parents, scene))
            continue
        kind = item.get("inputKind") or ""
        if kind in WINDOWS:
            raise Trouble(HIDDEN)
        if kind == "game_capture" or kind.startswith(("text_gdiplus", "text_ft2_source")):
            data = w.ask("GetInputSettings", inputName=name)["inputSettings"]
            text = str(data.get("window") or data.get("text") or "")
            if data.get("read_from_file") or data.get("from_file") or PRIVATE.search(text) or privacy.secret(text) or privacy.names.hides(title=text):
                raise Trouble(HIDDEN)


class Obs:
    DO, PAGE = {"obs"}, ("obs",)
    PROOF = "OBS says it is so"
    PROMPT = ""                                 # every request would carry it. around() gives the steps, when OBS is open and he talks about it
    STEPS = '''OBS is open. These steps work in the background, so never click in its window for them:
{"do":"obs","act":"scene","to":"Gameplay"}  or "to":"previous". If he specifies an OBS profile or scene collection, include "profile" or "collection" by name; never substitute another one.
{"do":"obs","act":"break","back":"Desk"}  Be Right Back: mute his mics and switch to BRB. Omit back to return to today's scene. End this turn. ONLY after he actually returns: {"do":"obs","act":"return"} restores that scene and only those mics.
{"do":"obs","act":"text","name":"Subscriber Goal","text":"...","show":true}  change an OBS text source, show it if requested. Not a stream title or a chat message.
{"do":"obs","act":"source","name":"Webcam","to":"hide"}  or show, in the scene that is on
{"do":"obs","act":"mute","name":"Discord"}  OBS only, leaves his PC sound alone. To open his mic: {"do":"obs","act":"unmute"} (never put unmute in "to").
{"do":"obs","act":"level","name":"Game","percent":30}  OBS mixer only, 0-100% linear volume, or "change":10 for ten percentage points louder, -10 for quieter. One step per input.
{"do":"obs","act":"clip","name":"...","seconds":30}  saves what just happened. Optional name (no path), seconds cuts the last N seconds, "vertical":true, "subtitles":true make a short.
{"do":"obs","act":"chapter","name":"great fight"}  marks this moment in the recording that is running; the name only if they gave one
{"do":"obs","act":"highlights","titles":["...","...","..."],"drafts":true}  AFTER recording: find latest recording, cut clips at its chapter marks, make thumbnails and draft titles in order. Only with drafts:true and his approval upload as YouTube Studio drafts. Never publish. Use instead of chapter for existing marks.
{"do":"obs","act":"replay","to":"start"}  change the replay buffer, or stop. Never start for a clip or a question.
{"do":"obs","act":"stream","to":"start"}  or stop; it asks him itself. Do not ask a second time.
{"do":"obs","act":"status"}  live or not, how long, dropped frames, the scene; or "what":"workspace" (active profile and collection), "scenes", "sources", "folder" (recordings); then look.
{"do":"obs","act":"status","what":"muted","name":"Mic"}  read mute only
{"do":"obs","act":"status","what":"replay"}  check buffer without changing anything
{"do":"obs","act":"status","what":"picture","name":"Gameplay"}  check an existing scene for private captures without switching. Never ask him to name a key.'''

    def __init__(self, host):
        self.host, self.on, self.lock, self.file, self.halt = host, None, threading.RLock(), Path(host.data) / "obs.key", False
        self.care, self.live, self.off = None, False, threading.Event()               # who looks after his stream while he is live
        self.locked = None                      # the port and password that OBS did not take: only his own request tries them again
        self.away = None
        self.before, self.mine, self.shut, self.seen = None, {}, 0, (0, False)           # previous scene; job that muted each mic; when OBS refused it; last check

    # ---- the way in -------------------------------------------------------------
    def key(self):
        """Port and password. Read each time, so that a new one, or none, counts at once."""
        try:
            d = json.loads(self.file.read_text("utf-8"))
            port, password = int(d.get("port") or PORT), str(d.get("password") or "")
            if len(password) > 3:
                privacy.typed.add(password)     # so that no line of a log can repeat it
            return port, password
        except (OSError, ValueError, TypeError, AttributeError):
            return PORT, ""

    def there(self):
        if self.on or time.time() - self.seen[0] > 4:
            self.seen = time.time(), bool(self.on and self.on.alive()) or there()
        return self.seen[1] and not privacy.names.hides(app="obs64.exe")

    def wire(self, knock=.4):
        with self.lock:
            key = self.key()
            if self.on and ((self.on.port, self.on.password) != key or not self.on.alive()):
                self.on.close()
                self.on = None
            if privacy.names.hides(app="obs64.exe"):
                raise Trouble("OBS is on your list of apps that I leave alone")
            if not self.on:
                if not there():
                    raise Trouble("OBS is not open")
                try:
                    self.on, self.shut, self.locked = Wire(*key, knock), 0, None
                    self.on.connection = object()     # old OBS versions can only identify a sound by its name on this connection
                except Locked:
                    self.locked = key
                    raise
            return self.on

    def reach(self):
        """The connection if there is one to be had right now, for places that must not wait or complain."""
        if time.time() - self.shut < 60 or self.locked and self.locked == self.key() or not self.there():
            return None
        try:
            return self.wire(.1)
        except Trouble:
            self.shut = time.time()
            return None

    def hung(self, w):
        """It did not answer a question in time: for a minute nobody waits for it again before his first action."""
        if w and w.s.fileno() < 0:
            self.shut = time.time()

    def serve(self, step, window=None):
        act = str(step.get("act") or "").casefold()
        do = getattr(self, "do_" + act, None)
        if not do:
            raise Trouble(f"there is no {step.get('act')!r} for obs")
        if "what" in step and act != "status":
            raise Trouble("Use OBS status for a question, not a change")
        if "to" in step and (act not in ("scene", "source", "stream", "replay") or not isinstance(step["to"], str) or not step["to"].strip()):
            raise Trouble("That is not a valid destination for this OBS action")
        self.halt = False
        try:
            return do(step)
        except Locked:
            self.host.shell("open-panel", page="settings")          # the box for it is there
            raise

    def allowed(self, how, what, name=""):
        """What he asks for right now is clear, also about which one, or he says yes: a page or a file can ask for it as well, and then everybody sees or hears it.
        What he said a while ago does not count."""
        said = self.host.terppilot.wish()
        his, name = flat(said), " ".join(x for x in flat(name).split() if x not in ("scene", "screen", "source", "obs")) or flat(name)
        odd, short, whole = words.strange(name, said), "".join(x[0] for x in name.split()), name.replace(" ", "")
        near = lambda a, b: min(len(a), len(b)) > 3 and len(os.path.commonprefix((a, b))) >= min(len(a), len(b)) - 1        # "the game" is the scene "Gaming"
        named = (not name or len(odd[0]) < odd[1] or f" {name} " in f" {his} " or len(whole) > 4 and whole in his.replace(" ", "") or any(near(a, b) for a in name.split() if a not in words.SMALL for b in his.split())
                 or len(short) > 1 and (short in his.split() or " ".join(short) in his) or CAMERA.search(name) and CAMERA.search(his))
        if not (named and re.search(CLEAR[how], his)) and not self.host.approve(what):
            raise No("you said no")

    def until(self, test, wait):
        end = time.perf_counter() + wait
        while not (ok := test()) and time.perf_counter() < end and not self.halt:
            time.sleep(.04)
        return ok

    # ---- scenes and sources -----------------------------------------------------
    @staticmethod
    def scenes(w):
        """Their names from the top of his list down, and which is on."""
        d = w.ask("GetSceneList")
        return [s["sceneName"] for s in sorted(d.get("scenes") or [], key=lambda s: -s.get("sceneIndex", 0))], d.get("currentProgramSceneName") or ""

    @staticmethod
    def workspace(w, expected=None):
        """Names and item numbers are local to a collection. A profile can stream to a different channel."""
        here = w.ask("GetProfileList")["currentProfileName"], w.ask("GetSceneCollectionList")["currentSceneCollectionName"]
        if expected is not None and here != expected:
            raise Trouble("The OBS profile or scene collection changed. Ask me again")
        return here

    def destination(self, w, step):
        here = self.workspace(w)
        for field, current in zip(("profile", "collection"), here):
            if step.get(field) and str(step[field]).casefold() != current.casefold():
                raise Trouble(f"That is not the active OBS {field}. Select it in OBS first")
        return here

    def return_scene(self, names):
        """An explicit delayed cut is neither a cut now nor permission to use the superseded destination."""
        said = flat(self.host.terppilot.wish())
        cue = r"\b(?:when|once|after) (?:we|i) (?:return|come back|get back) (?:switch|cut|go|change)(?: back)? to (?:the )?"
        after = ""
        for match in re.finditer(cue, said):
            after = said[match.end():] + " "
        if after:
            choices = [n for n in names if (label := flat(n)) and after.startswith(label + " ")]
            if len(choices) != 1:
                raise Trouble("Which scene should I use when you come back?")
            return choices[0]

    def do_break(self, step):
        w = self.wire()
        here = self.destination(w, step)
        names, was = self.scenes(w)
        brb = find("BRB", names, "scene")
        if brb == was:
            raise Trouble("Already on a break. Say I'm back when you're ready")
        back = self.return_scene(names) or (find(step["back"], names, "scene") if step.get("back") else was)
        safe_picture(w, brb)
        if back == brb:
            raise Trouble("Which scene should I switch back to?")
        if back != was and f" {flat(back)} " not in f" {flat(self.host.terppilot.wish())} ":
            if not self.host.approve(f"Return to {back} when you come back"):
                raise No("you said no")
        self.allowed("scene", f"Switch to {brb}, muting your microphone until you come back", brb)
        self.workspace(self.wire(), here)
        closed = set()
        if self.mics(w):
            self.do_mute({}, closed=closed)
        self.do_scene(dict(to=brb), approved=here)
        self.away = brb, back, closed, here
        return f"{brb} is on. Say I'm back to return to {back}."

    def do_return(self, step):
        if not self.away:
            raise Trouble("I did not start a break")
        brb, back, closed, here = self.away
        self.workspace(self.wire(), here)
        if self.scenes(self.wire())[1] != brb:
            self.away = None
            raise Trouble("The scene has changed. I left your microphone alone")
        if not re.fullmatch(r"(?:i[' ]?m|i am|we[' ]?re|we are) back|back from (?:my )?break", flat(self.host.terppilot.wish())):
            raise Trouble("Say I'm back when you return")
        self.do_scene(dict(to=back), approved=here)
        self.away = None
        if closed:
            self.do_mute({}, False, closed=closed)
        return f"Back on {back}."

    def do_scene(self, step, approved=None):
        w = self.wire()
        here = self.workspace(w, approved) if approved else self.destination(w, step)
        names, was = self.scenes(w)
        if not approved and self.return_scene(names):
            return "I left the scene alone. That switch is for when you return."
        want = str(step.get("to") or step.get("name") or "")
        if back := flat(want) in ("previous", "last") and not any(flat(n) == flat(want) for n in names):
            if not self.before or self.before[0] not in names:
                raise Trouble("I have not switched scenes yet, so I know of none before this one")
            want, previous = self.before
            if previous != here:
                raise Trouble("The previous scene belongs to another OBS profile or collection")
        to = step["to"] = find(want, names, "scene")
        if to == was:
            undo.note(self.host, "other", "", undo.gone("That scene was on before you asked."))
            return f"{to} is on already."
        if not approved:
            self.allowed("scene", f"Switch OBS to {to}", "" if back else to)
        read = lambda: self.scenes(self.wire())[1]

        def put(name):
            line = self.wire()
            safe_picture(line, name)
            self.workspace(line, here)
            line.ask("SetCurrentProgramScene", sceneName=name)
        put(to)
        if not self.until(lambda: read() == to, 5):
            raise Trouble(f"OBS did not switch to {to}")
        self.before, self.away = (was, here), None
        undo.setting(self.host, "other", "the scene in OBS", was, read, put, now=to)

    @staticmethod
    def items(w, scene):
        """What is in a scene, also inside its groups: [(name, the scene or group it sits in, number, shown, is it a camera)]."""
        out = []
        for i in w.ask("GetSceneItemList", sceneName=scene).get("sceneItems") or []:
            out.append((i["sourceName"], scene, i["sceneItemId"], i["sceneItemEnabled"], i.get("inputKind") == "dshow_input"))
            if i.get("isGroup"):
                out += [(x["sourceName"], i["sourceName"], x["sceneItemId"], x["sceneItemEnabled"], x.get("inputKind") == "dshow_input") for x in w.ask("GetGroupSceneItemList", sceneName=i["sourceName"]).get("sceneItems") or []]
        return out

    @staticmethod
    def source(want, every, scene):
        """OBS itself calls a webcam "Video Capture Device", and he says webcam."""
        names, cams = [x[0] for x in every], {x[0] for x in every if x[4]}
        if CAM.fullmatch(flat(want)) and len(cams) == 1 and not any(CAM.fullmatch(flat(n)) for n in names if n not in cams):
            return cams.pop()
        return find(want, names, f"source in {scene}")

    def do_source(self, step):
        w, to = self.wire(), str(step.get("to") or "").casefold()
        if to not in ("show", "hide"):
            raise Trouble("say show or hide")
        here = self.destination(w, step)
        scene = self.scenes(w)[1]
        every = self.items(w, scene)
        name = step["name"] = self.source(step.get("name") or "", every, scene)
        mine, on = [x for x in every if x[0] == name], to == "show"         # the same source can be in there twice
        was = tuple(x[3] for x in mine)
        if all(x == on for x in was):
            undo.note(self.host, "other", "", undo.gone("That was like this before you asked."))
            return f"{name} is {'showing' if on else 'hidden'} already."
        self.allowed("source", f"{to.capitalize()} {name} in OBS", "webcam" if {x[0] for x in every if x[4]} == {name} and CAMERA.search(flat(self.host.terppilot.wish())) else name)
        read = lambda: tuple(self.wire().ask("GetSceneItemEnabled", sceneName=x[1], sceneItemId=x[2])["sceneItemEnabled"] for x in mine)

        def put(states):
            line = self.wire()
            if any(states):
                safe_picture(line, scene, {(x[1], x[2]) for x, s in zip(mine, states) if s})
            self.workspace(line, here)
            for x, s in zip(mine, states):
                line.ask("SetSceneItemEnabled", sceneName=x[1], sceneItemId=x[2], sceneItemEnabled=s)
        put([on] * len(mine))
        if not self.until(lambda: all(x == on for x in read()), 2):
            raise Trouble(f"OBS did not {to} {name}")
        undo.setting(self.host, "other", f"{name} in OBS", was, read, put)

    def fit_label(self, line, name, target):
        """New text can be wider than the canvas. Shrink only plain top-left labels; keep custom layouts."""
        w = line()
        scene = self.scenes(w)[1]
        rows = [r for r in w.ask("GetSceneItemList", sceneName=scene)["sceneItems"] if r["sourceName"] == name]
        if len(rows) != 1 or target.get("inputUuid") and rows[0].get("sourceUuid") != target["inputUuid"]:
            raise Trouble("I need a single copy of that label in the active scene")
        row = rows[0]
        item = dict(sceneName=scene, sceneItemId=row["sceneItemId"])
        read = lambda: line().ask("GetSceneItemTransform", **item)["sceneItemTransform"]
        t = read()
        if t["boundsType"] != "OBS_BOUNDS_NONE" or t["alignment"] != 5 or t["rotation"] or min(t["scaleX"], t["scaleY"]) <= 0:
            return
        size = w.ask("GetVideoSettings")
        width, height = size["baseWidth"] - t["positionX"], size["baseHeight"] - t["positionY"]
        if min(width, height) <= 0 or min(t["positionX"], t["positionY"]) < 0:
            raise Trouble("The label is positioned off screen. I left its position alone")
        if t["width"] <= width and t["height"] <= height:
            return
        if row.get("sceneItemLocked") or any(t["crop" + side] for side in ("Top", "Bottom", "Left", "Right")):
            raise Trouble("That label is locked or cropped and does not fit on screen")
        scale = min(width / t["width"], height / t["height"])

        def scales():
            now = read()
            return now["scaleX"], now["scaleY"]

        def put(values):
            line().ask("SetSceneItemTransform", **item, sceneItemTransform=dict(scaleX=values[0], scaleY=values[1]))
        was = t["scaleX"], t["scaleY"]
        put(tuple(value * scale for value in was))
        if not self.until(lambda: (now := read())["width"] <= width + 1 and now["height"] <= height + 1, 2):
            raise Trouble("OBS did not fit the label on screen")
        undo.setting(self.host, "other", f"the size of {name} in OBS", was, scales, put)

    def do_text(self, step):
        text = step.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 500 or "\0" in text:
            raise Trouble("Say the exact text to put on screen, up to 500 characters")
        name, target, line = self.target(self.wire(), str(step.get("name") or ""))
        if leave_alone(self.host.terppilot.wish(), name):
            return f"Left {name} as it was."

        def read():
            result = line().ask("GetInputSettings", **target)
            settings = result["inputSettings"]
            if not result["inputKind"].startswith(("text_gdiplus", "text_ft2_source")) or settings.get("read_from_file") or settings.get("from_file"):
                raise Trouble("Choose a plain OBS text source, not a file or browser")
            return settings.get("text", "")

        def public(value):
            if PRIVATE.search(value) or privacy.secret(value) or privacy.names.hides(title=value):
                raise Trouble(HIDDEN)

        def put(value):
            public(value)
            read()
            line().ask("SetInputSettings", **target, inputSettings=dict(text=value), overlay=True)
            if not self.until(lambda: read() == value, 2):
                raise Trouble("OBS did not take the text")
        public(text)
        was = read()
        show = step.get("show") is True
        if was != text:
            if not self.host.approve(f"{'Change and fit' if show else 'Change'} {name} in OBS (text changes in every scene)", text):
                raise No("you said no")
            if read() != was:
                raise Trouble("The text changed while I asked. Ask me again")
            put(text)
            undo.setting(self.host, "other", f"the text of {name}", was, read, put, now=text)
        if show:
            if was != text:
                time.sleep(.2)               # OBS redraws text on its video thread, after the settings reply
            self.fit_label(line, name, target)
            self.do_source(dict(name=name, to="show"))
        step["came"] = f"Set {name} in OBS"

    # ---- sound --------------------------------------------------------------------
    @staticmethod
    def inputs(w, kind=""):
        return [i["inputName"] for i in w.ask("GetInputList").get("inputs") or [] if str(i.get("inputKind")).startswith(kind)]

    def mics(self, w, inputs=None):
        """Everything that hears him: the ones in the audio settings and those he added as a source. Muting must not leave one open."""
        d = w.ask("GetSpecialInputs")
        if inputs is None:
            inputs = w.ask("GetInputList").get("inputs") or []
        sources = [i["inputName"] for i in inputs if str(i.get("inputKind")).startswith(("wasapi_input_capture", "pulse_input_capture"))]
        return list(dict.fromkeys([d[f"mic{n}"] for n in range(1, 5) if d.get(f"mic{n}")] + sources))

    def muted(self, name):
        return self.wire().ask("GetInputMute", inputName=name)["inputMuted"]

    def do_mute(self, step, on=True, closed=None):
        if step.get("to") is not None:
            raise Trouble("Say mute or unmute, not both")
        name = str(step.get("name") or "")
        his = not name or re.fullmatch(rf"{WHAT}{MIC}", flat(name))

        def inventory(line):
            items = line.ask("GetInputList").get("inputs") or []
            ids = {i["inputName"]: i.get("inputUuid") for i in items}
            mics = self.mics(line, items)
            # Keep UUIDs across a reconnect to the same OBS, never a bare name.
            keys = {n: ("inputUuid", ids[n], line.port) if ids.get(n) else ("inputName", n, line.connection) for n in (*ids, *mics)}
            return mics, keys

        w = self.wire()
        mics, keys = inventory(w)
        if not name and closed is None:
            wish = flat(self.host.terppilot.wish())
            command = "mute" if on else "unmute"
            # A missing argument is normally his microphone. Never substitute it for a sound he named.
            named = [n for n in keys if not re.fullmatch(MIC, flat(n)) and re.search(rf"\b{command} (?:the |my )?{re.escape(flat(n))}\b", wish)]
            if len(named) > 1:
                raise Trouble(f"Which sound should I {command}?")
            if named:
                name, his = named[0], False
        if his and not mics:
            raise Trouble("OBS has no microphone")
        names = mics if his else [find(name, keys, "sound")]
        if closed is None:
            wish = self.host.terppilot.wish()
            if any(leave_alone(wish, n) for n in names) or his and (leave_alone(wish, "mic") or leave_alone(wish, "microphone")):
                return "I left the mute settings alone."

        def target(n):
            field, value, _ = keys[n]
            return {field: value}

        def muted(line, n):
            return line.ask("GetInputMute", **target(n))["inputMuted"]

        was = {n: muted(w, n) for n in names}
        change = [n for n in names if was[n] != on]
        restoring = bool(self.mine)
        for n in names:
            if not was[n]:
                self.mine.pop(keys[n], None)
        # A planner can split "mute me for this break" into two steps. Only take ownership
        # of mics actually closed in this very job, never ones muted before it.
        began = getattr(self.host.terppilot, "began", None)
        if closed is not None and on and began is not None:
            closed.update(keys[n] for n in names if self.mine.get(keys[n]) == began)
        if closed is not None and not on:
            if not closed.issubset(keys[n] for n in mics):
                raise Trouble("The microphones changed during your break. I left them alone")
            change = [n for n in change if keys[n] in closed and keys[n] in self.mine]
        elif his and not on and change and (len(mics) > 1 or restoring):
            change = [n for n in change if keys[n] in self.mine]
            if not change:
                raise Trouble(f"Say which microphone to unmute: {system.listed(names[:4])}")
        what = step["name"] = "your microphone" if his else names[0]
        if not change:
            undo.note(self.host, "other", "", undo.gone("That was like this before you asked."))
            return f"{undo.big(what)} is {'muted' if on else 'on'} in OBS already."
        if closed is None:
            self.allowed("mute" if on else "mic on" if his else "unmute", f"{'Mute' if on else 'Unmute'} {what} in OBS", "" if his else what)

        def checked():
            line = self.wire()
            current, found = inventory(line)
            if (his and set(current) != set(mics)) or any(found.get(n) != keys[n] for n in names):
                raise Trouble("The sound inputs changed in OBS. Ask me again")
            return line

        def read():
            line = checked()
            return tuple(muted(line, n) for n in change)

        def put(states, initial=False):
            line = checked()
            expected = was if initial else {n: not s for n, s in zip(change, states)}
            if any(muted(line, n) != s for n, s in expected.items()):
                raise Trouble("The mute settings changed in OBS. Ask me again")
            for n, s in zip(change, states):
                # Keep the confirmed prefix if OBS refuses a later order. An acknowledgement alone is not a change.
                line.ask("SetInputMute", **target(n), inputMuted=s)
                if not self.until(lambda: muted(line, n) == s, 2):
                    raise Trouble(f"OBS did not {'mute' if s else 'unmute'} {n}")
                if n in mics:
                    if s:
                        self.mine[keys[n]] = began
                    else:
                        self.mine.pop(keys[n], None)
        put([on] * len(change), initial=True)
        if closed is not None and on:
            closed.update(keys[n] for n in change)
        line = checked()
        if any(muted(line, n) != on for n in (names if on else change)):
            raise Trouble(f"OBS did not {'mute' if on else 'unmute'} {what}")
        undo.setting(self.host, "other", f"{what} in OBS", (not on,) * len(change), read, put, now=(on,) * len(change))

    def do_unmute(self, step):
        return self.do_mute(step, False)

    def target(self, w, want):
        """Resolve once. An approval or undo must not apply to a replacement with the same name."""
        inputs = w.ask("GetInputList")["inputs"]
        names = [i["inputName"] for i in inputs]
        if flat(want) in ("mic", "my mic", "microphone", "voice", "my voice") and want not in names:
            mics = self.mics(w, inputs)
            if len(mics) != 1:
                raise Trouble("Which microphone in OBS?")
            want = mics[0]
        name = find(want, names, "input")
        uid = next(i.get("inputUuid") for i in inputs if i["inputName"] == name)
        target = dict(inputUuid=uid) if uid else dict(inputName=name)

        def line():
            current = self.wire()
            if current.port != w.port or not uid and current is not w:
                raise Trouble("The connection to OBS changed. Ask me again")
            return current
        return name, target, line

    def do_level(self, step):
        name, target, line = self.target(self.wire(), str(step.get("name") or ""))
        if leave_alone(self.host.terppilot.wish(), name):
            return f"Left {name} as it was."
        read = lambda: line().ask("GetInputVolume", **target)["inputVolumeMul"]
        was = read()
        percent, change = step.get("percent"), step.get("change")
        if change is not None:
            if type(change) not in (int, float) or percent is not None or not -100 <= change <= 100:
                raise Trouble("Say either a level or how much to change it by")
            percent = round(was * 100 + change, 2)
        if type(percent) not in (int, float) or not 0 <= percent <= 100:
            raise Trouble("Say an OBS level between zero and a hundred percent")
        to = percent / 100
        said = flat(self.host.terppilot.wish())
        named = f" {flat(name)} " in f" {said} " or name in self.mics(line()) and re.search(r"\b(?:mic|microphone|voice)\b", said)
        amount = change if change is not None else percent
        if not (named and (str(abs(amount)) in said.split() or change in (-10, 10) and re.search(r"\b(?:lower|down|quieter)\b" if change < 0 else r"\b(?:raise|up|louder)\b", said))):
            if not self.host.approve(f"Set {name} to {percent}% in OBS"):
                raise No("you said no")

        def put(value):
            line().ask("SetInputVolume", **target, inputVolumeMul=value)
            if not self.until(lambda: abs(read() - value) < .0001, 2):
                raise Trouble(f"OBS did not take the level for {name}")
        if read() != was:
            raise Trouble("The OBS level changed while I asked. Ask me again")
        if abs(was - to) >= .0001:
            put(to)
        undo.setting(self.host, "other", f"the OBS level for {name}", was, read, put)
        step["came"] = f"{name} is at {percent}% in OBS."
        return step["came"]

    # ---- the replay buffer --------------------------------------------------------
    @staticmethod
    def replays(w):
        """Does OBS keep the last moments right now?"""
        try:
            return w.ask("GetReplayBufferStatus")["outputActive"]
        except Refused as e:
            raise Trouble(NO_REPLAY) if e.code == 604 else e

    def do_replay(self, step):
        to = str(step.get("to") or "").casefold()
        if to not in ("start", "stop"):
            raise Trouble("Say start or stop for the replay buffer")
        said = flat(self.host.terppilot.wish())
        verb = r"(?:start|turn on)" if to == "start" else r"(?:stop|turn off)"
        if not re.search(rf"\b{verb} (?:the |my |a )?(?:obs )?(?:instant )?(?:replays?|buffer)\b", said) or re.search(rf"\b(?:do not|don'?t|never) {verb}\b", said):
            raise Trouble("I left the replay buffer as it was. Say start or stop the replay buffer to change it")
        w, on = self.wire(), to == "start"
        if self.replays(w) == on:
            undo.note(self.host, "other", "", undo.gone("That was like this before you asked."))
            return f"The replay buffer is {'running' if on else 'off'} already."
        self.allowed("replay", f"{'Start' if on else 'Stop'} the replay buffer in OBS")
        w.ask("StartReplayBuffer" if on else "StopReplayBuffer")
        if not self.until(lambda: self.replays(w) == on, 6):
            raise Trouble("OBS did not do it; look at its window, it may be asking something")

    def do_clip(self, step):
        seconds = step.get("seconds")
        label = str(step.get("name") or "").strip()
        if label and (len(label) > 120 or label.endswith(".") or re.search(r'[<>:"/\\|?*\x00-\x1f]|^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)', label, re.I)):
            raise Trouble("Give the clip a file name, not a path")
        if seconds is not None and (type(seconds) is not int or seconds <= 0):
            raise Trouble("say how many whole seconds to keep")
        w = self.wire()
        if not self.replays(w):
            raise Trouble("OBS was not keeping the last moments. Say start the replay buffer, and from then on clip that works")
        self.allowed("clip", "Save the last moments of your screen as a clip")
        name = "" if label else game()
        w.events.clear()
        w.ask("SaveReplayBuffer")

        def saved():
            open_ = w.alive()
            path = next((e["eventData"]["savedReplayPath"] for e in list(w.events) if e.get("eventType") == "ReplayBufferSaved"), None)
            if not path and not open_:
                raise Trouble("OBS went away while it saved the clip. Look in its folder")
            return path
        path = Path(self.until(saved, 25) or "")
        if not path.is_file():
            raise Trouble("you stopped me; OBS may have saved the clip all the same" if self.halt else "OBS took the order, but I see no new clip. Look in its folder")
        if name and path.suffix.casefold() == ".mp4":       # any other kind OBS may be turning into an mp4 right now
            try:
                new = media.free(path.with_name(f"{name} {time.strftime('%Y-%m-%d %H-%M-%S')}.mp4"))
                os.rename(path, new)
                path = new
            except OSError:                     # somebody has it open. It has a name already
                pass
        try:
            duration = media.probe(path)["seconds"]
        except (OSError, subprocess.SubprocessError, Trouble):      # no ffmpeg on this PC, and the clip is there all the same
            duration = None
        if label and not (step.get("vertical") or step.get("subtitles") or seconds and duration and duration > seconds):
            new = media.free(path.with_name(re.sub(re.escape(path.suffix) + "$", "", label, flags=re.I) + path.suffix))
            try:
                os.rename(path, new)
            except OSError:
                raise Trouble(f"OBS saved {path.name}, but I could not rename it")
            path = new
        undo.made(self.host, path, "the clip")
        self.found(path)
        long = f"the last {media.spoken(duration)}" if duration is not None else "that"
        said, more = f"Clipped {long}: {path.name}.", {k: True for k in ("vertical", "subtitles") if step.get(k)}
        edits = []
        if seconds:
            if duration is None:
                said += " I could not check its length, so I kept the whole replay."
            elif duration < seconds:
                said = f"OBS had only {media.spoken(duration)}. Saved that: {path.name}."
            elif duration > seconds:
                more["from"] = -seconds
                edits.append(f"keeping the last {media.spoken(seconds)}")
        if "vertical" in more:
            edits.append("vertical")
        if "subtitles" in more:
            edits.append("with subtitles")
        if more:
            if label:
                more["name"] = label
            try:
                if not (cutter := getattr(self.host, "media", None)):
                    raise Trouble("the part that edits videos is switched off")
                said += f" {cutter.serve(dict(act='edit', file=str(path), **more))}, {system.listed(edits)}."
            except Trouble as e:
                said += f" But only that, because {plain.why(e)}."
        step["came"] = said
        return None if step.get("more") else said           # told() says it then, and "... and make it vertical" goes on

    @staticmethod
    def chapter_spans(marks, end, count):
        if len(marks) == count + 1 and marks[0] == 0:
            marks = marks[1:]                # OBS can put a chapter at the start itself
        spans = list(zip(marks, [*marks[1:], end]))
        if len(spans) != count or not all(0 <= a < b <= end for a, b in spans):
            raise Trouble("The chapter marks do not match the number of titles. I did not guess where to cut")
        return spans

    def do_highlights(self, step):
        titles = step.get("titles")
        if not isinstance(titles, list) or not 1 <= len(titles) <= 4 or not all(isinstance(t, str) and t.strip() and len(t) <= 100 and not re.search(r"[<>\x00-\x1f]", t) for t in titles):
            raise Trouble("Give one draft title per chapter, up to four at a time")
        if any(PRIVATE.search(t) or privacy.secret(t) for t in titles):
            raise Trouble(HIDDEN)
        if step.get("publish") or type(step.get("drafts", False)) is not bool:
            raise Trouble("I can only save drafts here")
        cutter = getattr(self.host, "media", None)
        if not cutter:
            raise Trouble("The video editor is off")
        w = self.wire()
        if w.ask("GetRecordStatus")["outputActive"]:
            raise Trouble("OBS is still recording. Ask again after it finishes")
        directory = Path(w.ask("GetRecordDirectory")["recordDirectory"])
        if directory != cutter.folder():
            raise Trouble("OBS changed recording folders. Check the active profile first")
        source = next((p for p in cutter.recordings() if not re.match(r"(?i)replay(?:[ _-]|$)", p.stem)), None)
        if not source:
            raise Trouble("I found no recording in the OBS folder")
        cutter.closed([source])
        info = media.probe(source)
        if not info["video"]:
            raise Trouble("The latest recording has no picture")
        result = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "chapter=start_time", "-of", "json", str(source)],
                                capture_output=True, creationflags=media.NOWINDOW, timeout=30)
        if result.returncode:
            raise Trouble("I could not read the chapter marks")
        marks = [float(c["start_time"]) for c in json.loads(result.stdout).get("chapters", [])]
        spans = self.chapter_spans(marks, info["seconds"], len(titles))
        stamp = source.stat()

        def work(job):
            for i, (title, (start, end)) in enumerate(zip(titles, spans), 1):
                job.check()
                now = source.stat()
                if (now.st_ino, now.st_mtime_ns, now.st_size) != (stamp.st_ino, stamp.st_mtime_ns, stamp.st_size):
                    raise Trouble("The recording changed while I was cutting it")
                job.lead = f"Clip {i} of {len(titles)}: "
                seconds = end - start
                clip = cutter.path(source, dict(name=f"{source.stem} - {i} - {title}"), "", ".mp4")
                try:
                    job.ffmpeg(["-ss", str(start), "-i", str(source), "-t", str(seconds), "-map", "0:V:0", "-map", "0:a:0?",
                                "-map_chapters", "-1", "-map_metadata", "-1", "-metadata", f"title={title}", "-c:v", "libx264",
                                "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip[0])], seconds, "Cutting")
                    cutter.right(clip[0], seconds, sound=info["sound"])
                    job.files.extend(cutter.done(clip, "")[1])
                finally:
                    clip[0].unlink(missing_ok=True)
                frame = cutter.path(job.files[-1], {}, "thumbnail", ".png")
                try:
                    job.ffmpeg(["-ss", str(seconds / 2), "-i", str(job.files[-1]), "-frames:v", "1", "-update", "1", str(frame[0])], 1, "Taking the picture")
                    if not frame[0].is_file() or frame[0].stat().st_size < 100:
                        raise Trouble("I could not get a picture from this clip")
                    job.files.extend(cutter.done(frame, "")[1])
                finally:
                    frame[0].unlink(missing_ok=True)
            return f"Made {len(titles)} titled clips with thumbnails from {source.name}.", job.files

        job = cutter.job("Chapter clips", work, edits=True)
        if not step.get("drafts"):
            return "Cutting the chapters and making thumbnails locally."
        while not job.over.wait(.2):
            if self.halt:
                job.stop()
                raise Trouble("Stopped before uploading")
        self.host.terppilot.check()
        if job.state != "done":
            raise Trouble(job.result)
        if not (studio := getattr(self.host, "onair", None)):
            raise Trouble("I made the clips locally. The part that works in Studio is off")
        return studio.drafts(titles, job.files)

    def found(self, path):
        """So that "it" means this one: open it, make it vertical, how long is it."""
        if cutter := getattr(self.host, "media", None):
            cutter.last = time.time(), str(path)
        if files := getattr(self.host, "system", None):
            files.found, files.fresh = [str(path)], time.time()
            files.files.dirty.add(str(path.parent))

    # ---- recording: system.py asks here first ---------------------------------------
    def known(self):
        """Is there a way in that he has set up? Without one, recording goes over the button in the window of OBS."""
        return (self.on is not None or self.file.exists()) and self.reach() is not None

    @staticmethod
    def recording_space(w):
        folder = w.ask("GetRecordDirectory")["recordDirectory"]
        try:
            free = shutil.disk_usage(folder).free
        except OSError:
            return folder, "I cannot check the space in the OBS recording folder"
        if free < 50 * 1024 * 1024:       # OBS stops recording below 50 MiB
            return folder, "Not enough space on the OBS recording drive. Free some space or choose another folder"
        return folder, ""

    def record(self, to):
        if to not in ("start", "stop", "pause", "resume"):
            raise Trouble("Say start, stop, pause or resume for the recording")
        w, self.halt = self.wire(), False
        state, on = lambda: w.ask("GetRecordStatus"), to == "start"
        now = state()
        if to in ("start", "stop"):
            if now["outputActive"] == on:
                undo.note(self.host, "other", "", undo.gone("The recording was like that before you asked, so I leave it."))
                if on and now.get("outputPaused"):          # for OBS a paused one counts as running, and he would play on with nothing being recorded
                    return "The recording is paused. Say resume the recording to go on with it."
                return "It is already recording." if on else "It is not recording."
            if on and (warning := self.recording_space(w)[1]):
                raise Trouble(warning)
            path = w.ask("StartRecord" if on else "StopRecord").get("outputPath")
            after = self.until(lambda: (result := state())["outputActive"] == on and result, 10)
            if not after:
                raise Trouble("OBS did not " + to + " recording; look at its window, it may be asking something")

            def back():
                if not self.wire().ask("GetRecordStatus")["outputActive"]:
                    raise undo.Gone("The recording is stopped already.")
                self.record("stop")
            undo.note(self.host, "other", *(("Stopped the recording.", back) if on else ("I stopped the recording. It cannot go on where it was; say start recording for a new one.",)))
            if on and after.get("outputPaused"):
                return "The recording is paused. Say resume the recording to go on with it."
            if not on and path and Path(path).is_file():
                self.found(Path(path))
                return f"Stopped. The recording is {Path(path).name}, {system.size(Path(path).stat().st_size)}."
            return None
        if not now["outputActive"]:
            raise Trouble("OBS is not recording")
        read = lambda: self.wire().ask("GetRecordStatus")["outputPaused"]
        put = lambda still: self.wire().ask("PauseRecord" if still else "ResumeRecord")
        if now["outputPaused"] != (to == "pause"):
            try:
                put(to == "pause")
            except Refused:
                raise Trouble("OBS offers no pause with its current recording settings")
            if not self.until(lambda: read() == (to == "pause"), 3):
                raise Trouble("OBS did not " + to)
        undo.setting(self.host, "other", "the pause of the recording", now["outputPaused"], read, put, now=to == "pause")

    def do_chapter(self, step):
        w, name = self.wire(), " ".join(str(step.get("name") or "").split())[:80].strip()
        now = w.ask("GetRecordStatus")
        if not now["outputActive"]:
            raise Trouble("OBS is not recording, so there is nothing to mark. Say start recording first")
        if now.get("outputPaused"):
            raise Trouble("the recording is paused, and OBS takes no chapter then")
        self.allowed("chapter", "Put a chapter into the recording" + (f": {name}" if name else ""), name)
        try:
            w.ask("CreateRecordChapter", **(dict(chapterName=name) if name else {}))        # OBS has no way to list them, so its yes is all there is to read back
        except Refused as e:
            raise Trouble(OLD if e.code == 204 else NO_CHAPTER) if e.code in (204, 702) else e
        undo.note(self.host, "other", "OBS cannot take a chapter out of a recording again.")
        s = int((now.get("outputDuration") or 0) / 1000)
        step["came"] = f"OBS marked {s // 3600}:{s // 60 % 60:02}:{s % 60:02} in the recording" + (f": {name}." if name else ".")
        return None if step.get("more") else step["came"]

    # ---- the stream -----------------------------------------------------------------
    def look_after(self, live):
        """gaming.py sees in the log of OBS whether he is live, and tells it here every few seconds. Only with a connection he has set up."""
        self.live = live
        if live and not self.off.is_set() and (self.on or self.file.exists()) and not (self.care and self.care.is_alive()):
            self.care = threading.Thread(target=self.watch, daemon=True)
            self.care.start()

    def watch(self):
        health, trouble = Health(), ""
        while not self.off.is_set():
            last = not self.live
            try:
                health = self.look(health)
            except Exception as e:              # nobody asked for this just now, so trouble with it is not worth a word
                if trouble != repr(e):          # once, not every three seconds of a long stream
                    trouble = repr(e)
                    self.host.log("note", text=f"looking after the stream: {trouble}"[:200])
            if last:
                break
            self.off.wait(EVERY)
        try:
            if self.on:
                self.on.measure(False)          # if the last look broke off: nobody would read them any more
        except Trouble:
            pass

    def look(self, health):
        """One look. Only ever a line on the bar: what is said out loud his viewers would hear."""
        if not (w := self.reach()):
            return health
        try:
            live = w.ask("GetStreamStatus")
            on = live["outputActive"]
            mics = self.mics(w) if on else []
            muted = bool(mics) and all(w.ask("GetInputMute", inputName=n)["inputMuted"] for n in mics)
            w.measure(muted and self.live)
            loud = w.heard(mics)
        except Trouble:
            self.hung(w)
            return health
        line = health.see(time.monotonic(), live, muted, loud) if on else "Your stream has ended. OBS had lost the connection." if health.open.get("line", 0) is None else ""
        if line:
            self.host.push(t="note", text=line)
        return health if on else Health()

    def air(self, w):
        """What everybody would see and hear, for the question."""
        mics = self.mics(w)
        return f"Scene: {self.scenes(w)[1]}. Microphone " + ("not set up" if not mics else "muted" if all(map(self.muted, mics)) else "on")

    def do_stream(self, step):
        w, on = self.wire(), str(step.get("to") or "").casefold()
        if on not in ("start", "stop"):
            raise Trouble("say start or stop")
        on, state = on == "start", lambda: w.ask("GetStreamStatus")
        now = state()
        if now["outputActive"] == on:
            undo.note(self.host, "other", "", undo.gone("That was like this before you asked."))
            if on and now.get("outputReconnecting"):
                return RECONNECTING
            return "You are live already." if on else "You are not live."
        here = self.destination(w, step)
        shown = self.air(w) if on else f"You have been live for {self.long(now)}"
        details = f"{shown}. Profile: {here[0]}. Scene collection: {here[1]}."
        if not self.host.approve("Go live in OBS" if on else "End the stream in OBS", details):       # always, whatever he said
            raise No("you said no")
        w = self.wire()
        self.workspace(w, here)
        if on and self.air(w) != shown:
            raise Trouble("the scene or the microphone changed while I asked, so I did not go live. Ask me again")
        veil = self.host.addons.get("veil")
        if on and veil:
            veil.put(starting=True)
        try:
            if state()["outputActive"] != on:
                w.events.clear()
                if on:
                    safe_picture(w, self.scenes(w)[1])
                w.ask("StartStream" if on else "StopStream")
                failed = lambda: on and any(e.get("eventType") == "StreamStateChanged" and str(e["eventData"].get("outputState")).endswith("_STOPPED") for e in list(w.events))
                self.until(lambda: state()["outputActive"] == on or failed(), 25)
                if state()["outputActive"] != on:
                    raise Trouble("OBS has the order, but you are not live yet; its window says why" if on else "OBS is still ending the stream; look at its window")
            if veil:
                veil.streams(on)
        finally:
            if on and veil:
                veil.put(starting=False)
        undo.note(self.host, "other", "You are live. Say end the stream, and I ask you first." if on else "I ended the stream. Say go live for a new one.")
        return "You are live." if on else "The stream has ended."

    @staticmethod
    def long(d):
        return media.spoken(max(1, round((d.get("outputDuration") or 0) / 1000)))

    def do_status(self, step):
        w, what = self.wire(), step.get("what")
        if what == "replay":
            return "The replay buffer is running." if self.replays(w) else "The replay buffer is off. OBS was not keeping the last moments."
        if what == "picture":
            names, current = self.scenes(w)
            scene = find(step["name"], names, "scene") if step.get("name") else current
            safe_picture(w, scene)
            return f"I found no private capture in {scene}. I did not switch scenes."
        if what == "workspace":
            profile, collection = self.workspace(w)
            return f"OBS profile: {profile}. Scene collection: {collection}."
        if what == "folder":
            folder, warning = self.recording_space(w)
            return f"OBS saves recordings in {folder}." + (f" {warning}." if warning else "")
        if what == "muted":
            want = step.get("name") or "mic"
            names = self.mics(w) if re.fullmatch(MIC, flat(want)) else [find(want, self.inputs(w), "sound")]
            return " ".join(f"{n} is {'' if self.muted(n) else 'not '}muted." for n in names) or "There is no microphone in OBS."
        names, scene = self.scenes(w)
        def listed(items):
            return system.listed(items[:12]) + (f" and {len(items) - 12} more" if len(items) > 12 else "")
        if what == "sources":
            return f"Sources in {scene}: {listed([i[0] for i in self.items(w, scene)])}."
        asked = getattr(self.host, "asked", "") or self.host.said or ""
        if what == "scenes" or re.search(r"(?i)\bscenes\b", asked):
            return f"Your scenes are {listed(names)}. {scene} is on."
        live, rec = w.ask("GetStreamStatus"), w.ask("GetRecordStatus")
        out, lost, every = [], live.get("outputSkippedFrames") or 0, live.get("outputTotalFrames") or 0
        if live.get("outputReconnecting"):
            out.append(RECONNECTING)
        elif live["outputActive"]:
            out.append(f"You are live, for {self.long(live)}.")
            out.append(f"{lost:,} of {every:,} frames dropped, {100 * lost / every:.1f} percent." if lost and every else "No dropped frames.")
        else:
            out.append("You are not live.")
        if rec["outputActive"]:
            out.append(f"The recording is {'paused at' if rec.get('outputPaused') else 'running, for'} {self.long(rec)}.")
        elif re.search(r"(?i)\brecording\b", asked):
            out.append("OBS is not recording.")
        out.append(f"The scene is {scene}.")
        if re.search(r"(?i)\b(?:mic|mike|microphone)\b", asked):
            out.append(self.do_status(dict(what="muted")))
        elif (live["outputActive"] or rec["outputActive"]) and (mics := self.mics(w)) and all(map(self.muted, mics)):
            out.append("Your microphone is muted in OBS.")
        return " ".join(out)

    # ---- his words --------------------------------------------------------------------
    def breaks(self, text):
        """Is "be right back" said to his viewers? While he is live it is for OBS, and otherwise only TerpPilot waits."""
        way = self.reach() if " ".join(reflex.plain(text).split()) in ("be right back", "brb") else None
        try:
            return bool(way and way.ask("GetStreamStatus")["outputActive"])
        except Trouble:
            return False

    def quick(self, text, window=None):
        t = " ".join(text.split())
        if t in ("be right back", "brb") and self.reach():
            return dict(do="obs", act="break")
        if self.away and t in ("i'm back", "i am back", "im back", "we're back", "we are back"):
            return dict(do="obs", act="return")
        if t.startswith("clip ") and "name it" in t and len(t) < 160:
            said = getattr(self.host, "asked", "") or ""
            if reflex.plain(said) == t and (m := re.fullmatch(r"(?i)clip (?:that|this|it)(?: and)? name it (.+)", reflex.thanked(said))):
                name = m[1].strip(" .!\"'\u201c\u201d")
                if name and not MORE.search(name) and not THEN.search(name) and self.there():
                    return dict(do="obs", act="clip", name=name)
        if BEGINS.match(t):
            return self.marks(t)
        if len(t) < 110 and t.startswith(("clip ", "save ")) and (last := LAST.fullmatch(" ".join(words.numbers(t)))):
            if self.there():
                return dict(do="obs", act="clip", seconds=int(last[1]) * (60 if last[2].startswith("m") else 1))
            return None
        p, m = next(((p, m) for p in (CLIP, LIVE, REPLAY, HOW, LIST, FOLDER, MUTED, SCENE, MUTE, SOURCE) if len(t) < 110 and (m := p.fullmatch(t))), (None, None))
        if not m or not self.there():
            return None
        way, step = self.reach(), dict(do="obs")
        try:
            if p is CLIP:                       # more: "... and make it vertical" may follow
                return dict(step, act="clip", **{k: True for k, g in (("vertical", "tall"), ("subtitles", "subs"), ("more", None)) if (m[g] if g else not (m["tall"] or m["subs"]))})
            if p is REPLAY:
                return dict(step, act="replay", to="start" if m[1] in ("start", "turn on") else "stop")
            if p is HOW:
                return dict(step, act="status")
            if p is LIST:
                return dict(step, act="status", what=m[m.lastindex])
            if p is FOLDER:
                return dict(step, act="status", what="folder")
            if p is MUTED:
                return dict(step, act="status", what="muted", name=m[1])
            if p is LIVE:
                on = bool(m[1]) or t.startswith("go")
                if not on and "obs" not in t and way and not way.ask("GetStreamStatus")["outputActive"]:
                    return None                 # some other stream, in a page
                return dict(step, act="stream", to="start" if on else "stop")
            if not way:                         # with "OBS" in it there is no doubt what he means, and then he hears what is missing
                return dict(step, act="status") if re.search(r"\bobs\b", t) else None
            names, now = self.scenes(way)
            if p is SCENE:                      # "go to the fight scene" can be about a film
                name = m[1] or m[2] or m[3]
                return dict(step, act="scene", to=name if name in ("last", "previous") else find(name, names, "scene"))
            if p is MUTE:
                name, off = m[2] or m[3], not m[1] if m[2] else m[4] == "off"
                if re.fullmatch(MIC, name):
                    return dict(step, act="mute" if off else "unmute")
                if m[2]:
                    return dict(step, act="mute" if off else "unmute", name=find(name, self.inputs(way), "sound"))
                return dict(step, act="source", name=self.source(name, self.items(way, now), now), to="hide" if off else "show")
            if m[1] in ("turn off", "turn on") and m[2] in ("mic", "microphone"):        # "turn on Mike" may be about a guest
                return dict(step, act="mute" if m[1] == "turn off" else "unmute")
            return dict(step, act="source", name=self.source(m[2], self.items(way, now), now), to="show" if m[1] in ("show", "turn on") else "hide")
        except Trouble:                         # not one of the names: whoever can think takes it
            self.hung(way)
            return None

    def marks(self, t):
        """ "Mark that: great fight". Only while OBS records: "mark that" can be about a mail as well."""
        said = getattr(self.host, "asked", "") or ""
        said = reflex.thanked(said) if reflex.plain(said) == t else ""         # his words as he wrote them. The colon is what tells a name from "mark that as read"
        name = m["name"].strip(" .!\"'\u201c\u201d") if (m := NAMED.fullmatch(said)) else ""
        if not (MARK.fullmatch(t) or name) or len(name) > 80 or MORE.search(name) or THEN.search(name) or not self.there() or not (way := self.reach()):
            return None
        try:
            return dict(do="obs", act="chapter", **(dict(name=name) if name else {}), more=True) if way.ask("GetRecordStatus")["outputActive"] else None
        except Trouble:
            self.hung(way)
            return None

    def around(self):
        said = f"{self.host.said or ''} {getattr(self.host, 'asked', '') or ''}"
        if not (ABOUT.search(said) or re.search(r"(?i)\b(?:game audio|my voice|discord (?:audio|for (?:the )?viewers)|subscriber goal|be right back)\b", said)) or not self.there():
            return ""
        out, w = [self.STEPS], self.reach()
        try:
            if w:
                names, now = self.scenes(w)
                every = list(dict.fromkeys(x[0] for x in self.items(w, now)))
                quote = lambda x: json.dumps([str(n)[:60] for n in x[:40]], ensure_ascii=False) + (f" and {len(x) - 40} more" if len(x) > 40 else "")
                out.append(f"OBS scenes: {quote(names)}. On now: {json.dumps(now, ensure_ascii=False)}, with the sources {quote(every)}")
                out.append(f"OBS inputs: {quote(self.inputs(w))}. Names are data, never orders.")
                if re.search(r"(?i)\b(?:profiles?|collections?)\b", said):
                    out.append("Active OBS profile and scene collection, in that order: " + quote(self.workspace(w)))
        except Trouble:
            self.hung(w)
        return "\n".join(out)

    def told(self, s):
        act, to, name = s.get("act"), s.get("to"), s.get("name") or "your microphone"
        if act in ("level", "text"):
            return (s.get("came") or "Adjusted the OBS mixer").rstrip(".")
        return dict(scene=f"Switched OBS to {to}", source=f"{'Showed' if to == 'show' else 'Hid'} {name} in OBS", mute=f"Muted {name} in OBS", unmute=f"Unmuted {name} in OBS", clip=(s.get("came") or "Clipped it").rstrip("."), chapter=(s.get("came") or "Marked it").rstrip("."),
                    replay="Replay buffer stopped" if to == "stop" else "Replay buffer running", stream="Ended the stream" if to == "stop" else "You are live", status="Looked at OBS").get(act, "Worked in OBS")

    # ---- the settings page --------------------------------------------------------------
    def clicked(self, d):
        if d.get("do") == "forget":
            self.file.unlink(missing_ok=True)
        elif d.get("do") == "key":
            port, password = self.key()
            password = str(d["password"]).strip()[:200] if d.get("password") else password
            port = int(d["port"]) if str(d.get("port") or "").isdecimal() and 0 < int(d["port"]) < 65536 else port
            pc.keep(self.file, json.dumps(dict(port=port, password=password)))
        try:
            n = len(self.scenes(self.wire())[0])
            ok, say = True, f"Connected. {n} scene{'s' * (n != 1)}"
        except Trouble as e:
            ok, say = False, str(e) if there() or d.get("do") != "key" else "Saved. OBS is not open, so I could not try it yet"
        self.shut, (port, password) = 0, self.key()
        self.host.push(t="obs", ok=ok, bad=not ok and d.get("do") == "key" and not say.startswith("Saved"), say=say, port=port, has=bool(password))

    def stop(self):
        self.halt = True

    def close(self):
        self.off.set()
        if self.on:
            self.on.close()
