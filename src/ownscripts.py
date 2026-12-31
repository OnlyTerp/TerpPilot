"""Small Python scripts that the planner writes for a job: one yes for all of them in this job, and no question for each run.

A script gets that only if the planner itself wrote it into its scratch folder in this very job, if this file finds nothing in it that could get around the fence, and it then runs behind
the fence of ownguard.py: it reads his folders, writes into scratch, and reaches neither the net nor another program. Everything else is asked for each time, as before.
"""
import ast
import hashlib
import json
import importlib
from pathlib import Path
import sys
from types import ModuleType

GUARD = Path(__file__).with_name("ownguard.py")
RULE = "They read your folders and write only into their own. No internet and no other programs. One yes is for all of them in this job."
KEY = "scripts of its own"          # in pilot.mandated: he said yes to them in this request
# What it may import. None of these starts a program, reaches the net or hands out the inside of Python
MAY = set("""array ast audioop aifc base64 binascii bisect calendar chunk cmath collections colorsys configparser contextlib copy csv dataclasses datetime decimal difflib enum fractions functools glob hashlib heapq html io
itertools json math numbers operator os pathlib pprint random re secrets shutil statistics string struct sys tempfile textwrap time traceback typing unicodedata uuid warnings wave zipfile zlib gzip __future__
PIL numpy scipy openpyxl docx pptx pypdf""".split())
SUB = {"os": {"path"}, "PIL": None, "numpy": {"fft", "linalg", "random"}, "scipy": {"io", "signal", "fft", "interpolate"}, "openpyxl": None, "docx": None, "pptx": None, "pypdf": None, "collections": {"abc"}, "html": {"entities"}}
SYS = set("argv exit stdout stderr version version_info maxsize platform byteorder float_info getsizeof executable getrecursionlimit".split())
NOT_NAMES = set("eval exec compile __import__ globals locals vars setattr delattr breakpoint help input exit_ memoryview __builtins__ __loader__ __spec__".split())
NOT_PARTS = set("""system popen startfile kill killpg fork forkpty execv execve execl execle execlp execlpe execvp execvpe spawnv spawnve spawnl spawnle spawnlp spawnlpe posix_spawn posix_spawnp putenv environb add_dll_directory
modules settrace setprofile addaudithook setrecursionlimit ctypeslib ctypes f_globals f_builtins f_locals f_back f_code gi_frame gi_code gi_yieldfrom cr_frame cr_code ag_frame ag_code tb_frame tb_next func_globals
memmap load_library loader open_code meta_path path_hooks path_importer_cache breakpointhook excepthook unraisablehook displayhook f2py testing distutils lib core _core compat util utils sysconfig npyio
lookfor source show_config mkfifo mknod ImageGrab ImageShow show""".split())


def module(top, name):
    """Is this name in there another module? shutil.os is one, shutil.copy is not."""
    if top in sys.stdlib_module_names and hasattr(it := importlib.import_module(top), name):
        return isinstance(getattr(it, name), ModuleType)
    return name in sys.stdlib_module_names


def wrong(text):
    """Why this script is asked for each time, or nothing."""
    if len(text) > 40_000:
        return "it is too long"
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return "Python cannot read it"
    modules, above = {}, {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for x in n.names:
                top, _, rest = x.name.partition(".")
                if top not in MAY or rest and (top not in SUB or SUB[top] is not None and rest not in SUB[top]) or any(p.startswith("_") for p in rest.split(".")):
                    return f"it uses {x.name}"
                modules[x.asname or top] = top
        elif isinstance(n, ast.ImportFrom):
            top, _, rest = (n.module or "").partition(".")
            if n.level or top not in MAY or rest and (top not in SUB or SUB[top] is not None and rest not in SUB[top]):
                return f"it uses {n.module or 'a script beside it'}"
            for x in n.names:
                if x.name == "*" or x.name.startswith("_") and top != "__future__" or x.name in NOT_PARTS:
                    return f"it takes {x.name} from {n.module}"
                if module(top, x.name) and x.name not in (SUB.get(top) or ()):
                    return f"it takes {x.name} from {n.module}"
                if x.name in (SUB.get(top) or ()):
                    modules[x.asname or x.name] = x.name
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            if n.id in NOT_NAMES or n.id.startswith("__") and n.id not in ("__name__", "__file__", "__doc__"):
                return f"it uses {n.id}"
            if n.id in modules and isinstance(n.ctx, ast.Load) and not isinstance(above.get(n), ast.Attribute):
                return f"it hands {n.id} on"         # under another name nobody can follow it
            if n.id == "getattr" and not (isinstance(call := above.get(n), ast.Call) and call.func is n and len(call.args) > 1 and isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str)
                                          and not call.args[1].value.startswith("_") and call.args[1].value not in NOT_PARTS and not (isinstance(call.args[0], ast.Name) and call.args[0].id in modules)):
                return "it uses getattr"
        elif isinstance(n, ast.Attribute):
            if n.attr.startswith("__") and n.attr not in ("__name__", "__init__", "__doc__", "__file__") or n.attr in NOT_PARTS:
                return f"it uses {n.attr}"
            root, parts = n, []
            while isinstance(root, ast.Attribute):
                parts.append(root.attr)
                root = root.value
            if isinstance(root, ast.Name) and root.id in modules:
                if not isinstance(n.ctx, ast.Load):
                    return f"it changes {root.id}"
                if n.attr.startswith("_"):
                    return f"it uses {n.attr}"
                top = modules[root.id]
                if top == "sys" and parts[-1] not in SYS:
                    return f"it uses sys.{parts[-1]}"
                if len(parts) == 1 and module(top, n.attr) and not (n.attr in (SUB.get(top) or ()) and isinstance(above.get(n), ast.Attribute)):
                    return f"it hands {n.attr} on"
                if len(parts) == 1 and n.attr in (SUB.get(top) or ()) and not isinstance(above.get(n), ast.Attribute):
                    return f"it hands {n.attr} on"
        elif isinstance(n, ast.keyword) and n.arg in ("allow_pickle", "opener"):
            return f"it uses {n.arg}"
        elif isinstance(n, ast.Constant) and isinstance(n.value, (str, bytes)):
            s = n.value if isinstance(n.value, str) else n.value.decode("latin-1")
            if "://" in s or s.startswith(("\\\\", "//")):
                return "it names an address"
    return ""


def fenced(argv, script, scratch, roots, rest):
    """The same run behind the fence. argv: the Python and what comes before the script."""
    body = Path(script).read_bytes()
    return [*argv, "-I", "-B", str(GUARD), hashlib.sha256(body).hexdigest(), str(scratch), json.dumps([str(r) for r in roots]), str(script), *rest]
