"""Build a standalone executable with Nuitka."""

from __future__ import annotations

import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = PROJECT_ROOT / "pmx2vrm_gui" / "app.py"
DIST_DIR = PROJECT_ROOT / "dist"


def main() -> None:
    command = [
        "nuitka",
        "--standalone",
        "--enable-plugin=tk-inter",
        "--output-dir=%s" % DIST_DIR,
        str(ENTRYPOINT),
    ]
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
