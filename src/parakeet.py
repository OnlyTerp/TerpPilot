"""Another speech model for this PC's ears: Parakeet Ultra, for 25 languages and without a graphics card. On recordings of real people it got about half as many words
wrong as the small Whisper model, in less time (docs/LOCAL.md has the numbers). It is off until he chooses it, because it is 670 MB.

    python src/parakeet.py           is it here, and does it work?
    python src/parakeet.py --load    fetches it from Hugging Face. What is there already is not fetched again

It runs on onnxruntime, which comes along with faster-whisper, so there is no new package. Model stands where a WhisperModel stands. Whisper stays beside it: for the start phrase, for
languages this one does not know, for telling languages apart, and for everything if this one's files are missing or broken.
Trained by Moondream from NVIDIA's parakeet-tdt-0.6b-v3, made into these files by the sherpa-onnx project. CC BY 4.0, see NOTICE.
"""
import functools
import hashlib
import math
import os
from pathlib import Path
import re
import sys
import threading
from types import SimpleNamespace

import light                                                            # noqa: F401  numpy with less memory
import numpy as np

REPO, VERSION = "csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-ultra-int8", "4b0343cafa24552cee726dedd0c36d7aaf97d87d"
FILES = {               # how long each one is, and its SHA-256: a download that was cut off or changed on its way is not taken
    "encoder.int8.onnx": (653312951, "11c856ea0e80397aeff33bdb14ff80e7adf67d331da1797626a9c57b16aa1250"),
    "decoder.int8.onnx": (11845274, "1fab98fe6c12aded87d2da66272cc9e148d0a0044ce3850a12fe56302ec4a922"),
    "joiner.int8.onnx": (6355277, "8a71aaccfdba3d451775507a889afd2257d2e754463fd81095a8c8f290f924c2"),
    "tokens.txt": (93939, "d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d"),
    "bpe.vocab": (117408, "41d5e71b3591642eff088151efd7acd4e750124cc0054c8ba9fa3245187a4804")}
KNOWS = set("bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split())
RATE, HOP, WIDE, BINS = 16000, 160, 512, 128
STEP = .08                      # seconds of sound in one step of the model
MOST = 10                       # words' pieces in one step, at most: noise must not keep it writing
LONG = 24 * RATE                # it was made for sentences. Longer sound is cut where it is quietest
TRUST = 1.6                     # Its numbers are higher than Whisper's. With this, what ears.read() throws away is what was nearly always wrong
# Words that it never learned or that are too short for it, and that have to be right. Where it wrote something that sounds alike, the sound is asked how well these fit, as a
# logarithm beside what was written. The limits are from generated voices: of 216 sentences with a name like one of these, one was taken for it, and none of 277 noises for a stop
NAMES = {"Hey OMP,": -10, "Hey Hermes,": -10, "Hey T3 Code,": -10, "Hey, use T3 Code,": -10, "Hey, use OMP,": -10, "Hey, use Hermes,": -10, "Hey Terp,": -7}
YES = -.5                       # a yes it is less sure of than this counts as no speech at all: of 307 spoken ones one was below it, and the "Yeah" it made out of a pig was at -.65
STOPS, STOP = ("Stop.", "Cancel."), -6          # one that does not even sound alike has to fit about as well as what was written
NEAR, CLOSE = .5, .3            # how far apart two sounds may be, see likely.Sounds


# ---- its files --------------------------------------------------------------
def kept():
    """The folder it is in, all of it, or nothing. Never asks the internet."""
    try:
        from huggingface_hub import try_to_load_from_cache
        at = [try_to_load_from_cache(REPO, f, revision=VERSION) for f in FILES]
        return str(Path(at[0]).parent) if all(isinstance(a, str) and os.path.getsize(a) == size for a, (size, _) in zip(at, FILES.values())) else None
    except (OSError, ImportError):
        return None


def whole(path, name):
    size, sha = FILES[name]
    if os.path.getsize(path) != size:
        return False
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == sha


def fetch():
    """Puts it on this PC and says where. A file that is not what it has to be goes, and is fetched once more."""
    from huggingface_hub import hf_hub_download
    for name in FILES:
        at = hf_hub_download(REPO, name, revision=VERSION)
        if not whole(at, name):
            os.remove(os.path.realpath(at))
            at = hf_hub_download(REPO, name, revision=VERSION, force_download=True)
            if not whole(at, name):
                os.remove(os.path.realpath(at))
                raise OSError(f"{name} came damaged twice. Something between this PC and huggingface.co changes it")
    return str(Path(at).parent)


# ---- from sound to what the model takes in ----------------------------------
@functools.cache
def scale():
    """How 257 frequencies become 128, as it was taught (Slaney's scale), and the window over each piece."""
    mel = lambda f: f * 3 / 200 if f < 1000 else 15 + math.log(f / 1000) * 27 / math.log(6.4)
    back = lambda m: np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * math.log(6.4) / 27))
    at, f = back(np.linspace(0, mel(RATE / 2), BINS + 2)), np.linspace(0, RATE / 2, WIDE // 2 + 1)
    up, down = (f - at[:-2, None]) / (at[1:-1] - at[:-2])[:, None], (at[2:, None] - f) / (at[2:] - at[1:-1])[:, None]
    return (np.maximum(0, np.minimum(up, down)) * (2 / (at[2:] - at[:-2]))[:, None]).astype(np.float32), np.pad(np.hanning(400), 56).astype(np.float32)


def features(sound):
    """128 loudnesses for each hundredth of a second. Each is measured against its own usual one, so a quiet microphone counts as much as a loud one."""
    bands, window = scale()
    x = np.pad(np.concatenate((sound[:1], sound[1:] - .97 * sound[:-1])), WIDE // 2)
    pieces = np.lib.stride_tricks.sliding_window_view(x, WIDE)[::HOP][:len(sound) // HOP]
    out = np.log(bands @ (np.abs(np.fft.rfft(pieces * window, axis=1)).astype(np.float32) ** 2).T + 2 ** -24)
    return ((out - out.mean(1, keepdims=True)) / (out.std(1, ddof=1, keepdims=True) + 1e-5)).astype(np.float32)


def cuts(sound):
    """[(from, to)]: sound that is too long for one reading, cut at the quietest quarter of a second in the last third of each piece."""
    out, at, wide = [], 0, RATE // 4
    while len(sound) - at > LONG:
        late = sound[at + LONG * 2 // 3:at + LONG]
        power = np.add.reduceat(late ** 2, np.arange(0, len(late) - wide + 1, wide))
        end = at + LONG * 2 // 3 + int(power.argmin()) * wide + wide // 2
        out.append((at, end))
        at = end
    return out + [(at, len(sound))]


# ---- the model --------------------------------------------------------------
class Model:
    many = False                # set by ears.load(), as for the others
    why = ""

    def __init__(self, folder, threads=4, spare=None):
        """spare: builds the Whisper model of this PC, once it is needed. It gets True if that one has to know more than English."""
        import onnxruntime as ort

        def session(name, n):
            how = ort.SessionOptions()
            how.intra_op_num_threads, how.inter_op_num_threads, how.log_severity_level = n, 1, 3
            how.add_session_config_entry("session.force_spinning_stop", "1")            # its threads wait busily while it reads, which halves the time on some PCs, but between two phrases the processor is his
            return ort.InferenceSession(str(Path(folder) / name), how, providers=["CPUExecutionProvider"])
        self.encoder, self.decoder, self.joiner = session("encoder.int8.onnx", threads), session("decoder.int8.onnx", 1), session("joiner.int8.onnx", 1)
        with open(Path(folder) / "tokens.txt", encoding="utf-8") as f:
            self.pieces = [line.rstrip("\n").rpartition(" ")[0] for line in f]
        self.blank, self.takes = len(self.pieces) - 1, [i.name for i in self.decoder.get_inputs()]
        self.bars = {}
        self.nothing = self.told([self.blank], [np.zeros((2, 1, 640), np.float32)] * 2)
        self.spare, self.mine, self.one, self.last = spare, {}, threading.Lock(), threading.local()
        self.model, self.device = self, "cpu"           # the health check asks a WhisperModel for its .model.device
        self.judge = Judge(self, Path(folder) / "bpe.vocab")

    def told(self, ids, state):
        """What the model expects after these pieces: (that, its memory)."""
        out = self.decoder.run(None, dict(zip(self.takes, (np.array([ids], np.int32), np.array([len(ids)], np.int32), *state))))
        return out[0], out[2:]

    def encode(self, sound):
        taken = features(sound)
        out, n = self.encoder.run(None, dict(audio_signal=taken[None], length=np.array([taken.shape[1]], np.int64)))
        return out[:, :, :int(n[0])]

    def bar(self, language):
        """The pieces that nobody writes in this language: a short "Stop" came out as "\u0421\u0442\u043e\u043f" and as "\u00c7a"."""
        kind = "plain" if language == "en" else "greek" if language == "el" else "cyrillic" if language in ("ru", "uk", "bg") else "latin"
        if kind not in self.bars:
            alien = dict(plain=r"[^\W\d_a-zA-Z]", latin=r"[\u0370-\u052f]", greek=r"[\u0400-\u052f]", cyrillic=r"[\u0370-\u03ff]")[kind]
            self.bars[kind] = np.array([1e4 * bool(re.search(alien, p)) for p in self.pieces], np.float32)
        return self.bars[kind]

    def write(self, sound, language="en"):
        """[(piece, at which step, how sure as a logarithm)]"""
        heard = self.last.sound = self.encode(sound)
        (after, state), at, here, out, bar = self.nothing, 0, 0, [], self.bar(language)
        while at < heard.shape[2]:
            got = self.joiner.run(None, dict(encoder_outputs=heard[:, :, at:at + 1], decoder_outputs=after))[0].ravel()
            say, on = got[:self.blank + 1] - bar, int(got[self.blank + 1:].argmax())
            piece = int(say.argmax())
            if piece != self.blank:
                out.append((piece, at, float(-np.log(np.exp(say - say[piece]).sum()))))
                after, state = self.told([piece], state)
                here += 1
            if not on and (piece == self.blank or here >= MOST):
                on = 1
            if on:
                at, here = at + on, 0
        return out

    def words(self, got):
        """[[word, at which step, how sure of its weakest piece]]"""
        out = []
        for piece, at, sure in got:
            text = self.pieces[piece]
            if text.startswith("<") and text.endswith(">"):
                continue
            if text.startswith("\u2581") or not out:
                out.append([text.lstrip("\u2581"), at, sure])
            else:
                out[-1][0] += text
                out[-1][2] = min(out[-1][2], sure)
        return [w for w in out if w[0]]

    def transcribe(self, sound, language=None, task="transcribe", orders=False, **how):
        """As a WhisperModel does it: (parts, about). orders: he talks to TerpPilot and does not dictate, so its names and a stop are listened for."""
        about = SimpleNamespace(language=language, all_language_probs=[(language, 1.0)])
        if task != "transcribe" or language not in KNOWS:
            other = self.own(more=True)
            if not other:
                raise RuntimeError("the speech model for other languages is not on this PC")
            if language is None and task == "transcribe":       # Whisper tells which language that is, and the words are read here if this one knows it
                language, sure, each = other.detect_language(sound)
                about = SimpleNamespace(language=language, all_language_probs=each)
            if task != "transcribe" or language not in KNOWS:
                return other.transcribe(sound, language=language, task=task, **how)
        try:
            parts, timed = [], []
            for a, b in cuts(sound):
                parts.extend(self.parts(sound[a:b], a / RATE, language, orders and not a))
                timed.extend([word, at + a / RATE / STEP, sure] for word, at, sure in self.last.words)
            self.last.words = timed
            for p in parts[1:] and parts:               # half a minute is as sure as all of it. One mumbled piece does not take the rest along
                p.avg_logprob = sum(x.sure for x in parts) / sum(len(x.tokens) for x in parts)
        except Exception as e:                  # no memory left, for one. He said it all the same
            self.why = str(e)[:300]
            other = self.own(more=language != "en")
            if not other:
                raise
            return other.transcribe(sound, language=language, task=task, **how)
        return parts, about

    def parts(self, sound, begins, language, orders):
        self.last.sound, self.last.words = None, []
        if len(sound) < RATE // 10:             # a click
            return []
        got = self.write(sound, language)
        said = self.words(got)
        if orders and len(sound) >= RATE // 4:
            few = len(said) < 2 or len(said) < 4 and sum(s for *_, s in got) < -.4 * len(got)          # a word, or some that it hardly made out
            if few and self.last.sound.shape[2] <= 75 and (stop := self.stopped(said)):
                got, said = [(self.judge.split(stop)[0], 0, 0.0)], [[stop, said[0][1] if said else 0, 0.0]]
            elif language == "en" and said:
                said = self.addressed(said)
        self.last.words = said
        if not said:
            return []
        sure = TRUST * sum(s for *_, s in got)
        text, unsure = " ".join(w for w, *_ in said), orders and sure / len(got) < YES
        if unsure:
            import words
            unsure = words.verdict(text) is True
        return [SimpleNamespace(text=text, start=begins + said[0][1] * STEP, end=begins + said[-1][1] * STEP + .3, tokens=[p for p, *_ in got],
                                sure=sure, avg_logprob=sure / len(got), no_speech_prob=float(unsure), compression_ratio=1.0)]

    def stopped(self, said):
        """A word or two, or none though there was something: is it a stop that it did not make out? Then that, or nothing."""
        import likely
        text = " ".join(w for w, *_ in said)
        heard = re.sub(r"\W+", " ", text).strip()
        if heard.casefold() in ("stop", "cancel", "no"):        # however unsure it is of that
            return text
        was, best = self.judge.weigh(text.split())[0], (STOP, "")
        for word in STOPS if heard else STOPS[:1]:              # out of silence only a stop
            alike = not heard or likely.Sounds([word.strip(".")]).near(likely.sound(heard))[0] < CLOSE
            best = max(best, (self.judge.weigh([word])[0] - was + (0 if alike else STOP + 1), word))
        return best[1]

    def addressed(self, said):
        """The sentence with the name of TerpPilot or an app in front, if that is what the sound says: "Hey turp" and "HOMP" are how it writes what it never learned."""
        import likely
        plain = lambda text: re.sub(r"[\W_]+", " ", text).casefold().strip() + " "
        text = plain(" ".join(w for w, *_ in said[:6]))
        if any(text.startswith(plain(n)) for n in NAMES):
            return said
        names, tries = likely.Sounds(list(NAMES)), []
        for k in range(1, min(6, len(said)) + 1):
            if k < len(said) and said[k][1] > 45:       # that name is no four seconds long
                break
            tries += [(float(far), k, name) for name, far in zip(NAMES, names.near(likely.sound(" ".join(w for w, *_ in said[:k])))) if far < NEAR]
        whole, best, was = self.last.sound, (0, None), {}
        for far, k, name in sorted(tries)[:3]:
            self.last.sound = whole[:, :, :max(1, said[k][1]) if k < len(said) else None]
            if k not in was:
                was[k] = self.judge.weigh([w for w, *_ in said[:k]])[0]
            fits = self.judge.weigh(name.split())[0] - was[k] - NAMES[name]
            best = max(best, (fits, (k, name)), key=lambda b: b[0])
        self.last.sound = whole
        if not best[1]:
            return said
        k, name = best[1]
        return [[w, said[0][1], 0.0] for w in name.split()] + said[k:]

    def own(self, stays=False, more=False):
        """This PC's Whisper, or None. more: one that knows more than English."""
        more = more or self.many
        with self.one:
            if more not in self.mine:
                try:
                    self.mine[more] = self.spare(more) if self.spare else None
                except Exception:               # that model is not here
                    self.mine[more] = None
            return self.mine[more]


class Judge:
    """How well other words fit the sound that was heard last. The same questions as likely.Judge answers with Whisper."""
    slow = True

    def __init__(self, model, vocab):
        self.net = model
        with open(vocab, encoding="utf-8") as f:
            self.rank = {line.partition("\t")[0]: n for n, line in enumerate(f)}

    @functools.lru_cache(2000)
    def split(self, word):
        """A word as the pieces it was taught: the two neighbours that are most often together become one, again and again."""
        out = list("\u2581" + word)
        while len(out) > 1:
            best, at = min((self.rank.get(a + b, math.inf), n) for n, (a, b) in enumerate(zip(out, out[1:])))
            if best == math.inf:
                break
            out[at:at + 2] = [out[at] + out[at + 1]]
        return tuple(self.rank.get(p, 0) for p in out)

    def weigh(self, said):
        """The total for a sentence, given as a list of words, and how sure each word of it is, 0 to 1. All ways to spread it over the sound are summed up."""
        net, each = self.net, [self.split(w) for w in said]
        ids, heard = [i for w in each for i in w], net.last.sound
        after = np.concatenate((net.nothing[0], net.told(ids, net.nothing[1])[0]), 2) if ids else net.nothing[0]
        out = net.joiner.run(None, dict(encoder_outputs=heard, decoder_outputs=after))[0][0][:, :, :net.blank + 1]         # step, how much is said already, piece
        top = out.max(2)
        total = np.log(np.exp(out - top[:, :, None]).sum(2)) + top
        rest = out[:, :, net.blank] - total
        next_ = out[:, np.arange(len(ids)), ids] - total[:, :-1]
        way = np.full(len(ids) + 1, -np.inf)
        way[0] = 0
        for t in range(len(out)):
            for u in range(len(ids)):           # several pieces can begin in one step
                way[u + 1] = np.logaddexp(way[u + 1], way[u] + next_[t, u])
            way += rest[t]
        best, at = np.exp(next_.max(0)) if ids else [], 0
        sure = []
        for w in each:
            sure.append(float(best[at:at + len(w)].min()))
            at += len(w)
        return float(way[-1]), sure

    def times(self, said, seconds):
        """From when to when each word was said."""
        had = getattr(self.net.last, "words", [])
        plain = lambda w: re.sub(r"\W", "", w).casefold()
        if [plain(w) for w, *_ in had] != [plain(w) for w in said]:
            raise ValueError("these are other words")
        at = [a * STEP for _, a, _ in had] + [seconds]
        return [(w, a, min(b, seconds)) for w, a, b in zip(said, at, at[1:])]

    def pieces(self, name):
        return sum(len(self.split(w)) for w in name.split())

    def rare(self, word):
        """0 for a word people use all the time, 1 for one the model knows, 2 for one it has put together from pieces."""
        ids = min((self.split(w) for w in (word, word.capitalize())), key=len)
        return 2 if len(ids) > 1 else int(ids[0] >= 4000)


def load(threads=4, spare=None, folder=None):
    """The model, once it has read something. Raises what is wrong with it."""
    folder = folder or kept()
    if not folder:
        raise FileNotFoundError("the speech model Parakeet is not on this PC, or only a part of it")
    try:
        model = Model(folder, threads, spare)
        model.write(np.zeros(RATE, np.float32))
        return model
    except Exception as e:
        raise RuntimeError("the files of the speech model Parakeet are damaged, or this PC cannot run them") from e


if __name__ == "__main__":
    if sys.argv[1:] == ["--load"]:
        fetch()
    load()
    print(f"Parakeet is here and works: {kept()}")
