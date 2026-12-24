"""The orientation beacon, and its swing in a network turn (SON-10, SON-2).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore import settings as settings_mod
from mapcore.describe import describer, say
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, POLITE, Response, TURN_FRAME_S


class BeaconCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # The orientation beacon (P2-T9; SON-10, SON-2) -----------------------------------

    def beacon(self, facing: float | None = None) -> dict:
        """The beacon now: whether it is on, how often it repeats, and how to play it, placed by the
        sound scene from the direction of its target, the North Pole unless the setting chooses
        another place (P2-T18g), relative to the way you face, with the lower pitch and muffling
        behind. Its loudness is its own volume, not the distance: it fades near a pole or the equator,
        where the direction is unstable, and is silent within 100 km. From a bookmark it is heard at any
        distance, and from straight ahead when you are on it (P4-T17z).
        placed is None when it is off, muted or silent. Nothing is played here (AD-10). facing places it as if you
        faced that way, for each frame of a turn (P5-T2i); None is the way you face."""
        from mapcore.sound.scene import place

        if self._shape_roam_pulses():   # the one beat is the roaming cursor's pulse then (P6-T46)
            return self._shape_roam_pulse()
        on = bool(self.settings["beacon_on"])
        out = {"on": on, "placed": None, "interval_s": float(self.settings["beacon_interval_s"])}
        if not on or self.settings["mute"] or self._shape_drive_running():   # its own beacons play then (P6-T37)
            return out
        w = self.world
        distance, bearing = self._beacon_target()
        fade = self._beacon_fade(distance)
        if fade <= 0.0:
            return out
        if facing is None:
            facing = describer.facing(w) or 0.0
        if distance < HERE_M:   # on its source: straight ahead, at its usual pitch (P4-T17z)
            bearing = facing
        placed = place("beacon", bearing, 0.0, facing, w.zoom_m, self.curve(),
                       self.settings["sound_mode"]).to_dict()
        placed["distance_m"] = distance
        placed["file"] = self.earcon_file("beacon")
        placed["file"]["gain"] = self.settings["beacon_volume"] / 100.0   # its own volume, not the earcons'
        placed["gain"] = placed["file"]["gain"] * fade
        out["placed"] = placed
        return out

    # Where each choice of "Orientation beacon: comes from" is (P2-T18g). A pole has no one
    # longitude, so it is taken on your own, which gives the true direction to it.
    BEACON_TARGETS = {"north_pole": (90.0, None), "south_pole": (-90.0, None), "equator_0e": (0.0, 0.0),
                      "equator_90e": (0.0, 90.0), "equator_180": (0.0, 180.0), "equator_90w": (0.0, -90.0)}

    def _beacon_bookmark(self):
        """(bookmark, list place) the beacon's source means, or None: the source is not a bookmark, or it is
        gone, or its list or the Bookmarks layer is off (P4-T8g). The bookmark is kept, so a rename is followed."""
        value = self.settings["beacon_target"]
        pair = settings_mod.beacon_bookmark(value)
        if pair is None or not self._bookmarks_layer_on():
            return None
        mark = self._beacon_mark[1] if self._beacon_mark and self._beacon_mark[0] == value else None
        if mark is not None and self._bookmark_dialogs.holding:
            return mark, None   # a bookmark dialog's changes are not in effect until its OK (P4-T17bk, DP257)
        place = self._bookmark_place(mark) if mark is not None else None
        if place is None:
            li = self.bookmarks.index_of(pair[0])
            mark = None
            if li is not None:
                mark = next((m for m in self.bookmarks.lists[li].bookmarks if m.name == pair[1]), None)
            place = self._bookmark_place(mark) if mark is not None else None
        if place is None or not self.bookmarks.lists[place[0]].on:
            return None
        self._beacon_mark = (value, mark)
        return mark, place[0]

    def _beacon_target(self) -> tuple[float, float]:
        """The distance and bearing from here to the beacon's source, the place chosen in Settings or the
        bookmark (P4-T8g). A bookmark that has gone gives the North Pole, until _beacon_told changes the setting."""
        w = self.world
        found = self._beacon_bookmark()
        if found is not None:
            lat, lon = found[0].lat, found[0].lon
        else:
            lat, lon = self.BEACON_TARGETS.get(self.settings["beacon_target"], self.BEACON_TARGETS["north_pole"])
        distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, w.lon if lon is None else lon)
        return distance, bearing

    def _beacon_target_name(self) -> str:
        """The source's name, as Settings lists it, such as "the South Pole", for "silent near ..."."""
        found = self._beacon_bookmark()
        if found is not None:
            return found[0].name
        field = next(f for t in settings_mod.schema()["tabs"] for f in t["fields"] if f["id"] == "beacon_target")
        name = dict(field["choices"]).get(self.settings["beacon_target"], "")
        return name[:1].lower() + name[1:] if name.startswith("The ") else name

    def beacon_choices(self) -> list[list[str]]:
        """Every bookmark as a choice for "Orientation beacon: comes from": [value, "List: Name"], in order (P4-T8g)."""
        return [[settings_mod.beacon_bookmark_value(l.name, m.name), f"{l.name}: {m.name}"]
                for l in self.bookmarks.lists for m in l.bookmarks]

    def _beacon_from_bookmark(self, **_a) -> Response:
        """Shift+B: the beacon comes from the current bookmark, and is switched on if it was off."""
        mark = self.current_bookmark
        if mark is None:
            return self._no_current_bookmark()
        li, _bi = self._bookmark_place(mark)
        self.settings.set("beacon_target", settings_mod.beacon_bookmark_value(self.bookmarks.lists[li].name, mark.name))
        self.settings.set("beacon_on", True)
        self._beacon_near = None
        return Response(settings_changed=True).speak(say("beacon.from_bookmark", name=mark.name), ASSERTIVE)

    def _beacon_lost(self, response: Response) -> None:
        """A bookmark source that is gone, or switched off with its list or the Bookmarks layer: the beacon
        falls back to the North Pole and says so once (P4-T8g). A rename or a move to another list is followed.
        Not while a bookmark dialog holds its changes: they take effect only on its OK (P4-T17bk, DP257)."""
        pair = settings_mod.beacon_bookmark(self.settings["beacon_target"])
        if pair is None or self._bookmark_dialogs.holding:
            return
        found = self._beacon_bookmark()
        if found is not None:
            kept = settings_mod.beacon_bookmark_value(self.bookmarks.lists[found[1]].name, found[0].name)
            if kept != self.settings["beacon_target"]:
                self.settings.set("beacon_target", kept)
                self._beacon_mark = (kept, found[0])
                response.settings_changed = True
            return
        self.settings.set("beacon_target", "north_pole")
        self._beacon_mark = None
        self._beacon_near = None
        response.settings_changed = True
        response.speak(say("beacon.bookmark_lost", name=pair[1]), POLITE)

    def _beacon_fade(self, distance_m: float) -> float:
        """1 away from the pole, falling evenly to 0 at the silent distance. A bookmark is a homing sound,
        heard at any distance, so it never fades (P4-T17z)."""
        if self._beacon_bookmark() is not None:
            return 1.0
        d = self.defaults.get("beacon", {})
        silent, start = float(d.get("silent_within_m", 100000)), float(d.get("fade_from_m", 200000))
        if distance_m <= silent:
            return 0.0
        return min(1.0, (distance_m - silent) / (start - silent)) if start > silent else 1.0

    def _beacon_toggle(self, **_a) -> Response:
        on = not self.settings["beacon_on"]
        self.settings.set("beacon_on", on)
        r = Response(settings_changed=True)
        if not on:
            return r.speak(say("beacon.off"), ASSERTIVE)
        if self._beacon_fade(self._beacon_target()[0]) <= 0.0:
            return r.speak(say("beacon.on_near_pole", target=self._beacon_target_name()), ASSERTIVE)
        return r.speak(say("beacon.on_muted" if self.settings["mute"] else "beacon.on"), ASSERTIVE)

    def _beacon_told(self, name: str, response: Response) -> None:
        """Says once when the beacon goes silent near its target, and when it comes back
        further away (SON-10). Then gives the response the beacon as it is now."""
        self._beacon_lost(response)
        if self.settings["beacon_on"]:
            near = self._beacon_fade(self._beacon_target()[0]) <= 0.0
            if name != "beacon.toggle" and self._beacon_near is not None and near != self._beacon_near:
                response.speak(say("beacon.near_pole", target=self._beacon_target_name()) if near
                               else say("beacon.back"), POLITE)
            self._beacon_near = near
        else:
            self._beacon_near = None
        response.beacon = self.beacon()
        if self.shape is not None and self.shape.bump is not None:   # roaming, at a side (P6-T49)
            response.beacon["once"], self.shape.bump = self.shape.bump, None
        response.hum = self.hum()
        self._shape_tones(response)
        turning, self._turning = self._turning, None
        response.turn = None if turning is None else self._network_turn(*turning, response.beacon)
        if self._drive_swing is not None:   # the move of a drive just made (P5-T6c)
            swing = self._drive_turn(response.beacon)
            response.turn = response.turn or swing

    def _network_turn(self, start: float, clockwise: bool | None, beacon: dict) -> dict | None:
        """A turn in network mode from the way you faced, start, to the way you face now, over the turn time
        (P5-T2i, NAV-5): the beacon placed every TURN_FRAME_S along it, the same time for any angle. The shorter
        way round; turning right round, the way of the key, clockwise for Right. None when nothing is to move."""
        seconds = float(self.settings["network_turn_s"])
        end = describer.facing(self.world)
        if seconds <= 0 or end is None or beacon["placed"] is None:
            return None
        delta = (end - start + 180.0) % 360.0 - 180.0
        if abs(abs(delta) - 180.0) < 1e-6 and clockwise is not None:
            delta = 180.0 if clockwise else -180.0
        if abs(delta) < 1e-6:
            return None
        n = max(1, round(seconds / TURN_FRAME_S))
        frames = [{"at_s": round(seconds * i / n, 6),
                   "placed": self.beacon(facing=(start + delta * i / n) % 360.0)["placed"]} for i in range(n)]
        frames.append({"at_s": seconds, "placed": beacon["placed"]})
        return {"seconds": seconds, "frames": frames}
