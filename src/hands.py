"""Hands: a persistent connection to the installed Cua Driver.

One private runtime per process (cua-driver mcp), so this never touches the
shared daemon on Windows/Linux, and proxies to the signed CuaDriver.app on macOS.
Delivery stays in the background: no focus change, no real pointer.
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path


def find_driver():
    if os.environ.get("CUA_DRIVER_PATH"):
        return Path(os.environ["CUA_DRIVER_PATH"])
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Cua/cua-driver/bin/cua-driver.exe"
    for candidate in (
        shutil.which("cua-driver"),
        Path.home() / ".local/bin/cua-driver",
        Path("/Applications/CuaDriver.app/Contents/MacOS/cua-driver"),
        Path("/opt/homebrew/bin/cua-driver"),
        Path("/usr/local/bin/cua-driver"),
    ):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return Path.home() / ".local/bin/cua-driver"


DRIVER = find_driver()


class Hands:
    def __init__(self, session="terppilot", driver=None):
        self.session = session
        driver = Path(driver) if driver is not None else find_driver()
        extra = dict(creationflags=0x08000000) if sys.platform == "win32" else {}
        self.p = subprocess.Popen([str(driver), "mcp", "--legacy-mcp"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env=dict(os.environ, CUA_DRIVER_RS_TELEMETRY_ENABLED="false", CUA_TELEMETRY_ENABLED="false"),
                                  **extra)
        self.n = 0
        self.lock = threading.Lock()
        self.rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                    clientInfo=dict(name="terppilot", version="0.1")))
        self.send(dict(jsonrpc="2.0", method="notifications/initialized"))

    def send(self, message):
        self.p.stdin.write(json.dumps(message).encode() + b"\n")
        self.p.stdin.flush()

    def rpc(self, method, params):
        with self.lock:
            self.n += 1
            self.send(dict(jsonrpc="2.0", id=self.n, method=method, params=params))
            while True:
                line = self.p.stdout.readline()
                if not line:
                    raise RuntimeError("driver exited")
                reply = json.loads(line)
                if reply.get("id") == self.n:
                    if "error" in reply:
                        raise RuntimeError(str(reply["error"])[:400])
                    return reply["result"]

    def call(self, tool, **args):
        start = time.perf_counter()
        result = self.rpc("tools/call", dict(name=tool, arguments=dict(args, session=self.session)))
        ms = round(1000 * (time.perf_counter() - start), 1)
        text = "\n".join(p.get("text", "") for p in result.get("content", []) if p.get("type") == "text")
        image = next((p["data"] for p in result.get("content", []) if p.get("type") == "image"), None)
        return dict(ok=not result.get("isError"), text=text, data=result.get("structuredContent") or {}, ms=ms, image=image)

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(5)
        except Exception:
            self.p.kill()
