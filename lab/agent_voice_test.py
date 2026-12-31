"""Exercise explicit local requests with isolated settings and no real transports."""
import testpc          # also when run as a file
import os
import sys
import tempfile
import unittest
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for key in ("USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA"):
            os.environ[key] = tmp
        os.environ.update(TERPPILOT_DATA=str(Path(tmp) / "data"), TERPPILOT_SETUP=str(Path(tmp) / "empty.toml"),
                          TERPPILOT_OUT=tmp, TERPPILOT_LAB="DirectVoice", HF_HUB_OFFLINE="1")
        tempfile.tempdir = tmp
        import addressed_test
        import agent_race_test
        import agent_wake_test
        import agent_status_test
        import origin_test
        import service_origin_test
        import agent_dispatch_test
        import trust_probe, trust_paths, trust_secrets

        groups = dict(requests=(addressed_test.Direct, addressed_test.Joined, agent_race_test.Race, agent_wake_test.Proof),
                      origin=(agent_status_test.Parity, agent_status_test.Routes, origin_test.Origin,
                              service_origin_test.Boundary, agent_dispatch_test.Dispatch,
                              trust_probe.Trust, trust_probe.Idle, trust_secrets.Secret,
                              trust_paths.Paths, trust_paths.Modes, trust_paths.Alone, trust_paths.Kept))
        classes = (cls for name in (sys.argv[1:] or groups) for cls in groups[name])
        suite = unittest.TestSuite(cls(name) for cls in classes for name in vars(cls) if name.startswith("test_"))
        return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(not main())
