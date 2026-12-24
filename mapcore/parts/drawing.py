"""The map's drawing, made in steps, and its theme (VIS-1, VIS-2, AD-6).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from mapcore import memory, network_mode
from mapcore.describe import say
from mapcore.parts.base import POLITE, Response

DRAW_LIMIT = 15000   # features a drawing holds at most; the smallest are left out (P3-T24a, DP202)


# The types of water feature that the outline setting leaves out (P2-T17v, VIS-1). The oceans
# are the top of the water hierarchy (the VLIZ ocean regions, P3-T1b); seas, bays and straits
# are below them. A record's type is set by the pack build.
OCEAN_TYPES = frozenset({"ocean"})
# Natural Earth's classes of named water (mapdata/stages/seas.py).
SEA_TYPES = OCEAN_TYPES | {"sea", "gulf", "bay", "strait", "sound", "channel", "fjord", "lagoon", "inlet",
                           "territorial waters"}   # the territorial waters layer's type (P4-T12a)


def outlined(record: dict, setting: str) -> bool:
    """Whether the current area is outlined on the map, as the setting "Outline the current
    area" chooses: always, not_oceans, not_water (never for oceans and seas) or never."""
    kind = record.get("type")
    if setting == "never":
        return False
    if setting == "not_oceans":
        return kind not in OCEAN_TYPES
    if setting == "not_water":
        return kind not in SEA_TYPES
    return True


class DrawingSteps:
    """Part of MapSession, which takes these methods in (P6-T64)."""

    def _draw_due(self, now: float) -> bool:
        """While a key is held the map is drawn at most held_draw_rate times a second (DP140)."""
        if now - self._drawn_at >= 1.0 / max(1, self.settings["held_draw_rate"]) - 0.001:
            self._drawn_at = now
            return True
        return False

    def scene(self, width: int, height: int) -> dict:
        """The map's frame, made at once (see start_drawing)."""
        return self.start_drawing(width, height).finish()

    def start_drawing(self, width: int, height: int):
        """A drawing of the map as it is now, made in steps by the shell (P3-T24a, DP202): the desktop's
        drawing thread, or the web worker between keys. See mapcore/render/drawing.py."""
        from mapcore.render.drawing import Drawing

        return Drawing(self._drawing_steps(width, height), width, height)

    def still_drawing(self) -> Response:
        """A drawing has taken more than 2 seconds: said once, politely, so a slow map never seems a crash
        (P3-T24a, DP202)."""
        return Response().speak(say("map.still_drawing"), POLITE)

    def _limit(self, world, width: int, height: int, layers) -> tuple[dict | None, bool]:
        """The drawing's limit (P3-T24a, DP202): when more than DRAW_LIMIT features of the layers shown reach
        into the view, the largest are drawn and the rest left out, by their boxes in the feature table,
        before any pack tile is read. ({pack: feature numbers to draw} or None for all, whether any were
        left out.) An area's size is its width; a line's is its box's; a place has none, so places go first."""
        from mapcore.render import globe, scene as scene_mod

        view = scene_mod.view_for(world, width, height)
        r = globe._radius(view, width, height)
        rho = math.asin(min(1.0, math.hypot(width / 2, height / 2) / r))
        limit, trimmed = {}, False
        drawn = self.visible.drawn(world.lat, world.lon, world.zoom_m, rho * 1.15)   # P4-T3a
        for p in drawn:
            rows = self.visible._candidates(p, world.zoom_m, world.lat, math.degrees(rho) * 1.15, world.lon, rho * 1.15)
            rows = self.visible.unhidden(p, rows, drawn)
            numbers, boxes, widths, layer_of = self.visible._table(p)
            if layers is not None:
                ids, code = self.visible._layer_codes(p)
                shown = np.fromiter((i in layers for i in ids), bool, len(ids))
                rows = rows[shown[code[rows]]]
            if len(rows) <= DRAW_LIMIT:
                continue
            b = boxes[rows]
            span = np.abs(b[:, 2] - b[:, 0])
            span = np.where(span > 180.0, 360.0 - span, span) * np.cos(np.radians((b[:, 1] + b[:, 3]) / 2))
            size_km = np.maximum(span, b[:, 3] - b[:, 1]) * 111.0
            size_km = np.where(np.isfinite(widths[rows]), widths[rows], size_km)
            largest = np.argsort(-size_km, kind="stable")[:DRAW_LIMIT]
            limit[p] = set(numbers[rows[largest]].tolist())
            trimmed = True
        return (limit or None), trimmed

    def _drawing_steps(self, width: int, height: int):
        from mapcore.render import scene as scene_mod

        self.map_size = (width, height)
        if self._scene is None:
            self._scene = scene_mod.SceneBuilder(self.store)
        # The current feature is outlined: the smallest area here, or the one hierarchy mode moved you to.
        # A bookmark that is current is a point, with no outline (P4-T8d).
        feature = self.current_feature if self.current_bookmark is None else None
        current = feature.id if feature is not None and outlined(feature.record, self.settings["outline_current"]) \
            else None
        # A copy of the place: on the desktop the map is drawn in a thread of its
        # own while the held key steps on (P2-T14).
        v = self.settings
        if self.shape is not None:   # shape mode: the area alone, from its own camera (P6-T26)
            frame = yield from self._shape_drawing_steps(width, height)
            return frame
        world = copy.copy(self.world)
        layers = self.visible.shown_layers(world.zoom_m)
        yield
        blank = v["map_curtain"]   # the map curtain is closed (P4-T17ax, P5-T13aj): a plain background, no drawing work
        limit, trimmed = (None, False) if blank else self._limit(world, width, height, layers)
        frame = yield from self._scene.steps(world, width, height, current=current, highlight=self.selected,
                                  centre_cross=v["centre_cross"],
                                  layers=layers, limit=limit,
                                  min_widths=self.visible.min_widths(world.zoom_m),
                                  interval=self._interval(), theme=self.theme(),
                                  # Names are left out while a key is held, and drawn on the release.
                                  names=v["map_names"] and self.holding is None,
                                  label_scale=v["label_size"] / 100.0, heading_up=v["heading_up"],
                                  special_layers=frozenset(layer.id for layer in self.layers.layers()
                                                           if layer.line_style == "special"),
                                  fills=self._fills(), paint=self._paint(layers),
                                  bookmarks=() if blank else self._bookmarks_drawn(world.zoom_m),
                                  blank=blank, network=self._network_marks())
        # Bookmarks join the drawing's limit (P4-T17ba5, DP236): those left out make it trimmed too.
        marks_trimmed = bool(frame.get("bookmarks_trimmed", False))
        frame["trimmed"] = trimmed or marks_trimmed
        self.drawing_trimmed = trimmed   # the status line says so (P3-T24a)
        self.bookmarks_trimmed = marks_trimmed
        memory.settle()   # what the drawing read is kept out of full garbage collections (P3-T24a)
        self.last_frame = {k: frame[k] for k in ("project_ms", "choose_ms", "projecting_ms", "points")}
        return frame

    def _shape_drawing_steps(self, width: int, height: int):
        """Shape mode's drawing (P6-T26, TCH-5, AD-6): only its area, from the view's camera, filled and outlined in
        shape mode's colours, with nothing else: no names, bookmarks, cross or network marks."""
        s = self.shape
        frame = yield from self._scene.steps(s.camera(), width, height, current=s.area.id, highlight=None,
                                             centre_cross=False, layers=None, limit=None, min_widths=None,
                                             interval=self._interval(), theme=self._shape_theme(),
                                             isolate=s.area.id, names=False, heading_up=True,
                                             fills=self._fills(), paint=None, bookmarks=(), blank=False,
                                             network=self._shape_slice_marks(), only=self._shape_keep(width))
        frame["trimmed"] = False
        self.drawing_trimmed = self.bookmarks_trimmed = False
        self.last_frame = {k: frame[k] for k in ("project_ms", "choose_ms", "projecting_ms", "points")}
        return frame

    def _network_marks(self) -> dict | None:
        """What the map shows of network mode for a sighted helper (P5-T2p, VIS-1): {"junction": (lat, lon) or
        None, "link": the shape of the chosen link as (lat, lon) points, or None}. At a junction, the junction and
        the link Up would travel along; part way along a link, the link itself. None outside network mode."""
        state = self.world.network
        if state is None:
            return None
        nets = self.store.network
        if state.at_junction:
            junction = nets.junction(state.junction)
            if junction is None:
                return None
            end = network_mode.end_of_way(junction, state.chosen)
            link = end.link if end is not None else None
            at = (junction.lat, junction.lon)
        else:
            link, at = nets.link(state.link), None
        shape = None if link is None else np.column_stack([link.shape[:, 1], link.shape[:, 0]])
        return {"junction": at, "link": shape}

    def _fills(self) -> dict:
        """How each layer is painted, as the layers have it."""
        return {layer.id: layer.fill for layer in self.layers.layers()}

    def focus_rect(self, width: int, height: int) -> dict:
        """Where a magnifier should look on a map of this size: a small square round the
        centre, where the location always is (ACC-8, DP146)."""
        from mapcore.render import scene as scene_mod

        return scene_mod.focus_rect(width, height)

    def scene_background(self) -> str:
        """The colour behind the map, for a shell to show before the first drawing is ready."""
        return self.theme()["background"]

    def theme(self) -> dict:
        """The theme the map is drawn with: the chosen theme with the map display setting on top
        (VIS-2, DP108)."""
        return self._theme_and_refused()[0]

    def _theme_and_refused(self) -> tuple[dict, list[str]]:
        from mapcore.render import themes

        v = self.settings
        key = tuple(v[k] for k in ("theme", "map_fill", "map_borders", "fill_colour", "border_colour", "outline_colour"))
        if self._theme_cache is None or self._theme_cache[0] != key:
            self._theme_cache = (key, themes.effective(*key))
        return self._theme_cache[1]

    # The mouse (NAV-9, NAV-13, VIS-4) ----------------------------------------

    def _view_scale(self, width: float, height: float):
        from mapcore.render import scene as scene_mod

        return scene_mod.view_for(self.world, width, height, self.settings["heading_up"])
