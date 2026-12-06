"""The pack tile cache (architecture 10.1, spike S4, NFR-1).

It keeps the tile entries of the pack tiles and drawing tiles already read,
and the Shapely shapes already decoded from them, up to a size limit. The
least recently used pack tile goes first. Decoded shapes are never changed
once made, so background threads may read them while the main thread works.

The size is an estimate: the tile's entries as held (tiles.Entries, P4-T7b),
and for each shape decoded, its stored bytes times a factor (about 16 bytes a
point, and about 2 points a byte).
"""
from __future__ import annotations

import threading
from collections import OrderedDict

from mapcore.packs import coords, tiles

DECODED_FACTOR = 24  # estimated bytes in memory per stored byte, once decoded
TILE_OVERHEAD = 256  # estimated bytes for the tile's own bookkeeping
INDEX_BYTES = 24     # bytes an entry for the index by feature number, made when first asked for
DEFAULT_LIMIT = 96 * 1024 * 1024


class TileData:
    """The tile entries of one pack tile or drawing tile, with their shapes
    decoded when first asked for."""

    __slots__ = ("entries", "_by_feature", "shapes", "cost", "owner", "drawing", "some", "cuts", "numbers")

    def __init__(self, entries):
        if not isinstance(entries, tiles.Entries):
            entries = tiles.Entries.from_list(entries)
        # Held compactly: a TileEntry and a list per entry cost about 345 bytes each, and at 25 km over
        # southern England the cache held 1.7 million of them, 676 MB (P4-T7b, NFR-3).
        self.entries = entries
        self._by_feature = None
        self.numbers = entries.features  # each entry's feature number, as an array (P4-T3h)
        self.shapes: dict[int, object] = {}
        self.cost = TILE_OVERHEAD + entries.memory + INDEX_BYTES * len(entries)
        self.owner = None  # the cache that holds this tile, told when shapes are decoded
        self.drawing = None  # every shape of the tile, decoded at once, for the map scene (P2-T14c)
        self.some = None  # shapes of single entries decoded by shapes_of, unprepared
        self.cuts = None  # shapes with a regional pack's coverage cut out, for the map scene (P4-T3a)

    @property
    def by_feature(self) -> tiles.FeatureIndex:
        """The entry indexes of each feature number, made when first asked for."""
        got = self._by_feature
        if got is None:
            got = self._by_feature = tiles.FeatureIndex(self.entries.features)
        return got

    def shapes_of(self, indices, box) -> dict:
        """The shapes of some entries, by entry index, unprepared, as drawing_shapes
        would give them. A tile the map has not drawn decodes only these: the visible
        rule needs a few small areas from a tile that may also hold every road."""
        if self.drawing is not None:
            geoms = self.drawing[0]
            return {i: geoms[i] for i in indices}
        import shapely

        some = self.some
        if some is None:
            some = self.some = {}
        missing = [i for i in indices if i not in some and i not in self.shapes]
        kinds = self.entries.kinds
        for kind, decode in ((tiles.COMPACT, coords.to_shapes), (tiles.LINES, coords.to_line_shapes),
                             (tiles.POINTS, coords.to_point_shapes)):
            these = [i for i in missing if kinds[i] == kind]
            if these:
                for i, shape in zip(these, decode(self.entries.datas(these))):
                    some[i] = shape
        for i in missing:
            if kinds[i] == tiles.COVERED:
                some[i] = shapely.box(*box)
        grown = self.entries.sizes(missing) * DECODED_FACTOR
        if grown:
            self.cost += grown
            if self.owner is not None:
                self.owner.grew(grown)
        return {i: self.shapes[i] if i in self.shapes else some[i] for i in indices}

    def drawing_shapes(self, box) -> tuple:
        """Every entry as a Shapely shape, decoded in one go, in entry order: an
        array of shapes, and the feature number of each. A covered note is the
        tile's box. Kept with the tile, so a drawing decodes a tile only once."""
        got = self.drawing
        if got is None:
            import numpy as np
            import shapely

            geoms = np.empty(len(self.entries), object)
            # Shapes a lookup has already decoded, such as for "where am I", are used as they are.
            # So are those the visible rule decoded on their own.
            done = dict(self.some or {})
            done.update(self.shapes)
            for i, shape in done.items():
                geoms[i] = shape
            kinds = self.entries.kinds
            compact = [i for i, k in enumerate(kinds) if k != tiles.COVERED and i not in done]
            for kind, decode in ((tiles.COMPACT, coords.to_shapes), (tiles.LINES, coords.to_line_shapes),
                                 (tiles.POINTS, coords.to_point_shapes)):
                these = [i for i in compact if kinds[i] == kind]
                if these:
                    geoms[these] = decode(self.entries.datas(these))
            for i, k in enumerate(kinds):
                if k == tiles.COVERED:
                    geoms[i] = shapely.box(*box)
            numbers = self.entries.features.astype(np.int64)
            got = self.drawing = (geoms, numbers)
            grown = self.entries.sizes(compact) * DECODED_FACTOR
            self.cost += grown
            if self.owner is not None:
                self.owner.grew(grown)
        return got

    def shape(self, i: int):
        """The decoded, prepared Shapely shape of entry i; None for a covered note."""
        kind = self.entries.kinds[i]
        if kind == tiles.COVERED:
            return None
        shape = self.shapes.get(i)
        if shape is None:
            import shapely

            data = self.entries.data(i)
            if kind == tiles.LINES:
                shape = coords.to_line_shapes([data])[0]
            elif kind == tiles.POINTS:
                shape = coords.to_point_shapes([data])[0]
            else:
                shape = coords.to_shape(data)
            shapely.prepare(shape)
            self.shapes[i] = shape
            grown = len(data) * DECODED_FACTOR
            self.cost += grown
            if self.owner is not None:
                self.owner.grew(grown)
        return shape


class TileCache:
    def __init__(self, limit_bytes: int = DEFAULT_LIMIT):
        self.limit = limit_bytes
        self._items: OrderedDict[tuple, TileData] = OrderedDict()
        self._lock = threading.RLock()
        self._total = 0
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return self._total

    def grew(self, nbytes: int) -> None:
        """A tile in the cache has decoded a shape. The tile is trimmed later, at the next get."""
        with self._lock:
            self._total += nbytes

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._total = 0

    def get(self, key: tuple, load) -> TileData:
        """The cached tile for key, or load() stored in the cache. load
        returns a TileData; it runs under the lock, so a tile is read once."""
        with self._lock:
            found = self._items.get(key)
            if found is not None:
                self._items.move_to_end(key)
                self.hits += 1
                self._trim(keep=key)
                return found
            self.misses += 1
            data = load()
            data.owner = self
            self._items[key] = data
            self._total += data.cost
            self._trim(keep=key)
            return data

    def _trim(self, keep) -> None:
        # The tile just asked for stays, even if it alone is over the limit.
        while self._total > self.limit and len(self._items) > 1:
            key = next(iter(self._items))
            if key == keep:
                self._items.move_to_end(key)
                continue
            gone = self._items.pop(key)
            gone.owner = None  # a shape decoded later in a tile that was let go is not counted
            self._total -= gone.cost
