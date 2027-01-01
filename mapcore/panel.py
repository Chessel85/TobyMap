"""The Information panel's group table (P3-T4a, INF-10, UX section 6).

Every group the panel has is one row here. The registry's panel_groups gives their order and
their Shift and number keys (DP156); this table gives how each behaves:

Within is always smallest first (P6-T104). Every other group starts by distance, nearest first (DEFAULT_SORT, P6-T103), and keeps the order you choose with Ctrl+S until
TobyMap closes or all settings are reset. The orders Ctrl+S goes through are:

* "name", "distance" and "bearing" (clockwise from ahead), for every group (P3-T4d).
* "natural", for a group whose items are made in an order of their own (MapSession._natural_order): Overlapping about a
  line, and a query for a line's areas, from its start; and Search's best match first. It is Within's only order.
* "route", for Bookmarks while a list is a route (P4-T17bg). Such a list starts in route order, the one exception.
* On a subgroup, such as Contained by's Islands, or on an item under it, that subgroup alone is sorted, and "largest
  first" and "smallest first" for areas, and "longest first" and "shortest first" for lines, are added (SIZES, DP338,
  P6-T104); on the group's heading, all of them are. Contained by's Cities and towns has "by population", and starts so (P6-T123).

A list of more than report.PANEL_FIRST is sorted whole, and shows the first of that order (P6-T103).

The core keeps which subgroups are open, by their ids (MapSession.open_subgroup), and each heading says so in "open". One
of more than LONG items closes when what it lists or its order changes, unless the focus is in it, and while closed it
is not listed, so it costs nothing at a move (P6-T104, MapSession._subgroup_open).

* zoom_limited: whether it shows only visible features (ANN-7, DP80, DP160). Contains, Nearby,
  and Passed over are; Within follows the zoom ranges through "where am I"; the others
  show everything from the layers that are switched on.
* about_current: whether it is about the current feature (LOC-4), so its heading names it:
  "Bordering France, 8 items".
* lazy: filled only when it is open, so a step never waits for it (NFR-1, UX 6.1). The three
  groups of Phase 2 are filled as before, so their headings keep their counts at every step.

Each item is a dict the shells show as it is:

* id: the feature's identifier, or for a heading inside a group, such as Contains' "Regions 13",
  an id starting "heading:", which Enter, Space and the map's highlight ignore.
* label: the words shown and said.
* level: 1 for an item straight under the group, 2 for one under a heading, and so on.
* children: for a heading, the items under it.
* expandable: True for an item that can be opened before it has children. Right and Left open
  and close it, never Enter (P6-T83).
* bold: True for the active item, whose label starts "Active," too.
* name, distance_m and bearing_deg: the sort keys. bearing_deg is clockwise from ahead, 0 to 360.
"""
from __future__ import annotations

from dataclasses import dataclass

HEADING_PREFIX = "heading:"
SORTS = ("name", "distance", "bearing")
DEFAULT_SORT = "distance"   # every group's first order, nearest first (P6-T103)
# By size (DP338, P6-T104): "area", largest first, and "area_up", smallest first, for a list of areas; "length", longest
# first, and "length_up", shortest first, for a list of lines. Offered after SORTS, only where every item has a size: in a
# subgroup of one layer, which has an order of its own.
SIZE_UP = "_up"
# "population", most people first, is the first order of Contained by's Cities and towns (P6-T123).
SIZES = ("area", "area_up", "length", "length_up", "population")
LONG = 25   # a subgroup of more items than this closes when what it lists changes (P6-T104)


def sizes_of(size: str | None) -> tuple[str, ...]:
    """The two orders by size of a list of areas ("area") or of lines ("length"); none for any other."""
    return (size, size + SIZE_UP) if size else ()


@dataclass(frozen=True)
class Group:
    id: str
    zoom_limited: bool
    about_current: bool
    lazy: bool
    subgrouped: bool = False   # all its items are in subgroups, each with its own order: the group has none (P6-T105)


GROUPS: dict[str, Group] = {g.id: g for g in [
    Group("within", zoom_limited=False, about_current=False, lazy=False),
    Group("nearby", zoom_limited=True, about_current=False, lazy=False),
    Group("bordering", zoom_limited=False, about_current=True, lazy=True),
    Group("contains", zoom_limited=True, about_current=True, lazy=True, subgrouped=True),
    Group("overlapping", zoom_limited=False, about_current=True, lazy=True, subgrouped=True),
    Group("crossed", zoom_limited=True, about_current=False, lazy=False, subgrouped=True),   # "Passed over"
    Group("search", zoom_limited=False, about_current=False, lazy=True),
    Group("bookmarks", zoom_limited=False, about_current=False, lazy=True, subgrouped=True),
]}


def is_heading(item_id: str | None) -> bool:
    """A heading inside a group, such as Contains' "Regions 13": not a feature."""
    return bool(item_id) and str(item_id).startswith(HEADING_PREFIX)


def opens(entry: dict) -> bool:
    """Whether an item opens and closes (P6-T83)."""
    return bool(entry.get("expandable") or entry.get("children"))


def item(feature_id: str, label: str, name: str, distance_m: float, bearing_deg: float, level: int = 1) -> dict:
    """One item of a group, with its sort keys."""
    return {"id": feature_id, "label": label, "level": level, "name": name,
            "distance_m": distance_m, "bearing_deg": bearing_deg % 360.0}


def heading(key: str, label: str, children: list[dict], name: str | None = None, total: int | None = None,
            closed_label: str | None = None, unlisted: bool = False) -> dict:
    """A heading inside a group, with its items one level below it. `total` is how many the subgroup has, listed or
    not; `closed_label` its words while a long one is closed, which lists none; `unlisted`, that its items were not
    made, as it is closed (P6-T104)."""
    for c in children:
        c["level"] = 2
    return {"id": HEADING_PREFIX + key, "label": label, "level": 1, "name": name or label,
            "children": children, "total": sum(not c.get("report") for c in children) if total is None else total,
            "closed_label": closed_label or label, "unlisted": unlisted}


def walk(items: list[dict]):
    """Every item, and every item under a heading, in order."""
    for i in items:
        yield i
        yield from walk(i.get("children") or [])
