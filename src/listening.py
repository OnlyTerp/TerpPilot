"""Temporary media ducking and raw-microphone health. Never opens a microphone."""
import os
import threading
import time

import psutil
import silent


class Health:
    """Exact digital silence is a device warning, not an ordinary quiet room. Once anything was heard in a call it is none at all: a noise filter sends exact silence whenever nobody speaks."""
    SILENT, GONE, HEARD = 12, 5, 120        # HEARD: it listened for the start phrase before the call, and whoever spoke then has a microphone that works

    def __init__(self):
        self.lock = threading.Lock()
        self.active, self.since, self.last, self.nonzero, self.warned = False, 0., 0., float("-inf"), ""

    def feed(self, data, now):
        if not data:
            return
        sound = any(data)
        with self.lock:
            self.last = now
            if sound:
                self.nonzero, self.warned = now, ""

    def check(self, active, now):
        with self.lock:
            if not active:
                self.active, self.warned = False, ""
                return ""
            if not self.active:
                self.active, self.since, self.warned = True, now, ""
            fault = ("Microphone audio stopped arriving. Check the microphone connection and selected input." if now - max(self.since, self.last) >= self.GONE else
                     "Your microphone sends only silence. Check whether it is muted or switched off." if self.nonzero < self.since - self.HEARD and now - self.since >= self.SILENT else "")
            if not fault or fault == self.warned:
                return ""
            self.warned = fault
            return fault


class Duck:
    LOW = .25

    def __init__(self, apps, media):
        self.apps, self.media, self.on, self.saved = apps, media, False, []

    def set(self, on):
        if on == self.on:
            return
        self.on = on
        if on:
            errors = []
            for pid, volume in self.apps():
                try:
                    if not self.media(pid):
                        continue
                    was = volume.GetMasterVolume()
                    if was <= .02:
                        continue
                    lowered = was * self.LOW
                    self.saved.append((volume, was, lowered))
                    volume.SetMasterVolume(lowered, None)
                except Exception as e:       # one player that just ended must not leave the others loud
                    errors.append(e)
            if errors:
                raise errors[0]
        else:
            saved, self.saved = self.saved, []
            errors = []
            for volume, was, lowered in saved:
                try:
                    # A user changing volume or pausing the player keeps that choice.
                    if abs(volume.GetMasterVolume() - lowered) < .001:
                        volume.SetMasterVolume(was, None)
                except Exception as e:       # one unplugged output must not strand the others
                    errors.append(e)
            if errors:
                raise errors[0]


PLAYERS = {"spotify.exe", "vlc.exe", "mpv.exe", "wmplayer.exe", "music.ui.exe", "itunes.exe",
           "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}


class Listening:
    def __init__(self, session, *, now=time.monotonic):
        self.s, self.now, self.health = session, now, Health()
        self.off, self.thread, self.failed = threading.Event(), None, False
        self.duck = Duck(self.apps, self.media)
        self.said, self.echo_until, self.live = "", -99.0, False

    @staticmethod
    def apps():
        from system import Sound
        return Sound().apps()

    def media(self, pid):
        own = {os.getpid(), getattr(self.s, "shell_pid", None)}
        if pid in own:
            return False
        try:
            p = psutil.Process(pid)
            return p.name().casefold() in PLAYERS and not any(parent.pid in own for parent in p.parents())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return False

    def own_voice(self):
        s = self.s
        if getattr(s, "speaking", False):
            return True
        playing = getattr(s, "playing", 0.0)
        return bool(playing and time.perf_counter() - playing < .5)

    def feed(self, data):
        now = self.now()
        if data and any(data):
            if self.own_voice():
                self.echo_until = now + .5
            elif now >= self.echo_until:
                self.said = ""
        self.health.feed(data, now)

    def poll(self):
        s, now = self.s, self.now()
        live = s.state == "live"
        active = not silent.on and bool(live or s.dictation.on or s.wake and s.wake.listens())
        if live and not self.live:
            self.said, self.echo_until = "", -99.0
            self.health.check(False, now)
        self.live = live
        if not active:
            self.said, self.echo_until = "", -99.0
        fault = self.health.check(active, now)
        receiving = now - max(self.health.since, self.health.last) < Health.GONE
        talking = bool(s.ears.talking or s.dictation.on and getattr(s.dictation, "now", None)
                       or s.state == "live" and s.ear is None and time.perf_counter() - s.heard_from < 2)
        try:
            self.duck.set(active and receiving and talking)
        finally:
            if fault:
                s.push(t="note", text=fault)
                if fault != self.said:
                    self.said = fault
                    try:
                        s.mic_warning = s.unmoved = fault
                        # No synthetic approval or job dispatch is involved.
                        s.speak(fault)
                    finally:
                        if getattr(s, "mic_warning", None) == fault:      # a stand-in speak() did not take it
                            s.mic_warning = ""
                            if getattr(s, "unmoved", None) == fault:
                                s.unmoved = ""

    def start(self):
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        try:
            while not self.off.wait(.1):
                try:
                    self.poll()
                    self.failed = False
                except Exception as e:       # a disconnected audio endpoint must not end the call
                    if not self.failed:
                        self.s.log("note", text=f"Listening audio: {type(e).__name__}")
                        self.failed = True
        finally:
            try:
                self.duck.set(False)
            except Exception as e:
                self.s.log("note", text=f"Could not restore media volume: {type(e).__name__}")

    def close(self):
        self.off.set()
        if self.thread:
            self.thread.join(2)
