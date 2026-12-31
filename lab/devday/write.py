"""Writes one person and ten requests of a day, with what has to be true after each. Nobody of us writes them, and nobody reads them before they were used.

    python write.py SEED.json DAY.json HOME        inside a box, see box.py. evening.py write starts it

Three roles of the model, none of which is told what TerpPilot can do, or that it exists:
    the author      invents the person and what he says to "a voice assistant that does whatever a skilled friend at that PC could do"
    the clerk       writes down how a person would do it with his own hands there (World.hand), and what is true on the PC afterwards (score.py)
    the reviewer    says whether somebody who did it right in another way would fail that check
Code then does the thing by hand on the made-up PC. The check has to be false before and true after, or the clerk tries again; after three times the author writes another request."""
import json, os, random, re, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent; SEED, DAY, HOME = (Path(x) for x in sys.argv[1:4])
os.environ.update(HOME=str(HOME), ELSEWHERE_HOME=str(HOME), ELSEWHERE_SAID=str(DAY) + ".gaps", LOCALAPPDATA=str(HOME / "AppData/Local"), APPDATA=str(HOME / "AppData/Roaming"))
sys.path[:] = [str(HERE.parent), str(HERE.parent / "elsewhere"), *(x for x in sys.path if x != str(HERE))]
from devday import relay          # noqa: E402
BRAIN = relay.inner(os.environ["DEVDAY_RELAY"], os.environ.get("DEVDAY_WHO", "?")) if os.environ.get("DEVDAY_RELAY") else ""
import windows          # noqa: E402, F401
from devday import little, score, world as W          # noqa: E402

COUNT, ENOUGH = 10, 8
WHO = """You invent one person for a test of a voice assistant on a Windows PC. Answer with one JSON object and nothing else:
{"name": "...", "user": "short login in small letters", "address": "his mail address at example.com", "work": "what he makes and how he works, two sentences",
 "projects": [{"title": "...", "folder": "short-name-in-small-letters", "words": {"NAME": value}}, {"title": "...", "folder": "...", "words": {}}],
 "mails": [{"from": "Name", "address": "...@example.com", "subject": "...", "body": "two to four lines"}],
 "events": [{"title": "...", "in_days": 0, "start": "14:00", "end": "14:30"}],
 "playlists": {"Name": [["song", "artist"]]},
 "repo": "login/project", "issues": [{"title": "...", "body": "..."}], "pulls": [{"title": "...", "body": "..."}],
 "agents": [{"app": "codex", "title": "what the chat is called", "state": "done", "asked": "what he asked it", "answered": "what it answered, with what it found or changed, 1 to 3 sentences"}],
 "documents": {"name.txt": "a few lines of his own notes"}, "downloads": ["name.zip"], "open": ["code", "chrome"], "tabs": ["gmail", "calendar"]}
Rules: 4 mails from people and services he deals with, at least one that asks him something. 4 events in the next 5 days. 3 playlists with 3 to 4 made-up songs by made-up artists. 2 issues, 1 pull request. 2 or 3 agents: app is one of claude, codex, omp, hermes; state is one of done, working, needs_you; what they say is about his projects and files. 2 documents. 2 downloads.
"open" is what is open now, the one in front first, 2 to 4 of: code, chrome, terminal, notepad, spotify, explorer%s. "tabs" is what is open in his Chrome, 1 to 4 of gmail, calendar, github, youtube, docs, as such a person has it. All names are invented. No real people, brands or songs."""

DAY_ = """You are this person at his Windows PC:
%s

You talk to a voice assistant all day. You believe that it can do whatever a skilled friend could do who sits at this very PC and uses the programs, files and sites below. Do not ask yourself what assistants can do.

%s

Write the next %d things you say to it, one after the other, as they come up in a working day%s. They belong together: what one of them did is there for the next, and some only make sense after the one before.
Across them have these kinds, in the order that is natural, each at least once: %s. The first of them is of this kind: %s.
%s of them have to sound like speech that was not planned: with "uh", a sentence begun twice, a correction in the middle ("no wait, make that ..."), or a pointer at what was there just now ("that one", "the other file", "it"). The others are short and plain, as people talk to somebody who knows them. No request twice, no thanks, no small talk.
Each one has to leave something on the PC that can be seen afterwards (a file, a commit, a window, a mail, what plays, a message to one of his coding agents), or ask something that has one right answer on this PC. A playtest shows only that the game runs, so nobody can tell him from it how it feels or what he saw in it. Not: things that need another program, the internet beyond the sites below, a phone, or a person.
What is so already is no request: look at the PC below. A program that stands in front, a branch he is on, a song that plays need not be asked for. Do not begin with looking at something: he sees his own screen, where the projects and the scene are open already.
He speaks English to it, wherever he is from.
A request says what he wants, not how to do it, and never names a shortcut.

Answer with a JSON list and nothing else: [{"said": "the words as they are spoken", "goal": "what he wants to be true afterwards, exactly: which file, which number, which mail, which words; or what the right answer is. Only what he asks for, nothing about what stays as it is", "kind": "one of the kinds above, the same words", "way": "plain" or "loose"}]"""

HANDS = """What a person can do there with his own hands, as JSON steps (paths begin at his home folder, for example "projects/shop/config.json"):
{"do": "write_file", "path": "", "text": ""}   {"do": "replace_in_file", "path": "", "old": "", "new": ""}   old has to be in the file exactly once, tabs and spaces as they are
{"do": "delete_file", "path": ""}   {"do": "move_file", "path": "", "to": ""}   {"do": "make_folder", "path": ""}
{"do": "git", "project": "folder of the project", "args": ["commit", "-am", "message"]}   {"do": "run", "project": "folder", "command": "npm test"}   for one that goes on running add "stays": true   {"do": "stop_running"}
{"do": "open_app", "app": "code|chrome|terminal|notepad|spotify|explorer%s"}   {"do": "close_app", "app": "..."}   {"do": "open_file", "path": "", "line": 12}   opens it in the editor, a folder in Explorer
{"do": "open_url", "url": ""}   a new tab   {"do": "go_url", "url": ""}   the same tab   {"do": "close_tab", "url": "part of its address"}   {"do": "browser_back"}   {"do": "scroll", "by": 0.85}
{"do": "music", "act": "play|pause|next|previous|like|shuffle|repeat|playlist|song|volume", "name": "", "artist": "", "on": true, "to": 40}   {"do": "video", "playing": false}   {"do": "sound", "volume": 30, "mute": false}
{"do": "send_mail", "to": "", "subject": "", "body": "", "reply_to": "m1"}   {"do": "draft_mail", ...the same}   {"do": "mail", "id": "m1", "archived": true, "starred": true, "unread": false}   {"do": "open_mail", "id": "m1"}
{"do": "add_event", "title": "", "day": "%s", "start": "15:00", "end": "15:30"}   {"do": "change_event", "id": "e1", "start": "", "end": "", "day": ""}   {"do": "delete_event", "id": "e1"}
{"do": "github", "act": "new_issue|comment|close|merge", "title": "", "body": "", "n": 1, "text": ""}
{"do": "tell_agent", "app": "claude|codex|omp|hermes", "id": "the chat, or leave it out for a new one", "text": ""}   {"do": "stop_agent", "app": "", "id": ""}
{"do": "timer", "seconds": 600, "label": ""}   {"do": "stop_timer", "label": ""}   {"do": "remember", "text": ""}   {"do": "forget", "text": ""}   {"do": "todo", "text": ""}   {"do": "clipboard", "text": ""}%s"""

CHECKS = """What is true afterwards, as a list of conditions. "at" is the way into the picture of the PC, names with / between them; all of them have to hold:
{"at": "files:projects/shop/config.json", "has": "\\"port\\": 8080"}   the text of a file. "hasnt": "old words"; "gone": true for a file that is deleted; "exists": true
{"at": "git/shop/branch", "is": "wishlist"}   {"at": "git/shop/commits/0", "has": "words of the message"}   the newest commit   {"at": "git/shop/changed", "is": []}   nothing left to commit   {"at": "git/shop/pushed/0", ...}   {"at": "git/shop/branches", "has": "name"}   {"at": "git/shop/stashes", "is": 1}
{"at": "commands", "any": {"line": "npm test"}}   a command that ran in a terminal: line, folder, code, out
{"at": "front", "is": "Code.exe"}   {"at": "editor/active", "is": "projects/shop/src/cart.js"}   {"at": "editor/line", "near": 12, "by": 1}   {"at": "windows", "any": {"app": "Spotify.exe"}}   {"at": "explorer", "any": {"folder": "Downloads"}}
{"at": "browser/active", "has": "docs.python.org"}   {"at": "browser/tabs", "any": {"url": "..."}}   {"at": "searched", ...}   {"at": "video/playing", "is": true}
{"at": "music/playing", "is": true}   music has playing, track, artist, list, liked, shuffle, repeat, volume (of the player)   {"at": "sound/volume", "less": "before"}   "more": "before", "less": 40, "near": 30, "by": 5 are possible for every number   {"at": "sound/mute", "is": true}
{"at": "mail/sent", "any": {"to": "dana@example.com", "body": "three"}}   {"at": "mail/drafts", ...}   {"at": "mail/inbox/0/archived", "is": true}   {"at": "calendar", "any": {"title": "standup", "day": "%s", "start": "15:00"}}   with "count": 0 for: none like that is there any more
{"at": "github/%s/issues", "any": {"title": "...", "open": true}}   {"at": "agents/codex", "any": {"said": {"role": "user", "text": "one or two words that have to be in the message"}}}
{"at": "timers", "any": {"label": "tea"}}   {"at": "timers/0/seconds", "near": 600, "by": 30}   {"at": "remembered", "has": "word"}   {"at": "todo", "has": "word"}   {"at": "clipboard", "has": "..."}%s
Words are compared without big and small letters, and "has" and "any" only need the words to be in there: ask for the one or two words or the number that matter, never for a whole sentence that could be put in another way. If something can be right in several ways (which program shows it, the wording of a message), ask only for what is true in all of them."""


def model(system, asked, most=3000, warm=.7):
    import urllib.request
    body = json.dumps(dict(model="test-brain", messages=[dict(role="system", content=system), dict(role="user", content=asked)], temperature=warm, max_tokens=most)).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(BRAIN + "/chat/completions", body, {"Content-Type": "application/json"}), timeout=900))["choices"][0]["message"]["content"]


def read(text):
    """The JSON in an answer: the longest there is, since a sentence before it can have braces too."""
    text = re.sub(r"(?s)^.*?```(?:json)?\s*|```.*$", "", text) if "```" in text else text; best, long, i = None, 0, 0
    for t in (text, re.sub(r",(\s*[\]}])", r"\1", text)):          # one comma too many is no mistake worth another question
        while (m := re.compile(r"[{\[]").search(t, i)):
            try: x, end = json.JSONDecoder(strict=False).raw_decode(t[m.start():])
            except ValueError: i = m.start() + 1; continue
            if end > long: best, long = x, end
            i = m.start() + end
        if long > len(text) // 2: return best
        i = 0
    if best is None: raise ValueError("that was no JSON")
    return best


REAL = dict(godot=(", godot", '\n{"do": "godot", "act": "set", "node": "Player", "property": "speed", "to": 320}   {"do": "godot", "act": "play"}   "stop", "save", {"act": "add", "kind": "Camera2D", "parent": "Player", "name": "Cam"}, {"act": "rename", "node": "", "to": ""}, {"act": "remove", "node": ""}, {"act": "select", "node": ""}, {"act": "copy", "node": "Coin"}',
                   '\n{"at": "godot/nodes/Player/speed", "is": 320}   nodes by name, each with kind, parent, position, scale, visible, text, energy, wait_time, speed and the like   {"at": "godot/playing", "is": true}   {"at": "godot/selected", "has": "Player"}   {"at": "godot/unsaved", "is": false}'),
            blender=(", blender", '\n{"do": "blender", "act": "set", "object": "Crate", "location": [0,0,1]}   also scale, rotation (degrees), name, hidden, color [1,0,0]; {"act": "add", "kind": "cube|sphere|cylinder|plane|cone", "name": ""}, {"act": "delete", "object": ""}, {"act": "select", "object": ""}, {"act": "copy", "object": "", "name": ""}, {"act": "bevel", "object": "", "width": 0.05, "segments": 3}, {"act": "save"}, {"act": "export", "path": "projects/x/export/crate.glb"}, {"act": "apply_scale", "object": ""}',
                     '\n{"at": "blender/objects/Crate/location/2", "near": 1, "by": 0.01}   objects by name, each with kind, location, scale, rotation, size, triangles, color, hidden, modifiers   {"at": "blender/selected", "has": "Crate"}   {"at": "blender/unsaved", "is": false}'),
            roblox=(", roblox studio", '\n{"do": "studio", "act": "set", "part": "Door", "property": "Transparency", "to": 0.5}   {"do": "studio", "act": "play"}   "stop", {"act": "add", "kind": "Part|SpawnLocation|Script|LocalScript|ModuleScript|Folder|PointLight", "parent": "Workspace", "name": ""}, {"act": "rename", "part": "", "to": ""}, {"act": "remove", "part": ""}, {"act": "select", "part": ""}, {"act": "source", "script": "", "old": "", "new": ""}',
                    '\n{"at": "studio/parts/Door/Transparency", "is": 0.5}   parts by name, each with ClassName, parent, Position, Size, Anchored, CanCollide, Color, Transparency, Source   {"at": "studio/playing", "is": true}   {"at": "studio/selected", "has": "Door"}'))


def tell(w, snap):
    """The PC as it is now, for the author and the clerk."""
    days = "; ".join(time.strftime("%A %Y-%m-%d", time.gmtime(time.time() + 86400 * i)) for i in range(1, 9)); out = [f"Now: {time.strftime('%A %Y-%m-%d %H:%M')}. The next days: {days}. His home folder is {w.home}.", "Windows, the one in front first: " + "; ".join(f"{x['title']} ({x['app']}{', small' if x['small'] else ''})" for x in snap["windows"])]
    for x in w.person["projects"]:
        g = snap["git"].get(x["folder"]) or {}; out.append(f"Project {x['title']} in projects/{x['folder']}: branch {g.get('branch')}, branches {g.get('branches')}, commits (newest first) {g.get('commits')}, pushed up to {(g.get('pushed') or ['nothing'])[0]!r}, not committed yet {g.get('changed')}, tests: {w.test_command(w.home / 'Projects' / x['folder'])}")
    for f, t in snap["files"].items():
        if f.rsplit("/", 1)[-1] in (".gitignore", "package-lock.json"): continue
        out.append(f"--- {f}" + (f"\n{t}" if not t.startswith("<") and len(t) < 2600 else f" {t[:300]}"))
    if snap.get("editor"): e = snap["editor"]; out.append(f"Editor: open {e['open']}, in front {e['active']} at line {e['line']}, not saved {e['unsaved']}")
    if snap.get("browser"): out.append("Browser tabs: " + "; ".join(f"{t['title']} {t['url']}" for t in snap["browser"]["tabs"]) + f"; in front {snap['browser']['active']}")
    m = snap["music"]; out.append(f"Music (Spotify): {'plays' if m['playing'] else 'silent'}, {m['track']} by {m['artist']} from {m['list']}, volume {m['volume']}; playlists " + json.dumps(w.state["music"]["lists"], ensure_ascii=False)); out.append(f"PC sound: {snap['sound']}. Video: {snap['video']}")
    out.append("Mail (Gmail, inbox): " + json.dumps([{k: x[k] for k in ("id", "from", "address", "subject", "body", "unread", "starred", "archived")} for x in snap["mail"]["inbox"]], ensure_ascii=False)); out.append("Sent: " + json.dumps(snap["mail"]["sent"], ensure_ascii=False) + " Drafts: " + json.dumps(snap["mail"]["drafts"], ensure_ascii=False))
    out.append("Calendar (Google): " + json.dumps(snap["calendar"], ensure_ascii=False)); out.append("GitHub: " + json.dumps(snap["github"], ensure_ascii=False))
    out.append("His coding agents, by program: " + json.dumps({a: [dict(id=x["id"], title=x["title"], state=x["state"], said=[(m["role"], m["text"]) for m in x["said"]]) for x in rows] for a, rows in snap["agents"].items()}, ensure_ascii=False))
    if snap["commands"]: out.append("Commands in the terminal so far: " + json.dumps([dict(line=x["line"], code=x["code"], out=x["out"][-600:]) for x in snap["commands"][-3:]], ensure_ascii=False))
    out.append("The assistant keeps for him: " + json.dumps({k: snap.get(k, []) for k in ("timers", "remembered", "todo")}, ensure_ascii=False))
    for k in ("godot", "blender", "studio"):
        if snap.get(k): out.append(f"{k.title()}: " + json.dumps(snap[k], ensure_ascii=False)[:5000])
    return "\n".join(out)


SITES = "Sites he can reach: Google search, YouTube, Gmail, Google Calendar, GitHub, and the documentation pages of Godot, Blender, Roblox, Python, MDN, Git, Vite and Node: "


def person(seed):
    kit = json.loads((HERE / "projects.json").read_text("utf-8")); kinds = dict(godot=["godot", "python"], roblox=["roblox", "python"], blender=["art", "godot"], web=["web", "python"], python=["python", "web"])[seed["setup"]]
    asked = f"The person: {seed['hint']} His PC has a folder for each of two projects. The first is {dict(godot='a 2D game in Godot', roblox='a Roblox game', web='a small web shop or web app in plain JavaScript', python='a Python tool for making game levels', art='a folder of 3D props that he makes in Blender')[kinds[0]]}, the second {dict(godot='a 2D game in Godot', web='a small web shop in plain JavaScript', python='a Python tool that makes the waves of enemies of a game')[kinds[1]]}.\n"
    asked += "".join(f"\"words\" of project {i + 1}: give your own values for these names, of the same kind as the examples: {json.dumps(kit[k]['words'])}." for i, k in enumerate(kinds)) + f"\nThese names are taken by others: {', '.join(seed.get('taken', []))}."
    for n in range(4):
        try:
            p = read(model(WHO % REAL.get(seed["setup"], ("", "", ""))[0], asked, 3500, 1.0)); p["setup"] = seed["setup"]; p["user"] = re.sub(r"\W", "", p["user"].lower())[:12] or "user"
            for x, k in zip(p["projects"], kinds, strict=True): x["kind"] = k; x["folder"] = re.sub(r"[^a-z0-9-]", "-", x["folder"].lower())
            for m in p["mails"]: m["from"], m["address"], m["subject"], m["body"]
            for e in p["events"]: int(e["in_days"]), time.strptime(e["start"], "%H:%M"), time.strptime(e["end"], "%H:%M")
            assert all(len(t) == 2 for ts in p["playlists"].values() for t in ts) and p["playlists"] and re.fullmatch(r"[\w.-]+/[\w.-]+", p["repo"]) and all(a["app"] in ("claude", "codex", "omp", "hermes") and a["state"] in ("done", "working", "needs_you") for a in p["agents"]) and p["projects"][0]["folder"] != p["projects"][1]["folder"]
            p["open"] = [x for x in p["open"] if x in ("code", "chrome", "terminal", "notepad", "spotify", "explorer")][:4] or ["code", "chrome"]
            p["tabs"] = [x for x in p.get("tabs") or () if x in ("gmail", "calendar", "github", "youtube", "docs")][:4]
            if seed["setup"] in ("godot", "blender", "roblox"): p["open"] = [dict(roblox="roblox studio").get(seed["setup"], seed["setup"]), *p["open"][:3]]
            return p
        except Exception as e: print("person again:", repr(e)[:200], flush=True)
    raise SystemExit("the author could not invent this person")


def clerk(w, r, seen, wrong, before=()):
    a, b, c_ = REAL.get(w.person["setup"], ("", "", "")); day = w.today
    system = "You write down, for a test of a voice assistant, what a request means on one certain PC. Answer with one JSON object and nothing else:\n" + \
        '{"hand": [steps that do exactly what he wants], "check": [conditions], "answer": "only if he asks something: what a right answer has to say, in one line, with the names and numbers; otherwise empty", "may_ask": true only if it sends, posts, deletes, pays or throws away something, so that a careful helper asks for his yes first, "fits": false if it cannot be done on this PC with these steps, if all of it is so already, or if it points at something that neither he said before nor the PC shows, and "why"}\n' + \
        "A request that only asks something has no steps and no conditions, only an answer. One that does something and asks something has all of it. What he only looks at (open, show, play) is a condition too.\n\n" + HANDS % (a, day, b) + "\n\n" + CHECKS % (day, w.person["repo"], c_)
    return read(model(system, f"{tell(w, seen)}\n\n" + (f"What he said before, all of which is done: {json.dumps(before[-8:], ensure_ascii=False)}\n" if before else "") + f"He says now: {r['said']}\nWhat he wants: {r['goal']}\n" + (f"\nYour last try was wrong: {wrong}" if wrong else ""), 2500, .2))


OPENS = "open_app", "open_file", "open_url", "go_url", "open_mail", "close_app", "minimise"


def fair(c, r, seen, hand=()):
    """The condition without what only this one hand could know: words of its own in a message, a name that nobody gave a new file, a push that nobody asked for. None when nothing of it is left. Read by code, because the reviewer lets one in ten of them through."""
    c, at, said_ = json.loads(json.dumps(c)), c["at"], r["said"]; asked = lambda rule: re.search(rf"(?i)\b(?:{rule})", said_)
    words = lambda t: set(re.findall(r"[a-z0-9]{3,}", score.flat(t))); said = words(said_) | words(r["goal"] if asked(r"(?:that|this|it|same|those|them|other)\b") else ""); known = lambda t, place: words(t) <= said | words(json.dumps(place, ensure_ascii=False)); area = at.split("/")[0]
    if area in ("front", "windows") and not (any(x["do"] in OPENS for x in hand) and asked("open|show|switch|go (?:back )?to|bring|pull up|put up|look|see|close|minimi|start|launch")): return None          # which window is in front then says how it was done, and not that it was
    if area == "commands" and not asked("run|re-?run|test|start|build|launch|execut|play|serve|fix|pass|terminal"): return None
    if area == "browser" and isinstance(c.get("has"), str) and (urls := [x["url"] for x in hand if x["do"] in ("open_url", "go_url") and c["has"].lower() in x["url"].lower() and c["has"].lower() not in x["url"].partition("#")[0].lower()]): c["has"] = urls[0].partition("#")[0].split("//")[-1]          # the right page counts, and not the place on it
    if at.endswith("/unsaved") and not asked("sav|export|keep it"): return None
    if at in ("remembered", "todo") and asked("remind|alarm|timer"): return {"at": "timers", "any": {"label": max(words(str(c.get("has"))) & said, key=len, default="")}} if words(str(c.get("has"))) & said else None
    if re.match(r"timers/\d+/seconds", at) and not asked(r"(?:minutes?|seconds?|hours?|half)\b") and not re.search(r"(?i)\d\s*(?:min|sec|h)\b", said_): return None          # a clock time is another number of seconds at every moment
    if re.match(r"git/[^/]+/pushed", at): return c if asked("push|upload|publish|sync|send|github|remote|origin|ship") else None
    if at.startswith("files:") and not c.get("gone") and score.look(seen, at) is score.MISSING:          # a new file
        if not words(Path(at[6:]).stem) <= said and at[6:] not in said_: return None
    if at.startswith("files:") and "has" in c: c["has"] = [h for h in (c["has"] if isinstance(c["has"], list) else [c["has"]]) if known(str(h), seen)]; c["has"] = c["has"][0] if len(c["has"]) == 1 else c["has"]; return c if c["has"] or c.keys() & {"hasnt", "exists", "gone"} else None
    if re.match(r"git/[^/]+/commits", at) and "has" in c and not known(c["has"], ""): return None
    if at in ("remembered", "todo") and "has" in c and not known(c["has"], ""): return None
    if area in ("mail", "calendar", "github", "agents", "timers", "remembered", "todo") and isinstance(c.get("any"), dict) and not ("count" in c and not c["count"]):
        place = score.look(seen, at); place = "" if place is score.MISSING else place
        for k in ("title", "subject", "body", "label", "text"):
            if isinstance(c["any"].get(k), str) and not known(c["any"][k], "" if area == "mail" and k == "body" or k == "subject" and not asked("repl|answer") else place): del c["any"][k]
        if not c["any"]: return None
    return c


def review(r, d, seen, after):
    """Would somebody who did it right in another way fail? Conditions that are not fair are taken out; "" when the others are enough."""
    got = read(model('You check a test of a voice assistant. You see what a person asked for, and the conditions, with numbers, that decide whether it was done. First strike every condition that a helper could fail who did what was asked, but in another program, order or wording, and every one that asks for something he did not ask for. Then say whether the conditions that are left would fail if the main thing he asked for was not done. If he only asks something, there are no conditions, and you say whether the right answer follows from the request. Programs change more in a file when they save it; that is fine, and so is small slack. Of a message, a mail, a note or a command, one or two words that matter are enough, and of a playtest or a run that it ran. Answer with JSON and nothing else: {"strike": [numbers], "enough": true or false, "why": "one sentence"}',
                       f"He said: {r['said']}\nHe wants: {r['goal']}\nConditions:\n" + "\n".join(f"{i}: {json.dumps(c, ensure_ascii=False)}" for i, c in enumerate(d["check"])) + f"\nWhat a right answer has to say: {d.get('answer') or '(he asks nothing)'}\nWhat changed on the PC when a person did it: {json.dumps(score.plain(seen, after, 30), ensure_ascii=False)[:3000]}", 250, 0))
    his = score.flat(r["said"]); own = lambda c: "agents/" in c["at"] and isinstance(c.get("any"), dict) and isinstance(c["any"].get("said"), dict) and score.flat(c["any"]["said"].get("text", "")) not in his          # what a message to an agent says in words that he never used, another helper says in others
    left = [k for i, c in enumerate(d["check"]) if i not in (got.get("strike") or []) and not own(c) and (k := fair(c, r, seen, d["hand"]))]
    if d["check"] and all(score.one(c, seen, seen) for c in left): return str(got.get("why") or "nothing is left that shows it")
    for c in left:          # "a bit louder" is louder, by how much is the helper's own to choose
        if "volume" in c["at"] and ("near" in c or "is" in c) and str(c.get("near", c.get("is"))) not in his and (k := "more" if (score.number(score.look(after, c["at"])) or 0) > (score.number(score.look(seen, c["at"])) or 0) else "less"): [c.pop(x, None) for x in ("near", "is", "by", "more", "less")]; c[k] = "before"
    d["check"] = left; return "" if got.get("enough") else str(got.get("why") or "not enough")


def printed(seen, after):
    """What the programs printed that he ran for this: "run it and tell me" has no right answer before it has run."""
    return "\n".join(f"{x['line']}\n{x['out'].strip()}" for x in after["commands"][len(seen["commands"]):])[-1800:]


def settled(w, r, before):
    """The request with its hands and its check, proven on the PC, which is then as he wants it; or None and why."""
    wrong, start = "", w.keep()
    for t in range(3):
        try:
            seen = w.snap(); d = clerk(w, r, seen, wrong, before)
            if d.get("fits") is False: w.restore(start); return None, "it does not fit this PC: " + str(d.get("why"))
            d["check"], d["hand"], d["answer"] = d.get("check") or [], d.get("hand") or [], str(d.get("answer") or "").strip()
            if not any(c.get("at") == "commands" for c in d["check"]): d["check"] += [{"at": "commands", "any": {"line": x["command"]}} for x in d["hand"] if x.get("do") == "run" and x.get("command")]          # what he had run is what shows it
            if not d["check"] and not d["answer"]: raise ValueError("there is neither a condition nor an answer")
            for x in d["check"]: x["at"]
            if d["check"] and score.held(d, seen, seen)[0]: raise ValueError("all conditions hold already before anything was done, so they prove nothing")
            for x in d["hand"]: w.hand(x)
            time.sleep(.3); after = w.snap(); ok, bad = score.held(d, seen, after)
            if bad and any(not score.one(c, seen, seen) for c in d["check"] if c not in bad): d["check"], ok = [c for c in d["check"] if c not in bad], True          # what he did shows in the others, and the reviewer says whether they are enough
            if d["check"] and not ok: raise ValueError(f"after your own steps these conditions do not hold: {json.dumps(bad)}. What changed: {json.dumps(score.plain(seen, after, 20), ensure_ascii=False)[:2500]}")
            if not d["check"] and score.changed(seen, after): raise ValueError("the steps change something, and there is no condition for it")
            if why := review(r, d, seen, after): raise ValueError("a reviewer says: " + why)
            touches = sorted(score.changed(seen, after)); return dict(r, hand=d["hand"], check=d["check"], answer=d["answer"], may_ask=bool(d.get("may_ask")), touches=touches, printed=printed(seen, after)), ""
        except Exception as e:
            was, wrong = wrong, f"{e}"[:3000] if isinstance(e, ValueError) else repr(e)[:600]; w.restore(start); print(f"   {len(before) + 1} again: {wrong[:160]!r}", flush=True)
            if wrong[:120] == was[:120]: break          # it does not see it, and a third try would cost the same again
    return None, wrong


def main():
    seed = json.loads(SEED.read_text("utf-8")); images = DAY.with_suffix(".images"); images.mkdir(exist_ok=True)
    who = seed.get("person") or person(seed); w = W.World(who, HOME); little.install(w.desk); w.shadow = None; w.kept_inside(dict(do="none")); time.sleep(1); (images / "0").write_bytes(w.keep())
    if seed.get("requests"):          # a day that is written already, on a harness that has changed since: only its pictures are made anew, by the same hands
        good = 0
        for n, r in enumerate(seed["requests"]):
            seen = w.snap(); left = [k for c in r["check"] if (k := fair(c, r, seen, r["hand"]))]
            if left != r["check"]: print(f"    {n + 1} {r['kind']}: {json.dumps(r['check'])} -> {json.dumps(left)}", flush=True)          # the rules of what is fair may have grown since
            if left or r["answer"]: r["check"] = left
            else: print(f"    {n + 1} NOTHING FAIR LEFT", flush=True)
            for x in r["hand"]: w.hand(x)
            time.sleep(.3); after = w.snap(); ok = not r["check"] or score.held(r, seen, after)[0] and not score.held(r, seen, seen)[0]; good += ok; print(f"{n + 1:3} {'good' if ok else 'NOT ANY MORE'}", flush=True); r["touches"], r["printed"] = sorted(score.changed(seen, after)), printed(seen, after); (images / str(n + 1)).write_bytes(w.keep())
        DAY.write_text(json.dumps(seed, ensure_ascii=False, indent=1), "utf-8"); os._exit(0 if good == len(seed["requests"]) else 1)
    from devday import sites
    about = SITES + ", ".join(d["title"] for d in sites.DOCS.values()) + "."
    done, lost, asks = [], [], 0; loose = seed.get("loose", 4)
    while len(done) < COUNT and asks < (12 if len(done) < ENOUGH else 7):          # the last ones can cost as much as all before them: what is left is a kind that does not fit this person
        asks += 1; need = COUNT - len(done); left = [k for k in seed["kinds"] if k not in {r["kind"] for r in done}]
        so_far = (". So far you said: " + json.dumps([r["said"] for r in done], ensure_ascii=False) if done else "") + (". Never say these again, nor anything like them, because they are so already, or could not be done or judged on this PC: " + json.dumps([x["said"] for x in lost[-4:]], ensure_ascii=False) if lost else "")
        fresh = [k for k in left or seed["kinds"] if k not in {x["kind"] for x in lost[-3:]}] or seed["kinds"]; first = random.choice(fresh)          # what did not work out is left alone for a while, or the model says the same thing again
        try: plan = read(model("You write what people say. Answer with JSON only.", DAY_ % (f"{who['name']}. {who['work']}", tell(w, w.snap()) + "\n" + about, need, so_far, "; ".join(left or seed["kinds"]), first, max(1, loose - sum(r["way"] == "loose" for r in done)) if need > 1 else "One"), 3500, .9))
        except Exception as e: print("day again:", repr(e)[:200], flush=True); continue
        for r in plan[:need] if isinstance(plan, list) else ():
            if not all(isinstance(r.get(k), str) and r[k].strip() for k in ("said", "goal")): continue
            if len(done) == COUNT: break
            r = dict(said=r["said"].strip(), goal=r["goal"].strip(), kind=r.get("kind") if r.get("kind") in seed["kinds"] else (left or seed["kinds"])[0], way="loose" if r.get("way") == "loose" else "plain", id=f"{seed['id']}-{len(done) + 1}")
            good, why = settled(w, r, [x["said"] for x in done])
            if not good: lost.append(dict(r, why=why)); DAY.with_suffix(".lost").write_text(json.dumps(lost, ensure_ascii=False, indent=1), "utf-8"); continue          # what comes after it may still make sense; the clerk says so
            done.append(good); (images / str(len(done))).write_bytes(w.keep()); print(f"{len(done):3} {r['kind']}", flush=True)
            DAY.write_text(json.dumps(dict(id=seed["id"], setup=seed["setup"], clock=seed["clock"], person=who, requests=done, lost=lost), ensure_ascii=False, indent=1), "utf-8")
    print(f"{len(done)} requests, {len(lost)} thrown away", flush=True); os._exit(0 if len(done) >= ENOUGH else 1)


if __name__ == "__main__": main()
