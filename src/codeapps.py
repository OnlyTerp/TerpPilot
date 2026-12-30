"""Editor capabilities by executable. A title, a web page or a Monaco box alone proves nothing."""
import re
from typing import NamedTuple


class Editor(NamedTuple):
    name: str
    kind: str
    spoken: str


CODE = Editor('VS Code', 'monaco', r'vs ?code|visual studio code')
INSIDERS = Editor('VS Code Insiders', 'monaco', r'(?:vs ?code|visual studio code)(?: -)? insiders')
CODIUM = Editor('VSCodium', 'monaco', r'vs ?codium')
WINDSURF = Editor('Windsurf', 'monaco', r'wind ?surf')
ANTIGRAVITY = Editor('Antigravity IDE', 'monaco', r'(?:google )?anti ?gravity(?: ide)?')
NOTEPAD = Editor('Notepad++', 'scintilla', r'notepad(?:\+\+| plus plus)')
APPS = {
    'code.exe': CODE, 'code - insiders.exe': INSIDERS, 'code-insiders.exe': INSIDERS,
    'codium.exe': CODIUM, 'vscodium.exe': CODIUM, 'cursor.exe': Editor('Cursor', 'monaco', 'cursor'),
    'windsurf.exe': WINDSURF, 'windsurf - next.exe': WINDSURF,
    'antigravity ide.exe': ANTIGRAVITY,
    'notepad++.exe': NOTEPAD, 'devenv.exe': Editor('Visual Studio', 'wpf', r'visual studio(?: community)?'),
    'zed.exe': Editor('Zed', 'zed', 'zed'),
    **{exe + bits + '.exe': Editor(name, 'java', spoken) for exe, name, spoken in (
        ('rider', 'Rider', 'rider'), ('pycharm', 'PyCharm', r'py ?charm(?: community)?'),
        ('idea', 'IntelliJ', r'intelli ?j(?: idea)?(?: community)?')) for bits in ('', '64')},
}
MONACO = frozenset(app for app, editor in APPS.items() if editor.kind == 'monaco')
FAMILY = tuple(dict.fromkeys((INSIDERS, *(e for e in APPS.values() if e.kind == 'monaco'))))
FAMILY_NAME = '|'.join(editor.spoken for editor in FAMILY)
MENTION = re.compile(r'\b(?:' + FAMILY_NAME + r')\b', re.I)


def destination(goal):
    names = MENTION.findall(goal)
    if len(names) == 1:
        return next(editor for editor in FAMILY if re.fullmatch(editor.spoken, names[0], re.I))


# Project discovery also knows editors without a live-file adapter.
PROJECT = re.compile(r'(?i)^(?:' + '|'.join(re.escape(app[:-4]) for app in APPS) +
                     r'|kiro|trae|sublime_text|webstorm64|clion64|goland64|rustrover64)(?:\.exe)?$')
NAMED = re.compile(r'["“][^"”]*["”]|\b(?:in|inside) (?:the )?(' +
                   '|'.join(dict.fromkeys(e.spoken for e in (INSIDERS, *APPS.values()))) + r')(?=$|[\s,.!?])', re.I)


def local(app, goal):
    """Only remove the name of the editor actually in front. Never redirect to a namesake."""
    goal = re.sub(r'^(?:hey )?(?:' + APPS[app].spoken + r')[:,]\s+', '', goal, flags=re.I)
    target = None
    for m in NAMED.finditer(goal):
        if m[1]:
            if target or not re.fullmatch(APPS[app].spoken, m[1], re.I):
                return ''
            target = m
    if not target:
        return goal
    left, right = goal[:target.start()].rstrip(' ,'), goal[target.end():].lstrip(' ,')
    return left + ('' if not left or not right or right[0] in '.!?' else ' ') + right


def workbench(app, url):
    return app.casefold() in MONACO and (url or '').startswith('vscode-file://vscode-app/')
