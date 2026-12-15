"""The network part of a pack (P5-T1i, design docs/plan/p5-t1-design.md section 6, pack-format.md "network").

The network stage (mapdata.stages.network) builds each network type as columns: junctions and links numbered from 1,
stop points, and the shapes. The writing stage cuts each network type into network records, one for each pack tile
at the network's tile level (13, about 3 by 2.4 kilometres in England; 10 in the world pack) that has anything of
it, with split(); the reader gives one back as a NetworkTile.

Records (all optional, so the format number stays 5; a pack without them opens, with no network):

* network: JSON. Its version, the tile level, and for each network type its counts and the word lists its records
  use (kinds, classes, junction kinds, stop categories, flags).
* network/T/X/Y: one network type T's junctions, links and stop points in pack tile X, Y. Which exist is read from
  the directory.

Inside a network/T/X/Y record: four bytes, the length of a JSON head, little-endian; the head; then each column of
the head's "columns" list one after another, every number little-endian, and a column of numbers of more than one
byte byte-shuffled, as the feature table's are (table.py). The head holds the counts, the names and the feature
identifiers used in this record (names, numbers and stop words are indexes into "names", features into
"features"), and each column's name, type and length.

* Junctions whose position is in this pack tile: number, position, kind, their links in order (each junction's
  count, then all the signed link numbers: + where the link starts there, - where it ends), a confluence's main
  river (a link number, 0 for none), the water of a mouth (a feature, -1 for none), and a motorway junction's
  number and name (names, -1 for none; P5-T13e). A pack built before P5-T13e has no number or name column, read as
  none.
* Links with an end in this pack tile; a link whose ends are in two pack tiles is in both, with the same number:
  number, start and end junctions, name and number (-1 for none), kind, class, flags, partner (0 for none),
  feature, length in decimetres, leaving and arriving bearings in tenths of a degree, the areas on the left and
  right (-1 for none), a slip road's destinations, "M3;Winchester" (a name, -1 for none; P5-T13e), and their shapes
  together in compact coordinates, lines (coords.encode_lines' form).
* Passing links: each link whose shape crosses this pack tile without an end in it, with the pack tile its start
  is stored in. Listed generously: a pack tile its shape only comes near may list it too.
* Stop points of the links stored here: link, distance along in decimetres, category, words, feature, length in
  decimetres.

A junction's pack tile is worked out from its position in whole ten-millionths of a degree by tile_of_units, which
the reader uses too, so a junction on a pack tile's edge is always looked for where it was stored. A link's shape
ends exactly at its junctions, so the far end's pack tile is found from the shape's last point.

Only the standard library and NumPy (and Shapely for the shapes, as coords), so it runs in Pyodide, where NumPy is
32-bit: every offset is np.intp.
"""
from __future__ import annotations

import json
import struct

import numpy as np

from mapcore.packs import coords
from mapcore.packs.table import _shuffle, _unshuffle

VERSION = 1          # of the network records; a pack whose network is of a later version is read as having none
TILE_LEVEL = 13      # the network records' tile level unless the pack's settings say otherwise (design 6.1)
KEY = "network"
SCALE = coords.SCALE
_LEN = struct.Struct("<I")

# The columns of a record, in the order they are stored, and their types; "index" is a 2-byte whole number where
# the record's list allows it, else 4 bytes.
JUNCTION_COLUMNS = (("junction_number", "<i4"), ("junction_x", "<i4"), ("junction_y", "<i4"),
                    ("junction_kind", "u1"), ("junction_count", "<i4"), ("junction_links", "<i4"),
                    ("junction_main", "<i4"), ("junction_water", "feature"), ("junction_ref", "name"),
                    ("junction_name", "name"))
LINK_COLUMNS = (("link_number", "<i4"), ("link_start", "<i4"), ("link_end", "<i4"), ("link_name", "name"),
                ("link_ref", "name"), ("link_kind", "u1"), ("link_class", "u1"), ("link_flags", "u1"),
                ("link_partner", "<i4"), ("link_feature", "feature"), ("link_length_dm", "<u4"),
                ("link_leave", "<u2"), ("link_arrive", "<u2"), ("link_left", "feature"), ("link_right", "feature"),
                ("link_to", "name"), ("shapes", "u1"))
PASSING_COLUMNS = (("passing_link", "<i4"), ("passing_x", "<i4"), ("passing_y", "<i4"))
STOP_COLUMNS = (("stop_link", "<i4"), ("stop_along_dm", "<u4"), ("stop_category", "u1"), ("stop_words", "name"),
                ("stop_feature", "feature"), ("stop_length_dm", "<u4"))
ALL_COLUMNS = JUNCTION_COLUMNS + LINK_COLUMNS + PASSING_COLUMNS + STOP_COLUMNS


def tile_key(network_type: str, x: int, y: int) -> str:
    return f"{KEY}/{network_type}/{x}/{y}"


def tile_of_units(x, y, level: int):
    """The pack tile (column, row) at a tile level of positions in whole ten-millionths of a degree, worked out in
    whole numbers, so the writer and the reader always agree. Takes NumPy arrays or plain numbers."""
    n = 2 ** level
    xs = np.asarray(x, dtype=np.int64)
    ys = np.asarray(y, dtype=np.int64)
    tx = np.clip(((xs + 180 * SCALE) * n) // (360 * SCALE), 0, n - 1)
    ty = np.clip(((ys + 90 * SCALE) * n) // (180 * SCALE), 0, n - 1)
    if tx.ndim == 0:
        return int(tx), int(ty)
    return tx, ty


def _ranges(starts: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """Every index from each start up to (not including) its end, one range after another."""
    starts = np.asarray(starts, dtype=np.intp)
    lengths = np.asarray(ends, dtype=np.intp) - starts
    total = int(lengths.sum())
    if total == 0:
        return np.zeros(0, dtype=np.intp)
    keep = lengths > 0
    starts, lengths = starts[keep], lengths[keep]
    firsts = np.zeros(len(lengths), dtype=np.intp)
    np.cumsum(lengths[:-1], out=firsts[1:])
    return np.arange(total, dtype=np.intp) - np.repeat(firsts - starts, lengths)


def _offsets(counts: np.ndarray) -> np.ndarray:
    out = np.zeros(len(counts) + 1, dtype=np.intp)
    np.cumsum(np.asarray(counts, dtype=np.intp), out=out[1:])
    return out


def varints(values: np.ndarray) -> bytes:
    """coords.varints, the same bytes, with NumPy, for the many points of a network record."""
    v = np.asarray(values, dtype=np.uint64)
    if not len(v):
        return b""
    size = np.ones(len(v), dtype=np.intp)
    rest = v >> np.uint64(7)
    while rest.any():
        size += rest > 0
        rest >>= np.uint64(7)
    at = _offsets(size)
    out = np.zeros(int(at[-1]), dtype=np.uint8)
    for i in range(int(size.max())):
        has = size > i
        byte = (v[has] >> np.uint64(7 * i)) & np.uint64(0x7F)
        more = (size[has] > i + 1).astype(np.uint64) << np.uint64(7)
        out[at[:-1][has] + i] = (byte | more).astype(np.uint8)
    return out.tobytes()


def encode_shapes(counts: np.ndarray, x: np.ndarray, y: np.ndarray) -> bytes:
    """Lines in compact coordinates, coords.encode_lines' form, from their points in whole ten-millionths of a
    degree: the same bytes as coords.encode_lines gives for them in degrees."""
    head = np.concatenate([[len(counts)], np.asarray(counts, dtype=np.int64)]).astype(np.uint64)
    pts = np.stack([np.asarray(x, dtype=np.int64), np.asarray(y, dtype=np.int64)], axis=1)
    deltas = np.diff(pts, axis=0, prepend=np.zeros((1, 2), np.int64)).reshape(-1)
    return varints(head) + varints(coords._zigzag(deltas))


def _cells(x: np.ndarray, y: np.ndarray, counts: np.ndarray, level: int) -> tuple[np.ndarray, np.ndarray]:
    """Each line's pack tiles at a tile level, as (line, tile) pairs with the tile as column * 2**level + row: the
    tiles of its points, of points put in so no step is over half a pack tile, and both tiles beside a step that
    goes from one tile to a diagonal neighbour, so no tile it crosses is missed."""
    n = 2 ** level
    u = (np.asarray(x, dtype=np.float64) + 180 * SCALE) * n / (360 * SCALE)
    v = (np.asarray(y, dtype=np.float64) + 90 * SCALE) * n / (180 * SCALE)
    line = np.repeat(np.arange(len(counts), dtype=np.intp), counts)
    if len(u) < 2:
        cu, cv, cl = u, v, line
    else:
        same = line[1:] == line[:-1]
        du, dv = u[1:] - u[:-1], v[1:] - v[:-1]
        steps = np.where(same, np.ceil(np.maximum(np.abs(du), np.abs(dv)) / 0.5), 0).astype(np.intp)
        steps = np.maximum(steps, 1)
        # each point, then for a step within a line the points put in along it
        seg = np.repeat(np.arange(len(du), dtype=np.intp), steps - 1)
        first = _offsets(steps - 1)[:-1]
        k = (np.arange(len(seg), dtype=np.intp) - np.repeat(first, steps - 1) + 1)
        t = k / steps[seg]
        cu = np.concatenate([u, u[seg] + du[seg] * t])
        cv = np.concatenate([v, v[seg] + dv[seg] * t])
        cl = np.concatenate([line, line[seg]])
        order = np.lexsort((np.concatenate([np.arange(len(u), dtype=np.float64),
                                            seg + t]), cl))
        cu, cv, cl = cu[order], cv[order], cl[order]
    tx = np.clip(np.floor(cu), 0, n - 1).astype(np.int64)
    ty = np.clip(np.floor(cv), 0, n - 1).astype(np.int64)
    tiles = [tx * n + ty]
    lines = [cl]
    if len(tx) > 1:
        diag = (cl[1:] == cl[:-1]) & (tx[1:] != tx[:-1]) & (ty[1:] != ty[:-1])
        tiles += [tx[1:][diag] * n + ty[:-1][diag], tx[:-1][diag] * n + ty[1:][diag]]
        lines += [cl[1:][diag], cl[1:][diag]]
    pairs = np.unique(np.stack([np.concatenate(lines).astype(np.int64), np.concatenate(tiles)], axis=1), axis=0)
    return pairs[:, 0].astype(np.intp), pairs[:, 1]


def _index_dtype(size: int) -> str:
    return "<i2" if size < 2 ** 15 else "<i4"


def _local(values: list[np.ndarray]) -> tuple[np.ndarray, list[np.ndarray]]:
    """The indexes used (not -1) in all of values, sorted, and each of values made an index into them."""
    used = np.unique(np.concatenate([np.asarray(v, dtype=np.int64) for v in values]))
    used = used[used >= 0]
    out = []
    for v in values:
        v = np.asarray(v, dtype=np.int64)
        out.append(np.where(v >= 0, np.searchsorted(used, v), -1))
    return used, out


def encode_record(columns: dict[str, np.ndarray], names: list[str], features: list[str]) -> bytes:
    """One network record: the head, then the columns of ALL_COLUMNS in order."""
    listed = []
    parts = []
    for key, dt in ALL_COLUMNS:
        if dt == "name":
            dt = _index_dtype(len(names))
        elif dt == "feature":
            dt = _index_dtype(len(features))
        if key == "shapes":
            data = columns[key]
            size = len(data)
        else:
            arr = np.asarray(columns[key]).astype(dt)
            data = _shuffle(arr)
            size = int(arr.size)
        listed.append([key, dt, size])
        parts.append(data)
    head = {"junctions": int(len(columns["junction_number"])), "links": int(len(columns["link_number"])),
            "passing": int(len(columns["passing_link"])), "stop_points": int(len(columns["stop_link"])),
            "names": names, "features": features, "columns": listed}
    text = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _LEN.pack(len(text)) + text + b"".join(parts)


def split(columns: dict[str, np.ndarray], names: list[str], feature_ids: list[str], level: int = TILE_LEVEL):
    """One network type, as the network stage saves it (its columns, names and feature identifiers), cut into its
    network records: (x, y, the record's bytes) for each pack tile that has anything of it, in order of x then y.
    A feature identifier given as None is not in the pack: its links and stop points are stored with none."""
    c = {k: np.asarray(v) for k, v in columns.items()}
    n_l = len(c["link_start"])
    for key, size in (("link_to", n_l), ("junction_ref", len(c["junction_x"])), ("junction_name", len(c["junction_x"]))):
        if key not in c:   # a network stage's folder from before P5-T13e
            c[key] = np.full(size, -1, dtype=np.int32)
    n = 2 ** level
    jx, jy = tile_of_units(c["junction_x"], c["junction_y"], level)
    j_tile = np.asarray(jx, dtype=np.int64) * n + np.asarray(jy, dtype=np.int64)
    start = c["link_start"].astype(np.intp) - 1
    end = c["link_end"].astype(np.intp) - 1
    ends_tiles = np.concatenate([j_tile[start], j_tile[end]]) if n_l else np.zeros(0, np.int64)
    ends_links = np.concatenate([np.arange(n_l, dtype=np.intp)] * 2)
    pair = np.unique(np.stack([ends_tiles, ends_links.astype(np.int64)], axis=1), axis=0) if n_l else \
        np.zeros((0, 2), np.int64)
    link_tile, link_of = pair[:, 0], pair[:, 1].astype(np.intp)          # sorted by tile, then link
    pl, pt = _cells(c["shape_x"], c["shape_y"], c["shape_count"], level)
    if len(pl):
        ends_here = (pt == j_tile[start[pl]]) | (pt == j_tile[end[pl]])
        pl, pt = pl[~ends_here], pt[~ends_here]
        order = np.lexsort((pl, pt))
        pl, pt = pl[order], pt[order]
    j_order = np.argsort(j_tile, kind="stable")
    j_sorted = j_tile[j_order]
    every = np.unique(np.concatenate([j_tile, link_tile, pt]))
    j_off = _offsets(c["junction_count"])
    s_off = _offsets(c["shape_count"])
    stop_link = c["stop_link"].astype(np.intp)
    st_off = np.searchsorted(stop_link, np.arange(1, n_l + 2), side="left").astype(np.intp)
    feature_ok = np.array([f is not None for f in feature_ids] + [False], dtype=bool)

    def features_of(v):
        v = np.asarray(v, dtype=np.int64)
        return np.where((v >= 0) & feature_ok[np.where(v >= 0, v, len(feature_ids))], v, -1)

    for tile in every.tolist():
        js = j_order[np.searchsorted(j_sorted, tile, "left"):np.searchsorted(j_sorted, tile, "right")]
        ls = link_of[np.searchsorted(link_tile, tile, "left"):np.searchsorted(link_tile, tile, "right")]
        ps = pl[np.searchsorted(pt, tile, "left"):np.searchsorted(pt, tile, "right")]
        ss = _ranges(st_off[ls], st_off[ls + 1])
        jl = _ranges(j_off[js], j_off[js + 1])
        sh = _ranges(s_off[ls], s_off[ls + 1])
        name_used, (l_name, l_ref, s_words, l_to, j_ref, j_name) = _local(
            [c["link_name"][ls], c["link_ref"][ls], c["stop_words"][ss], c["link_to"][ls], c["junction_ref"][js],
             c["junction_name"][js]])
        feat_used, (j_water, l_feat, l_left, l_right, s_feat) = _local(
            [features_of(c["junction_water"][js]), features_of(c["link_feature"][ls]),
             features_of(c["link_left"][ls]), features_of(c["link_right"][ls]), features_of(c["stop_feature"][ss])])
        px, py = (np.zeros(0, np.int64),) * 2
        if len(ps):
            px, py = (np.asarray(a, dtype=np.int64) for a in tile_of_units(
                c["junction_x"][start[ps]], c["junction_y"][start[ps]], level))
        record = {
            "junction_number": js + 1, "junction_x": c["junction_x"][js], "junction_y": c["junction_y"][js],
            "junction_kind": c["junction_kind"][js], "junction_count": c["junction_count"][js],
            "junction_links": c["junction_links"][jl], "junction_main": c["junction_main"][js],
            "junction_water": j_water, "junction_ref": j_ref, "junction_name": j_name,
            "link_number": ls + 1, "link_start": c["link_start"][ls], "link_end": c["link_end"][ls],
            "link_name": l_name, "link_ref": l_ref, "link_kind": c["link_kind"][ls],
            "link_class": c["link_class"][ls], "link_flags": c["link_flags"][ls],
            "link_partner": c["link_partner"][ls], "link_feature": l_feat,
            "link_length_dm": c["link_length_dm"][ls], "link_leave": c["link_leave"][ls],
            "link_arrive": c["link_arrive"][ls], "link_left": l_left, "link_right": l_right, "link_to": l_to,
            "shapes": encode_shapes(c["shape_count"][ls], c["shape_x"][sh], c["shape_y"][sh]),
            "passing_link": ps + 1, "passing_x": px, "passing_y": py,
            "stop_link": c["stop_link"][ss], "stop_along_dm": c["stop_along_dm"][ss],
            "stop_category": c["stop_category"][ss], "stop_words": s_words,
            "stop_feature": s_feat, "stop_length_dm": c["stop_length_dm"][ss],
        }
        yield (tile // n, tile % n,
               encode_record(record, [names[i] for i in name_used.tolist()],
                             [feature_ids[i] for i in feat_used.tolist()]))


def about(network_type: str, head: dict, records: int) -> dict:
    """One network type's part of the network record, from the network stage's head (its counts and word lists)."""
    return {"junctions": int(head["junctions"]), "links": int(head["links"]),
            "stop_points": int(head.get("stop_points", 0)), "records": int(records),
            "kinds": list(head["kinds"]), "classes": list(head["classes"]),
            "junction_kinds": list(head["junction_kinds"]), "stop_categories": list(head["stop_categories"]),
            "flags": dict(head["flags"])}


def network_record(level: int, types: dict[str, dict]) -> dict:
    return {"about": "The network part of the pack (P5-T1i, docs/developer/pack-format.md): for each network type, "
                     "its counts and the word lists its records' numbers stand for.",
            "version": VERSION, "tile_level": int(level), "types": types}


# Reading ----------------------------------------------------------------------------------------------------------

class NetworkError(ValueError):
    """A network record that does not hold what its head says."""


class NetworkTile:
    """One network record read: its columns by name as NumPy arrays (positions in whole ten-millionths of a degree,
    lengths in decimetres, bearings in tenths of a degree), names and features (lists of words and of feature
    identifiers that the name and feature columns index), and the links' shapes."""

    def __init__(self, network_type: str, x: int, y: int, data: bytes):
        self.network_type, self.x, self.y = network_type, x, y
        if len(data) < _LEN.size:
            raise NetworkError("a network record is shorter than its head")
        size = _LEN.unpack_from(data, 0)[0]
        at = _LEN.size + size
        if at > len(data):
            raise NetworkError("a network record is shorter than its head")
        head = json.loads(bytes(data[_LEN.size:at]).decode("utf-8"))
        self.names: list[str] = head["names"]
        self.features: list[str] = head["features"]
        self.columns: dict[str, np.ndarray] = {}
        self._shapes = b""
        for key, dt, count in head["columns"]:
            if key == "shapes":
                self._shapes = bytes(data[at:at + count])
                at += count
                continue
            width = np.dtype(dt).itemsize * count
            if at + width > len(data):
                raise NetworkError("a network record is shorter than its columns")
            self.columns[key] = _unshuffle(bytes(data[at:at + width]), dt).astype(np.dtype(dt).newbyteorder("="))
            at += width
        if at != len(data):
            raise NetworkError("a network record is longer than its columns")
        for key, size in (("junction_ref", "junction_number"), ("junction_name", "junction_number"),
                          ("link_to", "link_number")):
            if key not in self.columns:   # a pack built before P5-T13e
                self.columns[key] = np.full(len(self.columns[size]), -1, dtype=np.int32)
        self.junction_offsets = _offsets(self.columns["junction_count"])
        self._lines = None

    def __getitem__(self, key: str) -> np.ndarray:
        return self.columns[key]

    @property
    def junctions(self) -> int:
        return len(self.columns["junction_number"])

    @property
    def links(self) -> int:
        return len(self.columns["link_number"])

    def links_at(self, i: int) -> list[int]:
        """The signed link numbers of this record's junction i (counted from 0), in their order."""
        return self.columns["junction_links"][self.junction_offsets[i]:self.junction_offsets[i + 1]].tolist()

    def name(self, index: int) -> str | None:
        return self.names[index] if index >= 0 else None

    def feature(self, index: int) -> str | None:
        return self.features[index] if index >= 0 else None

    def shape_points(self) -> tuple[np.ndarray, np.ndarray]:
        """Every stored link's shape as points in degrees (longitude, latitude), and where each link's starts."""
        if not self.links:
            return np.zeros((0, 2)), np.zeros(1, np.intp)
        pts, line_offsets, _shape = coords.decode_lines_many([self._shapes])
        if len(line_offsets) != self.links + 1:
            raise NetworkError("a network record's shapes do not match its links")
        return pts, line_offsets

    @property
    def lines(self):
        """Each stored link's shape as a Shapely LineString, in the order of the links, decoded once."""
        if self._lines is None:
            import shapely

            pts, offsets = self.shape_points()
            self._lines = (shapely.from_ragged_array(shapely.GeometryType.LINESTRING, pts, (offsets,))
                           if self.links else np.empty(0, object))
        return self._lines
