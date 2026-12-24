"""AD-1: the core is shared and imports nothing from the shells or Qt."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_core_does_not_import_qt_or_shells():
    # In a subprocess: this test session may already have PySide6 loaded.
    code = (
        "import sys, mapcore\n"
        "bad = [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'desktop', 'shiboken6')]\n"
        "print(','.join(bad))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == ""


def test_core_source_never_names_a_shell():
    for path in (ROOT / "mapcore").rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "import PySide6" not in text and "from PySide6" not in text, path.name
        assert "from desktop" not in text and "import desktop" not in text, path.name


def test_version_is_read():
    import mapcore

    assert mapcore.version()[0].isdigit()


def test_no_test_replaces_a_constant_in_one_module_that_others_have_too():
    """P6-T64: a module that imports a constant has its own copy, so a test that replaced it in mapcore.session alone
    would test nothing once the code using it is in another file. The fixture replace_in_core does every copy."""
    import re

    for path in (ROOT / "tests").rglob("test_*.py"):
        text = path.read_text(encoding="utf-8")
        for name in re.findall(r"(?:from mapcore import session as|import mapcore\.session as) (\w+)", text):
            assert not re.search(rf"setattr\({name}, \"[A-Z]", text), f"{path.name}: use replace_in_core"
        assert not re.search(r"setattr\(\"mapcore\.session\.[A-Z]", text), f"{path.name}: use replace_in_core"


def test_the_parts_of_the_session_never_import_it():
    """P6-T64: MapSession takes in the classes of mapcore/parts, so a part that imported session.py would be a circle.
    And no two classes it takes in give the same method, or one would hide the other."""
    from collections import Counter

    from mapcore.session import MapSession

    for path in (ROOT / "mapcore" / "parts").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "import mapcore.session" not in text and "from mapcore.session" not in text, path.name
    given = Counter(name for c in MapSession.__mro__ if c.__module__.startswith("mapcore") for name in vars(c)
                    if not name.startswith("__"))
    assert [name for name, times in given.items() if times > 1] == []
