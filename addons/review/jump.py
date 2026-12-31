"""Hand an existing local text file to the editor, never to a shell or file association."""
import os
import re
import subprocess


EDITORS = (("Microsoft VS Code", "Code"), ("Microsoft VS Code Insiders", "Code - Insiders"), ("Cursor", "Cursor"),
           ("Windsurf", "Windsurf"), ("VSCodium", "VSCodium"), ("Antigravity IDE", "Antigravity IDE"), ("Antigravity", "Antigravity"))


def target(root, path):
    if not root or not path or not re.fullmatch(r"[\w./ -]+", path) or any(p in ("", ".", "..", ".git") or p.endswith((" ", ".")) for p in path.lower().split("/")):
        return ""
    # Do not traverse a directory junction or link, even to check its destination.
    at = root
    try:
        for part in path.split("/"):
            at = os.path.join(at, part)
            info = os.lstat(at)
            if info.st_mode & 0o170000 == 0o120000 or getattr(info, "st_file_attributes", 0) & 0x400:
                return ""
        return at if info.st_mode & 0o170000 == 0o100000 else ""
    except OSError:
        return ""


def launch(app, path, n):
    # As in trace, use --goto on the executable itself, not a PATH shim or a program in the project.
    app = app.casefold().removesuffix(".exe")
    for folder, exe in sorted(EDITORS, key=lambda x: x[1].casefold() != app):
        for key, sub in (("LOCALAPPDATA", "Programs"), ("ProgramFiles", "")):
            base = os.environ.get(key)
            if not base or not re.match(r"^[A-Za-z]:[\\/]", base):
                continue
            program = os.path.join(base, sub, folder, exe + ".exe")
            if not os.path.isfile(program):
                continue
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("ELECTRON_", "VSCODE_", "NODE_OPTIONS"))}
            try:
                subprocess.Popen([program, "--reuse-window", "--goto", f"{path}:{n}"], cwd=os.path.dirname(program), env=env,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
                return True
            except OSError:
                return False
    return False
