import io
import queue
from types import SimpleNamespace

from terp.brains import program


def read(monkeypatch, wire):
    monkeypatch.setattr(program, "LONGEST", 16)
    child = program.Program.__new__(program.Program)
    child.p = SimpleNamespace(stdout=io.BytesIO(wire))
    child.lines = queue.SimpleQueue()
    child.err = bytearray()
    child._read()
    return list(iter(lambda: child.next(0), None))


def test_long_diagnostic_tail_is_not_an_independent_message(monkeypatch):
    wire = b"warning:".ljust(16) + b'{"count":1}\n{"count":2}\n'
    assert read(monkeypatch, wire) == [{"count": 2}]


def test_line_at_the_limit_and_final_unterminated_record(monkeypatch):
    wire = b'{"count":1}'.ljust(16) + b'\n{"count":2}'
    assert read(monkeypatch, wire) == [{"count": 1}, {"count": 2}]
