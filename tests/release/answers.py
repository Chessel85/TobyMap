"""What TobyMap answers from each sample pack: the expected answers of the release tests (Phase 6, Part 2, section 2).

Each answer is a question in words with what TobyMap says or gives, in order, so a pack that loads but is read wrongly
is caught. of_format gives them all for one format's samples. The answers file beside the samples holds what they were
when the format was made; tests/release/test_pack_formats.py compares.

An answer follows the pack's meaning, not the application's wording alone: when TobyMap's words change on purpose, the
answers of every format change with them, in the same commit, and the changes are read before they are kept.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from mapcore.packs import pack
from mapcore.session import MapSession

WINCHESTER = {"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 1000}
PLACES = {"Hampshire": (51.06, -1.31), "the Isle of Wight": (50.69, -1.3), "Cayenne": (4.93, -52.33),
          "Honolulu": (21.31, -157.86), "Paris": (48.85, 2.35), "the English Channel": (50.3, -1.0)}
TOWN = {"lat": 50.795, "lon": -1.52, "zoom_m": 1000, "step_m": 100}


def _said(response) -> list[str]:
    out = [a["text"] for a in response.announcements]
    if response.voice is not None and response.voice["text"] not in out:
        out.append(response.voice["text"])
    return out


def _session(path: Path, state: dict) -> MapSession:
    # Opened without the check on the TobyMap version, which the format's table answers for (mapcore.packs.formats).
    s = MapSession(packs=[pack.Pack(path, check_app=False)], saved_state=dict(state))
    s.start()
    return s


def _panel(s) -> dict[str, list[str]]:
    groups = s.panel(open=[g["id"] for g in s.panel()])
    return {g["id"]: [i.get("label", "") for i in g["items"]] for g in groups if g["items"]}


def _drawn(s, zoom_m: float) -> dict:
    """The drawing's shape list at a scale, as counts and a check on its coordinates to about 10 metres."""
    import numpy as np

    s._go_to(s.world.lat, s.world.lon, zoom_m, None)
    f = s.scene(800, 600)
    coords = np.round(np.asarray(f["coords"], dtype=np.float64).reshape(-1, 2), 0)
    return {"areas": len(f["shape_area"]), "lines": len(f["line_area"]), "places": len(f["marker_area"]),
            "corners": len(coords), "middle of the corners": [round(float(v)) for v in coords.mean(axis=0)]
            if len(coords) else []}


def _contents(p: pack.Pack) -> dict:
    """The records' own answers: every feature, relationship and thing held, as counts and a check on the whole."""
    features = [p.feature(n) for n in range(p.feature_count)]
    check = hashlib.sha256()
    for f in features:
        check.update(json.dumps([f, p.relationships(f["id"]), p.crossings(f["id"])], sort_keys=True,
                                ensure_ascii=False).encode("utf-8"))
    t = p.table()
    return {"features": len(features), "layers": [layer["id"] for layer in p.layers],
            "with relationships": sum(1 for f in features if p.relationships(f["id"])),
            "with crossings": sum(1 for f in features if p.crossings(f["id"])),
            "the table's first features": [t.ids[n] for n in range(min(5, t.count))],
            "features, relationships and crossings, all together": check.hexdigest(),
            "sources": [s["name"] for s in p.manifest["sources"]]}


def of_world(path: Path) -> dict:
    s = _session(path, WINCHESTER)
    try:
        out = {"contents": _contents(s.store.packs[0])}
        for name, (lat, lon) in PLACES.items():
            s._go_to(lat, lon, None, None)
            s.areas = s._here()
            out[f"where am I, in {name}"] = _said(s.run("where.am_i"))
        for text in ("Paris", "isle", "Sao Paulo", "hamp"):
            out[f"search for {text}"] = [f.description for f in s.store.search(text)][:12]
        s._go_to(*PLACES["Hampshire"], 25000, None)
        s.areas = s._here()
        s.run("panel.select", item="osm:r172799")
        out["details"] = s.details().splitlines()
        out["information panel"] = _panel(s)
        tree = s.store.tree_children("world") if hasattr(s.store, "tree_children") else None
        if tree is not None:
            out["world tree"] = [str(getattr(a, "name", a)) for a in tree]
        for zoom in (25000, 2500000):
            out[f"drawing at {zoom // 1000} km"] = _drawn(s, zoom)
        return out
    finally:
        s.store.close()


def of_region(path: Path) -> dict:
    s = _session(path, dict(WINCHESTER, lat=51.0605, lon=-1.3135, zoom_m=1000, step_m=100))
    try:
        out = {"contents": _contents(s.store.packs[0]), "coverage": s.store.packs[0].manifest["coverage"],
               "where am I": _said(s.run("where.am_i")), "information panel": _panel(s)}
        for text in ("high street", "church", "park"):
            out[f"search for {text}"] = [f.description for f in s.store.search(text)][:12]
        for zoom in (500, 10000):
            out[f"drawing at {zoom} m"] = _drawn(s, zoom)
        return out
    finally:
        s.store.close()


def of_network(path: Path) -> dict:
    s = _session(path, TOWN)
    try:
        nets, p = s.store.network, s.store.packs[0]
        links = {}
        for x, y in p.network_tiles("roads"):
            rec = nets._record(0, "roads", x, y)
            for number in rec.links.tolist():
                links.setdefault(number, nets.link_near(0, "roads", number, x, y))
        out = {"contents": _contents(p), "network types": p.network_types(),
               "roads": [[k.name, round(k.length_m)] for _n, k in sorted(links.items())]}
        beech = next(k for k in links.values() if k.name == "Beech Road")
        s._go_to(*beech.point_at(80), None, None)
        s.set_current_feature(beech.feature)
        out["network mode on Beech Road"] = _said(s.run("network.toggle"))
        for n in range(1, 4):
            out[f"network move {n}, ahead"] = _said(s.run("move.north"))
        return out
    finally:
        s.store.close()


def of_records(path: Path) -> dict:
    """The small pack that holds the kinds of record the others have none of."""
    with pack.Pack(path, check_app=False) as p:
        t = p.table()
        shown = t.shown_from
        return {"contents": _contents(p),
                "crossings of test:regions:1": p.crossings("test:regions:1"),
                "crossings of test:regions:2": p.crossings("test:regions:2"),
                "shown from": [None if v != v or v == float("inf") else float(v)
                               for v in (shown[p.feature_number(f"test:regions:{k}")] for k in (1, 2, 3))]}


KINDS = {"world": of_world, "region": of_region, "network": of_network, "records": of_records}


def of_format(folder: Path, number: int) -> dict:
    """Every answer of a format's samples, as plain data that JSON holds unchanged."""
    out = {}
    for kind, answer in KINDS.items():
        for question, got in answer(folder / f"format-{number}-{kind}.pack").items():
            out[f"{kind}: {question}"] = got
    return json.loads(json.dumps(out, ensure_ascii=False))
