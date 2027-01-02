"""Unified Native Background Desktop Cortex (`DesktopCortex`) for Windows apps.

Exposes the same high-Hz vision + background actuation surface as `LiveBrowser`, directly over
ANY native Windows HWND (VS Code, Blender, Godot, Discord, OBS, Excel, terminals, desktop games)
using our native Rust `terp_cortex_native.dll` (`PrintWindow(PW_RENDERFULLCONTENT)` + `PostMessageW`)
— ZERO focus steal, ZERO cursor hijack, works even when the target window is occluded behind other apps!
"""

from __future__ import annotations

import ctypes
import sys
import time
from typing import Any, Callable

import numpy as np

import cortex

# Standard Win32 Virtual-Key mapping for background key dispatch
_VK_MAP: dict[str, int] = {
    "enter": 0x0D, "return": 0x0D, "tab": 0x09, "escape": 0x1B, "esc": 0x1B,
    "backspace": 0x08, "space": 0x20, " ": 0x20, "delete": 0x2E, "del": 0x2E,
    "arrowleft": 0x25, "left": 0x25, "arrowup": 0x26, "up": 0x26,
    "arrowright": 0x27, "right": 0x27, "arrowdown": 0x28, "down": 0x28,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
    "shift": 0x10, "control": 0x11, "ctrl": 0x11, "alt": 0x12,
    **{f"f{i}": 0x6F + i for i in range(1, 13)},
    **{str(i): 0x30 + i for i in range(10)},
    **{chr(c): c - 32 for c in range(ord("a"), ord("z") + 1)},
}


def list_windows(*, visible_only: bool = True) -> list[dict[str, Any]]:
    """Enumerate open top-level Windows HWNDs with title, PID, and geometry (zero focus change)."""
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    out: list[dict[str, Any]] = []

    class _RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

    def _cb(hwnd: int, _lp: int) -> bool:
        if visible_only and not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        rc = _RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rc))
        w, h = int(rc.right - rc.left), int(rc.bottom - rc.top)
        if w <= 2 or h <= 2:
            return True
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        out.append({"hwnd": int(hwnd), "title": title, "pid": int(pid.value), "x": int(rc.left), "y": int(rc.top), "w": w, "h": h})
        return True

    user32.EnumWindows(WNDENUMPROC(_cb), 0)
    return out


class DesktopTarget:
    """Zero-focus-steal background controller for one native Windows HWND."""

    def __init__(
        self,
        hwnd: int,
        *,
        approval_cb: Callable[[str, str], bool] | None = None,
        allow_auto_yes: bool = False,
    ) -> None:
        self.hwnd = int(hwnd)
        self.approval_cb = approval_cb
        self.allow_auto_yes = allow_auto_yes
        self.started_at = time.monotonic()
        self.actions_taken = 0
        self._held_vks: set[int] = set()

    def frame(self, *, roi: tuple[int, int, int, int] | None = None) -> tuple[np.ndarray, dict[str, Any]]:
        """Capture full HWND or `(x, y, w, h)` ROI directly in background without activating window."""
        res = cortex.capture_window_roi_bg(self.hwnd, roi) if roi is not None else cortex.capture_window_bg(self.hwnd)
        if res is None:
            raise RuntimeError(f"Failed to capture background HWND {self.hwnd} (native DLL loaded={cortex.has_native_kernel()})")
        return res

    def click(self, x: int, y: int, *, button: str = "left", double: bool = False, verify_roi: tuple[int, int, int, int] | None = None) -> dict[str, Any]:
        """Send background mouse click directly to HWND client `(x, y)` without moving real mouse."""
        before_hash = None
        if verify_roi is not None:
            arr, _ = self.frame(roi=verify_roi)
            before_hash = cortex.pixel_hash_roi(arr)
        ok = cortex.send_bg_click(self.hwnd, int(x), int(y), button=button, double=double)
        self.actions_taken += 1
        out: dict[str, Any] = {"ok": ok, "hwnd": self.hwnd, "x": int(x), "y": int(y), "button": button}
        if verify_roi is not None and before_hash is not None:
            time.sleep(0.03)
            arr2, _ = self.frame(roi=verify_roi)
            after_hash = cortex.pixel_hash_roi(arr2)
            out["visual_changed"] = after_hash != before_hash
        return out

    def key(self, name: str, *, hold_ms: int = 35) -> dict[str, Any]:
        vk = _VK_MAP.get(name.strip().lower(), 0)
        if not vk and len(name) == 1:
            vk = ord(name.upper())
        if not vk:
            return {"ok": False, "reason": f"unknown_key:{name}"}
        cortex.send_bg_key(self.hwnd, vk, is_down=True)
        self._held_vks.add(vk)
        if hold_ms > 0:
            time.sleep(min(hold_ms, 5000) / 1000.0)
        cortex.send_bg_key(self.hwnd, vk, is_down=False)
        self._held_vks.discard(vk)
        self.actions_taken += 1
        return {"ok": True, "hwnd": self.hwnd, "key": name, "vk": vk}

    def type_text(self, text: str) -> dict[str, Any]:
        """Stream Unicode characters directly into background HWND via WM_CHAR (0 focus steal)."""
        sent = 0
        for ch in str(text):
            if cortex.send_bg_char(self.hwnd, ord(ch)):
                sent += 1
        self.actions_taken += 1
        return {"ok": sent == len(str(text)), "sent": sent}

    def release_all_keys(self) -> None:
        for vk in list(self._held_vks):
            try:
                cortex.send_bg_key(self.hwnd, vk, is_down=False)
            except Exception:
                pass
            self._held_vks.discard(vk)
