"""Trace one Output diagnostic in the named Script. Never infer a missing player, recipient or grant."""
import re
from dataclasses import dataclass


SERVICES = set("""Players Workspace Lighting ReplicatedStorage ServerStorage ServerScriptService StarterGui StarterPack StarterPlayer Teams SoundService TextChatService RunService TweenService
UserInputService ContextActionService CollectionService Debris PathfindingService ProximityPromptService GuiService""".split())
SERVER_ONLY, CLIENT_ONLY = {"ServerStorage", "ServerScriptService", "OnServerEvent", "OnServerInvoke", "FireClient", "FireAllClients", "InvokeClient"}, {"UserInputService", "ContextActionService", "LocalPlayer", "OnClientEvent", "OnClientInvoke", "FireServer", "InvokeServer", "RenderStepped", "PreRender", "BindToRenderStep", "CurrentCamera"}
TOKEN = re.compile(r"""--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|0[xX][\da-fA-F_]+|\d[\d_]*(?:\.\d*)?(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|\.\.\.|\.\.=?|[=~<>+\-*/%^]=|::|->|//=?|.|\n""", re.S)


def tokens(code):
    """(text, line) of everything that is no comment and no space."""
    line, out = 1, []
    for m in TOKEN.finditer(code):
        t = m[0]
        if not t.isspace() and not t.startswith("--"):
            out.append((t, line))
        line += t.count("\n")
    return out


NAME = r'[A-Za-z_]\w*'
LOCAL = re.compile(rf'local\s+({NAME})\s*=\s*(.+)')
CHILD = re.compile(rf'''workspace:FindFirstChild\(\s*(["'])({NAME})\1\s*\)''')
SERVICE = re.compile(rf'''game:GetService\(\s*(["'])({NAME})\1\s*\)''')
CONNECT = re.compile(rf'({NAME}(?:\.{NAME})+):Connect\(\s*({NAME})\s*\)')
# Only retired spellings with the same receiver, arguments and result. In particular,
# no guessing about pivots, raycasts, purchases, permission checks or persistence.
ALIASES = {'children': 'GetChildren', 'getChildren': 'GetChildren', 'findFirstChild': 'FindFirstChild',
           'players': 'GetPlayers', 'getPlayers': 'GetPlayers', 'isDescendantOf': 'IsDescendantOf'}


@dataclass(frozen=True)
class Finding:
    line: int
    reason: str
    after: str = ''                  # a diagnosis without a safe change ends the request
    child: str = ''                  # rechecked at the actual edit


def slip(a, b):
    """Case or a single insertion, deletion, substitution or transposition."""
    a, b = a.casefold(), b.casefold()
    if a == b:
        return True
    if min(len(a), len(b)) < 3 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) < len(b):
        a, b = b, a
    i = next((i for i, c in enumerate(b) if c != a[i]), len(b))
    if len(a) != len(b):
        return a[i+1:] == b[i:]
    return a[i+1:] == b[i+1:] or a[i:i+2] == b[i:i+2][::-1] and a[i+2:] == b[i+2:]


def nearest(word, names):
    hits = [name for name in names if slip(word, name)]
    exact = [name for name in hits if name.casefold() == word.casefold()]
    return exact or hits


def defined(lines, stop, name):
    """A simple, unshadowed local. Do not follow assignments through branches or functions."""
    for n in range(stop - 1, 0, -1):
        row = lines[n-1].strip()
        if re.search(r'\b(?:if|then|else|do|repeat|until|end|function)\b', row):
            break
        if (m := LOCAL.fullmatch(row)) and m[1] == name:
            return n, m[2]
        if re.search(rf'\b{re.escape(name)}\s*=(?!=)', row):
            break
    return 0, ''


def excerpt(lines, line, callers):
    """Keep the failing expression, nearby definitions and same-script callers inside the 13-line review."""
    selected = {n: None for n in (line, line - 1, *callers[:2]) if 1 <= n <= len(lines)}
    for n in tuple(selected):
        for name in re.findall(NAME, lines[n-1])[:12]:
            origin, _ = defined(lines, n, name)
            if origin:
                selected[origin] = None
            if len(selected) >= 10:
                break
    for distance in range(1, 7):
        for n in (line - distance, line + distance):
            if 1 <= n <= len(lines) and len(selected) < 13:
                selected[n] = None
    return {n: lines[n-1].strip() for n in sorted(selected)}


def direction(message, client=False):
    for word in re.findall(NAME, message):
        if word in (SERVER_ONLY if client else CLIENT_ONLY):
            side = 'server' if client else 'client'
            return f'{word} belongs on the {side}. Check the caller and receiver; I won’t change who can send or receive this.'
    return ''


def inspect(lines, line, message, children):
    if not 1 <= line <= len(lines):
        return
    row = lines[line-1].strip()
    seq = tokens(''.join(lines))
    words = [t for t, n in seq if n == line]
    if not words:                       # no spelling correction in a comment or long string
        return Finding(line, 'The reported line is not active code. Reproduce the error in Play.')
    active = {n for t, n in seq if t == 'local'}
    if why := direction(' '.join(words)):
        return Finding(line, why)
    connects = {n for t, n in seq if t == 'Connect'}
    for n in sorted(connects):
        if n-1 not in connects:
            continue
        text = lines[n-1].strip()
        if text == lines[n-2].strip() and (m := CONNECT.fullmatch(text)) and (n == line or n-1 == line or any(
                re.fullmatch(rf'(?:local )?function {m[2]}\(.*\)', s.strip()) for s in lines[:line])):
            return Finding(n, f'{m[1]} connects {m[2]} twice on lines {n-1} and {n}. Check whether both are intended.')

    if re.search(r'(?i)(?:not a valid service|invalid service|unknown service)', message):
        services = list(SERVICE.finditer(row))
        if len(services) == 1 and services[0][2] in message:
            m = services[0]
            hits = nearest(m[2], SERVICES)
            if len(hits) == 1 and hits[0] != m[2]:
                return Finding(line, f'The service is called {hits[0]}.', row[:m.start(2)] + hits[0] + row[m.end(2):])
            return Finding(line, 'I cannot identify one matching service.')
    member = re.search(rf'({NAME}) is not a valid member of (\w+)', message)
    if member:
        wrong, kind = member.groups()
        if (wrong in ALIASES and row.count(':' + wrong + '(') == 1 and wrong in words
                and (wrong not in ('players', 'getPlayers') or kind == 'Players')):
            return Finding(line, f'This API spelling is unavailable. Use {ALIASES[wrong]}.',
                           row.replace(':' + wrong + '(', ':' + ALIASES[wrong] + '('))
        if kind == 'Workspace' and len(re.findall(rf'\bworkspace\.{wrong}\b', row)) == 1:
            return child(line, row, wrong, children)
        if wrong in ('FindPartOnRay', 'FindPartsInRegion3', 'SetPrimaryPartCFrame', 'GetPrimaryPartCFrame', 'LoadLibrary'):
            return Finding(line, f'{wrong} is a legacy API. Its replacement needs a manual check of arguments and behavior.')

    field = re.search(rf'''index nil with ["']({NAME})["']''', message)
    if not field:
        return
    receivers = re.findall(rf'(?<![.\w:])({NAME})\s*[.:]\s*{field[1]}\b', row)
    if len(receivers) != 1 or receivers[0] not in words:
        return
    name = receivers[0]
    origin, value = defined(lines, line, name)
    if not origin:
        # Only the receiver, never a property, literal or arbitrary call target.
        candidates = [m[1] for n in active if n < line and (m := LOCAL.fullmatch(lines[n-1].strip())) and slip(m[1], name)]
        if name.casefold() == 'workspace':
            candidates.append('workspace')
        if len(candidates) == 1 and candidates[0] != name and (candidates[0] == 'workspace' or defined(lines, line, candidates[0])[0]):
            if len(re.findall(rf'\b{name}\b', row)) == 1:
                return Finding(line, f'{name} is missing. The matching name is {candidates[0]}.', re.sub(rf'\b{name}\b', candidates[0], row))
        if candidates:
            return Finding(line, f'{name} is missing. The matching local name is ambiguous or out of scope.')
        return
    while re.fullmatch(NAME, value):
        earlier, expression = defined(lines, origin, value)
        if not earlier:
            break
        origin, value = earlier, expression
    if origin not in active:
        return Finding(line, 'I could not establish an active definition for this value.')
    if why := direction(' '.join(t for t, n in seq if n == origin)):
        return Finding(origin, why)
    if m := CHILD.fullmatch(value):
        return child(origin, lines[origin-1].strip(), m[2], children, name)


def child(line, row, wrong, children, receiver=''):
    reason = f'{receiver} is missing because ' if receiver else ''
    if children is None:
        return Finding(line, 'I could not check all the children of Workspace.')
    if wrong in children:
        if receiver and children.count(wrong) == 1:
            # Never turn a nil into an indefinite hang. The caller still fails visibly on timeout.
            return Finding(line, reason + f'{wrong} was absent at lookup but exists in Edit. Try waiting up to five seconds.',
                           CHILD.sub(r'workspace:WaitForChild(\1\2\1, 5)', row), wrong)
        return Finding(line, 'The Workspace lookup is ambiguous or has changed since Play.')
    hits = nearest(wrong, children)
    if len(hits) != 1 or not re.fullmatch(NAME, hits[0]):
        return Finding(line, reason + f'{wrong} is absent from Workspace. Its replacement is ambiguous or missing.')
    after = CHILD.sub(rf'workspace:FindFirstChild(\g<1>{hits[0]}\g<1>)', row) if receiver else re.sub(rf'\bworkspace\.{wrong}\b', 'workspace.' + hits[0], row)
    return Finding(line, reason + f'Workspace has {hits[0]}, not {wrong}.', after, hits[0])
