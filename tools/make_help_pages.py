"""Make the web pages of Help from docs/user (P6-T114): web/help/getting-started.html from getting-started.md.

The pages are kept in git and go out with both versions: the website serves web/help, and the installer copies it.
A test (tests/tools/test_help_pages.py) fails if a page is out of date. Only what the guides use is understood:
headings, paragraphs, and bullet and numbered lists of one level. Anything else is refused, never shown wrongly.

Usage: python tools/make_help_pages.py [--check]
With --check nothing is written, and the exit code is 1 when a page is out of date.
"""
from __future__ import annotations

import argparse
import re
import sys
from html import escape
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "docs" / "user"
OUT = REPO / "web" / "help"
PAGES = ("getting-started",)

PAGE = """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<!-- Made by tools/make_help_pages.py from docs/user/{name}.md. Change that file, not this one. -->
<style>
:root {{ color-scheme: light dark; }}
body {{ font: 1.125rem/1.6 system-ui, sans-serif; max-width: 42rem; margin: 0 auto; padding: 1rem; }}
li {{ margin: 0.25rem 0; }}
</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""
HEADING = re.compile(r"(#{1,6}) (.+)")
BULLET = re.compile(r"\* (.+)")
NUMBERED = re.compile(r"\d+\. (.+)")
NOT_KNOWN = re.compile(r"^\s|^[-+>|]|```|`|\*\*|\]\(")


def body(text: str) -> tuple[str, str]:
    """The page's title, its first heading, and its HTML."""
    out, title, in_list, paragraph = [], "", None, []

    def end_paragraph():
        if paragraph:
            out.append("<p>" + " ".join(paragraph) + "</p>")
            paragraph.clear()

    def use_list(kind):
        nonlocal in_list
        if in_list != kind:
            if in_list:
                out.append(f"</{in_list}>")
            if kind:
                out.append(f"<{kind}>")
            in_list = kind

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line:
            end_paragraph()
            use_list(None)
            continue
        if NOT_KNOWN.search(line):
            raise ValueError(f"Line {number} uses formatting this tool does not know: {line}")
        heading, bullet, numbered = HEADING.fullmatch(line), BULLET.fullmatch(line), NUMBERED.fullmatch(line)
        if heading or bullet or numbered:
            end_paragraph()
        if heading:
            use_list(None)
            level, words = len(heading[1]), heading[2].strip()
            title = title or words
            out.append(f"<h{level}>{escape(words, quote=False)}</h{level}>")
        elif bullet or numbered:
            use_list("ul" if bullet else "ol")
            out.append(f"<li>{escape((bullet or numbered)[1], quote=False)}</li>")
        else:
            use_list(None)
            paragraph.append(escape(line, quote=False))
    end_paragraph()
    use_list(None)
    return title, "\n".join(out)


def page(name: str) -> str:
    title, html = body((SOURCE / f"{name}.md").read_text(encoding="utf-8"))
    return PAGE.format(title=escape(title), name=name, body=html)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    old = 0
    for name in PAGES:
        path, made = OUT / f"{name}.html", page(name)
        if path.is_file() and path.read_text(encoding="utf-8") == made:
            print(f"{path.name} is up to date.")
        elif args.check:
            old = 1
            print(f"{path.name} is out of date: run tools/make_help_pages.py")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(made, encoding="utf-8", newline="\n")
            print(f"{path.name} is made.")
    return old


if __name__ == "__main__":
    sys.exit(main())
