"""Driving, in stepping mode and in network mode, and its hum (NAV-14; user experience description 5.6).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import math

from mapcore import network_mode
from mapcore.describe import describer, say
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response, SPEECH, TRAVELLED_BY_FEATURE, TURN_FRAME_S
from mapcore.world.network import Way

# Driving (P5-T6a, NAV-14, UX 5.6): the speeds Ctrl+Page Up and Ctrl+Page Down go through, in steps a second. The
# setting can hold any speed from the slowest to the fastest, in halves; the keys go to the next one in this list.
DRIVE_SPEEDS = (0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 15, 20)
# A drive's move in network mode goes on through at most this many junctions where the road of the same name carries
# on, so a record that loops can never hold it (P5-T6b).
DRIVE_JUNCTIONS_PER_MOVE = 64
# While driving, the beacon swings round as the road bends (P5-T6c, SON-10): placed every TURN_FRAME_S along the move
# just made, over the time until the next, at most this many times. A move whose way turns less than
# DRIVE_SWING_MIN_DEG has no swing: the beacon is placed once, as for any move.
DRIVE_SWING_FRAMES = 40
DRIVE_SWING_MIN_DEG = 2.0
# The driving hum (P5-T6f, NAV-14): played at its own pitch at HUM_BASE_SPEED steps a second, and HUM_OCTAVES higher
# for each doubling of the speed, so each of DRIVE_SPEEDS' steps is one to four semitones apart: from about two
# thirds of its pitch at the slowest to twice it at the fastest.
HUM_BASE_SPEED = 2.0
HUM_OCTAVES = 0.3
# An octave lower and half as loud as its file (P5-T13w, the PO's checklist 11.1), so the Earcons tab's volume at its
# loudest is the new loudest; done here, so the default file already on a computer and your own file both follow.
HUM_PITCH = 0.5
HUM_GAIN = 0.5
# Stopping (P5-T13z): the hum falls to HUM_STOP_FALL of its pitch and fades out over HUM_STOP_S, like an electric car
# slowing, rather than stopping at once. Switched off or muted, it still stops at once.
HUM_STOP_S = 0.5
HUM_STOP_FALL = 0.5


class DrivingCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    # Driving (P5-T6a, NAV-14, UX 5.6, architecture 7.7) -----------------------

    def drive_due(self) -> float | None:
        """Seconds until the next drive step, or None when not driving. The shell's own clock, a sleeping thread
        on the desktop as for a held key, sends drive.step then."""
        if self.shape is not None:   # shape mode's drive round the edge (P6-T37), on the same clock
            return self.shape_drive_due()
        if self.driving is None:
            return None
        return max(0.0, self._drive_due - self.clock())

    def _drive_interval(self) -> float:
        return 1.0 / max(DRIVE_SPEEDS[0], float(self.settings["drive_speed"]))

    @staticmethod
    def hum_pitch(speed: float) -> float:
        """The driving hum's playback rate at speed steps a second (P5-T6f): HUM_PITCH at HUM_BASE_SPEED, an octave
        below its file (P5-T13w), higher faster."""
        return round(HUM_PITCH * 2.0 ** (HUM_OCTAVES * math.log2(max(DRIVE_SPEEDS[0], speed) / HUM_BASE_SPEED)), 6)

    def hum(self) -> dict:
        """The driving hum now (P5-T6f, NAV-14, UX 5.6): while driving, a low, quiet loop from straight ahead, at the
        earcon's own volume, its pitch rising with the speed, so the speed is heard without asking. placed is None
        when not driving, the hum's switch in the Earcons tab is off, or all sound is muted. Nothing is played here
        (AD-10). The first time after a drive stops, with the hum going, it also says how it stops (P5-T13z):
        {"placed": None, "stop": {"seconds", "pitch"}}, falling to that pitch as it fades out over the seconds."""
        from mapcore.sound.scene import place

        driving = self.driving is not None   # not shape mode's drive, whose beacons are heard alone (P6-T40)
        if not driving or not self.earcon_on("drive_hum"):
            was, self._hum_pitch = self._hum_pitch, None
            if not driving and was is not None and self.earcon_on("drive_hum"):
                return {"placed": None, "stop": {"seconds": HUM_STOP_S, "pitch": round(was * HUM_STOP_FALL, 6)}}
            return {"placed": None}
        ahead = describer.facing(self.world) or 0.0
        placed = place("drive_hum", ahead, 0.0, ahead, self.world.zoom_m, self.curve(),
                       self.settings["sound_mode"]).to_dict()
        placed["file"] = self.earcon_file("drive_hum")
        placed["gain"] *= placed["file"]["gain"] * HUM_GAIN   # its own volume in the Earcons tab, halved (P5-T13w)
        placed["pitch"] = self._hum_pitch = self.hum_pitch(float(self.settings["drive_speed"]))
        return {"placed": placed}

    def _drive_start(self, **_a) -> Response:
        """Ctrl+Up: start driving. In stepping mode straight ahead along the heading, as a great circle, or in
        north-fixed the way of the last arrow key. The first move comes one interval later. While driving already,
        it changes nothing and says nothing (P5-T13y)."""
        if self.driving is not None:
            return Response()
        if self.world.movement_mode == "hierarchy":
            return Response().earcon("blocked").speak(say("driving.no_hierarchy"), ASSERTIVE)
        if self.world.network is not None:
            if self._scratch is not None:   # Shift was let go unheard: the journey goes back first (P5-T2k)
                self._scratch_put_back()
            if self._drive_network_from() is None:   # at a junction with no link chosen, as Up is (P5-T6b)
                return Response().earcon("blocked")
        facing = self.world.orientation != "north-fixed"
        self.driving = "network" if self.world.network is not None else "north" if facing else self._last_arrow
        self._drive_due = self.clock() + self._drive_interval()
        self._remember_place()   # a drive is one place to go back to, where it started (DP142)
        self.selected = None
        self.held_moves = 0
        self._crossed_clear()   # the drive is the move Passed over is about (P5-T6c)
        self._drive_along = set()
        self._drive_hearing_reset()
        way = say("driving.ways.ahead" if facing else f"driving.ways.{self.driving}")
        return Response().speak(say("driving.started", way=way, speed=self._speed_words()), ASSERTIVE)

    def _drive_step(self, **_a) -> Response:
        """One move of the drive, when drive_due() says. Each is made as a held step is: it ticks, its crossing
        sounds play, the map is drawn at most held_draw_rate times a second, and the place is said when the
        drive stops. Blocked, as at a pole in north-fixed, the drive stops there."""
        if self.driving is None:
            return Response()
        now = self.clock()
        # Keep to the beat; if the clock was very late, start again from now rather than making two moves at once.
        interval = self._drive_interval()
        self._drive_due = max(self._drive_due + interval, now + interval / 2)
        if self.driving == "network":
            return self._drive_network_step(now)
        result = self.world.step(self.driving, turn_deg=self.settings["turn_deg"])
        if not result.moved:
            return self._drive_end(blocked=True)
        self.selected = None
        self.held_moves += 1
        self._hold_path(result.path)
        r = Response(redraw=self._draw_due(now)).earcon("tick")
        return self._drive_heard(self._crossing_sounds(r, result.path), result.path)

    def _drive_heard(self, r: Response, path) -> Response:
        """What you hear after a move of the drive that goes on (P5-T6c, NAV-14, UX 5.6): what changed in the place,
        said as after a step and only that, so each change cuts off the one before when they come too fast to say
        (ANN-3); the search for points of interest passed, for their ding; and the beacon's swing along the move."""
        text = self._changes_said(always=False)
        if text:
            r.speak(text, ASSERTIVE)
        path = [tuple(p) for p in path or ()]
        self._drive_swing = path if len(path) >= 2 else None
        if path:
            if self._drive_unsearched:
                shift = round((self._drive_unsearched[-1][1] - path[0][1]) / 360.0) * 360.0
                path = [(lat, lon + shift) for lat, lon in path[1:]]
            self._drive_unsearched += path
        return self._drive_ding_next(r)

    def _drive_hearing_reset(self) -> None:
        self._drive_unsearched = []
        self._drive_search = None
        self._drive_dinged = set()
        self._drive_swing = None

    def _point_layers_shown(self) -> set:
        shown = self.visible.shown_layers(self.world.zoom_m)
        return {l.id for l in self.layers.layers() if l.id in shown and l.geometry == "point"}

    def _drive_ding_next(self, r: Response) -> Response:
        """Start the search for points of interest along the path driven since the last search began, when none is
        running (P5-T6c): it runs as Passed over's does, in the background, so a move never waits for it. The path
        waiting meanwhile is searched next, so a slow search never loses a point. Only with the ding switched on, or
        the points named while driving (P5-T13aa)."""
        if (self._drive_search is not None or self.driving is None or len(self._drive_unsearched) < 2
                or not (self.earcon_on("ding") or self._drive_names_points())):
            return r
        layers = self._point_layers_shown()
        if not layers:
            return r
        path, self._drive_unsearched = self._drive_unsearched, [self._drive_unsearched[-1]]
        job = {"gen": self._crossed_gen, "path": path, "passed_m": self.passed_distance_m(),
               "zoom_m": self.world.zoom_m, "layers": layers, "leave_out": frozenset(self._drive_along),
               "drive": True}
        self._drive_search = self._crossed_job = job
        r.background = True
        return r

    def _drive_turn(self, beacon: dict) -> dict | None:
        """The beacon's swing along the move just made (P5-T6c, SON-10): placed every TURN_FRAME_S from the way the
        path went at its start to the way you face now, over the time until the next move, as a network turn is
        (P5-T2i), so the beacon swings round as the road bends. None when the way hardly turned."""
        path, self._drive_swing = self._drive_swing, None
        if path is None or self.driving is None or beacon["placed"] is None or describer.facing(self.world) is None:
            return None
        legs = []
        for (lat0, lon0), (lat1, lon1) in zip(path, path[1:]):
            d = geodesy.distance_m(lat0, lon0, lat1, lon1)
            if d > 0.01:
                legs.append((d, geodesy.bearing_deg(lat0, lon0, lat1, lon1)))
        if not legs:
            return None
        first = legs[0][1]
        if max(abs((b - first + 180.0) % 360.0 - 180.0) for _d, b in legs) < DRIVE_SWING_MIN_DEG:
            return None
        seconds = self._drive_interval()
        n = max(1, min(DRIVE_SWING_FRAMES, round(seconds / TURN_FRAME_S)))
        total = sum(d for d, _b in legs)
        frames, i, gone = [], 0, 0.0
        for k in range(n):
            at = total * k / n
            while i < len(legs) - 1 and gone + legs[i][0] <= at:
                gone += legs[i][0]
                i += 1
            frames.append({"at_s": round(seconds * k / n, 6), "placed": self.beacon(facing=legs[i][1])["placed"]})
        frames.append({"at_s": seconds, "placed": beacon["placed"]})
        return {"seconds": seconds, "frames": frames}

    def _drive_end(self, blocked: bool = False, **_a) -> Response:
        """The drive stops: "Stopped.", with the place it stopped at said as after a step (ANN-3)."""
        self.driving = None
        r = Response(redraw=True, panel_later=True)
        if blocked:
            r.earcon("blocked")
        if not self.held_moves:
            self._drive_hearing_reset()
            return r.speak(say("driving.stopped"), ASSERTIVE)
        self.held_moves = 0
        self._drawn_at = self.clock()
        if self.world.network is not None:   # where you are, as Space says it, then what changed (P5-T6b)
            along, self._drive_along = frozenset(self._drive_along), set()
            self._drive_network_feature(self._drive_network_link())
            said, changed = self._network_here_said() or "", self._changes_said()
            r.speak(say("driving.stopped_at", place=f"{said} {changed}".strip()), ASSERTIVE)
            path, self._held_path = self._held_path, []
            return self._crossed_after(r, path, along, dinged=self._drive_stopped())
        r = self._no_tick(self._step_heading(self._arrived(r)))
        speech = [a for a in r.announcements if a["channel"] == SPEECH]
        if speech:   # one announcement, so the place does not cut "Stopped." off
            speech[0]["text"] = say("driving.stopped_at", place=speech[0]["text"])
        else:
            r.speak(say("driving.stopped"), ASSERTIVE)
        path, self._held_path = self._held_path, []
        return self._crossed_after(r, path, dinged=self._drive_stopped())

    def _drive_forget(self) -> None:
        """A jump or a new way of moving ended the drive: the command said where you are, so nothing more."""
        self.driving = None
        self.held_moves = 0
        self._held_path = []
        self._drive_along = set()
        self._drive_hearing_reset()

    def _drive_stopped(self) -> frozenset:
        """The drive has stopped: the points it dinged for, so the search along the whole drive dings only for those
        it had not reached yet (P5-T6c)."""
        dinged = frozenset(self._drive_dinged)
        self._drive_hearing_reset()
        return dinged

    # Driving in network mode (P5-T6b, NAV-14, user experience description 5.6). Each move goes one step along the
    # network, through bends and name changes as Up does, and on through a junction where the road of the same name
    # carries on, as no choice is needed there. The drive stops at the next junction where a choice is needed, said
    # as on arrival, or at a stop point of a chosen category, said as Up says it. One-way rules are not kept.

    def _drive_network_from(self):
        """Where the next move along the network starts: (link, metres along, forwards), or None where there is
        no way on, as at a junction with no link chosen."""
        state, nets = self.world.network, self.store.network
        if state.at_junction:
            junction = nets.junction(state.junction)
            end = network_mode.end_of_way(junction, state.chosen) if junction is not None else None
            if end is None:
                return None
            return end.link, (0.0 if end.at_start else end.link.length_m), end.at_start
        link = nets.link(state.link)
        return None if link is None else (link, state.along_m, state.towards_end)

    def _drive_network_link(self):
        """The link the drive is on or last came along, for the current feature when it stops."""
        state, nets = self.world.network, self.store.network
        if not state.at_junction:
            return nets.link(state.link)
        return nets.link(state.came.link) if state.came is not None else None

    def _drive_carries_on(self, junction, came):
        """The link a drive goes on along at a junction: the one road with the name of the road you came along
        (DP282's first rule, without its "straight ahead" for an unnamed road). None where a choice is needed: a
        roundabout, an unnamed road, no road of that name going on, or two; and on a border, every tripoint."""
        state = self.world.network
        if came is None or network_mode.is_roundabout(junction) or network_mode.is_border(state.network_type):
            return None
        name = came.link.name or came.link.ref
        if not name:
            return None
        same = [e for e in network_mode.choices(junction, state.classes, came)
                if e is not came and (e.link.name or e.link.ref) == name]
        return same[0] if len(same) == 1 else None

    def _drive_network_feature(self, link) -> None:
        """The current feature after a drive, as after Up (P5-T2h): the road, railway or river travelled along, or
        on a border the area you go round."""
        state = self.world.network
        if state.network_type in TRAVELLED_BY_FEATURE:
            feature = link.feature if link is not None else None
        elif network_mode.is_border(state.network_type):
            feature = state.area
        else:
            feature = None
        if feature is not None:
            coast = self._coast_is_chosen()
            self.set_current_feature(feature)
            if coast:
                self._coast_chosen = self._current

    def _drive_network_step(self, now: float) -> Response:
        """One move of a drive in network mode: one step along the network (see above)."""
        w, state, nets = self.world, self.world.network, self.store.network
        start = self._drive_network_from()
        if start is None:
            return self._drive_end(blocked=True)
        link, along_m, forwards = start
        border = network_mode.is_border(state.network_type)
        area_before = state.area
        left, moved, path, on = w.step_m, 0.0, [], None
        stops = self.stop_categories()
        for _ in range(DRIVE_JUNCTIONS_PER_MOVE):
            went = network_mode.travel(nets, link, along_m, forwards, state.classes, limit_m=left, stops=stops)
            path += list(went.path)[1:] if path else list(went.path)
            self._drive_along |= went.features
            left -= went.distance_m
            moved += went.distance_m
            if border:   # round the same area, or off round another along a third border (P5-T2l)
                state.area, state.area_left = network_mode.kept(state.area, state.area_left, went.link,
                                                                went.forwards)
            on = self._drive_carries_on(went.junction, went.came) if went.junction is not None else None
            if on is None or left <= 0.5:
                break
            link, forwards = on.link, on.at_start
            along_m = 0.0 if forwards else link.length_m
        if went.junction is None and moved < 0.5:   # nowhere to go, such as a damaged record ahead
            return self._drive_end(blocked=True)
        if went.junction is not None:
            lat, lon = went.junction.lat, went.junction.lon
        else:
            lat, lon = went.link.point_at(went.along_m)
        self._go_to(lat, lon, None, None)
        self.held_moves += 1
        self._hold_path(path)
        along = frozenset(self._drive_along)
        if went.junction is not None and on is not None:   # at a junction the drive goes on through
            state.at(went.junction.id, went.heading,
                     came=None if went.came is None else Way(went.came.link.id, went.came.at_start),
                     chosen=Way(on.link.id, on.at_start))
            w.face(went.heading)
            self._panel_cache = None
            r = Response(redraw=self._draw_due(now)).earcon("tick")
            return self._drive_heard(self._crossing_sounds(r, path, along), path)
        if went.junction is None and went.stop is None:   # part way along, the drive goes on
            state.on(went.link.id, went.along_m, went.forwards, went.heading)
            w.face(went.heading)
            self._panel_cache = None
            r = Response(redraw=self._draw_due(now)).earcon("tick")
            return self._drive_heard(self._crossing_sounds(r, path, along), path)
        # The drive stops: at a junction where a choice is needed, said as on arrival, or at a stop point.
        self.driving = None
        self.held_moves = 0
        self._drive_along = set()
        self._drive_network_feature(went.link)
        if went.junction is not None:
            said = self._network_arrive(went.junction, went.came, went.heading, area_before=area_before)
        else:
            state.on(went.link.id, went.along_m, went.forwards, went.heading)
            w.face(went.heading)
            self._panel_cache = None
            state.stop = went.stop
            if went.stop.feature and self.store.feature(went.stop.feature) is not None:
                self.set_current_feature(went.stop.feature)   # a bus stop is the current feature (P5-T3c)
            said = self._stop_said(went.link, went.stop)
        self._drawn_at = now
        r = self._moved()
        changed = self._changes_said()
        r.speak(f"{said} {changed}" if changed else said, ASSERTIVE)
        r = self._crossing_sounds(r, path, along)
        held, self._held_path = self._held_path, []
        return self._crossed_after(r, held, along, dinged=self._drive_stopped())

    def _speed_words(self, speed: float | None = None) -> str:
        speed = float(self.settings["drive_speed"]) if speed is None else float(speed)
        if speed == 1:
            return say("driving.speed_one")
        return say("driving.speed", speed=f"{speed:g}")

    def _drive_speed(self, direction: int) -> Response:
        """Ctrl+Page Up and Ctrl+Page Down: the next speed in DRIVE_SPEEDS, while driving or not. Speed is in
        steps a second, so it follows the step size, not the scale (DP72)."""
        now = float(self.settings["drive_speed"])
        if direction > 0:
            faster = [v for v in DRIVE_SPEEDS if v > now + 1e-9]
            if not faster:
                return Response().speak(say("driving.fastest", speed=self._speed_words()), ASSERTIVE)
            new = faster[0]
        else:
            slower = [v for v in DRIVE_SPEEDS if v < now - 1e-9]
            if not slower:
                return Response().speak(say("driving.slowest", speed=self._speed_words()), ASSERTIVE)
            new = slower[-1]
        self.settings.set("drive_speed", new)
        # The next move comes when it was due, and the new speed from it on (P5-T13y): bringing it forward made the
        # clicks uneven when the keys were pressed quickly. The hum's pitch changes at once.
        return Response(settings_changed=True).speak(say("driving.speed_said", speed=self._speed_words()),
                                                     ASSERTIVE)
