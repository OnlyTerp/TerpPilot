"""Do the parts still fit each other? For a tree that many lanes were joined into.

Git joins two lanes without a clash when one of them takes a function away and the other one calls it from another file. Nothing notices before somebody asks for that very thing.
This reads every file in src, runs none of it, and names

    gone      module.name of a part of ours, and that part has no such name any more
    asked     a call that gives another number of things, or another keyword, than the function takes
    twice     self.name is a function of the class and a value that the class keeps too, and it is called: whichever was set last wins
    nowhere   self.name is read, and nobody ever sets it, in this class or in any other one

    python lab/joints.py            all of src
    python lab/joints.py FOLDER     another tree

lab/mergemap.py asks the same of every two lanes together, before anybody joins them. lab/joints_test.py tries it on small parts made for that, and then on src.
"""
import ast, os, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)
COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
SCOPES = (*DEFS, ast.Lambda, ast.ClassDef, *COMPS)
PLAIN = (ast.Constant, ast.Call, ast.List, ast.Dict, ast.Set, ast.Tuple, ast.Compare, ast.JoinedStr, *COMPS)          # a value, and not a function that somebody handed over


# ---- one file ----------------------------------------------------------------------
def binds(node):
    """The names that this scope itself gives a value, without those of the scopes inside it: {name: the module it is, or None}."""
    out, other = {}, set()
    if isinstance(node, (*DEFS, ast.Lambda)):
        a = node.args
        out.update(dict.fromkeys(x.arg for x in (*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg) if x))
    left = list(ast.iter_child_nodes(node))[::-1]
    while left:
        n = left.pop()
        if isinstance(n, (*DEFS, ast.ClassDef)): out[n.name] = None
        elif isinstance(n, ast.Import):
            for a in n.names: out[a.asname or a.name.split(".")[0]] = a.name if a.asname or "." not in a.name else None
        elif isinstance(n, ast.ImportFrom):
            for a in n.names: out[a.asname or a.name] = None
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load): out[n.id] = None
        elif isinstance(n, (ast.Global, ast.Nonlocal)): other.update(n.names)
        elif isinstance(n, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and n.name: out[n.name] = None
        elif isinstance(n, ast.MatchMapping) and n.rest: out[n.rest] = None
        if isinstance(n, COMPS):                # a walrus in there belongs to us
            out.update((x.target.id, None) for x in ast.walk(n) if isinstance(x, ast.NamedExpr))
        elif not isinstance(n, SCOPES): left += list(ast.iter_child_nodes(n))[::-1]
    return {k: v for k, v in out.items() if k not in other}


def takes(f):
    """What a function takes, as plain data."""
    a, marks = f.args, [ast.unparse(d) for d in f.decorator_list]
    return dict(order=[x.arg for x in (*a.posonlyargs, *a.args)], free=len(a.defaults), only=[(x.arg, d is not None) for x, d in zip(a.kwonlyargs, a.kw_defaults)], more=bool(a.vararg), any=bool(a.kwarg),
                alone="staticmethod" in marks, value=any("property" in m or m.endswith((".setter", ".deleter")) for m in marks), changed=bool(set(marks) - {"staticmethod", "classmethod"}))


def gives(call):
    return None if any(isinstance(x, ast.Starred) for x in call.args) or any(k.arg is None for k in call.keywords) else (len(call.args), tuple(k.arg for k in call.keywords))


def fits(f, call, bound=0):
    """Why this call can't be one of f, or "". bound: how many come by themselves, as self does."""
    if call is None or f["changed"]: return ""
    order, (given, named) = f["order"][bound:], call; only = [x for x, _ in f["only"]]
    if given > len(order) and not f["more"]: return f"gives {given}, and it takes {len(order)}"
    if not f["any"] and (odd := set(named) - set(order) - set(only)): return f"gives {', '.join(sorted(odd))}, which it does not know"
    lacks = [x for x in order[:len(order) - f["free"]][given:] if x not in named] + [x for x, has in f["only"] if not has and x not in named]
    return f"leaves out {', '.join(lacks)}" if lacks else ""


def silent(t):
    """Would this try catch a name that is not there?"""
    return isinstance(t, ast.Try) and any(h.type is None or "AttributeError" in ast.unparse(h.type) for h in t.handlers)


def facts(code):
    """All that has to be known of one file, as plain data that can be kept."""
    tree = ast.parse(code); top = binds(tree)
    it = dict(has=set(top), open=False, defs={}, kinds=[], sets=set(), puts=set(), reads=[], calls=[], own=[], brought={})
    for n in tree.body:
        if isinstance(n, (*DEFS, ast.ClassDef)): it["defs"][n.name] = None if n.name in it["defs"] else takes(n) if isinstance(n, DEFS) else "class"
    for n in ast.walk(tree):
        if isinstance(n, ast.Global): it["has"] |= set(n.names)
        elif isinstance(n, ast.ImportFrom):
            it["open"] |= any(a.name == "*" for a in n.names)
            if not n.level: it["brought"].update({a.asname or a.name: (n.module, a.name) for a in n.names})
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load) and n.id in it["defs"]: it["defs"][n.id] = None
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "globals": it["open"] = True
        elif isinstance(n, ast.Attribute) and not isinstance(n.ctx, ast.Load):
            it["sets"].add(n.attr)
            if isinstance(n.value, ast.Name): it["puts"].add((n.value.id, n.attr))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier(): it["sets"].add(n.value)          # setattr(x, "name"), __slots__, a table of names
        elif isinstance(n, ast.keyword) and n.arg: it["sets"].add(n.arg)                                                           # vars(x).update(name=...)
        elif isinstance(n, ast.ClassDef): it["sets"] |= set(binds(n)); it["kinds"].append(kind(n))
    walk(it, tree, [top], frozenset())
    return it


def walk(it, node, scopes, safe):
    """safe: what is asked for only where it is there."""
    for n in ast.iter_child_nodes(node):
        inner, sure = scopes, safe
        if isinstance(n, SCOPES): inner = [*scopes, {**binds(n), "class of it": 1}] if isinstance(n, ast.ClassDef) else [*[s for s in scopes if "class of it" not in s], binds(n)]
        if silent(n): sure = safe | {"*"}
        elif isinstance(n, (ast.If, ast.IfExp, ast.BoolOp)):
            sure = safe | {x.args[1].value for x in ast.walk(n.values[0] if isinstance(n, ast.BoolOp) else n.test) if isinstance(x, ast.Call) and getattr(x.func, "id", "") == "hasattr" and len(x.args) == 2 and isinstance(x.args[1], ast.Constant)}
        whose = lambda name: next((s[name] for s in reversed(scopes) if name in s), None)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and isinstance(n.ctx, ast.Load) and not n.attr.startswith("__") and "*" not in safe and n.attr not in safe and (m := whose(n.value.id)): it["reads"].append((m, n.attr, n.lineno))
        if isinstance(n, ast.Call) and (call := gives(n)) is not None:
            f = n.func
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and (m := whose(f.value.id)): it["calls"].append((m, f.attr, n.lineno, call))
            elif isinstance(f, ast.Name) and not any(f.id in s for s in scopes[1:]) and isinstance(d := it["defs"].get(f.id), dict) and (why := fits(d, call)): it["own"].append((n.lineno, f"{f.id}() {why}"))
        walk(it, n, inner, sure)


def kind(c):
    """What a class has, keeps, and asks of itself."""
    k = dict(name=c.name, bases=[], methods={}, values=set(), plain=set(), magic=bool(c.keywords), asks=[], reads=[])
    for b in c.bases: k["bases"].append((None, b.id) if isinstance(b, ast.Name) else (b.value.id, b.attr) if isinstance(b, ast.Attribute) and isinstance(b.value, ast.Name) else None)
    mine = lambda x: isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self"
    for f in c.body:
        if isinstance(f, DEFS): k["methods"][f.name] = takes(f); k["magic"] |= f.name in ("__getattr__", "__getattribute__")
    k["values"] |= {x for x in binds(c) if x not in k["methods"]}
    for n in ast.walk(c):
        if mine(n) and not isinstance(n.ctx, ast.Load): k["values"].add(n.attr)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                for x, v in zip(t.elts, n.value.elts) if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) and len(t.elts) == len(n.value.elts) else [(t, n.value)]:
                    if mine(x) and isinstance(v, PLAIN): k["plain"].add(x.attr)

    def see(node, sure):
        for n in ast.iter_child_nodes(node):
            if isinstance(n, ast.Call) and mine(n.func): k["asks"].append((n.func.attr, n.lineno, gives(n)))
            if not sure and mine(n) and isinstance(n.ctx, ast.Load) and not hasattr(object, n.attr): k["reads"].append((n.attr, n.lineno))
            if not isinstance(n, ast.ClassDef): see(n, sure or silent(n))
    for f in c.body:
        if isinstance(f, DEFS) and f.args.args and f.args.args[0].arg == "self": see(f, False)
    return k


# ---- all of them together ----------------------------------------------------------
def family(m, k, parts, seen=()):
    """The class and those it is made from, or None where one of them is not ours."""
    out = [k]
    for b in k["bases"]:
        if b == (None, "object"): continue
        if b is None or b in seen: return None
        at, name = b if b[0] else (m, b[1])
        if not b[0] and name not in parts[m]["defs"]: at, name = parts[m]["brought"].get(name, (None, None))
        if at not in parts or parts[at]["defs"].get(name) != "class": return None
        if (more := family(at, next(x for x in parts[at]["kinds"] if x["name"] == name), parts, (*seen, b))) is None: return None
        out += more
    return out


def look(parts):
    """parts: {module: facts}. Gives [(kind, module, line, why)]."""
    out, put = [], set().union(*(p["puts"] for p in parts.values())); every = set().union(*(p["sets"] for p in parts.values()))
    for m, p in parts.items():
        out += [("asked", m, line, why) for line, why in p["own"]]
        for to, name, line in p["reads"]:
            if (that := parts.get(to)) and not that["open"] and name not in that["has"] and (to, name) not in put: out.append(("gone", m, line, f"{to}.{name}: {to}.py has no {name}"))
        for to, name, line, call in p["calls"]:
            if to in parts and isinstance(f := parts[to]["defs"].get(name), dict) and (to, name) not in put and (why := fits(f, call)): out.append(("asked", m, line, f"{to}.{name}() {why}"))
        for k in p["kinds"]:
            if not (kin := family(m, k, parts)) or any(x["magic"] for x in kin): continue
            methods = {n: f for x in reversed(kin) for n, f in x["methods"].items()}; values, plain = set().union(*(x["values"] for x in kin)), set().union(*(x["plain"] for x in kin))
            for name, line, call in k["asks"]:
                if not (f := methods.get(name)) or f["value"]: continue
                if name in plain: out.append(("twice", m, line, f"self.{name}() of {k['name']}: a function, and a value that the class keeps under the same name"))
                elif name not in values and (why := fits(f, call, 0 if f["alone"] else 1)): out.append(("asked", m, line, f"self.{name}() of {k['name']} {why}"))
            out += [("nowhere", m, line, f"self.{name} of {k['name']}: nobody sets it") for name, line in k["reads"] if name not in methods and name not in values and name not in every]
    return sorted(set(out))


def read(path):
    try: return path.stem, facts(path.read_bytes())
    except SyntaxError as e: return path.stem, e


def main(top):
    sys.setrecursionlimit(5000)
    files = sorted((top / "src").glob("*.py"), key=lambda p: -p.stat().st_size)
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool: parts = dict(pool.map(read, files, chunksize=4))
    broken = {m: e for m, e in parts.items() if isinstance(e, SyntaxError)}
    for m, e in broken.items(): print(f"FAIL {m}.py:{e.lineno}  {e.msg}")
    found = look({m: p for m, p in parts.items() if m not in broken})
    for what, name, line, why in found: print(f"FAIL {what:8}{name}.py:{line}  {why}")
    print(f"{len(found) + len(broken)} places do not fit" if found or broken else f"PASS {len(parts)} parts fit each other: names, calls, and what a class keeps")
    return bool(found or broken)


if __name__ == "__main__": sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE))
