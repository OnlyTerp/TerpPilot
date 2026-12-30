"""Python's own door to a few calls of Windows. Loading it is fine anywhere, using it needs Windows."""
import windows

CreateFile, CloseHandle, CreateJunction, GetCurrentProcess, OpenProcess, WaitForSingleObject = (windows.only("_winapi." + x) for x in "CreateFile CloseHandle CreateJunction GetCurrentProcess OpenProcess WaitForSingleObject".split())
