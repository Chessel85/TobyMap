"""Themes, layers, settings, keys and key help (VIS-2, SCP-6, SCP-7, ACC-3, ACC-4).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import bookmarks as bookmarks_mod, settings as settings_mod
from mapcore.commands import keys as keymaps, registry
from mapcore.describe import say, templates, words
from mapcore.layers.catalogue import GROUP
from mapcore.parts.base import ASSERTIVE, POLITE, Response

REGIONS = ("map", "panel", "details", "menu", "shape", "shape_roam")
BOOKMARK_LIST = "bookmark_list:"   # before a bookmark list's place, in the layers dialog (P6-T84)


class OptionCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Keys (AD-3, ACC-3, P3-T31a) --------------------------------------------

    def _choose_first_keymap(self) -> None:
        """The first time TobyMap starts, and the first time after key maps came in, it picks the key map for
        your system and version. Keys you changed before then stay as your keys, on top of it. On a Mac the
        desktop called Command "Ctrl" before key maps, so those keys become Cmd keys; the browser called the
        Control key "Ctrl", as now."""
        before_keymaps = self.settings.keymap is None
        self.settings.keymap = keymaps.for_version(self.settings.keymap, self.platform, self.system)
        if before_keymaps and self.system == "mac" and self.platform == "desktop":
            self.settings.keys = {c: keymaps.to_mac(k) for c, k in self.settings.keys.items()}
        self.settings.keys = keymaps.only_changes(self.settings.keymap, self.platform, self.system, self.settings.keys)

    def keys(self) -> dict[str, str]:
        """The keys in use, by command name: the chosen key map's, with your keys on top."""
        return keymaps.keys_in_use(self.settings.keymap, self.platform, self.system, self.settings.keys)

    def keymap_keys(self) -> dict[str, str]:
        """The chosen key map's own keys, without your keys: what Reset gives back."""
        return keymaps.resolve(self.settings.keymap, self.platform, self.system)

    def command_for_key(self, key: str, region: str = "map"):
        """The command a key runs in a region, with the keys in use; None when the key is not one of ours. In shape
        mode the map has shape mode's keys in place of its own (P6-T26)."""
        if region == "map":
            region = self._map_region()
        return registry.command_for_key(self.platform, key, region, self.keys())

    def _map_region(self) -> str:
        """The region whose keys the map has now: its own, shape mode's (P6-T26), or roaming's (P6-T45)."""
        return "map" if self.shape is None else "shape_roam" if self._shape_roams() else "shape"

    def key_text(self, key: str) -> str:
        """A key as it is said and shown on this system: "Ctrl+Comma", or on a Mac "Shift+Command+F"."""
        return registry.key_text(key, self.system)

    def keymap_choices(self) -> list[dict]:
        """The key maps that can be chosen in this version, with their names and which is chosen (P3-T31b)."""
        names = templates()["keymaps"]
        return [{"id": k, "label": names[k], "chosen": k == self.settings.keymap}
                for k in keymaps.choices(self.platform)]

    def choose_keymap(self, name: str) -> bool:
        """Use another key map (P3-T31b). Your keys stay on top of it, less any that are now its own.
        False, and nothing changes, for a name that is not a key map."""
        if name not in keymaps.KEYMAPS:
            return False
        self.settings.keymap = keymaps.for_version(name, self.platform, self.system)
        self.settings.keys = keymaps.only_changes(self.settings.keymap, self.platform, self.system, self.settings.keys)
        return True

    def reset_keys(self) -> None:
        """Reset gives back the chosen key map's own keys: your keys are forgotten (P3-T31b)."""
        self.settings.keys = {}

    def key_file(self) -> str:
        """Your keys as a key file's text, with the key map they are based on, for Save as (P3-T31b)."""
        return keymaps.key_file_text(self.settings.keymap, self.settings.keys)

    def open_key_file(self, text: str) -> None:
        """Use the key map and your keys from a key file's text (P3-T31b). A key file from the other version
        uses this version's key map for the same system. ValueError, and nothing changes, if the text is
        not a key file TobyMap can read."""
        name, yours = keymaps.read_key_file(text)
        name = keymaps.for_version(name, self.platform, self.system)
        self.settings.keymap = name
        self.settings.keys = keymaps.only_changes(name, self.platform, self.system, yours)

    def toggles(self) -> dict[str, bool]:
        """Whether each menu item with a tick is on, by command name."""
        return {"step.link": bool(self.world.link), "sound.mute": bool(self.settings["mute"]),
                "help.describer": bool(self.describing), "beacon.toggle": bool(self.settings["beacon_on"]),
                "shape.toggle": self.shape is not None, "map.curtain": bool(self.settings["map_curtain"]),
                "mode.toggle": self.world.movement_mode == "hierarchy",
                "network.toggle": self.world.movement_mode == "network"}

    def settings_schema(self) -> dict:
        """The settings dialog: its tabs and fields, with the current values (P1-T10)."""
        tabs = [dict(t, fields=[self._schema_field(f) for f in t["fields"]]) for t in settings_mod.schema()["tabs"]]
        return {"tabs": tabs, "values": dict(self.settings.values),
                "keys": self.key_table(), "keymaps": self.keymap_choices()}

    def _schema_field(self, f: dict) -> dict:
        """A settings field for the dialog, with the choices only the session knows: the beacon's bookmarks, and for
        a list of layers the point layers of the packs open (P5-T13t)."""
        if f["id"] == "beacon_target":
            return dict(f, choices=f["choices"] + self.beacon_choices())
        if f["kind"] == "layers":
            return dict(f, choices=[[layer.id, layer.name] for layer in self.beside_layers()])
        return f

    def beside_layers(self) -> list:
        """The layers "Stop beside the road at" offers (P5-T13t, DP292): every point layer of the packs open, in the
        layer list's order, but not TobyMap's own, such as Bookmarks, which no pack holds."""
        return [layer for layer in self.layers.layers() if layer.geometry == "point" and not layer.own]

    def key_table(self) -> list[dict]:
        """Every command with its key now and its default, for the Keys tab (ACC-3)."""
        keys, own = self.keys(), self.keymap_keys()
        return [{"name": c.name, "label": c.label, "key": registry.key_of(c, keys),
                 "key_text": self.key_text(registry.key_of(c, keys)), "default": registry.key_of(c, own)}
                for c in registry.for_platform(self.platform) if not c.pointer]

    def _verbosity_step(self, direction: int) -> Response:
        """A: the next verbosity preset, terse, normal, detailed, and round again; Shift+A the
        other way (P2-T17l). From Custom, A goes to terse and Shift+A to detailed. Says the preset
        and what it says (ACC-5, DP144)."""
        names = list(settings_mod.presets())
        now = self.settings["verbosity"]
        if now in names:
            preset = names[(names.index(now) + direction) % len(names)]
        else:
            preset = names[0] if direction > 0 else names[-1]
        self.settings.set("verbosity", preset)
        return Response(settings_changed=True).speak(say(f"verbosity.{preset}"), ASSERTIVE)

    # Themes and the map display setting (P2-T12; VIS-2, DP108); Isolate went in P6-T26 -------------------

    def _theme_step(self, direction: int) -> Response:
        """T and Shift+T: the next or previous theme, said by name."""
        from mapcore.render import themes

        names = themes.names()
        now = self.settings["theme"]
        name = names[(names.index(now) + direction) % len(names)] if now in names else names[0]
        self.settings.set("theme", name)
        r = Response(redraw=True, settings_changed=True).speak(
            say("display.theme", theme=themes.theme(name)["label"]), ASSERTIVE)
        return self._colours_kept(r)

    def _colours_kept(self, r: Response) -> Response:
        """In a high contrast theme, a chosen colour below 7 to 1 is not used: say which (VIS-2)."""
        from mapcore import settings as s

        for setting in self._theme_and_refused()[1]:
            r.speak(say("display.colour_refused", what=s.fields()[setting]["label"]), POLITE)
        return r

    def _map_curtain(self, on: bool | None = None, **_a) -> Response:
        """Map curtain, closed or open (P4-T17ax, R9; P5-T13aj). Closed: the map is blank and nothing is drawn, so
        stepping is quicker; the map region keeps its name, which gives the place. The scene is dropped, to free
        its memory. `on` is whether the curtain is closed."""
        self.settings.set("map_curtain", (not self.settings["map_curtain"]) if on is None else bool(on))
        if self.settings["map_curtain"]:
            self._scene = None
        key = "display.draw_off" if self.settings["map_curtain"] else "display.draw_on"
        return Response(redraw=True, settings_changed=True).speak(say(key), ASSERTIVE)

    def _settings_open(self, **_a) -> Response:
        return Response(dialog={"kind": "settings", "title": say("settings.title")})

    def _reset_ask(self, **_a) -> Response:
        """Reset all settings asks first, in a message box with Reset and Cancel, Cancel first
        (P2-T18h). Reset runs settings.reset_confirm."""
        return Response(dialog={"kind": "confirm", "title": say("reset.title"), "text": say("reset.question"),
                                "ok": say("reset.ok"), "cancel": say("ui.cancel"), "submit": "settings.reset_confirm"})

    def _reset_all(self, **_a) -> Response:
        """Everything back to a new installation's (P2-T18h): settings, keys, layer choices, the
        place, zoom and step, and the location history. The open packs stay. action "reset" tells
        the shell to forget what it keeps itself, such as the web's own sound files; it then saves,
        as settings_changed asks, which writes the new installation's settings."""
        keep = {"map_size": self.map_size, "trace": self.trace, "bookmarks": self.bookmarks}   # bookmarks stay (DP209)
        references = self.settings.reference_areas   # your reference areas stay, as bookmarks do (P6-T12)
        self.__init__(platform=self.platform, store=self.store, clock=self.clock, system=self.system)
        for name, value in keep.items():
            setattr(self, name, value)
        self.settings.reference_areas = references
        self.areas = self._here()
        r = Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True, action="reset")
        return r.speak(say("reset.done", place=self._place_text()), ASSERTIVE)

    def _settings_set(self, field: str, value, **_a) -> Response:
        try:
            self.settings.set(field, value)
        except (ValueError, TypeError):
            return Response().speak(say("settings.bad_value"), ASSERTIVE)
        if field == "link":
            self.world.set_link(bool(value))
        if field == "units":
            self.world.use_units(value)   # imperial has its own round sizes, so the map may redraw (DP136)
        if field == "map_curtain" and value:
            self._scene = None   # nothing is drawn now, so its memory is freed (P4-T17ax)
        if field == "names":   # every name follows at once; the map's names are made again (P3-T12a)
            self.store.set_names(self.settings["names"])
            self._scene = None
        self._panel_cache = None
        r = Response(settings_changed=True, panel_stale=True, details_stale=True, redraw=True)
        if field in ("theme", "map_fill", "map_borders", "fill_colour", "border_colour", "outline_colour"):
            self._colours_kept(r)
        return r

    def layer_list(self) -> dict:
        """The layers list (SCP-6, SCP-7), as plain data for the shells' dialogs: each
        group with its layers, in display order. A group with no name in the pack
        is given the templates' word for other layers."""
        return {"title": say("layers.title"), "groups": [
            {"name": group or say("layers.other_group"), "layers": [layer.to_dict() for layer in members]}
            for group, members in self.layers.groups()]}

    def _layers_open(self, **_a) -> Response:
        """The layers dialog (SCP-6, SCP-7): a check box for each group and for each layer in it, and a Settings
        button for the selected layer. All its words and choices come from here. The shell sends one
        layers.set for each change when OK is pressed, and nothing when Cancel is.

        While a group's box is clear, its layers cannot be changed, and keep their own boxes (P6-T84). The Bookmarks
        group's box is the Bookmarks layer's own switch, and "settings" on it says it has that layer's settings; under it
        is each bookmark list, whose settings are its scale range alone ("range_only")."""
        from mapcore.describe import earcon_list

        units = self.settings["units"]
        every = say("layers.every_zoom")
        data = self.layer_list()
        for group in data["groups"]:
            own = next((l for l in group["layers"] if l["id"] == bookmarks_mod.LAYER), None)
            if own is not None:
                group.update({**own, "on": own["ticked"], "name": group["name"], "settings": True})
                group["layers"] = [
                    {"id": f"{BOOKMARK_LIST}{li}", "name": lst.name, "on": lst.on, "min_zoom_m": lst.min_zoom_m,
                     "max_zoom_m": lst.max_zoom_m, "geometry": "point", "range_only": True}
                    for li, lst in enumerate(self.bookmarks.lists)]
                continue
            named = group["layers"][0]["group"]   # the pack's own name for it, which may be none
            group.update({"id": GROUP + named, "on": self.layers.group_on(named), "settings": False})
            for layer in group["layers"]:
                layer["on"] = layer["ticked"]
        # The zoom list, and any zoom a layer already has that is not in it, such as one a pack
        # chose, so the shells can show it in words without making any of their own (3.4).
        values = set(self.world.zoom_list)
        for group in data["groups"]:
            for layer in group["layers"] + ([group] if group["settings"] else []):
                values.update(z for z in (layer["min_zoom_m"], layer["max_zoom_m"]) if z)
        zooms = [{"value": z, "label": words.distance_text(z, units)} for z in sorted(values)]
        lines = []
        for group in data["groups"]:
            lines.append(say("layers.item_on" if group["on"] else "layers.item_off", layer=group["name"]))
            lines.extend(say("layers.item_on" if l["on"] else "layers.item_off", layer=l["name"])
                         for l in group["layers"])
        return Response(dialog={
            "kind": "layers", "title": data["title"], "groups": data["groups"], "text": "\n".join(lines),
            # The closest scale's list goes up from the smallest distance, the farthest's down from the largest, so
            # after "No limit" comes the choice nearest to it (P6-T109).
            "zooms": zooms, "zooms_farthest": zooms[::-1], "every_zoom": every,
            "earcons": [{"event": e["event"], "label": e["label"]} for e in earcon_list()],
            "words": {k: say(f"layers.{k}") for k in ("settings_button", "settings_title", "min_zoom", "max_zoom",
                                                      "crossing", "layer_sound", "no_sound", "list",
                                                      "outline")}
            | {"ok": say("ui.ok"), "cancel": say("ui.cancel")},
            "set": "layers.set", "check": "layers.check"})

    def _layers_check(self, low=0.0, high=None, **_a) -> Response:
        """Whether a minimum and maximum zoom can go together; the words say what is wrong."""
        try:
            low = float(low or 0.0)
            high = None if high in (None, "") else float(high)
        except (TypeError, ValueError):
            return Response(error=say("settings.bad_value"))
        if high is not None and low > high:
            return Response(error=say("layers.range_error"))
        return Response()

    def _layers_set(self, layer: str, field: str = "", value=None, values: dict | None = None, **_a) -> Response:
        """Change one thing about a layer: switch it on or off, its zoom range or its
        sounds (SCP-6, SCP-7). The change is saved with the settings, by layer id.
        A layer switched off is gone from the map, the Information panel and every
        announcement at once. Nothing is said: the list the change was made in says it.

        A group of layers ("group:Water") is switched on or off in the same way, and a bookmark list
        ("bookmark_list:0") switched or given a scale range, which is kept in the bookmarks file (P6-T84)."""
        values = values if values is not None else {field: value}
        r = Response(settings_changed=True, redraw=True, panel_stale=True, details_stale=True)
        try:
            if layer.startswith(GROUP):
                if set(values) != {"on"}:
                    raise ValueError("a group is only switched on or off")
                self.layers.set_group(layer[len(GROUP):], values["on"])
            elif layer.startswith(BOOKMARK_LIST):
                self._bookmark_list_set(int(layer[len(BOOKMARK_LIST):]), values)
                r = self.bookmarks_changed(Response(details_stale=True))
            else:
                self.layers.change_many(layer, values)
        except (ValueError, TypeError):
            return Response().speak(say("settings.bad_value"), ASSERTIVE)
        self._panel_cache = None
        self.areas = self._here()
        return r

    def _bookmark_list_set(self, li: int, values: dict) -> None:
        """A bookmark list's switch and scale range, from the layers dialog (P6-T84): all or none, ValueError if any
        cannot be used."""
        if not 0 <= li < len(self.bookmarks.lists) or not set(values) <= {"on", "min_zoom_m", "max_zoom_m"}:
            raise ValueError("there is no such bookmark list, or it has no such setting")
        lst = self.bookmarks.lists[li]
        on = values.get("on", lst.on)
        if not isinstance(on, bool):
            raise ValueError("on must be yes or no")
        self.bookmarks.set_zoom(li, values.get("min_zoom_m", lst.min_zoom_m), values.get("max_zoom_m", lst.max_zoom_m))
        self.bookmarks.set_on(li, on)

    def _remap(self, command: str, key: str, **_a) -> Response:
        """Give a command a different key (ACC-3). A key that is in use is refused,
        and the command that has it is named."""
        if key and not registry.valid_key(key):
            return Response().speak(say("keys.invalid", key=self.key_text(key)), ASSERTIVE)
        other = registry.clash(self.platform, command, key, self.keys()) if key else None
        if other is not None:
            return Response().speak(say("keys.taken", key=self.key_text(key), other=other.label), ASSERTIVE)
        if key == self.keymap_keys().get(command, ""):   # the key map's own: not one of your keys
            self.settings.keys.pop(command, None)
        else:
            self.settings.keys[command] = key
        label = registry.by_name(command).label
        return Response(settings_changed=True).speak(
            say("keys.changed", label=label, key=self.key_text(key)) if key else say("keys.cleared", label=label), ASSERTIVE)

    def _keymap_name(self) -> str:
        return templates()["keymaps"][self.settings.keymap]

    def _choose_keymap(self, keymap: str = "", **_a) -> Response:
        """Settings, Keys: another key map (P3-T31b). Your keys stay on top of it."""
        if not self.choose_keymap(keymap):
            return Response().speak(say("settings.bad_value"), ASSERTIVE)
        return Response(settings_changed=True).speak(say("keys.keymap_chosen", name=self._keymap_name()), ASSERTIVE)

    def _reset_your_keys(self, **_a) -> Response:
        """Settings, Keys, Reset keys: the chosen key map's own keys (P3-T31b)."""
        self.reset_keys()
        return Response(settings_changed=True).speak(say("keys.reset_done", name=self._keymap_name()), ASSERTIVE)

    def _open_keys(self, text: str = "", **_a) -> Response:
        """Settings, Keys, Open key file: a bad file says why and changes nothing (P3-T31b)."""
        try:
            self.open_key_file(text)
        except ValueError:
            return Response().speak(say("keys.bad_file"), ASSERTIVE)
        return Response(settings_changed=True).speak(say("keys.opened", name=self._keymap_name()), ASSERTIVE)

    def _help_keys(self, region: str = "map", **_a) -> Response:
        """F1: the commands for the focused region, each with its key (ACC-3)."""
        region = region if region in REGIONS else "map"
        if self.shape is not None and region != "panel":
            region = self._map_region()
        region_name = say(f"ui.{'menu_bar' if region == 'menu' else region}")
        lines = [line.format(region=region_name) for line in templates()["dialogs"]["keys_intro_region"]]
        if self.shape is not None:   # shape mode has only its own keys (P6-T67)
            where = say(f"dialogs.keys_intro_where.{'panel' if region == 'panel' else 'map'}")
            lines = [line.format(where=where) for line in templates()["dialogs"]["keys_intro_shape"]]
        keys = self.keys()
        for c in registry.for_platform(self.platform):
            if c.pointer or c.region not in ("global", region, registry.FALLS_TO.get(region)):
                continue
            key = registry.key_of(c, keys)
            if self.shape is not None and not (key and self._shape_has(c)):
                continue
            if key and registry.command_for_key(self.platform, key, region, keys) != c and c.region != "global":
                continue   # another command has this key here, as roaming has the arrow keys (P6-T45)
            lines.append(say("dialogs.keys_line", label=self._shape_label(c), key=self.key_text(key)) if key
                         else say("dialogs.keys_menu_only", label=c.label, menu=c.menu))
        return Response(dialog={"kind": "text", "title": say("dialogs.keys_title"), "text": "\n".join(lines)})

    def _describer(self, **_a) -> Response:
        self.describing = not self.describing
        return Response().speak(say("describer.started", key=self._key_said("help.describer")) if self.describing
                                 else say("describer.stopped"), ASSERTIVE)

    def _key_said(self, command: str) -> str:
        """A command's key as it is now, for words that name it; its menu item when it has no key."""
        key = registry.key_of(registry.by_name(command), self.keys())
        return self.key_text(key) if key else say("keys.menu_item")
