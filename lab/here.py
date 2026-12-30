"""Where the tests are, and where they may write."""
import faulthandler
import os
import sys
import tempfile
from pathlib import Path

import testpc

LAB = Path(__file__).resolve().parent.as_posix()
ROOT = (Path(LAB).parent / "src").as_posix()          # the program
SCRATCH = (Path(tempfile.gettempdir()) / "terppilot-lab").as_posix()
Path(SCRATCH).mkdir(exist_ok=True)
testpc.guard()
if os.environ.get("LAB_STUCK") and not sys.argv[0].endswith(("aside.py", "hidden.py")):
    faulthandler.dump_traceback_later(int(os.environ["LAB_STUCK"]))        # a test that hangs says where each part of it stands
