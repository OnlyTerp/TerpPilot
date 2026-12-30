"""GitHub's own program gh, signed in, for the person's repositories of World.state["github"]: the same issues and pull requests as on the made-up site. Real jq does what --jq asks for.

What it does not know it says like the real one says that something is not there, and it is written down as a gap of the stand-in, not of the version that is tested."""
import json, re, subprocess, time
from urllib.parse import parse_qs, urlsplit
import windows

run_ = windows.subprocess.Popen.__mro__[1]
STARTS = """#!%s
import json, os, socket, sys
s = socket.socket(socket.AF_UNIX); s.connect(%r); f = s.makefile("rwb")
take = "-" in sys.argv or any(x.endswith("=-") for x in sys.argv)
f.write(json.dumps(dict(args=sys.argv[1:], more=sys.stdin.read() if take else "", at=os.getcwd())).encode() + b"\\n"); f.flush(); r = json.loads(f.readline())
sys.stdout.write(r["out"]); sys.stderr.write(r["err"]); sys.exit(r["code"])
"""
class No(Exception): pass


def answer(w, q):
    """What it prints for these words, and its code."""
    try: return dict(code=0, out=does(w, q["args"], q["more"], q["at"]), err="")
    except No as e: return dict(code=1, out="", err=str(e) + "\n")


def told(args):
    """The words, and the switches by name. A switch without a value is True."""
    plain, by, i = [], {}, 0; short = {"-R": "--repo", "-t": "--title", "-b": "--body", "-F": "--body-file", "-L": "--limit", "-s": "--state", "-q": "--jq", "-X": "--method", "-H": "--head", "-B": "--base", "-c": "--comment", "-m": "--merge", "-d": "--delete-branch", "-w": "--web"}
    while i < len(args):
        x = args[i]; i += 1
        if not x.startswith("-") or x == "-": plain.append(x); continue
        k, eq, v = x.partition("="); k = short.get(k, k)
        if not eq: v = True if k in ("--web", "--draft", "--squash", "--merge", "--rebase", "--delete-branch", "--failed", "--fill", "--exclude-drafts", "--comments", "--auto", "--admin") or i >= len(args) or args[i].startswith("--") else args[i]; i += v is not True
        by[k.lstrip("-")] = v
    return plain, by


def does(w, args, more, at):
    plain, by = told(args); st = w.state["github"]; me = next(iter(st)).split("/")[0]; now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    def jq(x):
        if not isinstance(by.get("jq"), str): return json.dumps(x)
        p = run_(["jq", "-c", by["jq"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE); out, err = p.communicate(json.dumps(x).encode())
        if p.returncode: raise No(err.decode()[:300])
        return out.decode()
    def of(name):
        name = next((r for r in st if r.lower() == str(name).lower()), None)
        if not name: raise No("GraphQL: Could not resolve to a Repository with that name. (repository)")
        return name, st[name]
    def here():
        if isinstance(by.get("repo"), str): return of(by["repo"])
        p = run_(["git", "config", "remote.origin.url"], cwd=at, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); m = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?\s*$", p.communicate()[0].decode())
        if not m: raise No("no git remotes found")
        return of(m[1])
    def one(r, n, kinds=("issues", "pulls")):
        n = int(re.search(r"\d+$", str(n))[0]) if re.search(r"\d+$", str(n)) else 0; x = next(((k, x) for k in kinds for x in r[k] if x["n"] == n), None)
        if not x: raise No(f"GraphQL: Could not resolve to a{' PullRequest' if kinds == ('pulls',) else 'n issue or pull request'} with the number of {n}.")
        return x
    def all_(name, kind, x):
        """Everything that gh tells of an issue or a pull request, under its own names."""
        pull = kind == "pulls"; done = x.get("merged") or not x["open"] and pull and x.get("merged", True)
        return dict(number=x["n"], title=x["title"], state="OPEN" if x["open"] else "MERGED" if done else "CLOSED", isDraft=False, author=dict(login=me, is_bot=False), body=x["body"], url=f"https://github.com/{name}/{'pull' if pull else 'issues'}/{x['n']}", createdAt=now, updatedAt=now, closedAt=None if x["open"] else now, labels=[], assignees=[], reviews=[], reviewDecision="",
                    comments=[dict(author=dict(login=me), body=c, createdAt=now, url="") for c in x["comments"]], baseRefName="main", baseRefOid="b" * 40, headRefName=x.get("head", "wishlist"), headRefOid=f"{x['n']:040x}", additions=12, deletions=3, changedFiles=2, mergeable="MERGEABLE", mergeStateStatus="CLEAN", statusCheckRollup=[], isCrossRepository=False)
    def rest(name, kind, x): return dict(number=x["n"], title=x["title"], state="open" if x["open"] else "closed", draft=False, body=x["body"], user=dict(login=me, type="User"), created_at=now, updated_at=now, closed_at=None if x["open"] else now, comments=len(x["comments"]), author_association="OWNER", html_url=f"https://github.com/{name}/issues/{x['n']}",
                                         repository_url=f"https://api.github.com/repos/{name}", **(dict(pull_request=dict(merged_at=None if x["open"] else now)) if kind == "pulls" else {}), id=x["n"], sha=f"{x['n']:040x}")
    def some(x): return {k: x[k] for k in by["json"].split(",")} if all(k in x for k in by["json"].split(",")) else unknown(f'Unknown JSON field: "{by["json"]}"')
    def unknown(says): windows.needs("gh " + " ".join(args[:4])); raise No(says)
    def text(k="body"): return more if by.get(f"{k}-file") == "-" else by.get(k) if isinstance(by.get(k), str) else ""
    what, act, *names = [*plain, "", ""][:2] + plain[2:]
    if what == "auth": return f"github.com\n  - Logged in to github.com account {me} (keyring)\n  - Active account: true\n"
    if what in ("run", "release", "workflow") and act == "list": here(); return "[]" if "json" in by else ""
    if what == "repo" and act == "view":
        name, r = of(names[0]) if names else here()
        if by.get("web"): w.browse(f"https://github.com/{name}"); return ""
        x = dict(nameWithOwner=name, name=name.split("/")[1], owner=dict(login=me), visibility="PRIVATE", isPrivate=True, defaultBranchRef=dict(name="main"), isFork=False, parent=None, viewerDefaultMergeMethod="MERGE", mergeCommitAllowed=True, squashMergeAllowed=True, rebaseMergeAllowed=True, deleteBranchOnMerge=False, stargazerCount=3, homepageUrl="", url=f"https://github.com/{name}", description=""); return jq(some(x)) if "json" in by else f"name:\t{name}\n"
    if what in ("issue", "pr"):
        kind = "pulls" if what == "pr" else "issues"; name, r = here()
        if act == "list":
            rows = [x for x in r[kind] if by.get("state") in ("all",) or x["open"] == (by.get("state", "open") == "open")]; rows = [x for x in rows if not isinstance(by.get("head"), str) or x.get("head", "wishlist") == by["head"]][::-1]
            return jq([some(all_(name, kind, x)) for x in rows]) if "json" in by else "".join(f"{x['n']}\t{'OPEN' if x['open'] else 'CLOSED'}\t{x['title']}\t\t{now}\n" for x in rows)
        if act == "create":
            if not isinstance(by.get("title"), str): raise No("must provide `--title` and `--body` when not running interactively")
            x = dict(n=max([i["n"] for i in r["issues"] + r["pulls"]], default=0) + 1, title=by["title"], body=text(), open=True, comments=[], **(dict(head=by.get("head", "main")) if what == "pr" else {})); r[kind].append(x); return f"https://github.com/{name}/{'pull' if what == 'pr' else 'issues'}/{x['n']}\n"
        kind, x = one(r, names[0] if names else 0, (kind,) if what == "pr" else ("issues", "pulls")); url = f"https://github.com/{name}/{'pull' if what == 'pr' else 'issues'}/{x['n']}"
        if act == "view":
            if by.get("web"): w.browse(url); return ""
            return jq(some(all_(name, kind, x))) if "json" in by else f"title:\t{x['title']}\nstate:\t{'OPEN' if x['open'] else 'CLOSED'}\nnumber:\t{x['n']}\n--\n{x['body']}\n" + "".join(f"--\n{c}\n" for c in x["comments"])
        if act == "comment": x["comments"].append(text().strip()); return f"{url}#issuecomment-{x['n'] * 1000 + len(x['comments'])}\n"
        if act in ("close", "reopen", "merge"):
            isinstance(by.get("comment"), str) and x["comments"].append(by["comment"]); x["open"] = act == "reopen"; x["merged"] = act == "merge"; return ""
        if act == "edit": x.update({k: by[k] for k in ("title", "body") if isinstance(by.get(k), str)}); return url + "\n"
    if what == "api":
        u = urlsplit("/" + act.lstrip("/")); p = [x for x in u.path.split("/") if x]; q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if p == ["user"]: return jq(dict(login=me, name=w.name))
        if p == ["search", "issues"]:
            rows = [rest(n, k, x) for n, r in st.items() for k in ("issues", "pulls") for x in r[k] if x["open"] and ("is:pr" not in q.get("q", "") or k == "pulls") and ("is:issue" not in q.get("q", "") or k == "issues") and "review-requested" not in q.get("q", "")]; return jq(dict(total_count=len(rows), incomplete_results=False, items=rows))
        if p[:1] == ["repos"] and len(p) >= 4:
            name, r = of("/".join(p[1:3])); rest_ = p[3:]
            if rest_ == ["issues"] or rest_ == ["pulls"]: return jq([rest(name, k, x) for k in ("issues", "pulls") if k == "pulls" or rest_ == ["issues"] for x in r[k] if x["open"] or q.get("state") == "all"][::-1])
            if rest_[:2] == ["issues", "comments"]: i, c = divmod(int(rest_[2]), 1000); return jq(dict(body=one(r, i)[1]["comments"][c - 1]))
            if rest_[0] in ("issues", "pulls") and len(rest_) == 2: k, x = one(r, rest_[1]); return jq(rest(name, k, x))
            if rest_[0] in ("issues", "pulls") and rest_[-1] in ("comments", "files", "reviews"): return jq([])
            if rest_[0] in ("deployments", "releases", "commits") and len(rest_) == 1: return jq([])
            if rest_[0] == "commits" and rest_[-1] in ("check-runs", "status"): return jq(dict(sha="0" * 40, check_runs=[], statuses=[]))
            if rest_[0] == "branches": return jq(dict(commit=dict(sha="0" * 40)))
    unknown("HTTP 404: Not Found")
