"""Stage "named-centres": each area's named centre and admin centre, from OpenStreetMap (P6-T13a, DP313, AD-21).

For every area of the stage before whose identifier is an OpenStreetMap relation ("osm:r..."), the relation's
members with the role "label" (its named centre) and "admin_centre" (its admin centre), each a point with the name
OpenStreetMap gives it, if any. They go into the area's record as named_centre and admin_centre, each
{"point": [lon, lat], "name": ...}; the writing stage then gives the area its centre by the PO's rule
(pack_write.centre_and_rule) and keeps both in the pack for Details. Nothing else changes: the shapes and the
relationships stage's file are passed on as they are.

It goes just before the writing stage, so a pack built before it needs only this stage and the writing stage again,
not the whole build.

Settings:

* source: the planet file's source key, planet; or a sample file, a JSON object of relation identifier to
  {"named_centre": ..., "admin_centre": ...}, for the test packs (the raw samples hold no relation members).
* queries: the kinds of area whose relations are looked at, in the query language of osm_source; by default
  every area with a boundary tag or a place tag, which is where OpenStreetMap gives these roles. Only relations
  whose identifier is one of the pack's areas are kept.
* world_level: in a pack with no coverage stage, the world, the tile level whose pack tiles are the reading boxes
  (3, so 64 boxes, by default).

The planet file is read in its own short-lived process (osm_source.run_reading), one reading box at a time.
"""
from __future__ import annotations

import json
from pathlib import Path

from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.stages import osm_source

REL_FILE = "relationships.json"   # the relationships stage's file, passed on unchanged for the writing stage
REPORT = "named centres.json"
QUERIES = ["a[boundary]", "a[place]"]
WORLD_LEVEL = 3
ROLES = {"label": "named_centre", "admin_centre": "admin_centre"}


def run(ctx) -> None:
    index = features.read_index(ctx.previous)
    records = index["records"]
    wanted = sorted({r["id"] for r in records if str(r.get("id", "")).startswith("osm:r")})
    key = ctx.settings.get("source") or "planet"
    _source, path = ctx.source(key)
    if osm_source.is_planet(path):
        request = {"wanted": wanted, "queries": list(ctx.settings.get("queries") or QUERIES)}
        out = osm_source.run_reading(ctx, "named_centres", request, key,
                                     world_level=int(ctx.settings.get("world_level", WORLD_LEVEL)))
        found = load_found(out)
    else:
        found = read_sample(Path(path), set(wanted))
    counts = {"areas from relations": len(wanted), "named centres": 0, "admin centres": 0}
    for r in records:
        got = found.get(r.get("id"))
        if not got:
            continue
        for field in ROLES.values():
            if got.get(field):
                r[field] = got[field]
                counts[field.replace("_", " ") + "s"] += 1
    features.save_records(ctx.folder, records, ctx.previous, index["shapes"], ctx.claim)
    if (Path(ctx.previous) / REL_FILE).is_file():
        features.keep_file(Path(ctx.previous) / REL_FILE, ctx.claim(Path(ctx.folder) / REL_FILE))
    features.write_json(ctx.claim(Path(ctx.folder) / REPORT), counts)
    ctx.progress.line(f"Of {counts['areas from relations']:,} areas from OpenStreetMap relations, "
                      f"{counts['named centres']:,} have a named centre and {counts['admin centres']:,} an admin centre.")


def read_sample(path: Path, wanted: set[str]) -> dict:
    """The sample file's centres, for the pack's areas only."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise BuildStopped(f"The named centres sample {path} cannot be read: {error}") from error
    return {k: v for k, v in data.items() if k in wanted}


def load_found(out: Path) -> dict:
    """Every reading box's centres, the first found of each relation kept."""
    found: dict = {}
    for p in sorted(Path(out).glob("box-*.json")):
        for k, v in json.loads(p.read_text(encoding="utf-8")).items():
            found.setdefault(k, v)
    return found


def member_point(member) -> list[float] | None:
    """A node member's position, [lon, lat], from GeoDesk."""
    lon, lat = getattr(member, "lon", None), getattr(member, "lat", None)
    if lon is None or lat is None:
        return None
    return [round(float(lon), 7), round(float(lat), 7)]


def member_name(member) -> str | None:
    tags = dict(getattr(member, "tags", {}) or {})
    name = tags.get("name:en") or tags.get("name")
    return str(name) if name else None


def read_job(source, request: dict, out: Path) -> None:
    """In the reading process: for each reading box, the relations among the wanted areas, with their label and
    admin_centre members, saved as box-NNNN.json before the next box. Only a node member counts, the first of each
    role."""
    if not getattr(source, "planet", False):
        raise BuildStopped("The named centres are read from the planet file, or from a sample JSON file; the raw "
                           "samples hold no relation members.")
    gd = source._geodesk
    wanted = set(request["wanted"])
    claim = osm_source.claimer(request)
    query = osm_source.geodesk_query(", ".join(request["queries"]))
    seen: set[str] = set()
    for n, box in enumerate(request["reading_boxes"]):
        found: dict = {}
        sel = source.world(query)(gd.Box(west=box[0], south=box[1], east=box[2], north=box[3]))
        for f in sel:
            if f.is_node or f.is_way:
                continue
            oid = f"osm:r{f.id}"
            if oid in seen or oid not in wanted:
                continue
            seen.add(oid)
            got = {}
            for m in f.members:
                field = ROLES.get(getattr(m, "role", "") or "")
                if field is None or field in got or not m.is_node:
                    continue
                point = member_point(m)
                if point is not None:
                    got[field] = {"point": point, "name": member_name(m)}
            if got:
                found[oid] = got
        path = claim(Path(out) / f"box-{n:04d}.json")
        path.write_text(json.dumps(found, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        if (n + 1) % 16 == 0 or n + 1 == len(request["reading_boxes"]):
            print(f"Read {n + 1} of {len(request['reading_boxes'])} reading boxes, {len(seen):,} relations found.",
                  flush=True)
