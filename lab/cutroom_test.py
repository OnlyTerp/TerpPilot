"""Local video projects: an uncertain or stale cut must not become an export."""
from here import ROOT
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys

sys.path.insert(0, ROOT)
import media
import pc


def refused(action, why):
    try:
        action()
    except pc.Trouble as error:
        assert why in str(error), error
    else:
        raise AssertionError('Should have refused: ' + why)


with TemporaryDirectory() as home:
    app = media.Media(SimpleNamespace(data=home, said=''), home)
    refused(lambda: app.serve(dict(act='resume')), 'stopped')
    refused(lambda: app.serve(dict(act='project', publish=True)), 'option')
    refused(lambda: app.serve(dict(act='project', swap=[1, 3])), 'previous')
    refused(lambda: app.serve(dict(act='project', logo='../elsewhere.png')), 'logo')
    refused(lambda: app.serve(dict(act='upload')), 'project')
    app.host.said = 'make highlights without the password passage'
    for act in ('clips', 'edit', 'project', 'frame'):
        refused(lambda: app.serve(dict(act=act)), 'password')
    app.host.said = 'Give me upright highlights and a Shotcut project'
    refused(lambda: app.serve(dict(act='clips', count=3, vertical=True)), 'local')
    app.host.said = ''
    import cutroom
    src = Path(home, 'demo.mp4')
    src.write_bytes(b'old')
    state = cutroom.Project(src, {})
    src.write_bytes(b'changed')
    refused(state.unchanged, 'changed')
    # The first take is a retake; a changed number is not. Silence separates sentences.
    phrases = ['Set this to five minutes', 'Set this to five minutes', 'Set this to six minutes',
               'The password is red', 'This is the last step']
    takes = [cutroom.Take(n * 120, n * 120 + 90, [(n * 4, n * 4 + 3, text)], -19) for n, text in enumerate(phrases)]
    edit = cutroom.select(takes, 600, dict(pauses=True, repeats=True, private=True))
    assert [part.start for part in edit] == [120, 240, 480]
    assert 'red' not in str(cutroom.draft(edit))
    assert [part.start for part in cutroom.swap(edit, [2, 3])] == [120, 480, 240]
    assert edit[1].start == 240
    refused(lambda: cutroom.select(takes[:3], 600, dict(private=True)), 'password')
    interrupted = [*takes[:2], cutroom.Take(240, 330, [(8, 11, 'The password is')], -19), takes[-1]]
    refused(lambda: cutroom.select(interrupted, 600, dict(private=True)), 'pause')
    refused(lambda: cutroom.select(takes[1:], 600, dict(repeats=True)), 'repeated')
    refused(lambda: cutroom.swap(edit, [0, 1]), 'numbers')
    refused(lambda: cutroom.swap(edit, [2, 2]), 'numbers')
    refused(lambda: cutroom.select(takes[:2], 600, dict(shorts=2)), 'distinct')
    notes = cutroom.draft(edit)
    assert '0:00' in notes and '0:03' in notes and '0:06' in notes
    # Once the previous job is complete a revision must inherit its dimensions,
    # not try a new analysis of the first export or silently fall back to the source.
    previous = cutroom.Project(src, {})
    previous.job = SimpleNamespace(state='done')
    previous.parts, previous.outputs, previous.size, previous.removed = edit, [src], (640, 360), 330
    follow = cutroom.Project(src, dict(swap=[2, 3]))
    follow.revision = previous, [2, 3]
    received = []

    class Interrupted(Exception):
        pass

    def interrupted_export(job, folder, parts, name):
        received.append((follow.size, [p.start for p in parts]))
        raise Interrupted

    follow.export = interrupted_export
    try:
        follow.run(None)
    except Interrupted:
        pass
    finally:
        if follow.room:
            follow.room.cleanup()
    assert received == [((640, 360), [120, 480, 240])]
    print('ok: missing or stale sources, export-only boundary, redaction, retakes, distinct highlights, revised chapters')
