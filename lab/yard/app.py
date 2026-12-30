"""The programs of the yard: small invented ones that nobody has written a rule for. A program is rows with fields, drawn from a description, and what is kept in it is the truth of the world."""
import threading

from devday.little import LOCK, App, Node


class Book(App):
    """Rows with fields. spec: title, what (what a row is called), fields {name: "text", "tick" or [choices]}, rows [{"name": ..., field: value}], quirk (see worlds.py), call (what a field in a row is called: "{f}, {r}", or only "{f}"), saves (nothing counts until its Save is pressed)."""
    cls = "YardWindow"

    def __init__(self, desk, spec):
        super().__init__(desk)
        self.exe, self.spec, self.title = spec["exe"], spec, spec["title"]
        self.pid = desk.program(self.exe)
        self.kept = [dict(r) for r in spec["rows"]]           # the truth
        self.seen = [dict(r) for r in spec["rows"]]           # what stands in the window
        self.says, self.lost, self.quirk = "", 0, spec.get("quirk", "")

    def body(self):
        yield Node("Text", self.spec["title"], level=1)
        if self.says:
            yield Node("Text", self.says, key="says")
        order = sorted(range(len(self.seen)), key=lambda i: self.seen[i]["name"]) if self.quirk == "sorts" else range(len(self.seen))
        for i in order:
            row, kids = self.seen[i], [Node("Text", self.seen[i]["name"], key=f"name{i}")]
            for field, kind in self.spec["fields"].items():
                key, name = f"{field}{i}", self.spec["call"].format(f=field, r=row["name"])
                if kind == "tick":
                    kids.append(Node("CheckBox", name, ticked=bool(row[field]), key=key, do=lambda i=i, f=field: self.change(i, f, not self.seen[i][f])))
                elif kind == "text":
                    kids.append(Node("Edit", name, row[field], key=key, put=lambda v, i=i, f=field: self.change(i, f, v)))
                else:
                    kids.append(Node("ComboBox", name, row[field], key=key, put=lambda v, i=i, f=field, k=kind: self.change(i, f, v) if v in k else False, options=kind))
            yield Node("Group", row["name"], kids=kids, key=f"row{i}")
        if self.spec.get("saves"):
            yield Node("Button", "Save", key="save", do=self.save)
        yield Node("Button", "Help", key="help", do=lambda: None)

    def change(self, i, field, value):
        if self.quirk == "deaf" and not self.lost:            # the first press or text is lost, as in a page that is still loading
            self.lost = 1
            return False
        if self.quirk == "late" and not self.spec.get("saves"):
            threading.Timer(.6, self.put, (i, field, value)).start()
            return False
        self.put(i, field, value)

    def put(self, i, field, value):
        with LOCK:
            self.seen[i][field] = value
            if not self.spec.get("saves"):
                self.kept[i][field] = value
        self.moved()

    def save(self):
        if self.quirk == "refuses":                           # it says so in small letters, and keeps what it had
            self.says = "Not saved: this list is locked."
        else:
            self.kept, self.says = [dict(r) for r in self.seen], "Saved."
        self.moved()
