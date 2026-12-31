"""Shape mode's commands, for the session (P6-T26; TCH-5, DP331 to DP334, VIS-2, ACC-7).

MapSession takes these in as a mixin, so session.py keeps only the hooks: the "shape" key region in place of the
map's, the drawing, the Information panel's groups, and the background work. Everything said comes from
templates.yaml, under shape_mode and shape.

Shape mode never moves you: the view has its own camera (ShapeMode), and leaving it is back where you were. A jump
while in it, such as Go to coordinates, leaves it.
"""
from __future__ import annotations

import numpy as np

from mapcore.commands import registry
from mapcore.describe import say, templates
from mapcore.describe import words
from mapcore.geo import geodesy
from mapcore.report import PANEL_FIRST   # each level of the Show group's tree lists this many, then Run report
from mapcore.shape import drive as D
from mapcore.shape.along import RouteCommands
from mapcore.shape import line as L
from mapcore.shape import measures as M
from mapcore.shape import scan as S
from mapcore.shape.mode import HEAVY, READ_SHARE, WAIT_S, ShapeMode, long_estimate_m, work, work_line
from mapcore.shape.roam import RoamCommands
from mapcore.shape.trace import CIRCLE, TraceCommands

ASSERTIVE, POLITE = "assertive", "polite"
LISTEN = ("scan", "roam", "trace", "drive", "follow")   # the choices of the Listen group, in order
# What can be set for each of them in the Listen group, in a box with OK and Cancel, and the choices' settings.
LISTEN_SET = {"scan": ("rows", "columns"), "drive": ("time", "bearing"), "follow": ("time", "gap", "bearing"),
              "roam": ("heard", "sound", "speed", "rows", "columns"), "trace": ("time",)}
LISTEN_CHOICES = {"bearing": "shape_bearing", "heard": "shape_roam_heard", "sound": "shape_roam_sound"}
LISTEN_CELLS = {"rows": "shape_scan_rows", "columns": "shape_scan_columns"}   # multiples of 3 (P6-T68)
SHAPE_GROUPS = ("shape_choice", "shape_listen", "shape_measures", "shape_view")   # the PO's order (P6-T67)
# Shape mode's colours, all in one dialog with OK and Cancel (P6-T28), and one by one in the panel (P6-T76).
LINE_WIDTH = 2                  # a line is never drawn thinner than this, in pixels (P6-T96)
COLOUR_FIELDS = ("shape_colour", "shape_brightness", "shape_edge_colour", "shape_edge_brightness",
                 "shape_background", "shape_background_brightness")
EDGE = "shape_edge_thickness"   # 0, no edge, to 5: this many times the theme's width of an outline (P6-T76)
# Commands of the map that mean the same in shape mode, from a menu: the zoom keys zoom the view.
# The shells' driving clock sends drive.step for shape mode's drive too (P6-T37).
SHAPE_INSTEAD = {"zoom.in": "shape.zoom_in", "zoom.out": "shape.zoom_out", "drive.step": "shape.drive_step",
                 "where.position": "shape.position"}
# The only commands that work in shape mode besides its own, as the PO chose on 24 December 2026 (P6-T67). Shift and
# a number, one for each of its groups, and what the shells send themselves, are allowed in _shape_has.
SHAPE_KEEPS = ("help.keys", "help.describer", "focus.map", "speech.repeat", "panel.go", "panel.hear",
               "panel.next_group", "panel.previous_group")
# These do not stop the spatial voice, which says the borders and the hours on a drive (P6-T41).
SHAPE_TALKS_ON = ("shape.drive_step", "shape.steer_left", "shape.steer_right", "shape.steer_straight")
# Shift and an arrow move one grid position across or down the screen (P6-T32).
PAN = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
FINE_PIXELS = 1.0             # at a small scale the scan reads the outline in view at about this many pixels
FINE_KEPT = 27                # the scan's outlines kept, one for each grid position visited lately
BEEP_GAIN = 2.0
# P6-T36: a click every second while a shape is worked out.
BUSY_EARCON = "shape_working"
BUSY_EVERY_S = 1.0               # the tone of a part in the panel, twice the scan's loudness (P6-T34)
FIT_TIGHT = 1.02              # fitted, the land fills the window but for this share, so its outline shows (P6-T30)


class ShapeCommands(RoamCommands, TraceCommands, RouteCommands):
    """The shape mode half of MapSession: needs its store, settings, map_size, clock and Response."""

    def _shape_handlers(self) -> dict:
        h = {
            "shape.toggle": self._shape_toggle,
            "shape.zoom_in": lambda **a: self._shape_zoom(True),
            "shape.zoom_out": lambda **a: self._shape_zoom(False),
            "shape.fit": self._shape_fit,
            "shape.position": self._shape_position_said,
            "shape.panel": self._shape_panel_toggle,
            "shape.row_up": lambda **a: self._shape_row(-1),
            "shape.row_down": lambda **a: self._shape_row(+1),
            "shape.row_first": lambda **a: self._shape_row_edge(top=True),
            "shape.row_last": lambda **a: self._shape_row_edge(top=False),
            "shape.row_again": self._shape_row_again,
            "shape.pause": self._shape_pause,
            "shape.closest": self._shape_closest,
            "shape.scan_all": self._shape_scan_all,
            "shape.row_words": self._shape_row_words,
            "shape.turn": self._shape_turn,
            "shape.edge": lambda **a: self._shape_view_box_open(EDGE),
            "shape.colours": self._shape_colours,
            "shape.view_apply": self._shape_view_apply,
            "shape.drive_step": self._shape_drive_step,
            "shape.steer_left": lambda **a: self._shape_steer(-1),
            "shape.steer_right": lambda **a: self._shape_steer(1),
            "shape.steer_straight": lambda **a: self._shape_steer(0),
            "shape.drive_set_apply": self._shape_drive_set_apply,
            **self._roam_handlers(),
        }
        for word, (across, down) in PAN.items():
            h[f"shape.pan_{word}"] = (lambda a_=across, d=down, **a: self._shape_pan(a_, d))
        for n in range(1, len(M.MEASURE_KEYS) + 1):
            h[f"shape.measure_{n}"] = (lambda n=n, **a: self._shape_say_measure(n))
        return h

    # Shape mode's own keys (P6-T67) ---------------------------------------------------------------------------

    def _shape_has(self, command) -> bool:
        """Whether a command works in shape mode. A pointer command, such as an answer from a dialog, does; Go to's
        leaves shape mode, as a jump does. The mouse on the map does not, as it is the main map's."""
        if command.name.startswith("shape.") or command.name in SHAPE_KEEPS or command.name in SHAPE_INSTEAD:
            return True
        if self._shape_group_key(command) is not None:
            return True
        return command.pointer and not command.name.startswith("map.")

    @staticmethod
    def _shape_group_key(command) -> int | None:
        """Which of shape mode's groups a main map's group command, on Shift and a number, goes to; None for none."""
        ids = [f"panel.{gid}" for gid in registry.panel_groups()[:len(SHAPE_GROUPS)]]
        return ids.index(command.name) if command.name in ids else None

    def _shape_label(self, command) -> str:
        """A command's words in F1 help and the key describer: in shape mode, some mean something else."""
        if self.shape is None:
            return command.label
        if command.name == "shape.toggle":
            return say("shape_mode.leave_label")
        if self.shape.line and command.name in templates()["shape_mode"]["line"]["labels"]:
            return templates()["shape_mode"]["line"]["labels"][command.name]
        number = self._shape_group_key(command)
        return command.label if number is None else templates()["shape_mode"]["group_keys"][number]

    def shape_here(self) -> bool:
        """Whether Ctrl+I would enter shape mode: a shell that is to fill the screen does so first, so the view is
        fitted, and its scale said, at the full size (P6-T67)."""
        return self.shape is None and self._shape_area() is not None

    def _shape_words_key(self, key: str) -> str:
        """Where these words of shape mode are in the templates: a line's own where it has them, as it has no edge, no
        land and no hours of the clock (P6-T96)."""
        found = templates()["shape_mode"]["line"]
        for step in key.split("."):
            found = found.get(step) if isinstance(found, dict) else None
        return f"shape_mode.line.{key}" if self.shape is not None and self.shape.line and found else f"shape_mode.{key}"

    def _shape_said(self, key: str, /, **values) -> str:
        return say(self._shape_words_key(key), **values)

    # What the shells need ------------------------------------------------------------------------------------

    def shape_view(self) -> dict | None:
        """For the shells, after every response: None outside shape mode; else {"panel": shown or hidden, "title":
        the window's title, "keys": the region whose keys the map has}. The web page looks the keys up there while
        the map has focus."""
        if self.shape is None:
            return None
        # While a shape is worked out, the shell plays this earcon every second, so you hear something is happening
        # (P6-T36); None when not working, or the earcon or all sound is off.
        busy = None
        if self.shape.working and self.earcon_on(BUSY_EARCON):
            busy = {"every_ms": BUSY_EVERY_S * 1000, "earcon": self.earcon_file(BUSY_EARCON)}
        return {"panel": self.shape.panel_shown, "title": self.map_label(), "name": self.shape.area.name,
                "busy": busy, "keys": self._map_region()}

    def _shape_view_said(self) -> str:
        """The view, said as the main map says it (P6-T32)."""
        return words.view_text(self.shape.zoom_m, self._units())

    def _shape_position(self) -> str:
        """ "View 200 kilometres. Position 2 in and 3 down in grid 3 by 3." (P6-T32, P6-T33)"""
        s = self.shape
        return say("shape_mode.view", view=self._shape_view_said(),
                   position=say("shape_mode.position", across=s.grid_col + 1, down=s.grid_row + 1, size=s.grid_size))

    def _shape_position_said(self, **_a):
        """P: "3 across, 1 down in grid 9 by 9." (P6-T46)"""
        s = self.shape
        return self.Response().speak(say("shape_mode.position_said", across=s.grid_col + 1, down=s.grid_row + 1,
                                         size=s.grid_size), ASSERTIVE)

    def _shape_moved(self) -> str:
        """ "1 in, 2 down." after a move: the scale and the grid's size stay the same (P6-T33)."""
        s = self.shape
        return say("shape_mode.moved", across=s.grid_col + 1, down=s.grid_row + 1)

    # Entering and leaving ------------------------------------------------------------------------------------

    def _shape_area(self):
        """The current area: the current feature if it is an area, or a line such as a road, a railway or a river
        (P6-T96), else the first area said here."""
        feature = self.current_feature if self.current_bookmark is None else None
        if feature is not None and self._geometry(feature) == "line" and L.fits(feature.record):
            return feature
        if feature is not None and self._geometry(feature) == "area" and feature.record.get("bbox") is not None:
            return feature
        first = self._first_said_here()
        return first if first is not None and first.record.get("bbox") is not None else None

    def _shape_toggle(self, **_a):
        if self.shape is not None:
            return self._shape_leave()
        area = self._shape_area()
        if area is None:
            return self.Response().speak(say("shape_mode.none"), ASSERTIVE)
        if self.driving is not None:
            self._drive_forget()
        self._shape_gen += 1
        self.shape = ShapeMode(area=area, gen=self._shape_gen, line=self._geometry(area) == "line")
        self._shape_fit_view()
        self.panel_on_item, self.panel_at_group = False, SHAPE_GROUPS[0]   # the panel starts with Show (P6-T67)
        r = self.Response(redraw=True, panel_stale=True, menus_changed=True, focus={"region": "map"})
        done = self._shape_work(r)
        entered = "shape_mode.entered_turned" if self.settings["shape_turned"] else "shape_mode.entered"
        text = say(entered, name=area.name, view=self._shape_view_said())
        if done:
            text += " " + self.shape.described[0]["words"] if self.shape.described else ""
        else:
            text += " " + say("shape_mode.working")
        text += " " + say("shape_mode.hint", leave=self._key_said("shape.toggle"))
        return r.speak(text, ASSERTIVE)

    def _shape_leave(self, said: bool = True):
        self.shape = None
        self.panel_on_item = False   # not on an item of shape mode's panel
        self._shape_job = None
        self._shape_gen += 1
        r = self.Response(redraw=True, panel_stale=True, details_stale=True, menus_changed=True)
        return r.speak(say("shape_mode.left"), ASSERTIVE) if said else r

    # The work -------------------------------------------------------------------------------------------------

    def _shape_work(self, r) -> bool:
        """Start working out the measures for the choice of parts, and do it at once if it takes under WAIT_S;
        else the rest is handed to the shell's background worker (r.background). True when done."""
        s = self.shape
        s.measures, s.described = None, []
        s.run = work_line(self.store, s.area) if s.line else work(self.store, s.area, s.shape, s.choice, s.part)
        end = self.clock() + WAIT_S
        try:
            while self.clock() < end:
                if next(s.run) == HEAVY:   # seconds of work to come: the background does it (P6-T34)
                    break
        except StopIteration as finished:
            self._shape_done(finished.value)
            self._shape_along_start(r)
            return True
        self._shape_job = {"shape": True, "gen": s.gen, "run": s.run}
        r.background = True
        return False

    def _shape_done(self, result) -> None:
        s = self.shape
        s.run = None
        s.shape, s.measures = result
        if s.measures is None:
            s.described = []
            return
        if s.choice == "part" and s.part is not None:
            s.part = s.measures.part
        s.described = (L if s.line else M).describe(s.measures, self._units())
        self._panel_cache = None
        self._shape_set_heading()
        # Now the land is known, the view is fitted to it, not to its box, and the grid is cut on it (P6-T46).
        if s.fitted or s.extent is None:
            self._shape_fit_view(keep_grid=not s.fitted)

    def shape_job_steps(self, job: dict):
        """The background work, as steps, for the web's worker (crossed_more)."""
        return job["run"]

    def shape_job_search(self, job: dict, cancelled=None):
        """The background work at once, on the desktop's thread: the result, or None when stopped or stale."""
        run = job["run"]
        try:
            while True:
                if cancelled is not None and cancelled() or self.shape is None or self.shape.gen != job["gen"]:
                    run.close()
                    return None
                next(run)
        except StopIteration as finished:
            return finished.value

    def shape_job_finish(self, job: dict, result):
        """The background work is done: the panel fills in, and the first measure is said."""
        s = self.shape
        if result is None or s is None or s.gen != job["gen"]:
            return self.Response()
        if job.get("along"):
            return self._shape_along_done(result)
        if s.run is not job["run"]:
            return self.Response()
        self._shape_done(result)
        r = self.Response(panel_stale=True, redraw=True)
        self._shape_along_start(r)
        text = say("shape_mode.ready", name=s.area.name)
        if s.described:
            text += " " + s.described[0]["words"]
        return r.speak(text, POLITE)

    def _shape_not_ready(self):
        return self.Response().speak(say("shape_mode.still_working", name=self.shape.area.name), ASSERTIVE)

    # The view -------------------------------------------------------------------------------------------------

    def _shape_zoom(self, closer: bool):
        """Page Down: the scale divided by 3, into the middle grid position; Page Up: back to the grid position
        this one is in (P6-T32)."""
        s = self.shape
        ninth = self._shape_paused_ninth() if closer else None
        cursor = self._shape_roam_ground() if closer and self._shape_roams() else None
        traced = self._shape_trace_reached()
        if not (s.grid_in() if closer else s.grid_out()):
            return self.Response().speak(say("shape_mode.closest" if closer else "shape_mode.widest"), ASSERTIVE)
        if ninth is not None:   # paused: into the ninth the scan had reached, not the middle (P6-T35)
            s.grid_col += ninth[0] - 1
            s.grid_row += ninth[1] - 1
        elif cursor is not None:
            self._shape_roam_grid(cursor)
        s.paused = s.playing = None
        if traced is not None:
            self._shape_trace_into(traced)
        else:
            s.place(*self.map_size)
        s.row = None   # the scan starts again at the top row at each new grid position (P6-T33)
        return self.Response(redraw=True).speak(self._shape_trace_position(), ASSERTIVE)

    def _shape_closest(self, **_a):
        """End: the closest scale, keeping the middle of the view (P6-T33)."""
        s = self.shape
        cursor = self._shape_roam_ground() if self._shape_roams() else None
        traced = self._shape_trace_reached()
        if not s.grid_in():
            return self.Response().speak(say("shape_mode.closest"), ASSERTIVE)
        if traced is not None:   # a step at a time, as the edge is a little elsewhere in each finer outline (P6-T55)
            traced = self._shape_trace_into(traced)
            while s.grid_in():
                traced = self._shape_trace_into(traced)
        while s.grid_in():
            pass
        if cursor is not None:
            self._shape_roam_grid(cursor)
        s.place(*self.map_size)
        s.row = None
        return self.Response(redraw=True).speak(self._shape_trace_position(), ASSERTIVE)

    def _shape_pan(self, across: int, down: int):
        """Shift and an arrow: one grid position across or down the screen, so in a turned view up is the top of
        the screen (P6-T32)."""
        s = self.shape
        if not s.grid_move(across, down):
            if self.earcon_on("blocked"):   # as wherever else there is no way on (NAV-1, P6-T55); in words if it is off
                return self.Response().earcon("blocked")
            return self.Response().speak(say("shape_mode.edge", side=say(
                f"shape_mode.sides.{s.grid_side(across, down)}")), ASSERTIVE)
        s.place(*self.map_size)
        s.row = None
        s.paused = s.playing = None
        return self.Response(redraw=True).speak(self._shape_moved(), ASSERTIVE)

    def _shape_fit_view(self, keep_grid: bool = False) -> None:
        """Fit the view to the chosen land, so it touches the top and bottom of the window, or its left and right
        (P6-T30). Fitted to the land's box first, as before the land is known; then, with the land known, moved
        and zoomed on its points as they fall on the screen, a few times, as the globe is not flat. That is the
        view on arrival, and the shape grid starts again on it, 1 by 1, unless keep_grid, as when the view turns:
        then the view goes to the same grid position of the new grid (P6-T32)."""
        from mapcore.render import globe
        from mapcore.render.scene import view_for
        from mapcore.shape.mode import CLOSEST_ZOOM_M, WIDEST_ZOOM_M

        s = self.shape
        w, h = self.map_size
        s.fit(w, h)
        for _ in range(3):
            box = self._shape_land_screen(clamp=False)
            if box is None:
                break
            x0, y0, x1, y1 = box
            at = globe.from_screen(view_for(s.camera(), w, h, heading_up=True), w, h, (x0 + x1) / 2, (y0 + y1) / 2)
            if at is None:
                break
            s.lat, s.lon = at
            share = max((x1 - x0) / max(w, 1), (y1 - y0) / max(h, 1), 1e-6)
            s.zoom_m = s.fit_zoom_m = min(max(s.zoom_m * share * FIT_TIGHT, CLOSEST_ZOOM_M), WIDEST_ZOOM_M)
        s.fitted = True
        s.arrival = (s.lat, s.lon, s.zoom_m)
        s.extent = self._shape_land_screen(clamp=not s.line)
        if s.line and s.extent is not None:
            s.extent = L.with_room(s.extent)
        s.fine.clear()
        if not keep_grid:
            s.grid_reset()
            s.row = None
            s.paused = s.playing = None
        s.place(w, h)

    def _shape_land_screen(self, clamp: bool = True):
        """The chosen land's box on the screen in the view as it is, (left, top, right, bottom) in pixels; with
        clamp, only the part within the window. None when the land is not known yet or none of it is in view."""
        s = self.shape
        if s.shape is None or not s.shape.parts:
            return None
        import numpy as np
        import shapely
        from mapcore.render import globe
        from mapcore.render.scene import view_for

        if s.land_lat_lon is None:
            s.land_lat_lon = s.shape.projection.inverse_many(shapely.get_coordinates(self._shape_land()))
        lat, lon = s.land_lat_lon
        if not len(lat):
            return None
        w, h = self.map_size
        view = view_for(s.camera(), w, h, heading_up=True)
        px, py, depth = globe.project_points(view, lat, lon)
        seen = depth >= 0
        if not seen.any():
            return None
        r = globe._radius(view, w, h)
        sx, sy = w / 2 + r * px[seen], h / 2 - r * py[seen]
        x0, y0, x1, y1 = float(sx.min()), float(sy.min()), float(sx.max()), float(sy.max())
        if clamp:
            x0, y0, x1, y1 = max(x0, 0.0), max(y0, 0.0), min(x1, float(w)), min(y1, float(h))
            if x1 - x0 < 1.0 or y1 - y0 < 1.0:
                return None
        return x0, y0, x1, y1

    def _shape_fit(self, **_a):
        s = self.shape
        traced = self._shape_trace_reached() if s.level else None
        self._shape_fit_view()
        if traced is not None:   # it goes on round the whole edge from where it had reached (P6-T57)
            self._shape_trace_into(traced)
        view = self._shape_view_said()
        if s.choice == "whole":
            text = self._shape_said("fit", view=view)
        else:   # "All of Kodiak Island again.", "All of the mainland again."
            part = self._shape_part(s.part) if s.choice == "part" else None
            what = self._shape_part_words(part) if part is not None else self._shape_choice_words()
            text = say("shape_mode.fit_part", what=what, view=view)
        if traced is not None:
            self._shape_drive_wait(text)
        return self.Response(redraw=True).speak(text, ASSERTIVE)

    def _shape_panel_toggle(self, **_a):
        s = self.shape
        s.panel_shown = not s.panel_shown
        r = self.Response()
        if not s.panel_shown:
            r.focus = {"region": "map"}
        return r.speak(say("shape_mode.panel_shown" if s.panel_shown else "shape_mode.panel_hidden"), ASSERTIVE)

    # The choice of parts and the measures ----------------------------------------------------------------------
    # The parts chosen are drawn, scanned and measured alone, and the view is fitted to them (P6-T30).

    def _shape_choice_words(self, choice: str | None = None) -> str:
        """What a choice shows, in words: "the whole area", "the largest part, the mainland", "Kodiak Island"."""
        s = self.shape
        t = templates()["shape_mode"]
        choice = choice or s.choice
        if s.line:
            return s.area.name
        if choice == "part":
            got = self._shape_part(s.part)
            return self._shape_part_words(got) if got is not None else t["choices"]["part"].format(number=s.part)
        if choice == "group":
            group = self._shape_group(s.part)
            return group.name if group is not None else t["choices"]["whole"]
        if choice == "largest" and s.shape is not None and s.shape.parts:
            return t["choices"]["largest_named"].format(name=self._shape_part_words(s.shape.parts[0]))
        return t["choices"][choice]

    def _shape_group(self, number: int | None):
        s = self.shape
        if s.shape is None or number is None or not 1 <= number <= len(s.shape.groups):
            return None
        return s.shape.groups[number - 1]

    def _shape_part(self, number: int | None):
        s = self.shape
        if s.shape is None or number is None:
            return None
        parts = s.shape.parts
        if 1 <= number <= len(parts) and parts[number - 1].number == number:   # numbered in order, from 1
            return parts[number - 1]
        return next((p for p in parts if p.number == number), None)

    def _shape_part_words(self, part) -> str:
        """A part by its name (P6-T30): the island, region or county it is; the largest with none, "the mainland";
        any other with none, "part 7"."""
        t = templates()["shape_mode"]
        if part.name:
            return str(part.name)
        return t["mainland"] if part.number == 1 else t["choices"]["part"].format(number=part.number)

    def _shape_share_words(self, part) -> str:
        """A part's share of the whole area: "84 percent", "0.4 percent", "under 0.1 percent"."""
        return self._shape_share_km2(part.area_km2)

    def _shape_share_km2(self, area_km2: float) -> str:
        t = templates()["shape_mode"]
        total = self.shape.shape.area_km2
        share = 100.0 * area_km2 / total if total > 0 else 100.0
        if share >= 1.0:
            return t["share"].format(share=f"{round(share):,}")
        if share >= 0.1:
            return t["share"].format(share=f"{share:.1f}")
        # "under 0.1 percent", "under 0.01 percent", down to "under 0.000001 percent" (P6-T34)
        places = 1
        while places < 6 and share < 10.0 ** -places / 10.0:
            places += 1
        return t["share_small"].format(below=f"{10.0 ** -places:.{places}f}")

    def _shape_item_beep(self, item: str) -> list[dict] | None:
        """The tone for an item of the Show group's tree (P6-T30, P6-T35): from where it lies in what is shown, so
        what is shown sounds from the middle, as it fills the view, and anything beyond it from the edge nearest
        it. A part from its point, a group from its largest part's, the area from the middle of all its parts."""
        import shapely

        s = self.shape
        if s is None or s.shape is None or not s.shape.parts or not item.startswith("shape:"):
            return None
        kind, _sep, value = item[len("shape:"):].partition(":")
        if kind == "choice":
            chosen, number = s.choice == "whole", None
        elif kind in ("part", "tree", "group") and value.isdigit():
            number = int(value)
            chosen = s.choice == ("group" if kind == "group" else "part") and s.part == number
        else:
            return None
        if chosen:
            return self._shape_beep_at(0.5, 0.5)
        x0, y0, x1, y1 = shapely.total_bounds([p.geom for p in self._shape_chosen()])
        if kind == "choice":
            ax0, ay0, ax1, ay1 = shapely.total_bounds([p.geom for p in s.shape.parts])
            x, y = (ax0 + ax1) / 2.0, (ay0 + ay1) / 2.0
        else:
            if kind == "group":
                group = self._shape_group(number)
                number = group.parts[0] if group is not None and group.parts else None
            part = self._shape_part(number)
            if part is None:
                return None
            x, y = s.shape.projection.forward(np.array([[part.lon, part.lat]]))[0]
        across = (x - x0) / (x1 - x0) if x1 > x0 else 0.5
        up = (y - y0) / (y1 - y0) if y1 > y0 else 0.5
        return self._shape_beep_at(across, up)

    def _shape_beep_at(self, across: float, up: float) -> list[dict] | None:
        """The panel's tone from a place in the whole area, across from 0 at the left and up from 0 at the bottom.
        None when muted or the scan's land tone is off."""
        from mapcore.sound.scene import place

        if self.shape is None or self.shape.shape is None or self.settings["mute"] or not self.earcon_on(S.LAND):
            return None
        direction = float(-S.PAN_DEG + 2.0 * S.PAN_DEG * min(max(float(across), 0.0), 1.0))
        placed = place(S.LAND, direction % 360.0, 0.0, 0.0, 1.0, self.curve(), self.settings["sound_mode"]).to_dict()
        file = self.earcon_file(S.LAND)
        placed["file"] = file
        placed["gain"] *= file["gain"] * BEEP_GAIN
        placed["pitch"] = float(placed["pitch"] * 2.0 ** (2.0 * min(max(float(up), 0.0), 1.0) - 1.0))
        placed["at_s"] = 0.0
        return [placed]

    def _shape_chosen(self) -> list:
        s = self.shape
        return M.chosen_parts(s.shape, s.choice, s.part) if s.shape is not None else []

    def _shape_land(self):
        """The chosen parts' land, prepared, for the scan and the drawing; made when first needed."""
        s = self.shape
        if s.land is None:
            s.land = S.land_of(s.shape, self._shape_chosen())
        return s.land

    def _shape_keep(self, width: int):
        """For the drawing: None for the whole area, else a test that keeps a shape drawn only if it lies on the
        chosen parts. A shape is tested at a point inside it, against the parts as read for the measures, which
        can be a little coarser or finer than the drawing, so a point within a few pixels of them counts."""
        s = self.shape
        if s is None or s.choice == "whole" or s.shape is None or not s.shape.parts:
            return None
        import numpy as np
        import shapely

        land = self._shape_land()
        projection = s.shape.projection
        reach = max(3.0 * READ_SHARE * long_estimate_m(s.area.record["bbox"]),
                    3.0 * s.across_m(width) / max(width, 1))

        def keep(shapes):
            at = shapely.get_coordinates(shapely.point_on_surface(shapes))
            if len(at) != len(shapes):
                return np.ones(len(shapes), bool)
            return shapely.dwithin(land, shapely.points(projection.forward(at)), reach)
        return keep

    def _shape_choose(self, choice: str, part: int | None = None):
        s = self.shape
        if s.working:
            return self._shape_not_ready()
        s.choice, s.part = choice, part
        if choice == "part" and s.shape is not None and not any(p.number == part for p in s.shape.parts):
            s.part = s.shape.parts[0].number if s.shape.parts else None
        if choice == "group" and self._shape_group(part) is None:
            s.choice, s.part = "whole", None
        s.land = s.land_lat_lon = None
        s.drive = s.roam = None   # the drive was round what was shown before (P6-T37)
        s.pulsing = False
        s.box = None if choice == "whole" or s.shape is None else M.box_of(s.shape, self._shape_chosen())
        self._shape_fit_view()
        r = self.Response(panel_stale=True, redraw=True)
        done = self._shape_work(r)
        text = say("shape_mode.showing", what=self._shape_choice_words())
        text += " " + (s.described[0]["words"] if done and s.described else say("shape_mode.working"))
        return r.speak(text, ASSERTIVE)

    def _shape_say_measure(self, number: int):
        s = self.shape
        if s.working:
            return self._shape_not_ready()
        if not s.described:
            return self.Response().speak(say("shape_mode.none"), ASSERTIVE)
        return self.Response().speak(s.described[number - 1]["words"], ASSERTIVE)

    # The view: turning it, the edge's thickness and the colours (P6-T28, P6-T76) ------------------------------

    def _shape_set_heading(self) -> None:
        """Turned when the setting says so and the measures are known: the long side across, the turn the smaller
        way; else north at the top. The view on arrival is fitted again, and the view stays at its grid position."""
        s = self.shape
        m = s.measures
        heading = (m.long_bearing - 90.0) % 360.0 if self.settings["shape_turned"] and m is not None else 0.0
        if heading == s.heading:
            return
        s.heading = heading
        self._shape_fit_view(keep_grid=True)   # the grid is on the screen as drawn, so it turns with the view

    def _shape_turn(self, **_a):
        s = self.shape
        if s.working:
            return self._shape_not_ready()
        cursor = self._shape_roam_ground() if self._shape_roams() else None
        self.settings.set("shape_turned", not self.settings["shape_turned"])
        self._shape_set_heading()
        if cursor is not None:   # the grid has turned: to the position the cursor is in now (P6-T46)
            self._shape_roam_grid(cursor)
            s.place(*self.map_size)
        r = self.Response(redraw=True, settings_changed=True, panel_stale=True)
        if not self.settings["shape_turned"]:
            return r.speak(say("shape_mode.north_up"), ASSERTIVE)
        return r.speak(say("shape_mode.turned", right=M._point(s.heading + 90.0), up=M._point(s.heading)), ASSERTIVE)

    def _shape_view_words(self, setting: str) -> str:
        """ "Edge thickness: 1", "Foreground colour: yellow" or "Foreground brightness: 100 percent" (P6-T76)."""
        from mapcore import settings as settings_mod

        field, value = settings_mod.fields()[setting], self.settings[setting]
        if field["kind"] == "choice":
            value = dict(map(tuple, field["choices"]))[value].lower()
        return self._shape_said(f"view_items.{setting}", value=value)

    def _shape_view_box_open(self, setting: str):
        """One thing set in the View group, in a box of its own; held until OK (P6-T76)."""
        return self._shape_view_fields(self._shape_said(f"view_titles.{setting}"), (setting,))

    def _shape_view_fields(self, title: str, ids):
        from mapcore import settings as settings_mod

        fields = settings_mod.fields()
        return self.Response(dialog={
            "kind": "fields", "title": title, "submit": "shape.view_apply",
            "ok": say("ui.ok"), "cancel": say("ui.cancel"),
            "fields": [dict(fields[f], value=self.settings[f]) for f in ids]})

    def _shape_colours(self, **_a):
        """Every colour and brightness in one dialog, to change several with one OK."""
        return self._shape_view_fields(say("shape_mode.colours_title"), COLOUR_FIELDS)

    @staticmethod
    def _shape_colour_pair(values: dict) -> tuple[str, str]:
        from mapcore.render import themes

        palette = themes.palette()
        return (themes.dimmed(palette[values["shape_colour"]], values["shape_brightness"]),
                themes.dimmed(palette[values["shape_background"]], values["shape_background_brightness"]))

    def _shape_view_apply(self, values: dict | None = None, **_a):
        """OK in the colours dialog or in the box of one thing in the View group. Any colours may be chosen, however
        close together: the PO leaves that to the user (P6-T77)."""
        from mapcore import settings as settings_mod

        values = values or {}
        try:
            chosen = {f: settings_mod.checked(f, values[f]) for f in (*COLOUR_FIELDS, EDGE) if f in values}
        except (ValueError, TypeError) as e:
            return self.Response(error=str(e))
        if not chosen:
            return self.Response()
        for f, v in chosen.items():
            self.settings.set(f, v)
        said = self._shape_view_words(next(iter(chosen))) + "." if len(chosen) == 1 else say("shape_mode.colours_kept")
        return self.Response(redraw=True, settings_changed=True, panel_stale=True).speak(said, ASSERTIVE)

    def _shape_marks(self) -> dict | None:
        """The roaming cursor, drawn as a ring, as network mode's junction is (P6-T45); None when not roaming."""
        cursor = self._shape_roam_mark()
        return None if cursor is None else {"junction": cursor, "link": None}

    # The scan (P6-T27) ------------------------------------------------------------------------------------------

    def _shape_rows(self) -> int:
        """The setting's rows, to the nearest multiple of 3 (P6-T46)."""
        return max(S.ROWS_MIN, min(S.ROWS_MAX, 3 * round(int(self.settings["shape_scan_rows"]) / 3)))

    def _shape_columns(self) -> int:
        """The setting's columns, to the nearest multiple of 3 (P6-T68)."""
        return max(S.COLUMNS_MIN, min(S.COLUMNS_MAX, 3 * round(int(self.settings["shape_scan_columns"]) / 3)))

    def _shape_scan_row(self, number: int, frame=False) -> S.Row:
        """One scan row; frame, when the caller has it already, as for every row."""
        s = self.shape
        w, h = self.map_size
        return S.row(s.shape, self._shape_scan_land(), s.camera(), w, h, number, self._shape_rows(),
                     samples=self._shape_columns(), frame=s.frame(w, h) if frame is False else frame)

    def _shape_scan_land(self):
        """The land the scan hears (P6-T32). At the scale on arrival, or wherever a pixel is no finer than the
        outline the measures read, that outline. Closer in, the outline of what is in view, read at about a pixel
        and kept for the grid position, so what is heard is as fine as what is drawn."""
        import shapely

        s = self.shape
        land = self._shape_land()
        w, h = self.map_size
        pixel = FINE_PIXELS * s.across_m(w) / max(w, 1)
        coarse = READ_SHARE * long_estimate_m(s.area.record["bbox"])
        if s.level == 0 or pixel >= coarse or s.shape is None or s.line:   # a line is read in full
            return land
        key = (s.level, s.grid_col, s.grid_row)
        if key in s.fine:
            return s.fine[key]
        geoms, s.fine_tolerance = self.store.outline(s.area, pixel, within=self._shape_view_box())
        projection = s.shape.projection
        fine = [shapely.transform(g, projection.forward) for g in geoms if g is not None and not g.is_empty]
        fine = S.join(fine) if fine else shapely.Polygon()
        if s.choice != "whole":   # only the chosen parts: the fine land near the coarse parts' land
            fine = shapely.intersection(fine, shapely.buffer(land, 3.0 * coarse))
        shapely.prepare(fine)
        if len(s.fine) >= FINE_KEPT:
            s.fine.pop(next(iter(s.fine)))
        s.fine[key] = fine
        return fine

    def _shape_view_box(self):
        """The view's box in longitude and latitude, (west, south, east, north), west beyond east across the 180
        degree line, from points round and through the window, with a little to spare."""
        from mapcore.render import globe
        from mapcore.render.scene import view_for

        s = self.shape
        w, h = self.map_size
        view = view_for(s.camera(), w, h, heading_up=True)
        lats, lons = [], []
        for i in range(9):
            for j in range(9):
                at = globe.from_screen(view, w, h, w * i / 8, h * j / 8)
                if at is not None:
                    lats.append(at[0])
                    lons.append(geodesy.wrap_lon(at[1] - s.lon))
        if not lats:
            return None
        spare_lat = 0.05 * (max(lats) - min(lats)) + 1e-6
        spare_lon = 0.05 * (max(lons) - min(lons)) + 1e-6
        west, east = min(lons) - spare_lon, max(lons) + spare_lon
        if east - west >= 360.0:
            west, east = -180.0, 180.0
        else:
            west, east = geodesy.wrap_lon(s.lon + west), geodesy.wrap_lon(s.lon + east)
        return west, max(min(lats) - spare_lat, -90.0), east, min(max(lats) + spare_lat, 90.0)

    def _shape_scan_ready(self):
        """None when the scan can play, else the response that says why not."""
        if self.shape.working or self.shape.shape is None:
            return self._shape_not_ready()
        if self.settings["shape_listen"] != "scan":   # one or the other (P6-T37)
            return self.Response().speak(self._shape_no_scan(), ASSERTIVE)
        if self.settings["mute"]:
            return self.Response().speak(say("shape_mode.muted"), ASSERTIVE)
        return None

    def _shape_notes(self, rows: list[S.Row], sweep_s: float, gap_s: float) -> list[dict]:
        """Every note of the rows' sweeps, one row after another, as placed sounds for the players (AD-10)."""
        from mapcore.sound.scene import place

        files = {e: self.earcon_file(e) for e in (S.LAND, S.OUTSIDE, S.EDGE)}
        on = {e: self.earcon_on(e) and not (e == S.EDGE and self.shape.line) for e in files}
        out = []
        for i, row in enumerate(rows):
            for sound, at_s, direction, pitch in S.notes(row, i * (sweep_s + gap_s), sweep_s, self._shape_rows()):
                if not on[sound]:
                    continue
                placed = place(sound, direction % 360.0, 0.0, 0.0, 1.0, self.curve(),
                               self.settings["sound_mode"]).to_dict()
                placed["file"] = files[sound]
                placed["gain"] *= files[sound]["gain"]
                placed["pitch"] = float(placed["pitch"] * pitch)   # how much of the cell is land (P6-T35)
                placed["at_s"] = at_s
                out.append(placed)
        return out

    def _shape_row(self, step: int):
        s = self.shape
        not_ready = self._shape_scan_ready()
        if not_ready is not None:
            return not_ready
        rows = self._shape_rows()
        if s.row is None:   # the first Up or Down plays the top row (P6-T33), as after Ctrl+Home
            s.row = 1
        elif s.row > rows:   # after Ctrl+End, or fewer rows than before: the bottom row
            s.row = rows
        elif not 1 <= s.row + step <= rows:
            s.row = min(s.row, rows)
            return self.Response().speak(say("shape_mode.row_top" if step < 0 else "shape_mode.row_bottom"), ASSERTIVE)
        else:
            s.row = min(s.row + step, rows)
        return self._shape_play([s.row], S.ROW_S, 0.0)

    def _shape_row_edge(self, top: bool):
        """Ctrl+Home and Ctrl+End: to the top or the bottom, without a scan; the next Up or Down plays the top row
        or the bottom row (P6-T34). With driving chosen, to 12 or 6 o'clock on the edge (P6-T38); roaming, to the top
        left or the bottom right (P6-T46)."""
        s = self.shape
        if self._shape_drives():
            return self._shape_drive_jump(top)
        if self._shape_roams():
            return self._shape_roam_corner(top)
        s.row = None if top else self._shape_rows() + 1
        return self.Response().speak(say("shape_mode.row_top" if top else "shape_mode.row_bottom"), ASSERTIVE)

    def _shape_row_again(self, **_a):
        """Space: the current row's scan again; at the top or the bottom, the top row or the bottom row (P6-T34).
        After Ctrl+Space, the paused scan goes on (P6-T35). While a scan plays, it stops it; the drives, tracing and
        the roaming pulse do the same: Space starts, stops and goes on, and only Ctrl+Space pauses (P6-T53)."""
        s = self.shape
        if self._shape_drives():
            return self._shape_drive_key()
        if self._shape_roams():
            return self._shape_roam_again()
        if s.paused is not None and not s.working:
            return self._shape_resume()
        if self._shape_scan_at() is not None:
            s.playing = None
            return self.Response(sweep=[]).speak(say("shape_mode.stopped"), ASSERTIVE)
        not_ready = self._shape_scan_ready()
        if not_ready is not None:
            return not_ready
        rows = self._shape_rows()
        s.row = 1 if s.row is None else min(s.row, rows)
        return self._shape_play([s.row], S.ROW_S, 0.0)

    def _shape_scan_all(self, **_a):
        not_ready = self._shape_scan_ready()
        if not_ready is not None:
            return not_ready
        return self._shape_play(list(range(1, self._shape_rows() + 1)), S.WHOLE_ROW_S, S.WHOLE_GAP_S)

    # Pausing a scan (P6-T35) ------------------------------------------------------------------------------------

    def _shape_play(self, numbers: list[int], sweep_s: float, gap_s: float):
        """Play these rows' sweeps, and keep what is playing and when it started, so Ctrl+Space can pause it."""
        s = self.shape
        sweep_s = S.sweep_s(sweep_s, self._shape_columns())
        frame = s.frame(*self.map_size)
        notes = self._shape_notes([self._shape_scan_row(n, frame) for n in numbers], sweep_s, gap_s)
        s.paused = None
        s.playing = {"notes": notes, "started": self.clock(), "numbers": numbers, "sweep_s": sweep_s,
                     "gap_s": gap_s, "frame": frame, "length": len(numbers) * (sweep_s + gap_s) - gap_s,
                     "offset": 0.0}
        return self.Response(sweep=notes)

    def _shape_scan_at(self) -> float | None:
        """How far into the scan playing it is, in seconds; None when none plays."""
        playing = self.shape.playing
        if playing is None:
            return None
        at = playing["offset"] + self.clock() - playing["started"]
        return at if at < playing["length"] else None

    def _shape_pause(self, **_a):
        """Ctrl+Space: the scan playing stops where it is, kept for Space to go on with, and for Page Down to go into
        the ninth of the view it had reached."""
        s = self.shape
        if self._shape_drives():
            if s.drive is not None and s.drive.running:
                return self._shape_drive_pause()
            return self.Response().speak(say("shape_mode.drive.trace_not_going" if self._shape_traces()
                                             else "shape_mode.drive.not_driving"), ASSERTIVE)
        if self._shape_roam_pulses():
            return self._shape_roam_pause()
        at = self._shape_scan_at()
        if at is not None:
            s.paused, s.playing = dict(s.playing, at=at), None
            return self.Response(sweep=[]).speak(say("shape_mode.paused"), ASSERTIVE)
        return self.Response().speak(say("shape_mode.nothing_playing"), ASSERTIVE)

    def _shape_resume(self):
        """Space after Ctrl+Space: the rest of the scan, from where it stopped."""
        s = self.shape
        held, s.paused = s.paused, None
        at = held["at"] - held["offset"]   # within the notes held, whose 0 was at offset in the whole scan
        notes = [dict(n, at_s=round(n["at_s"] - at, 4)) for n in held["notes"] if n["at_s"] >= at]
        playing = {k: v for k, v in held.items() if k != "at"}
        playing.update(notes=notes, started=self.clock(), offset=held["at"])
        s.playing = playing
        return self.Response(sweep=notes)

    def _shape_paused_ninth(self) -> tuple[int, int] | None:
        """Where the paused scan had reached, as the ninth of the frame it is in: (across, down), from 0."""
        held = self.shape.paused
        if held is None:
            return None
        step = held["sweep_s"] + held["gap_s"]
        k = min(int(held["at"] // step), len(held["numbers"]) - 1)
        within = min(max(held["at"] - k * step, 0.0), held["sweep_s"])
        across = min(within / held["sweep_s"], 0.999)
        return int(3 * across), min(int(3 * (held["numbers"][k] - 0.5) / self._shape_rows()), 2)

    def _shape_row_text(self, row: S.Row, rows: int) -> str:
        def t(key, **values):
            return self._shape_said(key, **values)

        runs = row.runs
        n = len(row.inside)
        if not runs:
            what = t("row_no_land")
        elif runs == [(0, n)]:
            what = t("row_all_land")
        else:
            parts = []
            for i, (first, after) in enumerate(runs):
                start, end = S.share_words(first, after, n)
                parts.append(t("row_land" if i == 0 else "row_and", start=start, end=end))
            what = "".join(parts)
        return t("row_words", number=row.number, rows=rows, what=what)

    def _shape_row_words(self, **_a):
        s = self.shape
        if s.working or s.shape is None:
            return self._shape_not_ready()
        if self._shape_roams():
            return self.Response().speak(self._shape_no_scan(), ASSERTIVE)
        if s.row is None:
            return self.Response().speak(say("shape_mode.no_row", key=self._key_said("shape.row_down")), ASSERTIVE)
        rows = self._shape_rows()
        s.row = min(s.row, rows)
        return self.Response().speak(self._shape_row_text(self._shape_scan_row(s.row), rows), ASSERTIVE)

    # The drive round the edge (P6-T37) ---------------------------------------------------------------------------

    def _shape_drives(self) -> bool:
        """Whether a way round the edge is chosen in the Listen group: driving, following a beacon or tracing it."""
        return self.settings["shape_listen"] in ("drive", "follow", "trace")

    def _shape_follows(self) -> bool:
        """Whether the drive chosen is following a beacon, steered with Left and Right (P6-T40)."""
        return self.settings["shape_listen"] == "follow"

    def _shape_no_scan(self) -> str:
        return say("shape_mode.drive.no_scan",
                   choice=self._shape_said(f"drive.choices.{self.settings['shape_listen']}"))

    def _shape_drive_running(self) -> bool:
        return self.shape is not None and self.shape.drive is not None and self.shape.drive.running

    def shape_drive_due(self) -> float | None:
        """Seconds until the drive's next beat, or None when it is not going, for drive_due."""
        return max(0.0, self.shape.drive.due - self.clock()) if self._shape_drive_running() else None

    def _shape_lap_setting(self) -> str:
        """The setting for how long once round takes: each kind of drive has its own (P6-T43)."""
        return {"follow": "shape_follow_lap_s", "trace": "shape_trace_lap_s"}.get(
            self.settings["shape_listen"], "shape_drive_lap_s")

    def _shape_drive_speed(self, length_m: float) -> float:
        """Metres a second, to go round in the time set."""
        if self._shape_traces():   # a tone goes at one speed over the sound's width and height (P6-T55)
            return CIRCLE / float(self.settings["shape_trace_lap_s"])
        return length_m / float(self.settings[self._shape_lap_setting()])

    def _shape_drive_part(self):
        """The one part shown, or None when more than one is."""
        chosen = self._shape_chosen()
        return chosen[0] if len(chosen) == 1 else None

    def _shape_drive_make(self, part) -> D.Drive:
        """The drive round a part, at a detail to suit the scale, never finer than the outline the measures read."""
        s = self.shape
        pixel = s.across_m(self.map_size[0]) / max(self.map_size[0], 1)
        pixels = D.FOLLOW_DETAIL_PIXELS if self._shape_follows() else D.DETAIL_PIXELS
        tolerance = max(pixels * pixel, READ_SHARE * long_estimate_m(s.bbox))
        return D.make_line(s.shape, tolerance) if s.line else D.make(s.shape, part, tolerance)

    def _shape_drive_key(self):
        """Space with driving chosen: start the drive, stop it, or go on with it after Ctrl+Space (P6-T53)."""
        s = self.shape
        if s.working or s.shape is None:
            return self._shape_not_ready()
        if self._shape_drive_running():
            return self._shape_drive_stop()
        if self.settings["mute"]:
            return self.Response().speak(say("shape_mode.drive.trace_muted" if self._shape_traces()
                                             else "shape_mode.drive.muted"), ASSERTIVE)
        if s.drive is not None and s.drive.beat:   # paused: on from where it stopped, with nothing said over the beacons
            s.drive.running, s.drive.due, s.drive.then = True, self.clock(), None   # the time paused is not travelled
            if s.drive.car is not None:
                s.drive.car.then = s.drive.quiet_from = self.clock()   # the time paused is not driven
            return self.Response()
        lacking = self._shape_drive_lacking()
        if lacking is not None:
            return self.Response().speak(lacking, ASSERTIVE)
        drive = s.drive
        if self._shape_traces():   # heard at once, with nothing said over it (P6-T51)
            drive.running, drive.due, drive.then, drive.voice_free = True, self.clock(), None, 0.0
            return self.Response()
        drive.running, drive.due = True, self.clock() + D.BEAT_S
        follows = self._shape_follows()
        # Only the way it sets off is said (P6-T44), in the spatial voice, so steering at once does not cut it off.
        if follows:
            self._shape_follow_on()
            drive.beat = 1   # under way, so a pause now goes on from here
            heading = drive.car_bearing()
        else:
            heading = drive.heading(2 * self._shape_drive_speed(drive.length_m) * D.BEAT_S)
        drive.to_say = [self._shape_travelling(heading)]
        if not (self.earcon_on("beacon_follow") if follows else self._shape_beacons_on()):
            drive.to_say.append(say("shape_mode.drive.no_beacons"))
        drive.voice_free = 0.0
        r = self.Response()
        self._shape_drive_say(r, self.clock())
        return r

    def _shape_drive_stop(self):
        """Space while it goes: stopped, and back where it started, so Space then starts it afresh (P6-T52)."""
        drive = self.shape.drive
        drive.pause()
        drive.jump(drive.began_m)
        drive.beat = 0
        return self.Response().speak(say("shape_mode.stopped"), ASSERTIVE)

    def _shape_drive_pause(self):
        self.shape.drive.pause()
        return self.Response().speak(say("shape_mode.paused"), ASSERTIVE)

    def _shape_drive_lacking(self) -> str | None:
        """The drive made, at its start, if there is none yet, and None; else what to say, when more than one part is
        shown, or there is no edge to trace in the grid cell in view (P6-T54)."""
        s = self.shape
        if s.drive is None:
            part = self._shape_drive_part()
            if part is None:
                return say("shape_mode.drive.one_part")
            if self._shape_traces() and s.level:
                s.drive = self._shape_trace_make(part)
            else:
                s.drive = self._shape_drive_make(part)
        if s.drive is not None and self._shape_traces():
            self._shape_trace_reckon(s.drive)
        return self._shape_said("drive.trace_none") if s.drive is None else None

    def _shape_drive_jump(self, twelve: bool):
        """Ctrl+Home and Ctrl+End with driving chosen (P6-T38): to 12 or 6 o'clock, the edge due north or due south
        of the part's middle. A drive going on goes on from there; else Space starts it from there."""
        s = self.shape
        if s.working or s.shape is None:
            return self._shape_not_ready()
        lacking = self._shape_drive_lacking()
        if lacking is not None:
            return self.Response().speak(lacking, ASSERTIVE)
        drive = s.drive
        drive.jump(0.0 if twelve else drive.six_m)
        if not drive.running:
            drive.beat = 0   # a new start: Space says where from, how far and how fast
        if drive.view is not None:   # part of the edge has no hours: its start, or half way along it (P6-T54)
            text = self._shape_said("drive.trace_start" if twelve else "drive.trace_half")
        else:
            text = self._shape_said("drive.at_twelve") if twelve else self._shape_said(
                "drive.at_six", percent=round(100.0 * drive.six_m / drive.length_m))
        self._shape_drive_wait(text)
        return self.Response().speak(text, ASSERTIVE)

    def _shape_beacons_on(self) -> list[str]:
        return [b for b in D.BEACONS if self.settings[f"shape_beacon_{b}"]]

    def _shape_drive_step(self, **_a):
        """One move of the drive, when drive_due says: every beacon that is on, from its direction relative to the way
        the drive is heading, and the edge said where it changes between coast and a neighbour's border. Back at the
        start, the fanfare, and the drive is over."""
        if not self._shape_drive_running():
            return self.Response()   # a late beat from the shell's clock
        s = self.shape
        drive = s.drive
        r = self.Response()
        if drive.finished:
            s.drive = None
            r.earcon("shape_finished")
            return r if self._shape_traces() else self._shape_drive_words(r, say(
                "shape_mode.line.drive.end" if s.line and not s.shape.line.ring else "shape_mode.drive.finished"))
        if self._shape_traces():
            return self._shape_trace_step(r)
        if self._shape_follows():
            return self._shape_follow_step(r)
        now = self.clock()
        drive.due = max(drive.due + D.BEAT_S, now + D.BEAT_S / 2)   # late beats are not caught up in a rush
        step = self._shape_drive_speed(drive.length_m) * D.BEAT_S
        # The way over the next two moves, so the beacons swing round a bend and do not shake at every kink.
        heading = drive.heading(2 * step)
        if not self.settings["mute"]:
            r.tones = {"glide_s": D.BEAT_S, "placed": [
                self._shape_beacon(b, heading) for b in self._shape_beacons_on() if self.earcon_on(f"beacon_{b}")]}
        self._shape_edge_look()
        self._shape_clock_look(drive.xy_at(drive.at_m))
        self._shape_drive_say(r, now)
        drive.beat += 1
        drive.at_m = min(drive.at_m + step, drive.length_m)
        return r

    def _shape_edge_look(self, back_m: float = 0.0) -> None:
        """The edge where the drive is, or back_m before it, to be said where it changes: once it is the same for two
        looks, so a river's mouth or a slip in the outlines is passed over."""
        drive = self.shape.drive
        if self.shape.line:   # what its main route passes (P6-T97)
            self._shape_along_look(back_m)
            return
        edge = D.edge_at(self.shape.shape, drive, back_m)
        if edge is not None and edge == drive.edge_next and edge != drive.edge:
            drive.edge = edge
            if self._shape_traces():
                drive.to_say.append(self._shape_trace_edge_words(edge))
            else:
                drive.to_say.append(say("shape_mode.drive.border", name=words.name_after_of(edge)) if edge
                                    else say("shape_mode.drive.coast"))
        drive.edge_next = edge

    def _shape_clock_look(self, xy) -> None:
        """A line of the clock crossed on the way to xy, to be said: "1 o'clock." (P6-T41)."""
        hour = self.shape.drive.hour_crossed(xy)
        if hour is not None:
            self.shape.drive.to_say.append(say("shape_mode.drive.hour", hour=hour))

    def _shape_drive_say(self, r, now: float) -> None:
        """The next sentence that waits to be said, once the one before it has been heard."""
        drive = self.shape.drive
        if not drive.to_say or now < drive.voice_free:
            return
        text = drive.to_say.pop(0)
        self._shape_drive_wait(text, self.settings["voice_rate"] / 100.0)
        self._shape_drive_words(r, text)

    def _shape_drive_wait(self, text: str, speed: float = 1.0) -> None:
        """Nothing more is said on the drive until text has been heard, here or from the screen reader."""
        self.shape.drive.voice_free = self.clock() + (D.WORDS_START_S + D.WORDS_LETTER_S * len(text)) / max(0.5, speed)

    def _shape_drive_words(self, r, text: str):
        """Said in the spatial voice, from the left, as a screen reader stops speaking at every key pressed, and steering
        is all keys (P6-T41). It waits its turn behind what that voice is saying, with a pause between (P6-T44). Said
        by the screen reader when that voice cannot be had, or sound is muted."""
        if self.settings["mute"] or self._voice_lacking:
            return r.speak(text, POLITE)
        r.voice = dict(self._spatial_voice(text, D.VOICE_DEG % 360.0, 0.0, 0.0), queue_s=D.SENTENCE_PAUSE_S)
        return self._label_out(r, text)

    def _shape_travelling(self, bearing: float) -> str:
        """ "Travelling 170 degrees.", in the units chosen in the Listen group (P6-T44)."""
        return say("shape_mode.drive.travelling", direction=words.bearing_text(bearing, self.settings["shape_bearing"]))

    # Following a beacon (P6-T40)

    def _shape_follow_on(self) -> None:
        drive = self.shape.drive
        drive.follow(self._shape_drive_speed(drive.length_m), self.clock(), float(self.settings["shape_follow_gap_s"]))

    def _shape_follow_step(self, r):
        """One beat of following a beacon: the beacon and the car brought up to now, and the beacon heard from where
        it is off the car's nose."""
        drive = self.shape.drive
        now = self.clock()
        drive.due = max(drive.due + D.FOLLOW_BEAT_S, now + D.FOLLOW_BEAT_S / 2)
        self._shape_follow_move(r)
        if drive.beat % 4 == 0:   # not at every quick beat; where the car is, not the beacon ahead of it
            self._shape_edge_look(drive.car.lead_m)
        self._shape_clock_look((drive.car.x, drive.car.y))
        if now >= drive.voice_free and not drive.to_say:   # only if said at once, as the car may be steered meanwhile
            bearing = drive.travelling(now)
            if bearing is not None:
                drive.to_say.append(self._shape_travelling(bearing))
        self._shape_drive_say(r, now)
        drive.beat += 1
        return r

    def _shape_follow_move(self, r) -> None:
        drive = self.shape.drive
        self._shape_follow_on()
        if self.settings["mute"]:
            return
        placed = []
        if self.earcon_on("beacon_follow"):
            from mapcore.sound.scene import place_tone

            tone = place_tone("beacon_follow", drive.off_the_nose(), 0.0, self.settings["sound_mode"]).to_dict()
            tone["file"] = self.earcon_file("beacon_follow")
            tone["gain"] *= tone["file"]["gain"] * drive.loudness()
            placed.append(tone)
        r.tones = {"glide_s": D.FOLLOW_BEAT_S, "placed": placed}

    def _shape_steer(self, way: int):
        """Left or Right pressed, -1 or 1, or let go, 0: the car is driven up to now as it was steered, then steered
        so, so how long the key is held counts to the moment and not to the beat."""
        r = self.Response()
        if not self._shape_drive_running() or not self._shape_follows():
            if not way:
                return r
            if self._shape_follows():
                return r.speak(say("shape_mode.drive.follow_start", key=self._key_said("shape.row_again")), ASSERTIVE)
            return r.speak(say("shape_mode.drive.no_steer"), ASSERTIVE)
        drive = self.shape.drive
        self._shape_follow_move(r)
        drive.beat = max(drive.beat, 1)   # under way, so a pause now goes on from here
        drive.steer = way
        return r

    def _shape_beacon(self, name: str, heading: float) -> dict:
        """A beacon as a tone, a continuous placed sound: each has a sound of its own, the earcon beacon_north and so on, with its
        volume and file in the Earcons tab (P6-T38)."""
        from mapcore.sound.scene import place_tone

        sound = f"beacon_{name}"
        placed = place_tone(sound, D.BEACONS[name], heading, self.settings["sound_mode"]).to_dict()
        placed["file"] = self.earcon_file(sound)
        placed["gain"] *= placed["file"]["gain"]
        return placed

    def _shape_tones(self, r) -> None:
        """After every command: the beacons stop when the drive has stopped or all sound is muted (P6-T39)."""
        self._shape_trace_check()
        if r.tones is None and self._toning and (self.settings["mute"] or not self._shape_drive_running()):
            r.tones = {"glide_s": D.STOP_S, "placed": []}
        if r.tones is not None:
            self._toning = bool(r.tones["placed"])

    def _shape_listen(self, value: str):
        """Enter on an item of the Listen group: the raster scan or driving chosen, a beacon switched, the time to go
        round."""
        s = self.shape
        if value in LISTEN:
            # redraw, for the roaming cursor shown or gone
            r = self.Response(settings_changed=True, panel_stale=True, redraw=True, sweep=[])
            if value != self.settings["shape_listen"]:
                self.settings.set("shape_listen", value)
                s.drive = s.playing = s.paused = s.roam = None
                s.pulsing = False
            key = self._key_said("shape.scan_all" if value == "scan" else "shape.row_again")
            return r.speak(self._shape_said(f"drive.chose_{value}", key=key, pause=self._key_said("shape.pause"),
                               left=self._key_said("shape.steer_left"),
                               right=self._key_said("shape.steer_right")), ASSERTIVE)
        if value in D.BEACONS:
            setting = f"shape_beacon_{value}"
            self.settings.set(setting, not self.settings[setting])
            return self.Response(settings_changed=True, panel_stale=True).speak(self._shape_beacon_words(value) + ".",
                                                                                ASSERTIVE)
        if value in LISTEN_SET[self.settings["shape_listen"]]:
            from mapcore import settings as settings_mod

            setting = self._shape_drive_setting(value)
            field = settings_mod.fields()[setting]
            return self.Response(dialog={
                "kind": "fields", "title": self._shape_said(f"drive.{self._shape_drive_words_of(value)}_title"), "submit": "shape.drive_set_apply",
                "ok": say("ui.ok"), "cancel": say("ui.cancel"),
                "fields": [dict(field, value=self.settings[setting])]})
        return self.Response()

    def _shape_drive_setting(self, item: str) -> str:
        """The setting an item of the Listen group opens."""
        return {"time": self._shape_lap_setting(), "gap": "shape_follow_gap_s", "speed": "shape_roam_speed", **LISTEN_CELLS, **LISTEN_CHOICES}[item]

    def _shape_drive_words_of(self, item: str) -> str:
        """The templates' name for an item: the time is a speed when tracing (P6-T55)."""
        return "trace_time" if item == "time" and self._shape_traces() else item

    def _shape_drive_set_apply(self, values: dict | None = None, **_a):
        """OK in the box of something set in the Listen group. A drive or a pulse going on takes it at its next beat."""
        from mapcore import settings as settings_mod

        said = []
        for item in ("time", "gap", "speed", *LISTEN_CELLS, *LISTEN_CHOICES):
            setting = self._shape_drive_setting(item)
            if setting not in (values or {}):
                continue
            field, value = settings_mod.fields()[setting], values[setting]
            try:
                chosen = settings_mod.checked(setting, value)
            except (ValueError, TypeError):
                return self.Response(error=say("shape_mode.drive.cells_range" if item in LISTEN_CELLS else
                                               "shape_mode.drive.speed_range" if item == "speed" else
                                               "shape_mode.drive.time_range", least=field["min"], most=field["max"]))
            self.settings.set(setting, chosen)
            said.append(self._shape_drive_item(item) + ".")
            if item in LISTEN_CELLS and self.shape is not None:   # the scan starts again on the new cells
                self.shape.row = self.shape.playing = self.shape.paused = None
        if self.shape is not None and self.settings["shape_roam_sound"] != "pulse":
            self.shape.pulsing = False
        return self.Response(settings_changed=True, panel_stale=True, redraw=True).speak(" ".join(said), ASSERTIVE)

    def _shape_beacon_words(self, name: str) -> str:
        t = templates()["shape_mode"]
        return t["drive"]["beacons"][name].format(state=t["on"] if self.settings[f"shape_beacon_{name}"] else t["off"])

    def _shape_drive_item(self, item: str) -> str:
        """ "Time to go round: 150 seconds", "Beacon ahead by: 3.5 seconds", "Directions in: degrees" or "Sound: ..."."""
        value = self.settings[self._shape_drive_setting(item)]
        if item in LISTEN_CHOICES:
            from mapcore import settings as settings_mod

            return say(f"shape_mode.drive.{item}_item",
                       units=dict(map(tuple, settings_mod.fields()[LISTEN_CHOICES[item]]["choices"]))[value])
        return self._shape_said(f"drive.{self._shape_drive_words_of(item)}_item", seconds=value)

    def _shape_listen_items(self) -> list[dict]:
        """The Listen group: the ways to hear the shape, in the order of LISTEN, the one chosen said first as Active and
        bold; with driving chosen, its beacons; then what can be set for the one chosen."""
        labels = []
        for value in LISTEN:
            chosen = self.settings["shape_listen"] == value
            label = self._shape_said(f"drive.choices.{value}")
            labels.append((value, say("panel.active", what=label) if chosen else label, chosen))
        listen = self.settings["shape_listen"]
        if listen == "drive":
            labels += [(b, self._shape_beacon_words(b), False) for b in D.BEACONS]
        labels += [(i, self._shape_drive_item(i), False) for i in LISTEN_SET[listen]
                   if not (i == "heard" and self.shape.line)]   # a line is on or off, with no land to weigh (P6-T96)
        return [{"id": f"shape:listen:{value}", "label": label, "level": 1, "name": label, "distance_m": 0.0,
                 "bearing_deg": 0.0, **({"bold": True} if chosen else {})} for value, label, chosen in labels]

    # The Information panel --------------------------------------------------------------------------------------

    def _shape_groups(self) -> list[dict]:
        """The Information panel in shape mode: what is shown, as a tree of the parts, first (P6-T67); how to listen to
        the shape, the raster scan or driving (P6-T37); the measures; and the view.
        The Parts group went, as the Show group's tree holds every part (P6-T35)."""
        s = self.shape
        t = templates()["shape_mode"]
        name = s.area.name
        # Each measure closed, opening to its numbers, one a line (P6-T68).
        measures = [{"id": f"shape:measure:{d['key']}", "label": t["measure_item"].format(**d), "level": 1,
                     "name": d["title"], "distance_m": 0.0, "bearing_deg": 0.0, "expandable": True,
                     "children": [{"id": f"shape:measure:{d['key']}:{i}", "label": line, "level": 2, "name": line,
                                   "distance_m": 0.0, "bearing_deg": 0.0} for i, line in enumerate(d["numbers"])]}
                    for d in s.described]
        along = self._shape_along_item()
        if along is not None:
            measures.append(along)
        empty = t["empty_working"] if s.working else say("shape_mode.none")
        # What is shown can be in a closed group of islands, so the heading names it (P6-T83).
        show = t["groups"]["choice"].format(what=name if s.choice == "whole" else self._shape_choice_words())
        groups = [{"id": "shape_choice", "label": show,
                   "items": self._shape_show_tree(), "empty": None, "filled": True},
                  {"id": "shape_listen", "label": t["groups"]["listen"], "items": self._shape_listen_items(),
                   "empty": None, "filled": True},
                  {"id": "shape_measures", "label": self._count_label(t["groups"]["measures"].format(name=name),
                                                                       measures),
                   "items": measures, "empty": empty, "filled": True}]
        def view_item(key, label, level=1, **more):
            return {"id": f"shape:view:{key}", "label": label, "level": level, "name": label, "distance_m": 0.0,
                    "bearing_deg": 0.0, **more}

        # The colours are under a heading of their own, closed at first (P6-T76).
        view = [view_item("turn", t["view_items"]["turn"].format(state=t["on"] if self.settings["shape_turned"]
                                                                 else t["off"])),
                view_item(EDGE, self._shape_view_words(EDGE)),
                view_item("colours", t["view_items"]["colours"], expandable=True,
                          children=[view_item(f, self._shape_view_words(f), 2) for f in COLOUR_FIELDS])]
        groups.append({"id": "shape_view", "label": t["groups"]["view"], "items": view, "empty": None,
                       "filled": True})
        return groups

    def _shape_show_tree(self) -> list[dict]:
        """The Show group (P6-T33, P6-T35): the area, closed at first, opening to its groups of islands and its parts
        not in a group, largest first; each group opens to the groups and parts in it. Each level lists its largest
        PANEL_FIRST, then Run report for every one of them. What is shown is "Active, Great Britain", and bold.
        Enter shows any of them alone."""
        s = self.shape
        t = templates()["shape_mode"]
        # Made again only when what is shown, or the parts, change: the United Kingdom's 20,000 parts (P6-T35).
        key = (id(s.shape), len(s.shape.groups) if s.shape is not None else 0, s.choice, s.part, s.area.name)
        if s.tree is not None and s.tree[0] == key:
            return s.tree[1]

        def item(id_, label, chosen, level, children=None):
            label = say("panel.active", what=label) if chosen else words.sentence_start(label)
            out = {"id": id_, "label": label, "level": level, "name": label, "distance_m": 0.0, "bearing_deg": 0.0}
            if chosen:
                out["bold"] = True
            if children:
                out["children"] = children
                out["expandable"] = True
            return out

        parts = s.shape.parts if s.shape is not None else []
        groups = s.shape.groups if s.shape is not None else []
        in_group = {}
        for g in groups:   # each part goes in the smallest group it is in
            for n in g.parts:
                if n not in in_group or len(g.parts) < len(groups[in_group[n] - 1].parts):
                    in_group[n] = g.number

        def entries(parent, level, title):
            # (size, item id, name, words after the name, lat, lon, chosen, group number or None)
            rows = []
            for g in groups:
                if g.parent == parent:
                    first = self._shape_part(g.parts[0]) if g.parts else None
                    rows.append((g.area_km2, f"shape:group:{g.number}", g.name, t["group_extra"].format(
                        count=f"{len(g.parts):,}", share=self._shape_share_km2(g.area_km2)),
                        first.lat if first else 0.0, first.lon if first else 0.0,
                        s.choice == "group" and s.part == g.number, g.number))
            for p in parts:
                if in_group.get(p.number) == parent:
                    rows.append((p.area_km2, f"shape:tree:{p.number}", self._shape_part_words(p),
                                 self._shape_share_words(p), p.lat, p.lon,
                                 s.choice == "part" and s.part == p.number, None))
            rows.sort(key=lambda r: -r[0])
            out = []
            for size, id_, name, extra, _lat, _lon, chosen, number in rows[:PANEL_FIRST]:
                kids = entries(number, level + 1, name) if number is not None else None
                out.append(item(id_, t["part_item"].format(name=name, share=extra), chosen, level, kids))
            if len(rows) > PANEL_FIRST:
                out.append(self._reports.line(
                    "shape_choice", f"shape:{parent or 0}", [r[1] for r in rows], "report.title_shape", level,
                    points=([r[4] for r in rows], [r[5] for r in rows], [r[2] for r in rows], [r[3] for r in rows]),
                    name=title))
            return out

        children = entries(None, 2, s.area.name) if len(parts) > 1 else []
        tree = [item("shape:choice:whole", s.area.name, s.choice == "whole", 1, children)]
        s.tree = (key, tree)
        return tree

    def _shape_panel_go(self, item: str):
        """Enter on an item of shape mode's panel: the area, a group or a part is shown alone; a measure's number is
        said."""
        kind, _sep, value = item[len("shape:"):].partition(":")
        if kind == "choice" and value == "whole":
            return self._shape_choose("whole")
        if kind in ("part", "tree") and value.isdigit():
            return self._shape_choose("part", int(value))
        if kind == "group" and value.isdigit():
            return self._shape_choose("group", int(value))
        if kind == "measure":   # one of its numbers (P6-T68)
            line = next((i["label"] for g in self._shape_groups() for m in g["items"]
                         for i in m.get("children", ()) if i["id"] == item), "")
            return self.Response().speak(line, ASSERTIVE) if line else self.Response()
        if kind == "listen":
            return self._shape_listen(value)
        if kind == "view":
            if value == "turn":
                return self._shape_turn()
            if value == EDGE or value in COLOUR_FIELDS:
                return self._shape_view_box_open(value)
        return self.Response()

    def _shape_go_to_group(self, group: str):
        """To one of shape mode's groups, by its own name (P6-T66), or by Shift and a number, whose command names the
        main map's group of that number: the shape groups in order, the first four numbers."""
        ids, usual = list(SHAPE_GROUPS), registry.panel_groups()
        index = ids.index(group) if group in ids else usual.index(group) if group in usual else 0
        gid = ids[min(index, len(ids) - 1)]
        self.panel_at_group = gid
        return self.Response(focus={"region": "panel", "group": gid, "heading": True}, panel_stale=True)

    # The drawing ----------------------------------------------------------------------------------------------

    def _shape_theme(self) -> dict:
        """The colours shape mode draws with: the area in one colour, the foreground, on a plain background, its edge in a colour and a thickness of its own (P6-T76). All are settings (P6-T28), the
        foreground and the edge yellow and the background black at first."""
        from mapcore.render import themes

        t = dict(themes.theme("high_contrast_dark"))
        fg, bg = self._shape_colour_pair(self.settings)
        times = int(self.settings[EDGE])
        if times:
            t["current_outline"] = themes.dimmed(themes.palette()[self.settings["shape_edge_colour"]],
                                                 self.settings["shape_edge_brightness"])
            t["current_width"] = times * t.get("current_width", 3)
        else:   # no edge: a hair line in the foreground's colour, so a speck of an island still shows
            t["current_outline"], t["current_width"] = fg, 1
        t["highlight_outline"], t["highlight_fill"] = bg, fg
        t["land"] = [fg] * len(t["land"])
        t["plain_land"] = fg
        t["physical"] = {k: fg for k in (t.get("physical") or {})}
        t["ocean"] = t["background"] = t["light_water"] = bg
        t["border"] = fg
        t["current_tint_alpha"] = 0.0
        # A line has no inside: it is drawn in the foreground's colour, its thickness the edge's (P6-T96).
        t["line"], t["line_width"] = fg, max(LINE_WIDTH, t["current_width"])
        return t
