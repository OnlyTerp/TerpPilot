"""What a speech model writes for breath, music and quiet is nothing, and what he says is never taken for that.

    python lab/madeup_test.py        no sound, no model, no window. Seconds
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, words

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)

MADE_UP = """Thank you.|you|you you you|Thank you. Thank you. Thank you.|Thanks for watching, and I'll see you next time.|Thank you all for watching. Bye-bye.|See you in the next video.|I’ll see you next time.|Please subscribe to my channel.|Don't forget to like, comment and subscribe!|I hope you enjoyed this video. Thanks for watching!
Subtitles by the Amara.org community|Subs by www.zeoranger.co.uk|Transcription by CastingWords|Transcription by ESO. Translation by —|Sous-titres réalisés para la communauté d'Amara.org|Untertitel im Auftrag des ZDF für funk, 2017|Субтитры сделал DimaTorzok|Продолжение следует...|ご視聴ありがとうございました|MBC 뉴스 이덕영입니다.
[Music]|(upbeat music) (music continues)|[BLANK_AUDIO]|(sighs)|*coughs*|(clears throat)|[no audio]|(speaking in foreign language)|[Music] Thank you.|♪|♪ Music ♪|♪ Oh, open your eyes ♪|...""".replace("\n", "|").split("|")
HIS = """Stop.|(stop)|♪ Stop ♪|No. No. No. No.|No, thank you.|Yes, thank you.|Thank you, stop.|Thanks, bye.|See you next time, bye.|I'll see you next time. Bye.|Okay thank you, now open YouTube.|Say thank you to Karen.|Type thanks for watching.|Thanks for watching. Open YouTube.|You there?|Are you there?|You do it.|You pick.
Subscribe to this channel.|Please subscribe to this channel.|Like and subscribe.|Don't forget to subscribe me to the newsletter.|Subtitles on.|Subtitles by default please.|Captions by Friday please.|Translated by Sam|Open amara.org.|Subtitles by the Amara.org community. Stop.|Music.|Silence.|Applause.|(Delete it)|(silence the phone)|Click on (music).|Put (laughs) after his name.|Next, next, next, next.|Undo. Undo. Undo. Undo. Undo.|C++|50%""".replace("\n", "|").split("|")
bad = [(t, ears.clean(t)) for t in MADE_UP if ears.clean(t)]; check("made up out of nothing", not bad, bad)
bad = [(t, ears.clean(t)) for t in HIS if ears.clean(t) != words.names(t)]; check("his own words stay as they are", not bad, bad)


def reads(seconds, *rows):
    """What is left of these parts: the words, how likely it was quiet, how sure the model is."""
    found = [Fake(text=t, no_speech_prob=q, avg_logprob=s, tokens=[]) for t, q, s in rows]
    return ears.read(Fake(transcribe=lambda *a, **k: (iter(found), None)), np.zeros(int(seconds * ears.RATE), np.float32))

for name, want, seconds, *rows in (
        ("quiet before his words", "Open YouTube.", 9, (" [Music]", .9, -1.4), (" Open YouTube.", .02, -.2)), ("quiet behind them", "Open YouTube.", 9, (" Open YouTube.", .02, -.2), (" Thanks for watching!", .9, -.4)),
        ("a \"Do not\" that was hardly heard stays with what it is about", "Do not send it.", 9, (" Do not", .7, -.4), (" send it.", .02, -.2)), ("one unsure part makes all of it unsure", "", 9, (" Do not", .01, -.2), (" send it.", .02, -1.5)),
        ("all of it quiet", "", 9, (" Go on.", .9, -.2), (" Okay.", .8, -.2)), ("no yes out of the quiet", "", 9, (" Yes.", .9, -.2), (" Um.", .1, -.2)), ("nor next to music", "", 9, (" [Music]", .9, -.4), (" Yes, do it.", .02, -.2)), ("     or with it", "[Music] Yes, do it.", 2, (" [Music] Yes, do it.", .02, -.2)), ("a stop next to it", "Stop.", 2, (" [Music] Stop.", .02, -.2)), ("but a stop", "Stop. Um.", 9, (" Stop.", .9, -.2), (" Um.", .1, -.2)), ("and a no", "Don't do it.", 9, (" Don't", .02, -.2), (" do it.", .9, -.2)),
        ("he meant the thanks", "Open YouTube. Thank you.", 9, (" Open YouTube.", .02, -.2), (" Thank you.", .02, -.2)), ("a sigh first", "Open YouTube.", 2, (" (sighs) Open YouTube.", .1, -.3)), ("music behind", "Open YouTube.", 2, (" Open YouTube. [Music]", .1, -.3)),
        ("the same words over and over", "", 1.5, (" I'm going to" * 60, .1, -.05)), ("no yes out of that", "", 1, (" Yes, do it." * 40, .1, -.05)), ("no order either", "", 2, (" Delete the" + " file" * 100, .1, -.05)), ("a stop still counts", "stop", 1, (" Stop." * 80, .1, -.05)),
        ("he can say no very fast", " ".join(["No"] * 9), 1.5, (" No" * 9, .1, -.1)), ("or one thing often", " ".join(["Scroll down."] * 8), 6, (" Scroll down." * 8, .1, -.1))):
    r = reads(seconds, *rows); check(name, r == want, r)

def takes(text):
    start = time.perf_counter(); ears.real(text); ears.NOTHING.fullmatch(text); return time.perf_counter() - start

slow = [(t[:20], takes(t)) for t in ("thank you and " * 215 + "x", "(music music) " * 215 + "x", "Subtitles by www.x.com " * 130 + "x", "If you enjoyed this video, " * 110, "(" * 3000, "[music" * 500, "\u266a " * 1500 + "x", "!" * 3000 + "x") if takes(t) > .5]; check("long talk costs no time", not slow, slow)

print(f"{sum(good)} of {len(good)}", "madeup: all good" if all(good) else "good"); sys.exit(not all(good))
