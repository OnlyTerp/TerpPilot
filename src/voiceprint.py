"""Tells the voices of a call apart, on this PC: who spoke now is who spoke before. It knows no names, minutes.py finds those in what is said.

A small model by the WeSpeaker project turns a few words of sound into 512 numbers, which lie close together for one voice and far apart for two. They are kept in memory for one call only.
It is fetched once, after a yes: 28 MB from Hugging Face. Without it the notes still say what was said, but not which of the others said it.
"""
import functools
import hashlib
import os

import light                                    # noqa: F401  numpy with less memory
import numpy as np

REPO, VERSION, FILE = "Wespeaker/wespeaker-voxceleb-campplus-LM", "c5e01c6fcffcce160861e7e79782828320192b5c", "voxceleb_CAM++_LM.onnx"
SIZE, SHA = 29292449, "1068e4ac3a76bb9c769e6816ef30bf89363f6e966f1d938210cb8ed4038f8e93"
RATE = 16000
LEAST, SURE = .5, 1.1                           # seconds of a voice: less says nothing, and only from so many on it helps to find out how many voices there are
APART = .58                                     # two groups that are less alike than this, each with each, are two people. In eight made calls the same voice was .65 and more, two different women up to .55
WEAK, CLEAR = .42, .08                          # a word or two belong to the nearest voice, if it is as near as this and nearer than the next one by so much
MOST = 400                                      # pieces that are compared with each other. In a longer call the rest goes to the nearest voice


def kept():
    """The file, if it is on this PC. Never asks the internet."""
    try:
        from huggingface_hub import try_to_load_from_cache
        at = try_to_load_from_cache(REPO, FILE, revision=VERSION)
        return at if isinstance(at, str) and os.path.getsize(at) == SIZE else None
    except (OSError, ImportError):
        return None


def fetch():
    """Puts it on this PC. What is not the very file is deleted again. Runs in a program of its own: this one may not ask the internet for models."""
    from huggingface_hub import hf_hub_download
    at = hf_hub_download(REPO, FILE, revision=VERSION)
    with open(at, "rb") as f:
        right = hashlib.file_digest(f, "sha256").hexdigest() == SHA
    if not right:
        os.remove(os.path.realpath(at))
        raise OSError("the file came damaged")
    return at


@functools.cache
def scale():
    """How 256 frequencies become 80 bands, as the model was taught (Kaldi's), and the window over each piece."""
    mel = lambda f: 1127 * np.log(1 + np.asarray(f, float) / 700)
    low, high = mel(20), mel(RATE / 2)
    wide, at = (high - low) / 81, mel(np.arange(256) * RATE / 512)
    left = low + np.arange(80)[:, None] * wide
    bands = np.maximum(0, np.minimum((at - left) / wide, (left + 2 * wide - at) / wide))
    return np.pad(bands, ((0, 0), (0, 1))).astype(np.float32).T, (.54 - .46 * np.cos(2 * np.pi * np.arange(400) / 399)).astype(np.float32)


def features(sound):
    bands, window = scale()
    x = np.lib.stride_tricks.sliding_window_view(sound * 32768, 400)[::160].astype(np.float32)
    x = x - x.mean(1, keepdims=True)
    x = np.concatenate((x[:, :1] * .03, x[:, 1:] - .97 * x[:, :-1]), 1) * window
    out = np.log(np.maximum(np.abs(np.fft.rfft(x, 512)) ** 2 @ bands, 1.1920929e-7))
    return (out - out.mean(0)).astype(np.float32)


def model():
    """sound -> its place among all voices, or nothing where the file is missing or broken."""
    if not (at := kept()):
        return None
    try:
        import onnxruntime as ort
        how = ort.SessionOptions()
        how.intra_op_num_threads, how.inter_op_num_threads = 2, 1
        run = ort.InferenceSession(at, how, providers=["CPUExecutionProvider"]).run
    except Exception:
        return None

    def place(sound):
        top = float(np.abs(sound).max()) if len(sound) else 0.0
        if len(sound) < LEAST * RATE or not top:
            return None
        got = run(None, dict(feats=features(sound * (.7 / top))[None]))[0][0]
        return got / np.linalg.norm(got)
    return place


def tell_apart(places, longs, people=0):
    """The number of the voice for each piece, from 1 in the order in which they come up, and -1 where that is not certain. All that is known by now is looked at together: at its first words nobody
    can tell whether a voice is new. people: how many others are in the call, if that is known. Then there are no more voices than that."""
    out = [-1] * len(places)
    firm = [i for i, (p, n) in enumerate(zip(places, longs)) if p is not None and n >= SURE]
    if not firm:
        return out
    some = sorted(sorted(firm, key=lambda i: -longs[i])[:MOST])
    all_ = np.stack([places[i] for i in some])
    sums, many, groups = (all_ @ all_.T).astype(np.float64), np.ones(len(some)), [[i] for i in some]        # sums: how alike two groups are, over all their pairs
    np.fill_diagonal(sums, -np.inf)
    while len(groups) > 1:
        mean = sums / np.outer(many, many)
        i, j = sorted(np.unravel_index(int(mean.argmax()), mean.shape))
        big = sum(sum(longs[k] for k in g) > 2.5 for g in groups)
        if mean[i, j] < APART and not (people and big > people and mean[i, j] > .3):
            break
        sums[i] += sums[j]
        sums[:, i] = sums[i]
        sums[i, i] = -np.inf
        many[i] += many[j]
        groups[i] += groups[j]
        del groups[j]
        sums, many = np.delete(np.delete(sums, j, 0), j, 1), np.delete(many, j)
    groups = [g for g in groups if sum(longs[k] for k in g) >= 1.6] or groups
    middle = np.stack([sum(places[k] * min(longs[k], 6) for k in g) for g in groups])
    middle /= np.linalg.norm(middle, axis=1, keepdims=True)
    for n in sorted(range(len(groups)), key=lambda n: sum(longs[k] for k in groups[n])):         # one sentence that came out odd is no new person, if one voice is clearly the nearest
        near = np.sort(np.delete(middle @ middle[n], n))
        if len(groups) > 1 and sum(longs[k] for k in groups[n]) < 4 and len(near) and near[-1] > WEAK and (len(near) < 2 or near[-1] - near[-2] > CLEAR):
            to = max((k for k in range(len(groups)) if k != n), key=lambda k: float(middle[k] @ middle[n]))
            groups[to], groups[n], middle[n] = groups[to] + groups[n], [], 0
    for n, g in enumerate(groups):
        for k in g:
            out[k] = n
    for i, place in enumerate(places):
        if out[i] < 0 and place is not None:
            near = middle @ place
            best = int(near.argmax())
            rest = np.delete(near, best)
            if near[best] > WEAK and (not len(rest) or near[best] - rest.max() > CLEAR):
                out[i] = best
    order = {}
    return [-1 if n < 0 else order.setdefault(n, len(order) + 1) for n in out]


if __name__ == "__main__":
    print(fetch())
