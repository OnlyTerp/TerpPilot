"""Replay test-brain against the build's edit planner. All buffers and controls live here."""
from contextlib import nullcontext
from hashlib import sha256
from types import SimpleNamespace as Box
from unittest.mock import patch


BUFFERS = {
    'deskwork': ('game.py', '# Background worker\nworker_count = 4\ntimeout = 30\n\ndef damage(health, amount):\n    return health - amount\n\ndef calculate_discount(price, rate):\n    return price * rate\n'),
    'roblox': ('Pickup.lua', 'local coinValue = 10\nreturn coinValue\n'),
    'engine': ('Player.gd', 'extends Node2D\nvar speed = 250\n'),
}


class Missing(Exception):
    pass


def replay(route, goal, answers, missing):
    owner, step = route
    if not (owner == 'deskwork' and step == 'edit' or owner in ('roblox', 'engine') and step.get('act') == 'edit'):
        return ''
    import pc, pilot
    file, text = BUFFERS[owner]
    doc = dict(file=file, text=text, line=1, selection='', document=1)

    def ask(prompt, before=None, **kw):
        if before:
            before()
        key = sha256(prompt.encode()).hexdigest()
        if key not in answers:
            missing[key] = prompt
            raise Missing
        return dict(final=answers[key])

    def script(action, **fields):
        if action == 'buffer':
            return doc.copy()
        if action != 'patch' or fields['before'] != doc:
            raise AssertionError(action)
        doc['text'] = doc['text'].replace(fields['old'], fields['new'], 1)

    host = Box(goal=goal, brain=lambda *a, **kw: Box(ask=ask), forget=lambda *a, **kw: None,
               approve=lambda *a, **kw: True, private=lambda: None)
    try:
        if owner == 'deskwork':
            result = vscode(host, doc)
            status = result[0] if result else 'handback'
        else:
            import codepatch
            said = codepatch.edit_script(host, lambda: None, script)
            status = 'ask' if str(said).endswith('?') else 'done'
    except Missing:
        return 'unverified'
    except (pc.Trouble, pilot.Stop) as e:
        status = 'handback' if isinstance(e, pilot.Unsure) or pilot.unmatched(e, step) else 'fail'
    if doc['text'] != text:
        return 'changed'
    if status == 'handback':
        return 'handed back untouched'
    if status == 'ask':
        return 'asked'
    return 'refused' if status != 'done' else 'false done'


def vscode(host, doc):
    """Use Editor.change including its readback, but never enter the platform clipboard or key driver."""
    import codewindow
    text = doc['text']
    selected = ''
    clip = Box(ours=lambda: True, text=lambda: clip.value, put=lambda value: setattr(clip, 'value', value))

    def find(old, *args):
        def select():
            nonlocal selected
            selected = old
        return Box(GetText=lambda n: old, Select=select) if old in text else None

    def key(name, ready=None):
        nonlocal selected
        if name == 'left':
            selected = ''
            return
        if name == 'ctrl+a':
            find(doc['text']).Select()
            return
        if name not in ('ctrl+v', 'backspace'):
            raise AssertionError(name)
        ready()
        doc['text'] = doc['text'].replace(selected, clip.value if name == 'ctrl+v' else '', 1)

    def navigate(whole, start, end):
        nonlocal selected
        selected = whole[start:end]
        return lambda: selected == whole[start:end]

    pattern = Box(DocumentRange=Box(GetText=lambda n: doc['text'], FindText=find),
                  GetSelection=lambda: Box(Length=1, GetElement=lambda i: Box(GetText=lambda n: selected)))
    el = Box(GetCurrentPattern=lambda _: Box(QueryInterface=lambda _: pattern))
    row = dict(el=el, label=doc['file'] + ', editor', id=1, role='Edit', value=text)
    editor = object.__new__(codewindow.Editor)
    editor.window = Box(app='code.exe', title=doc['file'] + ' - Garden - Visual Studio Code', rows={1: row}, body=[row],
                        cursor=lambda: row, url='vscode-file://vscode-app/workbench.html', monaco=lambda r: True,
                        marked=lambda r: ('', text), holds_cursor=lambda r: r is row)
    editor.me = Box(host=host, goal=host.goal, check=lambda: None, past=Box(job=1), more_to_come=lambda _: False, risk=lambda *a: None)

    def write_buffer(before, after, *, restore=False):
        """How it gets into the editor is what codesafe_test.py is for."""
        if before != doc['text']:
            raise AssertionError('planned for another text')
        doc['text'], editor.more = after, ''
        return True
    if hasattr(codewindow.Editor, 'write_buffer'):
        editor.write_buffer, editor.read_buffer = write_buffer, lambda: doc['text']
    editor.path, editor.guard, editor.key = doc['file'], lambda: None, key
    editor.buffer, editor.selection = lambda: doc['text'], lambda: selected
    editor.navigate, editor.show = navigate, lambda line: None
    editor.synchronized_buffer, editor.await_selection = lambda pattern: doc['text'], lambda ready: None
    with patch.object(codewindow.borrow, 'Clip', lambda w: nullcontext(clip)):
        if hasattr(codewindow, 'openfile'):
            reader = codewindow.openfile
            file = reader.fill(reader.File(editor.path, editor.path, text, row), text, False)
            file.line = doc['line']
            with patch.object(reader, 'of', return_value=file):
                return editor.change()
        return editor.change()
