"""Pack format 5 (and reading formats 2 to 4): the writer and the reader (AD-5, architecture 6.2, PCK-5, DAT-9, NFR-4).

The specification is docs/developer/pack-format.md. In short:

* A 40-byte header: b"TOBYPACK", the format number (4), flags, reserved,
  where the directory starts and its length, the directory's check number,
  and the header's own check number.
* The records, one after another, each compressed with zlib.
* The directory: zlib-compressed JSON naming every record, with where it
  starts, its length and its check number.

A check number is the CRC-32 of a record's stored bytes, so a damaged record
is found when it is read, and the rest of the pack can still be used (NFR-4).
The checksum of the whole file is SHA-256, kept beside it in a .sha256 file
and later in the catalogue (PCK-5).

Format 5 adds the compact feature table (table.py, P4-T3f, DP225): the store reads it as a few records in place
of every feature record, and feature records are then read a group at a time as needed, the last GROUPS_KEPT
groups and the last FEATURES_KEPT records asked for kept. A pack of format 4 or before has no table, and the store
makes it from the feature records as before, without keeping them.

Format 1 was the spike S2 pack. It is no longer read: a file with that
number is not a TobyMap pack.

The reader needs only the Python standard library and a byte source
(source.py), so it runs unchanged in the browser.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
import re
import struct
import threading
import zlib
from collections import OrderedDict
from pathlib import Path

import numpy as np

from mapcore import memory
from mapcore.describe import say
from mapcore.packs import coords, formats, network, table, tiles
from mapcore.packs.source import FileSource

MAGIC = b"TOBYPACK"
FORMAT = 6          # written: every part always there, with the build record (Phase 6, Part 2; pack-format.md)
OLDEST_FORMAT = 5   # read: format 5 may lack the network, the crossings, the word list and the scales shown from
_HEADER = struct.Struct("<8sHHIQQII")
HEADER_SIZE = _HEADER.size  # 40
GROUP_SIZE = 256  # feature records per group, on average
SEARCH_KEPT = 32  # search records kept after reading (P3-T8b)
GROUPS_KEPT = 64   # feature groups kept after reading, the least recently used let go first (P4-T3f): about 256
                   # records each, so some tens of MB at most, where keeping every group read took 10.4 GB for England
NETWORK_KEPT = 300   # network records kept after reading (P5-T1i, design 6.3): the last few hundred
NUMBERS_KEPT = 200_000   # identifiers' feature numbers kept (P4-T17q): about 30 MB at most
FEATURES_KEPT = 50_000   # feature records kept one by one, the least recently used let go first (P4-T3f): the
                         # features of the views and places lately asked about, whose groups are scattered

# What a feature record must hold in Phase 1 (architecture 6.4).
FEATURE_FIELDS = ("id", "source", "layer", "type", "names", "rank", "area_km2", "bbox", "width_km",
                  "colour", "point", "parents")
# The notice the ODbL asks a database to carry (ODbL section 4.3).
ODBL_NOTICE = (
    "This TobyMap pack is made available under the Open Database License: "
    "http://opendatacommons.org/licenses/odbl/1.0/. Any rights in individual contents of the database "
    "are licensed under the Database Contents License: http://opendatacommons.org/licenses/dbcl/1.0/\n"
)


# Errors --------------------------------------------------------------------

class PackError(Exception):
    """A pack that cannot be used, or a record that cannot be read.

    The message comes from the templates (packs.<template>), so the
    application can show or speak it as it is.
    """

    template = "packs.not_a_pack"

    def __init__(self, pack: str, **values):
        self.pack = pack
        self.values = values
        super().__init__(say(self.template, name=pack, **values))

    @property
    def message(self) -> str:
        return str(self)


class NotAPack(PackError):
    template = "packs.not_a_pack"


class NewerFormat(PackError):
    template = "packs.newer_format"


class AppTooOld(PackError):
    template = "packs.app_too_old"


class AppTooNew(PackError):
    template = "packs.app_too_new"


class DamagedPack(PackError):
    """The header, directory or manifest is damaged, so nothing can be read."""
    template = "packs.damaged_pack"


class DamagedRecord(PackError):
    """One record is damaged. The rest of the pack can still be read."""
    template = "packs.damaged_record"

    def __init__(self, pack: str, record: str):
        self.record = record
        super().__init__(pack, record=record)


class ChecksumWrong(PackError):
    """The pack does not match the checksum beside it, as after a broken download."""
    template = "packs.checksum_wrong"


def is_damage(error: PackError) -> bool:
    """A pack that is broken, which is set aside, as against one that only needs another version of TobyMap."""
    return isinstance(error, (DamagedPack, ChecksumWrong, NotAPack))


def open_packs(sources, **options) -> tuple[list, list[PackError]]:
    """Open each pack, keeping those that pass their checks and returning the failures, so one bad pack
    never stops the others (NFR-4). Sources may be Packs already open."""
    opened, failed = [], []
    for source in sources:
        if isinstance(source, Pack):
            opened.append(source)
            continue
        try:
            opened.append(Pack(source, **options))
        except PackError as error:
            failed.append(error)
    return opened, failed


class PackWriteError(ValueError):
    """The builder asked for something the format does not allow. For the pipeline, not the user."""


# Small helpers -----------------------------------------------------------------

_DECODER = json.JSONDecoder()   # as json.loads reads a record


def check_number(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def _json(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def version_tuple(text: str) -> tuple[int, ...] | None:
    """ "0.0.7" -> (0, 0, 7). None for anything else, such as "unknown"."""
    if not isinstance(text, str) or not re.fullmatch(r"\d+(\.\d+)*", text):
        return None
    return tuple(int(p) for p in text.split("."))


def _compare(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    n = max(len(a), len(b))
    a, b = a + (0,) * (n - len(a)), b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def feature_group(identifier: str, groups: int) -> int:
    """Which group of feature records an identifier is in."""
    return check_number(identifier.encode("utf-8")) % groups


def checksum_path(path) -> Path:
    path = Path(path)
    return path.with_name(path.name + ".sha256")


def file_checksum(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_checksum(path) -> str:
    """Write <pack>.sha256 beside the pack, in the usual "hash *name" form."""
    value = file_checksum(path)
    checksum_path(path).write_text(f"{value} *{Path(path).name}\n", encoding="ascii", newline="\n")
    return value


def verify_checksum(path) -> bool:
    """True when the pack matches the checksum beside it (PCK-5)."""
    text = checksum_path(path).read_text(encoding="ascii").split()
    return bool(text) and text[0].lower() == file_checksum(path)


def require_checksum(path) -> None:
    """Raise ChecksumWrong unless the pack matches the checksum beside it (PCK-5)."""
    try:
        ok = verify_checksum(path)
    except OSError:
        ok = False
    if not ok:
        raise ChecksumWrong(Path(path).name)


# Writing -------------------------------------------------------------------

def tile_data(entries, exact: bool, level: int, count: int) -> bytes:
    """A pack tile's or drawing tile's record, checked: entries are (feature number, kind, bytes), with feature
    numbers below count. exact for a pack tile of exact shapes, whose limits on points are checked."""
    entries = [tiles.TileEntry(*e) for e in entries]
    if not entries:
        raise PackWriteError("an empty tile is not stored")
    total = 0
    for e in entries:
        if not 0 <= e.feature < count:
            raise PackWriteError(f"feature number {e.feature} is not in the pack")
        if e.kind not in tiles.KINDS:
            raise PackWriteError(f"tile entry kind {e.kind} is not allowed")
        if e.kind == tiles.COVERED:
            if e.data:
                raise PackWriteError("a covered note has no bytes")
            continue
        points = coords.point_count(e.data) if e.kind == tiles.COMPACT else coords.line_point_count(e.data)
        total += points
        if exact and points > tiles.ENTRY_POINTS and level < tiles.MAX_TILE_LEVEL:
            raise PackWriteError(f"a tile entry at tile level {level} has {points} points; "
                                 f"the most is {tiles.ENTRY_POINTS}, so cut it at the next level")
    if exact and total > tiles.TILE_POINTS and level < tiles.MAX_TILE_LEVEL:
        raise PackWriteError(f"a pack tile at tile level {level} has {total} points; "
                             f"the most is {tiles.TILE_POINTS}, so split it")
    return tiles.encode_entries(entries)


def stored_tile(entries, level: int, count: int) -> tuple[bytes, int]:
    """A pack tile's record compressed as the pack stores it, and its check number, for
    PackWriter.add_stored_tile. Made in a worker, so the main process neither holds the entries nor compresses
    them (P4-T1m)."""
    stored = zlib.compress(tile_data(entries, True, level, count), 9)
    return stored, check_number(stored)


class PackWriter:
    """Writes a pack in format 6, the only format written.

    The order of calls is: add_features once, then any number of add_tile and
    add_drawing_tile, then finish. Given the same calls in the same order,
    the bytes written are always the same (DMT-1): nothing comes from the
    clock. The builder gives the build record, which says when the pack was
    written, and the data date is the latest of the sources' dates.

    Every part of the format is written, empty if it was not given (Phase 6,
    Part 2, section 2), so a part that is missing always means a fault.

    The target is a path, or a binary file that can seek. For a path, the
    checksum file is written beside it when the pack is finished.
    """

    def __init__(self, target):
        self.table = table.TableBuilder()
        if isinstance(target, (str, Path)):
            self.path = Path(target)
            self.out = open(self.path, "wb")
        else:
            self.path = None
            self.out = target
        self.start = self.out.tell()
        self.out.write(bytes(HEADER_SIZE))
        self.directory: dict[str, list[int]] = {}
        self.numbers: dict[str, int] | None = None   # or any mapping that answers `in` and [] (P4-T1m)
        self.count = 0   # how many features
        self.layers_used: set[str] = set()
        self.group_starts: list[int] = []
        self.tile_levels: set[int] = set()
        self.drawing_used: dict[int, set[tuple[int, int]]] = {}
        self.search: dict | None = None
        self.network: dict | None = None   # the manifest's network, once add_network has written it (P5-T1i)
        self._network_tiles: list[tuple[str, int, int]] = []
        self.finished = False

    def _put(self, key: str, data: bytes) -> None:
        stored = zlib.compress(data, 9)
        self._put_stored(key, stored, check_number(stored))

    def _put_stored(self, key: str, stored: bytes, check: int) -> None:
        """A record already compressed, with its check number."""
        if self.finished:
            raise PackWriteError("the pack is already finished")
        if key in self.directory:
            raise PackWriteError(f"record {key} is written twice")
        if formats.kind_of(key) not in formats.KINDS:
            raise PackWriteError(f"record {key} is of a kind format {FORMAT} does not have")
        self.directory[key] = [self.out.tell() - self.start, len(stored), check]
        self.out.write(stored)

    def add_features(self, records: list[dict]) -> dict[str, int]:
        """Write the feature records, in groups by identifier. Returns each
        identifier's feature number, which tile entries refer to."""
        if self.numbers is not None:
            raise PackWriteError("add_features is called once")
        seen = set()
        for r in records:
            missing = [f for f in FEATURE_FIELDS if f not in r]
            if missing:
                raise PackWriteError(f"feature {r.get('id', '?')} has no {', '.join(missing)}")
            if r["id"] in seen:
                raise PackWriteError(f"feature {r['id']} is given twice")
            seen.add(r["id"])
        groups = max(1, math.ceil(len(records) / GROUP_SIZE))
        ordered = sorted(records, key=lambda r: (feature_group(r["id"], groups), r["id"]))
        starts, by_group = [], []
        n = 0
        for g in range(groups):
            starts.append(n)
            members = []
            while n < len(ordered) and feature_group(ordered[n]["id"], groups) == g:
                members.append(ordered[n])
                n += 1
            if members:
                by_group.append((g, members))
        self.add_feature_groups(starts, by_group, {r["id"]: n for n, r in enumerate(ordered)})
        return dict(self.numbers)

    def add_feature_groups(self, group_starts: list[int], members, numbers) -> None:
        """Write the feature records a group at a time (P4-T1m), as add_features does: members gives (group, its
        records in their order) for each group that has any, in order, and numbers each identifier's feature
        number, a mapping that answers `in`, [] and len. The caller has put them in order and numbered them as
        add_features would; only one group's records need be held at once."""
        if self.numbers is not None:
            raise PackWriteError("add_features is called once")
        self.numbers = numbers
        self.group_starts = list(group_starts)
        written = 0
        for g, records in members:
            for r in records:
                missing = [f for f in FEATURE_FIELDS if f not in r]
                if missing:
                    raise PackWriteError(f"feature {r.get('id', '?')} has no {', '.join(missing)}")
                self.layers_used.add(r["layer"])
                # The compact feature table, row by row in feature number order (P4-T3f)
                if numbers[r["id"]] != self.table.count:
                    raise PackWriteError(f"feature {r['id']} is not written in its feature number's place")
                try:
                    self.table.add(g, r)
                except table.TableError as exc:
                    raise PackWriteError(str(exc)) from None
            written += len(records)
            if records:
                self._put(f"features/{g}", _json(records))
        if written != len(numbers):
            raise PackWriteError(f"{written} feature records written for {len(numbers)} features")
        self.count = written

    def add_relationship_groups(self, per_group) -> None:
        """add_relationships a group at a time (P4-T1m): per_group gives (group, {identifier: relationships}) for
        each group whose features have any, in order. The caller makes sure each identifier is in the pack."""
        if self.numbers is None:
            raise PackWriteError("add_features comes before the relationships")
        for g, by_id in per_group:
            if by_id:
                self._put(f"relations/{g}", _json(by_id))

    def add_crossing_groups(self, per_group) -> None:
        """Where each line is crossed by another (P4-T17au, DP240), in the feature records' groups: per_group gives
        (group, {identifier: crossings}) for each group whose lines have any, in order. Each crossing is [the other
        line's identifier, longitude, latitude, kind or None, by], by being 1 when this line is the one on the
        bridge or in the tunnel or culvert, 2 when the other is, else 0."""
        if self.numbers is None:
            raise PackWriteError("add_features comes before the crossings")
        for g, by_id in per_group:
            if by_id:
                self._put(f"crossings/{g}", _json(by_id))

    def add_network(self, records, head) -> None:
        """The network part of the pack (P5-T1i, network.py): records gives (network type, x, y, the record's bytes)
        for each network record, as network.split makes them; then head(), called once they are all written, gives
        the network record (network.network_record). A pack not given one gets a network record with no network
        types. The manifest gets network: {"types"}, the network types' names."""
        if self.network is not None:
            raise PackWriteError("add_network is called once")
        for network_type, x, y, data in records:
            if not network_type or "/" in network_type:
                raise PackWriteError(f"network type {network_type!r} cannot name a record")
            self._put(network.tile_key(network_type, x, y), data)
            self._network_tiles.append((network_type, x, y))
        made = head()
        lv = made["tile_level"]
        for network_type, x, y in self._network_tiles:
            if not tiles.in_grid(lv, x, y):
                raise PackWriteError(f"network record {network_type}/{x}/{y} is not in tile level {lv}")
            if network_type not in made["types"]:
                raise PackWriteError(f"network type {network_type} has records but is not in the network record")
        self._put(network.KEY, _json(made))
        self.network = {"types": list(made["types"])}

    def add_relationships(self, by_id: dict[str, dict]) -> None:
        """Write each feature's relationships (P3-T3e, architecture 6.5), in the feature records' groups: record
        relations/G holds, as a JSON object by identifier, those of group G's features that have any."""
        if self.numbers is None:
            raise PackWriteError("add_features comes before the relationships")
        unknown = sorted(f for f in by_id if f not in self.numbers)
        if unknown:
            raise PackWriteError(f"relationships of features not in the pack: {', '.join(unknown[:5])}")
        groups = max(1, len(self.group_starts))
        per: dict[int, dict] = {}
        for fid, rel in by_id.items():
            if rel:
                per.setdefault(feature_group(fid, groups), {})[fid] = rel
        for g in sorted(per):
            self._put(f"relations/{g}", _json(per[g]))

    def add_contents(self, tree: dict[str, list[str]], names: dict[str, dict],
                     holds: dict[str, dict[str, tuple[list[int], list[int]]]]) -> None:
        """Write what is inside each area (P3-T20c, DP194): record tree, the world tree as {"children": {parent:
        [ids]}, "names": {id: what says its name}}; and records holds/G, in the feature records' groups, each a JSON
        object by an area's identifier of {layer: [[feature numbers], [those only partly inside]]}, each list as
        steps (mapcore.store.contents)."""
        from mapcore.store import contents

        if self.numbers is None:
            raise PackWriteError("add_features comes before the contents")
        if "tree" in self.directory:
            raise PackWriteError("add_contents is called once")
        named = {i for ids in tree.values() for i in ids if not i.startswith(contents.DISPUTE_PREFIX)}
        unknown = sorted(f for f in (named | set(holds)) if f not in self.numbers)
        if unknown:
            raise PackWriteError(f"the contents name features not in the pack: {', '.join(unknown[:5])}")
        self._put("tree", _json({"children": {k: list(v) for k, v in tree.items()}, "names": names}))
        groups = max(1, len(self.group_starts))
        per: dict[int, dict] = {}
        for fid, by_layer in holds.items():
            for layer, (numbers, partly) in by_layer.items():
                if any(not 0 <= n < self.count for n in numbers) or not set(partly) <= set(numbers):
                    raise PackWriteError(f"the contents of {fid} give a feature number not in the pack")
            per.setdefault(feature_group(fid, groups), {})[fid] = {
                layer: [contents.to_steps(sorted(numbers)), contents.to_steps(sorted(partly))]
                for layer, (numbers, partly) in by_layer.items() if numbers}
        for g in sorted(per):
            self._put(f"holds/{g}", _json(per[g]))

    def add_search(self, rows: int, words) -> None:
        """Write the search index (P3-T8a, P5-T13aw, architecture 7.9), as mapdata.stages.search_index.filed gives it:
        how many rows it has, and words, (word list records, {record: entries}, word groups, {group: rows}). Record
        searchl/L holds a word list record's entries, and searchw/G a word group's rows, as JSON lists. The manifest
        gets search: {"rows", "lists", "groups"}, so the reader knows how many records there are."""
        if self.numbers is None:
            raise PackWriteError("add_features comes before the search index")
        if self.search is not None:
            raise PackWriteError("add_search is called once")
        lists_n, lists, groups_n, groups = words
        for k in sorted(lists):
            if not 0 <= k < lists_n:
                raise PackWriteError(f"word list record {k} is not one of the {lists_n}")
            self._put(f"searchl/{k}", _json(lists[k]))
        for g in sorted(groups):
            if not 0 <= g < groups_n:
                raise PackWriteError(f"word group {g} is not one of the {groups_n}")
            unknown = [r[2] for r in groups[g] if r[2] not in self.numbers]
            if unknown:
                raise PackWriteError(f"the search index names features not in the pack: {', '.join(unknown[:5])}")
            self._put(f"searchw/{g}", _json(groups[g]))
        self.search = {"rows": int(rows), "lists": int(lists_n), "groups": int(groups_n)}

    def _entries(self, entries, exact: bool, level: int) -> bytes:
        if self.numbers is None:
            raise PackWriteError("add_features comes before the tiles")
        return tile_data(entries, exact, level, self.count)

    def add_stored_tile(self, level: int, x: int, y: int, stored: bytes, check: int) -> None:
        """add_tile with the record already made and compressed by stored_tile, such as in a worker (P4-T1m)."""
        if self.numbers is None:
            raise PackWriteError("add_features comes before the tiles")
        if not tiles.in_grid(level, x, y):
            raise PackWriteError(f"pack tile {level}/{x}/{y} is not in the grid")
        self._put_stored(tiles.tile_key(level, x, y), stored, check)
        self.tile_levels.add(level)

    def add_tile(self, level: int, x: int, y: int, entries) -> None:
        """A pack tile of exact shapes: entries are (feature number, kind, bytes)."""
        if not tiles.in_grid(level, x, y):
            raise PackWriteError(f"pack tile {level}/{x}/{y} is not in the grid")
        data = self._entries(entries, True, level)
        self._put(tiles.tile_key(level, x, y), data)
        self.tile_levels.add(level)

    def add_drawing_tile(self, drawing_level: int, x: int, y: int, entries) -> None:
        """A drawing tile of simplified shapes for one drawing level."""
        data = self._entries(entries, False, 0)
        self._put(tiles.drawing_key(drawing_level, x, y), data)
        self.drawing_used.setdefault(drawing_level, set()).add((x, y))

    def _manifest(self, given: dict, layers: list[dict]) -> dict:
        given = {"app_versions": formats.app_versions(FORMAT), "tiers": [], "islands_in_water": False, **given}
        missing = [k for k in formats.GIVEN if k not in given]
        if missing:
            raise PackWriteError(f"the manifest has no {', '.join(missing)}")
        extra = [k for k in given if k in formats.ADDED and k != "app_versions"]
        if extra:
            raise PackWriteError(f"the writer sets {', '.join(extra)} itself")
        no = [k for k in formats.BUILD if k not in given["build"]]
        if no:
            raise PackWriteError(f"the build record has no {', '.join(no)}")
        apps = given["app_versions"]   # the format's own, unless a test gives others
        if version_tuple(apps.get("from")) is None or ("before" in apps and version_tuple(apps["before"]) is None):
            raise PackWriteError("app_versions needs 'from', and optionally 'before', as numbers like 0.1.0")
        sources = given["sources"]
        if not sources:
            raise PackWriteError("a pack has at least one source")
        for s in sources:
            for field in ("name", "licence", "date"):
                if not s.get(field):
                    raise PackWriteError(f"source {s.get('name', '?')} has no {field}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s["date"]):
                raise PackWriteError(f"source {s['name']} has date {s['date']}; use YYYY-MM-DD")
        declared = {}
        for d in given["drawing_levels"]:
            if not isinstance(d.get("id"), int) or not isinstance(d.get("tile_level"), int):
                raise PackWriteError("each drawing level has an id and a tile_level")
            declared[d["id"]] = d["tile_level"]
        for d, used in sorted(self.drawing_used.items()):
            if d not in declared:
                raise PackWriteError(f"drawing level {d} has drawing tiles but is not in the manifest")
            for x, y in used:
                if not tiles.in_grid(declared[d], x, y):
                    raise PackWriteError(f"drawing tile {d}/{x}/{y} is not in tile level {declared[d]}")
        return {
            **given,
            "format": FORMAT,
            "data_date": max(s["date"] for s in sources),
            "layers": [layer["id"] for layer in layers],
            "tile_levels": sorted(self.tile_levels),
            "coordinates": {"encoding": "compact", "scale": coords.SCALE},
            "features": {"count": self.count, "groups": len(self.group_starts),
                         "group_starts": self.group_starts},
            "limits": {"entry_points": tiles.ENTRY_POINTS, "tile_points": tiles.TILE_POINTS},
            "search": self.search,
            "network": self.network,
            "records": formats.counts(self.directory),
        }

    def finish(self, manifest: dict, attribution: str, layers: list[dict], licence: str = ODBL_NOTICE) -> str | None:
        """Write the manifest, attribution, licence, layers and directory.
        Returns the checksum when writing to a path."""
        if self.numbers is None:
            self.add_features([])
        if not attribution.strip():
            raise PackWriteError("a pack has attribution text (DAT-9)")
        ids = [layer.get("id") for layer in layers]
        if any(not i or not layers[n].get("name") for n, i in enumerate(ids)) or len(set(ids)) != len(ids):
            raise PackWriteError("each layer has its own id and a name")
        unknown = sorted(self.layers_used - set(ids))
        if unknown:
            raise PackWriteError(f"features use layers not defined: {', '.join(unknown)}")
        # What was not given is written empty: every part is always there.
        if "tree" not in self.directory:
            self.add_contents({}, {}, {})
        if self.network is None:
            self.add_network((), lambda: network.network_record(network.TILE_LEVEL, {}))
        if self.search is None:
            self.add_search(0, (0, {}, 0, {}))
        for key, data in self.table.records():
            self._put(key, data)
        manifest = self._manifest(manifest, layers)
        self._put("manifest", _json(manifest))
        self._put("attribution", attribution.encode("utf-8"))
        self._put("licence", licence.encode("utf-8"))
        self._put("layers", _json(layers))
        directory = zlib.compress(_json({"records": self.directory}), 9)
        offset = self.out.tell() - self.start
        self.out.write(directory)
        end = self.out.tell()
        head = _HEADER.pack(MAGIC, FORMAT, 0, 0, offset, len(directory), check_number(directory), 0)
        head = head[:-4] + struct.pack("<I", check_number(head[:-4]))
        self.out.seek(self.start)
        self.out.write(head)
        self.out.seek(end)
        self.finished = True
        if self.path is not None:
            self.out.close()
            return write_checksum(self.path)
        return None


# Reading -------------------------------------------------------------------

def read_format(source) -> int | None:
    """The format number in a pack's header, or None if it is not a pack."""
    if source.size < 16:
        return None
    head = bytes(source.read(0, 16))
    if head[:8] != MAGIC:
        return None
    return struct.unpack_from("<H", head, 8)[0]


class Pack:
    """Reads records on demand from a pack in format 6 or 5.

    `source` is a path or a byte source (source.py). The pack is refused,
    with a PackError whose message comes from the templates, when it is not a
    pack, is in a newer format, is damaged in its header,
    directory or manifest, or was made for other application versions
    (PCK-5). `app_version` is the application's version; None means this
    one. A version that is not a number, as in a development copy that
    cannot find version.txt, is not checked. mapdata passes check_app=False.

    Every read goes through the byte source, and `reads` counts them.
    """

    def __init__(self, source, *, app_version: str | None = None, check_app: bool = True):
        if isinstance(source, (str, Path)):
            source = FileSource(source)
        self.source = source
        self.name = getattr(source, "name", None) or "This pack"
        self.reads = 0
        # The feature groups read, the least recently used first, at most GROUPS_KEPT (P4-T3f); and for a pack with
        # no feature table, each group's identifiers to their place in it, let go with the group.
        self._groups: OrderedDict[int, list[dict]] = OrderedDict()
        self._group_ids: dict[int, dict[str, int]] = {}
        self._records: OrderedDict[int, dict] = OrderedDict()   # by feature number, at most FEATURES_KEPT
        self._groups_lock = threading.Lock()
        self._relations: dict[int, dict] = {}
        # Identifiers looked up in the feature table, at most NUMBERS_KEPT (P4-T17q): a long list, such as the
        # Baltic Sea's 29,972 islands, is looked up for its layers, its boxes and its records in turn.
        self._numbers: dict[str, int | None] = {}
        self._table: table.FeatureTable | None = None
        self._table_tried = False
        self._table_lock = threading.Lock()
        self.table_problem: DamagedRecord | None = None   # set when the feature table is damaged
        self._search: OrderedDict[str, list] = OrderedDict()   # search records read, by record name
        self._network: dict | None = None
        self._network_kept: OrderedDict[str, network.NetworkTile] = OrderedDict()
        self._network_lock = threading.Lock()
        try:
            self._open(app_version, check_app)
        except Exception:
            self.close()
            raise

    def _open(self, app_version, check_app) -> None:
        if self.source.size < HEADER_SIZE:
            raise NotAPack(self.name)
        head = bytes(self.source.read(0, HEADER_SIZE))
        magic, fmt, _flags, _reserved, offset, length, dir_check, head_check = _HEADER.unpack(head)
        if magic != MAGIC:
            raise NotAPack(self.name)
        if fmt < OLDEST_FORMAT:
            raise NotAPack(self.name)
        if fmt > FORMAT:
            raise NewerFormat(self.name)
        self.format = fmt
        if check_number(head[:-4]) != head_check:
            raise DamagedPack(self.name, record="header")
        stored = bytes(self.source.read(offset, length)) if offset + length <= self.source.size else b""
        if len(stored) != length or check_number(stored) != dir_check:
            raise DamagedPack(self.name, record="directory")
        try:
            self.directory = {k: tuple(v) for k, v in json.loads(zlib.decompress(stored))["records"].items()}
        except (ValueError, KeyError, zlib.error):
            raise DamagedPack(self.name, record="directory") from None
        try:
            self.manifest = self.get_json("manifest")
            self.layers = self.get_json("layers")
        except DamagedRecord as exc:
            raise DamagedPack(self.name, record=exc.record) from None
        if self.manifest is None or self.layers is None:
            raise DamagedPack(self.name, record="manifest")
        try:
            self.tile_levels = self.manifest["tile_levels"]
            self.drawing_levels = {d["id"]: d for d in self.manifest["drawing_levels"]}
            self.group_starts = self.manifest["features"]["group_starts"]
            self.feature_count = self.manifest["features"]["count"]
            if version_tuple(self.manifest["app_versions"]["from"]) is None:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            # Its check number was right, so it was written wrongly, not damaged later.
            raise DamagedPack(self.name, record="manifest") from None
        if self.format >= 6:   # every part is always there, so one missing is a fault, never "there is none"
            gone = formats.missing_single(self.manifest, self.directory)
            if gone:
                raise DamagedPack(self.name, record=gone[0])
        if check_app:
            self._check_app(app_version)

    def _check_app(self, app_version) -> None:
        if app_version is None:
            import mapcore
            app_version = mapcore.version()
        have = version_tuple(app_version)
        if have is None:
            return
        apps = self.manifest["app_versions"]
        if _compare(have, version_tuple(apps["from"])) < 0:
            raise AppTooOld(self.name, need=apps["from"], have=app_version)
        if apps.get("before") and _compare(have, version_tuple(apps["before"])) >= 0:
            raise AppTooNew(self.name, before=apps["before"], have=app_version)

    def close(self) -> None:
        close = getattr(self.source, "close", None)
        if close is not None:
            close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # Records -----------------------------------------------------------------

    def keys(self) -> list[str]:
        return sorted(self.directory)

    def get(self, key: str) -> bytes | None:
        """A record's bytes, or None if the pack has no such record.
        Raises DamagedRecord if its check number does not match (NFR-4)."""
        entry = self.directory.get(key)
        if entry is None:
            return None
        offset, length, number = entry
        if offset < HEADER_SIZE or offset + length > self.source.size:
            raise DamagedRecord(self.name, key)
        self.reads += 1
        stored = bytes(self.source.read(offset, length))
        if len(stored) != length or check_number(stored) != number:
            raise DamagedRecord(self.name, key)
        try:
            return zlib.decompress(stored)
        except zlib.error:
            raise DamagedRecord(self.name, key) from None

    def get_json(self, key: str):
        data = self.get(key)
        if data is None:
            return None
        try:
            return json.loads(data)
        except ValueError:
            raise DamagedRecord(self.name, key) from None

    def check(self) -> list[str]:
        """Read every record. Returns the names of any that are damaged."""
        damaged = []
        for key in self.keys():
            try:
                self.get(key)
            except DamagedRecord:
                damaged.append(key)
        return damaged

    @property
    def attribution(self) -> str:
        return self.get("attribution").decode("utf-8")

    @property
    def licence(self) -> str:
        return self.get("licence").decode("utf-8")

    # Feature records -----------------------------------------------------------

    @property
    def data_date(self) -> str:
        """The date of the newest of the sources the pack was made from; format 5 called it "built"."""
        return str(self.manifest.get("data_date") or self.manifest.get("built") or "")

    @property
    def build_record(self) -> dict | None:
        """How the pack was made (Phase 6, Part 2, section 3); None for a format 5 pack, which does not say."""
        return self.manifest.get("build")

    @property
    def trial(self) -> bool:
        """Whether the pack was made by code with changes not committed, or not known, so it is never published."""
        build = self.build_record
        return build is not None and bool(build["uncommitted"] or not build["commit"])

    def missing_parts(self) -> list[str]:
        """What a format 6 pack ought to hold and does not (formats.missing), for the check after writing."""
        return formats.missing(self.manifest, self.directory) if self.format >= 6 else []

    @property
    def has_table(self) -> bool:
        """Whether the compact feature table's records are there (P4-T3f), as they are in every pack undamaged."""
        return all(k in self.directory for k in table.KEYS)

    def table(self) -> table.FeatureTable | None:
        """The compact feature table, read once and kept; None for a pack whose table is damaged (then
        table_problem says which record), so the caller makes it from the feature records instead (NFR-4)."""
        if self._table_tried:
            return self._table
        with self._table_lock:
            if not self._table_tried:
                if self.has_table:
                    try:
                        got = {}
                        for key in table.KEYS:
                            got[key] = self.get(key)
                        for key in table.OPTIONAL_KEYS:   # a format 5 pack may lack them (P4-T17ad)
                            if key in self.directory:
                                got[key] = self.get(key)
                        try:
                            self._table = table.FeatureTable(got)
                        except (ValueError, KeyError, TypeError):
                            raise DamagedRecord(self.name, "table") from None
                        if self._table.count != self.feature_count:
                            self._table = None
                            raise DamagedRecord(self.name, "table")
                    except DamagedRecord as exc:
                        self.table_problem = exc
                self._table_tried = True
        return self._table

    def _group(self, g: int) -> list[dict]:
        """Group g's feature records, kept among the last GROUPS_KEPT groups read (P4-T3f)."""
        with self._groups_lock:
            got = self._groups.get(g)
            if got is not None:
                self._groups.move_to_end(g)
                return got
        got = self.get_json(f"features/{g}") or []
        with self._groups_lock:
            self._groups[g] = got
            self._groups.move_to_end(g)
            while len(self._groups) > GROUPS_KEPT:
                old, _records = self._groups.popitem(last=False)
                self._group_ids.pop(old, None)
        memory.settle()   # kept a while, so out of full garbage collections (P3-T24a)
        return got

    def read_group(self, g: int) -> list[dict]:
        """Group g's feature records, from those kept or read afresh, without keeping them, for a reading of every
        group such as scan's or the store's feature table for a pack with none."""
        got = self._groups.get(g)
        return got if got is not None else (self.get_json(f"features/{g}") or [])

    @property
    def groups_kept(self) -> int:
        """How many feature groups are kept now (at most GROUPS_KEPT)."""
        return len(self._groups)

    @property
    def records_kept(self) -> int:
        """How many feature records are kept one by one now (at most FEATURES_KEPT)."""
        return len(self._records)

    def feature(self, number: int) -> dict:
        """The feature record with this feature number, as tile entries give it."""
        if not 0 <= number < self.feature_count:
            raise IndexError(number)
        with self._groups_lock:
            got = self._records.get(number)
            if got is not None:
                self._records.move_to_end(number)
                return got
        g = bisect.bisect_right(self.group_starts, number) - 1
        got = None
        if g not in self._groups and self.table() is not None:
            got = self._one_record(g, number)
        if got is None:
            got = self._group(g)[number - self.group_starts[g]]
        with self._groups_lock:
            self._records[number] = got
            while len(self._records) > FEATURES_KEPT:
                self._records.popitem(last=False)
        return got

    def features_of(self, numbers) -> dict[int, dict]:
        """Many feature records at once, {number: record}, each group read and unpacked once, and each record found
        in it and read alone, as _one_record does (P4-T17ba): the report of the Baltic Sea's 29,972 islands needs
        every name, and reading each group whole took 4 of 5 seconds in reading its JSON. A record kept one by one is
        taken from there; one not found so is read with its group."""
        out: dict[int, dict] = {}
        by_group: dict[int, list[int]] = {}
        with self._groups_lock:
            for number in numbers:
                got = self._records.get(number)
                if got is not None:
                    out[number] = got
                elif 0 <= number < self.feature_count:
                    by_group.setdefault(bisect.bisect_right(self.group_starts, number) - 1, []).append(number)
        has_table = self.table() is not None
        for g, wanted in by_group.items():
            data = self.get(f"features/{g}") if has_table and g not in self._groups else None
            after = 0   # records are in feature number order, so each is looked for after the one before
            for number in sorted(wanted):
                got, end = self._record_in_bytes(data, number, after) if data is not None else (None, 0)
                after = max(after, end)
                out[number] = got if got is not None else self._group(g)[number - self.group_starts[g]]
        return out

    def _record_in_bytes(self, data: bytes, number: int, after: int) -> tuple[dict | None, int]:
        """_record_in on a group's unpacked bytes, with only the record's own bytes made text: the whole group's
        100 kilobytes made text for a few records took longer than finding them. Looked for from `after`, a place in
        the bytes; gives a place after which the next record is, or (None, 0). The keys of a record are in order, so
        its identifier may come after objects such as "census"; the record starts at a "{" after "[" or ","."""
        identifier, layer = self._table.ids.one(number), self._table.layer_of(number)
        at = data.find(b'"id":' + json.dumps(identifier, ensure_ascii=False).encode("utf-8"), after)
        if at < 0:
            return None, 0
        start = at
        for _ in range(64):
            start = data.rfind(b"{", 0, start)
            if start <= 0:
                return None, 0
            if data[start - 1:start] not in (b"[", b","):
                continue   # an object inside the record, after a key
            size = at - start + 2048
            while True:
                piece = data[start - 1:start + size].decode("utf-8", errors="ignore")
                try:
                    found, end = _DECODER.raw_decode(piece, 1)
                    break
                except ValueError:
                    found, end = None, 0
                    if start + size >= len(data):
                        break
                    size *= 4
            if isinstance(found, dict) and found.get("id") == identifier and found.get("layer", "") == layer \
                    and end < len(piece) and piece[end] in ",]":
                return found, at + 1
        return None, 0

    def _one_record(self, g: int, number: int) -> dict | None:
        """One feature record of group g, found by its identifier from the feature table and read alone, without
        reading the rest of its group (P4-T3g); None if it cannot be found so, and the caller reads the group.
        Feature groups are by identifier, not by place, so the features of a view are in many groups: reading
        each whole, some 256 records, for one record took about 2 ms in the browser, a minute for England's
        first drawing. The record is the same as the group's own: the same JSON decoder reads it from its start."""
        data = self.get(f"features/{g}")
        if data is None:
            return None
        return self._record_in(data.decode("utf-8"), number)[0]

    def _record_in(self, text: str, number: int, after: int = 0) -> tuple[dict | None, int]:
        """The record of this feature number in its group's unpacked text, looked for from `after`, and where it ends;
        (None, 0) if it cannot be found so."""
        identifier, layer = self._table.ids.one(number), self._table.layer_of(number)
        at = text.find('"id":' + json.dumps(identifier, ensure_ascii=False), after)
        if at < 0:
            return None, 0
        start = text.rfind("{", 0, at)
        for _ in range(64):   # back over any object inside the record before its identifier, such as "exclave"
            if start <= 0:
                return None, 0
            try:
                found, end = _DECODER.raw_decode(text, start)
            except ValueError:
                found, end = None, 0
            if isinstance(found, dict) and end > at and found.get("id") == identifier \
                    and found.get("layer", "") == layer and text[start - 1] in "[," and end < len(text) \
                    and text[end] in ",]":
                return found, end
            start = text.rfind("{", 0, start)
        return None, 0

    def scan(self, layers):
        """The feature records of these layers, group by group (P3-T9). A group is read again each time unless
        already held, and none is kept, so a scan of one layer does not fill the memory with the others."""
        wanted = set(layers)
        for g in range(len(self.group_starts)):
            for record in self.read_group(g):
                if record["layer"] in wanted:
                    yield record

    def feature_number(self, identifier: str) -> int | None:
        g = feature_group(identifier, len(self.group_starts))
        found = self.table()
        if found is not None:   # a binary search of the group's part of the table, with no record read (P4-T3f)
            number = self._numbers.get(identifier, -1)   # safe while another thread clears it
            if number != -1:
                return number
            end = self.group_starts[g + 1] if g + 1 < len(self.group_starts) else self.feature_count
            number = found.ids.find(identifier, self.group_starts[g], end)
            if len(self._numbers) >= NUMBERS_KEPT:
                self._numbers.clear()
            self._numbers[identifier] = number
            return number
        ids = self._group_ids.get(g)
        if ids is None:   # made once for each group kept, so a look-up is not a search through the group (P3-T20b)
            ids = {}
            for i, record in enumerate(self._group(g)):
                ids.setdefault(record["id"], i)   # the first, as before, should an identifier be there twice
            with self._groups_lock:
                if g in self._groups:
                    self._group_ids[g] = ids
        i = ids.get(identifier)
        return None if i is None else self.group_starts[g] + i

    @property
    def has_contents(self) -> bool:
        """Whether the pack stores the world tree and what is inside each area (P3-T20c, DP194). A small pack made by
        a test may store them empty: then the store works them out from the feature records."""
        if self.format >= 6:
            return bool((self.manifest["records"] or {}).get("holds"))
        return "tree" in self.directory

    def tree(self) -> dict | None:
        """The stored world tree, {"children": {parent: [ids]}, "names": {id: {...}}}, or None for a pack with none.
        Not kept here: the store keeps what it needs."""
        return self.get_json("tree") if self.has_contents else None

    def holds(self, identifier: str) -> dict[str, tuple[list[int], set[int]]] | None:
        """The feature numbers of every feature inside an area of the tree's layers, by layer, with those only
        partly inside (P3-T20c, P3-T25b); empty for an area with nothing inside, or none of those layers; None for
        a pack that does not store them."""
        from mapcore.store import contents

        if not self.has_contents:
            return None
        g = feature_group(identifier, len(self.group_starts))
        got = (self.get_json(f"holds/{g}") or {}).get(identifier, {})
        return {layer: (contents.from_steps(every), set(contents.from_steps(partly)))
                for layer, (every, partly) in got.items()}

    def holds_numbers(self, identifier: str) -> tuple[np.ndarray, np.ndarray] | None:
        """holds() of every layer together, as two sorted arrays of feature numbers: those inside the area fully or
        partly, and those only partly (P4-T17q). Arrays, not sets: England holds 6.3 million features. None for a
        pack that does not store them."""
        if not self.has_contents:
            return None
        g = feature_group(identifier, len(self.group_starts))
        got = (self.get_json(f"holds/{g}") or {}).get(identifier, {})
        every = [np.cumsum(np.asarray(e, dtype=np.intp)) for e, _p in got.values() if e]
        partly = [np.cumsum(np.asarray(q, dtype=np.intp)) for _e, q in got.values() if q]
        return (np.unique(np.concatenate(every)) if every else np.zeros(0, np.intp),
                np.unique(np.concatenate(partly)) if partly else np.zeros(0, np.intp))

    def relationships(self, identifier: str) -> dict:
        """A feature's relationships, (P3-T3e): what it is inside, beside, overlapping and crossing,
        by the identifiers of the other features. Empty for a feature with none."""
        g = feature_group(identifier, len(self.group_starts))
        if g not in self._relations:
            self._relations[g] = self.get_json(f"relations/{g}") or {}
        return self._relations[g].get(identifier, {})

    def crossings(self, identifier: str) -> list[list]:
        """The lines crossing a line, as add_crossing_groups wrote them (P4-T17au); empty for a feature with none,
        and for a format 5 pack written before them."""
        g = feature_group(identifier, len(self.group_starts))
        return (self.get_json(f"crossings/{g}") or {}).get(identifier, [])

    def relationships_passing(self, identifiers) -> dict[str, dict]:
        """Many features' relationships, as relationships() gives them, reading each record once and keeping only
        those already kept: the islands round an ocean are in nearly every record, and keeping them all took
        nearly 3 GB (P3-T32g)."""
        by_group: dict[int, list[str]] = {}
        for identifier in identifiers:
            by_group.setdefault(feature_group(identifier, len(self.group_starts)), []).append(identifier)
        out = {}
        for g, ids in by_group.items():
            got = self._relations.get(g)
            if got is None:
                got = self.get_json(f"relations/{g}") or {}
            for identifier in ids:
                out[identifier] = got.get(identifier, {})
        return out

    @property
    def has_search(self) -> bool:
        """Whether the pack has names to search."""
        return bool(self.search_words or self.search_buckets)

    @property
    def search_buckets(self) -> int:
        """How many prefix records a format 5 pack has (P3-T8a); 0 in format 6, which is searched by its word list."""
        return int((self.manifest.get("search") or {}).get("buckets") or 0)

    def search_rows(self, b: int) -> list[list]:
        """The rows of prefix record b of a format 5 pack (mapcore.search.ROW). The last SEARCH_KEPT records read are
        kept, so typing on reads each record once, and the memory they take stays small."""
        return self._search_record(f"search/{b}", rows=True)

    @property
    def search_words(self) -> dict | None:
        """The word list's size, {"lists", "groups"} (P5-T13aw); None for a pack with no names, and for a format 5
        pack written without it, which is searched by its prefix records."""
        about = self.manifest.get("search") or {}
        words = about if self.format >= 6 else about.get("words")
        return words if isinstance(words, dict) and words.get("lists") and words.get("groups") else None

    def search_word_list(self, k: int) -> list[list]:
        """Word list record k: [word, how many rows, word group, where its rows start], sorted by word."""
        return self._search_record(f"searchl/{k}", rows=False)

    def search_group(self, g: int) -> list[list]:
        """The rows of word group g (mapcore.search.ROW), each word's rows together, as its entry says."""
        return self._search_record(f"searchw/{g}", rows=True)

    def _search_record(self, key: str, rows: bool) -> list[list]:
        """A search record, read once and kept: the last SEARCH_KEPT read are kept, so typing on reads each record
        once, and the memory they take stays small. Rows have what the pack leaves out put back."""
        if key in self._search:
            self._search.move_to_end(key)
            return self._search[key]
        from mapcore import search

        got = self.get_json(key) or []
        if rows:
            for row in got:   # what the pack leaves out to save space, put back (pack-format.md, searchw/G)
                name = row[search.NAME]
                if not row[search.KEY]:
                    row[search.KEY] = search.normalise(name)
                row[search.DESCRIPTION] = f"{name}, {row[search.DESCRIPTION]}" if row[search.DESCRIPTION] else name
        self._search[key] = got
        while len(self._search) > SEARCH_KEPT:
            self._search.popitem(last=False)
        return got

    def feature_by_id(self, identifier: str) -> dict | None:
        number = self.feature_number(identifier)
        return None if number is None else self.feature(number)

    # The network (P5-T1i) ---------------------------------------------------------

    @property
    def has_network(self) -> bool:
        """Whether the pack holds a network: its manifest names some network types. A format 5 pack may have no
        network record at all, and its manifest gives the network's own version, always 1, in their place."""
        about = self.manifest.get("network")
        if not isinstance(about, dict) or network.KEY not in self.directory:
            return False
        return bool(about.get("types")) if self.format >= 6 else about.get("version") == 1

    def network(self) -> dict | None:
        """The network record: its tile level and each network type's counts and word lists; None for a
        pack with no network. Read once and kept."""
        if not self.has_network:
            return None
        if self._network is None:
            self._network = self.get_json(network.KEY)
        return self._network

    def network_types(self) -> list[str]:
        about = self.network()
        return list(about["types"]) if about else []

    def network_tiles(self, network_type: str) -> list[tuple[int, int]]:
        """The pack tiles (x, y) that have a record of the network type, from the directory, in order."""
        if not self.has_network:
            return []
        start = f"{network.KEY}/{network_type}/"
        out = []
        for key in self.directory:
            if key.startswith(start):
                x, _, y = key[len(start):].partition("/")
                out.append((int(x), int(y)))
        return sorted(out)

    def network_tile(self, network_type: str, x: int, y: int) -> network.NetworkTile | None:
        """The network record of a network type and pack tile at the network's tile level, as a NetworkTile; None
        where there is none, or the pack has no network. The last NETWORK_KEPT read are kept. A damaged record
        raises DamagedRecord (NFR-4)."""
        if not self.has_network:
            return None
        key = network.tile_key(network_type, x, y)
        with self._network_lock:
            if key in self._network_kept:
                self._network_kept.move_to_end(key)
                return self._network_kept[key]
        data = self.get(key)
        if data is None:
            return None
        try:
            made = network.NetworkTile(network_type, x, y, data)
        except (ValueError, KeyError):
            raise DamagedRecord(self.name, key) from None
        with self._network_lock:
            self._network_kept[key] = made
            while len(self._network_kept) > NETWORK_KEPT:
                self._network_kept.popitem(last=False)
        return made

    # Pack tiles and drawing tiles ----------------------------------------------

    def _entries(self, key: str) -> list[tiles.TileEntry]:
        data = self.get(key)
        if data is None:
            return []
        try:
            return tiles.decode_entries(data)
        except (ValueError, struct.error):
            raise DamagedRecord(self.name, key) from None

    def compact_tile(self, kind: str, level: int, x: int, y: int) -> tiles.Entries:
        """A pack tile's ("tile") or drawing tile's ("draw") entries, held compactly for the tile cache (P4-T7b);
        empty if none is stored."""
        key = tiles.tile_key(level, x, y) if kind == "tile" else tiles.drawing_key(level, x, y)
        data = self.get(key)
        if data is None:
            return tiles.Entries.from_list([])
        try:
            return tiles.Entries.decode(data)
        except (ValueError, struct.error):
            raise DamagedRecord(self.name, key) from None

    def tile(self, level: int, x: int, y: int) -> list[tiles.TileEntry]:
        """The tile entries of a pack tile of exact shapes; empty if none is stored."""
        return self._entries(tiles.tile_key(level, x, y))

    def drawing_tile(self, drawing_level: int, x: int, y: int) -> list[tiles.TileEntry]:
        return self._entries(tiles.drawing_key(drawing_level, x, y))
