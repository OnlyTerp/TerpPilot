"""Build the optional native Rust accelerator (`terp_cortex_native.dll/.so/.dylib`) into `src/`.

Zero external crate dependencies; compiles offline in ~2.5s with `target-cpu=native` LTO.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

CRATE_DIR = Path(__file__).resolve().parent
SRC_DIR = CRATE_DIR.parents[1] / "src"


def main() -> int:
    env = os.environ.copy()
    env.setdefault("RUSTFLAGS", "-C target-cpu=native")
    r = subprocess.run(["cargo", "build", "--release"], cwd=str(CRATE_DIR), env=env)
    if r.returncode != 0:
        return r.returncode
    meta = json.loads(
        subprocess.check_output(
            ["cargo", "metadata", "--format-version", "1", "--no-deps"],
            cwd=str(CRATE_DIR),
            text=True,
        )
    )
    rel_dir = Path(meta["target_directory"]) / "release"
    ext = ".dll" if sys.platform == "win32" else (".dylib" if sys.platform == "darwin" else ".so")
    prefix = "" if sys.platform == "win32" else "lib"
    built = rel_dir / f"{prefix}terp_cortex_native{ext}"
    if not built.is_file():
        print(f"ERROR: expected {built} not found", file=sys.stderr)
        return 1
    dst = SRC_DIR / built.name
    shutil.copy2(built, dst)
    print(f"Built & installed {dst} ({dst.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
