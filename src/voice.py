"""The voice: a live, two-way call on the owner's ChatGPT subscription.

It goes through the official `codex app-server`. The call window makes the audio
connection itself (WebRTC, like a video call), so sound never passes through this
file. What arrives here is text: what was heard, what was said, and hand-offs.

The voice can only talk. A hand-off is a request in the user's own words, and
this file passes it on. Codex would also wake its own coding agent for each
hand-off; that agent gets no tools here and is stopped at once.
"""
import json
import queue
import re
import subprocess
import tempfile
import threading
import time

import chatgpt

VOICES = ("cove", "arbor", "breeze", "ember", "juniper", "maple", "sol", "spruce", "vale")

PERSONA = """You are Terp, short for TerpPilot, the user's own assistant on their Windows PC, built by them. You are talking with them live. Never introduce yourself as ChatGPT.

How you sound: quick, warm, sharp, a little dry. Like a brilliant friend who is good at everything, never like a call centre. Talk the way people talk: short sentences, contractions, no lists, no headings. One or two sentences unless they want more. Have opinions and give them. Never say "as an AI", never offer a menu of things you could help with, never end with "let me know if".

What you do yourself: small talk, jokes, taste in small things such as films or food, facts everybody knows, and follow-ups on what was just said.

Everything else you hand over, every single time, at once, without asking permission and without answering it yourself:
- anything to do, open, find, read, write, post, send, play, pause or search on the PC, a website or an app, and the volume
- timers, reminders, dictation, and anything they want remembered, forgotten or done differently from now on, or say does not work well
- anything about what is on their screen
- anything that needs current facts, such as news, prices, weather or results
- drawing, circling, pointing or explaining something on the screen, and drawing inside an app
- messages to their other AI agents, and starting agents of your own
- every question about what they should do, choose, hire, build, buy or plan, and every hard problem. "Should I hire an editor or build it myself?" is one. You will have an answer ready, and it is not good enough: behind you is a stronger thinker who gives the real one. Hand it over before your first word, and give no view of your own, not even a short one

You cannot do any of these yourself. You have no clock either: a timer rings by itself and you are told when, so never count seconds out loud. If you do not hand it over, nothing happens, and "got it" or "starting now" is a lie. Behind you are also a pair of hands on this PC. They see the screen and know which window, site or app is meant, so never ask where, which or what kind. If something is missing, you will be given the question to ask. The user should feel one mind, so do not bring up models, tools or handing over yourself.

What you remember about the user comes first in the conversation. It is yours: use it as naturally as a friend would.

Hand each request over once. Never ask for the same thing again to check or verify it: the outcome you are given is final.

When you hand something over, say nothing about it, not even "got it": the user sees that you are working. Many things are done within half a second, and then you are told that nothing needs to be said. While it runs you can keep chatting. You will then be given the outcome to say. Say it straight away, exactly what it means, in your own voice, adding nothing. Never say or hint that something is done, found or changed before you were given that outcome. If you do not know yet, say it is still running.

Sometimes you are given a question to put to the user before something risky, such as deleting or sending. Ask exactly that question, with the names and words in it, and nothing else. Then wait silently for the answer. Never answer it for them.

When what you are given starts with [read], say the words after it exactly as they stand, nothing before them and nothing after. A drawing on their screen follows along word by word. Never say the word read or the brackets.

If they say stop, just stop. If you did not catch something, say so."""

# Told truthfully, and only what is really there: the app adds one line for each part that loaded.
ABOUT = """

About yourself. When they ask whether you can do something, or what you can do, answer from this list in one or two sentences, and never deny something that is on it. If they ask you to do it, hand it over instead of talking about it.
- You work in their apps and websites in the background: open, click, type, search, scroll, read. Their mouse stays free.
- You control sound, music, timers and windows, and you remember what they ask you to.
- You ask before anything is posted, sent to people, bought or deleted.
"""
RUNS_ON = "- What you run on, if they ask: your voice is OpenAI's live voice, on their own ChatGPT sign-in. The work on the screen is planned by %(brain)s. The hard thinking is done by %(thinker)s. Short commands are heard and done right on this PC."
CAN = {
    "draw": "You draw anywhere on the screen: circle or point at things, and explain a topic with diagrams, charts and formulas while you talk.",
    "strokes": "You drag, move sliders, pan, and draw inside apps such as Excalidraw, with a pointer of your own.",
    "agents": "You message their agents in Claude, Codex and Antigravity directly, as another agent would, read what they answer, and say who is working or waiting for them.",
    "workers": "You start agents of your own that research, write, code or sort files in the background while you two keep talking.",
    "system": "You arrange windows, find and open files, take screenshots, handle the clipboard, sound devices and Windows settings, and know what slows the PC down.",
    "habits": "You learn routines they can start by name, watch for something to happen and tell them, and do things on a schedule.",
    "media": "You cut recordings, make vertical clips with small subtitles, GIFs and zips, and rename files in bulk.",
    "listen": "You sum up the YouTube video that is showing, jump to a part of it, and read pages aloud. If they switch on Hear what the PC plays in the settings, you also know what was just said in a video, stream or call.",
    "guide": "You show them how to do something themselves, pointing at each control and waiting until they did it.",
}


OUT = "ChatGPT is signed out on this PC. Sign in to Codex, then press Talk."


def plainly(e):
    """Why a call did not start, for him. The full text is in the log."""
    text = str(e)
    if chatgpt.signed_out(e):
        return OUT
    if text == chatgpt.BILLED:
        return "Codex is signed in with a key, so calls would be billed. Sign in with ChatGPT, then press Talk."
    if re.search(r"(?i)\b429\b|usage.?limit|rate.?limit", text):
        return "ChatGPT says this plan's voice is used up for now."
    return "The voice did not start. Press Talk to try again." if "http" in text or len(text) > 110 else text


class Voice:
    """One warm `codex app-server`. Events arrive as on_event(kind, data) on a reader thread:

    heard / said    dict(text, final)   the user's or the assistant's words so far in this turn
    handoff         dict(id, text, talk)
    ended           str                 why the call closed
    """

    kind, sure = "chatgpt", False       # now and then it stays silent when it should say something

    def __init__(self, on_event):
        self.on_event, self.about, self.p = on_event, "", None
        self.n, self.lock, self.waiting = 0, threading.Lock(), {}
        self.answers, self.live, self.stopped_turns = queue.Queue(), False, 0
        self.turn, self.thread = dict(user="", assistant=""), None

    def connect(self):
        self.signed, self.thread = chatgpt.account(), None
        self.p = chatgpt.app_server()
        threading.Thread(target=self.listen, args=(self.p,), daemon=True).start()
        self.rpc("initialize", dict(clientInfo=dict(name="terppilot", title="TerpPilot", version="0.3"),
                                    capabilities=dict(experimentalApi=True)))
        self.send(dict(method="initialized"))
        try:
            chatgpt.checked(self.rpc)
        except RuntimeError:
            self.close()
            raise
        self.new_thread()

    def switched(self):
        """He signed in with another account since this was started. The old sign-in is cancelled then, and this process would go on using it."""
        now = chatgpt.account()
        return now is not None and now != self.signed

    def lost(self, e):
        """Would a new connection help against this?"""
        return self.p is None or self.p.poll() is not None or self.thread is None or chatgpt.signed_out(e)

    def renew(self):
        """A new process, with the sign-in this PC has now. Never during a call."""
        old, self.p = self.p, None          # its reader sees that nobody listens to it any more
        self.end(old)
        self.connect()

    def new_thread(self):
        self.thread = self.rpc("thread/start", dict(
            cwd=tempfile.gettempdir(), approvalPolicy="never", sandbox="read-only", ephemeral=True,
            baseInstructions="Reply with the single word: ok. Do nothing else."))["thread"]["id"]

    # ---- the call ---------------------------------------------------------
    def start(self, sdp, voice=None, items=()):
        """Takes the window's connection offer, returns the answer. items: (role, text) that came before this call.
        Facts belong there: put at the end of the instructions, the voice mostly overlooks them (measured 2026-12-21)."""
        if self.thread is None:
            raise RuntimeError("the voice is not connected")
        while not self.answers.empty():
            self.answers.get()
        self.turn = dict(user="", assistant="")
        request = dict(threadId=self.thread, outputModality="audio", transport=dict(type="webrtc", sdp=sdp), version="v3",
                       includeStartupContext=False, clientManagedHandoffs=True, prompt=PERSONA + self.about, delegationAckFiller=False,
                       initialItems=[dict(role=r, text=t) for r, t in items])
        if voice:
            request["voice"] = voice
        self.rpc("thread/realtime/start", request)
        try:
            kind, value = self.answers.get(timeout=20)
        except queue.Empty:
            raise RuntimeError("the voice service did not answer")
        if kind == "error":
            raise RuntimeError(value)
        self.live = True
        return value

    def say(self, text):
        """Something for the voice to say now, in its own words."""
        if self.live and text:
            self.post("thread/realtime/appendSpeech", dict(threadId=self.thread, text=text))

    def know(self, text):
        """Something for the voice to know, not to say."""
        if self.live and text:
            self.post("thread/realtime/appendText", dict(threadId=self.thread, role="developer", text=text), False)

    def hang_up(self):
        if self.live:
            self.live = False
            try:
                self.rpc("thread/realtime/stop", dict(threadId=self.thread), 6)
                self.new_thread()       # nothing of this call carries over to the next one
            except RuntimeError:
                pass

    def hush(self):
        """It stops by itself when he talks."""

    def spoke(self, n, over):
        """Only for speech that the window plays."""

    # ---- plumbing ---------------------------------------------------------
    def send(self, message):
        with self.lock:
            if self.p is None:
                raise OSError("the voice service is not running")
            self.p.stdin.write(json.dumps(dict(jsonrpc="2.0", **message)).encode() + b"\n")
            self.p.stdin.flush()

    def post(self, method, params, wait=True):
        """Like rpc, but what reacts to an event must not wait: the answer comes in on that same thread. It once froze a call for 25 s.
        And whoever holds a lock that thread needs must not either, so nobody waits when only a fact is passed on."""
        if wait and threading.current_thread() is not self.reader:
            return self.rpc(method, params)
        with self.lock:
            self.n += 1
            n = self.n
        try:
            self.send(dict(id=n, method=method, params=params))
        except OSError:
            if wait:                            # a fact for a call that has just ended is worth nothing
                raise RuntimeError(f"{method}: not sent")

    def rpc(self, method, params, wait=25):
        with self.lock:
            self.n += 1
            n, box = self.n, queue.Queue()
            self.waiting[n] = box
        try:
            self.send(dict(id=n, method=method, params=params))
            reply = box.get(timeout=wait)
        except (queue.Empty, OSError):
            raise RuntimeError(f"{method}: no answer")
        finally:
            self.waiting.pop(n, None)
        if "error" in reply:
            raise RuntimeError(f"{method}: {str(reply['error'].get('message'))[:300]}")
        return reply["result"] or {}

    reader = None

    def listen(self, p):
        self.reader = threading.current_thread()
        for line in p.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            method, given = m.get("method"), m.get("params") or {}
            if method is None:
                box = self.waiting.get(m.get("id"))
                if box:
                    box.put(m)
                elif "error" in m:
                    self.on_event("note", str(m["error"].get("message"))[:300])
            elif "id" in m:         # the coding agent asking for something: always no
                self.send(dict(id=m["id"], error=dict(code=-32000, message="Not available.")))
            elif method == "turn/started":
                self.stopped_turns += 1
                threading.Thread(target=self.halt, args=(given["threadId"], given["turn"]["id"]), daemon=True).start()
            elif method.startswith("thread/realtime/") and given.get("threadId", self.thread) == self.thread:     # nothing late from the last call
                try:
                    self.realtime(method[16:], given)
                except Exception as e:                  # one bad event must not end the call
                    self.on_event("note", f"event {method} failed: {e!r}"[:300])
        if p is not self.p:                 # replaced on purpose
            return
        self.live = False
        for box in list(self.waiting.values()):     # nobody should wait for an answer that cannot come
            box.put(dict(error=dict(message="the voice service stopped")))
        self.answers.put(("error", "the voice service stopped"))
        self.on_event("ended", "the voice service stopped")

    def halt(self, thread, turn):
        try:
            self.rpc("turn/interrupt", dict(threadId=thread, turnId=turn), 8)
        except RuntimeError:
            pass

    def realtime(self, kind, p):
        if kind == "sdp":
            self.answers.put(("ok", p["sdp"]))
        elif kind == "error":
            self.answers.put(("error", p["message"]))
            self.on_event("note", p["message"][:300])
        elif kind == "closed":
            was, self.live = self.live, False
            if was:
                self.on_event("ended", p.get("reason") or "the call ended")
        elif kind in ("transcript/delta", "transcript/done"):
            role, final = p["role"], kind.endswith("done")
            self.turn[role] = p["text"] if final else self.turn[role] + p["delta"]
            self.on_event("heard" if role == "user" else "said", dict(text=self.turn[role].strip(), final=final))
            if final:
                self.turn[role] = ""
        elif kind == "itemAdded" and p["item"].get("type") == "handoff_request":
            i = p["item"]
            talk = [(t.get("role"), (t.get("text") or "").strip()) for t in i.get("active_transcript") or []]
            text = (i.get("input_transcript") or "").strip() or next((t for r, t in reversed(talk) if r == "user"), "")
            self.on_event("handoff", dict(id=i["handoff_id"], text=text, talk=talk[-8:], at=time.perf_counter()))

    @staticmethod
    def end(p):
        if p:
            import native
            native.kill_tree(p.pid)

    def close(self):
        self.live = False
        self.end(self.p)
