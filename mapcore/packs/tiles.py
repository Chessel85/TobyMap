"""Pack tiles and drawing tiles: the grid, and the tile entries in each (architecture 6.3).

The world is split into a grid on longitude and latitude that divides by four
at each tile level. At tile level z there are 2**z columns of 360 / 2**z
degrees and 2**z rows of 180 / 2**z degrees; column 0 starts at 180 degrees
west and row 0 at the South Pole.

A pack tile or drawing tile is stored as one record holding its tile entries:
uint32 count, then for each entry uint32 feature number, uint8 kind, uint32
length, and that many bytes. All numbers are little-endian. Entries are in
order of feature number, then of their bytes.

Kinds:

* COVERED (0): a covered note. The area covers the whole pack tile; no bytes.
* COMPACT (2): part of the area's shape, in compact coordinates (coords.py).
* LINES (3): part of a line feature's shape, from format 3 (P2-T10a).
* POINTS (4): a point feature's points in this tile, from format 3.

Kind 1 was WKB in the spike S2 packs and is refused.
"""
from __future__ import annotations

import struct
from typing import NamedTuple

COVERED, COMPACT, LINES, POINTS = 0, 2, 3, 4
KINDS = (COVERED, COMPACT, LINES, POINTS)
AREA_KINDS = (COVERED, COMPACT)   # what "where am I" looks at: lines and points have no inside
MAX_TILE_LEVEL = 18
# AD-5, from spike S2: a tile entry holds at most this many points, and a
# pack tile at most TILE_POINTS in all its tile entries together, except at
# MAX_TILE_LEVEL, where nothing can be split further.
ENTRY_POINTS = 4000
TILE_POINTS = 20000


class TileEntry(NamedTuple):
    feature: int  # the feature number in this pack
    kind: int
    data: bytes


class Head(NamedTuple):
    """A tile entry's feature number and kind, without its bytes."""
    feature: int
    kind: int


def tile_of(lon: float, lat: float, level: int) -> tuple[int, int]:
    n = 2 ** level
    x = min(n - 1, max(0, int((lon + 180) / 360 * n)))
    y = min(n - 1, max(0, int((lat + 90) / 180 * n)))
    return x, y


def tile_box(level: int, x: int, y: int) -> tuple[float, float, float, float]:
    """West, south, east and north edges of a pack tile, in degrees."""
    n = 2 ** level
    return (x * 360 / n - 180, y * 180 / n - 90, (x + 1) * 360 / n - 180, (y + 1) * 180 / n - 90)


def tile_key(level: int, x: int, y: int) -> str:
    return f"tile/{level}/{x}/{y}"


def drawing_key(drawing_level: int, x: int, y: int) -> str:
    return f"draw/{drawing_level}/{x}/{y}"


def in_grid(level: int, x: int, y: int) -> bool:
    return 0 <= level <= MAX_TILE_LEVEL and 0 <= x < 2 ** level and 0 <= y < 2 ** level


_ENTRY = struct.Struct("<IBI")


def encode_entries(entries) -> bytes:
    entries = sorted(TileEntry(*e) for e in entries)
    out = [struct.pack("<I", len(entries))]
    for feature, kind, data in entries:
        out.append(_ENTRY.pack(feature, kind, len(data)))
        out.append(bytes(data))
    return b"".join(out)


def decode_entries(buf: bytes) -> list[TileEntry]:
    (count,) = struct.unpack_from("<I", buf, 0)
    pos, out = 4, []
    for _ in range(count):
        feature, kind, length = _ENTRY.unpack_from(buf, pos)
        pos += _ENTRY.size
        if pos + length > len(buf):
            raise ValueError("a tile entry runs past the end of its record")
        out.append(TileEntry(feature, kind, bytes(buf[pos:pos + length])))
        pos += length
    if pos != len(buf):
        raise ValueError("a tile record has bytes after its last tile entry")
    return out


class Entries:
    """A tile's entries held compactly, for the tile cache (P4-T7b, NFR-3): each entry's feature number in a
    NumPy array, its kind in a bytes object, and its bytes as a slice of the tile's record, found by an array
    of offsets. A TileEntry per entry cost about 345 bytes as Python objects; this costs about 17 bytes and
    the entry's own. It reads as a sequence of TileEntry, each made when asked for."""

    __slots__ = ("features", "kinds", "offsets", "buf")

    def __init__(self, features, kinds: bytes, offsets, buf: bytes):
        self.features = features   # np.intp, one an entry
        self.kinds = kinds         # one byte an entry
        self.offsets = offsets     # where each entry's bytes start in buf, and how long they are
        self.buf = buf

    @classmethod
    def decode(cls, buf: bytes) -> "Entries":
        """A tile record's entries, checked as decode_entries checks them."""
        import numpy as np

        (count,) = struct.unpack_from("<I", buf, 0)
        features = np.empty(count, np.intp)
        kinds = bytearray(count)
        starts = np.empty(count, np.intp)
        lengths = np.empty(count, np.intp)
        unpack, size, end, pos = _ENTRY.unpack_from, _ENTRY.size, len(buf), 4
        for k in range(count):
            feature, kind, length = unpack(buf, pos)
            pos += size
            if pos + length > end:
                raise ValueError("a tile entry runs past the end of its record")
            features[k] = feature
            kinds[k] = kind
            starts[k] = pos
            lengths[k] = length
            pos += length
        if pos != end:
            raise ValueError("a tile record has bytes after its last tile entry")
        return cls(features, bytes(kinds), _Offsets(starts, lengths), bytes(buf))

    @classmethod
    def from_list(cls, entries) -> "Entries":
        """Entries from (feature number, kind, bytes), in the order given."""
        return cls.decode(_encode_in_order(entries))

    def __len__(self) -> int:
        return len(self.kinds)

    def __bool__(self) -> bool:
        return bool(self.kinds)

    def data(self, i: int) -> bytes:
        return self.offsets.slice(self.buf, i)

    def datas(self, indices) -> list[bytes]:
        return self.offsets.slices(self.buf, indices)

    def sizes(self, indices=None) -> int:
        """The stored bytes of some entries, or of all, together."""
        return self.offsets.total(indices)

    def __getitem__(self, i: int) -> TileEntry:
        if i < 0:
            i += len(self)
        if not 0 <= i < len(self):
            raise IndexError(i)
        return TileEntry(int(self.features[i]), self.kinds[i], self.data(i))

    def __iter__(self):
        datas = self.datas(range(len(self)))
        return (TileEntry(f, k, d) for f, k, d in zip(self.features.tolist(), self.kinds, datas))

    def heads(self):
        """Each entry's feature number and kind, without its bytes: for going through a whole tile."""
        return map(Head, self.features.tolist(), self.kinds)

    def __eq__(self, other) -> bool:
        return list(self) == list(other)

    def __repr__(self) -> str:
        return f"Entries({list(self)!r})"

    @property
    def memory(self) -> int:
        """About how many bytes these entries take."""
        return len(self.buf) + self.features.nbytes + len(self.kinds) + self.offsets.nbytes


class _Offsets:
    """Where each entry's bytes start in the record, and how long they are."""

    __slots__ = ("starts", "lengths")

    def __init__(self, starts, lengths):
        self.starts, self.lengths = starts, lengths

    @property
    def nbytes(self) -> int:
        return self.starts.nbytes + self.lengths.nbytes

    def slice(self, buf: bytes, i: int) -> bytes:
        s = int(self.starts[i])
        return buf[s:s + int(self.lengths[i])]

    def slices(self, buf: bytes, indices) -> list[bytes]:
        import numpy as np

        idx = np.asarray(indices, dtype=np.intp) if not isinstance(indices, range) else np.arange(
            indices.start, indices.stop, indices.step, dtype=np.intp)
        starts = self.starts[idx].tolist()
        ends = (self.starts[idx] + self.lengths[idx]).tolist()
        return [buf[s:e] for s, e in zip(starts, ends)]

    def total(self, indices=None) -> int:
        import numpy as np

        if indices is None:
            return int(self.lengths.sum())
        idx = np.asarray(list(indices) if not isinstance(indices, (list, range)) else indices, dtype=np.intp)
        return int(self.lengths[idx].sum()) if len(idx) else 0


def _encode_in_order(entries) -> bytes:
    entries = [TileEntry(*e) for e in entries]
    out = [struct.pack("<I", len(entries))]
    for feature, kind, data in entries:
        out.append(_ENTRY.pack(feature, kind, len(data)))
        out.append(bytes(data))
    return b"".join(out)


class FeatureIndex:
    """Which entries of a tile belong to each feature: a mapping from feature number to the entry indexes, as
    dict.get and `in` read it, kept as sorted NumPy arrays in place of a list per feature (P4-T7b)."""

    __slots__ = ("numbers", "starts", "counts", "order")

    def __init__(self, features):
        import numpy as np

        features = np.asarray(features, dtype=np.intp)
        order = None
        if len(features) > 1 and (features[1:] < features[:-1]).any():
            order = np.argsort(features, kind="stable").astype(np.intp)
            features = features[order]
        self.numbers, starts, counts = np.unique(features, return_index=True, return_counts=True)
        self.starts = starts.astype(np.intp)
        self.counts = counts.astype(np.intp)
        self.order = order   # None when the entries are already in order of feature number, as packs store them

    def _at(self, number: int) -> int:
        k = int(self.numbers.searchsorted(number))
        return k if k < len(self.numbers) and int(self.numbers[k]) == number else -1

    def __len__(self) -> int:
        return len(self.numbers)

    def __contains__(self, number) -> bool:
        return self._at(number) >= 0

    def __iter__(self):
        return iter(self.numbers.tolist())

    def get(self, number, default=None):
        k = self._at(number)
        if k < 0:
            return default
        s = int(self.starts[k])
        if self.order is None:
            return range(s, s + int(self.counts[k]))
        return self.order[s:s + int(self.counts[k])].tolist()

    def __getitem__(self, number):
        got = self.get(number)
        if got is None:
            raise KeyError(number)
        return got

    def present(self, numbers) -> list[int]:
        """The feature numbers among numbers (a set, or any collection) that have entries here; whichever is
        fewer is gone through, as a tile may hold thousands of roads."""
        import numpy as np

        if len(numbers) < len(self.numbers):
            asked = np.fromiter(numbers, np.intp, len(numbers))
            if not len(asked):
                return []
            k = np.minimum(self.numbers.searchsorted(asked), len(self.numbers) - 1)
            return asked[self.numbers[k] == asked].tolist() if len(self.numbers) else []
        return [n for n in self.numbers.tolist() if n in numbers]

    def entries_for(self, numbers):
        """The entry indexes of some feature numbers that are here, each feature's together in the order given,
        and the feature number of each: two NumPy arrays."""
        import numpy as np

        asked = np.asarray(numbers, dtype=np.intp)
        if not len(asked):
            return np.empty(0, np.intp), np.empty(0, np.intp)
        k = self.numbers.searchsorted(asked)
        starts, counts = self.starts[k], self.counts[k]
        total = int(counts.sum())
        first = np.cumsum(counts) - counts   # where each feature's entries start in the answer
        idx = np.arange(total, dtype=np.intp) + np.repeat(starts - first, counts)
        if self.order is not None:
            idx = self.order[idx]
        return idx, np.repeat(asked, counts)

    @property
    def nbytes(self) -> int:
        return self.numbers.nbytes + self.starts.nbytes + self.counts.nbytes + (
            0 if self.order is None else self.order.nbytes)
