"""Wait until a pack's build has finished, so that another can start after it.

    .venv\\Scripts\\python.exe tools\\wait_for_build.py world

It ends with 0 once the pack's build log holds its last line, "Time taken", and no build of that pack is running. A build
that is paused or has failed is not finished, so it goes on waiting for the build to be run again. Windows only.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def finished(log: Path) -> bool:
    """Whether the log is of a build that made its pack: the summary's last line is in it."""
    if not log.is_file():
        return False
    with log.open("rb") as f:
        f.seek(max(0, log.stat().st_size - 20_000))
        return b" Time taken: " in f.read()


def running(name: str) -> bool:
    ask = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ask], capture_output=True, text=True, check=True).stdout
    return any(f"mapdata build {name}" in " ".join(line.split()) for line in out.splitlines())


def main() -> int:
    from mapdata.paths import resolve_data_folder

    name = sys.argv[1]
    log = resolve_data_folder(None).output / name / f"{name} build log.txt"
    while not (finished(log) and not running(name)):
        time.sleep(30)
    print(f"The {name} build has finished.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
