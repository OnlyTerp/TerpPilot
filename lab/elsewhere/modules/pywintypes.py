"""The two mistakes that pywin32 raises, so they can be caught."""
import windows


class error(Exception):
    def __init__(self, winerror=0, funcname="", strerror=""): super().__init__(winerror, funcname, strerror); self.winerror, self.funcname, self.strerror = winerror, funcname, strerror


class com_error(Exception):
    def __init__(self, hresult=0, strerror="", excepinfo=None, argerror=None): super().__init__(hresult, strerror, excepinfo, argerror); self.hresult, self.strerror, self.excepinfo, self.argerror = hresult, strerror, excepinfo, argerror


Time, IID = windows.only("pywintypes.Time"), windows.only("pywintypes.IID")
