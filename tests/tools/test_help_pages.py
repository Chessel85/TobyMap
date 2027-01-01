"""The Help pages are made from docs/user, and are never out of date (P6-T114)."""
import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _tool():
    spec = importlib.util.spec_from_file_location("make_help_pages", REPO / "tools" / "make_help_pages.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pages_are_up_to_date():
    tool = _tool()
    for name in tool.PAGES:
        made = (REPO / "web" / "help" / f"{name}.html").read_text(encoding="utf-8")
        assert made == tool.page(name), f"{name}.html is out of date: run tools/make_help_pages.py"


def test_headings_lists_and_paragraphs():
    title, html = _tool().body('# A & B\n\nOne\ntwo.\n\n* x\n* y\n\n1. "z"\n## C\n')
    assert title == "A & B"
    assert html.split("\n") == ["<h1>A &amp; B</h1>", "<p>One two.</p>", "<ul>", "<li>x</li>", "<li>y</li>", "</ul>",
                                "<ol>", '<li>"z"</li>', "</ol>", "<h2>C</h2>"]


def test_the_licences_page_has_every_notice():
    html = (REPO / "web" / "help" / "licences.html").read_text(encoding="utf-8")
    assert "<h1>TobyMap third-party notices</h1>" in html
    for heading in ("Libraries in the desktop application", "Libraries in the web version", "Data", "The spatial voice"):
        assert f"<h2>{heading}</h2>" in html
    for name in ("PySide6", "Pyodide", "phonemizer.js", "ONNX Runtime Web", "OpenStreetMap", "HydroLAKES", "Wikidata"):
        assert name in html
    assert '<a href="https://github.com/Chessel85/TobyMap">https://github.com/Chessel85/TobyMap</a>.' in html


@pytest.mark.parametrize("line", ["a [link](x)", "**bold**", "  * nested", "| a | b |"])
def test_formatting_it_does_not_know_is_refused(line):
    with pytest.raises(ValueError):
        _tool().body(line)


def test_the_installer_and_the_website_carry_the_pages():
    assert '"web" / "help"' in (REPO / "packaging" / "tobymap.spec").read_text(encoding="utf-8")
    assert "help/getting-started.html" in (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
