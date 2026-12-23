"""Which pack formats this TobyMap reads and uses rightly, in plain lines (Phase 6, Part 2, section 2).

    .venv\\Scripts\\python.exe tools\\check_release.py

It runs the release tests, tests/release, then says for each format whether its sample packs load and whether the
answers from them are right. The release notes take their list of formats from it. packaging/build.ps1 runs it and
refuses to build unless it gives 0.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def formats() -> tuple[list[str], list[int]]:
    """The report's lines, and the formats that load and answer rightly."""
    from mapcore.packs import pack
    from tests.release import answers
    from tests.release.test_pack_formats import FOLDER, FORMATS

    lines, good = [], []
    for number in FORMATS:
        try:
            for kind in answers.KINDS:
                with pack.Pack(FOLDER / f"format-{number}-{kind}.pack", check_app=False):
                    pass
        except Exception as error:   # any fault at all is what the report is for
            lines.append(f"Format {number}: its sample packs do not load. {type(error).__name__}: {error}")
            continue
        try:
            want = json.loads((FOLDER / f"format-{number}-answers.json").read_text(encoding="utf-8"))
            got = answers.of_format(FOLDER, number)
        except Exception as error:
            lines.append(f"Format {number}: loads, but its answers could not be had. {type(error).__name__}: {error}")
            continue
        wrong = [q for q in want if got.get(q) != want[q]]
        lines.append(f"Format {number}: loads. " + (f"{len(want)} answers, all right." if not wrong else
                     f"{len(wrong)} of {len(want)} answers are wrong: {'; '.join(wrong)}."))
        if not wrong:
            good.append(number)
    return lines, good


def main() -> int:
    import mapcore

    ran = subprocess.run([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests" / "release")], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines, good = formats()
    for line in lines:
        print(line)
    if ran.returncode:
        print(ran.stdout[-3000:])
        print("The release tests failed, so this TobyMap is not ready to release.")
        return 1
    print("The release tests passed.")
    words = " and ".join(filter(None, [", ".join(map(str, good[:-1])), str(good[-1])]))
    print(f"TobyMap {mapcore.version()} reads pack format{'s' if len(good) != 1 else ''} {words}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
