"""A real effect barrier around a test's recording pilot collaborators."""
from pilot import TerpPilot


def recording(**values):
    p = TerpPilot(None, None, lambda *a: False)
    for name, value in values.items():
        setattr(p, name, value)
    return p
