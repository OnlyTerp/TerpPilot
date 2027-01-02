"""Windows' own switch for notifications: Settings, System, Notifications. It is set like that switch sets it, and then Windows is asked whether it holds."""
import ctypes as c
import uuid
import winreg
from ctypes import wintypes as w

KEY, NAME = r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "ToastEnabled"
ANYBODY = "Windows.SystemToast.SecurityAndMaintenance"      # a sender every Windows has; the question needs one


def setting():
    """0 is off. 1, or None because nobody ever touched the switch, is on."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as k:
            return winreg.QueryValueEx(k, NAME)[0]
    except FileNotFoundError:
        return None


def put(value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, NAME)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_DWORD, value)


def off():
    """What Windows itself says: are notifications off for this user? It is ToastNotifier.Setting, which has no simpler way in from Python."""
    b, P = c.WinDLL("combase"), c.c_void_p
    b.WindowsCreateString.argtypes = [w.LPCWSTR, c.c_uint32, c.POINTER(P)]
    b.WindowsDeleteString.argtypes = [P]
    b.RoGetActivationFactory.argtypes = [P, c.c_char_p, c.POINTER(P)]

    def call(thing, n, *args):                  # the n-th function of a Windows object
        table = c.cast(thing, c.POINTER(c.POINTER(P)))[0]
        return c.WINFUNCTYPE(c.c_long, P, *map(type, args))(table[n])(thing, *args)
    texts, things, ours = [P(), P()], [P(), P()], b.RoInitialize(1) >= 0
    try:
        for t, h in zip(("Windows.UI.Notifications.ToastNotificationManager", ANYBODY), texts):
            b.WindowsCreateString(t, len(t), c.byref(h))
        answer = c.c_int(-1)
        return (b.RoGetActivationFactory(texts[0], uuid.UUID("50AC103F-D235-4598-BBEF-98FE4D1A3AD4").bytes_le, c.byref(things[0])) == 0
                and call(things[0], 7, texts[1], c.pointer(things[1])) == 0 and call(things[1], 8, c.pointer(answer)) == 0 and answer.value == 2)
    finally:
        for x in things:
            x and call(x, 2)                    # let go of it
        for h in texts:
            b.WindowsDeleteString(h)
        if ours:
            b.RoUninitialize()
