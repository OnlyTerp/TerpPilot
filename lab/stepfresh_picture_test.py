"""The real painted-target preparation must not replace a pending target with a newly named one. No desktop."""
import testpc          # also when run as a file
import ast
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "src/sight.py"
tree = ast.parse(source.read_text(encoding="utf-8"))
cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "Sight")
method = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == "ready")
space = dict(time=types.SimpleNamespace(sleep=lambda _: None, perf_counter=lambda: 0))
exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), space)

class Pixels:
    shape = (20, 20, 3)
    def mean(self): return 1.
    def any(self): return True
    def __or__(self, other): return self
    def __and__(self, other): return self
    def __invert__(self): return self

space["differ"] = lambda *args: Pixels()
for changed in ("Delete", "Send", "Open another invoice", "", "Install"):
    old = dict(id=1, role="Button", label="Open", box=(1, 1, 10, 10), read=1)
    new = dict(old, label=changed)
    sight = types.SimpleNamespace(read=Pixels(), reads=1, image=None, shot=lambda _: Pixels(),
                                  part=lambda *a: Pixels(), about=lambda _: [], spread=lambda x: x)
    window = types.SimpleNamespace(look=lambda: None, painted={1: new})
    refused = False
    try:
        space["ready"](sight, window, old)
    except ValueError:
        refused = True
    assert refused, f"pending Open was replaced by {changed!r} and remained pressable"
print("PASS 5 renamed painted targets refused by Sight.ready")
