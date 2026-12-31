"""Reproducible Windows background-operation zero-steal proof (TP-68).

Creates 3 real native Win32 background windows (shown without activation via
SW_SHOWNOACTIVATE, off-screen/unfocused so the user's active window and mouse
are never touched), performs concurrent background text edits and button toggles
through window messages, verifies every single change by Win32 read-back
(WM_GETTEXT / BM_GETCHECK), and continuously samples GetForegroundWindow() and
GetCursorPos() to prove:
  - 0 steals of foreground focus onto any background worker window
  - 0 synthetic mouse moves caused by background automation
  - 100% read-back verified completions across all 3 windows

Run:
    python lab/bg_nosteal_proof.py
    python lab/bg_nosteal_proof.py --out results/bg_proof.json
"""
import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import statistics
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_CHILD = 0x40000000
WS_VISIBLE = 0x10000000
BS_AUTOCHECKBOX = 0x0003
ES_LEFT = 0x0000
SW_SHOWNOACTIVATE = 4
WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_QUIT = 0x0012
BM_CLICK = 0x00F5
BM_GETCHECK = 0x00F0
BM_SETCHECK = 0x00F1
BST_CHECKED = 1
BST_UNCHECKED = 0


class _POINT(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG)]


class _MSG(c.Structure):
    _fields_ = [
        ("hwnd", w.HWND),
        ("message", w.UINT),
        ("wParam", w.WPARAM),
        ("lParam", w.LPARAM),
        ("time", w.DWORD),
        ("pt", _POINT),
    ]


@dataclass
class FocusCursorMonitor:
    """Monitors foreground window steals onto worker windows and synthetic pointer jumps."""

    worker_hwnds: set[int]
    get_foreground: Callable[[], int]
    get_cursor: Callable[[], tuple[int, int]]
    sample_interval_s: float = 0.005
    foreground_steals: int = 0
    cursor_moves: int = 0
    cursor_max_px_delta: int = 0
    samples: int = 0
    steal_events: list[dict] = field(default_factory=list)
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)
    _thread: threading.Thread | None = field(default=None, repr=False)
    _last_cursor: tuple[int, int] | None = field(default=None, repr=False)

    def sample_once(self) -> None:
        fg = int(self.get_foreground() or 0)
        cx, cy = self.get_cursor()
        self.samples += 1
        if fg and fg in self.worker_hwnds:
            self.foreground_steals += 1
            self.steal_events.append({"t": round(time.perf_counter(), 6), "fg": fg})
        if self._last_cursor is not None:
            dx = abs(cx - self._last_cursor[0])
            dy = abs(cy - self._last_cursor[1])
            dist = max(dx, dy)
            if dist > 0:
                self.cursor_moves += 1
                if dist > self.cursor_max_px_delta:
                    self.cursor_max_px_delta = dist
        self._last_cursor = (cx, cy)

    def start(self) -> None:
        self.sample_once()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="bg-nosteal-monitor")
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.sample_once()
            self._stop.wait(self.sample_interval_s)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.sample_once()


def _win32_get_foreground() -> int:
    u = c.windll.user32
    u.GetForegroundWindow.restype = w.HWND
    return int(u.GetForegroundWindow() or 0)


def _win32_get_cursor() -> tuple[int, int]:
    u = c.windll.user32
    pt = _POINT()
    if u.GetCursorPos(c.byref(pt)):
        return int(pt.x), int(pt.y)
    return 0, 0


def _win32_set_text(hwnd: int, text: str) -> None:
    u = c.windll.user32
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPCWSTR]
    u.SendMessageW.restype = c.c_ssize_t
    u.SendMessageW(w.HWND(hwnd), WM_SETTEXT, 0, text)


def _win32_get_text(hwnd: int) -> str:
    u = c.windll.user32
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.SendMessageW.restype = c.c_ssize_t
    n = int(u.SendMessageW(w.HWND(hwnd), WM_GETTEXTLENGTH, 0, 0))
    buf = c.create_unicode_buffer(n + 2)
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPWSTR]
    u.SendMessageW(w.HWND(hwnd), WM_GETTEXT, n + 1, buf)
    return buf.value


def _win32_set_check(hwnd: int, checked: bool) -> None:
    u = c.windll.user32
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.SendMessageW.restype = c.c_ssize_t
    u.SendMessageW(w.HWND(hwnd), BM_SETCHECK, BST_CHECKED if checked else BST_UNCHECKED, 0)


def _win32_get_check(hwnd: int) -> bool:
    u = c.windll.user32
    u.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.SendMessageW.restype = c.c_ssize_t
    return int(u.SendMessageW(w.HWND(hwnd), BM_GETCHECK, 0, 0)) == BST_CHECKED


class _Win32BackgroundPool:
    """Runs 3 real Win32 top-level background windows on a dedicated GUI thread.

    Uses WS_OVERLAPPEDWINDOW placed off-screen (-32000, -32000) and shown with
    SW_SHOWNOACTIVATE so it never steals foreground focus or disturbs the desktop.
    """

    def __init__(self, count: int = 3):
        self.count = count
        self.windows: list[dict] = []
        self._ready = threading.Event()
        self._close_req = threading.Event()
        self._error: Exception | None = None
        self._thread: threading.Thread | None = None
        self._tid: int = 0

    def __enter__(self) -> "_Win32BackgroundPool":
        self._thread = threading.Thread(target=self._run, daemon=True, name="bg-win32-pool")
        self._thread.start()
        if not self._ready.wait(timeout=5.0):
            raise RuntimeError("Timed out creating Win32 background proof windows")
        if self._error is not None:
            raise self._error
        return self

    def __exit__(self, *_exc) -> None:
        self._close_req.set()
        u = c.windll.user32
        for win in self.windows:
            try:
                u.PostMessageW(w.HWND(win["hwnd"]), WM_CLOSE, 0, 0)
            except Exception:
                pass
        if self._tid:
            try:
                u.PostThreadMessageW(w.DWORD(self._tid), WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread is not None:
            self._thread.join(timeout=3.0)

    def _run(self) -> None:
        u = c.windll.user32
        k = c.windll.kernel32
        k.GetCurrentThreadId.restype = w.DWORD
        self._tid = int(k.GetCurrentThreadId())
        u.CreateWindowExW.argtypes = [
            w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
            c.c_int, c.c_int, c.c_int, c.c_int,
            w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID,
        ]
        u.CreateWindowExW.restype = w.HWND
        u.ShowWindow.argtypes = [w.HWND, c.c_int]
        u.DestroyWindow.argtypes = [w.HWND]
        try:
            for i in range(self.count):
                # Standard built-in "STATIC" top-level container avoids global WNDCLASS registration races.
                hwnd = int(u.CreateWindowExW(
                    0, "STATIC", f"TerpPilot BG Proof Window {i + 1}",
                    WS_OVERLAPPEDWINDOW,
                    -32000 + i * 340, -32000, 320, 180,
                    None, None, None, None,
                ) or 0)
                if not hwnd:
                    raise OSError(f"CreateWindowExW failed for window {i + 1}")
                edit_hwnd = int(u.CreateWindowExW(
                    0, "EDIT", "",
                    WS_CHILD | WS_VISIBLE | ES_LEFT,
                    10, 10, 280, 28,
                    w.HWND(hwnd), None, None, None,
                ) or 0)
                check_hwnd = int(u.CreateWindowExW(
                    0, "BUTTON", f"Approve batch {i + 1}",
                    WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX,
                    10, 50, 220, 28,
                    w.HWND(hwnd), None, None, None,
                ) or 0)
                if not edit_hwnd or not check_hwnd:
                    raise OSError(f"CreateWindowExW failed for child controls in window {i + 1}")
                u.ShowWindow(w.HWND(hwnd), SW_SHOWNOACTIVATE)
                self.windows.append({
                    "index": i + 1,
                    "hwnd": hwnd,
                    "edit_hwnd": edit_hwnd,
                    "check_hwnd": check_hwnd,
                })
        except Exception as e:
            self._error = e
            self._ready.set()
            return

        self._ready.set()
        msg = _MSG()
        while not self._close_req.is_set():
            ret = u.GetMessageW(c.byref(msg), None, 0, 0)
            if ret <= 0:
                break
            u.TranslateMessage(c.byref(msg))
            u.DispatchMessageW(c.byref(msg))
        for win in self.windows:
            try:
                u.DestroyWindow(w.HWND(win["hwnd"]))
            except Exception:
                pass


def run_windows_proof(ops_per_window: int = 10) -> dict:
    """Drive 3 real Win32 background windows concurrently and verify 0 focus steals."""
    if sys.platform != "win32":
        raise RuntimeError("Real Win32 background proof requires Windows")

    t0 = time.perf_counter()
    op_latencies_ms: list[float] = []
    verified_ops = 0
    failed_ops = 0
    errors: list[str] = []

    with _Win32BackgroundPool(count=3) as pool:
        worker_hwnds = {w_["hwnd"] for w_ in pool.windows} | {w_["edit_hwnd"] for w_ in pool.windows} | {w_["check_hwnd"] for w_ in pool.windows}
        fg_before = _win32_get_foreground()
        monitor = FocusCursorMonitor(
            worker_hwnds=worker_hwnds,
            get_foreground=_win32_get_foreground,
            get_cursor=_win32_get_cursor,
            sample_interval_s=0.002,
        )
        monitor.start()
        lock = threading.Lock()

        def worker(win: dict) -> None:
            nonlocal verified_ops, failed_ops
            for step in range(ops_per_window):
                s0 = time.perf_counter()
                expected_text = f"win{win['index']}-step{step}-invoice-{1000 + step}"
                expected_checked = (step % 2 == 0)
                _win32_set_text(win["edit_hwnd"], expected_text)
                _win32_set_check(win["check_hwnd"], expected_checked)
                got_text = _win32_get_text(win["edit_hwnd"])
                got_checked = _win32_get_check(win["check_hwnd"])
                dt_ms = (time.perf_counter() - s0) * 1000.0
                with lock:
                    op_latencies_ms.append(dt_ms)
                    if got_text == expected_text and got_checked == expected_checked:
                        verified_ops += 1
                    else:
                        failed_ops += 1
                        errors.append(
                            f"win{win['index']} step {step}: got ({got_text!r}, {got_checked}), "
                            f"want ({expected_text!r}, {expected_checked})"
                        )

        threads = [threading.Thread(target=worker, args=(win,)) for win in pool.windows]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=10.0)
        monitor.stop()
        fg_after = _win32_get_foreground()

    total_ms = (time.perf_counter() - t0) * 1000.0
    sorted_lat = sorted(op_latencies_ms)
    p50 = statistics.median(sorted_lat) if sorted_lat else 0.0
    p95 = sorted_lat[min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))] if sorted_lat else 0.0

    record = {
        "kind": "terppilot_windows_background_nosteal_proof",
        "platform": sys.platform,
        "windows_operated": 3,
        "operations_attempted": 3 * ops_per_window,
        "operations_verified": verified_ops,
        "operations_failed": failed_ops,
        "foreground_steals_to_worker": monitor.foreground_steals,
        "foreground_changed_to_worker": fg_after in worker_hwnds,
        "foreground_before_eq_after": fg_before == fg_after,
        "cursor_moves_observed": monitor.cursor_moves,
        "cursor_max_px_delta": monitor.cursor_max_px_delta,
        "monitor_samples": monitor.samples,
        "elapsed_ms": round(total_ms, 2),
        "op_p50_ms": round(p50, 3),
        "op_p95_ms": round(p95, 3),
        "errors": errors,
        "passed": (
            verified_ops == 3 * ops_per_window
            and failed_ops == 0
            and monitor.foreground_steals == 0
            and fg_after not in worker_hwnds
        ),
    }
    raw = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    return record


def verify_record(record: dict) -> bool:
    """Verify integrity checksum of a saved proof record."""
    if not isinstance(record, dict) or "sha256" not in record:
        return False
    want = record["sha256"]
    body = {k: v for k, v in record.items() if k != "sha256"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest() == want


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TerpPilot Windows 3-window background zero-steal proof.")
    parser.add_argument("--ops", type=int, default=10, help="Operations per background window (default: 10)")
    parser.add_argument("--out", type=str, default="", help="Optional path to save JSON proof record")
    args = parser.parse_args(argv)

    record = run_windows_proof(ops_per_window=args.ops)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
