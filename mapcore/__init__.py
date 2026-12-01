"""mapcore: the shared TobyMap core (architecture AD-1).

It knows nothing about windows, browsers, speakers or screen readers, and must
import cleanly in Pyodide. It never imports PySide6 or any shell module.
"""
from __future__ import annotations

from pathlib import Path


def version() -> str:
    """The application version, from version.txt at the repository root.

    In Pyodide or a frozen build the file may be elsewhere, so "unknown" is
    returned rather than failing.
    """
    try:
        return (Path(__file__).resolve().parent.parent / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def load_yaml(text: str):
    """A YAML file's text read as the safe loader reads it, with the libyaml reader where PyYAML has it, about ten
    times as quick: the start reads eight YAML files (P4-T17r). Without it, as in Pyodide, the Python one; the two
    give the same values for TobyMap's files (tests/mapcore/test_start_up.py)."""
    import yaml

    loader = getattr(yaml, "CSafeLoader", None) if getattr(yaml, "__with_libyaml__", False) else None
    return yaml.load(text, Loader=loader or yaml.SafeLoader)
