"""Placed sounds, earcon files, the spatial voice and look around (SON-1 to SON-4, AD-10).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from dataclasses import replace

from mapcore import panel as panel_table
from mapcore.commands import registry
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, BRAILLE, POLITE, Response
from mapcore.sound.stretch import split_rate

SCAN_LIMIT = 12    # items look around plays (P3-T11a, SON-4)
SCAN_GAP_S = 0.3   # the pause after one item's label before the next item's sound


class HearingCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def earcon_file(self, event: str) -> dict:
        """Which file to play for an earcon (SON-8): the user's own if one is set, else the
        default, and how loud, from the earcon's own volume (P2-T17p, DP163). A sound with no
        volume of its own, such as the beacon, is at full volume here."""
        from mapcore.describe import earcon_list

        default = next((e["file"] for e in earcon_list() if e["event"] == event), None)
        custom = self.settings.values.get(f"earcon_{event}", "")
        return {"event": event, "custom": custom or None, "default": default,
                "gain": self.settings.values.get(f"earcon_volume_{event}", 100) / 100.0}

    def earcon_on(self, event: str) -> bool:
        """Whether an earcon plays: sound not muted, and its own switch on (P2-T8; SON-6, SON-7).
        A sound that is not an earcon, such as a layer's own, has no switch."""
        return not self.settings["mute"] and self.settings.values.get(f"earcon_on_{event}", True)

    # The sound scene (P2-T6a; SON-1, SON-2, SON-9, AD-10) --------------------------

    def curve(self):
        """The distance curve, with the user's choices: linear or logarithmic, and the minimum volume (DP137)."""
        from mapcore.sound import CurveSettings

        base = CurveSettings.from_defaults(self.defaults)
        return replace(base, model=self.settings["sound_curve"], min_gain=self.settings["min_volume"] / 100.0)

    def place_sound(self, sound: str, lat: float, lon: float) -> dict:
        """How to play `sound` heard from (lat, lon), from where you are: its direction relative to
        ahead in the orientation you are in (SON-2), its loudness for its distance against the zoom
        (SON-9), the lower pitch and muffling behind, and beyond the view (DP80). As a dict for the
        shells, with the file to play. Nothing is played here (AD-10)."""
        from mapcore.sound.scene import place

        w = self.world
        distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, lon)
        ahead = describer.facing(w) or 0.0
        placed = place(sound, bearing, distance, ahead, w.zoom_m, self.curve(), self.settings["sound_mode"],
                       beyond_tone=self.settings["beyond_view"] == "tone"   # the tone switched off: quiet and muffled
                       and self.settings["earcon_on_beyond_view"]).to_dict()
        placed["file"] = self.earcon_file(placed["sound"])
        placed["gain"] *= placed["file"]["gain"]   # the earcon's own volume (P2-T17p)
        return placed

    def sound_problem(self, problem: str) -> Response:
        """The shell's sound player could not do something: "no_device" or "no_hrtf" (P2-T6b)."""
        return Response().speak(say(f"sound.{problem}"), ASSERTIVE)

    def earcon_failed(self, event: str) -> Response:
        """The shell could not play the user's own file: the default plays, and the user is told (SON-8)."""
        from mapcore.describe import earcon_list

        name = next((e["label"] for e in earcon_list() if e["event"] == event), event)
        return Response().speak(say("sound.own_file_failed", sound=name), ASSERTIVE)

    def start_label(self) -> str:
        """The map region's name as the focus first arrives on it at start (P2-T17d). The screen
        reader reads the window's title, TobyMap, then this name, so the start is heard in full.
        Spoken as well, the start was cut off by that reading and "Press F1 for keys" was lost."""
        label = say("packs.none_installed") if not self.store.packs else say("start_label", place=self._place_text())
        if self.bookmarks_damaged:   # heard as TobyMap starts, after the place (P4-T8a)
            label = f"{label} {say('bookmarks.damaged')}"
        return label

    def _hear(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Hear its direction (DP143, SON-3): on an item of the Information panel, its
        layer's sound from its direction and distance, then its name and distance in the spatial
        voice from the same place. The label also goes to Braille without speech, to the history,
        and, if that setting is on, to the screen reader (ANN-4, ACC-1). Nothing is played here:
        the sound scene says how, and the shells play it (AD-10)."""
        self.panel()   # the items' places are kept as the panel is made
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        if self.shape is not None and (item or "").startswith("shape:listen:") and self._shape_drives():
            r = self._shape_drive_key()   # Space starts and pauses the drive in the Listen group too (P6-T37)
            if self._shape_drive_running() and self._shape_follows():
                r.focus = {"region": "map"}   # Left and Right steer there; in the panel they open and close (P6-T40)
            return r
        spot = self._place_of_item(item, group)
        if spot is None:   # a group heading: nothing is said or done (the PO, 10 November 2026)
            return Response()
        area, lat, lon = spot[:3]
        sound, voice = self._heard_from(area, lat, lon)
        r = Response(sounds=[sound], voice=voice)
        return self._label_out(r, voice["text"])

    def _place_of_item(self, item: str | None, group: str | None) -> tuple | None:
        """The feature and place of an item of the Information panel; None for one with no place, as a heading."""
        groups = [group] if group else registry.panel_groups()
        return next((self._spots[(g, item)] for g in groups if (g, item) in self._spots), None)

    def _voice_for_item(self, item: str, group: str | None) -> dict | None:
        """The label of an item just moved to in the Information panel, in the spatial voice, with the setting
        "Spatial voice: say each item in the Information panel" on (P6-T94, SON-3). The words are Hear its
        direction's, without the item's sound before them, so moving quickly is not slowed. The screen reader reads
        the item itself, so nothing more goes to it or to Braille. None for an item with no place."""
        if not self.settings["voice_panel"] or self.settings["mute"]:
            return None
        spot = self._place_of_item(item, group)
        if spot is None and not panel_table.is_heading(item):
            self.panel()   # the places are kept as the panel is made
            spot = self._place_of_item(item, group)
        return self._heard_from(*spot[:3])[1] if spot else None

    def _heard_from(self, area, lat: float, lon: float, direction: bool = False) -> tuple[dict, dict]:
        """A feature heard from (lat, lon): its layer's sound placed there, and its label, the name and
        distance, in the spatial voice from the same place, waiting for the sound (SON-3, SCP-7). Hear
        its direction and look around both use this, so they sound the same."""
        w = self.world
        distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, lon)
        label = say("hear.label", name=area.name, distance=words.distance_text(distance, self._units()))
        if direction and self.settings["look_direction"]:   # look around, while in development (P3-T19f)
            label = say("hear.label_direction", name=area.name, distance=words.distance_text(distance, self._units()),
                        direction=words.direction_text(bearing, self.settings["bearing"],
                                                       describer.words_facing(w, self.settings)))
        layer = self.layers.get(area.layer)
        sound = self.place_sound((layer.sound if layer else None) or "item_direction", lat, lon)
        here = distance < HERE_M   # said "here": no direction, so the plain voice from the centre (P4-T17y)
        return sound, self._spatial_voice(label, 0.0 if here else bearing, 0.0 if here else distance,
                                          0.0 if here else describer.facing(w) or 0.0)

    def _spatial_voice(self, label: str, bearing: float, distance: float, ahead: float) -> dict:
        """label in the spatial voice, from bearing and distance, facing ahead, waiting for the sounds of its
        response (SON-3). Hear its direction, look around and network mode's links use it (P5-T2j)."""
        from mapcore.sound.scene import place

        w = self.world
        voice = place("voice", bearing, distance, ahead, w.zoom_m, self.curve(),
                      self.settings["sound_mode"]).to_dict()   # the label is never swapped for the fixed tone
        voice["gain"] *= self.settings["voice_volume"] / 100.0
        piper, stretch = split_rate(self.settings["voice_rate"] / 100.0)
        # Behind you the label is lower at the same speed, made so by shape_voice, not played
        # slower as the item's sound is (P2-T16g, the PO's choice of sample 9).
        pitch, voice["pitch"] = voice["pitch"], 1.0
        return {"text": label, "placed": voice, "rate": piper, "stretch": stretch, "pitch": pitch, "after": True}

    def _label_out(self, r: Response, label: str) -> Response:
        """A spatial label also goes to Braille without speech on the desktop, or to the screen reader if
        "also speak spatial labels" is on, and is kept for Repeat (ANN-4, ACC-1)."""
        if self.settings["voice_also_speak"]:   # the screen reader speaks it, and brailles it as it does all speech
            r.speak(label, POLITE)
        elif self.platform == "desktop":         # Braille without speech; a browser has no such route
            r.announcements.append({"text": label, "channel": BRAILLE, "priority": POLITE, "fallback": None})
        r.label = label
        return r

    # Look around (P3-T11a; SON-4, SON-3, SON-2, NAV-13, INF-10) ----------------------

    def scan_items(self) -> list[tuple]:
        """The items look around plays: Nearby's, which are only visible features (NAV-13), the first
        SCAN_LIMIT in bearing order clockwise from ahead, as (area, lat, lon) from Nearby's own places."""
        self.panel()   # Nearby's items and their places are kept as the panel is made
        items = sorted(self._panel_base()["groups"]["nearby"]["items"], key=lambda i: (i["bearing_deg"], i["id"]))
        return [self._spots[("nearby", i["id"])] for i in items[:SCAN_LIMIT]]

    def _look_around(self, **_a) -> Response:
        """L: Nearby played as sound, one item after another, clockwise from ahead, each with its layer's
        sound from its direction, then its name and distance in the spatial voice from the same place.
        The core gives the order and how each is heard; the shell plays them (AD-10)."""
        found = self.scan_items()
        if not found:
            return Response().speak(say("nearby.none"), ASSERTIVE)
        if self.settings["mute"]:
            return Response().speak(say("look.muted"), ASSERTIVE)
        items = []
        self._scan = []
        for area, lat, lon in found:
            sound, voice = self._heard_from(area, lat, lon, direction=True)
            items.append({"id": area.id, "sound": sound, "voice": voice})
            self._scan.append((area, lat, lon, voice["text"]))
        return Response(scan={"items": items, "gap_s": SCAN_GAP_S})

    def scan_item(self, index: int | None) -> Response:
        """The shell has started playing item index of the scan, or None when the scan has ended. Enter
        then goes to that item, and Repeat says its label; the label goes to Braille as Hear its direction's
        does. Not a command: it neither stops the voice nor ends the scan."""
        if index is None or not 0 <= index < len(self._scan):
            self._scan_at = None
            return Response()
        self._scan_at = index
        label = self._scan[index][3]
        self.last_spoken = label
        return self._label_out(Response(), label)

    def _look_go(self, **_a) -> Response:
        """Enter on the map while look around plays an item: go there, as Enter on its Nearby item does
        (INF-10). The scan stops, as at any key."""
        if self._scan_at is None and self.world.movement_mode == "hierarchy":
            # Not playing: Enter makes the feature you are on the one Left and Right go round (P3-T28o, NAV-4).
            current = self.current_feature
            if current is None:
                return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
            self._across = None
            return Response()  # silent (P4-T17af)
        if self._scan_at is None:
            return Response().earcon("blocked").speak(say("look.go_none"), ASSERTIVE)
        area, lat, lon, _label = self._scan[self._scan_at]
        return self._go_to_item(area, lat, lon)

    def voice_problem(self, problem: str) -> Response:
        """The shell's voice could not do something: "missing", "failed" or "loading" (P2-T7)."""
        self._voice_lacking = problem != "loading"
        if problem == "loading" and self._voice_unasked:   # only moving through the panel: no word over the item (P6-T94)
            return Response()
        text = say(f"voice.{problem}")
        if self._shape_drive_running() and self.last_spoken:   # what it was to say on shape mode's drive (P6-T44)
            text += " " + self.last_spoken
        return Response().speak(text, ASSERTIVE)

    def _preview(self, event: str = "", **_a) -> Response:
        """Play one sound from Help, The sounds (DP134). Mute still applies, but the earcon's
        own switch does not, so you can hear one before switching it on (P2-T8)."""
        return Response().earcon(event)
