"""Asks another program, or Windows itself, for one of its objects."""
import windows

CreateObject, GetActiveObject, CoGetObject, GetEvents, PumpEvents = (windows.only("comtypes.client." + x) for x in "CreateObject GetActiveObject CoGetObject GetEvents PumpEvents".split())


def GetModule(what):
    """Only the one for accessibility, whose names are in comtypes.gen here."""
    if str(what).lower() != "uiautomationcore.dll": raise windows.needs(f"comtypes.client.GetModule {what}")
    from comtypes.gen import UIAutomationClient; return UIAutomationClient
