import threading
from types import SimpleNamespace

from terp.voice import tongue


def test_prepared_question_keeps_its_full_path(monkeypatch):
    spoken = []
    done = threading.Event()

    def sound(text, speed):
        spoken.append(text)
        return bytes(32), 16000

    engine = SimpleNamespace(routed=True, sound=sound)
    monkeypatch.setattr(tongue, "pick", lambda *_: engine)
    t = tongue.Tongue(done=done.set)
    monkeypatch.setattr(t.speaker, "play", lambda raw, *_: len(raw))
    monkeypatch.setattr(t.speaker, "drain", lambda *_: None)
    try:
        with t.lock:  # queue both before the first can finish
            t.say("One more thing.")
            t.say("Replace /archive/reports/final.txt?", whole=True)
        assert done.wait(3)
        assert "archive" in spoken[-1]
        assert spoken[-1] == tongue.aloud.spoken("Replace /archive/reports/final.txt?", whole=True)
    finally:
        t.close()
        t.thread.join(3)
