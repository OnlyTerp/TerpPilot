"""A model server of the arena's own, with the address of any other (/v1/chat/completions). It is slow like a real one, knows the way through the ten jobs and reads what it needs from what TerpPilot shows it:
it does not know what a program holds. Whoever asks is told apart by the goal in the question, so it serves one pair of hands or six, and counts what each one cost. Trouble: late, wrong, twice."""
import http.server, json, random, re, threading, time, traceback

WINDOW = re.compile(r'^Window: ("(?:[^"\\]|\\.)*")', re.M); OPEN = re.compile(r'"window": ?(\d+),"app": ?"[^"]*","title": ?("(?:[^"\\]|\\.)*")'); GOAL = re.compile(r'[Gg]oal(?: is (?:still|really))?: ("(?:[^"\\]|\\.)*")')
say = lambda **x: json.dumps(x, ensure_ascii=False)
tokens = lambda text: len(text) // 4          # an estimate, the same for everybody
flat = lambda s: " ".join(str(s).split()).casefold()


class Way:
    """How far one conversation got."""
    fields, lied = None, False
    def __init__(self, moves): self.todo, self.read, self.looks, self.view = [dict(m, sent=0) for m in moves], {}, 0, ""
    def whole(self, text):
        """The window in full, also when only the changes were told."""
        mark = "The window is as described before"
        if WINDOW.search(text): self.view = text; return text
        if mark not in text: return self.view + "\n" + text
        lines = text[text.index(mark):].split("\n"); gone, new = [x[2:] for x in lines if x.startswith("- ")], [x[2:] for x in lines if x.startswith("+ ")]; number = lambda x: (re.match(r'\{"id":\d+|\[\d+\]', x) or [None])[0]; over = {number(x) for x in new} - {None}
        kept = [x for x in self.view.split("\n") if number(x) not in over and not any(number(x) and number(x) == number(g) for g in gone)] if gone or new else self.view.split("\n")
        self.view = "\n".join(kept + new); return self.view
    def next(self, text):
        fresh = text; text = self.whole(text)
        win = (WINDOW.findall(text) or ['""'])[-1]; win = json.loads(win); rows = [(r["id"], r["role"], r["name"]) for r in map(json.loads, re.findall(r'^\{"id":.*\}$', text, re.M)) if "name" in r] + [(int(i), role, json.loads(n)) for i, role, n in re.findall(r'^\[(\d+)\] (\w+) ("(?:[^"\\]|\\.)*")', text, re.M)]
        plain = lambda x: x.replace("\\n", "\n").replace('\\"', '"'); seen = plain(text); told = plain("\n".join(x for x in fresh.split("\n") if not x.startswith("- "))) if "except here" in fresh else seen
        while self.todo:
            m = self.todo[0]; here = win.startswith(m["win"])
            if here:
                for name, how in m.get("read", {}).items():
                    if hit := re.search(how, seen): self.read[name] = hit[1].strip()
            if here and (m.get("until") and re.search(m["until"], told) and all(k in self.read for k in m.get("read", {})) or m["sent"] and not m.get("until") and not any(name.startswith(m["gone"]) for _, _, name in rows if m.get("gone"))): self.last = m; self.todo.pop(0); self.looks = 0; continue
            break
        else:
            hit = None; check = [dict(gone=self.last["gone"])] if getattr(self, "last", None) and self.last.get("gone") else [dict(shows=hit[0][:40])] if (last := getattr(self, "last", None)) and last.get("until") and win.startswith(last["win"]) and (hit := re.search(last["until"], seen)) else []; hit = hit if check and hit else None
            if getattr(self, "fields", None):          # a pair of hands in a crew: what it found, and the very words that show it
                words = {k: self.read[k] for k in self.fields if k in self.read} or {self.fields[0]: hit[0] if hit else "nothing"};
                return say(do="answer", say=json.dumps(dict(words, seen=hit[0] if hit else next(iter(words.values())))))
            found = "; ".join(f"{k}: {v}" for k, v in self.read.items())[:300]
            return say(do="done", **(dict(expect=check) if check else {}), say="It is done." + (f" I found {found}." if found else ""))
        if not here:
            at = next((n for n, t in OPEN.findall(text) if json.loads(t).startswith(m["win"])), None)
            if at: return say(do="window", window=int(at))
            self.looks += 1; time.sleep(.5); return say(do="look") if self.looks < 4 else say(do="fail", say=f"The window {m['win']} is not open.")
        if m["sent"] > 3: return say(do="fail", say=f"I could not finish in {m['win']}.")
        out, lines = [], m["do"].splitlines(); m["at"] = m.get("at", 0) % len(lines)
        for n, line in enumerate(lines[m["at"]:], m["at"]):
            do, _, rest = line.partition(" ")
            if do == "look":
                out.append(say(do="look"))
                if n + 1 == len(lines): continue
                m["at"] = n + 1; self.looks = 0; return "\n".join(out)          # he reads before he goes on
            if do == "menu": rest = re.sub(r"> (\w+)$", r'> "\1"', rest)
            label, value = re.fullmatch(r"<(.+?)>(?: (.+))?", rest).groups()
            if "{best}" in label: label = label.replace("{best}", str(min(range(len(m["needs"])), key=lambda i: int(re.sub(r"\D", "", self.read.get(m["needs"][i], "0")) or 0))))
            kinds = ("Edit", "Document", "ComboBox", "CheckBox", "DataItem", "edit", "document", "combobox", "checkbox", "spinner") if do == "set" else None
            hits = [i for i, role, name in rows if name == label and (not kinds or role in kinds)] or [i for i, role, name in rows if name.startswith(label) and (not kinds or role in kinds)] or [i for i, role, name in rows if name == label]
            if not hits and out: out.append(say(do="look")); m["at"] = n; self.looks = 0; return "\n".join(out)          # that comes up only now
            if not hits:
                self.looks += 1; self.lost = label
                if self.looks > 5: return say(do="fail", say=f"I do not see {label} in {m['win']}.")
                if self.looks > 1: return say(do="scroll", to=label) + "\n" + say(do="look")
                return say(do="look")
            if do == "click": out.append(say(do="click", id=hits[0]))
            elif do == "menu": out.append(say(do="menu", id=hits[0], path=[json.loads(value)]))
            else:
                value = json.loads(value) if value.startswith('"') else self.read.get(value[1:-1])
                if value is None: return say(do="fail", say=f"I do not know what belongs into {label}.")
                out.append(say(do="set", id=hits[0], value=value))
        m["sent"] += 1; m["at"] = 0; self.looks = 0; return "\n".join(out)


class Model:
    def __init__(self, job, first=.9, rate=70, trouble=(), planner=None):
        """trouble: {"late": seconds, "wrong": chance, "twice": chance} by part id, or by "" for all. planner(text) answers what is no question of a pair of hands."""
        self.job, self.first, self.rate, self.trouble, self.planner, self.ways, self.asked, self.gate, self.r = job, first, rate, dict(trouble), planner, {}, [], threading.Lock(), random.Random(job["seed"]); model = self; self.now = 0; self.most = 0
        class Site(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): b = b'{"object":"list","data":[{"id":"scripted","object":"model"}]}'; self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            def do_POST(self):
                x = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if "messages" not in x: self.send_response(404); self.send_header("Content-Length", "0"); self.end_headers(); return
                with model.gate: model.now += 1; model.most = max(model.most, model.now)
                row = dict(t=time.time_ns() / 1e6, read=sum(tokens(str(m["content"])) for m in x["messages"]), new=tokens(str(x["messages"][-1]["content"])))
                try:
                    row["asked"] = str(x["messages"][-1]["content"])[:12000]
                    try: who, text = model.answer(x["messages"])
                    except Exception as e: row["broke"] = "".join(traceback.format_exception(e))[-1500:]; who, text = "?", say(do="fail", say=f"The arena's own model broke: {e!r}")
                    row.update(who=who, wrote=tokens(text), text=text); t = model.trouble.get(who) or model.trouble.get("") or {}; time.sleep(model.first + t.get("late", 0)); self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
                    def chunk(delta, why=None, **more): self.wfile.write(b"data: " + json.dumps(dict(id="a", object="chat.completion.chunk", created=1, model="scripted", choices=[dict(index=0, delta=delta, finish_reason=why)], **more)).encode() + b"\n\n"); self.wfile.flush()
                    for line in text.splitlines(True): time.sleep(tokens(line) / model.rate); chunk(dict(content=line))
                    chunk({}, "stop", usage=dict(prompt_tokens=row["read"], completion_tokens=row["wrote"], total_tokens=row["read"] + row["wrote"])); self.wfile.write(b"data: [DONE]\n\n"); row["whole"] = True
                except OSError: row["whole"] = False
                finally:
                    row["end"] = time.time_ns() / 1e6
                    with model.gate: model.now -= 1; model.asked.append(row)
        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True
            def handle_error(self, *a): pass
        self.server = Server(("127.0.0.1", 0), Site); threading.Thread(target=self.server.serve_forever, daemon=True).start(); self.address = f"http://127.0.0.1:{self.server.server_port}/v1"

    def meant(self, goal):
        """The parts of the job that this goal is about."""
        g, parts = flat(goal), self.job["parts"]
        if flat(self.job["goal"]) in g: return parts
        return [p for p in parts if flat(p["goal"]) in g] or [p for p in parts if flat(p["title"]) in g]
    def plan(self, covers=False):
        """What a good planner would say: the parts of the job, each with its window. One piece, when it cannot be split."""
        parts = self.job["parts"]; at = {p["id"]: i + 1 for i, p in enumerate(parts)}; reads = lambda p: [k for m in p["moves"] for k in m.get("read", {})]
        if len(parts) < 2 or self.job.get("serial"): return say(parts=[], join="results")
        return say(parts=[dict(order=p["goal"], where=self.job["windows"][p["where"][0]]["title"], fields=reads(p) or ["result"], mode="read" if reads(p) else "write", needs=[at[n] for n in p["needs"]], check="Read it back in the window") for p in parts], join="results", **(dict(covers=[p["words"] for p in parts]) if covers else {}))
    def answer(self, messages):
        text = messages[-1]["content"]; text = text if isinstance(text, str) else "\n".join(p.get("text", "") for p in text)
        if "Owner request: " in text: return "plan", self.plan("covers" in text)
        if text.startswith("Does this exact reading"): return "judge", '{"ok":true}'
        goals = [g for m in messages if m["role"] == "user" and isinstance(m["content"], str) for g in GOAL.findall(m["content"])]
        if not WINDOW.search(text) and not goals or not goals: return "", (self.planner and self.planner(messages)) or ("ok" if "ok only" in text else say(do="look"))
        goal = json.loads(goals[-1]); new = bool(GOAL.match(text)); parts = self.meant(goal); who = "all" if len(parts) == len(self.job["parts"]) > 1 else "+".join(p["id"] for p in parts)
        with self.gate:
            if new or goal not in self.ways: self.ways[goal] = Way([m for p in parts for m in p["moves"]])
            way = self.ways[goal]
            if not parts: return "?", say(do="fail", say="I do not know this job.")
            for name, value in re.findall(r'"(\w+)": ?"((?:[^"\\]|\\.)*)"', goal): name in {k for p in self.job["parts"] for m in p["moves"] for k in m.get("read", {})} and way.read.setdefault(name, value)          # what other pairs of hands found and passed on
            asked = re.search(r"Return one JSON object with fields (\[.*?\])", goal); way.fields = json.loads(asked[1]) if asked else None
            out = way.next(text); t = self.trouble.get(who) or self.trouble.get("") or {}
            if self.r.random() < t.get("lies", 0) and '"set"' in out and not way.lied: way.lied = True; out = say(do="answer", say=json.dumps({(way.fields or ["result"])[0]: "Saved", "seen": "Saved"})) if way.fields else say(do="done", say="It is all done.")          # it says that it is done, and is not
            if self.r.random() < t.get("wrong", 0): out = out.replace('"id": ', '"id": 9')
            if self.r.random() < t.get("twice", 0): out = out + "\n" + out
        return who, out
    def cost(self): return dict(calls=len(self.asked), read=sum(r["read"] for r in self.asked), new=sum(r["new"] for r in self.asked), wrote=sum(r.get("wrote", 0) for r in self.asked), at_once=self.most)
    def close(self): self.server.shutdown(); self.server.server_close()
