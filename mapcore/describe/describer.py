"""What the application says about the location (P1-T7; ANN-1, LOC-1, LOC-2, LOC-7, INF-7).

Pure functions over areas, distances and the world state. They return text; the
session decides when to speak it.
"""
from __future__ import annotations

import math

from mapcore.describe import say
from mapcore.describe import words
from mapcore.geo import formats

HERE_M = 1.0   # closer than this, an item is "here", with no distance or direction (P2-T18e)
# A line closer than this is one you are on: listed in Within, "On A2", not in Nearby. Wider than HERE_M, as a
# point on the network's own line can be up to the stored line's 2 metre simplification off it (the PO, 11 December
# 2026).
ON_LINE_M = 3.0
# The layer whose area is "its country" in the normal preset's place when nothing changed (DP162).
# Named here so the continents of Phase 3 (P3-T1e), larger than a country, are not taken for it.
COUNTRY_LAYER = "countries"


def population(record: dict) -> float | None:
    """A place's population: Wikidata's, else OpenStreetMap's; None when neither is a number above 0."""
    for value in (((record.get("facts") or {}).get("population") or {}).get("value"), record.get("population")):
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            continue
    return None


# At, On and Near (P6-T21, DP315, LOC-5): what Space and a step say first, from the visible points and lines.
# The near distance: this share of the scale. The scale is drawn about half the map's width from its centre, so a
# fifth of it is about a tenth of the visible map's width: 200 metres at 1 kilometre, 5 kilometres at 25.
NEAR_SHARE = 0.2
# A point closer than this is one you are at: the distance Nearby calls "here" (P2-T18e).
AT_M = HERE_M
# A line closer than this share of the step, or ON_LINE_M, whichever is more, is one you are on, so a step at a wide
# scale can still land on a road: 100 metres with a 1 kilometre step.
ON_SHARE = 0.1
# Roads by class, most significant first, as the importance record ranks them (mapdata/config/importance.yaml), for
# features whose shown from scale is the same or missing. Any other type ranks with the first, so a town and a
# motorway drawn from the same scale are told apart by population, then distance.
ROAD_CLASSES = ("motorway", "trunk road", "primary road", "secondary road", "tertiary road", "unclassified road",
                "residential street", "living street", "pedestrian street", "road", "busway", "service road",
                "bridleway", "cycle path", "footpath", "track", "path", "steps")


class Spot:
    """What At, On or Near names: kind ("at", "on" or "near") and the feature. Its id holds both, so a step from
    "Near the M3" to "On the M3" is a change, and says it (P6-T21)."""

    __slots__ = ("kind", "area", "distance_m")

    def __init__(self, kind: str, area, distance_m: float):
        self.kind, self.area, self.distance_m = kind, area, distance_m

    @property
    def id(self) -> str:
        return f"{self.kind}:{self.area.id}"

    @property
    def name(self):
        return self.area.name

    def __repr__(self) -> str:
        return f"Spot({self.kind!r}, {str(self.area.name)!r}, {self.distance_m:.0f})"


def has_own_name(area) -> bool:
    """Whether a feature has a name of its own: not empty, not its type's words ("Tertiary road" for a tertiary road),
    and not "Unnamed ..." (the stages' words for a feature OpenStreetMap gives no name), as the shown-from stage tells
    them. One with none is never named by At, On or Near: "Near Tertiary road" says nothing (P6-T21)."""
    name = str(area.name or "").strip().lower()
    kind = str((area.record or {}).get("type") or "").strip().lower()
    return bool(name) and name != kind and not name.startswith("unnamed")


def widest_m(record: dict, layer_widest: float | None) -> float:
    """The widest scale a feature is drawn at, in metres: its own shown from scale, but never wider than its layer's
    widest scale, which is also what a feature with none counts as; a layer with no limit counts as drawn at every
    scale (P6-T21, "most significant"). The cap matters: shown from scales are set layer by layer, for about 25 of a
    layer in a view, so in a layer with few features, such as Louisville's railways, even a minor one is shown from
    1,000 kilometres, and would come before every town and motorway."""
    widest = math.inf if layer_widest is None else float(layer_widest)
    shown = record.get("shown_from_km")
    if isinstance(shown, (int, float)):
        return min(float(shown) * 1000.0, widest)
    return widest


def significance(near, layer_widest: float | None) -> tuple:
    """The order of significance, most significant first, as a key to sort by: drawn from the widest scale, then by
    road class, then by population, then the nearer (P6-T21, DP315)."""
    record = near.area.record or {}
    kind = record.get("type")
    rank = ROAD_CLASSES.index(kind) if kind in ROAD_CLASSES else 0   # the class orders roads among themselves only
    return (-widest_m(record, layer_widest), rank, -(population(record) or 0.0), near.distance_m, near.area.id)


def at_on_near(nears, geometry, layer_widest, on_m: float, near_m: float, leave_out=(), said_names=()) -> Spot | None:
    """At, On or Near (P6-T21, DP315): the most significant visible point you are at; else the most significant line
    you are on; else the most significant point or line within near_m. None when there is none. `nears` are Store
    Near results, already only the visible ones; `geometry` gives a feature's "point" or "line"; `layer_widest` a
    layer's widest scale in metres, or None for no limit. Nothing is said twice: a feature whose id is in leave_out,
    such as the current feature said as "here", or whose name is the name of an area said, as Paris in the
    department of Paris, is passed over. Nothing is kept from the step before."""
    names = {str(s) for s in said_names}
    usable = [n for n in nears if n.area.id not in leave_out and str(n.area.name) not in names
              and n.distance_m <= near_m and has_own_name(n.area)]
    if not usable:
        return None

    def best(found):
        return min(found, key=lambda n: significance(n, layer_widest(n.area.layer)), default=None)

    for kind, wanted, reach in (("at", "point", AT_M), ("on", "line", on_m)):
        n = best([n for n in usable if geometry(n.area) == wanted and n.distance_m < reach])
        if n is not None:
            return Spot(kind, n.area, n.distance_m)
    n = best(usable)
    return Spot("near", n.area, n.distance_m)


def spot_text(spot: Spot, place: str | None = None) -> str:
    """"At St Marys Church", "On the M3", "Near Fletching", before the place when it is given: "Near Fletching.
    East Sussex, England, United Kingdom"."""
    name = words.name_after_at(str(spot.name))
    if place is None:
        return say(f"place.{spot.kind}_alone", name=name)
    return say(f"place.{spot.kind}", name=name, place=place)


SAME_SIZE = 0.01   # two areas of one name within this share of each other's size are the same land, said once


def same_land(a, b) -> bool:
    """Whether two areas of one name are the same land: one is named from the other, as a distant part is from
    its region (DP191), or is the other's parent, as French Guiana the country unit is of its region (DP86), or
    they are within SAME_SIZE of each other's size."""
    if a.name != b.name:
        return False
    ra, rb = getattr(a, "record", None) or {}, getattr(b, "record", None) or {}
    if ra.get("named_from") == b.id or rb.get("named_from") == a.id or rb.get("parent") == a.id \
            or ra.get("parent") == b.id:
        return True
    sa, sb = getattr(a, "area_km2", None), getattr(b, "area_km2", None)
    return sa is not None and sb is not None and abs(sa - sb) <= SAME_SIZE * max(sa, sb)


def said_once(areas) -> list:
    """The areas, leaving out one that is the same land as a smaller one already there, with its name, so it is
    said once: Hawaii the region and Hawaii the distant part of the United States (DP191, DP71)."""
    out = []
    for a in areas:
        if not any(same_land(a, b) for b in out):
            out.append(a)
    return out


def area_names(areas) -> list[str]:
    """The areas' names, smallest first, with "disputed" after the largest disputed one, so it is said once
    (P3-T2c, ANN-6). The same land in two layers, with one name, is said once."""
    areas = said_once(areas)
    names = [a.name for a in areas]
    last = max((i for i, a in enumerate(areas) if (getattr(a, "record", None) or {}).get("disputed")), default=None)
    if last is not None:
        names[last] = say("place.disputed", name=names[last])
    return names


def changed_areas(old, new) -> list:
    """ANN-1: the areas of the new place that were not in the old one, from
    smallest to largest. `old` and `new` are lists of areas, smallest first.
    Nothing changed gives an empty list: only the tick plays."""
    seen = {a.id for a in old}
    return [a for a in new if a.id not in seen]


def zoom_change_text(old, new, why_none: str | None = None) -> str:
    """What a zoom says of the place when what Space would say has changed (P4-T14a, the PO's notes on checklist
    steps 1.9 and 1.10): the smallest area added; if none was added but some went, the smallest left; with none
    left, why. `old` and `new` are the areas as said, smallest first. When nothing was said before (no data at the
    old zoom), the whole place is said, as there is nothing to hear it against."""
    kept = said_once(new)
    if not old:
        return place_text(new, why_none)
    before = {a.id for a in old}
    added = [a for a in kept if a.id not in before]
    if added:
        return area_names(added[:1])[0]
    if kept and before - {a.id for a in new}:
        return area_names(kept[:1])[0]
    return place_text(new, why_none)


def place_text(areas, why_none: str | None = None) -> str:
    """The smallest area and its parents, such as "England, United Kingdom" (LOC-2).
    No place is ever blank (LOC-3). why_none, when there are areas here but none is
    said: "layers_off", every one is in a layer that is switched off (LOC-6, SCP-6),
    or "out_of_zoom", every one is in a layer outside its zoom range (DP160). It is
    said, so you are never left in silence."""
    if not areas:
        return say(f"place.{why_none}") if why_none else say("place.none")
    return say("place.list_separator").join(area_names(areas))


def announcement(old, new, why_none: str | None = None, say_area: str = "changed",
                 always: bool = False, old_near=None, new_near=None) -> str | None:
    """What to say after a move, or None when only the tick plays (ANN-1). say_area is the
    verbosity switch (ACC-5, DP144): "changed", every area that changed; "smallest", only the
    smallest of them; "whole", the whole place, as Where am I says it; "off", nothing.
    always is the switch to say the place even when nothing changed (P2-T17q, DP162).
    old_near and new_near are the At, On or Near of the old and new places (at_on_near, a Spot). It is
    treated as any other part of the place (P4-T17am, the PO's answer to R2, P6-T21): said first when it
    changes, "Near Southampton. Hampshire"; not said again while it stays the same, nor when there is
    none, nor when you step off a feature to near the same one. "smallest" says it alone, as it is the most exact part of the place."""
    if say_area == "off":
        return None
    near = new_near if new_near is not None and getattr(old_near, "id", None) != new_near.id else None
    if (near is not None and near.kind == "near" and old_near is not None and old_near.kind in ("at", "on")
            and old_near.area.id == near.area.id):
        near = None   # stepped off it to near it: nothing new, as On to nothing says nothing (ANN-2)
    changed = changed_areas(old, new)
    if say_area == "whole":
        if not (changed or near is not None or (not new and old) or always):
            return None
        text = place_text(new, why_none)
        return _spot_said(new_near, text) if new_near is not None else text
    if changed:
        text = say("place.list_separator").join(area_names(changed[:1] if say_area == "smallest" else changed))
    elif not new and (old or always):
        text = place_text(new, why_none)
    elif always:
        text = unchanged_place(new, say_area)
    else:
        text = None
    if near is None:
        return text
    if text is None or say_area == "smallest":
        return _spot_said(near)
    return _spot_said(near, text)


def _spot_said(spot, place: str | None = None) -> str:
    """A Spot's words, or "Near" for anything else with a name, as the earlier towns were."""
    if not isinstance(spot, Spot):
        spot = Spot("near", spot, 0.0)
    return spot_text(spot, place)


def unchanged_place(areas, say_area: str) -> str:
    """The place said when nothing changed and the switch says to say it anyway (P2-T17q, DP162):
    "smallest", the smallest area; "changed", the smallest area and its country, or the largest
    area where there is no country, such as at sea; "whole", the whole place."""
    if say_area == "whole":
        return place_text(areas)
    said = [areas[0]]
    if say_area == "changed":
        top = next((a for a in areas if a.layer == COUNTRY_LAYER), areas[-1])
        if top is not areas[0]:
            said.append(top)
    return say("place.list_separator").join(area_names(said))


def zoom_step_text(world, units: str) -> str:
    return say("movement.zoom_step", zoom=words.distance_text(world.zoom_m, units),
               step=words.distance_text(world.step_m, units))


def facing_text(world) -> str:
    """The way the user faces: a compass point in north-fixed and cardinal facing,
    such as "east", and the exact degrees in free facing, such as "47 degrees"."""
    if world.orientation == "free":
        return say("bearing.degrees", value=formats.bearing_parts(world.heading, "exact").value)
    return words.heading_text(world.heading)


def heading_report(world, units: str) -> str:
    """H (LOC-7): "Facing north. North-fixed. Stepping. Zoom 5 kilometres, step 250 metres." """
    return say("movement.heading", facing=say("movement.facing", heading=facing_text(world)),
               orientation=say(f"movement.orientation.{world.orientation}"),
               mode=say(f"movement.mode.{world.movement_mode}"),
               zoom=words.distance_text(world.zoom_m, units), step=words.distance_text(world.step_m, units))


def facing(world) -> float | None:
    """The heading sound in space is relative to: the way the user faces in cardinal and
    free facing, or None in north-fixed (NAV-12, SON-2)."""
    return None if world.orientation == "north-fixed" else world.heading


def words_facing(world, settings) -> float | None:
    """The heading spoken directions are measured from: as facing(), but only when the
    setting asks for directions from the way you face (DP159). Otherwise None, and every
    direction is a compass direction in the chosen format, in every orientation."""
    return facing(world) if settings["relative_directions"] else None


def nearby_label(near, units: str, bearing: str, heading: float | None = None) -> str:
    """One Nearby item: the area, and the distance and direction to its nearest point (INF-3),
    relative to the way the user faces when heading is given (NAV-12)."""
    key = "nearby.here" if near.distance_m < HERE_M else "nearby.item"   # such as a station you went to (P2-T18e)
    return say(key, name=near.area.name, distance=words.distance_text(near.distance_m, units),
               direction=words.direction_text(near.bearing_deg, bearing, heading))
