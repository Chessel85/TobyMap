"""What the writer writes, as its record kinds and fields (Phase 6, Part 2, section 2, "When the format number goes
up"). tests/release/test_writer_shape.py compares it with what was agreed for the format, so a change to what a pack
holds cannot be made without the format number going up."""
from __future__ import annotations

import json

from mapcore.packs import formats, pack


def _type(value) -> str:
    return {bool: "true or false", int: "number", float: "number", str: "text", type(None): "none", list: "list",
            dict: "object"}[type(value)]


def _fields(into: dict, record: dict, before: str = "") -> None:
    for key, value in record.items():
        into.setdefault(before + key, set()).add(_type(value))


def of_packs(paths) -> dict:
    """The kinds of record in the packs, and the fields of each kind that is an object, with their types."""
    kinds: set[str] = set()
    out: dict[str, dict[str, set]] = {k: {} for k in
                                      ("manifest", "build", "coverage", "source", "drawing level", "layer", "table",
                                       "feature", "relationships", "network", "network type")}
    for path in paths:
        with pack.Pack(path, check_app=False) as p:
            kinds |= {formats.kind_of(k) for k in p.keys()}
            m = p.manifest
            _fields(out["manifest"], m)
            _fields(out["build"], m["build"])
            _fields(out["coverage"], m["coverage"])
            for source in m["sources"]:
                _fields(out["source"], source)
            for level in m["drawing_levels"]:
                _fields(out["drawing level"], level)
            for layer in p.layers:
                _fields(out["layer"], layer)
            _fields(out["table"], json.loads(p.get("table")))
            for n in range(p.feature_count):
                f = p.feature(n)
                _fields(out["feature"], f)
                _fields(out["relationships"], p.relationships(f["id"]))
            made = p.get_json("network")
            _fields(out["network"], made)
            for about in made["types"].values():
                _fields(out["network type"], about)
    return {"format": pack.FORMAT, "record kinds": sorted(kinds),
            **{name: {k: sorted(v) for k, v in sorted(fields.items())} for name, fields in out.items()}}
