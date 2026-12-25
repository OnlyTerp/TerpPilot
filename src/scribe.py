"""ElevenLabs Scribe v3 Live as the ears: the best listener he can choose, told what is on the screen while he speaks.

ears.py still decides on this PC when somebody talks. Only those moments are sent, never the rest of the microphone. With them go up to 100 short names
from the window in front, so that "click Kubek" is not "click back". What he typed into boxes, his notes and anything that looks like a secret stay here.
No answer in time, no key or no internet: the model on this PC has heard the same sound and is used instead, so he is never left without ears.
"""
import asyncio
import base64
import os
import re
import threading
import time
from urllib.parse import urlencode, urlsplit

import numpy as np

import parts
import privacy
import words

KEY = "ELEVENLABS_API_KEY"
WHERE, MODEL, RATE = "wss://api.elevenlabs.io/v1/speech-to-text/realtime", "scribe_v3_live", 16_000
MOST, ROOM = 100, 1000              # hints in one go, and letters in all of them: their limits
OWN = ("TerpPilot", "Terp")          # its own name is no word a listener knows
HOLD, WAIT = .35, .8                # seconds the sound waits for the hints, and seconds for the words after he stopped
PIECE = RATE // 10
REFUSED = dict(auth_error="ElevenLabs does not accept the key", quota_exceeded="The credits at ElevenLabs are used up", unaccepted_terms="ElevenLabs wants its new terms accepted first, on its website")


def hints(seen):
    """Short names out of what the window shows, the first ones first. Page.labels() marks what stands in his boxes, and that is left out."""
    out = {n.casefold(): n for n in OWN}
    room = ROOM - sum(map(len, OWN))
    for text in seen:
        if getattr(text, "typed", False) or "://" in text or privacy.secret(str(text)):
            continue
        for part in re.split(r"[\n|\u2022\u00b7()\[\]{}:;,!?\"<>]+| [-\u2013\u2014] ", str(text)[:400]):
            said = part.split()
            name = " ".join(said).strip(" .-\u2013\u2014")
            if not 0 < len(said) <= 5 or not 3 <= len(name) <= 48 or not re.search(r"[^\W\d_]{2}", name) or re.search(r"[@/\\_=]|\d{4,}|\.\w{2,4}$", name) or name.casefold() in words.SMALL:
                continue
            name = name.capitalize() if name.isupper() and len(name) > 4 else name     # "KUBEK": he does not shout it
            if name.casefold() in out:
                continue
            if len(name) > room:
                return list(out.values())
            out[name.casefold()] = name
            room -= len(name)
            if len(out) == MOST:
                return list(out.values())
    return list(out.values())


class Scribe:
    def __init__(self, key=None, where=WHERE, language="en"):
        self.key, self.where, self.language = key or os.environ.get(KEY, ""), where, language
        if not self.key:
            raise RuntimeError(f"there is no ElevenLabs key in {KEY}")
        self.failed, self.took, self.phrase, self.rest_until, self.missed = None, 0.0, None, 0.0, 0
        self.loop, self.line = asyncio.new_event_loop(), None
        threading.Thread(target=self.loop.run_forever, daemon=True).start()

    def works(self):
        """Opens the line and sends nothing of his. Raises, in words for him, when the key or the line is no good."""
        async def look():
            ws = await self.open()
            try:
                said = await asyncio.wait_for(ws.receive(), 1.5)
            except TimeoutError:                # it says nothing, and that is fine as long as it stays there
                return
            if said.type.name != "TEXT":
                raise ConnectionError("ElevenLabs hung up")
            if "error" in said.json():
                raise ConnectionError(f"ElevenLabs: {said.json().get('message_type')}")
        try:
            asyncio.run_coroutine_threadsafe(look(), self.loop).result(8)
        except Exception as e:
            self.note(e)
            raise RuntimeError(self.trouble() or "ElevenLabs does not answer") from None

    def note(self, e):
        """What went wrong. A key or an account that is no good is not tried again at every sentence."""
        self.failed = (str(e) if isinstance(e, ConnectionError) else type(e).__name__)[:200]
        if getattr(e, "status", 0) in (401, 403):
            self.failed = "ElevenLabs: auth_error"
        if self.failed.removeprefix("ElevenLabs: ") in REFUSED:
            self.rest_until = time.monotonic() + 300

    def trouble(self):
        """What to tell him, or nothing. One sentence that came too late is no trouble: this PC heard it as well."""
        return REFUSED.get((self.failed or "").removeprefix("ElevenLabs: ")) or ("ElevenLabs does not answer" if self.missed > 1 else "")

    # ---- called by the ears, never waits except in end() ----
    def begin(self, frames, names=lambda: ()):
        """He began to speak. names: gives the hints, and may take a moment."""
        self.drop()
        if time.monotonic() < self.rest_until:
            return
        p = self.phrase = dict(sound=asyncio.Queue(), done=threading.Event(), text=None)
        for f in frames:
            self.more(f)
        p["job"] = asyncio.run_coroutine_threadsafe(self.send(p, names), self.loop)

    def more(self, frame):
        if self.phrase:
            self.loop.call_soon_threadsafe(self.phrase["sound"].put_nowait, (np.clip(frame, -1, 1) * 32767).astype("<i2").tobytes())

    def end(self):
        """He stopped. His words, "" for none, or None if they did not come."""
        p, self.phrase = self.phrase, None
        if not p:
            return None
        start = time.perf_counter()
        self.loop.call_soon_threadsafe(p["sound"].put_nowait, None)
        if not p["done"].wait(WAIT):
            p["job"].cancel()               # and the line with it, or these words would be taken for his next ones
            self.missed += 1
            return None
        self.took = time.perf_counter() - start
        self.missed = self.missed + 1 if p["text"] is None else 0
        return p["text"]

    def drop(self):
        """That was no phrase after all."""
        p, self.phrase = self.phrase, None
        if p:
            p["job"].cancel()

    def speaks(self, language):
        """Another language. It is said when the line is opened, so there will be a new one."""
        self.drop()
        self.language = language
        asyncio.run_coroutine_threadsafe(self.hang_up(), self.loop)

    def close(self):
        self.drop()
        asyncio.run_coroutine_threadsafe(self.hang_up(), self.loop).add_done_callback(lambda _: self.loop.call_soon_threadsafe(self.loop.stop))

    # ---- on its own thread ----
    async def hang_up(self):
        line, self.line = self.line, None
        if line:
            await line[0].close()
            await line[1].close()

    async def open(self):
        import aiohttp
        if self.line and not self.line[0].closed:
            try:                                # only who reads hears that the other side has hung up meanwhile, and "closed" does not know it before
                while (said := await asyncio.wait_for(self.line[0].receive(), .01)).type.name == "TEXT" and "error" not in said.json():
                    pass                        # a greeting, or that the hints have come
            except TimeoutError:                # nothing: it is still there
                return self.line[0]
        await self.hang_up()
        ask = dict(model_id=MODEL, audio_format=f"pcm_{RATE}", commit_strategy="manual", no_verbatim="true", language_code=self.language, keepalive_interval_ms=5000)
        at = urlsplit(self.where)
        way = await asyncio.to_thread(parts.proxy, at.hostname, at.port or (443 if at.scheme == "wss" else 80))        # aiohttp looks for none by itself
        way = way if way.startswith(("http://", "https://")) else ""         # it cannot speak SOCKS, as from Tor or an SSH tunnel, and would get no answer there. Then straight, as before
        web = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=3))
        try:
            for through in dict.fromkeys((way or None, None)):
                try:
                    ws = await asyncio.wait_for(web.ws_connect(f"{self.where}?{urlencode(ask)}", headers={"xi-api-key": self.key}, proxy=through), 4)
                    break
                except aiohttp.ClientProxyConnectionError:         # a VPN that was closed leaves its address behind
                    pass
        except BaseException:
            await web.close()
            raise
        self.line, self.told = (ws, web), []
        return ws

    async def send(self, p, names):
        try:
            opening, hinting = asyncio.ensure_future(self.open()), asyncio.ensure_future(asyncio.to_thread(names))
            ws = await opening
            left = HOLD if not hinting.done() else 0
            await asyncio.wait([hinting], timeout=left)
            told = hinting.result() if hinting.done() and not hinting.exception() else list(OWN)       # none at all rather than those of another page
            if told != self.told:
                await ws.send_json(dict(message_type="update_keyterms", keyterms=told))
                self.told = told
            over, some = False, b""
            while not over:
                piece = await p["sound"].get()
                over, some = piece is None, some + (piece or b"")
                if over or len(some) >= 2 * PIECE:
                    await ws.send_json(dict(message_type="input_audio_chunk", audio_base_64=base64.b64encode(some).decode(), commit=over, sample_rate=RATE))
                    some = b""
            while True:
                said = await ws.receive()
                if said.type.name != "TEXT":
                    raise ConnectionError("ElevenLabs hung up")
                said = said.json()
                kind = said.get("message_type")
                if kind == "committed_transcript":
                    p["text"] = re.sub(r"\s*[(\[][^)\]]*[)\]]\s*", " ", said.get("text") or "").strip()     # "(laughs)" is not a word of his
                    self.failed = None
                    return p["done"].set()
                if "error" in said:
                    raise ConnectionError(f"ElevenLabs: {kind}")        # its own text might have the key in it
        except asyncio.CancelledError:
            asyncio.ensure_future(self.hang_up())
            raise
        except Exception as e:
            self.note(e)
            await self.hang_up()
            p["done"].set()                 # with no text: the model on this PC is asked
