"""Moving, turning, zooming, jumping and the location history (NAV-1, NAV-8, NAV-10).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore.describe import describer, say, words
from mapcore.geo import formats, geodesy, parse
from mapcore.parts.base import ASSERTIVE, PLACE_LIMIT, Response
from mapcore.world.network import NetworkState
from mapcore.world.state import DIAGONALS, nearest_index

# The number pad's digits as moves, with Num Lock on (P6-T108). 5 has none.
PAD_MOVES = {7: "north-west", 8: "north", 9: "north-east", 4: "west", 6: "east",
             1: "south-west", 2: "south", 3: "south-east"}


class TravelCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _moved(self, **extra) -> Response:
        return Response(redraw=True, panel_stale=True, details_stale=True, panel_later=True, **extra)

    def _arrived(self, r: Response) -> Response:
        """Describe the new place against the last described one (ANN-1). The town you are near is said when it
        changes, as any other part of the place (P4-T17am, the PO's answer to R2)."""
        old_near = self.near
        new = self._here()
        text = describer.announcement(self._said(self.areas), self._said(new), self.why_none_here, self.settings["say_area"],
                                      self.settings["say_place_always"], old_near=old_near, new_near=self.near)
        self.areas = new
        r.panel_stale = r.details_stale = True
        if text:
            r.speak(text, ASSERTIVE)
        else:
            r.earcon("tick")
        return r

    def _move(self, direction: str, held: bool = False, repeat: bool = False, **_a) -> Response:
        """A step. The first press steps and is described at once, and starts the
        hold. repeat is a step the shell's hold timer makes while the key is held,
        at the times hold_due() gives: after the repeat delay, then at the repeat
        rate, whatever the operating system sends (DP129). Each ticks. Nothing is
        said until release(), and the map is drawn at most held_draw_rate times a
        second, so the clicks keep their time (DP140). In hierarchy mode the arrow keys move between
        features instead (P3-T6a), and a held key does not repeat."""
        if self.world.movement_mode == "hierarchy":
            return self._hierarchy_key(direction, held or repeat)
        if self.world.network is not None:
            return self._network_key(direction, held or repeat)
        if self.world.orientation == "north-fixed":
            self._last_arrow = direction   # the way driving goes in north-fixed (NAV-14)
        now = self.clock()
        if repeat:
            interval = 1.0 / max(1, self.settings["repeat_rate"])
            # Keep to the beat; if the timer was very late, start again from now
            # rather than making two steps at once.
            self._repeat_due = max(self._repeat_due + interval, now + interval / 2)
        elif not held:
            self._repeat_due = now + self.settings["repeat_delay_ms"] / 1000.0
            self.holding = f"move.{direction}"
        before = self._place_now()
        result = self.world.step(direction, turn_deg=self.settings["turn_deg"])
        if result.turned:
            return self._turned(held, repeat, now)
        if not result.moved:
            return Response().earcon("blocked")  # nothing spoken (NAV-1)
        if not held:   # every step is a place to go back to; a held run is one, where it started (DP142)
            self._remember_place(before)
        if held:
            # The Information panel and Details wait for the release (ANN-3).
            self.held_moves += 1
            r = Response(redraw=self._draw_due(now))
            if repeat:
                r.earcon("tick")
            self._hold_path(result.path)
            return self._crossing_sounds(r, result.path)
        self.held_moves = 0
        self._drawn_at = now
        r = self._moved()
        if result.pole:   # over a pole, the heading turns round, and is said (NAV-3)
            r.speak(say("movement.pole_crossed", pole=say(f"movement.poles.{result.pole}"),
                        heading=describer.facing_text(self.world)), ASSERTIVE)
        self._held_path = []
        r = self._arrived(r)
        if not result.pole:   # over a pole the heading is said already
            self._step_heading(r)
        return self._crossed_after(self._crossing_sounds(r, result.path), result.path)

    def _move_pad(self, digit: int, **args) -> Response:
        """The number pad's digits (P6-T108): 8, 2, 4 and 6 are the arrow keys, whatever those do now. The corners
        step diagonally in north-fixed; elsewhere they do nothing, with no sound, as the arrows turn you, or move
        among features or along a line, and have no diagonals."""
        direction = PAD_MOVES[digit]
        w = self.world
        if direction in DIAGONALS and (w.movement_mode == "hierarchy" or w.network is not None
                                       or w.orientation != "north-fixed"):
            return Response()
        return self._move(direction, **args)

    def _turned(self, held: bool, repeat: bool, now: float) -> Response:
        """A turn on the spot (NAV-3, NAV-12): the heading arrow is drawn again, and the
        new heading said. Held, the turns tick and the heading is said on release."""
        self._panel_cache = None
        if held:
            self.held_turns += 1
            r = Response(redraw=self._draw_due(now))
            return r.earcon("tick") if repeat else r
        self.held_turns = 0
        return self._heading_said(Response(redraw=True, panel_stale=True))

    def _heading_said(self, r: Response) -> Response:
        """After a turn: the new heading, or only the tick when the verbosity switch is off (ACC-5)."""
        if not self.settings["say_heading"]:
            return r.earcon("tick")
        return r.speak(say("movement.facing", heading=describer.facing_text(self.world)), ASSERTIVE)

    def _step_heading(self, r: Response) -> Response:
        """In free facing the heading changes along the way; the detailed preset says it after
        every step (ACC-5, DP144)."""
        if self.settings["say_heading_on_step"] and self.world.orientation == "free":
            r.speak(say("movement.facing", heading=describer.facing_text(self.world)), ASSERTIVE)
        return r

    def _turn(self, degrees_setting: str = "large_turn_deg", sign: int = 1, **_a) -> Response:
        """Shift and Ctrl with Left and Right, in free facing: turn by the large or the
        fine amount (NAV-12). In north-fixed and cardinal facing they do nothing, with
        no sound, as Left and Right already turn 90 degrees in cardinal facing (PO notes
        on checklist 2.2 and 2.3). In network mode Shift with Left and Right are Left and Right made during
        a scratch journey (P5-T2k, docs/plan/p5-t0e-keys.md); Ctrl with them does nothing, as the network sets the
        facing."""
        if self.world.network is not None:
            if degrees_setting == "large_turn_deg":
                return self._scratch_move("west" if sign < 0 else "east")
            return Response()
        if self.world.orientation != "free":
            return Response()
        degrees = self.settings[degrees_setting]
        result = self.world.turn(sign * degrees)
        if not result.turned:
            return Response().earcon("blocked")
        return self._turned(False, False, self.clock())

    def _orientation_step(self, direction: int) -> Response:
        """O: north-fixed, cardinal facing, free facing, and round again; Shift+O the other way
        (NAV-11, NAV-12, P2-T17l). It never moves you. The new orientation is said with the way you
        now face. In network mode the network sets the facing, so O is refused (P5-T2c, NAV-5)."""
        if self.world.network is not None:
            return Response().earcon("blocked").speak(say("network.facing_set"), ASSERTIVE)
        self.world.next_orientation(direction)
        return self._orientation_said(Response(redraw=True, panel_stale=True))

    def _orientation_said(self, r: Response) -> Response:
        self._panel_cache = None
        return r.speak(say(f"movement.orientation_changed.{self.world.orientation}",
                           heading=describer.facing_text(self.world)), ASSERTIVE)

    def _bearing_type(self, **_a) -> Response:
        if self.world.network is not None:   # the network sets the facing, so say it (P5-T2c, NAV-5, PO 8 Dec)
            return Response().speak(say("movement.facing", heading=describer.facing_text(self.world)), ASSERTIVE)
        self._answer_to = self._pressed_in
        # The way you face now, in whole degrees as H says it, chosen so typing replaces it (P6-T107)
        now = str(formats.bearing_parts(self.world.heading, "exact").value)
        return Response(dialog={"kind": "input", "title": say("typing.bearing_title"), "value": now,
                                "label": say("typing.bearing_label"), "help": say("typing.bearing_help"),
                                "submit": "bearing.set", "ok": say("ui.ok"), "cancel": say("ui.cancel")})

    def _bearing_set(self, text: str = "", **_a) -> Response:
        """A typed bearing: face it. In north-fixed or cardinal facing this switches to free
        facing, and says so (NAV-12). A bearing that can't be read is refused with words that
        name it and list what is accepted, which the shell shows in a message box; the box to
        type in stays open (P2-T17o)."""
        try:
            bearing = parse.parse_bearing(text)
        except ValueError:
            return Response(error=self._refused("bearing", text))
        was_free = self.world.orientation == "free"
        self.world.face(bearing)
        # No jump, so the focus stays on the same item; its words change with the facing.
        r = Response(redraw=True, panel_stale=True,
                     focus=self._focus_back(self.panel_item if self.panel_on_item else None))
        if not was_free:
            return self._orientation_said(r)
        self._panel_cache = None
        return r.speak(say("movement.facing", heading=describer.facing_text(self.world)), ASSERTIVE)

    @staticmethod
    def _refused(box: str, text: str) -> str:
        """The words for a typed answer that can't be read, naming what was typed, such as "hello
        is not a valid bearing." (P2-T17o, the PO's notes on desktop checklist 3.5 and 5.3)."""
        entry = " ".join(text.split())
        return say(f"typing.{box}_error", entry=entry) if entry else say(f"typing.{box}_empty")

    def _goto_coordinates(self, **_a) -> Response:
        self._answer_to = self._pressed_in
        # Where you are, in a form the box reads back, chosen so typing replaces it (P4-T17aj)
        here = f"{self.world.lat:.5f}, {self.world.lon:.5f}"
        return Response(dialog={"kind": "input", "title": say("typing.goto_title"), "value": here,
                                "label": say("typing.goto_label"), "help": say("typing.goto_help"),
                                "submit": "goto.set", "ok": say("ui.ok"), "cancel": say("ui.cancel")})

    def _goto_set(self, text: str = "", **_a) -> Response:
        """Typed coordinates: jump there, keeping the zoom and step (NAV-8). One number keeps the
        longitude, a comma and a number keep the latitude, and a direction and degrees, such as
        "north 5", move by that much from here (parse_goto). Past a pole, the move stops at it.
        In cardinal and free facing, "f 24" or "b 2 km" moves forward or back (P2-T17r, DP161)."""
        unit_m = {"imperial": formats.METRES_PER_MILE, "nautical": formats.METRES_PER_NAUTICAL_MILE}
        try:
            kind, a, b = parse.parse_goto(text, unit_m.get(self.settings["units"], 1000.0))
        except ValueError:
            return Response(error=self._refused("goto", text))
        w = self.world
        if kind == "ahead":
            return self._goto_ahead(a)
        if kind == "by":
            lat, lon = w.lat + a, w.lon + b
        else:
            lat, lon = (w.lat if a is None else a), (w.lon if b is None else b)
        r = self._land(self._jump(lat, lon), near=True)
        r.focus = self._focus_back()
        return r

    def _goto_ahead(self, metres: float) -> Response:
        """Forward or back by a distance, along the way you face, as Up and Down step: over a
        pole you come out facing the other way, which is said. A jump, so Alt+comma comes back.
        North-fixed has no forward, so the box says so and stays open (DP161)."""
        w = self.world
        if w.orientation == "north-fixed":
            return Response(error=say("typing.goto_facing_only"))
        lat, lon = w.lat, w.lon
        result = w.forward(1 if metres >= 0 else -1, abs(metres))
        if not result.moved:   # east or west at a pole
            return Response().earcon("blocked")
        w.lat, w.lon = lat, lon   # the jump moves there, after keeping this place
        r = self._jump(result.lat, result.lon)
        if result.pole:
            r.speak(say("movement.pole_crossed", pole=say(f"movement.poles.{result.pole}"),
                        heading=describer.facing_text(w)), ASSERTIVE)
        r = self._land(r, near=True)
        r.focus = self._focus_back()
        return r

    # Jumping and the location history (NAV-8, NAV-10, DP142, DP158) ----------

    @staticmethod
    def _valid_place(p) -> bool:
        return isinstance(p, dict) and all(isinstance(p.get(k), (int, float)) for k in ("lat", "lon", "zoom_m", "step_m"))

    def _place_now(self) -> dict:
        """The place, zoom, step and the way you face (P5-T2b); and the current feature when hierarchy mode moved
        you to it, so going back through the location history comes back to it too (P3-T6a). In network mode, a copy
        of where you are in it, with the link chosen, so going back puts you back in it as you left it (P5-T13i,
        P5-T13j, DP291). That copy is not saved (save())."""
        w = self.world
        place = {"lat": w.lat, "lon": w.lon, "zoom_m": w.zoom_m, "step_m": w.step_m, "heading": w.heading}
        if self._current is not None and self._current[1:] == (w.lat, w.lon):
            place["feature"] = self._current[0]
        if w.network is not None:
            place["network"] = w.network.copy()
        return place

    def _network_kept(self, place: dict):
        """A copy of the network mode kept with a place in the location history, to put back; None where there is
        none, or where its junction or link is no longer in the packs open."""
        state = place.get("network")
        if not isinstance(state, NetworkState):
            return None
        nets = self.store.network
        try:
            there = nets.junction(state.junction) if state.at_junction else nets.link(state.link)
        except Exception:   # a damaged or missing record: put back without network mode
            there = None
        return None if there is None else state.copy()

    def _remember_place(self, place: dict | None = None) -> None:
        """Before a step or a jump the place, zoom and step are kept, and any way forward is
        forgotten (DP142). Back and forward never add one, so the whole list can be gone through."""
        self.back_places.append(place or self._place_now())
        del self.back_places[:-PLACE_LIMIT]
        self.forward_places.clear()

    def _jump(self, lat: float, lon: float, zoom_m: float | None = None, step_m: float | None = None) -> Response:
        """Move without a step. The zoom stays unless a place with its own is given. A jump leaves network mode
        (DP283)."""
        place = self._place_now()   # before leaving network mode, so going back puts it back (P5-T13i)
        self._network_leave_on_jump()
        self._remember_place(place)
        self._go_to(lat, lon, zoom_m, step_m)
        self._crossed_clear()
        return Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True)

    def _go_to(self, lat: float, lon: float, zoom_m: float | None, step_m: float | None) -> None:
        w = self.world
        w.lat, w.lon = max(-90.0, min(90.0, round(float(lat), 6))), round(geodesy.wrap_lon(float(lon)), 6)
        if zoom_m is not None:
            w.zoom_index = nearest_index(w.zoom_list, zoom_m)
        if step_m is not None:
            w.step_index = nearest_index(w.step_list, step_m)
        self._settings_link_sync()

    def _land(self, r: Response, near: bool = False) -> Response:
        """After a jump, say the whole place, as Where am I does. near is for Go to, which names a town you are
        near as Space does (P4-T14b, the PO's notes on checklist steps 1.1 and 1.2)."""
        self.areas = self._here()
        r.panel_stale = r.details_stale = True
        return r.speak(self._place_with_town() if near else self._place_text(), ASSERTIVE)

    def _history_words(self, place: dict) -> str | None:
        """What a place in the location history is called: the areas there in the layers shown at
        its zoom, smallest first. None when there are none, such as when its only areas are in a
        layer switched off since: then it is left out of the list, and Alt+comma and Alt+full stop
        pass over it, so you are never offered a place you cannot see (DP158, DP160). It stays in
        the history, and comes back if the layer is switched on again."""
        key = (place["lat"], place["lon"])
        if key not in self._areas_at:
            if len(self._areas_at) > 4 * PLACE_LIMIT:
                self._areas_at.clear()
            self._areas_at[key] = self.store.at(place["lat"], place["lon"])
        shown = self.visible.shown_layers(place["zoom_m"])
        areas = [a for a in self._areas_at[key] if a.layer in shown]
        return describer.place_text(self._said(areas), None) if areas else None

    def _history_place(self, offset: int) -> dict:
        """The place offset places back (-) or forward (+) from where you are now."""
        if offset < 0:
            return self.back_places[offset]
        return self.forward_places[-offset]

    def _go_through(self, direction: int) -> Response:
        """Alt+comma or Alt+full stop: back or forward to the next place in the location history
        that is listed in it (DP158). Nothing to go to plays the blocked sound."""
        source = self.back_places if direction < 0 else self.forward_places
        for n in range(1, len(source) + 1):
            if self._history_words(self._history_place(direction * n)) is not None:
                return self._travel(direction * n)
        return Response().earcon("blocked")

    def _travel(self, offset: int) -> Response:
        """Go offset places back (-) or forward (+) through the location history, as that many
        presses of Alt+comma or Alt+full stop would, places left out of the list included. The
        zoom and step come back with the place (DP77), and the way you faced there, within the
        orientation you have now (P5-T2b). No place is added, so the whole history can be gone
        through again (DP142). A place where you were in network mode puts you back in it, as you left it: the
        junction or the place along the link, the link chosen and the way you faced (P5-T13i, P5-T13j, DP291).
        Any other place leaves network mode, as any jump does (DP283)."""
        source, other = (self.back_places, self.forward_places) if offset < 0 else (self.forward_places,
                                                                                    self.back_places)
        place = self._place_now()
        for _ in range(abs(offset)):
            other.append(place)
            place = source.pop()
        del other[:-PLACE_LIMIT]
        w = self.world
        network = self._network_kept(place)
        was_in = w.network is not None
        self._scratch = None   # a scratch journey open is forgotten: you are somewhere else now
        if network is None:
            self._network_leave_on_jump()
        self._go_to(place["lat"], place["lon"], place["zoom_m"], place["step_m"])
        heading = place.get("heading")
        if network is not None:
            w.enter_network(network, heading if isinstance(heading, (int, float)) else network.arrival)
            self._panel_cache = None
            self._turning = None
        elif isinstance(heading, (int, float)):   # places kept before P5-T2b have none
            w.face_again(heading)
        if place.get("feature") and self.store.feature(place["feature"]) is not None:
            self.set_current_feature(place["feature"])
        self._crossed_clear()
        r = Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True)
        if network is None:
            return self._land(r)
        self.areas = self._here()
        said = self._network_here_said()
        text = say("network.where", said=said, place=self._place_and_town()) if said is not None \
            else self._place_with_town()
        return r.speak(text if was_in else say("network.entered_at", said=text), ASSERTIVE)

    def _changed_sizes(self, zoom_before: float, step_before: float) -> str:
        """Only what changed: the zoom, the step, or both when they are linked
        (PO feedback on checklist 7, second pass). Linked, both are always said, even when
        the nearest size in the list is the one already in use (NAV-2, P2-T17j)."""
        if self.world.link:
            return self._zoom_step()
        units = self._units()
        zoom_changed, step_changed = self.world.zoom_m != zoom_before, self.world.step_m != step_before
        if zoom_changed and not step_changed:
            return say("movement.zoom_only", zoom=words.distance_text(self.world.zoom_m, units))
        if step_changed and not zoom_changed:
            return say("movement.step_only", step=words.distance_text(self.world.step_m, units))
        return self._zoom_step()

    def _place_said_here(self) -> tuple[list, str]:
        """The areas Space would say now, as said, and its words, worked out afresh, without touching the
        areas kept."""
        areas, why_none = self._said_at(self.world.lat, self.world.lon)
        said = self._said(areas)
        return said, describer.place_text(said, why_none)

    def _zoom(self, direction: int) -> Response:
        """The new zoom, and when what Space would say has changed, only what changed (P4-T14a): the smallest
        area added, or, with none added but some gone, the smallest left."""
        before = (self.world.zoom_m, self.world.step_m)
        said_before = self._place_said_before_zoom
        if said_before is None:   # what Space would say before this zoom, or before the burst's first
            said_before = self._place_said_here()
        if not self.world.change_zoom(direction):
            key = "movement.zoom_end_out" if direction > 0 else "movement.zoom_end_in"
            return Response().speak(say(key, zoom_step=say(
                "movement.zoom_only", zoom=words.distance_text(self.world.zoom_m, self._units()))), ASSERTIVE)
        self._settings_link_sync()
        if self._in_burst:   # a burst of zooms is compared with the place before the first (ANN-3)
            self._place_said_before_zoom = said_before
        self.areas = self._here()   # a layer may have come into or gone out of its zoom range (DP160)
        r = Response(redraw=True, panel_stale=True, details_stale=True)
        old_areas, old_text = said_before
        if self._place_text() == old_text:   # what Space would say is unchanged: only the zoom is said, as before
            return self._sizes_said(r, before)
        # What Space says has changed, so the current feature follows it: a feature chosen here by Enter, a search
        # or hierarchy mode is let go, and the first area Space says is current (P4-T14d, the PO's note on
        # checklist step 14.1). A current layer is kept, as it is followed at any zoom (DP202).
        self._current = None
        place = describer.zoom_change_text(old_areas, self._said(self.areas), self.why_none_here)
        if not self.settings["say_zoom_step"]:
            return r.speak(place, ASSERTIVE)
        return r.speak(say("movement.zoom_place", zoom_step=self._changed_sizes(*before), place=place), ASSERTIVE)

    def _step_size(self, direction: int) -> Response:
        before = (self.world.zoom_m, self.world.step_m)
        if not self.world.change_step(direction):
            key = "movement.step_end_larger" if direction > 0 else "movement.step_end_smaller"
            return Response().speak(say(key, zoom_step=say(
                "movement.step_only", step=words.distance_text(self.world.step_m, self._units()))), ASSERTIVE)
        return self._sizes_said(Response(redraw=True, panel_stale=True), before)

    def _sizes_said(self, r: Response, before: tuple[float, float]) -> Response:
        """The new zoom or step, or only the tick when the verbosity switch is off (ACC-5).
        H still says them."""
        if not self.settings["say_zoom_step"]:
            return r.earcon("tick")
        return r.speak(self._changed_sizes(*before), ASSERTIVE)

    def _settings_link_sync(self) -> None:
        self.settings.set("link", self.world.link, quiet=True)

    def _link(self, on: bool | None = None, **_a) -> Response:
        self.world.set_link(not self.world.link if on is None else bool(on))
        self._settings_link_sync()
        key = "movement.link_on" if self.world.link else "movement.link_off"
        return Response(redraw=True, settings_changed=True).speak(say(key, zoom_step=self._zoom_step()), ASSERTIVE)
