"""Browsers and modern apps.

On Windows, talks directly to UIAutomationCore.dll (_page_win.py) for fast Chromium/Electron access.
On macOS, routes windows through pilot.Window backed by Cua Driver (AXUIElement + screenshots).
"""
import re
import sys

if sys.platform == "win32":
    from _page_win import *  # noqa: F401, F403
else:
    from pilot import Window

    def client():
        return None

    def modern(window_id):
        return False

    def wake(hwnd):
        return False

    def clean(value):
        return str(value or "").replace("\u200b", "").replace("\ufeff", "").strip()

    def tab_name(name):
        """Strip browser status suffixes from a tab/window title."""
        while (cut := re.sub(
            r" [-\u2013] (?:(?:High m|M)emory usage(?: - .*)?|Audio (?:playing|muted)|"
            r"(?:Camera|Microphone|Camera and microphone|Screen|Tab)[\w ]* (?:recording|sharing|shared)|"
            r"Pinned|Part of (?:unnamed )?(?:group|tab group).*|(?:Bluetooth|USB|HID|Serial) \w+ connected|Picture-in-picture\w*)$",
            "", name,
        )) != name:
            name = cut
        return name

    def depth(doc):
        return None

    def makes_sound(name):
        return " - Audio playing" in name

    def tabs(window_id):
        return []

    class Page(Window):
        """Placeholder alias on macOS; desktop.at() uses Window directly when modern() is False."""
        settle_for = 2.5
        url, title, body, tabs, doc = "", "", (), (), None
