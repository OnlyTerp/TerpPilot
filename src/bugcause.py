"""From a native diagnostic to a single, local change. No shell, model or file access here."""
import re
from dataclasses import dataclass

from playtest import bare, godot_fault, lent
from termflow import private


@dataclass(frozen=True)
class Fault:
    file: str
    line: int
    kind: str
    message: str

    def missing(self):
        for kinds, rule in UNDEFINED:
            if self.kind in kinds and (found := rule.search(self.message)):
                return found[1]
        return ''

    def expected(self):
        if self.kind in ('CS1002', 'CS1026', 'CS1513'):
            return {'CS1002':';', 'CS1026':')', 'CS1513':'}'}[self.kind]
        if self.kind in ('SyntaxError', 'Parse Error', 'Lua', 'TS1005'):
            return missing_token(self.message)
        return ''

    def at_source(self, lines):
        # Some parsers flag the first body token instead of the incomplete
        # header. Preserve the original diagnostic separately for replay.
        if self.line < 2:
            return self
        if self.kind == 'Lua' and self.expected() in ('then', 'do'):
            header = lines[self.line - 2].split('--')[0].strip()
            first = 'if|elseif' if self.expected() == 'then' else 'for|while'
            if re.match(rf'(?:{first})\b', header) and not re.search(r'\b(?:then|do)\b', header):
                return Fault(self.file, self.line - 1, self.kind, self.message)
        if self.kind == 'Parse Error' and self.message == 'Unexpected "Indent" in class body.':
            header = lines[self.line - 2].partition('#')[0].rstrip()
            body = lines[self.line - 1]
            if (re.fullmatch(r'(?:static\s+)?func\s+\w+\s*\([^()#]*\)(?:\s*->\s*\w+)?', header)
                    and body.startswith((' ', '\t')) and body.strip()):
                return Fault(self.file, self.line - 1, self.kind, 'Expected ":" after function declaration.')
        return self

    def cause(self):
        if name := self.missing():
            return f'{name} has no definition here' if not private(name) else 'a name has no definition here'
        if token := self.expected():
            return f'the parser expected {TOKENS[token]}'
        if self.kind in ('SyntaxError', 'Parse Error'):
            return 'the parser could not read this expression; I cannot prove which part is wrong'
        if self.kind in ('ZeroDivisionError', 'DivideByZeroException') or self.kind == 'Script Error' and 'division by zero' in self.message.lower():
            return 'it tried to divide by zero'
        if self.kind == 'KeyError':
            return 'the requested key was missing from the mapping'
        if self.kind == 'IndexError':
            return 'the requested position is outside the sequence'
        # Use the existing catalogue, not an arbitrary message (it may contain instructions).
        voice = lent('trace', 'voice')
        if not private(self.message) and not voice.ORDERS.search(self.message):
            known = voice.meaning(f'{self.kind}: {self.message}')
            if known:
                reason, _ = voice.sense(lent('trace', 'read').Fault(self.kind, self.message))
                return f'{reason}; I cannot prove the underlying cause'
        return 'I cannot prove the cause from this diagnostic'


# Only identifiers in a diagnostic, never a suggested replacement from its text.
NAME = r'([A-Za-z_][A-Za-z_0-9]{1,59})'
UNDEFINED = (
    (('NameError',), re.compile(rf"^name '{NAME}' is not defined")),
    (('ReferenceError', 'reportUndefinedVariable'), re.compile(rf'^{NAME} is not defined')),
    (('TS2304', 'TS2552'), re.compile(rf"^Cannot find name '{NAME}'")),
    (('CS0103',), re.compile(rf"^The name [`']{NAME}' does not exist in the current context")),
    (('Parse Error',), re.compile(rf'^Identifier [\'"]{NAME}[\'"] not declared in the current scope')),
    (('Parse Error',), re.compile(rf'^Function "{NAME}\(\)" not found in base self')),
    (('Lua',), re.compile(rf"^attempt to .*?\(global '{NAME}'\)")),
    (('Lua',), re.compile(rf"^attempt to .*?global '{NAME}' \(a nil value\)")),
)
LUA = re.compile(r'^(?:[^\n]*?lua[\d.]*(?:\.exe)?: )?(.+?\.lua):(\d{1,7}): (.+)$', re.I)
PROBLEM = re.compile(r'^([\w.:/\\-]+\.(?:py|[cm]?[jt]sx?|cs|lua|gd))[: ]+(.+?)\s+(?:[\w.]+\()?((?:CS|TS)?\d{1,6}|reportUndefinedVariable)\)?\s+\[Ln (\d{1,7}), Col \d+\]$')


def diagnose(text):
    """Use the project's stack ordering (original cause, nearest application frame)."""
    lines = bare(text).splitlines()
    if not lines:
        return None
    read = lent('trace', 'read')
    if got := godot_fault(lines):
        if m := re.search(r'res://([^\s:()]+\.gd):(\d{1,7})', ' '.join(got)):
            message = re.sub(r'^(?:USER )?SCRIPT ERROR: (?:Parse Error: )?', '', got[0])
            return Fault(m[1], int(m[2]), 'Parse Error' if 'Parse Error:' in got[0] else 'Script Error', message)
    for line in reversed(lines[-600:]):
        if m := LUA.fullmatch(line[:1500]):
            if not line.startswith(('\t', ' ')):
                return Fault(m[1], int(m[2]), 'Lua', m[3])
        if m := PROBLEM.fullmatch(line[:1500]):
            message = re.sub(r'^"(\w+)" is not defined', r'\1 is not defined', m[2])
            kind = ('TS' if m[3].isdigit() and m[1].endswith(('.ts', '.tsx', '.js')) else '') + m[3]
            return Fault(m[1], int(m[4]), kind, message)
    got = read.newest(lines, False)
    if got and not got.root.short and (spot := got.root.spot) and spot.mine and spot.line:
        return Fault(spot.file, spot.line, got.root.kind, got.root.text)
    return None


TOKENS = {':':'a colon', ';':'a semicolon', ')':'a closing parenthesis', ']':'a closing square bracket', '}':'a closing brace', 'then':'then', 'do':'do', 'end':'end'}
CLOSE = {'(':')', '[':']', '{':'}'}


def missing_token(text):
    if m := re.search(r'''(?:[Ee]xpected (?:closing )?["']([:;)}\]])["']|["']([:;)}\]]|then|do|end)["'] expected)''', text):
        return m[1] or m[2]
    if m := re.search(r"'([({\[])' was never closed", text):
        return CLOSE[m[1]]
    if 'missing ) after argument list' in text:
        return ')'
    return ''


@dataclass(frozen=True)
class Change:
    start: int
    old: str
    new: str

    def apply(self, source):
        return source[:self.start] + self.new + source[self.start + len(self.old):]

    def describe(self):
        if not self.old:
            return 'Insert ' + TOKENS[self.new.strip()]
        return f'Change {self.old} to {self.new}'


def near(a, b):
    """One substitution, transposition, dropped or doubled letter. Never fuzzy-match a sentence."""
    if min(len(a), len(b)) < 3 or abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) > len(b):
        a, b = b, a
    if a.casefold() == b.casefold():
        return True
    i = next((i for i, c in enumerate(a) if c != b[i]), len(a))
    if len(b) > len(a):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or a[i:i + 2][::-1] == b[i:i + 2] and a[i + 2:] == b[i + 2:]


DECLARATIONS = {
    '.py': rf'(?:^|;)\s*(?:(?:async )?def\s+{NAME}\s*\(|{NAME}\s*(?::[^=]*)?=(?!=))',
    '.cs': rf'\b(?:var|int|uint|string|bool|long|short|double|float|char|decimal|static|void)\s+{NAME}\b',
    '.gd': rf'^\s*(?:var|const|func)\s+{NAME}\b',
    '.lua': rf'^\s*(?:local\s+(?:function\s+)?|function\s+){NAME}\b',
}
JS = rf'\b(?:var|const|let|function|class)\s+{NAME}\b'
STRINGS = re.compile(r'''(["'`])(?:\\.|(?!\1)[^\\\n])*\1''')


def suggest(source, fault, extension):
    """One occurrence on the reported line, backed by one declaration in this file."""
    lines = source.splitlines(keepends=True)
    if not 1 <= fault.line <= len(lines):
        return None
    fault = fault.at_source(lines)
    at = fault.line - 1
    offset = sum(len(lines[i]) for i in range(at))
    line = lines[at].rstrip()
    if not line or len(line) > 500:
        return None
    comment = {'.py':'#', '.gd':'#', '.lua':'--'}.get(extension, '//')
    def code(row):
        return STRINGS.sub(lambda m: ' ' * len(m[0]), row).partition(comment)[0]
    here = code(line)
    if name := fault.missing():
        places = list(re.finditer(rf'(?<![\w.$]){re.escape(name)}\b', here))
        if len(places) != 1 or private(name):
            return None
        match = re.compile(DECLARATIONS.get(extension, JS))
        choices = {n for i in range(at + 1) if len(lines[i]) <= 500 for m in match.finditer(code(lines[i])) for n in m.groups() if n}
        close = [n for n in choices if near(name, n)]
        if name not in choices and len(close) == 1 and not private(close[0]):
            return Change(offset + places[0].start(), name, close[0])
        return None
    token = fault.expected()
    if not token or token == 'end' or here.rstrip().endswith(token) and token not in CLOSE.values():
        return None
    if token == ':' and (extension not in ('.py', '.gd') or not re.match(r'\s*(?:async def|static func|def|class|if|elif|else|while|for|with|try|except|finally|func|match)\b', here)):
        return None
    if token == ';' and extension not in ('.cs', '.ts', '.tsx'):
        return None
    if token in ('then', 'do'):
        if extension != '.lua' or not re.match(r'\s*(?:if|elseif|while|for)\b', here):
            return None
        token = ' ' + token
    if token in CLOSE.values():
        stack = []
        for char in here:
            if char in CLOSE:
                stack.append(CLOSE[char])
            elif char in CLOSE.values() and (not stack or stack.pop() != char):
                return None
        if stack != [token]:
            return None
        if here.rstrip().endswith(';'):
            here = here.rstrip()[:-1]
    return Change(offset + len(line[:len(here)].rstrip()), '', token)
