"""The pack formats: which TobyMap release first read each, and what a pack in format 6 always holds (Phase 6, Part 2,
sections 2 and 4; PCK-5, NFR-4). docs/developer/pack-format.md says what each record and member means, and when the
format number goes up: for any change to what a pack holds or means.
"""
from __future__ import annotations

# The TobyMap version that first read each format. A pack's "from" version, in its manifest and in the catalogue, is
# worked out from this table; nobody types it.
FIRST_READ = {5: "2026.1.0", 6: "2026.2.0"}


def app_versions(number: int) -> dict:
    """The TobyMap versions a pack in a format works with, as its manifest and the catalogue say them."""
    return {"from": FIRST_READ[number]}


# Every kind of record the writer writes. A kind is a record's name up to its first "/", but the feature table's
# records are each a kind of their own. The first are single records, always there. The others are numbered, and a pack
# may have none of them: the manifest's "records" says how many of each there are, so one missing is always known.
TABLE = ("table", "table/boxes", "table/widths", "table/layers", "table/ids", "table/id_lengths", "table/points",
         "table/shown_from")
SINGLE = ("manifest", "attribution", "licence", "layers", "tree", "network") + TABLE
NUMBERED = ("features", "relations", "crossings", "holds", "searchl", "searchw", "networks", "tile", "draw")
KINDS = SINGLE + NUMBERED

# The manifest's members, all always there. The builder gives the first; the writer adds the others.
GIVEN = ("name", "title", "description", "whats_new", "version", "coverage", "sources", "drawing_levels", "tiers",
         "islands_in_water", "build")
ADDED = ("app_versions", "format", "data_date", "layers", "tile_levels", "coordinates", "features", "limits", "search",
         "network", "records")
MANIFEST = GIVEN + ADDED
# The build record (section 3): how the pack was made.
BUILD = ("written", "commit", "uncommitted", "tobymap_version", "settings", "matched_with")


def kind_of(key: str) -> str:
    """The kind of a record, from its name. A network type's records, network/roads/..., are of the kind networks."""
    if key in SINGLE:
        return key
    first = key.partition("/")[0]
    return "networks" if first == "network" else first


def counts(keys) -> dict[str, int]:
    """How many records there are of each numbered kind, those with none given 0."""
    out = dict.fromkeys(NUMBERED, 0)
    for key in keys:
        kind = kind_of(key)
        if kind in out:
            out[kind] += 1
    return out


def missing_single(manifest: dict, directory) -> list[str]:
    """The single records and manifest members a format 6 pack lacks: quick, so it is done each time a pack is
    opened."""
    return ([k for k in SINGLE if k not in directory] + [f"manifest, {k}" for k in MANIFEST if k not in manifest])


def missing(manifest: dict, directory) -> list[str]:
    """Everything a format 6 pack ought to hold and does not, in words; empty when all is there. It counts every
    record, so it is for the builder's check after writing, not for opening a pack."""
    out = missing_single(manifest, directory)
    out += [f"manifest, build, {k}" for k in BUILD if k not in (manifest.get("build") or {})]
    # A trial pack built from a box covers no pack tiles, and says only that it is a region (pack-format.md).
    coverage, of_tiles = manifest.get("coverage") or {}, ("region", "tile_level", "tiles", "layers")
    if any(k in coverage for k in of_tiles):
        out += [f"manifest, coverage, {k}" for k in of_tiles if k not in coverage]
    said, found = manifest.get("records") or {}, counts(directory)
    out += [f"{k} records: {said.get(k, 'no number')} said and {found[k]} found" for k in NUMBERED
            if said.get(k) != found[k]]
    unknown = sorted({kind_of(k) for k in directory} - set(KINDS))
    return out + [f"records of a kind format 6 does not have: {k}" for k in unknown]
