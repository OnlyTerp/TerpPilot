"""Extra planning turns for a fixed set of empty fields in one native window.

Only exact, distinct readbacks earn time. Labels retain digits, since "Row 1"
and "Row 2" can be different people. No click, submission or navigation here.
"""
from __future__ import annotations

import re

from .core import Row, Screen, Unsure, flat

# The length limit is also the number of edits one Undo can hold.
MAX_FIELDS = 60
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
REQUEST = re.compile(r"(?:(?:please|can you|could you|would you) )*fill(?: in| out)? (?:all(?: the| these)?|every) "
                     r"(?:(\d{1,2}|" + "|".join(NUMBERS) + r") )?(?:empty |blank )?(?:text )?fields?"
                     r"(?: (?:on|in) (?:this|the) (?:window|form))?(?: (?:with|using|from) .+)?[.?!]?")
LIMIT = re.compile(r"\b(?:except|only|unless|until|skip|leave|avoid|before|after|don['’]t|do not|then|submit|save|click|send|stop|wait|if)\b")
CHANGED = "the fields or their contents changed, so I left the rest alone"


def target(s: Screen) -> tuple:
    return s.key, s.pid, s.bundle, s.title


def identities(s: Screen, shell) -> dict[int, tuple] | None:
    if s.partial or s.is_browser or s.url or s.dialog or not s.pid or not s.bundle:
        return None
    found = {}
    for row in s.rows:
        if row.web or row.secret or row.kind in ("tab", "area"):
            return None
        if row.kind != "field":
            continue
        if not row.enabled or not (row.label or row.hint).strip() or shell(s, row):
            return None
        ref = s.field_ref(row)
        if ref is None or row.id in found:
            return None
        found[row.id] = (ref, row.label, row.hint)
    return found


class Form:
    def __init__(self, s: Screen, fields: dict[int, tuple], shell):
        self.window = target(s)
        self.fields, self.shell = fields, shell
        self.written: dict[int, str] = {}
        self.tried: set[int] = set()

    @classmethod
    def start(cls, goal, s, shell):
        line = flat(goal).casefold()
        request = REQUEST.fullmatch(line)
        if not request or LIMIT.search(line) or not all(hasattr(s, name) for name in ("field_ref", "field_text", "set_field")):
            return None
        fields = identities(s, shell)
        if not fields or not 8 <= len(fields) <= MAX_FIELDS:
            return None
        count = request[1]
        if count and (int(count) if count.isdecimal() else NUMBERS.index(count)) != len(fields):
            return None
        if len({f[0] for f in fields.values()}) != len(fields) or any(r.value for r in s.rows if r.id in fields):
            return None
        return cls(s, fields, shell)

    def check(self, s: Screen) -> None:
        if target(s) != self.window or identities(s, self.shell) != self.fields:
            raise Unsure(CHANGED)
        for r in s.rows:
            if r.id in self.fields and r.value != self.written.get(r.id, ""):
                raise Unsure(CHANGED)

    def before(self, s: Screen, row: Row, value: str) -> None:
        if row.id not in self.fields or row.id in self.tried:
            raise Unsure("I would have to write outside the remaining empty fields")
        if not value.strip() or len(value) > 512 or "\n" in value or "\r" in value:
            raise Unsure("I need a short single line for each field")
        if s.field_text(row) != "":
            raise Unsure(CHANGED)
        self.tried.add(row.id)

    def confirm(self, s: Screen, row: Row, value: str, actual: str | None) -> None:
        if actual != value or s.field_ref(row) != self.fields[row.id][0]:
            raise Unsure("the field did not show the text I wrote")
        self.written[row.id] = value

    def same_field(self, s: Screen, row: Row) -> bool:
        return (target(s) == self.window and row.kind == "field" and row.enabled and not row.secret and not row.web
                and not self.shell(s, row) and (s.field_ref(row), row.label, row.hint) == self.fields.get(row.id))

    def prompt(self) -> str:
        left = [str(i) for i in self.fields if i not in self.written]
        return ("\nUse set only for the remaining empty fields. Do not submit or leave the form. "
                + ("Remaining IDs: " + ", ".join(left) + "." if left else "Every field was read back. End with done and a check."))
