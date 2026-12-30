"""The layer catalogue (P2-T3a; SCP-6, SCP-7, architecture 5.2 and 6.2).

The catalogue is made from the layer definitions in the installed packs, with
the user's own changes on top. The definitions come from the data manager's
layer files (mapdata/config/layers), written into each pack. The user's
changes are kept with the settings, by layer identifier, so they survive a
pack being rebuilt or replaced.

Every part of the core that finds features asks the catalogue which layers
are on: "where am I", change detection, Nearby and the map scene, and from
P2-T5 Crossed and passed. A layer that is off is gone from all of them (SCP-6).

A pack built before P2-T3 has only each layer's id and name. Its layers get
the defaults below: an area layer, on, at every zoom, with no sounds.

Between the pack's definition and the user's changes is the map view in use (P3-T23, DP198,
mapcore/views.py): it may change how a layer is filled, whether its outline and names are drawn,
and whether it is shown and at which zooms. A change of the user's is a change from the view.

TobyMap also has layers of its own, in no pack (own_layers()): the Bookmarks layer (P4-T8f, SCP-6). They come
after the packs' layers, are switched on and off and given a zoom range in the same way, and are marked own,
so a list of the packs' features, such as the query builder's, leaves them out.

A whole group of layers can be switched off (P6-T84). Its layers are then off, whatever their own switches say, and
those are kept, so they come back with the group. A group's switch is kept with the layers' changes, and in a
view of the user's own, under GROUP and the group's name: {"group:Water": {"on": False}}.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

GEOMETRIES = ("area", "line", "point")
LINE_STYLES = ("plain", "special")   # how a line layer is drawn (P2-T17v, DAT-13)
FILLS = ("land", "water", "none", "colours", "plain", "kind", "light_water")   # how an area is painted (P3-T1e, P3-T23,
# P4-T12b); land is colours
DEFAULT_MIN_SIZE = 0.02   # an area must be at least 2% of the zoom distance across (DP80)

# What a layer definition may hold, with the value used when a pack leaves it out.
DEFAULTS = {
    "group": "",
    "geometry": "area",
    "switched_on": True,       # "on" in YAML 1.1 would be read as true, so the definition says switched_on
    "min_zoom_m": 0.0,         # the minimum zoom, the closest at which the layer is visible
    "max_zoom_m": None,        # the maximum zoom, the farthest; None for no limit
    "min_size": DEFAULT_MIN_SIZE,
    "crossing_earcon": None,   # an earcon event, played when a line of the layer is crossed
    "crossing_earcons": None,  # {line type: earcon event}: a line of that type plays its own instead
    "sound": None,             # the sound of its features in "hear its direction" and look around
    "line_style": "plain",     # plain, or special: drawn thicker and in the theme's colour for special lines
    "fill": None,              # land, water or none: how the map paints an area (P3-T1e); None: as before
    "outline": True,           # whether an area's outline is drawn (P3-T23)
    "names": None,             # whether an area's name is drawn on the map; None: when it is filled (P3-T23)
    "say_type": False,         # its items are said with their type after their name: "Broadway (Stop E), bus stop"
}
# What the user can change in the layers list (SCP-7), and the outline (P3-T23).
USER_FIELDS = ("on", "min_zoom_m", "max_zoom_m", "crossing_earcon", "sound", "outline")
GROUP = "group:"   # before a group's name, where its switch is kept among the layers' changes (P6-T84)
# What a map view may set (P3-T23).
VIEW_FIELDS = ("on", "min_zoom_m", "max_zoom_m", "fill", "outline", "names")


@dataclass(frozen=True)
class Layer:
    id: str
    name: str
    group: str = ""
    geometry: str = "area"
    on: bool = True            # shown: its own switch is on, and its group's
    ticked: bool = True        # its own switch, kept while its group is off (P6-T84)
    min_zoom_m: float = 0.0
    max_zoom_m: float | None = None
    min_size: float = DEFAULT_MIN_SIZE
    crossing_earcon: str | None = None
    crossing_earcons: tuple = ()   # (line type, earcon event) pairs, from the layer file
    sound: str | None = None
    line_style: str = "plain"
    fill: str | None = None
    outline: bool = True
    names: bool | None = None
    say_type: bool = False     # its items said with their type after their name (P4-T1f, mapcore.names)
    own: bool = False          # a layer of TobyMap's own, in no pack, such as Bookmarks (P4-T8f)
    changed: tuple = ()        # the fields the user has changed from the view's (or the pack's) layer

    def in_zoom(self, zoom_m: float) -> bool:
        """Whether a zoom distance is within the layer's zoom range (NAV-13)."""
        top = math.inf if self.max_zoom_m is None else self.max_zoom_m
        return self.min_zoom_m <= zoom_m <= top

    def crossing_sound(self, record: dict) -> str | None:
        """The sound for crossing one of the layer's lines: the one its type has, if the layer
        file gives its type one, else the layer's own. A layer switched to no crossing sound is
        silent for every line (SCP-7)."""
        if self.crossing_earcon is None:
            return None
        return dict(self.crossing_earcons).get(record.get("type"), self.crossing_earcon)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "group": self.group, "geometry": self.geometry, "on": self.on,
                "ticked": self.ticked,
                "min_zoom_m": self.min_zoom_m, "max_zoom_m": self.max_zoom_m, "min_size": self.min_size,
                "crossing_earcon": self.crossing_earcon, "sound": self.sound, "outline": self.outline,
                "own": self.own, "changed": list(self.changed)}


def _number(value, field: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a number of metres, 0 or more")
    return number


def checked(field: str, value):
    """A user's change in the type the field wants, or ValueError."""
    if field not in USER_FIELDS:
        raise ValueError(f"{field!r} is not something a user can change in a layer")
    if field in ("on", "outline"):
        if not isinstance(value, bool):
            raise ValueError(f"{field} must be yes or no")
        return value
    if field == "min_zoom_m":
        return _number(value, field)
    if field == "max_zoom_m":
        return None if value is None or value == "" else _number(value, field)
    # A sound: an earcon event, or None for no sound.
    if value is None or value == "":
        return None
    from mapcore.describe import earcon_list

    if value not in {e["event"] for e in earcon_list()}:
        raise ValueError(f"{value!r} is not one of TobyMap's sounds")
    return value


LEVEL_LAYERS = ("regions", "counties", "districts", "parishes")   # named by level, whatever the pack holds


def from_definition(d: dict) -> Layer:
    """A layer from a pack's layer definition, with the defaults for what it leaves out."""
    values = {k: d.get(k, v) for k, v in DEFAULTS.items()}
    if values["geometry"] not in GEOMETRIES:
        values["geometry"] = "area"
    if values["line_style"] not in LINE_STYLES:
        values["line_style"] = "plain"   # a style from a newer pack is drawn plain
    if values["fill"] not in FILLS:
        values["fill"] = None   # a fill from a newer pack is painted as before
    values["min_zoom_m"] = float(values["min_zoom_m"] or 0.0)
    if values["max_zoom_m"] is not None:
        values["max_zoom_m"] = float(values["max_zoom_m"])
    values["min_size"] = float(values["min_size"])
    values["on"] = bool(values.pop("switched_on"))
    values["outline"] = bool(values["outline"])
    values["names"] = None if values["names"] is None else bool(values["names"])
    values["say_type"] = values["say_type"] is True
    by_type = values["crossing_earcons"]
    values["crossing_earcons"] = tuple(sorted((str(k), str(v)) for k, v in by_type.items())) \
        if isinstance(by_type, dict) else ()
    name = d.get("name") or d["id"]
    if d["id"] in LEVEL_LAYERS:   # packs already built carry the old names (P4-T17bb, DP229)
        from mapcore.describe import say

        name = say("layers.level_names." + d["id"])
    return Layer(id=d["id"], name=name, **values)


def own_layers() -> list[Layer]:
    """TobyMap's own layers, in no pack, with their names from the templates (3.4): the Bookmarks layer, a
    point layer on at every zoom, in a group of its own (P4-T8f, DP219 point 4)."""
    from mapcore.bookmarks import LAYER
    from mapcore.describe import say

    return [replace(from_definition({"id": LAYER, "name": say("layers.bookmarks"), "group": say("layers.bookmarks_group"),
                                     "geometry": "point", "switched_on": True}), own=True)]


class LayerCatalogue:
    """The layers of the installed packs, in the packs' order, with the user's changes.

    `changes` is a callable giving the user's changes, {layer id: {field: value}},
    so the catalogue always sees the settings in use, even after they are
    replaced by an import. Changes to layers that no pack has are kept, so they
    come back when a pack with that layer is installed.
    """

    def __init__(self, packs, changes, view=None, own=()):
        self._changes = changes
        self._view = view or (lambda: {})   # {layer id: values} of the map view in use (P3-T23)
        self._defined: dict[str, Layer] = {}
        for pack in packs:
            for d in getattr(pack, "layers", None) or []:
                if d.get("id") and d["id"] not in self._defined:   # the first pack's definition wins
                    self._defined[d["id"]] = from_definition(d)
        for layer in own:   # TobyMap's own layers, after the packs' (own_layers())
            self._defined.setdefault(layer.id, layer)
        # The layers whose items are said with their type after their name, wherever the core names them (P4-T1f).
        from mapcore.names import say_type_layers

        say_type_layers(k for k, layer in self._defined.items() if layer.say_type)

    def _viewed(self, layer: Layer) -> Layer:
        """The pack's layer as the map view in use has it (P3-T23)."""
        theirs = self._view().get(layer.id) or {}
        values = {}
        for field, value in theirs.items():
            if field == "fill":
                if value in FILLS:
                    values["fill"] = value
            elif field == "names":
                values["names"] = bool(value)
            elif field in VIEW_FIELDS:
                try:
                    values[field] = checked(field, value)
                except (ValueError, TypeError):
                    continue   # a mistake in the views file is left out, never stops the map
        return replace(layer, **values) if values else layer

    def _with_changes(self, layer: Layer) -> Layer:
        layer = self._viewed(layer)
        mine = self._changes().get(layer.id) or {}
        values = {}
        for field, value in mine.items():
            try:
                values[field] = checked(field, value)
            except (ValueError, TypeError):
                continue   # a damaged saved change is left out, never stops the map
        if values:
            layer = replace(layer, **values, changed=tuple(f for f in USER_FIELDS if f in values))
        shown = layer.on and (layer.own or self.group_on(layer.group))
        return layer if shown == layer.on == layer.ticked else replace(layer, ticked=layer.on, on=shown)

    def _group_switch(self, switches: dict, group: str, default: bool) -> bool:
        on = (switches.get(GROUP + group) or {}).get("on")
        return on if isinstance(on, bool) else default

    def group_on(self, group: str) -> bool:
        """Whether a group of the packs' layers is switched on (P6-T84): every group is, unless the view in use or
        the user switched it off."""
        return self._group_switch(self._changes(), group, self._group_switch(self._view(), group, True))

    def set_group(self, group: str, on: bool) -> None:
        """Switch a whole group on or off; its layers' own switches are not touched. A change back to the view's is
        forgotten. ValueError for a group no pack has, or a value that is not yes or no."""
        if not isinstance(on, bool) or not any(d.group == group and not d.own for d in self._defined.values()):
            raise ValueError(f"the group {group!r} cannot be set to {on!r}")
        if on == self._group_switch(self._view(), group, True):
            self._changes().pop(GROUP + group, None)
        else:
            self._changes()[GROUP + group] = {"on": on}

    def groups_off(self) -> list[str]:
        """The groups switched off, in display order."""
        return [g for g in dict.fromkeys(d.group for d in self._defined.values() if not d.own) if not self.group_on(g)]

    def layers(self) -> list[Layer]:
        """Every layer, in display order, as the user has them."""
        return [self._with_changes(layer) for layer in self._defined.values()]

    def get(self, layer_id: str) -> Layer | None:
        layer = self._defined.get(layer_id)
        return None if layer is None else self._with_changes(layer)

    def active(self) -> frozenset:
        """The identifiers of the layers that are on."""
        return frozenset(layer.id for layer in self.layers() if layer.on)

    def is_on(self, layer_id: str) -> bool:
        layer = self.get(layer_id)
        return True if layer is None else layer.on

    def groups(self) -> list[tuple[str, list[Layer]]]:
        """The layers in their groups, each group where its first layer is."""
        out: dict[str, list[Layer]] = {}
        for layer in self.layers():
            out.setdefault(layer.group, []).append(layer)
        # Countries, then First-level to Fourth-level divisions, together in that order (P5-T8h, DP255); the rest keep
        # their places after them.
        for name, members in out.items():
            ids = [m.id for m in members]
            if "countries" in ids and any(i in ids for i in LEVEL_LAYERS):
                first = ("countries",) + LEVEL_LAYERS
                ordered = [m for i in first for m in members if m.id == i]
                out[name] = ordered + [m for m in members if m.id not in first]
        items = list(out.items())
        # The Graticule group is listed just after Physical features (P4-T17ai); drawing order is not touched.
        names = [name for name, _ in items]
        if "Graticule" in names and "Physical features" in names:
            graticule = items.pop(names.index("Graticule"))
            items.insert([n for n, _ in items].index("Physical features") + 1, graticule)
        return items

    def change(self, layer_id: str, field: str, value) -> Layer:
        """Change one thing about a layer: see change_many."""
        return self.change_many(layer_id, {field: value})

    def change_many(self, layer_id: str, values: dict) -> Layer:
        """Change several things about a layer at once, all or none. A change back to the
        pack's own value is forgotten, so a later pack with a new default is followed.
        ValueError for an unknown layer or a value that cannot be used, or a minimum zoom
        larger than the maximum, judged on the layer as it will be, not step by step."""
        base = self._defined.get(layer_id)
        if base is None:
            raise ValueError(f"there is no layer {layer_id!r}")
        base = self._viewed(base)   # a change back to the view's value is forgotten
        values = {field: checked(field, value) for field, value in values.items()}
        current = self.get(layer_id)
        low = values.get("min_zoom_m", current.min_zoom_m)
        high = values.get("max_zoom_m", current.max_zoom_m)
        if high is not None and low > high:
            raise ValueError("the minimum zoom must not be larger than the maximum zoom")
        changes = self._changes()
        mine = dict(changes.get(layer_id) or {})
        for field, value in values.items():
            if getattr(base, field) == value:
                mine.pop(field, None)
            else:
                mine[field] = value
        if mine:
            changes[layer_id] = mine
        else:
            changes.pop(layer_id, None)
        return self.get(layer_id)
