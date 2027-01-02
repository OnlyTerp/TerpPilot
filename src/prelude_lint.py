"""Deterministic pre-Start linter for generated `prelude.py` plans. Standard library only, never runs the plan.

`lint(code)` returns the code with provable API misuse fixed, or `code` itself when nothing is provable.

A small whole-program, flow-insensitive type inference follows values through variables, containers and local
helper functions. Anything it does not model becomes UNKNOWN, and an UNKNOWN value is never rewritten.

Rules
  canvas-click    `api.click(t['x'], t['y'])` with a canvas-pixel `t` -> `api.click_canvas(..., meta=meta)`
                  (also `mouse_move` -> `hover_canvas` and `drag` -> `drag_canvas`)
  mixed-point     one variable holds either a page point (DOM button) or a canvas point: the canvas point is
                  converted to page space where it is made
  centre-as-edge  `t['x']` is a thing's CENTRE. `t['x'] + t['w'] / 2` next to `t['y'] + t['h'] / 2` -> `t['x']`, `t['y']`,
                  and a literal `[x, y, x + w, y + h]` box gets its real corners
"""

from __future__ import annotations

import ast
import inspect
from typing import Any

# Atoms: one possible value of an expression. A value is a set of atoms; an empty set means "nothing known yet".
UNKNOWN = ("?",)
NONE = ("none",)
ZERO = ("zero",)  # the literal 0, neutral in an offset
NUM = ("num",)  # a number with no known relation to the picture
SPAN = ("span",)  # a width, height, velocity or step measured on a thing
CX, CY = ("canvas", "x"), ("canvas", "y")
PX, PY = ("page", "x"), ("page", "y")
THING = ("thing",)  # api.things: x == cx, y == cy, canvas pixels
SPOT = ("spot",)  # api.spot / cv.*_blobs: cx, cy, no x / y
SEEN = ("seen",)  # cfg['seen'][name]: x, y are the centre, no cx / cy
ELEMENT = ("element",)  # DOM element, page coordinates
DOM, CFG, SEEN_MAP = ("dom",), ("cfg",), ("seen_map",)
IMAGE, META, MASK = ("image",), ("meta",), ("mask",)  # of a full canvas frame, never of a crop
# ("list", site), ("tuple", site), ("dict", site), ("func", site): contents live in side tables, by creation site.

INERT = {NONE, NUM, ZERO, SPAN}  # cannot be subscripted, so they never reach a coordinate read
CONTAINERS = ("list", "tuple", "dict")
CANVAS_CALL = {"click": ("click_canvas", 2), "mouse_move": ("hover_canvas", 2), "drag": ("drag_canvas", 4)}
PURE = {"len", "str", "repr", "print", "sum", "any", "all", "isinstance", "bool", "range", "hash", "id", "format", "ord", "chr"}
FUNCS = (ast.FunctionDef, ast.Lambda)
COMPS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)
MAX_PASSES = 40


class _GiveUp(Exception):
    """The plan uses something the inference does not model safely."""


def _const(node: ast.AST | None) -> Any:
    return node.value if isinstance(node, ast.Constant) else None


def _api_name(call: ast.AST) -> str | None:
    """`things` for `api.things(...)`, `cv.blobs` for `api.cv.blobs(...)`."""
    if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
        return None
    base = call.func.value
    if isinstance(base, ast.Name) and base.id == "api":
        return call.func.attr
    if isinstance(base, ast.Attribute) and base.attr == "cv" and isinstance(base.value, ast.Name) and base.value.id == "api":
        return f"cv.{call.func.attr}"
    return None


class _Program:
    def __init__(self, tree: ast.Module) -> None:
        self.tree = tree
        self.parent: dict[ast.AST, ast.AST] = {}
        self.scope_of: dict[ast.AST, ast.AST] = {}
        self.bound: dict[ast.AST, set[str]] = {tree: set()}
        self.outer: dict[ast.AST, ast.AST | None] = {tree: None}
        self.vars: dict[tuple[ast.AST, str], set] = {}
        self.fields: dict[tuple, dict[Any, set]] = {}  # container atom -> {key or index or '*': value}
        self.returns: dict[ast.AST, set] = {}
        self.functions: dict[int, ast.AST] = {}
        self.things_changed = False  # the plan writes its own x / y into things
        self.changed = False
        self._index(tree, tree)
        if "api" in self.bound[tree]:
            raise _GiveUp("api is rebound")
        called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                names = [a.arg for a in node.args.args]
                for i, name in enumerate(names):
                    if name != "api" and node.name not in called:  # an entry point, called by the engine
                        self._add(self.vars, (node, name), {CFG} if node.name == "solve" and i == 1 else {UNKNOWN})

    # ---- scopes -----------------------------------------------------------------------------------------------

    def _index(self, node: ast.AST, scope: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            self.parent[child] = node
            self.scope_of[child] = scope
            if isinstance(child, (ast.ClassDef, ast.AsyncFunctionDef, ast.Yield, ast.YieldFrom, ast.Await, ast.Match, ast.Global, ast.NamedExpr)):
                raise _GiveUp(type(child).__name__)
            if isinstance(child, FUNCS + COMPS):
                self.outer[child] = scope
                self.bound[child] = set()
                self.functions[id(child)] = child
                if isinstance(child, ast.FunctionDef):
                    self.bound[scope].add(child.name)
                self._index(child, child)
                if isinstance(child, COMPS):
                    # The first iterable is evaluated outside the comprehension.
                    for sub in ast.walk(child.generators[0].iter):
                        if self.scope_of.get(sub) is child:
                            self.scope_of[sub] = scope
                elif isinstance(child, FUNCS):
                    for sub in [*child.args.defaults, *(d for d in child.args.kw_defaults if d)]:
                        for n in ast.walk(sub):
                            if self.scope_of.get(n) is child:
                                self.scope_of[n] = scope
                continue
            if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
                if child.id == "api":
                    raise _GiveUp("api is rebound")
                self.bound[scope].add(child.id)
            elif isinstance(child, ast.arg):
                self.bound[scope].add(child.arg)
            elif isinstance(child, (ast.Import, ast.ImportFrom)):
                self.bound[scope] |= {(a.asname or a.name).split(".")[0] for a in child.names}
            elif isinstance(child, ast.ExceptHandler) and child.name:
                self.bound[scope].add(child.name)
            self._index(child, scope)
        if isinstance(node, ast.FunctionDef):
            for stmt in ast.walk(node):
                if isinstance(stmt, ast.Nonlocal) and self.scope_of[stmt] is node:
                    self.bound[node] -= set(stmt.names)

    def _where(self, name: str, scope: ast.AST) -> tuple[ast.AST, str] | None:
        at: ast.AST | None = scope
        while at is not None:
            if name in self.bound[at]:
                return at, name
            at = self.outer[at]
        return None

    # ---- tables that only ever grow -----------------------------------------------------------------------------

    def _add(self, table: dict, key: Any, value: set) -> None:
        have = table.setdefault(key, set())
        if not value <= have:
            have |= value
            self.changed = True

    def _put(self, box: tuple, key: Any, value: set) -> None:
        self._add(self.fields.setdefault(box, {}), key, value)

    def _make(self, kind: str, node: ast.AST, tag: str = "") -> tuple:
        box = (kind, id(node), tag)
        self.fields.setdefault(box, {})
        return box

    def _list(self, node: ast.AST, value: set, tag: str = "") -> set:
        box = self._make("list", node, tag)
        self._put(box, "*", value)
        return {box}

    def _tuple(self, node: ast.AST, *values: set, tag: str = "") -> set:
        box = self._make("tuple", node, tag)
        for i, value in enumerate(values):
            self._put(box, i, value)
        return {box}

    def _items(self, value: set) -> set:
        """What iterating over `value`, or indexing it with an unknown index, can give."""
        out: set = set()
        for atom in value:
            if atom[0] in ("list", "tuple"):
                for v in self.fields[atom].values():
                    out |= v
            elif atom not in INERT:
                out.add(UNKNOWN)
        return out

    def _leak(self, value: set, seen: set | None = None) -> None:
        """`value` went somewhere that may change it."""
        seen = set() if seen is None else seen
        for atom in list(value):
            if atom[0] == "func":
                fn = self.functions[atom[1]]
                for a in self._params(fn):
                    self._add(self.vars, (fn, a), {UNKNOWN})
            elif atom[0] in CONTAINERS and atom not in seen:
                seen.add(atom)
                for v in list(self.fields[atom].values()):
                    self._leak(v, seen)
                if atom[0] != "tuple":
                    self._put(atom, "*", {UNKNOWN})

    @staticmethod
    def _params(fn: Any) -> list[str]:
        a = fn.args
        extra = [x.arg for x in (a.vararg, a.kwarg) if x]
        return [x.arg for x in [*a.posonlyargs, *a.args, *a.kwonlyargs] if x.arg != "api"] + extra

    # ---- expressions ----------------------------------------------------------------------------------------------

    def value(self, node: ast.AST | None) -> set:
        if node is None:
            return {NONE}
        handler = getattr(self, f"_v_{type(node).__name__}", None)
        if handler is not None:
            return handler(node)
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                self._leak(self.value(child))
        return {UNKNOWN}

    def _v_Constant(self, node: ast.Constant) -> set:
        if node.value is None:
            return {NONE}
        return {ZERO} if type(node.value) in (int, float) and node.value == 0 else {NUM}

    def _v_JoinedStr(self, node: ast.JoinedStr) -> set:
        for part in node.values:
            if isinstance(part, ast.FormattedValue):
                self.value(part.value)
        return {NUM}

    def _v_Name(self, node: ast.Name) -> set:
        at = self._where(node.id, self.scope_of[node])
        return {UNKNOWN} if at is None else self.vars.get(at, set())

    def _v_Compare(self, node: ast.Compare) -> set:
        for part in [node.left, *node.comparators]:
            self.value(part)
        return {NUM}

    def _v_BoolOp(self, node: ast.BoolOp) -> set:
        return set().union(*[self.value(v) for v in node.values])

    def _v_IfExp(self, node: ast.IfExp) -> set:
        self.value(node.test)
        return self.value(node.body) | self.value(node.orelse)

    def _v_UnaryOp(self, node: ast.UnaryOp) -> set:
        v = self.value(node.operand)
        if isinstance(node.op, ast.Not):
            return {NUM}
        return {a if a in INERT or a == UNKNOWN else UNKNOWN for a in v}

    def _v_BinOp(self, node: ast.BinOp) -> set:
        left, right = self.value(node.left), self.value(node.right)
        return {self._arith(node.op, a, b, node) for a in left for b in right}

    def _arith(self, op: ast.operator, a: tuple, b: tuple, node: ast.AST) -> tuple:
        add, mul = isinstance(op, (ast.Add, ast.Sub)), isinstance(op, (ast.Mult, ast.Div, ast.FloorDiv))
        if isinstance(op, ast.Add) and a[0] == b[0] == "list":
            box = self._make("list", node, "+")
            for side in (a, b):
                self._put(box, "*", self._items({side}))
            return box
        if isinstance(op, ast.Mod) and a == NUM:  # text % values
            return NUM
        if a in (NUM, ZERO) and b in (NUM, ZERO):
            return ZERO if a == ZERO and mul else NUM
        if add:
            if b == ZERO:
                return a
            if a == ZERO and isinstance(op, ast.Add):
                return b
            if b == SPAN and a in (CX, CY, SPAN):
                return a
            if a == SPAN and b in (CX, CY) and isinstance(op, ast.Add):
                return b
            if isinstance(op, ast.Sub) and a == b and a in (CX, CY, PX, PY):
                return SPAN
        if mul and a == SPAN and b == NUM:
            return SPAN
        if mul and ZERO in (a, b) and (a in INERT and b in INERT):
            return ZERO
        if isinstance(op, ast.Mult) and a == NUM and b == SPAN:
            return SPAN
        return UNKNOWN

    def _v_Tuple(self, node: ast.Tuple) -> set:
        if any(isinstance(e, ast.Starred) for e in node.elts):
            return self._v_List(node)
        return self._tuple(node, *[self.value(e) for e in node.elts])

    def _v_List(self, node: Any) -> set:
        out: set = set()
        for e in node.elts:
            out |= self._items(self.value(e.value)) if isinstance(e, ast.Starred) else self.value(e)
        return self._list(node, out)

    _v_Set = _v_List

    def _v_Dict(self, node: ast.Dict) -> set:
        box = self._make("dict", node)
        for k, v in zip(node.keys, node.values):
            value = self.value(v)
            if k is None:
                self._leak(value)
                self._put(box, "*", {UNKNOWN})
            else:
                self.value(k)
                self._put(box, _const(k) if isinstance(k, ast.Constant) else "*", value)
        return {box}

    def _v_Lambda(self, node: ast.Lambda) -> set:
        self._add(self.returns, node, self.value(node.body))
        return {("func", id(node))}

    def _comp(self, node: Any, *parts: ast.AST) -> list[set]:
        for g in node.generators:
            self.assign(g.target, self._items(self.value(g.iter)))
            for test in g.ifs:
                self.value(test)
        return [self.value(p) for p in parts]

    def _v_ListComp(self, node: Any) -> set:
        return self._list(node, self._comp(node, node.elt)[0])

    _v_SetComp = _v_GeneratorExp = _v_ListComp

    def _v_DictComp(self, node: ast.DictComp) -> set:
        box = self._make("dict", node)
        self._put(box, "*", self._comp(node, node.key, node.value)[1])
        return {box}

    def _v_Attribute(self, node: ast.Attribute) -> set:
        if isinstance(node.value, ast.Name) and node.value.id == "api":
            return {NUM} if node.attr in ("elapsed_s", "remaining_s") else {SEEN_MAP} if node.attr == "seen" else {UNKNOWN}
        self._leak(self.value(node.value))
        return {UNKNOWN}

    def _v_Subscript(self, node: ast.Subscript) -> set:
        base = self.value(node.value)
        if isinstance(node.slice, ast.Slice):
            for part in (node.slice.lower, node.slice.upper, node.slice.step):
                self.value(part)
            lists = {a for a in base if a[0] == "list"}
            rest = {a for a in base if a[0] != "list" and a not in INERT}
            return lists | ({UNKNOWN} if rest else set())
        self.value(node.slice)
        return self._read(base, _const(node.slice) if isinstance(node.slice, ast.Constant) else "*", index=True)

    def _read(self, base: set, key: Any, *, index: bool) -> set:
        """`base[key]`; `key == '*'` stands for a key that is not a literal."""
        out: set = set()
        for atom in base:
            kind = atom[0]
            if atom in INERT:
                continue
            if kind == "dict" or (kind == "tuple" and index):
                table = self.fields[atom]
                if key == "*":
                    for v in table.values():
                        out |= v
                else:
                    out |= table.get(key, set()) | table.get("*", set())
            elif kind == "list" and index:
                out |= self._items({atom})
            elif atom in (THING, SPOT, SEEN):
                out.add(self._thing_field(atom, key))
            elif atom == ELEMENT:
                out.add({"x": PX, "y": PY, "w": SPAN, "h": SPAN}.get(key, UNKNOWN))
            elif atom == DOM:
                out |= self._list(self.tree, {ELEMENT}, "elements") if key == "elements" else {UNKNOWN}
            elif atom == CFG:
                out.add(SEEN_MAP if key == "seen" else UNKNOWN)
            elif atom == SEEN_MAP:
                out |= {SEEN, NONE}
            else:
                out.add(UNKNOWN)
        return out

    @staticmethod
    def _thing_field(atom: tuple, key: Any) -> tuple:
        if key in ("w", "h", "vx", "vy"):
            return SPAN
        if key in ("id", "area", "at_s"):
            return NUM
        centre = {"x": CX, "y": CY} if atom == SEEN else {"cx": CX, "cy": CY}
        if atom == THING:
            centre |= {"x": CX, "y": CY}
        return centre.get(key, UNKNOWN)

    # ---- calls ------------------------------------------------------------------------------------------------------

    def _v_Call(self, node: ast.Call) -> set:
        name = _api_name(node)
        if name is not None:
            return self._api_call(name, node)
        args = [self.value(a.value if isinstance(a, ast.Starred) else a) for a in node.args]
        kwargs = {k.arg: self.value(k.value) for k in node.keywords}
        f = node.func
        if isinstance(f, ast.Name):
            at = self._where(f.id, self.scope_of[node])
            if at is not None:
                return self._local_call(node, self.vars.get(at, set()), args, kwargs)
            return self._builtin(f.id, node, args, kwargs)
        if isinstance(f, ast.Attribute):
            base = f.value
            if isinstance(base, ast.Name) and self._where(base.id, self.scope_of[node]) is None:
                if base.id == "itertools" and f.attr in ("combinations", "permutations"):
                    return self._list(node, self._list(node, self._items(args[0]), "pick"))
                if base.id in ("np", "math", "re", "json", "statistics", "time", "random", "itertools"):
                    return {NUM} if base.id in ("math", "time", "random") and not any(a - INERT for a in args) else {UNKNOWN}
            return self._method(node, f.attr, self.value(base), args, kwargs)
        self._leak(self.value(f))
        return self._escape(args, kwargs)

    def _escape(self, args: list[set], kwargs: dict[Any, set]) -> set:
        for v in [*args, *kwargs.values()]:
            self._leak(v)
        return {UNKNOWN}

    def _local_call(self, node: ast.Call, target: set, args: list[set], kwargs: dict[Any, set]) -> set:
        out: set = set()
        for atom in target:
            if atom[0] != "func":
                out |= self._escape(args, kwargs) if atom not in INERT else set()
                continue
            fn = self.functions[atom[1]]
            a = fn.args
            names = [x.arg for x in [*a.posonlyargs, *a.args]]
            if a.vararg or a.kwarg or None in kwargs or any(isinstance(x, ast.Starred) for x in node.args) or len(args) > len(names):
                self._escape(args, kwargs)
                self._leak({atom})
            else:
                for n, v in [*zip(names, args), *kwargs.items()]:
                    if n != "api":
                        self._add(self.vars, (fn, n), v)
            out |= self.returns.get(fn, set())
        return out

    def _builtin(self, name: str, node: ast.Call, args: list[set], kwargs: dict[Any, set]) -> set:
        if name in PURE:
            return {NUM}
        if name in ("float", "int", "round", "abs") and args:
            return {a for a in args[0] if a in INERT or (a[0] in ("canvas", "page") and name != "abs") or a == UNKNOWN} or {UNKNOWN}
        key = kwargs.get("key", set())
        if name in ("min", "max") and len(args) == 1:
            self._call_key(key, self._items(args[0]))
            return self._items(args[0]) | kwargs.get("default", set())
        if name in ("min", "max"):
            self._call_key(key, set().union(*args))
            if all(a <= {NUM, ZERO} for a in args):
                return {NUM}
            return {UNKNOWN if a[0] in ("canvas", "page", "span") else a for a in set().union(*args)}
        if name in ("sorted", "list", "tuple", "set", "reversed", "frozenset") and args:
            self._call_key(key, self._items(args[0]))
            return self._list(node, self._items(args[0]))
        if name in ("list", "set", "dict") and not args and not kwargs:
            return self._list(node, set()) if name != "dict" else {self._make("dict", node)}
        if name == "next" and args:
            return self._items(args[0]) | (args[1] if len(args) > 1 else set())
        if name == "enumerate" and args:
            return self._list(node, self._tuple(node, {NUM}, self._items(args[0])))
        if name == "zip":
            return self._list(node, self._tuple(node, *[self._items(a) for a in args]))
        return self._escape(args, kwargs)

    def _call_key(self, key: set, item: set) -> None:
        for atom in key:
            if atom[0] == "func":
                params = self._params(self.functions[atom[1]])
                if params:
                    self._add(self.vars, (self.functions[atom[1]], params[0]), item)

    def _method(self, node: ast.Call, attr: str, base: set, args: list[set], kwargs: dict[Any, set]) -> set:
        out: set = set()
        for atom in base:
            kind = atom[0]
            if atom == NONE:
                continue  # None has no such method, so no value comes back
            if atom in INERT:
                out.add(UNKNOWN if attr in ("split", "groups", "most_common") else NUM)
            elif attr == "get" and args and kind not in ("list", "tuple") and atom != UNKNOWN:
                out |= self._read({atom}, _const(node.args[0]) if isinstance(node.args[0], ast.Constant) else "*", index=False)
                if atom not in (THING, SPOT, SEEN, ELEMENT) or len(args) > 1:
                    out |= args[1] if len(args) > 1 else {NONE}
            elif kind in ("list", "dict") and attr in ("sort", "clear", "index", "count", "remove", "reverse", "keys"):
                for a in kwargs.values():
                    self._call_key(a, self._items({atom}))
                out.add(NUM if attr != "keys" else UNKNOWN)
            elif kind == "list" and attr in ("append", "appendleft", "add") and args:
                self._put(atom, "*", args[0])
            elif kind == "list" and attr == "insert" and len(args) == 2:
                self._put(atom, "*", args[1])
            elif kind == "list" and attr == "extend" and args:
                self._put(atom, "*", self._items(args[0]))
            elif kind == "list" and attr in ("pop", "popleft"):
                out |= self._items({atom})
            elif kind == "list" and attr == "copy":
                out |= {atom}
            elif kind == "dict" and attr == "pop" and args:
                out |= self._read({atom}, "*", index=False) | (args[1] if len(args) > 1 else set())
            elif kind == "dict" and attr == "setdefault" and len(args) == 2:
                self._put(atom, "*", args[1])
                out |= self._read({atom}, "*", index=False)
            elif kind == "dict" and attr == "values":
                out |= self._list(node, self._read({atom}, "*", index=False))
            elif kind == "dict" and attr == "items":
                out |= self._list(node, self._tuple(node, {UNKNOWN}, self._read({atom}, "*", index=False)))
            else:
                if atom in (THING, SPOT, SEEN) and attr in ("update", "setdefault", "pop", "clear", "popitem"):
                    self.things_changed = True
                self._leak({atom})
                out |= self._escape(args, kwargs)
        return out

    def _api_call(self, name: str, node: ast.Call) -> set:
        args = [self.value(a.value if isinstance(a, ast.Starred) else a) for a in node.args]
        kw = {k.arg: self.value(k.value) for k in node.keywords}
        if any(isinstance(a, ast.Starred) for a in node.args) or None in kw:
            return {UNKNOWN}

        def arg(i: int, key: str) -> set:
            return args[i] if len(args) > i else kw.get(key, {NONE})

        def on_canvas(img: set, needed: tuple = IMAGE) -> bool:
            return bool(img) and img <= {needed, NONE}

        if name == "frame":
            whole = not args and all(k.arg == "lossless" or (k.arg == "canvas_direct" and _const(k.value) is True) for k in node.keywords)
            return self._tuple(node, {IMAGE}, {META}) if whole else self._tuple(node, {UNKNOWN}, {UNKNOWN})
        if name == "wait_change":
            return self._tuple(node, {IMAGE}, {META})
        if name == "things":
            img = arg(0, "img")
            return self._list(node, ({THING} if on_canvas(img) else {UNKNOWN}) if img else set())
        if name in ("which", "match", "each"):
            # They hand back one of the items they were given, whatever those are; only without a list do they look themselves.
            given, img = arg(1, "things"), kw.get("img", {NONE})
            item = self._items(given - {NONE})
            if NONE in given:
                item = item | ({THING} if on_canvas(img) else {UNKNOWN} if img else set())
            if name == "each":
                return self._list(node, self._tuple(node, item, {NUM}))
            return self._tuple(node, item | {NONE}, {NUM})
        if name == "glance":
            img = kw.get("img", {NONE})
            return {NONE} | (({THING} if on_canvas(img) else {UNKNOWN}) if img else set())
        if name == "spot":
            img = arg(0, "img")
            return self._list(node, ({SPOT} if on_canvas(img) and NONE not in img else {UNKNOWN}) if img else set())
        if name in ("cv.color_mask", "cv.hsv_mask", "cv.diff_mask"):
            img = arg(0, "img")
            return ({MASK} if on_canvas(img) and NONE not in img else {UNKNOWN}) if img else set()
        if name in ("cv.blobs", "cv.color_blobs", "cv.diff_blobs"):
            img = arg(0, "mask")
            return self._list(node, ({SPOT} if on_canvas(img, MASK if name == "cv.blobs" else IMAGE) and NONE not in img else {UNKNOWN}) if img else set())
        if name == "dom":
            return {DOM}
        if name == "find":
            return self._list(node, {ELEMENT})
        if name == "first":
            return {ELEMENT, NONE}
        if name == "canvas_box":
            return {ELEMENT, NONE}  # page coordinates
        for v in [*args, *kw.values()]:  # callbacks such as wait_until(fn)
            self._leak({a for a in v if a[0] == "func"})
        return {UNKNOWN}

    # ---- statements -------------------------------------------------------------------------------------------------------

    def assign(self, target: ast.AST, value: set) -> None:
        if isinstance(target, ast.Name):
            at = self._where(target.id, self.scope_of[target])
            if at is not None:
                self._add(self.vars, at, value)
        elif isinstance(target, (ast.Tuple, ast.List)):
            plain = not any(isinstance(e, ast.Starred) for e in target.elts)
            for i, e in enumerate(target.elts):
                if isinstance(e, ast.Starred):
                    self.assign(e.value, {UNKNOWN})
                    continue
                part: set = set()
                for atom in value:
                    if atom[0] == "tuple" and plain:
                        part |= self.fields[atom].get(i, set())
                    else:
                        part |= self._items({atom})
                self.assign(e, part)
        elif isinstance(target, ast.Subscript):
            base = self.value(target.value)
            key = _const(target.slice) if isinstance(target.slice, ast.Constant) else "*"
            for atom in base:
                if atom[0] == "dict":
                    self._put(atom, key, value)
                elif atom[0] == "list":
                    self._put(atom, "*", self._items(value) if isinstance(target.slice, ast.Slice) else value)
                elif atom in (THING, SPOT, SEEN):
                    self.things_changed |= key in ("x", "y", "cx", "cy", "w", "h", "*")
                elif atom not in INERT:
                    self._leak(value)
        else:
            self._leak(value)

    def run(self) -> None:
        for _ in range(MAX_PASSES):
            self.changed = False
            self._block(self.tree.body, self.tree)
            if not self.changed:
                return
        raise _GiveUp("no fixed point")

    def _block(self, body: list[ast.stmt], fn: ast.AST) -> None:
        for s in body:
            if isinstance(s, ast.FunctionDef):
                if s.decorator_list:
                    raise _GiveUp("decorator")
                where = self._where(s.name, self.scope_of[s])
                assert where is not None
                self._add(self.vars, where, {("func", id(s))})
                a = s.args
                positional = [*a.posonlyargs, *a.args]
                for p, d in [*zip(positional[len(positional) - len(a.defaults) :], a.defaults), *zip(a.kwonlyargs, a.kw_defaults)]:
                    if d is not None:
                        self._add(self.vars, (s, p.arg), self.value(d))
                self._block(s.body, s)
            elif isinstance(s, ast.Return):
                self._add(self.returns, fn, self.value(s.value))
            elif isinstance(s, ast.Assign):
                v = self.value(s.value)
                for t in s.targets:
                    self.assign(t, v)
            elif isinstance(s, ast.AnnAssign):
                if s.value is not None:
                    self.assign(s.target, self.value(s.value))
            elif isinstance(s, ast.AugAssign):
                left, right = self.value(s.target), self.value(s.value)
                self.assign(s.target, {self._arith(s.op, a, b, s) for a in left for b in right})
                for atom in left:
                    if atom[0] == "list":
                        self._put(atom, "*", self._items(right))
            elif isinstance(s, ast.For):
                self.assign(s.target, self._items(self.value(s.iter)))
                self._block(s.body + s.orelse, fn)
            elif isinstance(s, (ast.While, ast.If)):
                self.value(s.test)
                self._block(s.body + s.orelse, fn)
            elif isinstance(s, ast.Try):
                for h in s.handlers:
                    if h.name:
                        at = self._where(h.name, self.scope_of[h])
                        if at is not None:
                            self._add(self.vars, at, {UNKNOWN})
                    self._block(h.body, fn)
                self._block(s.body + s.orelse + s.finalbody, fn)
            elif isinstance(s, ast.With):
                for item in s.items:
                    self._leak(self.value(item.context_expr))
                    if item.optional_vars is not None:
                        self.assign(item.optional_vars, {UNKNOWN})
                self._block(s.body, fn)
            elif isinstance(s, ast.Expr):
                self.value(s.value)
            elif isinstance(s, ast.Assert):
                self.value(s.test)
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for alias in s.names:
                    at = self._where((alias.asname or alias.name).split(".")[0], self.scope_of[s])
                    if at is not None:
                        self._add(self.vars, at, {UNKNOWN})
            elif not isinstance(s, (ast.Pass, ast.Break, ast.Continue, ast.Delete, ast.Nonlocal, ast.Raise)):
                raise _GiveUp(type(s).__name__)


class _Linter:
    def __init__(self, code: str, tree: ast.Module) -> None:
        self.lines = code.encode("utf-8").splitlines(keepends=True)
        self.tree = tree
        self.p = _Program(tree)
        self.p.run()
        self.edits: list[tuple[int, int, bytes]] = []  # byte start, byte end, new text
        self.report: list[str] = []
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line))
        self.src = b"".join(self.lines)

    def _span(self, node: Any) -> tuple[int, int]:
        return self.starts[node.lineno - 1] + node.col_offset, self.starts[node.end_lineno - 1] + node.end_col_offset

    def _text(self, node: ast.AST) -> str:
        a, b = self._span(node)
        return self.src[a:b].decode("utf-8")

    def _say(self, rule: str, node: Any, text: str, *, fixed: bool = True) -> None:
        self.report.append(f"{'FIXED' if fixed else 'WARN'} L{node.lineno} {rule}: {text}")

    def _replace_node(self, old: ast.AST, new: ast.AST) -> None:
        """Keep the tree in step with the text, so that the result can be compared with what was meant."""
        parent = self.p.parent[old]
        for name, field in ast.iter_fields(parent):
            if field is old:
                setattr(parent, name, new)
            elif isinstance(field, list) and any(x is old for x in field):
                field[:] = [new if x is old else x for x in field]
        self.p.parent[new] = parent

    def _put(self, old: ast.AST, text: str) -> None:
        self.edits.append((*self._span(old), text.encode("utf-8")))
        self._replace_node(old, ast.parse(text, mode="eval").body)

    def run(self) -> str:
        if not self.p.things_changed:
            nodes = list(ast.walk(self.tree))
            calls = [n for n in nodes if _api_name(n) in CANVAS_CALL]
            mixed = [c for c in calls if not self._canvas_click(c)]
            self._mixed_points(mixed)
            self._centre_as_edge(nodes)
        if not self.edits:
            return self.src.decode("utf-8")
        out, at = b"", 0
        for a, b, text in sorted(self.edits):
            if a < at:
                raise _GiveUp("edits overlap")
            out, at = out + self.src[at:a] + text, b
        code = (out + self.src[at:]).decode("utf-8")
        if ast.dump(ast.parse(code)) != ast.dump(self.tree):
            raise _GiveUp("the text does not say what was meant")
        return code

    # ---- canvas-click ----------------------------------------------------------------------------------------------

    def _points(self, call: ast.Call) -> set | None:
        """Atoms of all coordinates when they are laid out as x, y, x, y; else None."""
        want = CANVAS_CALL[call.func.attr][1]  # type: ignore[attr-defined]
        if len(call.args) == 1 and isinstance(call.args[0], ast.Starred) and want == 2:
            pairs: list[set] = [set(), set()]
            for atom in self.p.value(call.args[0].value) - INERT:
                if atom[0] != "tuple" or set(self.p.fields[atom]) != {0, 1}:
                    return None
                pairs[0] |= self.p.fields[atom][0]
                pairs[1] |= self.p.fields[atom][1]
        elif len(call.args) == want and not any(isinstance(a, ast.Starred) for a in call.args):
            pairs = [self.p.value(a) for a in call.args]
        else:
            return None
        for i, v in enumerate(pairs):
            if not v or not v <= {(space, "xy"[i % 2]) for space in ("canvas", "page")}:
                return None
        return set().union(*pairs)

    def _canvas_click(self, call: ast.Call) -> bool:
        atoms = self._points(call)
        if atoms is None:
            parts = set().union(*[self.p.value(n) for a in call.args for n in ast.walk(a) if isinstance(n, (ast.Subscript, ast.Name))])
            if parts & {CX, CY} and not parts & {META, PX, PY, ELEMENT}:  # with a meta or a canvas box the plan converts by hand
                self._say("canvas-click", call, f"`{self._text(call)}` mixes canvas pixels with a value of unknown origin; api.click takes page pixels", fixed=False)
            return True
        if not atoms <= {CX, CY}:
            return atoms <= {PX, PY}
        before = self._text(call)
        new = CANVAS_CALL[call.func.attr][0]  # type: ignore[attr-defined]
        end = self._span(call.func)[1]
        self.edits.append((end - len(call.func.attr), end, new.encode()))  # type: ignore[attr-defined]
        call.func.attr = new  # type: ignore[attr-defined]
        meta = self._meta_near(call)
        if meta:
            close = self._span(call)[1] - 1
            comma = self.src[:close].rstrip().endswith(b",")
            self.edits.append((close, close, f"{' ' if comma else ', '}meta={meta}".encode()))
            call.keywords.append(ast.keyword("meta", ast.Name(meta, ast.Load())))
        self._say("canvas-click", call, f"`{before}` -> api.{new}(...{f', meta={meta}' if meta else ''}): the point is in canvas pixels")
        return True

    def _meta_near(self, node: ast.AST) -> str | None:
        """A name that surely holds the meta of a whole canvas frame when `node` runs."""
        p = self.p
        scope = p.scope_of[node]
        while isinstance(scope, COMPS):
            scope = p.outer[scope]  # type: ignore[assignment]
        at: ast.AST = node
        while at in p.parent and at is not scope:
            up = p.parent[at]
            for body in (b for _, b in ast.iter_fields(up) if isinstance(b, list) and any(x is at for x in b)):
                for s in reversed(body[: next(i for i, x in enumerate(body) if x is at)]):
                    for t in s.targets if isinstance(s, ast.Assign) else []:
                        for name in t.elts if isinstance(t, ast.Tuple) else [t]:
                            if isinstance(name, ast.Name) and name.id != "_" and p.vars.get((scope, name.id)) == {META}:
                                return name.id
            at = up
        return None

    # ---- mixed-point --------------------------------------------------------------------------------------------------

    def _mixed_points(self, calls: list[ast.Call]) -> None:
        """Page clicks on `p[0], p[1]` (or `*p`) where `p` is a DOM point on one path and a canvas point on another."""
        for call in calls:
            bases = [a.value for a in call.args if isinstance(a, (ast.Subscript, ast.Starred))]
            sources = {a for b in bases for a in self.p.value(b) if a[0] == "tuple"}
            made = {id(n): n for n in ast.walk(self.tree) if isinstance(n, ast.Tuple)}
            pairs = {a: set().union(*self.p.fields[a].values()) for a in sources if set(self.p.fields[a]) == {0, 1}}
            canvas = [made.get(a[1]) for a, v in pairs.items() if v == {CX, CY}]
            page = [a for a, v in pairs.items() if v == {PX, PY}]
            whole = len(bases) == len(call.args) and len(canvas) + len(page) == len(sources) and None not in canvas
            if not whole or not canvas or not all(self._only_clicked(n, calls) for n in canvas if n):
                self._say("mixed-point", call, f"`{self._text(call)}` gets a DOM point on one path and canvas pixels on another", fixed=False)
                continue
            for node in canvas:
                if node is None or any(e[0] == self._span(node)[0] for e in self.edits):
                    continue
                before = self._text(node)
                inner = ", ".join(self._text(e) for e in node.elts)
                self._put(node, f"api._map_canvas_pt({inner})")
                self._say("mixed-point", node, f"`{before}` is in canvas pixels but ends in `{self._text(call)}`; converted to page pixels here")

    def _only_clicked(self, made: ast.Tuple, calls: list[ast.Call]) -> bool:
        """True when this point is only stored, passed on, compared with None, drawn for debugging, or clicked in page space."""
        atom = ("tuple", id(made), "")
        clicked = {id(a) for c in calls for a in c.args}
        for node in ast.walk(self.tree):
            if not isinstance(node, ast.expr) or node is made or isinstance(getattr(node, "ctx", None), ast.Store):
                continue
            if atom not in self.p.value(node):
                continue
            up = self.p.parent[node]
            if isinstance(up, ast.Assign):
                ok = all(not isinstance(t, (ast.Tuple, ast.List)) for t in up.targets)
            elif isinstance(up, ast.Subscript):
                ok = id(up) in clicked
            elif isinstance(up, ast.Compare):
                ok = all(isinstance(o, (ast.Is, ast.IsNot)) for o in up.ops)
            elif isinstance(up, ast.Call):
                ok = isinstance(up.func, ast.Name) and bool(self.p.value(up.func)) and all(a[0] == "func" for a in self.p.value(up.func))
            elif isinstance(up, ast.List):
                field = self.p.parent[up]
                ok = isinstance(field, ast.keyword) and _api_name(self.p.parent[field]) == "debug_frame"
            else:
                ok = id(up) in clicked or isinstance(up, (ast.Return, ast.Expr, ast.If, ast.BoolOp, ast.IfExp, ast.UnaryOp))
            if not ok:
                return False
        return True

    # ---- centre-as-edge ---------------------------------------------------------------------------------------------------

    def _field(self, node: ast.AST, keys: tuple[str, ...]) -> tuple[str, ast.AST] | None:
        """(key, base) for `t['x']` when `t` can only be a thing whose x / y is its centre."""
        if isinstance(node, ast.Subscript) and _const(node.slice) in keys:
            base = self.p.value(node.value) - INERT
            if base and base <= {THING, SPOT, SEEN} and not (SPOT in base and node.slice.value in ("x", "y")):
                return _const(node.slice), node.value
        return None

    def _half(self, node: ast.AST) -> tuple[str, ast.AST] | None:
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, (ast.Div, ast.FloorDiv)) and _const(node.right) == 2:
                return self._field(node.left, ("w", "h"))
            if isinstance(node.op, ast.Mult):
                for n, k in ((node.left, node.right), (node.right, node.left)):
                    if _const(k) == 0.5:
                        return self._field(n, ("w", "h"))
        return None

    @staticmethod
    def _same(at: tuple[str, ast.AST] | None, size: tuple[str, ast.AST] | None) -> bool:
        return at is not None and size is not None and at[0][-1] + size[0] in ("xw", "yh") and ast.dump(at[1]) == ast.dump(size[1])

    def _statement(self, node: ast.AST) -> ast.AST:
        while not isinstance(node, ast.stmt):
            node = self.p.parent[node]
        return node

    def _centre_as_edge(self, nodes: list[ast.AST]) -> None:
        sums = [n for n in nodes if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub))]
        boxed: set[ast.AST] = set()
        for node in nodes:
            if isinstance(node, (ast.Tuple, ast.List)) and len(node.elts) == 4 and all(isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add) for e in node.elts[2:]):
                x, y = (self._field(e, ("x", "y")) for e in node.elts[:2])
                if not (x and y and x[0] == "x" and y[0] == "y" and ast.dump(x[1]) == ast.dump(y[1])):
                    continue
                far = [(self._field(e.left, ("x", "y")), self._field(e.right, ("w", "h"))) for e in node.elts[2:]]  # type: ignore[attr-defined]
                if not (self._same(*far[0]) and self._same(*far[1]) and far[0][0][0] == "x" and far[1][0][0] == "y" and ast.dump(far[0][0][1]) == ast.dump(far[1][0][1]) == ast.dump(x[1])):  # type: ignore[index]
                    continue
                before = self._text(node)
                boxed |= set(node.elts)
                b = self._text(x[1])
                texts = [f"{b}['x'] - {b}['w'] / 2", f"{b}['y'] - {b}['h'] / 2", f"{b}['x'] + {b}['w'] / 2", f"{b}['y'] + {b}['h'] / 2"]
                for e, text in zip(list(node.elts), texts):
                    self._put(e, text)
                self._say("centre-as-edge", node, f"`{before}`: x / y are the centre, the box is now centred on it")
        # Only a plan that never takes half a size OFF a position, and adds both halves in one statement, is looking for a centre.
        knows = any(isinstance(n.op, ast.Sub) and self._same(self._field(n.left, ("x", "y", "cx", "cy")), self._half(n.right)) for n in sums)
        halves: dict[tuple[ast.AST, str], dict[str, ast.BinOp]] = {}
        for n in sums:
            if n in boxed or not isinstance(n.op, ast.Add):
                continue
            at = self._field(n.left, ("x", "y"))
            if at and self._same(at, self._half(n.right)) and not knows:
                halves.setdefault((self._statement(n), ast.dump(at[1])), {})[at[0]] = n
            elif self._same(at, self._field(n.right, ("w", "h"))):
                self._say("centre-as-edge", n, f"`{self._text(n)}` treats the centre as the left or top edge", fixed=False)
        for pair in halves.values():
            for n in pair.values() if len(pair) == 2 else ():
                before = self._text(n)
                self._put(n, self._text(n.left))
                self._say("centre-as-edge", n, f"`{before}` -> `{self._text(n.left)}`, which already is the centre")


def _wrong_keywords(tree: ast.Module, api_class: type) -> list[str]:
    out = []
    for n in ast.walk(tree):
        name = _api_name(n)
        fn = inspect.getattr_static(api_class, name, None) if name and "." not in name else None
        if not inspect.isfunction(fn):
            continue
        params = inspect.signature(fn).parameters
        if any(p.kind is p.VAR_KEYWORD for p in params.values()):
            continue
        bad = [k.arg for k in n.keywords if k.arg and k.arg not in params]  # type: ignore[attr-defined]
        if bad:
            out.append(f"WARN L{n.lineno} keyword: api.{name}() has no {', '.join(bad)}: TypeError at run time")  # type: ignore[attr-defined]
    return out


def lint_with_report(code: str, api_class: type | None = None) -> tuple[str, list[str]]:
    """`(code, findings)`. FIXED findings are already in the code; WARN findings need a decision and change nothing.

    Pass the engine's own `ReflexAPI` as `api_class` to also check keyword names against the engine that will run the plan.
    """
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return code, []
    warnings = _wrong_keywords(tree, api_class) if api_class is not None else []
    try:
        linter = _Linter(code, tree)
        fixed = linter.run()
        ast.parse(fixed)
    except Exception as exc:  # a plan must never be lost to its linter
        return code, [*warnings, f"SKIP nothing rewritten: {type(exc).__name__}: {exc}"]
    return fixed, linter.report + warnings


def lint(code: str) -> str:
    return lint_with_report(code)[0]
