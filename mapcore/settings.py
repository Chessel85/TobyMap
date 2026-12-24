"""Settings (PLT-5, ANN-5, LOC-1): the schema in settings.yaml, the values, saving and restoring.

The user's changes to layers are kept here too, by layer identifier (SCP-6).

The values are plain JSON-able data, so the desktop keeps them in a file and
the web version in the browser. Your keys are kept with them (ACC-3): the key map
chosen, and the keys you changed on top of it, never a full copy (P3-T31a).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from mapcore import load_yaml

SCHEMA_FILE = Path(__file__).resolve().parent / "settings.yaml"


# Settings renamed since they were first saved: old id -> new id. A saved value
# under the old id is kept under the new one.
RENAMED = {"crossed_earcon": "earcon_on_crossed_added"}
# The beacon's source can be a bookmark (P4-T8g, SON-10): "bookmark:" and a JSON pair [list name, name].
BEACON_BOOKMARK = "bookmark:"
# The switches a verbosity preset sets (P2-T11, DP144).
PRESET_SWITCHES = ("say_area", "say_zoom_step", "say_heading", "say_heading_on_step")


@lru_cache(maxsize=1)
def schema() -> dict:
    data = load_yaml(SCHEMA_FILE.read_text(encoding="utf-8"))
    for tab in data["tabs"]:
        each = tab.pop("each_earcon", None)
        if each:
            tab["fields"] += earcon_fields(each)
            tab["list_label"] = each["list_label"]
            tab["earcons"] = earcon_rows(each)
    return data


def listed_earcons() -> list[dict]:
    """The earcons in the Earcons tab's list: all but the beacon, whose settings are in the
    Sound tab (P2-T17p)."""
    from mapcore.describe import earcon_list

    return [e for e in earcon_list() if e.get("listed", True)]


def earcon_fields(each: dict) -> list[dict]:
    """A switch, a volume and an own file for every earcon in the list (P2-T8, P2-T17p; SON-6,
    SON-7, SON-8, DP163). Every earcon is on at first, at 100 percent. The file is a
    "sound_file": the desktop keeps its path, the web version the name of the file kept in
    the browser."""
    out = []
    for e in listed_earcons():
        out.append({"id": f"earcon_on_{e['event']}", "label": each["on_label"].format(name=e["label"]),
                    "kind": "yes_no", "default": True, "earcon": e["event"]})
        out.append({"id": f"earcon_volume_{e['event']}", "label": each["volume_label"].format(name=e["label"]),
                    "kind": "number", "default": 100, "min": 0, "max": 100, "earcon": e["event"]})
        out.append({"id": f"earcon_{e['event']}", "label": each["file_label"].format(name=e["label"]),
                    "kind": "sound_file", "default": "", "earcon": e["event"], "name": e["label"]})
    return out


def earcon_rows(each: dict) -> list[dict]:
    """The Earcons tab's list, for the shells: each earcon's name, and the ids of its check box,
    its volume and its own file, which are shown for the earcon chosen in the list (P2-T17p)."""
    return [{"event": e["event"], "label": e["label"], "on": f"earcon_on_{e['event']}",
             "volume": f"earcon_volume_{e['event']}", "file": f"earcon_{e['event']}"} for e in listed_earcons()]


def fields() -> dict[str, dict]:
    """Every setting: the Settings dialog's, and those changed elsewhere, such as shape mode's view (P6-T28)."""
    out = {f["id"]: f for tab in schema()["tabs"] for f in tab["fields"]}
    out.update((f["id"], f) for f in schema().get("elsewhere", ()))
    return out


def defaults() -> dict:
    # a list is copied, so a change to one Settings' value never reaches the schema's (P5-T13t)
    return {fid: list(f["default"]) if isinstance(f["default"], list) else f["default"] for fid, f in fields().items()}


def presets() -> dict[str, dict]:
    """The verbosity presets: the switches each one sets (P2-T11; ACC-5, DP144)."""
    return schema().get("presets", {})


def preset_matching(values: dict) -> str:
    """The preset whose switches are all as in values, or "custom"."""
    for name, switches in presets().items():
        if all(values.get(k) == v for k, v in switches.items()):
            return name
    return "custom"


def beacon_bookmark_value(list_name: str, name: str) -> str:
    """The beacon_target value that means this bookmark, by its list and its name."""
    return BEACON_BOOKMARK + json.dumps([list_name, name], ensure_ascii=False)


def beacon_bookmark(value: str) -> tuple[str, str] | None:
    """(list name, name) from a beacon_target value that means a bookmark, else None."""
    if not value.startswith(BEACON_BOOKMARK):
        return None
    try:
        pair = json.loads(value[len(BEACON_BOOKMARK):])
    except ValueError:
        return None
    if isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, str) for x in pair):
        return pair[0], pair[1]
    return None


def checked(field_id: str, value):
    """The value in the type the field wants, or ValueError."""
    f = fields().get(field_id)
    if f is None:
        raise ValueError(f"unknown setting {field_id!r}")
    kind = f["kind"]
    if kind == "yes_no":
        if not isinstance(value, bool):
            raise ValueError(f"{field_id} must be yes or no")
        return value
    if kind == "choice":
        if field_id == "beacon_target" and isinstance(value, str) and beacon_bookmark(value) is not None:
            return value
        if value not in [c[0] for c in f["choices"]]:
            raise ValueError(f"{value!r} is not a choice for {field_id}")
        return value
    if kind == "layers":   # layer ids, such as the layers Up stops beside the road at (P5-T13t)
        if not isinstance(value, (list, tuple)) or not all(isinstance(v, str) for v in value):
            raise ValueError(f"{field_id} must be a list of layers")
        return list(dict.fromkeys(v.strip() for v in value if v.strip()))
    if kind in ("text", "sound_file"):
        if not isinstance(value, str):
            raise ValueError(f"{field_id} must be text")
        return value.strip()
    number = float(value)
    if not f["min"] <= number <= f["max"]:
        raise ValueError(f"{field_id} must be from {f['min']} to {f['max']}")
    if f.get("multiple") and number % f["multiple"]:   # shape mode's rows and columns (P6-T68)
        raise ValueError(f"{field_id} must be a multiple of {f['multiple']}")
    return int(number) if number == int(number) else number


def reference_areas_checked(items) -> list[dict]:
    """Reference areas as kept (P6-T12, DP311): each {"id", "name", "km2"}, with a feature identifier, a name and a
    size above 0; anything else is left out, and an identifier is kept once."""
    out, seen = [], set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        identifier, name, km2 = item.get("id"), item.get("name"), item.get("km2")
        if not (isinstance(identifier, str) and identifier and isinstance(name, str) and name
                and isinstance(km2, (int, float)) and not isinstance(km2, bool) and km2 > 0) or identifier in seen:
            continue
        seen.add(identifier)
        out.append({"id": identifier, "name": name, "km2": float(km2)})
    return out


class Settings:
    def __init__(self, values: dict | None = None, keys: dict | None = None, layers: dict | None = None,
                 view: str | None = None, views: dict | None = None, keymap: str | None = None,
                 reference_areas: list | None = None):
        self.values = defaults()
        # Your reference areas (P6-T12, DP311): [{"id", "name", "km2"}], each kept with its name and size, so it
        # works when its pack is not open.
        self.reference_areas: list[dict] = reference_areas_checked(reference_areas)
        # The map view in use, a built-in one's id or the name of one of the user's, and the user's own views,
        # by name: {"name": {"base": "political", "layers": {layer id: {field: value}}}} (P3-T23, DP198).
        self.view: str | None = view if isinstance(view, str) and view else None
        self.views: dict[str, dict] = {str(k): dict(v) for k, v in (views or {}).items() if isinstance(v, dict)}
        self.keys: dict[str, str] = {str(k): str(v or '') for k, v in (keys or {}).items()}  # your keys: command -> key
        # The key map your keys are on top of (P3-T31a). None in settings saved before key maps: the
        # session then picks the one for your system and version, and your keys stay as they were.
        self.keymap: str | None = keymap if isinstance(keymap, str) and keymap else None
        # The user's changes to layers, by layer id: {"regions": {"on": False}} (SCP-6, SCP-7).
        self.layers: dict[str, dict] = {k: dict(v) for k, v in (layers or {}).items() if isinstance(v, dict)}
        values = dict(values or {})
        # The one volume for every earcon is gone (P2-T17p, DP163): a value saved before becomes
        # each earcon's own volume, so nothing sounds louder than it did.
        old_volume = values.pop("earcon_volume", None)
        if old_volume is not None:
            for e in listed_earcons():
                values.setdefault(f"earcon_volume_{e['event']}", old_volume)
        # Draw the map became Map curtain, the opposite way round (P5-T13aj): your setting is kept, turned round.
        if "draw_map" in values:
            old = values.pop("draw_map")
            if "map_curtain" not in values and isinstance(old, bool):
                values["map_curtain"] = not old
        # Shape mode's thicker outline, three times as thick, became an edge thickness from 0 to 5 (P6-T76).
        if values.pop("shape_thick", None) is True:
            values.setdefault("shape_edge_thickness", "3")
        # Its edge was always the shape's own colour, so colours saved before keep looking as they did.
        for shape, edge in (("shape_colour", "shape_edge_colour"), ("shape_brightness", "shape_edge_brightness")):
            if shape in values:
                values.setdefault(edge, values[shape])
        for k, v in values.items():
            if k in RENAMED and RENAMED[k] not in values:
                k = RENAMED[k]
            self.set(k, v, quiet=True)

    def __getitem__(self, field_id: str):
        return self.values[field_id]

    def set(self, field_id: str, value, quiet: bool = False) -> bool:
        """Set one value. Choosing a verbosity preset sets its switches; changing a switch
        makes the preset the one it now matches, or Custom (P2-T11, DP144)."""
        try:
            self.values[field_id] = checked(field_id, value)
            switches = presets().get(self.values[field_id]) if field_id == "verbosity" else None
            if switches:
                self.values.update(switches)
            elif field_id in PRESET_SWITCHES:
                self.values["verbosity"] = preset_matching(self.values)
            return True
        except (ValueError, TypeError):
            if quiet:
                return False
            raise

    def to_dict(self) -> dict:
        return {"values": dict(self.values), "keys": dict(self.keys), "keymap": self.keymap,
                "layers": {k: dict(v) for k, v in self.layers.items()},
                "view": self.view, "views": {k: dict(v) for k, v in self.views.items()},
                "reference_areas": [dict(r) for r in self.reference_areas]}

    @classmethod
    def from_dict(cls, d: dict | None) -> "Settings":
        d = d or {}
        return cls(d.get("values"), d.get("keys"), d.get("layers"), d.get("view"), d.get("views"), d.get("keymap"),
                   d.get("reference_areas"))
