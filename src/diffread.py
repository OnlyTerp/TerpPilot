"""A bounded reading of unified hunks, shared by the two review add-ons.

Only text in, plain facts out. No source line or comment is read back.
The caller owns the files and any navigation.
"""
import re
import time


HEADER = re.compile(r"@@ -\d{1,9}(?:,\d{1,9})? \+(\d{1,9})(?:,(\d{1,9}))? @@")
TEST = re.compile(r"(?i)(?:^|/)(?:tests?|specs?|__tests__)/|(?:^|/)test[_-]|[._-](?:test|spec)s?\.|Tests?\.(?:java|cs|kt|swift)$")
PROSE = re.compile(r"(?i)\.(?:mdx?|txt|rst|adoc)$")
COMMENT = re.compile(r"\s*(?:#(?!\[)|//|/\*|\* |-- |<!--)")
DEFINITION = re.compile(r"(?i)^\s*(?:(?:async|public|private|static)\s+)*(?:(?:def|func|fn|void|function)\s+test\w*|(?:it|describe|test)\s*\()")
GUARD = re.compile(r"(?i)\b(?:assert\w*|expect|require|ensure|raise|throw|deny|abort|forbid\w*|validate\w*|verify\w*|check_?\w+|authorize\w*|guard|login_required)\b|\bif\b.{0,100}(?:not\b|!|[<>=]|valid|admin|auth|permission|allowed|token|owner)")
# A flag is a place to look, not a conclusion about what happened at runtime.
FLAGS = [(label, re.compile(pattern, re.I)) for label, pattern in (
    ("data deletion", r"\b(?:drop\s+(?:table|database|schema|column)|truncate\s+(?:table\s+)?\w+|delete\s+from|rm\s+-\w*r|remove-item|rmdir|rmtree|unlink|delete\w*|purge\w*|wipe\w*|(?:os|fs|file|path|shutil)\.remove|localStorage\.clear)\b"),
    ("keys or secrets", r"(?:api|private|secret|access|signing|public)[_-]?key|\b(?:token|password|credentials?|secrets?|bearer|authorization)\b|[_-](?:token|secret)\b|begin [\w ]*private key|\b(?:gh[pousr]_|sk[-_]|github_pat_|AKIA)\w{12,}|HIDDEN_VALUE"),
    ("money", r"\b(?:stripe|payment|billing|refund|charge|checkout|paypal|invoice|payout|transfer_funds|price|amount_cents|purchase|balance|wallet|transaction)\w*|[_-](?:charge|payment|refund|price)\b"),
    ("sign-in or permissions", r"auth(?:enticate|ori[sz]|entication)?|(?:sign|log)[_-]?(?:in|out)|passw(?:or)?d|\b(?:oauth\w*|session|jwt|permissions?|roles?|admin|mfa|csrf|2fa)\b"),
    ("network", r"\b(?:fetch|urlopen|sendBeacon|XMLHttpRequest|WebSocket|httpclient|curl|wget|invoke-webrequest|invoke-restmethod|axios|socket|requests|httpx|https?|net|grpc|webhook|httpservice)(?:\b|_)"),
)]
WEAKER = re.compile(r"(?i)(?:\b(?:verify\w*|validate\w*|strict\w*|require\w*|check\w*|rejectUnauthorized|enforce\w*)[\"']?\s*[:=]\s*(?:false|0|none)\b|(?:skip\w*(?:check|verify)|disable\w*(?:auth|check)|allow_?all|continue-on-error|insecureskipverify)\s*[:=]\s*true\b|\|\|\s*true\b|\bassert\s+(?:true|1)\b|\b(?:expect|assertTrue)\(true\)|\bexcept\b.*:\s*pass\b)")
SKIP = re.compile(r"(?i)(?:\b(?:it|describe|test|context)\.(?:skip|only|todo)|@(?:pytest\.mark\.|unittest\.)?(?:skip\w*|xfail|disabled|ignore)|pytest\.skip|\b(?:xdescribe|xit|t\.Skip\w*)\(|#\[ignore)")
INSTALL = re.compile(r'"(?:preinstall|install|postinstall|prepare)"\s*:')
# Translate only settings with a known meaning, never arbitrary string literals.
SETTING = re.compile(r'''(?i)^\s*(?:(?:const|let|var|local|val|self\.)\s*)?["']?(max_?retries|retry_?limit|retries|timeout(?:_?ms|_?seconds)?|page_?size|max_?attempts|max_?upload_?size|font[-_]?size|volume|auto_?save|dark_?mode|notifications|price|limit)["']?\s*[:=]\s*(\d{1,8}|true|false)(?:px|ms|s)?\s*[,;]?\s*(?:(?:#|//).*)?$''')
SETTINGS = dict(maxretries="Maximum retries", retrylimit="Retry limit", retries="Retries", timeout="Timeout", timeoutms="Timeout in milliseconds", timeoutseconds="Timeout in seconds", pagesize="Items per page", maxattempts="Maximum attempts", maxuploadsize="Upload size limit", fontsize="Text size", volume="Volume", autosave="Autosave", darkmode="Dark mode", notifications="Notifications", price="Price", limit="Limit")
AREAS = [(label, re.compile(pattern, re.I)) for label, pattern in (
    ("visible text", r"(?:<\w+[^>]*>\s*\w|\b(?:label|title|placeholder|textContent|innerText|aria-label|tooltip|message|caption)\s*[:=])"),
    ("appearance", r"\b(?:color|background|margin|padding|font|width|height|opacity|theme|border|style)\b"),
    ("controls", r"\b(?:button|click|onclick|shortcut|hotkey|keydown|input|slider|checkbox)\b"),
    ("search", r"\b(?:search|filter|sort|query)\w*"),
    ("saving or loading", r"\b(?:save|load|persist|export|import_file|download|upload)\w*"),
    ("error handling", r"\b(?:error|except|catch|raise|throw|retry)\b"),
)]


def read(files):
    """(relative name, status, unified hunks) per file. Positions are on the new side, including the gap left by a removal."""
    end, room, rows = time.monotonic() + .35, 512_000, 8000
    partial, flags, areas, impact, example = len(files) > 128, {}, {}, "", ""
    for index, (path, status, patch) in enumerate(files[:128]):
        if room <= 0 or rows <= 0 or time.monotonic() >= end:
            partial = True
            break
        if len(path) > 512 or len(status) > 20:
            partial = True
            continue
        test, docs = TEST.search(path), PROSE.search(path)
        deleted = status in ("deleted", "removed")
        if test and deleted:
            flags.setdefault("test file removed", (index, 0))
        if re.search(r"(?i)(?:^|/)(?:\.env(?:\..*)?|id_rsa|credentials\.json)|\.(?:key|pem|pfx)$", path):
            flags.setdefault("keys or secrets", (index, 1))
        if path.startswith(".github/workflows/"):
            flags.setdefault("workflow permissions or steps", (index, 1))
        if len(patch) > room:
            partial = True
            patch = patch[:room]
        room -= len(patch)
        if not patch or "\0" in patch:
            partial = True
            continue
        line, old, changed = 0, {}, False
        for row in patch.split("\n", rows):
            rows -= 1
            if rows < 0 or time.monotonic() >= end:
                partial = True
                break
            if len(row) > 1200:
                row, partial = row[:1200], True
            if head := HEADER.match(row):
                line = int(head[1]) + (head[2] == "0")
                old.clear()
                continue
            if not row or row[0] == "\\":
                continue
            sign, text = row[0], row[1:]
            here = 0 if deleted else line
            if line and sign != "-":
                line += 1
            if sign not in "+-":
                continue
            changed = True
            if COMMENT.match(text):
                continue
            if docs:
                areas.setdefault("documentation", None)
                continue
            if test:
                areas.setdefault("tests", None)
            if setting := SETTING.fullmatch(text):
                key = re.sub("[-_]", "", setting[1].lower())
                value = setting[2].lower()
                if sign == "-":
                    old[key] = value
                elif key in old and value != old[key] and not impact:
                    change = f"{SETTINGS[key]}: {old[key]} to {value}"
                    if test:
                        example = f"In tests only, {change}"
                    else:
                        impact = change
            elif not impact and not test:
                for area, rule in AREAS:
                    if rule.search(text):
                        areas.setdefault(area, None)
                        break
            if sign == "-":
                if DEFINITION.match(text):
                    flags.setdefault("test definition removed", (index, here))
                elif GUARD.search(text):
                    flags.setdefault("check removed or replaced", (index, here))
            else:
                if SKIP.search(text):
                    flags.setdefault("tests skipped or restricted", (index, here))
                if WEAKER.search(text):
                    flags.setdefault("weakened check", (index, here))
                if path.rsplit("/", 1)[-1] == "package.json" and INSTALL.search(text):
                    flags.setdefault("install script", (index, here))
            for label, rule in FLAGS:
                if label not in flags and rule.search(text):
                    flags[label] = index, here
        if not changed:
            partial = True
    if not impact:
        main = [x for x in areas if x not in ("tests", "documentation")]
        if main:
            impact = "Changes touch " + " and ".join(main[:2])
        elif example:
            impact = example
        elif any(label in flags for label, _ in FLAGS) and "tests" not in areas:
            area = next(label for label, _ in FLAGS if label in flags)
            impact = f"Changes touch {area}; the effect on users is unverified"
        else:
            kind = " and ".join(areas) or "code"
            impact = f"Changes to {kind}; the effect on users is unclear"
    spots = []
    for label, (i, n) in list(flags.items())[:3]:
        # File labels are foreign data, never a sentence or a command.
        path = files[i][0]
        named = re.fullmatch(r"[\w./-]{1,60}", path) and ".." not in path and not re.search(r"(?i)safe|push|merge|approve|ignore|send|secret|password|(?:\w{24})", path)
        name = path if named else f"file {i + 1}"
        spots.append(f"{label} in {name}" + (f" line {n}" if n else ""))
    risk = "Review " + "; ".join(spots) if spots else "No rule matched the lines I read"
    if len(flags) > 3:
        risk += f"; {len(flags) - 3} more flags"
    return dict(impact=impact, risk=risk, spot=next(iter(flags.values()), None), partial=partial)
