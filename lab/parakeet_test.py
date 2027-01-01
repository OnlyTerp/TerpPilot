"""Parakeet as the ears, with nets that are made up here. No model, no download, no microphone, no window.    python lab/parakeet_test.py
With the model on this PC: python lab/parakeet_test.py real    also loads it, times it, and looks at what it writes down for silence"""
import hashlib, io, itertools, os, re, sys, tempfile, time, types
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest import mock
from here import ROOT, SCRATCH
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
HOME = Path(tempfile.mkdtemp(prefix="parakeet-", dir=SCRATCH)); os.environ.setdefault("TERPPILOT_SETUP", str(HOME / "setup.toml")); os.environ.setdefault("TERPPILOT_DATA", str(HOME / "data"))
import numpy as np
import huggingface_hub
import configure, ears, light, parakeet, parts

bad, RATE = 0, 16000


def check(name, ok, got=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else f"  {got!r}"[:400])


def attempt(do):
    try: return do()
    except (Exception, SystemExit) as e: return e


# ---- nets that are made up --------------------------------------------------
PIECES = ["<unk>", "\u2581op", "en", "\u2581the", "\u2581cod", "ex", "\u2581", "o", "p", "e", "n", "\u2581o", "c", "d", "x", "\u2581c", "\u2581co", "\u2581\u0421\u0442\u043e\u043f", "\u2581H", "OMP", "\u2581st", "\u2581coun", "cil", "\u2581hey", "\u2581trip", "<blk>"]; BLANK = len(PIECES) - 1


class Net:
    """As onnxruntime runs a file. The sound has to say what is heard: PLAN has (piece, how many steps on) for each question."""
    plan, asked, made, broken = [], 0, [], ""
    def __init__(self, path, how=None, providers=None):
        Net.made.append((Path(path).name, providers))
        if Net.broken and Net.broken in path: raise RuntimeError("Load model failed: Protobuf parsing failed.")
        self.name = Path(path).name
    def get_inputs(self): return [Fake(name=n) for n in ("targets", "target_length", "states.1", "onnx::Slice_3")]
    def run(self, _, x):
        if self.name.startswith("encoder"):
            if Net.broken == "at work": raise RuntimeError("bad allocation")
            n = x["audio_signal"].shape[2] // 8; return np.zeros((1, 1024, n), np.float32), np.array([n])
        if self.name.startswith("decoder"):
            ids = x["targets"][0]; return np.tile(ids.astype(np.float32), (1, 640, 1)), np.array([len(ids)]), x["states.1"] + 1, x["onnx::Slice_3"]
        t, u = x["encoder_outputs"].shape[2], x["decoder_outputs"].shape[2]; out = np.zeros((1, t, u, BLANK + 6), np.float32)
        if t == u == 1 and Net.plan is not None:
            piece, on = Net.plan[Net.asked] if Net.asked < len(Net.plan) else (BLANK, 1); Net.asked += 1
            for n, x_ in enumerate(piece if isinstance(piece, tuple) else (piece,)): out[0, 0, 0, x_] = 12 - 2 * n          # the likeliest first
            out[0, 0, 0, BLANK + 1 + on] = 5
        elif Net.plan is None: out[0] = TABLE[:t, :u]
        return [out]


def hears(plan): Net.plan, Net.asked = plan, 0


ORT = types.SimpleNamespace(InferenceSession=Net, SessionOptions=lambda: Fake(add_session_config_entry=lambda *a: None)); here = HOME / "model"; here.mkdir()
(here / "tokens.txt").write_text("".join(f"{p} {n}\n" for n, p in enumerate(PIECES)), "utf-8"); (here / "bpe.vocab").write_text("".join(f"{p}\t{-n}\n" for n, p in enumerate(PIECES[:-1])), "utf-8")
sys.modules["onnxruntime"], real_ort = ORT, sys.modules.get("onnxruntime"); second = np.random.default_rng(0).normal(0, .1, RATE).astype(np.float32)

# ---- the sound --------------------------------------------------------------
a, b = parakeet.features(second), parakeet.features(second * .1)
check("a hundred looks a second, 128 loudnesses each", a.shape == (128, 100), a.shape); check("ten times quieter, it looks nearly the same", np.abs(a - b).mean() < .05, np.abs(a - b).max())
tone = parakeet.features(np.concatenate((np.zeros(RATE // 2), np.sin(np.arange(RATE // 2) * 2 * np.pi * 1000 / RATE))).astype(np.float32))
power = parakeet.scale()[0] @ (np.abs(np.fft.rfft(np.sin(np.arange(512) * 2 * np.pi * 1000 / RATE) * parakeet.scale()[1])) ** 2); check("a tone of 1000 Hz is where the scale has it: 15 of 45.2 up", abs(int(power.argmax()) - round(129 * 15 / 45.25)) <= 1, int(power.argmax()))
long = np.concatenate([np.random.default_rng(1).normal(0, .1, 19 * RATE), np.zeros(RATE), np.random.default_rng(2).normal(0, .1, 12 * RATE)]).astype(np.float32); got = parakeet.cuts(long)
check("long sound is cut in its pause, and nothing is lost or read twice", len(got) == 2 and 19 * RATE <= got[0][1] <= 20 * RATE and got[0][1] == got[1][0] and got[1][1] == len(long), got); check("a sentence stays whole", parakeet.cuts(second) == [(0, RATE)])
check("half an hour ends", all(0 < y - x <= parakeet.LONG for x, y in parakeet.cuts(np.zeros(1800 * RATE, np.float32))))

# ---- from the nets to words -------------------------------------------------
m = parakeet.Model(here, 4); check("only the processor is asked, so it is the same on every PC", all(p == ["CPUExecutionProvider"] for _, p in Net.made), Net.made)
hears([(BLANK, 2), (1, 0), (2, 1), (3, 2), (4, 0), (5, 1)]); p, about = m.transcribe(second, language="en", beam_size=1, temperature=0); check("pieces become words", [x.text for x in p] == ["open the codex"] and about.language == "en", p)
check("  and it says how sure it is, as Whisper does", -.01 < p[0].avg_logprob <= 0 and p[0].no_speech_prob == 0 and len(p[0].tokens) == 5 and p[0].start == 2 * parakeet.STEP, p)
check("  and when each word was said", [w for w, *_ in m.judge.times("Open the Codex.".split(), 1.0)] == ["Open", "the", "Codex."] and m.judge.times("Open the Codex.".split(), 1.0)[1][1] == 3 * parakeet.STEP, m.judge.times("Open the Codex.".split(), 1.0)); check("  other words have no times", isinstance(attempt(lambda: m.judge.times(["No"], 1.0)), ValueError))
hears([(1, 0), (2, 1)]); one = m.transcribe(long, language="en")[0]; hears([((1, 2, 3, 4), 0)] + [(BLANK, 1)] * 300 + [(1, 0), (2, 1)]); two = m.transcribe(long, language="en")[0]
check("long sound: its parts count as one, so a mumbled one does not take the rest along", len(two) == 2 and two[0].avg_logprob == two[1].avg_logprob and two[1].start > 19, two)
times = attempt(lambda: m.judge.times(" ".join(p.text for p in two).split(), len(long) / RATE))
check("word times cover both pieces on the same clock", isinstance(times, list) and len(times) == 2 and times[0][1] == two[0].start and abs(times[1][1] - two[1].start) < 1e-6, times)
hears([(BLANK, 1)] * 99); check("nothing heard: no parts, and ears.read() makes nothing of it", m.transcribe(second, language="en")[0] == [] and (hears([]) or ears.read(m, second)) == "")
hears([(3, 0)] * 100000); n = len(m.write(second)); check("noise that makes it write without end: it ends", n <= parakeet.MOST * 13 and Net.asked < 200, (n, Net.asked)); check("a click of a few milliseconds", (hears([(3, 1)]) or m.transcribe(second[:300], language="en")[0]) == [])
hears([(1, 0), (2, 1), (3, 1), (4, 0), (5, 1)]); got = ears.read(m, second); check("ears.read() takes it like any other model", got == "open the Codex", got)

# ---- how well other words fit -----------------------------------------------
check("a word in the pieces it was taught", [PIECES[i] for i in m.judge.split("open")] == ["\u2581op", "en"] and [PIECES[i] for i in m.judge.split("codex")] == ["\u2581cod", "ex"], m.judge.split("open"))
TABLE = np.random.default_rng(5).normal(0, 1, (4, 3, BLANK + 6)).astype(np.float32); hears(None); m.last.sound = np.zeros((1, 1024, 4), np.float32); total, sure = m.judge.weigh(["open"])
say = TABLE[:, :, :BLANK + 1]; say = say - np.log(np.exp(say).sum(2, keepdims=True)); ids = m.judge.split("open")
ways = [sum(say[t, sum(x <= t for x in at) - 0, BLANK] for t in range(4)) + sum(say[t, n, ids[n]] for n, t in enumerate(at)) for at in itertools.combinations_with_replacement(range(4), 2)]          # every way there is, counted one by one
check("the total is all ways to say it, summed up", abs(total - np.log(np.exp(ways).sum())) < 1e-4, (total, np.log(np.exp(ways).sum()))); check("and one number for each word", len(sure) == 1 and 0 < sure[0] < 1, sure)

# ---- its own names, and a stop ----------------------------------------------
at = {p: n for n, p in enumerate(PIECES)}; alien, st, op, H, OMP = (at[x] for x in ("\u2581\u0421\u0442\u043e\u043f", "\u2581st", "o", "\u2581H", "OMP"))
hears([((alien, st), 1), (op, 0), (at["p"], 1)]); got = m.transcribe(second, language="en")[0][0].text; check("in English no word is written in Russian letters", got == "stop", got)
hears([((alien, st), 1)]); got = m.transcribe(second, language="ru")[0][0].text; check("  in Russian it is", got == PIECES[alien].strip("\u2581"), got)
def fits(heard, **other):
    """What was written weighs 0, and these beside it."""
    return mock.patch.object(m.judge, "weigh", lambda said: (other.get(re.sub(r"\W", "", " ".join(said)), 0 if re.sub(r"\W", "", " ".join(said)) == heard else -99), []))
def orders(plan, **k): hears(plan); return " ".join(p.text for p in m.transcribe(second, language="en", **k)[0])
council = [(at["\u2581coun"], 0), (at["cil"], 1)]; homp = [(H, 0), (OMP, 1), (1, 0), (2, 1)]; trip = [(at["\u2581hey"], 1), (at["\u2581trip"], 1), (1, 0), (2, 1)]
with fits("council", Cancel=-3): check("one word that sounds like a stop, and fits as well: it is the stop", orders(council, orders=True) == "Cancel."); check("  not in what he dictates", orders(council) == "council", orders(council))
with fits("council", Cancel=-7): check("  and not when it fits badly", orders(council, orders=True) == "council")
scope = [(st, 1)]
with fits("Strach", Stop=1, Cancel=-50), mock.patch.object(m, "words", lambda got: [["Strach", 0, 0]] if got else []): check("  one that sounds like nothing, and a stop fits better", orders(scope, orders=True) == "Stop.", orders(scope, orders=True))
with fits("open", Stop=-3): check("  a word that a stop only nearly fits stays", orders([(1, 0), (2, 1)], orders=True) == "open")
with mock.patch.object(parakeet, "TRUST", 99): hears([((st, 1), 0), (op, 0), (at["p"], 1)]); check("a stop that it is hardly sure of is one", ears.read(m, second) == "stop")
with fits("", Stop=-2): check("nothing written, and the sound is a stop", orders([], orders=True) == "Stop.")
with fits("", Stop=-9, Cancel=0): check("  noise is none, and is never made a cancel", orders([], orders=True) == "")
with fits("HOMP", HeyOMP=-9): check("the name of an app that it never learned", orders(homp, orders=True) == "Hey OMP, open", orders(homp, orders=True)); check("  not in what he dictates", orders(homp) == "HOMP open", orders(homp))
with fits("HOMP", HeyOMP=-11): check("  and not when it fits badly", orders(homp, orders=True) == "HOMP open")
with fits("heytrip", HeyTerp=-8): check("another name stays what it is", orders(trip, orders=True) == "hey trip open", orders(trip, orders=True))
hears(homp); weighed = []
with mock.patch.object(m.judge, "weigh", lambda said: weighed.append(said) or (0, [])): orders([(1, 0), (2, 1), (3, 1), (4, 0), (5, 1)], orders=True); check("an ordinary sentence costs no time for that", weighed == [], weighed)
with mock.patch.object(m, "words", lambda got: [["Yeah", 0, 0]] if got else []):
    faint = [((1, 2, 3, 4), 1)]; hears(faint); sure = m.transcribe(second, language="en", orders=True)[0][0]; check("a yes it is sure of is one", sure.avg_logprob > parakeet.YES and (hears(faint) or ears.read(m, second)) == "Yeah", sure)
    with mock.patch.object(parakeet, "TRUST", 4): hears(faint); check("a yes that it hardly made out is none, it may be a noise", ears.read(m, second) == "", (hears(faint) or m.transcribe(second, language="en", orders=True)[0])); hears(faint); check("  what he dictates stays as it is", m.transcribe(second, language="en")[0][0].no_speech_prob == 0)
sent = []; ears.take(Fake(own=1, transcribe=lambda x, **k: sent.append(k) or ([], None)), second, ears.only_stop); ears.take(Fake(own=1, transcribe=lambda x, **k: sent.append(k) or ([], None)), second); ears.take(Fake(transcribe=lambda x, **k: sent.append(k) or ([], None)), second, ears.only_stop)
check("the ears ask for that in a call, never for dictation and never of Whisper", [k.get("orders") for k in sent] == [True, None, None], sent)

# ---- Whisper beside it ------------------------------------------------------
class Whisper:
    def __init__(self, many): self.many, self.asked = many, []
    def transcribe(self, sound, language=None, task="transcribe", **how): self.asked.append((language, task)); return [Fake(text="from Whisper", avg_logprob=-.1, no_speech_prob=0, tokens=[1])], Fake(language=language, all_language_probs=[(language, 1)])
    def detect_language(self, sound): return "de", .9, [("de", .9), ("en", .1)]


made = []; m = parakeet.Model(here, 4, lambda more: made.append(Whisper(more)) or made[-1]); hears([(1, 0), (2, 1)]); m.transcribe(second, language="de"); check("a language it knows: Whisper is not even loaded", made == [], made)
check("one it does not know goes to Whisper", m.transcribe(second, language="ja")[0][0].text == "from Whisper" and made[0].many is True); check("so does putting into English", m.transcribe(second, language="de", task="translate")[0][0].text == "from Whisper" and made[0].asked[-1] == ("de", "translate") and len(made) == 1)
hears([(1, 0), (2, 1)]); p, about = m.transcribe(second); check("which language that is: Whisper says it, and the words are its own", (about.language, about.all_language_probs[0], p[0].text) == ("de", ("de", .9), "open"), (about, p))
check("the start phrase listens with Whisper, in English with the one for English", ears.own(m) is made[1] and made[1].many is False and ears.own(m) is made[1] and ears.own(made[0]) is made[0], made)
Net.broken = "at work"; p, _ = m.transcribe(second, language="en"); check("it fails in the middle of a call: Whisper reads that very phrase", p[0].text == "from Whisper" and "bad allocation" in m.why, (p, m.why))
alone = parakeet.Model(here, 4, lambda more: 1 / 0); check("  without a Whisper that is an error, and not silence", isinstance(attempt(lambda: alone.transcribe(second, language="en")), RuntimeError)); Net.broken = ""

check("  nor for a language that nobody here knows", "other languages" in str(attempt(lambda: alone.transcribe(second, language="ja"))), attempt(lambda: alone.transcribe(second, language="ja")))

# ---- what is on the disk ----------------------------------------------------
def files(folder, **other):
    folder.mkdir(exist_ok=True); [(folder / n).write_bytes(other.get(n.partition(".")[0], b"x" * 10 + n.encode())) for n in SMALL]; return folder


SMALL = {n: (10 + len(n), hashlib.sha256(b"x" * 10 + n.encode()).hexdigest()) for n in parakeet.FILES}; cache = HOME / "cache"; gets = []
def looked_up(repo, name, revision): return str(cache / name) if (cache / name).exists() else None
with mock.patch.object(parakeet, "FILES", SMALL), mock.patch.object(huggingface_hub, "try_to_load_from_cache", looked_up):
    check("nothing is here", parakeet.kept() is None); check("  and loading says so in words", "not on this PC" in str(attempt(parakeet.load)), attempt(parakeet.load))
    files(cache); check("all of it is here", parakeet.kept() == str(cache), parakeet.kept())
    (cache / "encoder.int8.onnx").write_bytes(b"x" * 9); check("a file that was cut off is as good as none", parakeet.kept() is None); (cache / "encoder.int8.onnx").unlink(); check("one that is missing as well", parakeet.kept() is None)
    def download(repo, name, revision, force_download=False):
        gets.append((name, force_download)); (cache / name).write_bytes(HANDS(name, force_download)); return str(cache / name)
    good = lambda n: b"x" * 10 + n.encode(); HANDS = lambda n, again: good(n) if again or n != "joiner.int8.onnx" else b"y" * len(good(n))          # as long as it has to be, and another file
    with mock.patch.object(huggingface_hub, "hf_hub_download", download):
        check("a file that came damaged is fetched once more", attempt(parakeet.fetch) == str(cache) and gets.count(("joiner.int8.onnx", True)) == 1 and parakeet.kept(), gets)
        HANDS = lambda n, again: good(n) if n != "encoder.int8.onnx" else b"<html>"; got = attempt(parakeet.fetch); check("damaged twice: it says so, and the file does not stay", isinstance(got, OSError) and "damaged twice" in str(got) and not (cache / "encoder.int8.onnx").exists(), got)

# ---- in the ears ------------------------------------------------------------
class Old(Whisper):
    made = []
    def __init__(self, name, device="", compute_type="", **k): super().__init__(False); Old.made.append((name, device)); self.model = Fake(device=device)
    def encode(self, features): return features


told, want = [], dict(use="auto", device="cpu", engine="parakeet"); whisper = lambda part="": Fake(WhisperModel=Old, download_model=lambda name, **k: name)
with mock.patch.object(light, "whisper", whisper):
    with mock.patch.object(parakeet, "kept", lambda: str(here)):
        hears([]); m = ears.load("auto", "cpu", False, want, lambda *a: told.append(a)); check("chosen and here: it hears, and no Whisper is loaded", isinstance(m, parakeet.Model) and Old.made == [] and told == [], (m, Old.made, told))
        check("  not chosen: Whisper, as ever", isinstance(ears.load("auto", "cpu", False, dict(use="auto", device="cpu")), Old) and Old.made == [("base.en", "cpu")], Old.made); Old.made.clear()
        check("  the start phrase gets the usual Whisper once it is asked for", isinstance(ears.own(m), Old) and Old.made == [("base.en", "cpu")], Old.made); Old.made.clear()
        with mock.patch.object(ears.tongue, "code", "ja"), mock.patch.object(ears, "many", lambda *a: "small"): check("  a language it does not know: Whisper from the start", isinstance(ears.load("auto", "cpu", True, want), Old) and Old.made == [("small", "cpu")], Old.made); Old.made.clear()
        Net.broken = "encoder"; m = ears.load("auto", "cpu", False, want, lambda *a: told.append(a)); check("a broken file: Whisper hears him, and he is told why", isinstance(m, Old) and len(told) == 1 and told[0][0].endswith("Whisper listens instead") and told[0][1] == "Parakeet" and "damaged" in m.why and "Protobuf" not in told[0][0], (m, told)); Net.broken = ""; told.clear()
    with mock.patch.object(parakeet, "kept", lambda: None):
        m = ears.load("auto", "cpu", False, want, lambda *a: told.append(a)); check("not on this PC: the same", isinstance(m, Old) and "not on this PC" in told[0][0], (m, told)); check("  with nobody to tell as well", isinstance(ears.load("auto", "cpu", False, want), Old))
    heard = []
    with mock.patch.object(parakeet, "kept", lambda: str(here)), mock.patch.object(ears, "voices", lambda: None):
        e = ears.Ears(lambda *a: heard.append(a[0]), None, want=want); e.up.wait(10); hears([(1, 0), (2, 1), (3, 1), (4, 0), (5, 1)]); talk = np.concatenate((np.zeros(RATE), np.random.default_rng(3).normal(0, .1, RATE), np.zeros(RATE)))
        e.feed((talk * 32767).clip(-32767, 32767).astype(np.int16).tobytes()); end = time.time() + 10
        while not heard and time.time() < end: time.sleep(.01)
        e.close(); check("from the microphone's sound to the words, through the ears themselves", heard == ["open the Codex"], (heard, e.failed))

# ---- choosing it ------------------------------------------------------------
file = HOME / "choose.toml"; before = '[brain]\nuse = "claude"\n\n[voice]\nuse = "local"\n\n[ears]\nuse = "small"\n'
def choose(which, answer="n", yes=False, fetch=lambda: str(here), load=lambda: None, here_=None, text=before):
    file.write_text(text, "utf-8"); out = io.StringIO()
    with mock.patch.object(parts, "FILE", file), mock.patch.object(parakeet, "kept", lambda: here_), mock.patch.object(parakeet, "fetch", fetch), mock.patch.object(parakeet, "load", load), mock.patch("builtins.input", lambda q="": answer), redirect_stdout(out):
        r = attempt(lambda: configure.engine(which, yes)); return r, parts.read()["ears"], out.getvalue()


fetched = []; r, now, out = choose("parakeet", fetch=lambda: fetched.append(1)); check("it says what it downloads and from whom, and Enter fetches nothing", not fetched and "engine" not in now and "670 MB" in out and "CC BY 4.0" in out, (now, out))
r, now, out = choose("parakeet", "y", fetch=lambda: fetched.append(1)); check("after a yes it is fetched, tried and chosen, and which Whisper stands beside it stays", fetched == [1] and now == dict(use="small", device="auto", engine="parakeet"), (r, now))
def fails(): raise OSError("No space left on device")
r, now, out = choose("parakeet", "y", fetch=fails); check("a download that breaks off: the ears stay as they were", isinstance(r, SystemExit) and "engine" not in now and "No space left" in str(r) + out, (r, now, out)); r, now, out = choose("parakeet", "y", load=fails); check("it is here and does not run on this PC: the same", "engine" not in now, now)
r, now, out = choose("whisper", text=before + 'engine = "parakeet"\n'); check("and back again", now == dict(use="small", device="auto"), now)
r, now, out = choose("parakeet", "y", text=before.replace('"small"', '"server"\naddress = "http://127.0.0.1:5001/v1"')); check("a speech server of his is not taken away", now["use"] == "server" and "engine" not in now, now)
file.write_text(before + 'engine = "parrot"\n', "utf-8"); check("another name in the file is refused", isinstance(attempt(lambda: parts.read(file)), parts.Wrong), attempt(lambda: parts.read(file)))
import choices
def page(id, text):
    file.write_text(text, "utf-8")
    with mock.patch.object(parts, "FILE", file), mock.patch.object(parts, "NOW", None):
        p = choices.Choices.__new__(choices.Choices); p.said = choices.raw; p.put = lambda said, original=None: configure.write(said, original=original); p.to_ears(dict(id=id), False); return parts.read()["ears"]


got = page("parakeet", before); check("settings: chosen with a click", got == dict(use="small", device="auto", engine="parakeet"), got); got = page("large", before + 'engine = "parakeet"\n'); check("settings: another row takes it away again", got == dict(use="large", device="auto"), got)
got = page("parakeet", before.replace('"small"', '"elevenlabs"')); check("settings: from ElevenLabs back to this PC", got == dict(use="auto", device="auto", engine="parakeet"), got)
with mock.patch.object(parakeet, "kept", lambda: None): check("settings: it is offered with its size while it is not here", choices.heard_by("parakeet") is False and configure.WEIGHT[choices.model_for("parakeet")] == "670 MB")

if "real" in sys.argv:
    del sys.modules["onnxruntime"]          # from here on the real one
    if real_ort: sys.modules["onnxruntime"] = real_ort
    start = time.perf_counter(); m = parakeet.load(ears.hands_free()); print(f"     loads in {time.perf_counter() - start:.1f} s"); check("silence and hiss: no words", [ears.read(m, x) for x in (np.zeros(2 * RATE, np.float32), second[:RATE] * .01)] == ["", ""])
    start = time.perf_counter(); [m.transcribe(np.tile(second, 3), language="en") for _ in range(5)]; print(f"     three seconds in {200 * (time.perf_counter() - start):.0f} ms")
print("good" if not bad else f"not good: {bad}"); sys.exit(bool(bad))
