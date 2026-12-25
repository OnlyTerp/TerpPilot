"""The add-on in addons/ports: its own test, with a pretend PC. Nothing real is looked at, closed or ended.
    python lab/ports_test.py"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parents[1] / "addons" / "ports" / "test.py"), run_name="__main__")
