"""Windows' accessibility: the names of its interfaces, and nothing behind them."""
from ctypes import wintypes
import windows
from comtypes import IUnknown
tagPOINT, tagRECT = wintypes.POINT, wintypes.RECT


def __getattr__(name):
    if name.startswith("__"): raise AttributeError(name)
    if not name.startswith("I"): raise windows.needs(f"UIAutomationClient.{name}")
    globals()[name] = it = type(name, (IUnknown,), dict(__module__=__name__)); return it
