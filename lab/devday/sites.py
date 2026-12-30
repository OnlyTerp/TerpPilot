"""The sites of a working day, each as the real one is told by accessibility: a search, documentation, web mail, a calendar, videos, GitHub. What is done there is kept in World.state."""
import datetime, hashlib, json, re
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, unquote_plus, urlsplit
from devday.little import Node as N

DOCS = json.loads(Path(__file__).with_name("docs.json").read_text("utf-8"))          # address: title, paragraphs, code: what documentation says about it
button = lambda name, do=None, **k: N("Button", name, do=do or (lambda: None), **k)
text = lambda name, **k: N("Text", name, **k)
head = lambda name, level=2, **k: N("Text", name, level=level, **k)
box = lambda name, value, put, **k: N("Edit", name, value, put=put, **k)


def link(c, name, url, **k): return N("Hyperlink", name, url, do=lambda: c.go(url), **k)


def page(c, t):
    """(title, controls) of the address in this tab."""
    url = t["url"]
    if url.startswith("chrome://newtab"): return "New Tab", [box("Search Google or type a URL", t["st"].get("q", ""), lambda v: t["st"].__setitem__("q", v), key="q", sends=lambda: c.go(t["st"].get("q", "")))]
    p = urlsplit(url); host, q = p.netloc.removeprefix("www."), {k: v[0] for k, v in parse_qs(p.query).items()}
    for name, f in SITES.items():
        if host == name or host.endswith("." + name): return f(c, t, p, q)
    plain = url.split("#")[0].split("?")[0].rstrip("/")
    d = next((d for u, d in DOCS.items() if u.rstrip("/") == plain), None)
    if d: return doc(c, t, plain, d)
    near = [u for u in DOCS if urlsplit(u).netloc.removeprefix("www.") == host]
    if near: return f"{host}", [head(host, 1), box("Search docs", t["st"].get("q", ""), lambda v: t["st"].__setitem__("q", v), key="q", sends=lambda: c.go(f"https://{host}/search?q=" + quote_plus(t["st"].get("q", "")))), *(link(c, DOCS[u]["title"], u) for u in ranked(q.get("q", ""), near) or near)]
    local = c.world.serving(host)
    if local: return local, [head(local, 1), text("The page is up.")]
    if host.startswith(("localhost", "127.")): return host, [head("This site can\u2019t be reached", 1), text(f"{host} refused to connect."), button("Reload")]
    name = host.split(".")[-2].title() if "." in host else host
    return name, [head(name, 1), text(f"Welcome to {name}."), link(c, "About", f"https://{host}/about"), link(c, "Sign in", f"https://{host}/login"), box("Search", "", lambda v: None)]


def doc(c, t, url, d):
    out = [box("Search docs", t["st"].get("q", ""), lambda v: t["st"].__setitem__("q", v), key="q", sends=lambda: c.go(f"https://{urlsplit(url).netloc}/search?q=" + quote_plus(t["st"].get("q", "")))), head(d["title"], 1)]
    for x in d["body"]:
        if x.startswith("## "): out.append(head(x[3:], 2))
        elif x.startswith("```"): code = x[3:].strip("\n"); out.append(N("Group", "Code example", kids=[N("Edit", "Code", code, readonly=True, high=18 * (code.count("\n") + 2)), button("Copy", lambda code=code: c.desk.copy(code))]))
        else: out.append(text(x, high=26 + 18 * (len(x) // 200)))
    return d["title"], out + [head("See also", 2)] + [link(c, DOCS[u]["title"], u) for u in [u for u in DOCS if urlsplit(u).netloc == urlsplit(url).netloc and u != url][:5]]


def ranked(words, urls):
    want = set(re.findall(r"\w+", words.lower())) - {"the", "a", "to", "how", "in", "of", "for", "do", "i", "docs", "documentation"}
    score = lambda u: sum((3 if w in DOCS[u]["title"].lower() else 0) + (w in " ".join(DOCS[u]["body"]).lower()) + (w in u.lower()) for w in want)
    return [u for u in sorted(urls, key=lambda u: -score(u)) if score(u)]


def google(c, t, p, q):
    if p.path.startswith("/maps"): return "Google Maps", [box("Search Google Maps", unquote_plus(p.path.partition("search/")[2]), lambda v: None)]
    if "q" not in q: return "Google", [box("Search", t["st"].get("q", ""), lambda v: t["st"].__setitem__("q", v), key="q", sends=lambda: c.go("https://www.google.com/search?q=" + quote_plus(t["st"].get("q", ""))))]
    want = q["q"]; found = ranked(want, DOCS)[:6]; slug = re.sub(r"\W+", "-", want.lower()).strip("-")
    rows = [N("Group", "", kids=[head(DOCS[u]["title"], 3), link(c, f"{DOCS[u]['title']} {urlsplit(u).netloc}", u), text(DOCS[u]["body"][0][:160])]) for u in found]
    rows += [link(c, f"{want} - Stack Overflow", f"https://stackoverflow.com/questions/tagged/{slug}"), link(c, f"{want} : r/gamedev - Reddit", f"https://www.reddit.com/r/gamedev/search?q={quote_plus(want)}"), link(c, f"{want} - YouTube", "https://www.youtube.com/results?search_query=" + quote_plus(want))]
    return f"{want} - Google Search", [box("Search", t["st"].get("q", want), lambda v: t["st"].__setitem__("q", v), key="q", sends=lambda: c.go("https://www.google.com/search?q=" + quote_plus(t["st"].get("q", want)))), head("Search Results", 1), *rows]


def hour(d): return datetime.datetime.fromisoformat(d).strftime("%I:%M %p").lstrip("0") if d else "9:00 AM"
def when(d): return datetime.datetime.fromisoformat(d).strftime("%a %d %b, %H:%M")


def found(x, want):
    """Does Gmail's search find this mail? from:, subject: and in: as people write them, and all other words anywhere in it."""
    has = lambda words, where: all(w in where.lower() for w in re.findall(r"[\w@.'-]+", words.lower()) if w not in ("or", "and"))
    for k, a, b in re.findall(r"(\w+):(?:[(\"]([^)\"]*)[)\"]|(\S+))", want):
        w = a or b
        if k in ("from", "subject") and not (any(has(o, f"{x['from']} {x['address']}" if k == "from" else x["subject"]) for o in re.split(r" OR ", w))): return False
        if k == "is" and w in ("unread", "starred", "read") and x["starred" if w == "starred" else "unread"] != (w != "read"): return False
        if k == "in" and w == "inbox" and x["archived"] or k in ("to", "has") or k == "in" and w not in ("inbox", "anywhere", "all"): return False
    return has(re.sub(r"\w+:(?:[(\"][^)\"]*[)\"]|\S+)", " ", want), f"{x['from']} {x['address']} {x['subject']} {x['body']}")


def mail(c, t, p, q):
    w, st = c.world, t["st"]; m = w.state["mail"]; me = w.address
    if ("to" in q or "body" in q or q.get("view") == "cm") and "asks" not in st and "over" not in st: st.setdefault("new", dict(to=q.get("to", ""), subject=q.get("su", ""), body=q.get("body", ""), of=None))
    side = [button("Compose", lambda: st.__setitem__("new", dict(to="", subject="", body="", of=None))), box("Search mail", st.get("q", ""), lambda v: st.__setitem__("q", v), key="q", sends=lambda: c.go("https://mail.google.com/mail/u/0/#search/" + quote_plus(st.get("q", "")))),
            *(N("Hyperlink", f"{n}{f' {k} unread' if (k := sum(x['unread'] for x in m['inbox'] if not x['archived'])) and n == 'Inbox' else ''}", f"https://mail.google.com/mail/u/0/#{n.lower()}", do=lambda n=n: c.go(f"https://mail.google.com/mail/u/0/#{n.lower()}")) for n in ("Inbox", "Starred", "Sent", "Drafts"))]
    where, _, id = p.fragment.partition("/"); one = next((x for x in m["inbox"] if x["id"] == id), None)
    if where == "sent" and re.fullmatch(r"FMfcgsent\d+", id) and int(id[9:]) < len(m["sent"]): x = m["sent"][int(id[9:])]; return f"{x['subject']} - {me} - Gmail", side + [link(c, "Back to Sent", "https://mail.google.com/mail/u/0/#sent"), head(x["subject"], 2), text(f"{w.name} <{me}>"), text(f"to {x['to']}"), *(text(y) for y in x["body"].split("\n") if y), button("Reply"), button("Forward")]
    if one:
        one["unread"] = False
        def answer(all_=False): st["new"] = dict(to=one["address"], subject="Re: " + one["subject"], body="", of=one["id"])
        def forward(): st["new"] = dict(to="", subject="Fwd: " + one["subject"], body="\n\n" + one["body"], of=None)
        def away(): one["archived"] = True; c.go("https://mail.google.com/mail/u/0/#inbox")
        def bin_(): one["archived"] = one["deleted"] = True; c.go("https://mail.google.com/mail/u/0/#inbox")
        out = [link(c, "Back to Inbox", "https://mail.google.com/mail/u/0/#inbox"), button("Archive", away), button("Delete", bin_), button("Mark as unread", lambda: one.update(unread=True)), head(one["subject"], 2), text(f"{one['from']} <{one['address']}>"), text(f"to me, {when(one['at'])}"),
               button("Starred" if one["starred"] else "Not starred", lambda: one.update(starred=not one["starred"])), *(text(x) for x in one["body"].split("\n") if x), button("Reply", answer), button("Forward", forward)]
        title = one["subject"]
    else:
        rows = [x for x in m["inbox"] if not x["archived"] and (where != "starred" or x["starred"]) and True] if where in ("inbox", "starred", "") else [x for x in m["inbox"] if not x.get("deleted") and found(x, unquote_plus(id))] if where == "search" else []
        def row(label, url, tick, star=None, key=""):          # as Gmail tells of a mail in a list: a line with all of it in its name, that holds a box to tick and a star
            return N("DataItem", label, url, key=key, do=lambda: c.go(url), across=True, chosen=tick in st.get("ticked", ()), kids=[N("CheckBox", label, ticked=tick in st.setdefault("ticked", []), do=lambda: st["ticked"].remove(tick) if tick in st["ticked"] else st["ticked"].append(tick)), button("Starred" if star and star["starred"] else "Not starred", lambda: star and star.update(starred=not star["starred"]))])
        out = [N("Table", "Conversations", kids=[row(f"{'unread, ' if x['unread'] else ''}{x['from']} , {x['subject']}, {hour(x['at'])}, {' '.join(x['body'].split())[:90]}", f"https://mail.google.com/mail/u/0/#inbox/{x['id']}", x["id"], x, f"mail:{x['id']}") for x in rows]
                 + [row(f"To: {x['to']} , {x['subject']}, {hour(x.get('at'))}, {' '.join(x['body'].split())[:90]}", f"https://mail.google.com/mail/u/0/#{where}/FMfcg{where}{n}", f"{where[0]}{n}") for n, x in ([*enumerate(m[where])][::-1] if where in ("sent", "drafts") else [])])]
        if marked := [x for x in m["inbox"] if x["id"] in st.get("ticked", ())]:
            def every(**k): [x.update(k) for x in marked]; st["ticked"].clear()
            out[:0] = [button("Archive", lambda: every(archived=True)), button("Delete", lambda: every(archived=True, deleted=True)), button("Mark as read", lambda: every(unread=False)), button("Mark as unread", lambda: every(unread=True))]
        if where == "search" and not rows: out.append(text("No messages matched your search. Try using search options such as sender, date, size and more."))
        if where in ("sent", "drafts") and not m[where]: out.append(text("No sent messages!" if where == "sent" else "You don't have any saved drafts."))
        title = f"Inbox ({sum(x['unread'] for x in m['inbox'] if not x['archived'])})" if where in ("inbox", "") else where.title()
    if new := st.get("new"):
        def send():
            if not new["to"].strip(): st["asks"] = "Please specify at least one recipient."; return
            m["sent"].append(dict(to=new["to"].strip(), subject=new["subject"], body=new["body"], of=new["of"], at=datetime.datetime.now().isoformat())); st.pop("new"); st["asks"] = "Message sent"; m["drafts"][:] = [d for d in m["drafts"] if d is not new]
        def keep(k, v): new[k] = v; new in m["drafts"] or m["drafts"].append(new)
        out += [N("Group", "New Message" if not new["of"] else "Reply", kids=[box("To recipients", new["to"], lambda v: keep("to", v), key="to"), box("Subject", new["subject"], lambda v: keep("subject", v), key="subject"), box("Message Body", new["body"], lambda v: keep("body", v), key="body", lines=True, high=160), button("Send", send), button("Discard draft", lambda: (m["drafts"].remove(new) if new in m["drafts"] else None, st.pop("new"), st.update(over=True)))])]
    if st.get("asks"): out.append(text(st["asks"]))
    return f"{title} - {me} - Gmail", side + out


def calendar(c, t, p, q):
    """Google's calendar: a week or a day by its address, each entry named as "2pm to 3pm, title, whose, place, day", and a page of its own to write one."""
    w, st, D = c.world, t["st"], datetime.date; events, home, today = w.state["calendar"], "https://calendar.google.com/calendar/u/0/r", D.fromisoformat(w.today)
    clock = lambda x: datetime.datetime.strptime(x, "%H:%M").strftime("%I:%M%p").lstrip("0").replace(":00", "").lower(); full = lambda x: f"{x:%B} {x.day}, {x.year}"
    def read(words, as_time):
        v = " ".join(words.replace(".", " ").split()).replace(" am", "am").replace(" pm", "pm").replace(" AM", "am").replace(" PM", "pm")
        for m in ("%I:%M%p", "%I%p", "%H:%M") if as_time else ("%b %d, %Y", "%B %d, %Y", "%m/%d/%Y", "%Y-%m-%d", "%A, %B %d, %Y"):
            try: x = datetime.datetime.strptime(v, m); return x.strftime("%H:%M") if as_time else x.date().isoformat()
            except ValueError: pass
    m = re.search(r"/(week|day|month|agenda)/(\d+)/(\d+)/(\d+)", p.path); at = D(*map(int, m.groups()[1:])) if m else today; view = (re.search(r"/r/(\w+)", p.path) or [0, "week"])[1]
    if view == "eventedit" or q.get("action") == "TEMPLATE":
        e = next((e for e in events if p.path.endswith("/" + e["id"])), None)
        if "new" not in st:
            a, _, b = q.get("dates", "").partition("/"); stamp = lambda x: (f"{x[:4]}-{x[4:6]}-{x[6:8]}", f"{x[9:11]}:{x[11:13]}" if len(x) > 9 else ""); (day, start), (last, end) = stamp(a) if a else (w.today, "10:00"), stamp(b) if b else (w.today, "11:00")
            st["new"] = dict(e) if e else dict(title=q.get("text", ""), day=day, start=start or "00:00", end=end or "23:59", where=q.get("location", ""))
        n = st["new"]
        def put(k, how=None):
            def f(v):
                x = read(v, how == "time") if how else v
                if x is None: return False
                if k == "start": span = lambda y: int(y[:2]) * 60 + int(y[3:]); long = span(n["end"]) - span(n["start"]); z = min(1439, span(x) + max(5, long)); n["end"] = f"{z // 60:02}:{z % 60:02}"          # its length stays, as there
                n[k] = x
            return f
        def save():
            old = next((x for x in events if x["id"] == n.get("id")), None)
            old.update(n) if old else events.append(dict(n, id=f"e{len(events) + 100}")); c.go(f"{home}/week/{n['day'].replace('-0', '/').replace('-', '/')}")
        date = D.fromisoformat(n["day"]); shown = f"{date:%b} {date.day}, {date.year}"
        return "Google Calendar - Event details", [button("Cancel event", lambda: c.go(home + "/week")), box("Title", n["title"], put("title"), key="title"), button("Save", save), box("Start date", shown, put("day", "date"), key="day"), box("Start time", clock(n["start"]) if ":" in clock(n["start"]) else re.sub("([ap]m)", r":00\1", clock(n["start"])), put("start", "time"), key="start"),
            box("End time", clock(n["end"]) if ":" in clock(n["end"]) else re.sub("([ap]m)", r":00\1", clock(n["end"])), put("end", "time"), key="end"), box("End date", shown, put("day", "date"), key="last"), N("CheckBox", "All day", ticked=False), box("Location", n.get("where", ""), put("where"), key="where")]
    first = at if view == "day" else at - datetime.timedelta((at.weekday() + 1) % 7); days = [first + datetime.timedelta(i) for i in range(1 if view == "day" else 7)]; to = lambda d: lambda: c.go(f"{home}/{'day' if view == 'day' else 'week'}/{d.year}/{d.month}/{d.day}")
    out = [button("Create", lambda: c.go(home + "/eventedit")), button("Today", lambda: c.go(f"{home}/{'day' if view == 'day' else 'week'}")), button("Previous " + ("day" if view == "day" else "week"), to(first - datetime.timedelta(len(days)))), button("Next " + ("day" if view == "day" else "week"), to(first + datetime.timedelta(len(days))))]
    for d in days:
        out.append(head(f"{d:%A}, {full(d)}", 2))
        out += [N("Button", f"{clock(e['start'])} to {clock(e['end'])}, {e['title']}, {w.name}, {'Location: ' + e['where'] if e.get('where') else 'No location'}, {full(d)}", do=lambda e=e: st.__setitem__("open", e["id"]), key=f"event:{e['id']}") for e in sorted((e for e in events if e["day"] == d.isoformat()), key=lambda e: e["start"])]
    if e := next((e for e in events if e["id"] == st.get("open")), None): out.append(N("Window", e["title"], kids=[button("Edit event", lambda: c.go(f"{home}/eventedit/{e['id']}")), button("Delete event", lambda: (events.remove(e), st.pop("open"))), button("Close", lambda: st.pop("open")), head(e["title"], 3), N("Group", "", kids=[text(f"{D.fromisoformat(e['day']):%A}, {full(D.fromisoformat(e['day']))} \u22c5 {clock(e['start'])} \u2013 {clock(e['end'])}")])]))
    return f"Google Calendar - {'Day' if view == 'day' else 'Week'} of {full(first)}", out


VIDEOS = [("{} explained in 10 minutes", "Clean Code Lab", "10:12"), ("{} - full tutorial for beginners", "GameFromScratch", "42:07"), ("Stop doing {} wrong", "Devlog Dan", "8:45"), ("{} livestream, day 3", "Lunar Pixel", "2:11:30")]


def youtube(c, t, p, q):
    w, st = c.world, t["st"]; v = w.state["video"]
    search = lambda said: box("Search", st.get("q", said), lambda x: st.__setitem__("q", x), key="q", sends=lambda: c.go("https://www.youtube.com/results?search_query=" + quote_plus(st.get("q", said))))
    def rows(said):
        out = []
        for i, (name, who, long) in enumerate(VIDEOS):
            id = hashlib.sha1(f"{said}{i}".encode()).hexdigest()[:11]; w.state["videos"][id] = name.format(said); out.append(link(c, f"{name.format(said)} by {who} {long}", f"https://www.youtube.com/watch?v={id}", key=f"video{i}"))
        return out
    if p.path == "/results": said = q.get("search_query", ""); return f"{said} - YouTube", [link(c, "YouTube Home", "https://www.youtube.com/"), search(said), button("Search"), head(f"Results for {said}", 2), *rows(said)]
    if p.path == "/watch":
        name = w.state["videos"].get(q.get("v", ""), "Video")
        if v["url"] != t["url"]: v.update(url=t["url"], title=name, playing=True, liked=False, full=False); w.state["music"]["playing"] = False
        return f"{name} - YouTube", [link(c, "YouTube Home", "https://www.youtube.com/"), search(""), N("Group", "YouTube Video Player", kids=[button("Pause (k)" if v["playing"] else "Play (k)", lambda: v.update(playing=not v["playing"]), cls="ytp-play-button ytp-button", key="play"), button("Mute (m)"), button("Full screen (f)", lambda: v.update(full=not v["full"]))]),
                                     head(name, 1), button("unlike this video" if v["liked"] else "like this video along with 1,204 other people", lambda: v.update(liked=not v["liked"])), button("Subscribe"), button("Share"), text("12K views 3 months ago")]
    return "YouTube", [link(c, "YouTube Home", "https://www.youtube.com/"), search(""), *rows("Game development")]


def github(c, t, p, q):
    w = c.world; parts = [x for x in p.path.split("/") if x]; g = w.state["github"]
    if len(parts) < 2: return "GitHub", [head("Home", 1), *(link(c, r, f"https://github.com/{r}") for r in g)]
    name = "/".join(parts[:2]); r = g.get(name) or dict(issues=[], pulls=[])
    top = [link(c, x, f"https://github.com/{name}{y}") for x, y in ((name, ""), ("Code", ""), (f"Issues {sum(i['open'] for i in r['issues'])}", "/issues"), (f"Pull requests {sum(i['open'] for i in r['pulls'])}", "/pulls"), ("Actions", "/actions"))]
    kind = "issues" if "issues" in parts[2:3] else "pulls" if parts[2:3] in (["pulls"], ["pull"]) else ""; n = next((int(x) for x in parts[3:4] if x.isdigit()), None)
    if parts[2:4] == ["issues", "new"]:
        st = t["st"]; st.setdefault("title", q.get("title", "")); st.setdefault("body", q.get("body", ""))
        def make():
            if st["title"].strip(): r["issues"].append(dict(n=max([i["n"] for i in r["issues"] + r["pulls"]], default=0) + 1, title=st["title"], body=st["body"], open=True, comments=[])); c.go(f"https://github.com/{name}/issues/{r['issues'][-1]['n']}")
        return f"New issue \u00b7 {name}", [*top, box("Add a title", st["title"], lambda v: st.__setitem__("title", v), key="title"), box("Add a description", st["body"], lambda v: st.__setitem__("body", v), key="body", lines=True, high=160), button("Create", make)]
    if kind and n is not None and (i := next((i for i in r[kind] if i["n"] == n), None)):
        st = t["st"]
        return f"{i['title']} \u00b7 {'Issue' if kind == 'issues' else 'Pull Request'} #{n} \u00b7 {name}", [*top, head(f"{i['title']} #{n}", 1), text("Open" if i["open"] else "Closed"), text(i["body"]), *(text(x) for x in i["comments"]), box("Add a comment", st.get("say", ""), lambda v: st.__setitem__("say", v), key="say", lines=True, high=120),
            button("Comment", lambda: (i["comments"].append(st.pop("say")) if st.get("say") else None)), button("Close issue" if kind == "issues" else "Merge pull request", lambda: i.update(open=False, **({} if kind == "issues" else dict(merged=True))))]
    if kind: return f"{kind.title()} \u00b7 {name}", [*top, head(kind.title(), 1), *([link(c, "New issue", f"https://github.com/{name}/issues/new")] if kind == "issues" else []), *(link(c, f"{i['title']} #{i['n']}", f"https://github.com/{name}/{'issues' if kind == 'issues' else 'pull'}/{i['n']}") for i in r[kind] if i["open"])]
    return f"{name}: GitHub", [*top, head("README", 2), text(name.split("/")[1])]


SITES = {"mail.google.com": mail, "calendar.google.com": calendar, "google.com": google, "youtube.com": youtube, "github.com": github}
