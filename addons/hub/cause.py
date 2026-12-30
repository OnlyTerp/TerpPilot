"""What a failed run says, as one sentence that somebody can act on. By fixed rules: the log is a stranger's text, and these only take a name or a number out of it."""
import re

ENDS = r"(?:py|[cm]?[jt]sx?|vue|svelte|rs|go|java|kt|cs|c|cc|cpp|h|rb|php|swift|dart|lua|luau|css|scss|json|ya?ml|toml|html)"
FILE = rf"(?P<file>[\w@.()\[\]/\\-]*?[\w)\]-]\.{ENDS})"
base = lambda path: re.split(r"[/\\]", path)[-1]
where = lambda m: f"{base(m['file'])}, line {int(m['line'])}"
NOT_THERE = "it cannot find {0}. Either that file was never committed, or its capital letters differ: the build machine looks at them, Windows does not"
MISSING = "it cannot find the package {0}. It is probably not in the project's list of packages"


def module(m):
    name = m["name"]
    return (NOT_THERE if re.match(r"[./\\~@]/|\.{1,2}[/\\]|/", name) else MISSING).format(name)


# (what stands in the log, what that means). The first that fits counts, so what is only a consequence of something else stands further down.
RULES = [(re.compile(p, re.M), says) for p, says in (
    (r"can only install packages when your package\.json and |ERR_PNPM_OUTDATED_LOCKFILE|lockfile would have been modified|lockfile had changes, but lockfile is frozen|cannot update the lock file .* because --locked was passed|lock file .* needs to be updated|(?:poetry|uv)\.lock .*(?:not up to date|significantly|needs to be updated)",
     "package list and lock file do not match{missing}. Run the install once on your PC and commit the lock file"),
    (r"Input required and not supplied: (?P<name>[\w-]{1,60})", lambda m: f"the setting {m['name']} is empty. The secret it comes from is probably not set in the repository"),
    (r"(?i)\b(?:environment variable|env(?:ironment)? var|secret|variable)s?:? [\"'`]?(?P<name>[A-Z][A-Z0-9_]{2,60})[\"'`]? (?:is |was )?(?:not (?:set|defined|found|provided)|missing|required|undefined|empty)|(?-i:(?<![\w.])(?P<name2>[A-Z][A-Z0-9]*_[A-Z0-9_]{2,60}))[\"'`]? (?:is |was )?(?:not (?:set|defined|provided)|missing|required)\b",
     lambda m: f"{m['name'] or m['name2']} is not set there. It has to be put into the settings of the repository or of the host"),
    (r"ModuleNotFoundError: No module named ['\"](?P<name>[\w.]{1,80})", module),
    (r"(?:Cannot find module|Can't resolve|Could not resolve|Failed to resolve import|Cannot find package) ['\"](?P<name>[^'\"\n]{1,120})['\"]", module),
    (r"npm (?:error|ERR!) code ERESOLVE|unable to resolve dependency tree", "two packages want different versions of the same one, so the install gives up"),
    (r"(?i)The engine \"?node\"? is incompatible|Unsupported engine|requires Node(?:\.js)? (?:version )?[>=^~v\d]|Node\.js version .{0,40} is required", "it needs another version of Node than the build machine uses"),
    (r"(?i)requires a different Python|requires-python .{0,60}(?:not|incompatible)|Package .{1,80} requires a different Python", "it needs another version of Python than the build machine uses"),
    (rf"^(?:Error: )?{FILE}(?:\((?P<line>\d+),\d+\)|:(?P<line2>\d+):\d+)(?: -|:) error TS\d+: (?P<what>.{{1,140}})", lambda m: f"a type error in {base(m['file'])}, line {int(m['line'] or m['line2'])}: {m['what'].rstrip(' .')}"),
    (r"^FAILED (?P<file>[\w./\\-]+\.py)::(?P<name>[\w:\[\]., -]{1,90}?)(?: - (?P<what>.{1,140}))?$", lambda m: f"the test {m['name'].split('::')[-1]} fails" + (f" with {m['what']}" if m["what"] else "")),
    (r"^\s*● (?P<name>.{3,110})$", lambda m: f"the test {m['name'].split(' › ')[-1].strip()} fails"),
    (r"^\s*FAIL\s+\S+(?: \[[^\]]*\])? > (?P<name>.{3,110})$", lambda m: f"the test {m['name'].split(' > ')[-1].strip()} fails"),
    (r"^\s*--- FAIL: (?P<name>\w{1,90})", lambda m: f"the test {m['name']} fails"),
    (r"^test (?P<name>[\w:]{1,90}) \.\.\. FAILED", lambda m: f"the test {m['name'].split('::')[-1]} fails"),
    (r"^\s*not ok \d+ -? ?(?P<name>.{3,90})$", lambda m: f"the test {m['name'].strip()} fails"),
    (rf"^\s*(?:File \")?{FILE}(?:\", line |:)(?P<line>\d+)[^\n]*(?:\n.*){{0,4}}?\n\s*(?P<kind>SyntaxError|IndentationError): (?P<what>.{{1,120}})", lambda m: f"{where(m)} cannot be read by the program: {m['what'].rstrip('.')}"),
    (rf"^error(?:\[E\d+\])?: (?P<what>.{{1,140}})\n\s*--> {FILE}:(?P<line>\d+)", lambda m: f"{where(m)}: {m['what'].rstrip('.')}"),
    (rf"^{FILE}:(?P<line>\d+)(?::\d+)?:? (?:fatal )?error: (?P<what>.{{1,140}})", lambda m: f"{where(m)}: {m['what'].rstrip('.')}"),
    (r"✖ \d+ problems? \((?P<n>[1-9]\d*) errors?", lambda m: f"the linter found {m['n']} error{'s' * (m['n'] != '1')}. That is about style and habits, not about whether it runs"),
    (r"^Found (?P<n>[1-9]\d*) errors?\.$", lambda m: f"the linter found {m['n']} error{'s' * (m['n'] != '1')}"),
    (r"Code style issues (?:found|were found)|^would reformat |^\d+ files? would be reformatted", "some files are not formatted the way the project wants. Nothing is broken, the formatter has to run once"),
    (r"JavaScript heap out of memory|\bOOMKilled\b|exit code 137\b|Cannot allocate memory", "the build machine ran out of memory"),
    (r"No space left on device", "the disk of the build machine was full"),
    (r"has exceeded the maximum execution time", "it took too long and was cut off"),
    (r"Resource not accessible by integration|refusing to allow an? (?:GitHub App|OAuth App)|Permission to \S+ denied", "the workflow is not allowed to do that on GitHub. Its permissions have to say so"),
    (r"(?i)(?:unable to resolve action|this request has been automatically failed because it uses a deprecated version of) [`\"']?(?P<name>[\w./@:-]{1,80})", lambda m: f"it uses {m['name'].rstrip('.:`')}, which GitHub does not run any more or cannot find"),
    (r"toomanyrequests|(?i:rate limit exceeded)|\b429 Too Many Requests", "another service had too many requests from there. Running it again later may be enough"),
    (r"\bETIMEDOUT\b|\bECONNRESET\b|\bEAI_AGAIN\b|Could not resolve host|\b50[234] (?:Bad Gateway|Service Unavailable|Gateway Time-?out)", "another server did not answer. That is no fault in your code, and running it again may be enough"))]
STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")
PAINT = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
LEFT = re.compile(r"^npm (?:error|ERR!) Missing: (@?[\w./-]+)@", re.M)


def plain(log):
    """The log without what GitHub and the colours put in front of each line."""
    out = []
    for x in log.splitlines():
        x = STAMP.sub("", PAINT.sub("", STAMP.sub("", x.split("\t", 2)[-1].lstrip("\ufeff"))))[:400].rstrip()
        out.append(re.sub(r"^##\[error\]", "", x))
    return "\n".join(out)


def cause(log):
    """Why it failed, as the end of "It is red because ...", or "" when no rule knows it."""
    text = plain(log[-400_000:])
    for rule, says in RULES:
        if m := rule.search(text):
            if callable(says):
                return says(m)
            missing = list(dict.fromkeys(LEFT.findall(text)))
            return says.format(missing=f": {', '.join(missing[:3])}{' and more' * (len(missing) > 3)} {'is' if len(missing) == 1 else 'are'} missing in it" if missing else "") if "{missing}" in says else says
    return ""
