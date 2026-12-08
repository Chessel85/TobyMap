"""Stage "checks": look up the check places in the pack just written (P1-T4, DAT-3, DAT-14, LOC-6).

Each place in the places files named in the settings (tests/acceptance) is
looked up in the pack, as "where am I" will. A place passes when every name
it expects is among the areas found, and a place marked "sea" passes when
only seas and oceans are found.

A place may expect a name the pack does not hold at all, such as a county in
the base pack lite, which has none: that name is a check for regional packs,
and is listed as such. The place still passes or fails on the names the pack
does hold.

With a box in the settings, only the places inside it are looked up.

Three more checks are made when the settings ask for them (DAT-14, DAT-3):

* area_checks: each country named is compared with Wikidata's figures for its
  area. Each has name, wikidata_km2 (a list: the figures Wikidata gives, the
  preferred one first) and tolerance_pct. It passes when the pack's area is
  within the tolerance of any of the figures, and the report says which one
  it is nearest to, so the definition Wikidata uses for each is seen.
* line_180: along 179.999 east and 179.999 west, every quarter of a degree of
  latitude is in a country or a sea, and where both sides are land, the same
  area is on both sides; differences are listed. Also, no edge of any shape
  in the tiles beside the line jumps more than 180 degrees of longitude,
  which would be drawn across the globe. Edges along the line itself, such as
  Alaska's straight border, are not flagged.

With network_places, the places in those files are looked for in the pack's
network (P5-T1k, NAV-5, DMT-3), as network mode will find them:

* A junction: the junction nearest the place, within within_m (30 metres
  unless given), of the network type given (roads unless given), of the kind
  given (any unless given), whose links are named by every name in roads. It
  passes when it is found and has the number of ways given: its links, a
  dual carriageway's two carriageways counted as one way, as network mode
  offers them once.
* A mouth: kind mouth on the waterways, with waterway, the name of the river
  flowing in, and water, the name of the sea or lake it reaches.

A pack with no network has its network places listed as not checked, so a
pack built before its network stage is added still passes.

The stage keeps no pack of its own: the build takes the pack from the write
stage before it.
"""
from __future__ import annotations

import json
import time

import yaml

from mapdata.pipeline.build import pack_file_name
from mapdata.pipeline.errors import BuildStopped
from mapdata.pipeline.settings import REPO

# The layers a place marked "sea" may be in: territorial waters are sea (P4-T12), and a group of islands holds the
# sea between its islands (P4-T13b).
WATER_LAYERS = ("oceans", "seas", "territorial-waters", "island-groups")


def run(ctx) -> None:
    from mapdata.stages.lookup import Lookup, open_pack

    path = ctx.previous / pack_file_name(ctx.pack.name)
    if not path.is_file():
        raise BuildStopped("The checks stage must come straight after the write stage.")
    box = ctx.settings.get("box")
    pack = open_pack(path)
    names = set()
    for n in range(pack.manifest["features"]["count"]):
        f = pack.feature(n)
        names.update(v for v in (f.get("name"), f.get("local_name"), *(f.get("names") or {}).values()) if v)
    look = Lookup(pack)
    rows, passed, total, regional = [], 0, 0, 0
    try:
        for file in ctx.settings.get("places") or []:
            places = yaml.safe_load((REPO / file).read_text(encoding="utf-8"))["places"]
            for p in places:
                if box and not (box[0] <= p["lon"] <= box[2] and box[1] <= p["lat"] <= box[3]):
                    continue
                t = time.perf_counter()
                found = look.at(p["lon"], p["lat"])
                ms = (time.perf_counter() - t) * 1000
                heard = [f["name"] for f in found]
                known = set(heard) | {f.get("local_name") for f in found}
                missing_from_pack = []
                if p.get("sea"):
                    ok = bool(found) and all(f["layer"] in WATER_LAYERS for f in found)
                    expect = "a sea"
                else:
                    wanted = [n for n in p["includes"] if n in names]
                    missing_from_pack = [n for n in p["includes"] if n not in names]
                    ok = bool(wanted) and all(n in known for n in wanted)
                    expect = ", ".join(wanted) or "nothing this pack holds"
                total += 1
                passed += ok
                line = (f"{'PASS' if ok else 'FAIL'} {p['name']}: found {', '.join(heard) or 'nothing'}. "
                        f"Expected {expect}.")
                if missing_from_pack:
                    regional += 1
                    line += (f" For regional packs: {', '.join(missing_from_pack)}, as this pack has no layer "
                             "holding them.")
                ctx.progress.log(line + f" ({ms:.0f} ms)")
                rows.append({"place": p["name"], "passed": bool(ok), "found": heard, "file": file,
                             "regional": missing_from_pack})
        extra = []
        if ctx.settings.get("area_checks"):
            extra += area_checks(ctx, pack)
        if ctx.settings.get("line_180"):
            extra += line_180(ctx, pack, look)
        network = network_checks(ctx, pack, box) if ctx.settings.get("network_places") else []
    finally:
        pack.close()
    for r in rows:
        if not r["passed"]:
            ctx.progress.always(f"Check place failed: {r['place']}: found {', '.join(r['found']) or 'nothing'}.")
    ctx.progress.line(f"Check places: {passed} of {total} passed. {regional} of them also name a county or other "
                      "area this pack does not hold, which is left as a check for regional packs.")
    failed = [e for e in extra if not e["passed"]]
    for e in extra:
        ctx.progress.line(f"{'PASS' if e['passed'] else 'FAIL'} {e['check']}: {e['text']}")
    ctx.progress.line(f"Other checks: {len(extra) - len(failed)} of {len(extra)} passed.")
    if ctx.settings.get("network_places"):
        say_network_checks(ctx, network)
    ctx.claim(ctx.folder / "checks.json").write_text(json.dumps({"passed": passed, "total": total, "places": rows,
                                                                 "other": extra, "network": network},
                                                                indent=1, ensure_ascii=False),
                                                     encoding="utf-8", newline="\n")


def area_checks(ctx, pack) -> list[dict]:
    """Each named country's area against Wikidata's figures (DAT-14)."""
    wanted = {c["name"]: c for c in ctx.settings["area_checks"]}
    found: dict[str, float] = {}
    for n in range(pack.manifest["features"]["count"]):
        f = pack.feature(n)
        if f.get("layer") == "countries" and f.get("name") in wanted:
            found[f["name"]] = found.get(f["name"], 0.0) + float(f.get("area_km2") or 0)
    out = []
    for name, c in wanted.items():
        if name not in found:
            out.append({"check": f"Area of {name}", "passed": False, "text": "the pack has no such country."})
            continue
        figures = list(c["wikidata_km2"])
        nearest = min(figures, key=lambda v: abs(found[name] - v))
        diff = (found[name] - nearest) / nearest * 100
        ok = abs(diff) <= float(c.get("tolerance_pct", 5))
        out.append({"check": f"Area of {name}", "passed": ok,
                    "text": f"{found[name]:,.0f} km2 in the pack; nearest Wikidata figure {nearest:,.0f} km2 "
                            f"({diff:+.1f}%); Wikidata gives {', '.join(f'{v:,.0f}' for v in figures)}. "
                            + (c.get("note") or "")})
    return out


NETWORK_WITHIN_M = 30   # how far from a network check place its junction may be, unless the place says
KIND_WORDS = {"junction": "a junction", "dead end": "a dead end", "name change point": "a name change point",
              "edge point": "an edge point", "roundabout": "a roundabout", "mini roundabout": "a mini roundabout",
              "merged": "a merged junction", "confluence": "a confluence", "mouth": "a mouth",
              "tripoint": "a tripoint"}


def network_checks(ctx, pack, box=None) -> list[dict]:
    """Each place of the files in network_places looked for in the pack's network (P5-T1k): a row for each, with
    "result" passed, failed or not checked, and "text", what was found."""
    out = []
    for file in ctx.settings.get("network_places") or []:
        for p in yaml.safe_load((REPO / file).read_text(encoding="utf-8"))["places"]:
            if box and not (box[0] <= p["lon"] <= box[2] and box[1] <= p["lat"] <= box[3]):
                continue
            network_type = p.get("network", "roads")
            row = {"place": p["name"], "file": file, "network": network_type}
            if not pack.has_network:
                out.append({**row, "result": "not checked", "passed": None, "text": "this pack has no network."})
                continue
            if network_type not in pack.network_types():
                out.append({**row, "result": "failed", "passed": False,
                            "text": f"this pack has no {network_type} network."})
                continue
            ok, text = network_place(pack, network_type, p)
            out.append({**row, "result": "passed" if ok else "failed", "passed": ok, "text": text})
    return out


def say_network_checks(ctx, rows: list[dict]) -> None:
    for r in rows:
        word = {"passed": "PASS", "failed": "FAIL"}.get(r["result"], "NOT CHECKED")
        ctx.progress.line(f"{word} network place {r['place']}: {r['text']}")
    passed = sum(1 for r in rows if r["result"] == "passed")
    unchecked = sum(1 for r in rows if r["result"] == "not checked")
    line = f"Network check places: {passed} of {len(rows) - unchecked} passed."
    if unchecked:
        line += f" {unchecked} not checked, as this pack has no network."
    ctx.progress.line(line)


def junctions_near(pack, network_type: str, lon: float, lat: float, within_m: float) -> list[dict]:
    """The junctions of a network type within within_m of a point, nearest first: for each, its distance in metres,
    kind, ways (its links, a pair of carriageways counted once), the words of its links (number, then name), the
    words of the links flowing in, and the name of the water a mouth reaches."""
    import math

    import numpy as np

    from mapcore.packs import network

    about = pack.network()
    level = about["tile_level"]
    kinds = about["types"][network_type]["junction_kinds"]
    dlat = within_m / 111_320.0
    dlon = dlat / max(math.cos(math.radians(lat)), 0.01)
    x0, y0 = network.tile_of_units(round((lon - dlon) * network.SCALE), round((lat - dlat) * network.SCALE), level)
    x1, y1 = network.tile_of_units(round((lon + dlon) * network.SCALE), round((lat + dlat) * network.SCALE), level)
    found = []
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            t = pack.network_tile(network_type, tx, ty)
            if t is None or not t.junctions:
                continue
            jx = t["junction_x"].astype(float) / network.SCALE
            jy = t["junction_y"].astype(float) / network.SCALE
            metres = np.hypot((jx - lon) * 111_320.0 * math.cos(math.radians(lat)), (jy - lat) * 111_320.0)
            row_of = {int(n): i for i, n in enumerate(t["link_number"].tolist())}
            for j in np.flatnonzero(metres <= within_m).tolist():
                found.append(_junction(pack, t, j, float(metres[j]), kinds, row_of))
    return sorted(found, key=lambda f: f["metres"])


def _junction(pack, t, j: int, metres: float, kinds: list[str], row_of: dict[int, int]) -> dict:
    def words(row: int) -> str:
        ref, name = t.name(int(t["link_ref"][row])), t.name(int(t["link_name"][row]))
        return ", ".join(v for v in (ref, name) if v)

    signed = t.links_at(j)
    rows = [row_of[abs(s)] for s in signed]
    classes = pack.network()["types"][t.network_type]["classes"]
    by_class = {}   # the ways of each class, a pair of carriageways counted once (P5-T1l)
    for cls in {int(t["link_class"][r]) for r in rows}:
        mine = [s for s, r in zip(signed, rows) if int(t["link_class"][r]) == cls]
        numbers = {abs(s) for s in mine}
        by_class[classes[cls]] = len(mine) - sum(1 for s in mine
                                                 if int(t["link_partner"][row_of[abs(s)]]) in numbers) // 2
    ways = sum(by_class.values())
    names = set()
    for row in rows:
        for v in (t.name(int(t["link_ref"][row])), t.name(int(t["link_name"][row]))):
            if v:
                names.add(v)
    water = ""
    fid = t.feature(int(t["junction_water"][j]))
    if fid:
        f = pack.feature_by_id(fid)
        water = (f or {}).get("name") or fid
    return {"metres": metres, "kind": kinds[int(t["junction_kind"][j])], "ways": ways, "ways_by_class": by_class,
            "links": [words(r) for r in rows], "names": names,
            "flowing_in": [words(row_of[-s]) for s in signed if s < 0], "water": water}


def network_place(pack, network_type: str, p: dict) -> tuple[bool, str]:
    """Whether one network check place passes, and what was found, in a sentence."""
    within = float(p.get("within_m", NETWORK_WITHIN_M))
    found = junctions_near(pack, network_type, float(p["lon"]), float(p["lat"]), within)
    kind = p.get("kind")
    wanted = list(p.get("roads") or [])
    waterway = p.get("waterway")

    def fits(j: dict) -> bool:
        if kind and j["kind"] != kind:
            return False
        if waterway and not any(waterway in w.split(", ") for w in j["flowing_in"]):
            return False
        return all(n in j["names"] for n in wanted)

    def said(j: dict) -> str:
        kind_words = KIND_WORDS.get(j["kind"], j["kind"])
        what = (f"{kind_words} {j['metres']:.0f} metres away with {j['ways']} "
                f"{'way' if j['ways'] == 1 else 'ways'}")
        if len(j["ways_by_class"]) > 1:   # such as "(5 road, 2 path)" where classes meet (P5-T1l)
            what += f" ({', '.join(f'{n} {c}' for c, n in sorted(j['ways_by_class'].items()))})"
        what += f", its links {', '.join(j['links'])}"
        return what + (f", reaching {j['water']}" if j["water"] else "")

    good = [j for j in found if fits(j)]
    looked_for = " and ".join(([kind] if kind else []) + ([f"{waterway} flowing in"] if waterway else [])
                              + ([", ".join(wanted)] if wanted else [])) or "any junction"
    if not good:
        near = f" The nearest is {said(found[0])}." if found else " There is no junction there."
        return False, f"no junction within {within:g} metres with {looked_for}.{near}"
    j = good[0]
    problems = []
    if "ways" in p:
        # classes, such as [road], counts only the ways of those classes, as network mode with paths hidden offers
        # them; a footpath crossing at a road junction is then not a way (P5-T1l).
        only = p.get("classes")
        ways = sum(n for c, n in j["ways_by_class"].items() if not only or c in only)
        if ways != int(p["ways"]):
            problems.append(f"expected {p['ways']} ways" + (f" of the classes {', '.join(only)}, found {ways}"
                                                             if only else ""))
    if p.get("water") and j["water"] != p["water"]:
        problems.append(f"expected it to reach {p['water']}")
    return not problems, f"found {said(j)}." + (f" Wrong: {'; '.join(problems)}." if problems else "")


def line_180(ctx, pack, look) -> list[dict]:
    """Both sides of the 180 degree line are named and agree, and no edge jumps across the globe (DAT-14)."""
    import numpy as np

    from mapcore.packs import coords, tiles

    empty, differ = [], []
    for lat in np.arange(-89.75, 90, 0.25):
        east = look.at(179.999, float(lat))
        west = look.at(-179.999, float(lat))
        if not east or not west:
            empty.append(float(lat))
            continue
        e = {(f["layer"], f["name"]) for f in east}
        w = {(f["layer"], f["name"]) for f in west}
        if e != w:
            differ.append((float(lat), sorted(x[1] for x in e - w), sorted(x[1] for x in w - e)))
    out = [{"check": "Both sides of the 180 degree line named", "passed": not empty,
            "text": "every quarter of a degree of latitude is in a country or a sea on both sides." if not empty
            else f"{len(empty)} latitudes have nothing on one side, such as {empty[0]:.2f}."}]
    land = [d for d in differ if d[1] or d[2]]
    for lat, a, b in land[:20]:
        ctx.progress.log(f"Different areas either side of the 180 degree line at {lat:.2f}: east side only "
                         f"{', '.join(a) or 'none'}; west side only {', '.join(b) or 'none'}.")
    ctx.progress.line(f"At the 180 degree line, {len(land)} of 720 latitudes have an area on one side and not the "
                      "other (a border or a coast that meets the line). The log lists up to 20.")
    jumps = 0
    looked = 0
    for key in pack.keys():
        if not key.startswith("tile/"):
            continue
        level, x, _y = (int(v) for v in key.split("/")[1:])
        if x not in (0, 2 ** level - 1):
            continue
        for e in pack.tile(level, x, _y):
            if e.kind != tiles.COMPACT:
                continue
            geom = coords.to_shape(e.data)
            for ring in coords_rings(geom):
                dx = np.abs(np.diff(ring[:, 0]))
                jumps += int((dx > 180).sum())
                looked += len(dx)
    out.append({"check": "No edge across the globe at the 180 degree line", "passed": jumps == 0,
                "text": f"{looked:,} edges in the tiles beside the line looked at; {jumps} jump more than 180 degrees."})
    return out


def coords_rings(geom):
    import shapely

    for poly in shapely.get_parts(geom):
        yield shapely.get_coordinates(poly.exterior)
        for hole in poly.interiors:
            yield shapely.get_coordinates(hole)
