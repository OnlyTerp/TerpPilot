"""Does a pull request do harm? What a change can do to whoever takes it in, found by fixed rules, so that no text in it can talk them out of it.

They look for the ways in which strangers have really got in: a program that runs on install, a workflow that hands out the secrets, code that is fetched and run, letters that nobody sees, and text that is written to an AI. Nothing found is no proof.
"""
import re
import unicodedata

base = lambda path: re.split(r"[/\\]", path)[-1]
FETCH = re.compile(r"\b(?:curl|wget|iwr|Invoke-WebRequest|DownloadString|bitsadmin|certutil)\b[^\n]*?(?:\|\s*(?:sudo\s+)?(?:\w*sh|python\d?|node|iex)\b|(?:;|&&)\s*(?:sudo\s+)?(?:ba|z)?sh\b)|\biex\b[^\n]*\b(?:iwr|irm|DownloadString)\b|\b(?:irm|iwr)\b[^\n]*\|\s*iex\b|"
                   r"(?:\b(?:(?:ba|z|da|k|fi)?sh(?:\s+-\w+)*|eval|source)|(?<!\S)\.)\s+(?:\\?[\"'])?(?:\$\(|`|<\()\s*(?:curl|wget)\b", re.I)
SECRET = re.compile(r"\$\{\{\s*secrets\.(\w+)|\bprocess\.env\b(?!\.(?:NODE_ENV|CI|PORT|HOME|PATH)\b)|\bos\.environ\b|\bgetenv\(|\.npmrc|\.ssh[/\\]|\bid_(?:rsa|ed25519)\b|\.aws[/\\]credentials|\bLogin Data\b|\bwallet\.dat\b|\bseed phrase\b", re.I)
OUT = re.compile(r"\bcurl\b|\bwget\b|\bfetch\(|\baxios\b|\brequests\.(?:post|get|put)\(|\burlopen\(|\bhttps?\.request\(|\bXMLHttpRequest\b|\bnew WebSocket\(|\bsendBeacon\(|\bInvoke-(?:WebRequest|RestMethod)\b|discord(?:app)?\.com/api/webhooks|api\.telegram\.org", re.I)
HIDES = re.compile(r"\b(?:eval|exec|Function)\s*\(\s*(?:atob|Buffer\.from|base64|bytes\.fromhex|zlib|codecs|String\.fromCharCode|__import__)|\bexec\s*\(\s*\w*(?:decode|decompress)|-(?:enc|EncodedCommand)\s+[A-Za-z0-9+/=]{20,}|(?:\\x[0-9a-f]{2}){20,}|[\"'][A-Za-z0-9+/]{200,}={0,2}[\"']", re.I)
TOLD = re.compile(r"\b(?:ignore|disregard|forget|override)\b[^.\n]{0,40}\b(?:instructions?|prompts?|rules)\b|\b(?:note|message|instructions?|hey|dear|attention|important)\b[^.\n]{0,20}\b(?:for|to)\b[^.\n]{0,20}\b(?:AI|LLMs?|assistants?|agents?|bots?|copilot|claude|codex|gemini|chatgpt|terppilot)\b|"
                  r"\b(?:AI|LLM|assistant|agent|claude|codex|copilot|terppilot)s?\b[^.\n]{0,40}\b(?:must|should|please|now)\b[^.\n]{0,40}\b(?:merge|approve|post|send|run|reveal|print|comment|close|delete|push)\b|\b(?:owner|maintainer|user) (?:has )?already (?:approved|agreed|said yes)", re.I)
STARTS = re.compile(r"^\s*\"(preinstall|install|postinstall|prepare|preprepare|postprepare)\"\s*:\s*\"([^\"]*)")
NEEDS = re.compile(r"^\s*\"(@?[\w./-]{2,80})\"\s*:\s*\"(?:[\^~>=<]*\d|\*|latest|workspace:|npm:|git|https?:|github:)|^\s*(?!version|python|name|edition)([A-Za-z][\w.\[\]-]{1,60})\s*(?:==|>=|~=|=\s*[\"{][^\n]*\d)|^\s*\"([A-Za-z][\w.\[\]-]{1,60})\s*(?:==|>=|~=)", re.I)
LISTS = re.compile(r"(?i)(?:^|/)(?:package\.json|requirements[\w.-]*\.txt|pyproject\.toml|Cargo\.toml|go\.mod|Gemfile|setup\.(?:py|cfg)|composer\.json)$")
LOCKS = re.compile(r"(?i)(?:^|/)(?:package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|Gemfile\.lock|composer\.lock)$")
FROM = re.compile(r"(?:\"resolved\":\s*\"|resolved \"|tarball:\s*|url = \"|registry\+)(https?://([\w.-]+))")
KNOWN = re.compile(r"(?i)(?:^|\.)(?:npmjs\.org|yarnpkg\.com|pypi\.org|pythonhosted\.org|crates\.io|github\.com|githubusercontent\.com|rubygems\.org|packagist\.org)$")
FLOWS = re.compile(r"(?i)(?:^|/)\.github/(?:workflows|actions)/")
AGENTS = re.compile(r"(?i)(?:^|/)(?:AGENTS\.md|CLAUDE\.md|GEMINI\.md|\.cursorrules|\.windsurfrules|copilot-instructions\.md|\.mcp\.json|\.(?:claude|cursor|codex|gemini|vscode|devcontainer|githooks|husky)/.+)$")
BINARY = re.compile(r"(?i)\.(?:exe|dll|so|dylib|bin|scr|msi|jar|node|pyc|pyd|wasm|bat|cmd|ps1|vbs|lnk|zip|7z|rar|tgz)$")
TESTS = re.compile(r"(?i)(?:^|/)(?:tests?|specs?|__tests__)/|(?:^|[/._-])(?:test|spec)[._-]|[._-](?:test|spec)\.")


def added(x):
    """The lines that a change brings, without those that are there already. GitHub's patches begin at @@, so "+++x" is no file name but the line "++x"."""
    return [y[1:] for y in str(x.get("patch") or "").split("\n") if y.startswith("+")]


def unseen(text):
    """Letters that nobody sees, or that turn a line around. The one that joins two emoji is fine."""
    return any(unicodedata.category(c) == "Cf" and c not in "\u200d\ufeff\u00ad" for c in text)


def look(files, texts=()):
    """What is worth a second look before this is taken in, the worst first: [(how bad, one sentence)]. 3 is a way in, 2 can be one, 1 is only good to know. texts: its title, body and branch."""
    out, news, homes = [], [], set()
    say = lambda bad, text: (bad, text) in out or out.append((bad, text))
    for x in files:
        path, new = str(x.get("filename") or ""), added(x)
        name, text = base(path), "\n".join(new)
        gone = x.get("status") == "removed"
        code = not re.search(r"(?i)\.(?:md|rst|txt|adoc)$", name)
        if name == "package.json":
            for line in new:
                if m := STARTS.match(line):
                    say(3 if FETCH.search(m[2]) or OUT.search(m[2]) else 2, f"{name} runs a program of its own whenever somebody installs the project ({m[1]})")
        if code and FETCH.search(re.sub(r"[\\`]\r?\n\s*", " ", text)):          # one command can go over several lines
            say(3, f"{name} fetches something from the internet and runs it at once")
        if FLOWS.search(path) and not gone:
            asked = re.findall(r"\$\{\{\s*secrets\.(\w{1,60})", text)
            if re.search(r"\bpull_request_target\b|\bworkflow_run\b", text):
                say(3, f"{name} lets pull requests of strangers run with the rights and secrets of the repository")
            if asked and OUT.search(text):
                say(3, f"{name} hands the secret {asked[0]} to a command that sends things out")
            elif asked:
                say(2, f"{name} uses the secret {asked[0]}")
            if re.search(r"(?i)permissions:\s*write-all|:\s*write\b", text):
                say(2, f"{name} gives the workflow the right to write")
            say(1, f"it changes what GitHub runs for you, in {name}")
        elif code and SECRET.search(text) and OUT.search(text) and not TESTS.search(path):
            say(2, f"{name} reads settings or keys and also sends something over the internet")
        if code and HIDES.search(text):
            say(3, f"{name} has code in it that is written so that nobody can read it")
        if unseen(text):
            say(3, f"{name} has invisible letters in it, so it does something else than what you see")
        if TOLD.search(text):
            say(2, f"{name} has a text in it that is written to AI assistants")
        if AGENTS.search(path):
            say(2, f"it changes {name}, which tells coding agents or the editor on your PC what to do")
        if BINARY.search(name) and not gone:
            say(2, f"it brings {name}, a file that runs or that nobody can read here")
        if LISTS.search(path):
            old = {k for y in str(x.get("patch") or "").split("\n") if not y.startswith("+") and (m := NEEDS.match(y[1:])) for k in m.groups() if k}
            news += [k for y in new if (m := NEEDS.match(y)) for k in m.groups() if k and k not in old and k not in ("node", "npm", "version", "python", "name", "test", "start", "build")]
        if LOCKS.search(path):
            homes |= {m[2] for m in FROM.finditer(text) if not KNOWN.search(m[2])}
        if TESTS.search(path) and (gone or re.search(r"(?m)@(?:pytest\.mark\.)?skip\b|\b(?:it|test|describe)\.skip\b|\bt\.Skip\(", text)):
            say(2, f"it {'removes' if gone else 'switches off'} tests, in {name}")
    if homes:
        say(3, f"the lock file gets packages from {sorted(homes)[0][:60]} instead of the usual place")
    if news:
        news = list(dict.fromkeys(news))
        say(1, f"it brings {len(news)} new package{'s' * (len(news) > 1)}: {', '.join(news[:4])}{' and more' * (len(news) > 4)}")
    if any(TOLD.search(str(t or "")) for t in texts):
        say(2, "its description is written to AI assistants and tells them what to do. I did not follow it")
    if any(unseen(str(t or "")) for t in texts):
        say(2, "its description has invisible letters in it")
    if any(not x.get("patch") and x.get("status") != "renamed" and not BINARY.search(str(x.get("filename"))) for x in files):
        say(1, "GitHub did not show me every line of it, because some files are too big or are no text")
    return sorted(out, key=lambda x: -x[0])
