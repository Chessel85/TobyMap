"""Announcement templates and wording (architecture 3.4)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from mapcore import load_yaml

from mapcore.names import hear

TEMPLATES_FILE = Path(__file__).resolve().parent / "templates.yaml"


@lru_cache(maxsize=1)
def templates() -> dict:
    return load_yaml(TEMPLATES_FILE.read_text(encoding="utf-8"))


def say(template: str, /, **values) -> str:
    """Fill a template. Dotted keys reach into groups: say("panel.within")."""
    node = templates()
    for part in template.split("."):
        node = node[part]
    if not values:
        return node
    hear(*values.values())   # a feature's name in another language, for the web page to mark (P3-T12b)
    return node.format(**values)


@lru_cache(maxsize=1)
def earcon_list() -> tuple[dict, ...]:
    """Every earcon: event, file name, label and meaning (SON-6, SON-8)."""
    return tuple(load_yaml((Path(__file__).resolve().parent / "earcons.yaml").read_text(encoding="utf-8")))
