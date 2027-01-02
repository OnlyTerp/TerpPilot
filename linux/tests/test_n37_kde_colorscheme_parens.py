import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.services import looks


def _run_kde_dark(monkeypatch, schemes, current, on):
    applied = []
    state = {"current": current}

    def fake_tool(*args, wait=5):
        if args == ("plasma-apply-colorscheme", "--list-schemes"):
            lines = ["You have the following color schemes on your system:"]
            for s in schemes:
                suffix = " (current color scheme)" if s == state["current"] else ""
                lines.append(f" * {s}{suffix}")
            return "\n".join(lines) + "\n"
        assert args[0] == "plasma-apply-colorscheme" and len(args) == 2
        applied.append(args[1])
        if args[1] in schemes:
            state["current"] = args[1]
        return ""

    monkeypatch.setattr(looks, "desk", lambda: "kde")
    monkeypatch.setattr(looks, "there", lambda *names: names[0])
    monkeypatch.setattr(looks, "tool", fake_tool)
    back = looks.dark(on, None)
    return back, applied, state


def test_kde_dark_ignores_parentheses_in_other_scheme_names(monkeypatch):
    schemes = ["Arc (Dark)", "BreezeDark", "BreezeLight"]
    back, applied, state = _run_kde_dark(monkeypatch, schemes, "BreezeLight", True)
    assert applied == ["BreezeDark"]
    assert state["current"] == "BreezeDark"
    assert back is not None
    back()
    assert applied == ["BreezeDark", "BreezeLight"]
    assert state["current"] == "BreezeLight"


def test_kde_dark_preserves_parentheses_in_current_scheme_name_for_undo(monkeypatch):
    schemes = ["BreezeDark", "BreezeLight", "Nordic (Light)"]
    back, applied, state = _run_kde_dark(monkeypatch, schemes, "Nordic (Light)", True)
    assert applied == ["BreezeDark"]
    assert state["current"] == "BreezeDark"
    assert back is not None
    back()
    assert applied == ["BreezeDark", "Nordic (Light)"]
    assert state["current"] == "Nordic (Light)"


def test_kde_dark_returns_no_broken_undo_when_current_scheme_unmarked(monkeypatch):
    schemes = ["BreezeDark", "BreezeLight"]
    back, applied, state = _run_kde_dark(monkeypatch, schemes, "", True)
    assert applied == ["BreezeDark"]
    assert state["current"] == "BreezeDark"
    assert back is None
