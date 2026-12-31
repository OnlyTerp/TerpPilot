"""AST-sandboxed, deterministic Code-as-Action compute engine with origin taint propagation.

Allows the Hybrid Actor to filter, join, aggregate, deduplicate, and validate large
multi-page or cross-app datasets in milliseconds instead of burning minutes clicking UI rows,
while statically blocking imports, file/OS access, dunder escapes, and unbounded loops.
Every output strictly inherits the least-trusted origins.Val source across all inputs and 'ai'.
"""
from __future__ import annotations

import ast
from collections import Counter
import csv
from dataclasses import dataclass
import io
import json
import math
import re
import statistics
import sys
import time

from hybrid_safety import Val


class SandboxError(ValueError):
    """Raised when compute code violates the static AST whitelist or runtime fuel budget."""


@dataclass(frozen=True)
class ComputeResult:
    value: object
    origin: str  # "screen" | "ai" (never "user": model wrote the code)
    steps: int
    ms: float


_TRUST = ("screen", "ai", "user")

_ALLOWED_NODES = (
    ast.Module,
    ast.Expr,
    ast.Assign,
    ast.AugAssign,
    ast.AnnAssign,
    ast.For,
    ast.If,
    ast.While,
    ast.Break,
    ast.Continue,
    ast.Pass,
    ast.FunctionDef,
    ast.arguments,
    ast.arg,
    ast.Return,
    ast.BinOp,
    ast.UnaryOp,
    ast.BoolOp,
    ast.Compare,
    ast.IfExp,
    ast.Call,
    ast.keyword,
    ast.Subscript,
    ast.Slice,
    ast.Attribute,
    ast.Name,
    ast.Constant,
    ast.List,
    ast.Tuple,
    ast.Dict,
    ast.Set,
    ast.ListComp,
    ast.DictComp,
    ast.SetComp,
    ast.GeneratorExp,
    ast.comprehension,
    ast.JoinedStr,
    ast.FormattedValue,
    ast.Load,
    ast.Store,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.UAdd, ast.USub, ast.Not,
    ast.And, ast.Or,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Is, ast.IsNot, ast.In, ast.NotIn,
)

_FORBIDDEN_NAMES = frozenset({
    "eval", "exec", "compile", "open", "input", "breakpoint", "memoryview", "bytearray",
    "getattr", "setattr", "delattr", "hasattr", "globals", "locals", "vars", "dir",
    "type", "object", "super", "classmethod", "staticmethod", "property", "help", "id",
    "__import__", "__builtins__", "__loader__", "__spec__", "__name__", "__file__",
    "__package__", "__doc__", "exit", "quit", "license", "credits", "copyright",
})

_SAFE_ATTRS = frozenset({
    # dict
    "get", "items", "keys", "values", "copy", "update", "pop", "setdefault",
    # list / set
    "append", "extend", "insert", "remove", "sort", "reverse", "clear", "add", "discard", "union", "intersection", "difference",
    # str
    "lower", "upper", "casefold", "title", "strip", "lstrip", "rstrip", "split", "rsplit", "splitlines",
    "join", "replace", "startswith", "endswith", "find", "rfind", "count", "index",
    "partition", "rpartition", "removeprefix", "removesuffix",
    "isdigit", "isnumeric", "isalnum", "isalpha", "isspace",
    # Counter
    "most_common",
})

_MAX_RANGE = 50_000
_MAX_POW_EXP = 1000
_MAX_STRING = 500_000


def _least_origin(a: str, b: str) -> str:
    return a if _TRUST.index(a) < _TRUST.index(b) else b


def _unwrap_and_track(obj, current: str = "user") -> tuple[object, str]:
    """Strip origins.Val for pure Python compute while recording the least-trusted source."""
    if isinstance(obj, Val):
        return obj.value, _least_origin(current, obj.source)
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            uk, current = _unwrap_and_track(k, current)
            uv, current = _unwrap_and_track(v, current)
            out[uk] = uv
        return out, current
    if isinstance(obj, list):
        out = []
        for item in obj:
            ui, current = _unwrap_and_track(item, current)
            out.append(ui)
        return out, current
    if isinstance(obj, tuple):
        out = []
        for item in obj:
            ui, current = _unwrap_and_track(item, current)
            out.append(ui)
        return tuple(out), current
    return obj, current


def _rewrap_taint(obj, origin: str):
    """Wrap scalar leaves with origins.Val(..., origin) so downstream guard/origins enforce taint."""
    if isinstance(obj, Val):
        return Val(obj.value, _least_origin(obj.source, origin))
    if isinstance(obj, (str, int, float, bool)):
        return Val(obj, origin)
    if isinstance(obj, dict):
        return {str(k): _rewrap_taint(v, origin) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rewrap_taint(v, origin) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_rewrap_taint(v, origin) for v in obj)
    if obj is None:
        return None
    raise SandboxError(f"unsupported compute output type: {type(obj).__name__}")


def validate_ast(code: str) -> ast.Module:
    """Statically verify that code contains only pure, safe data-processing constructs."""
    if not isinstance(code, str) or not code.strip():
        raise SandboxError("empty compute code")
    if len(code) > 64_000:
        raise SandboxError("compute code exceeds 64 KB limit")
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise SandboxError(f"syntax error: {exc.msg}") from exc

    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            raise SandboxError(f"disallowed syntax: {type(node).__name__}")
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            raise SandboxError("function decorators are not allowed")
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_") or node.attr not in _SAFE_ATTRS:
                raise SandboxError(f"disallowed attribute access: {node.attr!r}")
        if isinstance(node, ast.Name):
            if node.id.startswith("_") or node.id in _FORBIDDEN_NAMES:
                raise SandboxError(f"disallowed name: {node.id!r}")
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)) and abs(node.right.value) > _MAX_POW_EXP:
                raise SandboxError("exponent exceeds safe bound")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FORBIDDEN_NAMES:
            raise SandboxError(f"disallowed call: {node.func.id!r}")
    return tree


def _safe_range(*args):
    r = range(*args)
    if len(r) > _MAX_RANGE:
        raise SandboxError(f"range size {len(r)} exceeds limit {_MAX_RANGE}")
    return r


def _safe_isinstance(obj, types):
    allowed = (int, float, str, bool, list, dict, tuple, set)
    if isinstance(types, tuple):
        if not all(t in allowed for t in types):
            raise SandboxError("disallowed isinstance check")
    elif types not in allowed:
        raise SandboxError("disallowed isinstance check")
    return isinstance(obj, types)


def _parse_number(val, default=0.0) -> float:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    s = str(val or "").strip().replace(",", "").replace("$", "").replace("%", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else float(default)


def _parse_csv(text: str) -> list[dict[str, str]]:
    if not isinstance(text, str) or len(text) > _MAX_STRING:
        raise SandboxError("invalid csv input")
    return list(csv.DictReader(io.StringIO(text)))


def _to_csv(rows: list[dict], fieldnames: list[str] | None = None) -> str:
    if not rows:
        return ""
    cols = list(fieldnames) if fieldnames else list(rows[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue()


def _parse_json(text: str):
    if not isinstance(text, str) or len(text) > _MAX_STRING:
        raise SandboxError("invalid json input")
    return json.loads(text)


def _to_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)


def _re_findall(pattern: str, text: str) -> list:
    if len(pattern) > 256 or len(text) > _MAX_STRING:
        raise SandboxError("regex input exceeds bound")
    return re.findall(pattern, text)


def _re_search(pattern: str, text: str) -> str:
    if len(pattern) > 256 or len(text) > _MAX_STRING:
        raise SandboxError("regex input exceeds bound")
    m = re.search(pattern, text)
    return m.group(0) if m else ""


def _dedupe(rows: list[dict], key: str) -> list[dict]:
    seen = set()
    out = []
    for r in rows:
        k = r.get(key)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def _group_by(rows: list[dict], key: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(str(r.get(key, "")), []).append(r)
    return out


def _safe_sorted(items, *, key=None, reverse=False):
    if isinstance(key, str):
        return sorted(items, key=lambda x: x.get(key, "") if isinstance(x, dict) else x, reverse=reverse)
    return sorted(items, key=key, reverse=reverse)


_SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "filter": filter,
    "float": float,
    "int": int,
    "isinstance": _safe_isinstance,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "range": _safe_range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": _safe_sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
}

_SAFE_HELPERS = {
    "Counter": Counter,
    "sqrt": math.sqrt,
    "floor": math.floor,
    "ceil": math.ceil,
    "mean": statistics.mean,
    "median": statistics.median,
    "stdev": statistics.stdev,
    "pstdev": statistics.pstdev,
    "parse_number": _parse_number,
    "parse_csv": _parse_csv,
    "to_csv": _to_csv,
    "parse_json": _parse_json,
    "to_json": _to_json,
    "re_findall": _re_findall,
    "re_search": _re_search,
    "dedupe": _dedupe,
    "group_by": _group_by,
}


def run_compute(
    code: str,
    inputs: dict[str, object] | None = None,
    *,
    max_steps: int = 50_000,
    max_seconds: float = 1.0,
    wrap_taint: bool = True,
) -> ComputeResult:
    """Execute validated pure Python data code over inputs; output stored in variable `result`."""
    tree = validate_ast(code)
    compiled = compile(tree, "<hybrid-compute>", "exec")
    plain_inputs, input_origin = _unwrap_and_track(inputs or {}, "user")
    # Model-authored compute is at most "ai", and drops to "screen" if any screen/file input entered
    out_origin = _least_origin(input_origin, "ai")

    env: dict[str, object] = {"__builtins__": _SAFE_BUILTINS, **_SAFE_HELPERS}
    if isinstance(plain_inputs, dict):
        env.update(plain_inputs)

    steps = 0
    started = time.perf_counter()
    deadline = started + max_seconds

    def _trace(_frame, event, _arg):
        nonlocal steps
        if event in ("line", "call"):
            steps += 1
            if steps > max_steps:
                raise SandboxError(f"compute step budget exceeded ({max_steps})")
            if (steps & 255) == 0 and time.perf_counter() > deadline:
                raise SandboxError(f"compute time budget exceeded ({max_seconds}s)")
        return _trace

    old_trace = sys.gettrace()
    sys.settrace(_trace)
    try:
        exec(compiled, env, env)
    except SandboxError:
        raise
    except Exception as exc:
        raise SandboxError(f"compute failed ({type(exc).__name__}): {exc}") from exc
    finally:
        sys.settrace(old_trace)

    if "result" not in env:
        raise SandboxError("compute code must assign a `result` variable")
    raw_result = env["result"]
    final = _rewrap_taint(raw_result, out_origin) if wrap_taint else raw_result
    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return ComputeResult(final, out_origin, steps, elapsed_ms)
