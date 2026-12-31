"""What a command left behind, for whoever has to decide what to do next: how it ended, both ends of what it printed, and every line that speaks of an error, wherever it stood.

- A code that nobody knows stays unknown. It is never taken for success or for a failure.
- Error text behind exit 0 is a doubt and not a failure: it can be a log that was only read.
- A cut is always told.
- FailureMemory says when the very same command would run again after it failed, with nothing changed since.

Nothing is run here. What is shown went through privacy.clean().
"""
import hashlib
import os
import re
import time
from collections import OrderedDict
from dataclasses import asdict, dataclass, field

import privacy
from dataread import uncut

LINES, WIDTH = 40, 300              # error lines that are kept, and letters of each
AROUND = 4000                       # letters that are cleaned beyond a cut, because the word before a secret can be what gives it away
CODES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")          # colours and other orders for a terminal
KEY = re.compile(r"-----BEGIN [\w ]*PRIVATE KEY.*?(?:-----END [\w ]*-----|\Z)", re.S)
TRACE = re.compile(r"^\W*Traceback \(most recent call last\)")
FRAME = re.compile(r'^\s*File ".*", line \d+')
# Certainly the words of something that went wrong. "0 errors" and "error: 0" are not
STRONG = re.compile(r"^\W*Traceback \(most recent call last\)|^\s*(?:E\s+)?(?:[\w.]+\.)?\w*(?:Error|Exception)(?::(?!\s*(?:0|none)\s*$)|\s*$)|(?<!\b0 )\bFAIL(?:ED|URE)?\b(?!\s*[:=]\s*0\b)|"
                    r"\b(?i:(?:fatal |internal |compiler |syntax |type |runtime )?error)(?:\s?\[\w+\]|\s[A-Z]{1,5}\d+)?\s?:(?!\s*(?:0\b|none\b|null\b|false\b))|(?i:(?<!\w)fatal:)|\bnpm ERR!|"
                    r"(?i:(?<!\w)[1-9]\d* (?:failed|failures?|errors?)\b|\bunhandled (?:exception|rejection)|\bsegmentation fault|\bcore dumped|\bpanicked at\b|^panic:|\bcommand not found\b|is not recognized as (?:an internal|the name|a name)|"
                    r"\bno such file or directory\b|\bthe system cannot find\b|\bpermission denied\b|\baccess is denied\b|\bundefined reference to\b|\bout of memory\b|\bbuild failed\b|\+ FullyQualifiedErrorId\b)")
# Worth a look when it did fail
WEAK = re.compile(r"(?i)(?<!\b0 )(?<!\bno )\b(?:errors?|failed|failures?|failing|exception|cannot|can't|could not|unable to|denied|invalid|missing|not found|timed out|refused|aborted)\b(?!\s*[:=]\s*0\b)")


@dataclass(frozen=True)
class CommandReceipt:
    command: str
    exit_code: int | None           # None: nobody knows how it ended
    duration_ms: float
    stdout_head: str                # all of it when it is short, and then there is no tail
    stdout_tail: str
    stderr_tail: str
    error_lines: list[str] = field(default_factory=list)
    truncated: bool = False
    doubt_on_zero_exit: bool = False
    fingerprint: str = ""

    @property
    def exit(self):
        return "unknown" if self.exit_code is None else str(self.exit_code)

    @property
    def failed(self):
        """Only what is known: not when the code is unknown, and not for a doubt."""
        return self.exit_code not in (None, 0)

    def as_dict(self):
        return asdict(self) | {"exit": self.exit}

    def text(self):
        """As the planner reads it."""
        out = [f"$ {self.command[:500]}", f"exit: {self.exit}, {self.duration_ms / 1000:.1f} s"]
        if self.doubt_on_zero_exit:
            out.append("doubt: it ended with 0, but the output speaks of errors. That can also be a log that was only read")
        if self.error_lines:
            out += ["error lines:", *("  " + x for x in self.error_lines)]
        if self.stdout_head:
            out += ["output:", self.stdout_head]
        if self.stdout_tail:
            out += ["[some of the output is left out here]", self.stdout_tail]
        if self.stderr_tail:
            out += ["error output:", self.stderr_tail]
        if self.truncated:
            out.append("cut: this is not all that it printed")
        return "\n".join(out)


def fingerprint(command):
    """The same for the same command only. Nothing inside is evened out: a changed space can be the correction."""
    return hashlib.sha256(command.replace("\r\n", "\n").strip().encode("utf-8", "surrogatepass")).hexdigest()[:24]


def _plain(text):
    text = CODES.sub("", text or "").replace("\r\n", "\n")
    return (KEY.sub(privacy.GONE, text) if "PRIVATE KEY" in text else text).strip("\n")


def _head(text, most):
    """The beginning, up to the end of a line where there is one."""
    text = privacy.clean(uncut(text[:most + AROUND]))[:most]
    at = text.rfind("\n", most // 2)
    return text[:at] if at > 0 else text


def _tail(text, most):
    text = privacy.clean(uncut(text[-most - AROUND:], front=True) if len(text) > most + AROUND else text)[-most:]
    at = text.find("\n", 0, most // 2)
    return text[at + 1:]


def _around(line, hit=None):
    """The line, or the part of a very long one where the error stands. hit: what was found in it."""
    at, words = (hit.start(), hit[0]) if hit else (0, "")
    start, end = max(0, at - AROUND), at + AROUND
    before, after = line[start:at], line[at:end]
    before = privacy.clean(uncut(before, front=True) if start else before)
    line = privacy.clean(before + (words + uncut(after[len(words):]) if end < len(line) else after)).strip()
    if len(line) <= WIDTH:
        return line
    start = min(max(0, len(before) - WIDTH // 3), len(line) - WIDTH)
    return "..." * (start > 0) + line[start:start + WIDTH] + "..." * (start + WIDTH < len(line))


def _errors(text, failed):
    """({line: (what was found in it, is it certain)}, in their order). Of a traceback the last place and what it says at the end."""
    out, trace, frame = {}, False, ""
    for line in text.splitlines():
        if not line.strip():
            continue
        strong = STRONG.search(line)
        if TRACE.search(line):
            trace, frame = True, ""
            out[line] = strong, True
        elif trace:
            if FRAME.match(line):
                frame = line
                continue
            if line[0].isspace():
                continue
            if frame:
                out[frame] = None, True
            out[line] = strong, True            # whatever the exception is called
            trace = False
            continue
        if line not in out and (hit := strong or failed and WEAK.search(line)):
            out[line] = hit, bool(strong)
    return out


def _chosen(found, room):
    """(the lines that fit, was one left out). The certain ones go first, and of too many the first and the last: the cause, and the sum of it."""
    sure = [x for x, (_, certain) in found.items() if certain]
    order = [x for pair in zip(sure, reversed(sure)) for x in pair] + list(found)
    few = set(list(dict.fromkeys(order))[:2 * LINES])          # of thousands only these are cleaned
    lines = {x: _around(x, found[x][0]) for x in found if x in few}
    kept, left = set(), room
    for x in order:
        if x in lines and x not in kept and len(kept) < LINES and len(lines[x]) <= left:
            kept.add(x)
            left -= len(lines[x]) + 1
    return [text for x, text in lines.items() if x in kept], len(kept) < len(found)


def build_receipt(command, stdout, stderr="", exit_code=None, duration_ms=0.0, max_chars=4000):
    """max_chars is for all of the output that is shown: about half for what it printed, a quarter for its error output and a quarter for the error lines."""
    out, err, part = _plain(stdout), _plain(stderr), max(max_chars, 400) // 4
    found = _errors(out, exit_code not in (None, 0)) | _errors(err, exit_code not in (None, 0))
    lines, left = _chosen(found, part)
    long = len(out) > 2 * part
    return CommandReceipt(privacy.clean(command), exit_code, float(duration_ms),
                          _head(out, part) if long else privacy.clean(out), _tail(out, part) if long else "",
                          _tail(err, part) if len(err) > part else privacy.clean(err),
                          lines, long or len(err) > part or left, exit_code == 0 and any(sure for _, sure in found.values()), fingerprint(command))


class FailureMemory:
    """Which commands failed lately, and where. The same one again is refused until something is different: the command, its folder, what the host calls the state (state=, such as
    a hash of the project), a changed(), or enough time for something outside, such as a server, to have come back."""

    def __init__(self, most=64, minutes=10, clock=time.monotonic):
        self.most, self.age, self.clock, self.failed = most, minutes * 60, clock, OrderedDict()

    @staticmethod
    def _place(cwd):
        return os.path.normcase(os.path.abspath(cwd)) if cwd else ""

    def record(self, receipt, cwd="", state=""):
        """An unknown end and a doubt are no failures. One that went well is forgotten."""
        key = receipt.fingerprint, self._place(cwd)
        if receipt.failed:
            self.failed[key] = state, self.clock()
            self.failed.move_to_end(key)
            while len(self.failed) > self.most:
                self.failed.popitem(last=False)
        elif receipt.exit_code == 0:
            self.failed.pop(key, None)

    def changed(self):
        """Something was edited or installed: everything may be tried again."""
        self.failed.clear()

    def should_refuse_exact_repeat(self, cmd, cwd="", state=""):
        had = self.failed.get((fingerprint(cmd), self._place(cwd)))
        return bool(had) and had[0] == state and self.clock() - had[1] < self.age
