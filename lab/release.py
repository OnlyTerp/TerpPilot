"""The releases of TerpPilot. Nothing goes out before you have seen what it is and typed yes.

    python lab/release.py                 the one command, for the owner: checks, shows what would go out, asks, sends the tag, waits until GitHub has tried
                                          and published it, looks at what is there, and only then brings main up to it
    python lab/release.py check           only the checks. They need no internet
    python lab/release.py make FOLDER     the ZIP, its checksum and the notes, from the commit that is checked out. GitHub does this, see .github/workflows/release.yml
    python lab/release.py key [FILE]      once: the key that releases are signed with. docs/SIGNING.md says when and why
    python lab/release.py scripts FOLDER TO, and then: signed FOLDER TO
                                          the scripts out of that ZIP for Microsoft's signature, and back into it. GitHub does this too, if it is switched on

The next one: put its number into VERSION, write its part at the top of CHANGELOG.md (python lab/news.py join brings in what lies in lab/news), commit both on main, and run the first line instead of pushing.
Stopped halfway, or no internet? Run it again: it goes on where it was, and nothing goes out twice.
"""
import ast, base64, getpass, hashlib, http.client, io, os, re, subprocess, sys, time, urllib.request, zipfile, zlib
from pathlib import Path

TOP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOP / "src" if (TOP / "src").is_dir() else TOP))
import signed

REPO = "https://github.com/OnlyTerp/TerpPilot"
NUMBER = r"\d+\.\d+\.\d+(?:\.\d+)?"          # a fourth one for a small release in between: every copy from 0.5.0 on, and get.ps1, take 0.5.3.1 as newer than 0.5.3 and older than 0.5.4
KEY = Path.home() / ".terppilot-release/key.pem"          # outside of every copy of the project
HYPE = r"(?i)\b(leverag\w*|seamless\w*|blazing\w*|revolution\w*|supercharg\w*|game.chang\w*|cutting.edge|effortless\w*|unleash\w*|robust\w*|world.class)\b"
MEASURED = r"\b\d+ of \d+\b|\b\d+(?:\.\d+)? ?(?:%|percent|ms|milliseconds?|x\b|times (?:faster|quicker))"
WHOLE = {"VERSION", "CHANGELOG.md", "README.md", "LICENSE", "get.ps1", "install.cmd", "start.cmd", "update.cmd", "requirements.txt", "src/app.py", "src/install.ps1", "src/doctor.py", "src/start.py", "src/swap.py", "src/shell/package.json",
         "src/roblox.luau", "src/studiobuild.luau", "src/studiogame.luau", "src/studioplay.luau", "src/agent_connect/bridges/omp.ts", "src/agent_connect/bridges/tern/plugin.toml", "src/agent_connect/bridges/tern/window.luau"}


def notes_of(text):
    """The parts of CHANGELOG.md: [(version, what stands under it)], newest first."""
    cut = re.split(r"(?m)^## (.+)\n", text)
    return [(cut[i].strip(), cut[i + 1].strip()) for i in range(1, len(cut), 2)]


def problems(version, text):
    """Why these notes cannot go out. It has to be something that a person who only wants to use it reads with profit."""
    bad, parts = [], notes_of(text)
    if not re.fullmatch(NUMBER, version): bad.append(f"VERSION says {version!r}. It has to be three numbers, such as 0.2.0, or four for a small one in between, such as 0.2.0.1")
    if not parts or parts[0][0] != version: bad.append(f"VERSION says {version}, and the top of CHANGELOG.md is about {parts[0][0] if parts else 'nothing'}")
    numbers = [tuple(map(int, v.split("."))) for v, _ in parts if re.fullmatch(NUMBER, v)]
    if len(numbers) != len(parts) or numbers != sorted(set(numbers), reverse=True): bad.append("the headings of CHANGELOG.md have to be versions, each one once, the newest at the top")
    for v, body in parts:
        under = {h.strip(): t for h, t in re.findall(r"(?ms)^### ([^\n]+)\n(.*?)(?=^### |\Z)", body)}
        if not re.search(r"(?m)^- ", under.get("Known gaps", "")): bad.append(f"{v}: 'Known gaps' is missing. There always are some")
        if not {"New", "Fixed"} & set(under): bad.append(f"{v}: neither 'New' nor 'Fixed'")
        for line in re.findall(r"(?m)^- .+", under.get("New", "")):
            if not re.match(r'- \*\*[^*]+\*\*.*\bTry this: "[^"]+"', line): bad.append(f"{v}: under New, each line has a **title** and ends with something to say or do, Try this: \"...\". This one does not: {line[:60]}")
        rows = re.findall(r"(?m)^- .+", body); names = [m[1] for r in rows if (m := re.match(r"- \*\*([^*]+)\*\*", r))]
        if v == parts[0][0]:          # what is out already stays as it went out
            for x in sorted({r[:60] for r in rows if rows.count(r) > 1} | {n for n in names if names.count(n) > 1}): bad.append(f"{v}: this stands there twice, as after a merge that kept both sides: {x}")
        for line in body.splitlines():
            if m := re.search(HYPE, line): bad.append(f"{v}: {m[0]!r} says nothing. Say what it does")
            if m := re.search(r"@@|\bTODO\b|\bTBD\b", line): bad.append(f"{v}: {m[0]} is still to be filled in")
            if (m := re.search(MEASURED, re.sub(r'"[^"]*"', "", line))) and "](" not in line: bad.append(f"{v}: {m[0]!r} was measured, so it needs a link to where that stands")
    return bad


def git(*a, top=TOP, ok=True):
    r = subprocess.run(["git", "-C", str(top), *a], capture_output=True)
    if ok and r.returncode: raise SystemExit(f"git {' '.join(a)}\n{r.stderr.decode('utf-8', 'replace').strip()}")
    return r if not ok else r.stdout


def ready(top):
    """The version and its notes, out of the commit itself: what lies in the folder and was not committed would not go out."""
    if changed := git("status", "--porcelain", "--untracked-files=no", top=top).decode().strip(): raise SystemExit(f"Commit first. These are changed:\n{changed}")
    version, text = git("show", "HEAD:VERSION", top=top).decode("utf-8").strip(), git("show", "HEAD:CHANGELOG.md", top=top).decode("utf-8")
    if left := [x for x in git("ls-tree", "--name-only", "HEAD", "lab/news/", top=top).decode("utf-8").splitlines() if x.endswith(".md") and not x.endswith("/README.md")]: raise SystemExit(f"{len(left)} notes are not in CHANGELOG.md yet: {', '.join(left[:5])}. python lab/news.py join, look at it, and commit")
    if bad := problems(version, text): raise SystemExit("Not fit to go out:\n  " + "\n  ".join(bad))
    return version, notes_of(text)[0][1]


def packed(top, at="HEAD"):
    """The ZIP of a commit. autocrlf: the files as they are committed, whatever this PC does to them."""
    return git("-c", "core.autocrlf=false", "archive", "--format=zip", "--prefix=TerpPilot/", at, top=top)


def inside(data):
    """What is in a ZIP: [(name, its SHA-256)]. The ZIP itself can differ from PC to PC, the files in it cannot."""
    with zipfile.ZipFile(io.BytesIO(data)) as z: return sorted((i.filename, hashlib.sha256(signed.bare(i.filename, z.read(i))).hexdigest()) for i in z.infolist())


# ---- the owner's signature ----
def keys(top, at="HEAD"):
    """The keys in that commit, which is what the copies of that version check with. () before there were any."""
    r = git("show", f"{at}:src/signed.py", top=top, ok=False)
    if r.returncode: return ()
    return next((ast.literal_eval(n.value) for n in ast.parse(r.stdout).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "KEYS"), ())


def new_key(path, secret=getpass.getpass):
    """Makes the key and returns the half that goes into src/signed.py. The other half never leaves this file, and the file is of no use without the passphrase."""
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec
    path = Path(path)
    if path.exists(): raise SystemExit(f"{path} is there already. It is never written over: copies that are out there may know no other key")
    phrase = secret("A passphrase of four words or more: ")
    if len(phrase) < 16: raise SystemExit("That is too short. Take four words or more, 16 letters at least. Nothing was made")
    if secret("The same once more: ") != phrase: raise SystemExit("Those were two different ones. Nothing was made")
    key = ec.generate_private_key(ec.SECP256R1()); path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "xb") as f: f.write(key.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.BestAvailableEncryption(phrase.encode())))
    return public(key)


def public(key):
    from cryptography.hazmat.primitives import serialization as s
    return base64.b64encode(key.public_key().public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)[1:]).decode()


def sign(top, version, path, secret, trusted):
    """The owner's signature under the files of this commit. trusted: the keys that the copies out there know."""
    from cryptography.hazmat.primitives import hashes, serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    if not Path(path).is_file(): raise SystemExit(f"Releases are signed, and the key is not at {path}. TERPPILOT_RELEASE_KEY can name another file, such as the spare. Nothing went out")
    try: key = s.load_pem_private_key(Path(path).read_bytes(), secret("The passphrase of the key for releases: ").encode())
    except (ValueError, TypeError): raise SystemExit("That is not its passphrase. Nothing went out") from None
    if public(key) not in trusted: raise SystemExit(f"The copies that are out there do not know the key in {path}, so none of them would take this release. Sign with one they know. Nothing went out")
    r, x = utils.decode_dss_signature(key.sign(signed.says(version, signed.inside(packed(top))), ec.ECDSA(hashes.SHA256())))
    return base64.b64encode(r.to_bytes(32, "big") + x.to_bytes(32, "big")).decode()


def signature(top, tag):
    """What the owner put into the tag, or b""."""
    m = re.search(r"(?m)^signed: (\S+)$", git("tag", "-l", "--format=%(contents)", tag, top=top).decode("utf-8", "replace"))
    return m[1].encode() if m else b""


# ---- Microsoft's signature ----
def scripts(out, to):
    """The scripts that run on people's PCs, out of the ZIP and into a folder of their own. Those in lab/ and .github/ are for us."""
    path, = Path(out).glob("TerpPilot-*.zip"); some = {f: data for f, data in signed.inside(path.read_bytes()).items() if re.fullmatch(r"get\.ps1|src/[^/]+\.ps1", f)}
    for f, data in some.items(): (Path(to) / f).parent.mkdir(parents=True, exist_ok=True); (Path(to) / f).write_bytes(data)
    return some


def put_back(out, to):
    """The signed scripts into the ZIP, and its new checksum beside it. Everything else in it stays, and a script that is not the old one plus a signature ends it."""
    path, = Path(out).glob("TerpPilot-*.zip"); made = io.BytesIO(); names = []
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(made, "w", zipfile.ZIP_DEFLATED) as new:
        new.comment = z.comment
        for i in z.infolist():
            data, at = z.read(i), Path(to) / i.filename.removeprefix("TerpPilot/")
            if i.filename.endswith(".ps1") and at.is_file():
                now = at.read_bytes(); names.append(i.filename)
                if now == data: raise SystemExit(f"{i.filename} came back without a signature")
                if signed.bare(i.filename, now) != data: raise SystemExit(f"{i.filename} came back changed, and not only signed")
                data = now
            new.writestr(i, data)
    path.write_bytes(made.getvalue())
    (Path(out) / "SHA256SUMS.txt").write_bytes(f"{hashlib.sha256(made.getvalue()).hexdigest()} *{path.name}\n".encode())
    return names


def make(top, out):
    """What a release consists of. The folder inside the ZIP is always called TerpPilot: get.ps1 counts on that, and on the names of the files."""
    version, notes = ready(top); out = Path(out); out.mkdir(parents=True, exist_ok=True); name = f"TerpPilot-{version}.zip"
    data = packed(top)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if missing := {f"TerpPilot/{n}" for n in WHOLE} - set(z.namelist()): raise SystemExit(f"Not in the ZIP: {', '.join(sorted(missing))}")
    (out / name).write_bytes(data)
    (out / "SHA256SUMS.txt").write_bytes(f"{hashlib.sha256(data).hexdigest()} *{name}\n".encode())
    if keys(top):                    # the tag brings the signature along. GitHub's checkout leaves out what a tag says, so it is fetched once more
        if not signature(top, f"v{version}"): git("fetch", "--quiet", "--force", "--no-tags", "origin", f"+refs/tags/v{version}:refs/tags/v{version}", top=top)
        if not (found := signature(top, f"v{version}")): raise SystemExit(f"Releases are signed, and the tag v{version} has no signature, so no installed copy would take it. Send it with: python lab/release.py")
        (out / "SIGNATURE.txt").write_bytes(found + b"\n")
    notes = re.sub(r"\]\((?!https?:|#)([^)]+)\)", rf"]({REPO}/blob/v{version}/\1)", notes)          # on the release page they start somewhere else
    (out / "notes.md").write_bytes((f"**Update:** say \"update yourself\" (from 0.5.0 on), or close TerpPilot and run `update.cmd`. Your settings and history stay. **New here?** The line on the [front page]({REPO}#readme) sets it up, "
                                    f"or take `{name}` below, extract it and run `install.cmd`.\n\n{notes}\n").encode("utf-8"))
    return version, out / name


def fetch(url):
    """What is there, or None: nothing yet, or no internet at the moment. It is asked again anyway."""
    try:
        with urllib.request.urlopen(url, timeout=60) as r: return r.read()
    except (OSError, http.client.HTTPException): return None


def published(version, repo, top, commit):
    """Is it out, whole and right, and exactly this commit? Read back from where everybody gets it."""
    at = f"{repo}/releases/download/v{version}"
    if not (sums := fetch(f"{at}/SHA256SUMS.txt")) or not (data := fetch(f"{at}/TerpPilot-{version}.zip")): return False
    if sums.decode().split() != [hashlib.sha256(data).hexdigest(), f"*TerpPilot-{version}.zip"]: raise SystemExit(f"v{version} is out, but its ZIP and its checksum do not belong together, so get.ps1 refuses it. main was not changed. Look at {repo}/releases")
    try: theirs = inside(data)
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, EOFError): theirs = []
    if theirs != (ours := inside(packed(top, commit))):
        other = sorted({n for n, _ in set(theirs) ^ set(ours)})[:5]
        raise SystemExit(f"v{version} is out, but its ZIP is not what this commit holds: {', '.join(other)}. main was not changed. Do not install it. Look at {repo}/releases, and at who can get into the project")
    if known := keys(top, commit):
        if not (found := fetch(f"{at}/SIGNATURE.txt")): return False
        if not signed.right(version, signed.inside(data), found, known): raise SystemExit(f"v{version} is out, but its signature is not the owner's, so no installed copy takes it. main was not changed. Look at {repo}/releases")
    return True


def publish(top=TOP, repo=REPO, ask=input, wait=60, most=90, secret=getpass.getpass, key=None):
    version, notes = ready(top); tag, mine = f"v{version}", git("rev-parse", "HEAD", top=top).decode().strip()
    if (on := git("branch", "--show-current", top=top).decode().strip()) != "main": raise SystemExit(f"This is the branch {on or 'of nothing'}. Releases are made from main")
    if git("cat-file", "-e", "HEAD:.github/workflows/release.yml", top=top, ok=False).returncode: raise SystemExit(".github/workflows/release.yml is not in this commit, so GitHub would not make the release")
    git("fetch", "--quiet", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main", top=top)
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD", top=top, ok=False).returncode: raise SystemExit("main on GitHub has commits that are not in here. Bring them in first: git pull --rebase")
    known, before = keys(top), keys(top, "origin/main")          # main is the last release, so those are the keys that the newest copies check with
    trusted = [k for k in known if not before or k in before]          # the copies out there check with the old ones, and the new version is checked with its own
    if before and not known: raise SystemExit("src/signed.py has no key any more, and the copies that are out there want a signature. Put the key back")
    if known:
        try: import cryptography          # noqa: F401
        except ImportError: raise SystemExit(r"Releases are signed, and this Python has no cryptography. Run it with .venv\Scripts\python") from None
    there = dict(reversed(x.split("\t")) for x in git("ls-remote", "--tags", "origin", top=top).decode().splitlines())
    sent = there.get(f"refs/tags/{tag}^{{}}") or there.get(f"refs/tags/{tag}")
    if sent and sent != mine: raise SystemExit(f"{tag} went out already, from another commit. A release is never changed: put the next number into VERSION and at the top of CHANGELOG.md")
    if not sent:
        old = [tuple(map(int, m[1].split("."))) for t in there if (m := re.fullmatch(rf"refs/tags/v({NUMBER})", t))]
        if old and tuple(map(int, version.split("."))) < max(old): raise SystemExit(f"v{'.'.join(map(str, max(old)))} is out already, and {tag} would be older")
        print(f"\n{tag}, commit {mine[:9]}: {git('log', '-1', '--format=%s', top=top).decode('utf-8').strip()}\nNot on GitHub yet: {git('rev-list', '--count', 'origin/main..HEAD', top=top).decode().strip()} commits\n\n{notes}\n")
        try: said = ask(f"Publish this as {tag}, for everybody? Type yes: ")
        except EOFError: said = ""
        if said.strip().lower() != "yes": raise SystemExit("Nothing went out.")
        if git("rev-parse", "-q", "--verify", f"refs/tags/{tag}", top=top, ok=False).returncode:
            own = f"\n\nsigned: {sign(top, version, key or os.environ.get('TERPPILOT_RELEASE_KEY') or KEY, secret, trusted)}" if known else ""
            git("tag", "-a", tag, "-m", f"TerpPilot {version}{own}", top=top)
        if git("rev-parse", f"{tag}^{{commit}}", top=top).decode().strip() != mine: raise SystemExit(f"There is a tag {tag} in this folder, on another commit. It never went out. Take it away: git tag -d {tag}. Then run this again")
        if known and not signed.right(version, signed.inside(packed(top)), signature(top, tag), trusted): raise SystemExit(f"The tag {tag} in this folder is not signed with the key for releases. It never went out. Take it away: git tag -d {tag}. Then run this again")
        git("push", "--quiet", "origin", f"refs/tags/{tag}", top=top)
    # main last: get.ps1 comes from there, and it must not look for a release that is not there yet
    if out := published(version, repo, top, mine): print("It is published already.")
    else: print(f"GitHub runs the tests and sets it up on a clean Windows now, and publishes it only if both go well: {repo}/actions\nThat can take half an hour. Ctrl+C is fine: run this again later and it goes on from here.", flush=True)
    end = time.monotonic() + most * 60
    while not out:
        if time.monotonic() >= end:
            raise SystemExit(f"Not published yet, and main was not changed. Look at {repo}/actions. A hiccup: 'Re-run failed jobs' there, then run this again. "
                             f"A real mistake: git push --delete origin {tag}; git tag -d {tag}; repair it, commit, and run this again.")
        time.sleep(wait); out = published(version, repo, top, mine)
    git("push", "--quiet", "origin", f"{mine}:refs/heads/main", top=top)
    print(f"{tag} is out: {repo}/releases/tag/{tag}")


def main(words):
    if words[:1] == ["make"] and len(words) == 2: print("made", make(TOP, words[1])[1])
    elif words[:1] == ["scripts"] and len(words) == 3: print("\n".join(scripts(*words[1:])))
    elif words[:1] == ["signed"] and len(words) == 3: print("signed and back in the ZIP:", *put_back(*words[1:]))
    elif words[:1] == ["key"] and len(words) < 3:
        at = Path(words[1]) if words[1:] else KEY; half = new_key(at)
        print(f"\nThe key is in {at}. Copy that file to a USB stick as well: if it is lost and there is no spare, installed copies can no longer update themselves.\nThis half is public. It goes between the brackets of KEYS in src/signed.py, with the quotes and the comma:\n\n    \"{half}\",\n")
    elif words == ["check"]:
        at = TOP / "release/public/CHANGELOG.md"            # before the export
        bad = problems((TOP / "VERSION").read_text("utf-8").strip(), (at if at.is_file() else TOP / "CHANGELOG.md").read_text("utf-8"))
        print("\n".join(f"WRONG {b}" for b in bad) or "VERSION and CHANGELOG.md are fit to go out"); return int(bool(bad))
    elif not words: publish()
    else: print(__doc__); return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try: sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt: sys.exit("Stopped. Run it again to go on.")
