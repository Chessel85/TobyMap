"""A tile's entries held compactly in the tile cache, and the index by feature number (P4-T7b, NFR-3)."""
import sys

import numpy as np
import pytest

from mapcore.packs import tiles
from mapcore.store.cache import TileData

ENTRIES = [(3, tiles.COMPACT, b"abc"), (3, tiles.LINES, b"de"), (7, tiles.COVERED, b""),
           (9, tiles.POINTS, b"fghi"), (12, tiles.COMPACT, b"j")]


def test_compact_entries_read_as_the_tile_entries():
    record = tiles.encode_entries(ENTRIES)
    got = tiles.Entries.decode(record)
    assert len(got) == 5
    assert list(got) == tiles.decode_entries(record)
    assert got == [tiles.TileEntry(*e) for e in ENTRIES]
    assert got[1] == tiles.TileEntry(3, tiles.LINES, b"de")
    assert got[-1].data == b"j"
    assert got.data(3) == b"fghi"
    assert got.datas([4, 0]) == [b"j", b"abc"]
    assert got.sizes() == 10 and got.sizes([0, 3]) == 7
    assert [tuple(h) for h in got.heads()] == [(f, k) for f, k, _ in ENTRIES]
    assert got.kinds[2] == tiles.COVERED
    assert got.features.dtype == np.intp


def test_compact_entries_refuse_a_damaged_record():
    record = tiles.encode_entries(ENTRIES)
    with pytest.raises(ValueError):
        tiles.Entries.decode(record + b"\x00")
    with pytest.raises(ValueError):
        tiles.Entries.decode(record[:-1])


def test_an_empty_tile():
    data = TileData([])
    assert not data.entries and len(data.entries) == 0
    assert len(data.by_feature) == 0 and 5 not in data.by_feature
    assert data.by_feature.present({1, 2}) == []


def test_the_index_by_feature_number():
    index = TileData(ENTRIES).by_feature
    assert len(index) == 4 and list(index) == [3, 7, 9, 12]
    assert 9 in index and 8 not in index and 13 not in index and 0 not in index
    assert list(index[3]) == [0, 1] and list(index.get(12)) == [4]
    assert index.get(8, ()) == ()
    with pytest.raises(KeyError):
        index[8]
    assert sorted(index.present({1, 3, 12, 40})) == [3, 12]    # fewer asked than held
    assert index.present({3, 7, 9, 12, 40, 41}) == [3, 7, 9, 12]   # more asked than held
    idx, owners = index.entries_for([12, 3])
    assert idx.tolist() == [4, 0, 1] and owners.tolist() == [12, 3, 3]
    assert [len(a) for a in index.entries_for([])] == [0, 0]


def test_the_index_when_entries_are_not_in_order():
    index = tiles.FeatureIndex(np.array([5, 2, 5, 1], np.intp))
    assert list(index) == [1, 2, 5]
    assert sorted(index[5]) == [0, 2]
    idx, owners = index.entries_for([5, 1])
    assert sorted(idx.tolist()[:2]) == [0, 2] and idx.tolist()[2] == 3 and owners.tolist() == [5, 5, 1]


def test_a_tile_costs_what_it_holds():
    """Each entry costs tens of bytes beside its own, not hundreds: 10,000 small entries in well under 1 MB."""
    many = [(n, tiles.COMPACT, b"x" * 8) for n in range(10_000)]
    data = TileData(tiles.Entries.decode(tiles.encode_entries(many)))
    held = data.entries.memory + sys.getsizeof(data.entries.buf) - len(data.entries.buf)
    assert held - 10_000 * 8 < 10_000 * 40      # beside each entry's 8 bytes; a TileEntry cost about 345
    assert data.cost >= held   # the cache counts at least what is held
    assert data.cost < 10_000 * (8 + 70)
