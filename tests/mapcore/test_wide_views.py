"""Wide views with a regional pack open (P4-T3h; NFR-1, NFR-3, PLT-4).

With the England pack open, zoomed out over England, Nearby took 350 seconds and the drawing 20: they read England's
pack tiles, every street and footpath in them, for layers not shown at that zoom. Now:

* at a zoom the regional pack does not draw (draw_below_km and wider), Nearby and Crossed and passed use the world
  pack alone, as the drawing does (Store.wide_skip);
* the drawing decodes only the entries of the layers shown, from the compact feature table
  (Store.entries_of_layers), and reads no record for a colour, an interval or a merge it does not need.
"""
import numpy as np
import pytest

from mapcore.packs.pack import Pack
from mapcore.store import Store

WINCHESTER = (51.0590, -1.3074)   # the middle of the Winchester sample's covered pack tile (test_combining)


@pytest.fixture(scope="module")
def both(test_pack, test_region_pack):
    store = Store([Pack(test_pack, check_app=False), Pack(test_region_pack, check_app=False)])
    yield store
    store.close()


def _regional(store) -> int:
    return next(p for p in range(len(store.packs)) if store.coverage(p) is not None)


def test_the_regional_pack_is_left_out_from_its_draw_below_zoom(both):
    region = _regional(both)
    below = both.coverage(region).draw_below_km
    assert both.wide_skip(None) == frozenset()
    assert both.wide_skip(below / 2) == frozenset()
    assert both.wide_skip(below) == {region}
    assert both.wide_skip(below * 4) == {region}


def test_a_wide_nearby_is_the_world_packs_alone(both, test_pack):
    region = _regional(both)
    zoom_km = both.coverage(region).draw_below_km
    world = Store([Pack(test_pack, check_app=False)])
    try:
        wide = both.nearby(*WINCHESTER, radius_m=20_000, limit=40, zoom_km=zoom_km)
        alone = world.nearby(*WINCHESTER, radius_m=20_000, limit=40)
    finally:
        world.close()
    assert [n.area.id for n in wide] == [n.area.id for n in alone]
    assert all(n.distance_m == pytest.approx(m.distance_m) for n, m in zip(wide, alone))


def test_a_close_nearby_still_asks_the_regional_pack(both):
    close = both.nearby(*WINCHESTER, radius_m=2_000, limit=40, zoom_km=5.0)
    every = both.nearby(*WINCHESTER, radius_m=2_000, limit=40)
    assert [n.area.id for n in close] == [n.area.id for n in every]
    assert any(n.area.layer == "parishes" for n in every)   # only the regional pack has parishes


def test_a_wide_path_search_is_the_world_packs_alone(both):
    lat, lon = WINCHESTER
    path = [(lat, lon - 0.05), (lat, lon + 0.05)]
    zoom_km = both.coverage(_regional(both)).draw_below_km
    wide = both.along_path(path, 50.0, zoom_km=zoom_km)
    assert all(p.area.layer != "parishes" for p in wide)
    close = both.along_path(path, 50.0, zoom_km=1.0)
    assert [(p.area.id, p.kind) for p in close] == [(p.area.id, p.kind) for p in both.along_path(path, 50.0)]


def test_a_tiles_entries_are_chosen_by_layer_from_the_table(both):
    region = _regional(both)
    index = both._indexes[region]
    level = index.pack.tile_levels[-1]
    xs, ys = index._tile_index[("tile", level)]
    data = next(d for d in (both._tile(region, "tile", level, int(x), int(y)) for x, y in zip(xs, ys))
                if len({index.layer_of_number(e.feature) for e in d.entries}) > 1)
    layers = {index.layer_of_number(e.feature) for e in data.entries}
    one = sorted(layers)[0]
    got = both.entries_of_layers(region, data, {one})
    assert got == [i for i, e in enumerate(data.entries) if index.layer_of_number(e.feature) == one]
    assert both.entries_of_layers(region, data, layers) is None   # all of them
    assert isinstance(data.numbers, np.ndarray)


def test_a_layer_whose_records_name_no_intervals_is_known(both, test_pack, monkeypatch):
    world = both._world
    assert not both.layer_has_intervals(world, "countries")
    assert not both.layer_has_intervals(world, "rivers")
    # A layer whose records name intervals, as the world pack's lines of latitude and longitude all do.
    fresh = Store([Pack(test_pack, check_app=False)])
    try:
        pack = fresh._indexes[0].pack
        real = pack.feature
        monkeypatch.setattr(pack, "feature", lambda n: {**real(n), "intervals": [1, 5]})
        assert fresh.layer_has_intervals(0, "rivers")
    finally:
        fresh.close()


def test_features_one_pack_holds_need_no_record_to_be_drawn(both):
    region = _regional(both)
    shared_layer = next(layer for layer, packs in both._layer_packs.items() if len(packs) > 1)
    shared = both.shared_ids(shared_layer)
    assert shared is not None
    index = both._indexes[region]
    table = index._table
    names = list(table.layer_names)
    for n in np.flatnonzero(table.layer_codes == names.index(shared_layer)).tolist():
        facts = both.table_facts(region, n)
        if table.ids.one(n) in shared:
            assert facts is None   # its record is merged with the other pack's
        else:
            assert facts is not None and facts[1] == shared_layer
