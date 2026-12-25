"""Temporary: does a shorter window of sound change what the speech model writes? Not for merging."""
import json, re, subprocess, sys, time, wave
from pathlib import Path
import numpy as np
TOP = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(TOP / "src"), str(TOP / "lab")]
from faster_whisper import WhisperModel
import ears, words
name, most, who, noise_ = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
R = 16000
lines = [l for l in (TOP / "lab/voice/names.txt").read_text("utf-8").splitlines() if l and l[0] not in "#="]
short = """go to home|open the twitter tab|open up youtube from chrome|stop|yes do it|no leave it|open the calculator|turn the volume down to 30|set a timer for 8 seconds for the pasta|next tab|go back|scroll down|scroll to the top|close this tab|delete it|cancel that|mute|pause the video|send it|hold on|what is the biggest order on my screen right now|delete the standing mat order|change the quantity of the standing mat to 5 and make it urgent|add an order for Ada Lovelace, two brass gears, high priority, gift wrapped|no wait, make that 4|open settings and turn on dark mode|remind me to call Sam at half past three|search for flights to Lisbon on Friday|type hello how are you in the message box|undo that|play some jazz|make it louder|which of these is the cheapest|go to the second result and tell me what it says about the price|good night|never mind|yes|no|okay|thanks""".split("|")
long_ = ["Go to my calendar, find the meeting with the design team next Tuesday, move it to Thursday at three in the afternoon, and then write everybody a short note that says sorry for the late change and that the room stays the same.",
         "Open the spreadsheet with the orders, sort it by date, take the five newest ones, and put their names and totals into a new table underneath, with the largest total at the top and the smallest at the bottom."]
step = max(1, len(lines) // most) if most < len(lines) else 1
said = short + long_ + lines[::step][:most]
out = Path("clips"); out.mkdir(exist_ok=True); clips = []
for voice in (who,):
    f = out / f"{voice}.txt"; f.write_text("\n".join(f"{i:04}\t{t}" for i, t in enumerate(said)), "utf-8"); (out / voice).mkdir(exist_ok=True)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOP / "lab/voice/say.ps1"), "-Out", str(out / voice), "-Lines", str(f), "-Voice", voice], check=True)
    for i, t in enumerate(said):
        with wave.open(str(out / voice / f"{i:04}.wav")) as w: a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; assert w.getframerate() == R
        loud = np.where(np.abs(a) > .01)[0]; clips.append((t, np.concatenate((np.zeros(4000, np.float32), a[loud[0]:loud[-1]], np.zeros(2000, np.float32)))))
rng = np.random.default_rng(1)
def noisy(a, db):
    if db is None: return a + rng.normal(0, .0005, len(a)).astype(np.float32)
    n = len(a); x = np.fft.rfft(rng.normal(0, 1, n)) / np.sqrt(np.maximum(np.fft.rfftfreq(n, 1 / R), 60)); x = np.fft.irfft(x, n); v = np.sqrt(np.mean(a[np.abs(a) > .01] ** 2)); return (a + x * v / 10 ** (db / 20) / np.sqrt(np.mean(x * x))).astype(np.float32)
t0 = time.time(); model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=4); model.many = False; whole = model.encode; print("loaded", round(time.time() - t0))
how = dict(floor=0, room=0)
def encode(f):
    if how["floor"]:
        there = np.flatnonzero(np.any(f != 0, axis=0)); n = (there[-1] + 1 if len(there) else 0) + how["room"]; f = f[:, :min(f.shape[1], max(how["floor"], (n + 49) // 50 * 50))]
    return whole(f)
model.encode = encode
def bare(t): return re.sub(r"[^\w' ]", "", " ".join(words.numbers(t.replace("-", " ")))).casefold().split()
def errors(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1): last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]
ways = {"whole": (0, 0), "20s": (2000, 300), "15s": (1500, 300), "10s": (1000, 300)}
rec, sounds = [], [(t, noisy(a, 10 if noise_ == "noise" else None)) for t, a in clips]
start = time.time()
for n, (t, a) in enumerate(sounds):
    row = dict(said=t, seconds=len(a) / R)
    for w, (floor, room) in ways.items():
        how.update(floor=floor, room=room); s = time.perf_counter()
        p = list(model.transcribe(a, language="en", beam_size=1, without_timestamps=True, condition_on_previous_text=False, temperature=0, max_new_tokens=12 + int(8 * len(a) / R))[0]); took = time.perf_counter() - s
        row[w] = dict(text=" ".join(x.text.strip() for x in p), logprob=min((x.avg_logprob for x in p), default=-9), silent=p[0].no_speech_prob if p else 1, squeezed=max((x.compression_ratio for x in p), default=0), tokens=sum(len(x.tokens) for x in p), ms=round(1000 * took))
    rec.append(row)
    if time.time() - start > 780: print("stopped at", n); break
print("ROWS", json.dumps(rec, ensure_ascii=True))
