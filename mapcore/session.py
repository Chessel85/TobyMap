"""The map session: the one object both shells talk to (AD-2, architecture 5.3).

A shell sends a command name and its arguments to run(), or a key to press(),
and gets a Response back: what to announce, which earcons to play, and whether
the map, the Information panel or Details need refreshing, where focus should
go, a dialog to open, or an action such as exit. The shells then ask for
scene(), panel() and details() as needed.

Phase 1 (P1-T7, P1-T8): the location is a WorldState stepped north-fixed over
the packs through the Store. Every word comes from the templates (3.4).
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from mapcore import load_yaml

import mapcore
from mapcore import bookmarks as bookmarks_mod
from mapcore.bookmark_dialogs import BookmarkDialogs
from mapcore.pack_manager import PackManager
from mapcore.report import PANEL_FIRST, ReportDialog, is_report_line
from mapcore import memory
from mapcore import views as views_mod
from mapcore import names as names_mod
from mapcore import settings as settings_mod
from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.describe import describer, say, templates, words
from mapcore.describe.describer import HERE_M, ON_LINE_M
from mapcore.geo import formats, geodesy, parse
from mapcore import panel as panel_table
from mapcore.layers import LayerCatalogue
from mapcore.layers.catalogue import own_layers
from mapcore.layers.visible import VisibleRule
from mapcore.store.store import NEAR_COARSE_M
from mapcore.world import WorldState
from mapcore.sound.stretch import split_rate
from mapcore.world.network import NetworkState, Way
from mapcore.world.state import nearest_index
from mapcore import network_mode
from mapcore import network_along
from mapcore.parts.base import (
    ASSERTIVE, BRAILLE, PLACE_LIMIT, POLITE, Response, SEARCH_LIMIT, SPEECH, TRAVELLED_BY_FEATURE, TURN_FRAME_S,
    _touches, _unparished, box_centre, centre_of,
)
from mapcore.parts.panel import PanelCommands
from mapcore.parts.panel_bordering import BorderingGroup, ISLAND_LEAST_KM, SAME_END_M, _related, stored_line
from mapcore.parts.panel_contains import CONTAINS_KIND, ContainsGroup, OUTSIDE_ZOOM_M
from mapcore.parts.panel_overlapping import HALF_WORLD_M, OverlappingGroup
from mapcore.parts.details import DetailsText
from mapcore.parts.search import SEARCH_DELAY_MS, SEARCH_KEPT_FOR, SEARCH_MEASURE_M, SEARCH_REPORT_LIMIT, SearchCommands
from mapcore.parts.browse import BrowseCommands, QUERY_RELATIONS, QUERY_SEARCH
from mapcore.parts.network import NetworkCommands, TRAIL_LIMIT
from mapcore.parts.network_edges import BorderAndCoast, COAST_MOUTH_M
from mapcore.parts.network_words import NetworkWords
from mapcore.shape.commands import SHAPE_INSTEAD, SHAPE_TALKS_ON, ShapeCommands

CROSSED_STEP_S = 0.02   # the web's search along a path runs this long, then looks for a key (P4-T17bf), as a drawing does

DEFAULTS_FILE = Path(__file__).resolve().parent / "defaults.yaml"


def _region_of(name: str) -> str | None:
    """A command's region in the command list, or None for a name that is not in it."""
    try:
        return registry.by_name(name).region
    except KeyError:
        return None
PHYSICAL_LAYERS = ("islands", "island-groups", "mountain-ranges", "physical-regions")   # said by size together (P5-T8d, DP250)
POSITION_CENTRE_SHARE = 0.02   # P says "At the centre" within this share of the area's width or height (P6-T10)
POSITION_CENTRE_MAX_M = 500.0  # and never further than this from it
DRAW_LIMIT = 15000   # features a drawing holds at most; the smallest are left out (P3-T24a, DP202)
SCAN_LIMIT = 12    # items look around plays (P3-T11a, SON-4)
ON_AGAIN_M = 50.0   # a line the search near finds this much beyond On's reach is measured again (P6-T21)
AT_ON_NEAR_LIMIT = 100   # the visible points and lines, nearest first, At, On and Near choose from (P6-T21)
SCAN_GAP_S = 0.3   # the pause after one item's label before the next item's sound
REGIONS = ("map", "panel", "details", "menu", "shape", "shape_roam")
# Holding an arrow key (DP129, DP140). The shells step on a timer of their own, at
# the times the core gives, so the clicks never wait for the map to be drawn.
PANEL_SETTLE_S = 0.5    # the panel and Details wait this long after the last move (P4-T16b)
HOLD_SILENCE_S = 1.5     # no key repeat from the system for this long: the key was let go unseen
HOLD_LOOKAHEAD_S = 2.0   # how far ahead the core says whether held steps will move (the web's clicks)
# Driving (P5-T6a, NAV-14, UX 5.6): the speeds Ctrl+Page Up and Ctrl+Page Down go through, in steps a second. The
# setting can hold any speed from the slowest to the fastest, in halves; the keys go to the next one in this list.
DRIVE_SPEEDS = (0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 15, 20)
# The movement keys: while driving, any of these only stops the drive, and does nothing else (NAV-14). Ctrl+Up is not
# one: pressed while driving it changes nothing and says nothing, so pressing it again never stops and starts the
# drive and breaks the rhythm of the clicks (P5-T13y).
DRIVE_STOPS = frozenset({"move.north", "move.south", "move.west", "move.east", "turn.left", "turn.right",
                         "turn.fine_left", "turn.fine_right", "network.scratch_north", "network.scratch_south"})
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


@dataclass(frozen=True)
class _Said:
    """Something said among the areas that is not an area itself, such as a territory's sovereign state after it
    (P3-T24d): its id, its name and the layer it is said with."""
    id: str
    name: str
    layer: str
    record: dict = field(default_factory=dict)


MAIN_LAND_FIT = 0.9   # how much of the way to its main land's far edge the view must reach (DP335)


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


class MapSession(PanelCommands, BorderingGroup, ContainsGroup, OverlappingGroup, DetailsText, SearchCommands,
                 BrowseCommands, NetworkCommands, BorderAndCoast, NetworkWords, ShapeCommands):
    Response = Response   # for the shape mode commands (mapcore.shape.commands)

    def __init__(self, platform: str = "desktop", packs=None, store=None, settings: dict | None = None,
                 saved_state: dict | None = None, clock=time.perf_counter, start_at: str | None = None,
                 system: str = "windows", bookmarks: str | None = None):
        """bookmarks is the bookmarks file's text as the shell read it, or None when there is none (P4-T8a)."""
        from mapcore.store import Store

        self.platform = platform
        self.system = system if system in keymaps.SYSTEMS else "windows"   # "windows" or "mac", from the shell
        self.defaults = load_yaml(DEFAULTS_FILE.read_text(encoding="utf-8"))
        # A pack that fails its checks is said at start and left out; the rest carry on (NFR-4, P4-T7a).
        self.packs_failed: list = []
        if store is None:
            from mapcore.packs.pack import open_packs

            opened, self.packs_failed = open_packs(list(packs or []))
            cache_mb = (self.defaults.get("tile_cache_mb") or {}).get(platform)
            store = Store(opened, cache_bytes=int(cache_mb * 1024 * 1024) if cache_mb else None)
        self.store = store
        self.settings = settings_mod.Settings.from_dict(settings)
        self._choose_first_keymap()
        self.store.set_names(self.settings["names"])   # English or local names (P3-T12a)
        # The layers, with the user's changes from the settings in use (SCP-6, SCP-7).
        # The layers as the map view in use has them, with the user's changes on top (P3-T23, DP198).
        # The world pack's layers first, so the list keeps its order with a regional pack open (P4-T3a).
        self.layers = LayerCatalogue(self.store.packs[::-1], lambda: self.settings.layers,
                                     lambda: views_mod.layer_values(self.view()), own=own_layers())
        # Which features are visible: layer, zoom range, size and view (NAV-13, P2-T4a).
        self.visible = VisibleRule(self.store, self.layers)
        # Why nothing is said here although there are areas: "layers_off" or "out_of_zoom" (LOC-6, DP160).
        self.why_none_here: str | None = None
        self.world = WorldState.from_defaults(self.defaults)
        self.world.use_units(self.settings["units"])   # before restoring, so the saved sizes are found exactly
        if saved_state:
            self.world.restore(saved_state)
        elif self.settings["link"]:
            self.world.set_link(True)
        self.world.link = bool(self.settings["link"]) if not saved_state else self.world.link
        self.settings.set("link", self.world.link)
        if start_at:   # "lat,lon" from the shell's start option; a bad one is ignored
            from mapcore.world.state import parse_lat_lon

            try:
                self.world.lat, self.world.lon = parse_lat_lon(start_at)
            except ValueError:
                pass
        self.clock = clock
        # Every bookmark list (P4-T8a, USR-1, USR-3). A damaged file gives one empty list, and start() says so.
        self.bookmarks, self.bookmarks_damaged = bookmarks_mod.load(bookmarks)
        self._pack_manager = PackManager(self, Response)   # the pack manager and the world pack's offer (P4-T6d)
        self._pack_manager.declined = dict((saved_state or {}).get("packs_declined") or {})   # newer packs offered (P4-T6e)
        self._bookmark_dialogs = BookmarkDialogs(self, Response)   # the bookmark manager and list dialog (P4-T8e)
        self._reports = ReportDialog(self, Response)   # Run report and the report dialog (P4-T17ba1, DP227)
        self.areas: list = []          # the areas at the last described place, smallest first
        self.near = None               # the town that place is near, or None (P4-T17am, LOC-5)
        self.last_spoken: str | None = None
        # The location history (NAV-10, DP142, DP158): the places before each step or jump, newest
        # last, and the places gone back from, newest last. Where you are now sits between them.
        self.back_places: list[dict] = []
        self.forward_places: list[dict] = []
        self._history_rows: list[int] = []   # the open list's rows, as places back (-) or forward (+)
        self._areas_at: dict[tuple[float, float], list] = {}   # every area at a place in the history
        if saved_state and not self.settings["places_clear_on_start"]:
            jumps = saved_state.get("jumps") or {}
            self.back_places = [p for p in jumps.get("back", []) if self._valid_place(p)][-PLACE_LIMIT:]
            self.forward_places = [p for p in jumps.get("forward", []) if self._valid_place(p)][-PLACE_LIMIT:]
        self.describing = False        # the key describer (Shift+F1)
        self.selected: str | None = None   # the Information panel item chosen, an area id
        self.panel_item: str | None = None  # the item last focused there, for F3 (DP106)
        self.panel_group: str | None = None  # and its group, as an area can be in two groups
        self.panel_on_item = True            # False while a group heading has the focus (P2-T17f)
        self.panel_at_group: str | None = None   # the group the focus is in, on an item or its heading
        # The groups the shell has open (P3-T4a): a lazy group is filled only when open, or when the focus
        # is in it, so a step never waits for it (NFR-1). Each shell passes it to panel().
        self.panel_open: frozenset = frozenset()
        self.panel_sorts: dict[str, str] = {}   # each group's order chosen with Ctrl+S (P3-T4d)
        # The current feature, when it is not the smallest area here (LOC-4): (identifier, lat, lon), set by
        # hierarchy mode (P3-T6) as it moves you there. Any move away from that place ends it.
        self._current: tuple[str, float, float] | None = None
        # Enter on a stretch of coast in Bordering made its land current to enter network mode on the coast (P5-T2d):
        # the same tuple as _current then, so the choice ends when the current feature changes or you move.
        self._coast_chosen: tuple[str, float, float] | None = None
        # A bookmark made the current feature by Enter in the Bookmarks group (P4-T8d, DP219 point 6): (the Bookmark
        # itself, lat, lon). It is not a feature, so current_feature keeps the usual rule; current_bookmark says it.
        # Any move away from its place, or another feature made current, ends it.
        self._current_bookmark: tuple | None = None
        # The measure start (P4-T9a, USR-4, DP214, P4-T17x): {"name", "lat", "lon", "mark"} where Shift+M measures from,
        # or None for where you are; "name" is None for a start on the map with no feature to name it. "mark" is the Bookmark itself when it is one. Moving does not change it; it is not saved.
        self._measure_start: dict | None = None
        # Ctrl+C or Ctrl+X: ("copy", a copy of the bookmark) or ("cut", the bookmark itself), until pasted. Kept
        # in TobyMap, not on the system clipboard. Then the bookmark Delete asks about, until the answer.
        self._bookmark_clip: tuple | None = None
        self._bookmark_deleting = None
        # Hierarchy mode (P3-T6a): the neighbours Left and Right go round, the list offered to choose from,
        # and the kinds of feature Down found.
        self._across: dict | None = None
        self._choices: list[tuple] = []
        self._down: dict = {}
        self._tree_path: list[str] = []   # the world tree's focused item, from World down, until TobyMap closes (P3-T19e)
        # The last search's results, by identifier (P3-T8b), so Enter says the same description.
        self.search_found: dict = {}
        self._search_before = None             # the Search group as the search dialog found it (P4-T17ah)
        self._search_unworded: frozenset = frozenset()   # search results kept for the report only (P4-T17ba4)
        self.search_title: str | None = None   # the Search group's heading after a query (P3-T10a), else None
        # The order the Search group's items came in (P3-T32k): "relevance" for a search, "nearest" for a query within
        # a distance, "from_start" for a line's areas, "name" for browsing and the other queries.
        self.search_order = "relevance"
        self._query_form: dict | None = None   # the query builder waiting for a feature from search (P3-T28q)
        self._pressed_in = "map"                # the region of the key being carried out
        self._answer_to = "map"                  # where Go to's or the bearing's box was opened (P2-T17k)
        self.held_moves = 0
        self.held_turns = 0               # turns made while Left or Right is held in a facing orientation
        self._in_burst = False            # inside run_many: zooms are compared with the place before the burst
        self._place_said_before_zoom: tuple[list, str] | None = None   # the areas as said, and their words
        self.holding: str | None = None   # the movement command whose key is down (DP140)
        self._repeat_due = 0.0             # when the held key next steps (DP129)
        # Driving (P5-T6a, NAV-14): the move each drive step makes ("north" is forward in a facing orientation), or
        # None when not driving; when the next is due, by the session's clock; the last arrow key's way in
        # north-fixed, which driving takes there.
        self.driving: str | None = None
        self._drive_due = 0.0
        self._hum_pitch: float | None = None   # the hum's pitch last given while driving, for its fall at the stop
        self._last_arrow = "north"
        self._drive_along: set = set()   # the features a network drive went along, left out of Passed over
        # What you hear while driving (P5-T6c): the path driven since the last search for points of interest began,
        # that search while it runs, the points the drive has dinged for, and the moves' path for the beacon's swing.
        self._drive_unsearched: list = []
        self._drive_search: dict | None = None
        self._drive_dinged: set = set()
        self._drive_swing: list | None = None
        self._drawn_at = -math.inf         # when the map was last drawn for a held key
        self.paint_ms: float | None = None
        self.startup_ms: float | None = None
        self.last_frame: dict | None = None
        self.map_size: tuple[int, int] = (800, 600)
        self.trace: list[dict] = []
        self.running: str | None = None   # the command being carried out (P4-T17b)
        # Crossed and passed (P2-T5, ANN-2): the most recent move's list, the search waiting to
        # be done, and a number that changes with every move, so an old search is thrown away.
        self.crossed: list = []
        self._crossed_gen = 0
        self._crossed_job: dict | None = None
        # A search kept until the group is opened, while it is closed and its earcon is off (P4-T17bf, DP234).
        self._crossed_waiting: dict | None = None
        self._crossed_run: tuple | None = None   # (job, its steps) of the web's search in parts (P4-T17bf)
        self._held_path: list = []        # the path of a held key's steps, joined, until the release
        self._panel_cache: tuple | None = None
        # (group, item id): (feature, lat, lon) of Nearby and Crossed and passed. By group too, as an
        # area can be in both, at its nearest point in one and where it was crossed in the other.
        self._bookmarks_rev = 0   # changes with the bookmarks, so the Bookmarks group is filled again (P4-T8c)
        # Each bookmark list's points as arrays, and its name order, until the bookmarks change (P4-T17ba5).
        self._bookmark_arrays: dict = {}
        self._spots: dict[tuple[str, str], tuple] = {}
        self._scene = None
        # The current layer (P3-T24b, DP202): the current feature is the area of this layer where you are.
        self.current_layer: str | None = None
        self._layer_here: tuple | None = None   # ((lat, lon, layer), the area or None), worked out once a place
        self.drawing_trimmed = False   # the last drawing left out its smallest features (P3-T24a)
        self.bookmarks_trimmed = False  # the last drawing left out bookmarks, those furthest out (P4-T17ba5)
        self._beacon_mark: tuple | None = None  # (the setting's value, the bookmark it means), to follow a rename (P4-T8g)
        self._beacon_near: bool | None = None   # the beacon is on and silent near the North Pole (P2-T9)
        self._turning: tuple | None = None      # (the way you faced, clockwise or None) as a network turn began (P5-T2i)
        # Shape mode (P6-T26, TCH-5): its state while it is on, else None; gen tells its background work apart.
        self.shape = None
        self._shape_gen = 0
        self._shape_job: dict | None = None
        self._voice_lacking = False   # the shell said the spatial voice is missing or failed (P6-T41)
        self._toning = False   # the beacons of shape mode's drive are sounding (P6-T39)
        self._sweeping = False   # a sweep of shape mode's scan may be playing (P6-T27)
        # Look around (P3-T11a): the items of the scan playing, (area, lat, lon, label), and the one the
        # shell is playing now, for Enter. Any other command ends it.
        self._scan: list[tuple] = []
        self._scan_at: int | None = None
        self._network_left = False   # a jump in this command left network mode, to be said (DP283)
        # A scratch journey (P5-T2k, DP280): where you were at its first move with Shift held, to go back to when
        # Shift is let go: {"network": a copy of the network state, "lat", "lon", "heading", "current": the current
        # feature, bookmark and coast}; None when none is open.
        self._scratch: dict | None = None
        self._theme_cache: tuple | None = None   # (the settings it was made from, (theme, refused colours))
        self._handlers = {
            "move.north": lambda **a: self._move("north", **a),
            "move.south": lambda **a: self._move("south", **a),
            "move.east": lambda **a: self._move("east", **a),
            "move.west": lambda **a: self._move("west", **a),
            "zoom.out": lambda **a: self._zoom(+1),
            "zoom.in": lambda **a: self._zoom(-1),
            "step.larger": lambda **a: self._step_size(+1),
            "step.smaller": lambda **a: self._step_size(-1),
            "step.link": self._link,
            "drive.start": self._drive_start,
            "drive.step": self._drive_step,
            "drive.faster": lambda **a: self._drive_speed(+1),
            "drive.slower": lambda **a: self._drive_speed(-1),
            "where.am_i": self._where_am_i,
            "where.coordinates": self._coordinates,
            "where.heading": self._heading,
            "where.visible": self._visible,
            "where.position": self._position,
            "reference.add": self._reference_add,
            "reference.dialog_open": self._reference_open,
            "reference.remove": self._reference_remove,
            "reference.apply": self._reference_apply,
            "focus.map": lambda **a: Response(focus={"region": "map"}),
            "focus.panel": self._focus_panel,
            "focus.details": lambda **a: Response(focus={"region": "details"}, details_stale=True),
            "focus.menu": lambda **a: Response(focus={"region": "menu"}),
            "details.wikipedia": self._wikipedia,
            "wikipedia.open": self._wikipedia_current,
            "details.open_line": self._open_line,
            "panel.select": self._select,
            # Shift and a number: go to that group (INF-10, DP109).
            **{f"panel.{g}": (lambda g=g, **a: self._go_to_group(g)) for g in registry.panel_groups()},
            "panel.hear": self._hear,
            "look.around": self._look_around,
            "look.go": self._look_go,
            "measure.to": self._measure,
            "measure.start": self._measure_start_set,
            "measure.start_here": self._measure_start_here,
            "measure.along": self._measure_along,
            "panel.go": self._panel_go,
            "report.open": lambda **a: self._reports.open(**a),
            "report.sort": lambda **a: self._reports.choose(sort=a.get("sort")),
            "report.filter": lambda **a: self._reports.choose(text=a.get("text", "")),
            "report.go": lambda **a: self._reports.go(**a),
            "report.close": lambda **a: self._reports.close(),
            "panel.current_layer": self._current_layer_set,
            "panel.sort": lambda **a: self._sort(1, **a),
            "panel.sort_back": lambda **a: self._sort(-1, **a),
            "panel.next_group": lambda **a: self._step_group(1),
            "panel.previous_group": lambda **a: self._step_group(-1),
            "panel.bookmark": self._bookmark,
            "bookmark.open": self._bookmark_here,
            "bookmark.new_list": self._bookmark_new_list,
            "bookmark.add": self._bookmark_add,
            "bookmark.rename": self._bookmark_rename,
            "bookmark.delete": self._bookmark_delete_ask,
            "panel.bookmark_delete": self._bookmark_delete_ask,
            "bookmark.delete_confirm": self._bookmark_delete,
            "bookmark.cut": lambda **a: self._bookmark_clip_set("cut"),
            "panel.bookmark_cut": lambda **a: self._bookmark_clip_set("cut"),
            "bookmark.copy": lambda **a: self._bookmark_clip_set("copy"),
            "panel.bookmark_copy": lambda **a: self._bookmark_clip_set("copy"),
            "bookmark.paste": lambda **a: self._bookmark_paste(None),
            "panel.bookmark_paste": lambda **a: self._bookmark_paste(self._bookmark_list_focused()),
            "speech.repeat": self._repeat,
            "history.list": self._history,
            "speech.braille_test": self._braille_test,
            "sound.mute": self._mute,
            "verbosity.next": lambda **a: self._verbosity_step(+1),
            "verbosity.previous": lambda **a: self._verbosity_step(-1),
            "theme.next": lambda **a: self._theme_step(+1),
            "theme.previous": lambda **a: self._theme_step(-1),
            **self._shape_handlers(),
            "map.curtain": self._map_curtain,
            "beacon.toggle": self._beacon_toggle,
            "beacon.bookmark": self._beacon_from_bookmark,
            "orientation.cycle": lambda **a: self._orientation_step(+1),
            "orientation.previous": lambda **a: self._orientation_step(-1),
            "mode.toggle": self._mode_toggle,
            "network.toggle": self._network_toggle,
            "network.scratch_north": lambda **a: self._scratch_move("north", **a),
            "network.scratch_south": lambda **a: self._scratch_move("south", **a),
            "network.scratch_end": self._scratch_end,
            "hierarchy.choose": self._hierarchy_choose,
            "turn.left": lambda **a: self._turn(sign=-1),
            "turn.right": lambda **a: self._turn(sign=1),
            "turn.fine_left": lambda **a: self._turn("fine_turn_deg", -1),
            "turn.fine_right": lambda **a: self._turn("fine_turn_deg", 1),
            "bearing.type": self._bearing_type,
            "bearing.set": self._bearing_set,
            "goto.coordinates": self._goto_coordinates,
            "goto.set": self._goto_set,
            "history.back": lambda **a: self._go_through(-1),
            "history.forward": lambda **a: self._go_through(+1),
            "history.go": self._history_go,
            "search.open": self._search_open,
            "search.query": self._search_query,
            "search.go": self._search_go,
            "search.cancel": self._search_cancel,
            "tree.open": self._tree_open,
            "tree.children": self._tree_children,
            "tree.go": self._tree_go,
            "tree.at": self._tree_at,
            "browse.open": self._browse_open,
            "browse.choose": self._browse_choose,
            "query.open": self._query_open,
            "query.back": self._query_back,
            "query.run": self._query_run,
            "settings.open": self._settings_open,
            "settings.set": self._settings_set,
            "settings.reset": self._reset_ask,
            "settings.reset_confirm": self._reset_all,
            "layers.open": self._layers_open,
            **self._bookmark_dialogs.handlers(),
            **self._pack_manager.handlers(),
            "views.open": self._views_open,
            "views.add": self._views_add,
            "views.apply": self._views_apply,
            "views.rename": self._views_rename,
            "views.delete": self._views_delete,
            "views.save": self._views_save,
            "layers.check": self._layers_check,
            "layers.set": self._layers_set,
            "keys.remap": self._remap,
            "keys.keymap": self._choose_keymap,
            "keys.reset": self._reset_your_keys,
            "keys.open": self._open_keys,
            "help.keys": self._help_keys,
            "help.describer": self._describer,
            "help.about": self._about,
            "help.about_data": self._about_data,
            "help.earcons": self._earcons_help,
            "sound.preview": self._preview,
            "diagnostics.copy": self._diagnostics,
            "diagnostics.timing": self._timing,
            "map.click": self._click,
            "map.zoom_to": self._zoom_to,
            "map.hover": self._hover,
            "map.drag": self._drag,
            "app.exit": lambda **a: Response(action="exit"),
        }

    # The shell-facing interface ------------------------------------------

    def handles(self, name: str) -> bool:
        return name in self._handlers

    def warm_up_jobs(self) -> list:
        """Reading the first place needs, which a shell with threads may begin as soon as the session is made, each
        job on a thread of its own, while it makes its window (P4-T17r): each pack's feature table, some 0.8 seconds
        for England's, most of it reading and unpacking that leaves Python free. Each job is safe on any thread and
        does its work once; what is not done when start() needs it is done then, or waited for, under the pack's
        own lock, so start() says the same either way. A shell without threads leaves them to start()."""
        return [pack.table for pack in self.store.packs if pack.has_table]

    def start(self) -> Response:
        """The first announcement: the place the application starts at."""
        self.areas = self._here()
        from mapcore.packs.pack import is_damage

        r = Response(redraw=True, panel_stale=True, details_stale=True, bookmarks_damaged=self.bookmarks_damaged)
        r.packs_damaged = [e.pack for e in self.packs_failed if is_damage(e)]
        if self.store.packs:
            r.update_check = {"catalogue_urls": self._pack_manager.urls()}
        r.world_offer = None if self._pack_manager.has_world() else {"catalogue_urls": self._pack_manager.urls()}
        if not self.store.packs:
            r.speak(say("packs.none_installed"), ASSERTIVE)
        else:
            r.speak(say("start", place=self._place_text()), POLITE)
        for e in self.packs_failed:
            r.speak(say("packs.set_aside", message=e.message) if is_damage(e) else e.message, POLITE)
        if self.bookmarks_damaged:
            r.speak(say("bookmarks.damaged"), POLITE)
        return self._record("start", r)

    def add_packs(self, sources) -> Response:
        """Packs just installed (P4-T6b), opened and added to those in use while TobyMap runs. A pack of the same
        name as one open takes its place; the one replaced is left for the shell to close. The session is made
        afresh round the new store, as Reset all settings does, keeping the settings, the place and the bookmarks.
        A pack that fails its checks is said and left out, as at start (NFR-4)."""
        from mapcore.packs.pack import is_damage, open_packs
        from mapcore.store import Store

        opened, failed = open_packs(list(sources))
        r = Response(redraw=bool(opened), panel_stale=bool(opened), details_stale=bool(opened))
        r.packs_damaged = [e.pack for e in failed if is_damage(e)]
        for e in failed:
            r.speak(say("packs.set_aside", message=e.message) if is_damage(e) else e.message, POLITE)
        if not opened:
            return r
        names = {p.name for p in opened}
        saved = self.save()
        manager = self._pack_manager   # the pack manager's list outlives the session made afresh (P4-T6d, P4-T6f)
        keep = {"map_size": self.map_size, "trace": self.trace, "bookmarks": self.bookmarks}
        self.__init__(platform=self.platform, store=Store([p for p in self.store.packs if p.name not in names] + opened),
                      settings=saved["settings"], saved_state=saved["state"], clock=self.clock, system=self.system)
        for name, value in keep.items():
            setattr(self, name, value)
        self.areas = self._here()
        self._pack_manager.keep(manager)
        return r

    def remove_packs(self, names) -> Response:
        """Packs taken out of use while TobyMap runs (P4-T6c: a download that failed its checksum; P4-T6d: Remove),
        by name. The session is made afresh round the store without them, as add_packs does, keeping the settings,
        the place and the bookmarks, and the removed packs are closed. Nothing changes for a name not in use."""
        from mapcore.store import Store

        names = set(names)
        gone = [p for p in self.store.packs if p.name in names]
        r = Response(redraw=bool(gone), panel_stale=bool(gone), details_stale=bool(gone))
        if not gone:
            return r
        saved = self.save()
        manager = self._pack_manager   # the pack manager's list outlives the session made afresh (P4-T6d, P4-T6f)
        keep = {"map_size": self.map_size, "trace": self.trace, "bookmarks": self.bookmarks}
        self.__init__(platform=self.platform, store=Store([p for p in self.store.packs if p.name not in names]),
                      settings=saved["settings"], saved_state=saved["state"], clock=self.clock, system=self.system)
        for name, value in keep.items():
            setattr(self, name, value)
        self.areas = self._here()
        self._pack_manager.keep(manager)
        for pack in gone:
            pack.close()
        return r

    def run(self, name: str, pressed_in: str | None = None, **args) -> Response:
        """Carry out a command. pressed_in is the region its key was pressed in, when a shell
        knows it: Go to and Type a bearing send the focus back there (P2-T17k). A menu item or
        a list gives none, which is the map."""
        if name == "network.scratch_end" and self._scratch is None:
            return Response()   # the shells send it each time Shift is let go: with no scratch journey, nothing (P5-T2k)
        started = self.clock()
        if self.shape is not None:   # shape mode (P6-T26): the map's commands do not work in it
            if name in SHAPE_INSTEAD:
                name = SHAPE_INSTEAD[name]
            elif _region_of(name) == "map" and (not registry.by_name(name).pointer or name.startswith("map.")):
                # A box's answer, such as Go to's, still works, and leaves shape mode as a jump does.
                return self._record(name, Response().speak(
                    say("shape_mode.not_here", key=self._key_said("shape.toggle")), ASSERTIVE))
        elif _region_of(name) in ("shape", "shape_roam"):
            return Response()   # a shape mode command outside shape mode, as from a test: nothing
        shape_place = (self.world.lat, self.world.lon) if self.shape is not None else None
        handler = self._handlers[name]  # KeyError for an unknown command
        if self.driving is not None and name in DRIVE_STOPS:
            handler = self._drive_end   # while driving, a movement key only stops it (NAV-14)
        self._pressed_in = pressed_in or "map"
        moving = self.moving_state()
        drive_from = (self.world.lat, self.world.lon, self.world.network is None)
        self.running = name   # for the problem log (P4-T17b): left set when the command fails
        self._network_left = False
        try:
            r = handler(**args)
            if self._network_left:   # a jump left network mode: said first (DP283)
                r = self._left_network_said(r)
            if shape_place is not None and self.shape is not None and shape_place != (self.world.lat, self.world.lon):
                self._shape_leave(said=False)   # a jump while in shape mode leaves it, said first
                r.redraw = r.panel_stale = r.menus_changed = True
                left = say("shape_mode.left")
                said = next((a for a in r.announcements if a["channel"] == SPEECH), None)
                if said is not None:
                    said["text"] = f"{left} {said['text']}"
                else:
                    r.speak(left, ASSERTIVE)
            # A roaming key still held at a side adds nothing, so the blocked sound is left to finish (P6-T50).
            left_on = r.sweep is None and bool(args.get("repeat")) and name.startswith("shape.roam_")
            if shape_place is not None and r.sweep is None and self._sweeping and not left_on:
                r.sweep = []   # any other key in shape mode, or leaving it, stops a sweep (P6-T27)
                if self.shape is not None:
                    self.shape.playing = None
            if shape_place is not None and not left_on:
                self._sweeping = bool(r.sweep)
            r = self._record(name, r, started)
        finally:
            self._pressed_in = "map"
        self.running = None
        r.menus_changed |= self.moving_state() != moving
        if self.driving is not None and not name.startswith("drive.") and (
                self.moving_state() != moving or (self.world.lat, self.world.lon, self.world.network is None) != drive_from):
            self._drive_forget()   # a jump or a new way of moving ends the drive; the command said where you are
            r.hum = self.hum()   # and the hum with it (P5-T6f)
        return r

    def run_many(self, commands: list[tuple[str, dict]]) -> Response:
        """Carry out several commands that arrived faster than they could be
        answered. Every one is carried out, but only the last one is described,
        so speech never falls behind (ANN-3). The crossing sounds of every one are
        kept, in order, so a line crossed on the way is still heard (SCP-7)."""
        merged = Response()
        others: list[str] = []
        last = len(commands) - 1
        self._in_burst, self._place_said_before_zoom = True, None
        try:
            return self._run_many(commands, merged, others, last)
        finally:
            self._in_burst, self._place_said_before_zoom = False, None

    def _run_many(self, commands, merged: Response, others: list[str], last: int) -> Response:
        for i, (name, args) in enumerate(commands):
            if not name.startswith("zoom."):
                self._place_said_before_zoom = None   # another command ends the run of zooms
            args = dict(args)
            if i < last and registry.by_name(name).held:
                args["held"] = True
            r = self.run(name, **args)
            merged.announcements = r.announcements or merged.announcements
            if r.earcons:
                others = list(r.earcons)
                for sound in r.crossings:
                    others.remove(sound)
            merged.crossings += r.crossings
            merged.earcons = others + merged.crossings
            merged.redraw |= r.redraw
            if r.panel_stale or r.details_stale:   # later only if every command that made them stale allows it
                merged.panel_later = r.panel_later and (merged.panel_later or not (merged.panel_stale
                                                                                    or merged.details_stale))
            merged.panel_stale |= r.panel_stale
            merged.details_stale |= r.details_stale
            merged.focus = r.focus or merged.focus
            merged.dialog = r.dialog or merged.dialog
            merged.action = r.action or merged.action
            merged.settings_changed |= r.settings_changed
            merged.menus_changed |= r.menus_changed
            merged.background |= r.background
            merged.error = r.error or merged.error
            merged.sounds += r.sounds
            merged.voice = r.voice or merged.voice
            merged.stop_voice |= r.stop_voice
            merged.label = r.label or merged.label
            merged.beacon = r.beacon or merged.beacon
            if r.turn is not None or r.beacon is not None:   # a later beacon finishes an earlier turn (P5-T2i)
                merged.turn = r.turn
            merged.hum = r.hum or merged.hum
            merged.tones = r.tones or merged.tones
            merged.open_url = r.open_url or merged.open_url
            merged.found = r.found or merged.found
            merged.branch = r.branch or merged.branch
            merged.views = r.views or merged.views   # the view manager's list (P3-T28h), as the web version runs
            merged.reference_areas = r.reference_areas or merged.reference_areas   # P6-T12
            merged.bookmarks = r.bookmarks if r.bookmarks is not None else merged.bookmarks   # the newest file (P4-T8a)
            merged.bookmarks_damaged |= r.bookmarks_damaged
            merged.bookmark_lists = r.bookmark_lists or merged.bookmark_lists
            merged.bookmark_manager = r.bookmark_manager or merged.bookmark_manager
            merged.bookmark_list = r.bookmark_list or merged.bookmark_list
            merged.save_file = r.save_file or merged.save_file   # the web version runs every command this way (P4-T9d)
            merged.open_file = r.open_file or merged.open_file
            merged.pack_manager = r.pack_manager or merged.pack_manager
            merged.install = r.install or merged.install
            merged.remove_files += r.remove_files
            merged.cancel_download = r.cancel_download or merged.cancel_download
            merged.move_packs = r.move_packs or merged.move_packs
            merged.report = r.report or merged.report
            merged.report_names |= r.report_names
            merged.scan = r.scan if r.stop_voice else (r.scan or merged.scan)   # a later key stops an earlier scan
            merged.sweep = r.sweep if r.sweep is not None else merged.sweep
        return merged

    def press(self, key: str, region: str = "map", line: int | None = None) -> Response | None:
        """A key pressed in a region ("map", "panel", "details" or "menu").
        Returns None when the key is not one of ours, so the shell lets it through.
        In the key describer nothing is carried out: the key is only described."""
        if region == "map":
            region = self._map_region()   # shape mode's keys in place of the map's (P6-T26)
        command = self.command_for_key(key, region)
        if self.describing:
            if command is not None and command.name == "help.describer":
                return self.run("help.describer")
            return self._record("describe", Response().speak(self._describe_key(key), ASSERTIVE))
        if command is None:
            return None
        if command.name == "help.keys":
            return self.run("help.keys", region=region)
        if line is not None and command.name == "details.open_line":   # the line the cursor is on (P3-T28g)
            return self.run(command.name, pressed_in=region, line=line)
        return self.run(command.name, pressed_in=region)

    def _describe_key(self, key: str) -> str:
        """What a key does, wherever the focus is (PO feedback on checklist 2.2). Keys
        with only their standard job in a list or text, such as Tab or Down in the
        Information panel, are not described."""
        commands = registry.commands_for_key(self.platform, key, self.keys())
        # Shape mode's keys take the map's place while it is on, and are not the map's otherwise (P6-T26).
        # Roaming, its own keys take the place of shape mode's in turn (P6-T45).
        shown = self._map_region()
        if shown == "shape_roam" and not any(c.region == shown for c in commands):
            shown = "shape"
        hidden = {"map", "shape", "shape_roam"} - {shown}
        commands = [c for c in commands if c.region not in hidden] or commands
        key = self.key_text(key)
        if not commands:
            return say("describer.unassigned", key=key)
        if len(commands) == 1:
            return say("describer.key", key=key, label=commands[0].label)
        regions = templates()["describer"]["regions"]
        return say("describer.several", key=key, list=" ".join(
            say("describer.in_region", label=c.label, region=regions.get(c.region, c.region)) for c in commands))

    def release(self) -> Response:
        """The held movement key was let go: describe the place it ended at,
        and only that (ANN-3), and draw it. Each held step has clicked already, so the
        release plays no tick of its own where nothing changed: it was heard as a second
        click when the key was let go (Phase 2 web checklist 2.10)."""
        self.holding = None
        if self.shape is not None and self.shape.drive is not None and self.shape.drive.steer:
            return self.run("shape.steer_straight")   # following a beacon, the wheel goes straight again (P6-T40)
        if self.held_turns and not self.held_moves:
            self.held_turns = 0
            r = self._heading_said(Response(redraw=True, panel_stale=True))
            return self._record("release", self._no_tick(r))
        self.held_turns = 0
        if not self.held_moves:
            return Response()
        self.held_moves = 0
        self._drawn_at = self.clock()
        r = self._no_tick(self._step_heading(self._arrived(Response(redraw=True, panel_later=True))))
        path, self._held_path = self._held_path, []
        return self._record("release", self._crossed_after(r, path))

    @staticmethod
    def _no_tick(r: Response) -> Response:
        r.earcons = [e for e in r.earcons if e != "tick"]
        return r

    # Holding a movement key (DP129, DP140) --------------------------------

    def hold_due(self) -> float | None:
        """Seconds until the held key's next step, or None when no key is held.
        The shell's own timer makes the step then, with run(name, held=True,
        repeat=True), whatever the system's key repeat does. The first comes
        after the repeat delay, then at the repeat rate."""
        if self.holding is None:
            return None
        return max(0.0, self._repeat_due - self.clock())

    def hold_info(self) -> dict | None:
        """The held key's timing for a shell that cannot ask hold_due() at once
        (the web page, whose core is in a worker): when the steps are due, from
        the press, and how many of the next steps will move, so the page can
        play each click at its due time without waiting for the worker."""
        if self.holding is None:
            return None
        if self.holding.startswith("shape.roam_"):   # roaming in shape mode (P6-T47)
            return {"command": self.holding, **self._shape_roam_hold(), "earcon": self.earcon_file("tick"),
                    "silence_ms": HOLD_SILENCE_S * 1000}
        rate = max(1, self.settings["repeat_rate"])
        limit = math.ceil(rate * HOLD_LOOKAHEAD_S) + 1
        probe = copy.copy(self.world)
        direction = self.holding.split(".", 1)[1]
        left = 0
        while left < limit:   # a turn on the spot ticks as a move does
            r = probe.step(direction, turn_deg=self.settings["turn_deg"])
            if not (r.moved or r.turned):
                break
            left += 1
        return {"command": self.holding, "delay_ms": float(self.settings["repeat_delay_ms"]),
                "every_ms": 1000.0 / rate, "left": left, "unlimited": left >= limit,
                "tick": self.earcon_on("tick"), "earcon": self.earcon_file("tick"),
                "silence_ms": HOLD_SILENCE_S * 1000}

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

    def _bookmarks_drawn(self, zoom_m: float) -> dict:
        """The bookmarks the map shows at this zoom, {"ids", "names", "lats", "lons"}, each id the one the Bookmarks
        group gives it, so the item selected there is drawn highlighted (P4-T8f). As arrays, kept until the
        bookmarks or the lists shown change, so 50,000 cost nothing at each step (P4-T17ba5)."""
        shown = tuple(li for li, _lst in self._bookmark_lists_shown(zoom_m))
        cache = self._bookmark_cache()
        got = cache.get(("drawn", shown))
        if got is None:
            parts = [self._bookmark_points(li) for li in shown]
            got = {"ids": [i for p in parts for i in p[0]], "names": [n for p in parts for n in p[3]],
                   "lats": np.concatenate([p[1] for p in parts]) if parts else np.zeros(0),
                   "lons": np.concatenate([p[2] for p in parts]) if parts else np.zeros(0)}
            cache[("drawn", shown)] = got
        return got

    def _bookmark_lists_shown(self, zoom_m: float) -> list[tuple]:
        """(place, list) of each bookmark list shown at this zoom, in order (P4-T8f, SCP-6, DP213): none while the
        Bookmarks layer is off or outside its own zoom range; otherwise each list that is on and in its range."""
        layer = self.layers.get(bookmarks_mod.LAYER)
        if layer is not None and not (layer.on and layer.in_zoom(zoom_m)):
            return []
        return [(li, lst) for li, lst in enumerate(self.bookmarks.lists) if lst.on and lst.in_zoom(zoom_m)]

    def _bookmarks_layer_on(self) -> bool:
        return self.layers.is_on(bookmarks_mod.LAYER)

    def _fills(self) -> dict:
        """How each layer is painted, as the layers have it."""
        return {layer.id: layer.fill for layer in self.layers.layers()}

    # Map views (P3-T23, DP198; VIS-1, LOC-2) -----------------------------------------------------------------

    def view(self) -> dict:
        """The map view in use: a built-in one, or one the user saved (mapcore/views.py)."""
        return views_mod.find(self.settings.view or views_mod.default_id(), self.settings.views)

    def view_name(self) -> str:
        """The view's name, or Custom once a layer has been changed from it."""
        return say("views.custom") if self.settings.layers else self.view()["name"]

    def _paint(self, shown) -> dict:
        """The map view's plan for each layer, for the scene (P3-T23): its fill, whether its outline and names
        are drawn, its place in the drawing order, whether its outline is the thicker one of the country
        borders, and, for a line layer, whether it is drawn under the outlines, as rivers are."""
        order = views_mod.drawing_order()
        outlines_at = order.index(views_mod.OUTLINES) if views_mod.OUTLINES in order else len(order)
        political = views_mod.political_layers()
        out = {}
        for n, layer in enumerate(self.layers.layers()):
            fill = layer.fill or ("water" if layer.id in ("oceans", "seas") else "colours")
            fill = "colours" if fill == "land" else fill
            if layer.id in order:
                place = float(order.index(layer.id))
            elif layer.geometry == "area":
                place = outlines_at - 0.5 + n / 1000.0   # after the listed areas, before the outlines
            else:
                place = len(order) + n / 1000.0
            out[layer.id] = {"fill": fill, "outline": bool(layer.outline), "names": layer.names, "order": place,
                             "thick": bool(political) and layer.id == political[0],
                             "under": layer.geometry == "line" and place < outlines_at}
        return out

    def _views_open(self, **_a) -> Response:
        """The view manager (P3-T23, P3-T28h, P4-T14g; ACC-7): a list of the views with Add, Save changes, Rename
        and Delete buttons, and OK and Cancel. The list opens on the view in use. The changes are made in a copy
        (the draft): OK keeps them and uses the view chosen in the list (views.apply); Cancel runs nothing, so
        nothing has changed. Rename, Delete and Save changes are for your own views only: each line of the list
        says whether they can be pressed on it, and the shells mark them unavailable on any other line."""
        custom = bool(self.settings.layers)
        self._views_draft: dict | None = {"views": copy.deepcopy(self.settings.views), "in_use": self.view()["id"],
                             "custom": custom, "chosen": "custom" if custom else self.view()["id"]}
        words = {k: say(f"views.{k}") for k in ("add", "save", "rename", "delete", "name_label", "name_help",
                                                 "add_title", "rename_title", "list")}
        words |= {"ok": say("ui.ok"), "cancel": say("ui.cancel")}
        return Response(dialog={"kind": "views", "title": say("views.title"), "help": say("views.help"),
                                "words": words, "add": "views.add", "rename": "views.rename",
                                "delete": "views.delete", "save": "views.save", "apply": "views.apply",
                                "views": self._views_listing()})

    def _views_listing(self, d: dict | None = None) -> dict:
        """The draft's views as the dialog lists them, and the one chosen: {"items": [{"id", "label", "own",
        "save"}], "current"}. Each label says the view in use, or Custom, as it did. "own" is a view of your own,
        which Rename and Delete can be pressed on; "save" is one whose layers differ from the layers as they are
        now, which Save changes can be pressed on (P4-T14g)."""
        d = d or self._views_draft
        now = self._layers_now()
        items = []
        if d["custom"]:
            items.append({"id": "custom", "own": False, "save": False,
                          "label": say("views.custom_line", name=views_mod.find(d["in_use"], d["views"])["name"])})
        every = [(v["id"], v["name"], False) for v in views_mod.built_in()] + [(n, n, True) for n in sorted(d["views"])]
        for identifier, name, own in every:
            in_use = identifier == d["in_use"] and not d["custom"]
            items.append({"id": identifier, "own": own,
                          "save": own and (d["views"][identifier].get("layers") or {}) != now,
                          "label": say("views.item_in_use" if in_use else "views.item", name=name)})
        current = next((i for i, item in enumerate(items) if item["id"] == d["chosen"]), 0)
        return {"items": items, "current": current}

    def _draft_own(self, index: int) -> str | None:
        """The name of your own view at this place in the list, or None (a built-in view, Custom or nothing)."""
        items = self._views_listing()["items"] if getattr(self, "_views_draft", None) else []
        if 0 <= index < len(items) and items[index]["own"]:
            return items[index]["id"]
        return None

    def _view_name_problem(self, name: str, allowed: str | None = None) -> str | None:
        """Why a typed name cannot be a view's, or None: it is empty, or another view's or Custom's."""
        if not name:
            return say("views.name_empty")
        taken = [v["name"] for v in views_mod.built_in()] + [v["id"] for v in views_mod.built_in()]
        taken += [say("views.custom")] + [n for n in self._views_draft["views"] if n != allowed]
        if name.casefold() in {t.casefold() for t in taken}:
            return say("views.name_taken", name=name)
        return None

    def _layers_now(self) -> dict:
        """The layers as they are now, as a view of your own holds them: {layer id: {field: value}}."""
        fields = ("on", "min_zoom_m", "max_zoom_m", "outline", "fill", "names")
        return {layer.id: {f: getattr(layer, f) for f in fields if getattr(layer, f) is not None}
                for layer in self.layers.layers()}

    def _views_add(self, text: str = "", **_a) -> Response:
        """Add: the layers as they are now, the view's with your changes, as a view of your own in the draft, which
        is then the one chosen."""
        if getattr(self, "_views_draft", None) is None:
            return Response().earcon("blocked")
        name = " ".join(str(text).split())
        problem = self._view_name_problem(name)
        if problem:
            return Response(error=problem)
        d = self._views_draft
        d["views"][name] = {"base": self.view()["base"], "layers": self._layers_now()}
        d["chosen"] = name
        return Response(views=self._views_listing()).speak(say("views.added", name=name), ASSERTIVE)

    def _views_rename(self, index: int = -1, text: str = "", **_a) -> Response:
        """Rename: your own view at this place in the list, in the draft. On any other line the button is
        unavailable, so this does nothing and says nothing (P4-T14g)."""
        old = self._draft_own(index)
        if old is None:
            return Response()
        name = " ".join(str(text).split())
        problem = self._view_name_problem(name, allowed=old)
        if problem:
            return Response(error=problem)
        d = self._views_draft
        d["views"] = {(name if k == old else k): v for k, v in d["views"].items()}
        for key in ("in_use", "chosen"):
            if d[key] == old:
                d[key] = name
        return Response(views=self._views_listing()).speak(say("views.renamed", old=old, name=name), ASSERTIVE)

    def _views_delete(self, index: int = -1, **_a) -> Response:
        """Delete: your own view at this place in the list, from the draft. Cancel brings it back. The list then
        stands on the next view, or the one before the last. On any other line, nothing (P4-T14g)."""
        name = self._draft_own(index)
        if name is None:
            return Response()
        d = self._views_draft
        del d["views"][name]
        if d["in_use"] == name:
            d["in_use"] = views_mod.default_id()
        after = self._views_listing()["items"]
        d["chosen"] = after[min(index, len(after) - 1)]["id"]
        return Response(views=self._views_listing()).speak(say("views.deleted", name=name), ASSERTIVE)

    def _views_save(self, index: int = -1, **_a) -> Response:
        """Save changes (P4-T14g): the layers as they are now go into your own view at this place in the list, in
        the draft; OK keeps it. Only while the view's layers differ from them; otherwise the button is unavailable,
        and this does nothing and says nothing. Saved into the view in use, your changes are that view now, so the
        Custom line goes and the list stays on the view."""
        name = self._draft_own(index)
        if name is None:
            return Response()
        d = self._views_draft
        now = self._layers_now()
        mine = d["views"][name]
        if (mine.get("layers") or {}) == now:
            return Response()
        mine["layers"] = now
        mine["base"] = self.view()["base"]   # what is said in it follows the view the layers came from
        d["chosen"] = name
        if d["in_use"] == name:
            d["custom"] = False
        return Response(views=self._views_listing()).speak(say("views.saved", name=name), ASSERTIVE)

    def _views_apply(self, index: int = -1, **_a) -> Response:
        """OK: the draft's views are kept and the view at this place in the list is used. Custom keeps your changes
        to the layers. Nothing changed says nothing."""
        d = getattr(self, "_views_draft", None)
        self._views_draft = None
        if d is None:
            return Response()
        d["chosen"] = d["chosen"] if not 0 <= index else self._views_listing(d)["items"][index]["id"]
        changed = d["views"] != self.settings.views
        self.settings.views = d["views"]
        if d["chosen"] == "custom":
            self.settings.view = d["in_use"]
            return Response(settings_changed=True, redraw=True, panel_stale=True, details_stale=True) if changed else Response()
        if d["chosen"] == self.view()["id"] and not self.settings.layers and not changed:
            return Response()
        self.settings.view = d["chosen"]
        self.settings.layers.clear()   # a view chosen is used as it is
        return self._view_changed(say("views.chosen", name=self.view()["name"]))

    def _view_changed(self, text: str) -> Response:
        """A new view in use: the map is drawn again and the place is said in the view's order."""
        self.areas = self._here()
        self._panel_cache = None
        return Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True).speak(text, ASSERTIVE)

    def _said(self, areas: list) -> list:
        """The areas as they are said: an area with the same name as one said before it, that the build found to
        be the same land by their shapes, is left out, so it is said once. The Isle of Wight is an island and a
        county; the island of Ireland is not the country, as it holds Northern Ireland too (P3-T23, DP198).
        After an integral part of a country, such as the Canary Islands, its sovereign state is said, unless it is
        said already: "Canary Islands, Spain" (P3-T24d, DP199). An unnamed island barely parted from bigger land,
        as Ceuta's old town is by its moat, is left out: "Ceuta", not "Unnamed island, Ceuta" (P3-T32e)."""
        out = []
        for a in areas:
            rec = getattr(a, "record", None) or {}
            if _unparished(a.id):
                continue   # land in no parish is never said (P5-T8a, DP243)
            if a.layer == "exclaves":   # said as what it is, after the country: "exclave in France" (P3-T24g)
                if rec.get("exclave"):
                    # Its name only if not said already: Kaliningrad's exclave is the same land as its region, and
                    # in a pack with no distant parts Ceuta's is nearly so; what it is is still said (P4-T14j).
                    named = not any(str(b.name) == str(a.name) for b in out)
                    out.append(_Said(a.id, self._exclave_words(rec["exclave"], a.name if named else None), a.layer,
                                     rec))
                continue
            if self._same_as_one_before(a, out):
                # Said once, but its sovereign and what it is are still said: Ceuta's county, region and distant
                # part are one land, and only the part knows it is Spain's exclave (the world pack, 20 November).
                self._said_after(a, rec, areas, out)
                continue
            if rec.get("type") == "unnamed island" and self.store.barely_parted(a.id):
                continue   # land a canal or creek cuts off, as Ceuta's old town, is no island to say (P3-T32e)
            out.append(a)
            self._said_after(a, rec, areas, out)
        return self._said_apart(out)

    @staticmethod
    def _said_apart(out: list) -> list:
        """In the place said, a name is said once, however many areas have it, whether or not they are the same
        land: "Port Region, Malta, Maltese Islands" at Valletta, as "St Peter Port, Guernsey, Channel Islands" at St
        Peter Port (P5-T8b, DP249). The first said keeps it. Within still says each one's kind (DP242)."""
        seen, kept = set(), []
        for a in out:
            name = str(a.name).casefold()
            if name not in seen:
                seen.add(name)
                kept.append(a)
        return kept

    def _same_as_one_before(self, a, before: list) -> bool:
        """Whether an area has the name of one before it that the build found to be the same land (DP198), as
        Sark the island is Sark the region: said once by Space, and listed once in Within (P4-T14k)."""
        same = None
        for b in before:
            if b.name == a.name:
                same = self.store.relationships(a.id).get("same", ()) if same is None else same
                if b.id in same:
                    return True
        return False

    def _said_after(self, a, rec: dict, areas, out: list) -> None:
        """What is said after an area: its sovereign state, for an integral part such as the Canary Islands, unless
        said already; and, for an exclave that is an area of its own such as Ceuta, what it is."""
        if rec.get("say_sovereign") and rec.get("sovereign"):
            if not any(str(b.name) == rec["sovereign"] for b in (*areas, *out)):
                out.append(_Said("sovereign:" + str(rec.get("sovereign_id") or rec["sovereign"]),
                                 rec["sovereign"], a.layer))
        if rec.get("exclave") and a.layer != "exclaves":   # an exclave that is an area of its own, as Ceuta
            sid = "exclave:" + a.id
            if not any(b.id == sid for b in out):
                out.append(_Said(sid, self._exclave_words(rec["exclave"]), a.layer))

    def _exclave_words(self, info: dict, name=None) -> str:
        """What an exclave is, from its record: "exclave in France", "exclave on the coast of Morocco", or
        "exclave beside Lithuania and Poland" (P3-T24g, DP207). With a name of its own, one the build found for
        it (the build's stand-in, "Exclave of Spain", is no name), it is said first: "Llívia, exclave of Spain in
        France" (P3-T28j, LOC-6)."""
        names = [a.name for a in (self.store.feature(i) for i in info.get("beside", ())) if a is not None]
        where = say("place.and").join([", ".join(str(n) for n in names[:-1]), str(names[-1])]) if len(names) > 1 \
            else (str(names[0]) if names else "")
        kind = "coast" if info.get("coast") else "in" if info.get("enclave") else "beside"
        sovereign = str(info.get("sovereign") or "")
        if name and sovereign and str(name).lower() != f"exclave of {sovereign}".lower():
            return say(f"place.exclave_named_{kind}", name=name, sovereign=sovereign, where=where)
        return say(f"place.exclave_{kind}", where=where)

    def _said_order(self, areas: list) -> list:
        """The areas in the order the map view says them (P3-T23, DP198): by the view's list of layers, a lake
        or sea you are on first, then within a layer the smallest first."""
        view = self.view()
        position = {a.id: n for n, a in enumerate(areas)}
        # The physical features of the view, such as the British Isles and the North European Plain, are said by
        # size together, as Within lists them, not by their layers' order (P5-T8d, DP250). They keep the place of the
        # first of their layers in the view's list.
        said = view.get("said", [])
        first = min((said.index(layer) for layer in PHYSICAL_LAYERS if layer in said), default=None)

        def key(a):
            if first is not None and a.layer in PHYSICAL_LAYERS and a.layer in said:
                return (0, first, 0), getattr(a, "area_km2", 0.0), position[a.id]
            return views_mod.said_rank(view, a.layer, a.rank), 0.0, position[a.id]

        return sorted(areas, key=key)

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

    @property
    def current_feature(self):
        """The feature the groups about one feature are about (LOC-4): the one hierarchy mode moved you to,
        while you are still at its place, otherwise the first area "where am I" says here (P3-T28m). None where
        there is no area."""
        if self._current is not None:
            identifier, lat, lon = self._current
            if (lat, lon) == (self.world.lat, self.world.lon):
                area = self.store.feature(identifier)
                if area is not None:
                    return area
            self._current = None
        if self.current_layer is not None:
            area = self._area_of_layer_here()
            if area is not None:
                return area
        return self._first_said_here()

    def _area_of_layer_here(self):
        """The area of the current layer where you are, whatever the zoom: a current layer is your own choice,
        so it is followed at any zoom (P3-T24b, DP202). The smallest, if there are several."""
        w = self.world
        key = (w.lat, w.lon, self.current_layer)
        if self._layer_here is None or self._layer_here[0] != key:
            found = [a for a in self.store.at(w.lat, w.lon) if a.layer == self.current_layer]
            self._layer_here = (key, found[0] if found else None)
        return self._layer_here[1]

    def _current_layer_set(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Shift+Enter on an item of the Information panel (P3-T24b, DP202): its layer becomes the current
        layer, and it the current feature, so the groups, the outline and Details follow that layer as you
        step. On the first area said here, the usual rule comes back, the first time, whatever layer is current
        (P4-T14d, the PO's note on checklist step 6.3). What "where am I" says does not change."""
        self.panel()
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        groups = [group] if group else registry.panel_groups()
        spot = next((self._spots[(g, item)] for g in groups if (g, item) in self._spots), None)
        area = spot[0] if spot else (self.store.feature(item) if item and not panel_table.is_heading(item) else None)
        if area is None:
            return Response().earcon("blocked").speak(say("current_layer.no_item"), ASSERTIVE)
        smallest = self._first_said_here()
        r = Response(panel_stale=True, details_stale=True, redraw=True)
        self._layer_here = None
        self._current_bookmark = None
        if smallest is not None and area.id == smallest.id:
            self.current_layer = None
            self._current = None
            return r.speak(say("current_layer.back", name=smallest.name), ASSERTIVE)
        self.current_layer = area.layer
        layer = self.layers.get(area.layer)
        here = self._area_of_layer_here()
        if here is None:
            self._current = None
            return r.speak(say("current_layer.none_here", layer=layer.name if layer else area.layer,
                               name=smallest.name if smallest else say("place.none")), ASSERTIVE)
        self._current = None if here.id == area.id else (area.id, self.world.lat, self.world.lon)
        return r.speak(say("current_layer.chosen", layer=layer.name if layer else area.layer),
                       ASSERTIVE)

    def _first_said_here(self):
        """The first area "where am I" says here (LOC-4, P3-T28m): the same list and order as it is said, so
        in Britain at a country's zoom the United Kingdom, not the British Isles, though the Deserts and other
        regions layer ranks above Countries. An area left out of what is said, as the same land said once, is
        passed over. None where there is no area."""
        said = {a.id for a in self._said(self.areas)}
        return next((a for a in self.areas if a.id in said), None)

    def set_current_feature(self, identifier: str) -> None:
        """Make a feature the current one at the place you are now (LOC-4), as hierarchy mode does when
        it moves you to it (P3-T6). A move away from this place makes the first area said current again."""
        self._current = (identifier, self.world.lat, self.world.lon)
        self._current_bookmark = None

    @property
    def current_bookmark(self):
        """The bookmark that is the current feature (P4-T8d, DP219 point 6), while you are still at its place and
        it is still in a bookmark list; otherwise None."""
        if self._current_bookmark is None:
            return None
        mark, lat, lon = self._current_bookmark
        place = self._bookmark_place(mark)
        # Switched off, with the Bookmarks layer or its list, it is gone from every announcement (P4-T8f, SCP-6).
        if (lat, lon) != (self.world.lat, self.world.lon) or place is None or not self._bookmarks_layer_on()                 or not self.bookmarks.lists[place[0]].on:
            self._current_bookmark = None
            return None
        return mark

    def _bookmark_place(self, mark) -> tuple[int, int] | None:
        """(list, place in it) of this very bookmark, found by itself, not by its name: two may be alike."""
        for li, lst in enumerate(self.bookmarks.lists):
            for bi, other in enumerate(lst.bookmarks):
                if other is mark:
                    return li, bi
        return None

    def _bookmark_of_id(self, item: str | None):
        """The bookmark an item of the Bookmarks group is about, "bookmark:list:place", or None."""
        parts = str(item or "").split(":")
        if len(parts) != 3 or parts[0] != "bookmark":
            return None
        try:
            return self.bookmarks.lists[int(parts[1])].bookmarks[int(parts[2])]
        except (ValueError, IndexError):
            return None

    def name_languages(self) -> dict[str, str]:
        """The names in another language put into words since this was last asked, {name: language code}, such as
        {"Deutschland": "de"} (P3-T12b). The web page marks each one it shows with its lang attribute, so a screen
        reader set to switch voices can. English names, and names whose language the pack does not know, are not
        in it."""
        return names_mod.take()

    def _group_bookmarks(self, current, heading) -> tuple[list[dict], str]:
        """Bookmarks (USR-3, DP219, P4-T8c): a heading for each bookmark list that is on, in the lists' order,
        "Castles, 3 items", with its bookmarks under it in the list's own order. Each is said with its distance
        and direction from where you are, "here" under a metre away. Enter goes to the bookmark's point
        (_panel_go), Space hears it, Shift+M measures to it. A list switched off is not shown (SCP-6), nor one
        outside its zoom range, nor any while the Bookmarks layer is off or outside its range (P4-T8f), as on the
        map. With no bookmark in any list that is on, the group is empty and says how to make one.

        A list of more than PANEL_FIRST: the first PANEL_FIRST in the group's order, then Run report holding the
        whole list (P4-T17ba5, DP236), not limited by the map window. Those first are picked from the list's points
        as arrays (_bookmark_points), so only they are put into words, however long the list."""
        w = self.world
        if not self._bookmarks_layer_on():
            return [], say("bookmarks_group.layer_off")
        if not any(lst.bookmarks for lst in self.bookmarks.lists if lst.on):
            key = registry.key_text(registry.key_of(registry.by_name("bookmark.open"), self.keys()), self.system)
            return [], say("bookmarks_group.none", key=key)
        shown = self._bookmark_lists_shown(w.zoom_m)
        if not any(lst.bookmarks for _li, lst in shown):
            return [], say("bookmarks_group.out_of_zoom")
        units, bearing_setting = self._units(), self.settings["bearing"]
        ahead = describer.facing(w) or 0.0
        out = []
        for li, lst in shown:
            chosen = self.subgroup_sort("bookmarks", f"heading:bookmarks:{li}") or self._sort_of("bookmarks")
            marks = lst.bookmarks
            # A route list is in its own order unless another is chosen; every other list starts nearest first and
            # follows Ctrl+S (P4-T17bg, DP236). "route" chosen leaves the other lists nearest first.
            how = "route" if lst.route and chosen == "route" else ("distance" if chosen == "route" else chosen)
            places = list(range(len(marks))) if len(marks) <= PANEL_FIRST else self._bookmarks_first(li, how, ahead)
            children = []
            for bi in places:
                mark = marks[bi]
                distance, bearing, _ = geodesy.inverse(w.lat, w.lon, mark.lat, mark.lon)
                spot = bookmarks_mod.Spot(f"bookmark:{li}:{bi}", mark.name, mark.lat, mark.lon)
                self._spots[("bookmarks", spot.id)] = (spot, mark.lat, mark.lon, True)
                where = {"distance": words.distance_text(distance, units),
                         "direction": words.direction_text(bearing, bearing_setting, heading)}
                if lst.route:   # each stop numbered by its place in the route, whatever the order shown
                    label = say("bookmarks_group.route_here", number=bi + 1, total=len(marks), name=mark.name) \
                        if distance < HERE_M else say("bookmarks_group.route_item", number=bi + 1, total=len(marks),
                                                      name=mark.name, **where)
                else:
                    label = say("bookmarks_group.here", name=mark.name) if distance < HERE_M else say(
                        "bookmarks_group.item", name=mark.name, **where)
                children.append(panel_table.item(spot.id, label, mark.name, distance, bearing - ahead))
            if len(marks) <= PANEL_FIRST and how != "route":
                children = self._sorted("bookmarks", children, how)
            if len(marks) > PANEL_FIRST:
                ids, lats, lons, names = self._bookmark_points(li)
                children.append(self._reports.line("bookmarks", str(li), ids, "report.title_bookmarks",
                                                   points=(lats, lons, names), name=lst.name))
            out.append(panel_table.heading(f"bookmarks:{li}", self._count_label(lst.name, marks), children,
                                           name=lst.name))
        return out, ""

    def _bookmark_points(self, li: int) -> tuple[list[str], np.ndarray, np.ndarray, list[str]]:
        """A bookmark list's ids, latitudes, longitudes and names, as arrays, made once for each change to the
        bookmarks (P4-T17ba5): the panel's first PANEL_FIRST, its Run report and the map use them."""
        cache = self._bookmark_cache()
        got = cache.get(li)
        if got is None:
            marks = self.bookmarks.lists[li].bookmarks
            got = ([f"bookmark:{li}:{bi}" for bi in range(len(marks))],
                   np.fromiter((m.lat for m in marks), np.float64, len(marks)),
                   np.fromiter((m.lon for m in marks), np.float64, len(marks)),
                   [m.name for m in marks])
            cache[li] = got
        return got

    def _bookmark_cache(self) -> dict:
        """What is made from the bookmarks to be quick, emptied whenever they change (P4-T17ba5)."""
        if self._bookmark_arrays.get("rev") != self._bookmarks_rev:
            self._bookmark_arrays = {"rev": self._bookmarks_rev}
        return self._bookmark_arrays

    def _bookmarks_first(self, li: int, how: str, ahead: float) -> list[int]:
        """The places in a bookmark list of its first PANEL_FIRST in the group's order (P4-T17ba5, DP236): the
        list's own order, by name, nearest, or clockwise from ahead, the nearer first at the same bearing. Only
        distances are summed, as arrays; nothing is put into words."""
        _ids, lats, lons, names = self._bookmark_points(li)
        if how == "route":
            return list(range(PANEL_FIRST))
        if how == "name":
            cache = self._bookmark_cache()
            order = cache.get((li, "name"))
            if order is None:   # the same at every step, so kept until the bookmarks change
                order = cache[(li, "name")] = sorted(range(len(names)), key=lambda k: (names[k].casefold(), k))
            return order[:PANEL_FIRST]
        w = self.world
        distances, bearings = geodesy.inverse_many(w.lat, w.lon, lats, lons)
        distances = np.asarray(distances, np.float64)
        if how == "bearing":
            clockwise = (np.asarray(bearings, np.float64) - ahead) % 360.0
            return np.lexsort((distances, clockwise))[:PANEL_FIRST].tolist()
        near = np.argpartition(distances, PANEL_FIRST)[:PANEL_FIRST]
        return near[np.argsort(distances[near], kind="stable")].tolist()

    def map_resized(self, width: int, height: int) -> Response:
        """The shell's map is this size: said before the first panel and whenever the map changes size, so Nearby
        and Contained by list from the window shown, not the size of the last drawing (DP230, NAV-13). A new size
        makes the panel stale; the same size, or a map not yet laid out, changes nothing. Not a command."""
        size = (int(width), int(height))
        if size[0] <= 0 or size[1] <= 0 or size == tuple(self.map_size):
            return Response()
        self.map_size = size
        if self.shape is not None:   # shape mode fills the map as it now is, at the same grid position (P6-T34)
            self._shape_fit_view(keep_grid=True)
            return Response(panel_stale=True, redraw=True)
        return Response(panel_stale=True)

    def _window(self):
        """The map window as the map draws it, at its size, scale and turn (render.window, P4-T17az): what Nearby
        and Contained by list from. Kept until one of those changes."""
        from mapcore.render import window as window_mod

        width, height = self.map_size
        heading_up = bool(self.settings["heading_up"])
        key = (self.world.lat, self.world.lon, self.world.zoom_m, width, height, heading_up, self.world.heading,
               self.world.orientation)
        kept = getattr(self, "_window_kept", None)
        if kept is None or kept[0] != key:
            kept = self._window_kept = (key, window_mod.Window.of(self.world, width, height, heading_up))
        return kept[1]

    def _details_bookmark(self):
        """The bookmark Details is about (P4-T8d): the selected item, when it is a bookmark, or the current bookmark
        when no item is selected. None when Details is about a feature."""
        if self.selected:
            return self._bookmark_of_id(self.selected)
        return self.current_bookmark

    def _bookmark_details(self, mark) -> str:
        """Details of a bookmark (P4-T8d): its name, its list, its coordinates, the feature it was made at, as
        words only (DP210), and its note."""
        place = self._bookmark_place(mark)
        lines = [mark.name, say("details.type", value=say("bookmark_current.type"))]
        if place is not None:
            lines.append(say("bookmark_current.list", value=self.bookmarks.lists[place[0]].name))
        lines.append(say("details.centre", value=words.coordinates_text(mark.lat, mark.lon, self.settings["coordinates"],
                                                                      self._coordinate_step())))
        if mark.feature:
            lines.append(say("bookmark_current.feature", value=mark.feature))
        if mark.note:
            lines.append(say("bookmark_current.note", value=mark.note))
        return "\n".join(lines)

    def registry(self) -> dict:
        return registry.describe(self.platform, self.keys(), self.system, self.moving_state())

    def moving_state(self) -> str:
        """The way of moving, which names the arrow keys in the Navigation menu: fixed (north-fixed),
        cardinal, free, or hierarchy (hierarchy mode, which comes first, as it does when a key is pressed)."""
        w = self.world
        return "hierarchy" if w.movement_mode == "hierarchy" else "fixed" if w.orientation == "north-fixed" else w.orientation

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

    def map_label(self) -> str:
        """The map region's accessible name: the place under the centre; in shape mode, its area (P6-T26)."""
        if self.shape is not None:
            return say("shape_mode.map_label", name=self.shape.area.name)
        return say("map_label", place=self._place_text())

    def words(self) -> dict:
        """The window's own words: region names, title and button labels."""
        return dict(say("ui"))

    def frame_painted(self, paint_ms: float) -> None:
        """The shell painted the last frame: the drawing goes into the trace, in its parts (P2-T14b)."""
        self.paint_ms = paint_ms
        frame = self.last_frame
        if frame:
            self.trace.append({"command": "draw", "ms": frame["project_ms"] + paint_ms, "at": time.time(),
                               "spoken": [], "earcons": [], "choose_ms": frame["choose_ms"],
                               "project_ms": frame["projecting_ms"], "paint_ms": paint_ms,
                               "points": frame["points"]})
            del self.trace[:-2000]

    def startup_took(self, startup_ms: float) -> None:
        self.startup_ms = startup_ms

    def bookmarks_changed(self, response: Response) -> Response:
        """Hands the shell the bookmarks file's new text, after any change to the bookmarks (P4-T8a).
        Kept apart from save(): the bookmarks are not settings, and Reset all settings leaves them (DP209)."""
        response.bookmarks = self.bookmarks.to_text()
        self._bookmarks_rev += 1
        response.panel_stale = True
        response.redraw = True   # the bookmarks are on the map (P4-T8f)
        return response

    def save(self) -> dict:
        """Everything to keep between runs: settings, keys and the world state (PLT-5). Not the
        bookmarks, which have a file of their own (bookmarks_changed())."""
        state = self.world.to_dict()
        if self._scratch is not None:   # part way through a scratch journey: where it goes back to (P5-T2k)
            state.update(lat=self._scratch["lat"], lon=self._scratch["lon"], heading=self._scratch["heading"])
        def saved(places):   # network mode is not saved (world.to_dict()), nor kept with a place
            return [{k: v for k, v in p.items() if k != "network"} for p in places[-PLACE_LIMIT:]]

        state["jumps"] = {"back": saved(self.back_places), "forward": saved(self.forward_places)}
        state["packs_declined"] = dict(self._pack_manager.declined)
        return {"settings": self.settings.to_dict(), "state": state}

    # Internals -------------------------------------------------------------

    def _record(self, name: str, response: Response, started: float | None = None) -> Response:
        self._beacon_told(name, response)
        # Shape mode's drive goes on talking through its own beats and the keys that steer it (P6-T41).
        response.stop_voice = response.voice is None and name not in SHAPE_TALKS_ON or self.settings["mute"]
        if name != "look.around":   # any other command ends the scan, as the shell stops playing it
            self._scan, self._scan_at = [], None
        if self.settings["mute"]:
            response.earcons = []
            response.crossings = []
            response.sounds = []
            response.voice = None
            response.scan = None
        elif name != "sound.preview":   # The sounds in Help plays an earcon even when it is switched off
            response.earcons = [e for e in response.earcons if self.earcon_on(e)]
            response.crossings = [e for e in response.crossings if self.earcon_on(e)]
            response.sounds = [s for s in response.sounds if self.earcon_on(s["sound"])]
            for item in (response.scan or {}).get("items", []):
                if item["sound"] is not None and not self.earcon_on(item["sound"]["sound"]):
                    item["sound"] = None
        spoken = [a["text"] for a in response.announcements if a["channel"] == SPEECH]
        label = response.label
        if label and label not in spoken:   # a spatial label can be repeated too (ANN-4)
            spoken.append(label)
        if spoken and name != "speech.repeat":
            self.last_spoken = " ".join(spoken)
        if started is not None:
            self.trace.append({"command": name, "ms": (self.clock() - started) * 1000, "at": time.time(),
                               "spoken": spoken, "earcons": list(response.earcons)})
            del self.trace[:-2000]
        return response

    def _here(self) -> list:
        """The areas at the location that are said, smallest first, and notes why none is, and the town it is
        near, so a step can say the town when it changes, as it says an area that changes (P4-T17am, R2)."""
        areas, self.why_none_here = self._said_at(self.world.lat, self.world.lon)
        self.near = self._at_on_near(areas=areas)
        return areas

    def _said_at(self, lat: float, lon: float) -> tuple[list, str | None]:
        """The areas at a point from the layers that are on and inside their zoom range,
        smallest first: what is drawn is what is said (DP160, SCP-6). With none, why:
        "layers_off" when every area here is in a layer that is off, "out_of_zoom" when
        some are on but outside their zoom range, None when there are no areas here."""
        everything = self.store.at(lat, lon)
        shown = self.visible.shown_layers(self.world.zoom_m)
        areas = self._said_order([a for a in everything if a.layer in shown])
        if areas or not everything:
            return areas, None
        active = self.layers.active()
        return areas, "out_of_zoom" if any(a.layer in active for a in everything) else "layers_off"

    def _place_text(self) -> str:
        return describer.place_text(self._said(self.areas), self.why_none_here)

    def _units(self) -> str:
        return self.settings["units"]

    def _zoom_step(self) -> str:
        return describer.zoom_step_text(self.world, self._units())

    def _interval(self) -> int:
        """Degrees between lines of latitude and longitude (DAT-13)."""
        return int(self.settings["graticule_interval"])

    def _interval_ok(self, record: dict) -> bool:
        """A line that names the intervals it belongs to is used only at an interval it names.
        Nothing here knows which layer it is (AD-11)."""
        intervals = record.get("intervals")
        return intervals is None or self._interval() in intervals

    def _crossing_sounds(self, r: Response, path, leave_out=frozenset()) -> Response:
        """Add the crossing sound of each line a step's path crosses, in the order crossed, for
        the layers that are shown and have one (SCP-7, DAT-13). A layer with no crossing sound,
        or that is off or out of its zoom range, costs nothing. An area layer's sound, such as
        Countries', plays when the step ends in a different area of that layer from the one it
        started in, or in none: it crossed a border (P2-T17i). A step that leaves an area and
        comes back into it within the step is not counted. leave_out names features not counted, such as the
        road travelled along in network mode (P5-T2h)."""
        shown = self.visible.shown_layers(self.world.zoom_m)
        layers = {l.id: l for l in self.layers.layers() if l.id in shown and l.crossing_earcon}
        if not layers or not path:
            return r
        sounds = [layers[c.area.layer].crossing_sound(c.area.record)   # its type's own, or the layer's
                  for c in self.store.crossed_lines(path, layers=set(layers),
                                                    accept=lambda a: self._interval_ok(a.record)
                                                    and a.id not in leave_out)]
        areas = [l for l in layers.values() if l.geometry == "area"]
        if areas:
            (lat0, lon0), (lat1, lon1) = path[0], path[-1]
            start = self.store.at(lat0, geodesy.wrap_lon(lon0))
            end = self.store.at(lat1, geodesy.wrap_lon(lon1))
            for layer in areas:
                if {a.id for a in start if a.layer == layer.id} != {a.id for a in end if a.layer == layer.id}:
                    sounds.append(layer.crossing_earcon)
        for sound in sounds:
            r.earcon(sound)
            r.crossings.append(sound)
        return r

    # Crossed and passed (P2-T5, ANN-2, architecture 7.5) ------------------------

    def _hold_path(self, path) -> None:
        """Join a held step's path to the steps before it, so the list after the release
        covers the whole run. Longitudes carry on, as in a path, so the joins never look
        like a jump over a pole."""
        path = list(path)
        if self._held_path and path:
            shift = round((self._held_path[-1][1] - path[0][1]) / 360.0) * 360.0
            path = [(lat, lon + shift) for lat, lon in path[1:]]
        self._held_path += path

    def _crossed_clear(self) -> None:
        """A jump: there is no path, so the list of the last move is emptied."""
        self._crossed_gen += 1
        self._crossed_job = self._crossed_waiting = None
        self.crossed = []
        self._held_path = []

    def passed_distance_m(self) -> float:
        """The passed nearby distance: a share of the step, or a fixed distance (ANN-2, DP58)."""
        if self.settings["passed_nearby"] == "fixed":
            return float(self.settings["passed_fixed_m"])
        return self.world.step_m * self.settings["passed_percent"] / 100.0

    def _crossed_after(self, r: Response, path, leave_out=frozenset(), dinged: frozenset | None = None) -> Response:
        """After a move is described, the search along its path waits to be done in the
        background (architecture 7.5); the list is emptied until it is. While the group is closed
        and its earcon is off, nothing needs the list, so the search is kept, not done, until the
        group is opened (P4-T17bf, DP234): a run of taps is never slowed by it. leave_out names features the
        search leaves out, such as the road travelled along in network mode (P5-T2h). dinged, after a drive, names
        the points it dinged for: the search dings for any other point it finds, as the drive passed it too, and is
        wanted at once for that while the ding is on (P5-T6c)."""
        self._crossed_gen += 1
        self.crossed = []
        self._crossed_job = self._crossed_waiting = None
        path = [tuple(p) for p in path or ()]
        if len(path) < 2:
            return r
        job = {"gen": self._crossed_gen, "path": path, "passed_m": self.passed_distance_m(),
               "zoom_m": self.world.zoom_m, "layers": self.visible.shown_layers(self.world.zoom_m),
               "leave_out": frozenset(leave_out)}
        if dinged is not None:
            job["dinged"] = dinged
        if not (self._crossed_wanted() or (dinged is not None and self.earcon_on("ding"))):
            self._crossed_waiting = job
            return r
        self._crossed_job = job
        r.background = True
        return r

    def _crossed_wanted(self) -> bool:
        """Whether the search along a move's path is wanted at once: Passed over is open or the focus is in it, or
        its earcon is on, as the earcon and the heading's count need the list (DP234)."""
        return ("crossed" in self.panel_open or self.panel_at_group == "crossed"
                or self.earcon_on("crossed_added"))

    def crossed_waiting(self) -> bool:
        """Whether the last move's search is kept until Passed over is opened (DP234)."""
        return self._crossed_waiting is not None

    def crossed_due(self) -> bool:
        """Whether a search is waiting for the shell to start it, as after panel() with Passed over just opened."""
        return self._crossed_job is not None

    def crossed_job(self) -> dict | None:
        """The search waiting to be done, taken, or None. Call on the shell's own thread."""
        job, self._crossed_job = self._crossed_job, None
        if job is None and self._shape_job is not None:   # shape mode's measures (P6-T26), after any search
            job, self._shape_job = self._shape_job, None
        return job

    def crossed_search(self, job: dict, cancelled=None) -> list | None:
        """Search along the job's path. Safe on another thread: it only reads the store. Gives
        None when a newer move or jump has come since, or `cancelled` says to stop."""
        from mapcore.store.store import Cancelled

        if job.get("shape"):
            return self.shape_job_search(job, cancelled)
        zoom = job["zoom_m"]

        def stale() -> bool:
            return job["gen"] != self._crossed_gen or (cancelled is not None and cancelled())

        leave_out = job.get("leave_out", ())

        def accept(area) -> bool:
            return self.visible.big_enough(self.layers.get(area.layer), area.record, zoom) \
                and self._interval_ok(area.record) and area.id not in leave_out

        try:
            found = self.store.along_path(job["path"], job["passed_m"], layers=job["layers"], accept=accept,
                                          cancelled=stale, zoom_km=zoom / 1000.0)
        except Cancelled:
            return None
        return None if stale() else found

    def _crossed_steps(self, job: dict):
        """The search along the job's path as steps (Store.along_path_steps), for crossed_more."""
        if job.get("shape"):
            return self.shape_job_steps(job)
        zoom = job["zoom_m"]

        leave_out = job.get("leave_out", ())

        def accept(area) -> bool:
            return self.visible.big_enough(self.layers.get(area.layer), area.record, zoom) \
                and self._interval_ok(area.record) and area.id not in leave_out

        return self.store.along_path_steps(job["path"], job["passed_m"], layers=job["layers"], accept=accept,
                                           zoom_km=zoom / 1000.0)

    def crossed_more(self, budget_s: float = CROSSED_STEP_S) -> Response:
        """The web's search along a move's path, in parts (P4-T17bf, DP233): about budget_s of it, then back to the
        worker, which asks again only when no key is waiting. A response with background set means there is more
        to do; a move or a jump since makes the core drop the old search and start the new one. So a key pressed
        during a long search is answered after at most one part, as the desktop's thread is stopped."""
        if self._crossed_run is not None and (
                self._crossed_run[0]["gen"] != self._crossed_gen if not self._crossed_run[0].get("shape")
                else self.shape is None or self.shape.gen != self._crossed_run[0]["gen"]):
            self._crossed_run[1].close()
            self._crossed_run = None
        if self._crossed_run is None:
            job = self.crossed_job()
            if job is None:
                return Response()
            self._crossed_run = (job, self._crossed_steps(job))
        job, steps = self._crossed_run
        end = self.clock() + budget_s
        try:
            while True:
                next(steps)
                if self.clock() >= end:
                    return Response(background=True)
        except StopIteration as done:
            found = done.value
        except Exception:
            self._crossed_run = None   # a damaged pack tile must never stop the worker; the list stays empty
            if self._drive_search is job:
                self._drive_search = None
            raise
        self._crossed_run = None
        r = self.crossed_finish(job, found)
        r.background |= self._shape_job is not None   # shape mode's measures, waiting behind the search (P6-T26)
        return r

    def crossed_finish(self, job: dict, found: list | None) -> Response:
        """The search is done: the list replaces the last one, and the earcon says something
        was added, if it is switched on. Nothing is spoken (ANN-2). Call on the shell's thread.
        A drive's search for points of interest (P5-T6c) dings for each point it passed and adds it to the list; the
        search after a drive dings for the points the drive had not dinged for yet."""
        if job.get("shape"):
            r = self.shape_job_finish(job, found)
            r.background |= self._shape_job is not None or self._crossed_job is not None
            return r
        if job.get("drive"):
            return self._drive_ding_finish(job, found)
        if found is None or job["gen"] != self._crossed_gen:
            return Response()
        self.crossed = list(found)
        self._panel_cache = None
        r = Response(panel_stale=True, panel_later=True)   # the list waits for the keys to stop too (P4-T16b)
        if found and self.earcon_on("crossed_added"):
            r.earcon("crossed_added")
        if "dinged" in job and self.earcon_on("ding"):
            for c in found:
                if c.kind == "passed" and c.area.id not in job["dinged"]:
                    r.earcon("ding")
        return r

    def _drive_names_points(self) -> bool:
        """Whether points of interest passed while driving are named (P5-T13aa, DP294): the setting, on at first,
        and not with all sound muted, as the spatial voice is sound."""
        return bool(self.settings["drive_say_points"]) and not self.settings["mute"]

    def _drive_ding_finish(self, job: dict, found: list | None) -> Response:
        """A drive's search for points of interest is done (P5-T6c, NAV-14): a ding for each point not dinged for
        before in this drive, which goes into Passed over, and the search of the path driven meanwhile begins.
        With "Say points of interest while driving" on (P5-T13aa, DP294), the nearest of them is also named in the
        spatial voice from where it is now, such as "Post office" from the left; only the nearest, so at speed the
        words never fall behind."""
        if self._drive_search is job:
            self._drive_search = None
        if found is None or job["gen"] != self._crossed_gen or self.driving is None:
            return Response()
        r = Response()
        new = []
        for c in found:
            if c.kind != "passed" or c.area.id in self._drive_dinged:
                continue
            self._drive_dinged.add(c.area.id)
            self.crossed.append(c)
            new.append(c)
        if new:
            self._panel_cache = None
            r.panel_stale = r.panel_later = True
            if self.earcon_on("ding"):   # not if switched off since the search began
                for _c in new:
                    r.earcon("ding")
            if self._drive_names_points():
                w = self.world
                distance, bearing, nearest = min((geodesy.inverse(w.lat, w.lon, c.lat, c.lon)[:2] + (c,)
                                                  for c in new), key=lambda t: (t[0], t[2].area.id))
                if nearest.area.name:   # by the name Passed over gives it
                    r.voice = self._spatial_voice(nearest.area.name, bearing, distance, describer.facing(w) or 0.0)
                    self._label_out(r, nearest.area.name)
        return self._drive_ding_next(r)

    def crossed_now(self) -> Response:
        """The whole search at once, for tests."""
        job = self.crossed_job()
        if job is None:
            return Response()
        return self.crossed_finish(job, self.crossed_search(job))

    # The report dialog (P4-T17ba1): the rows in view, and its names read in the background, as the search along a
    # move's path is (crossed_job and the rest).
    def report_rows(self, start: int, count: int) -> list[dict]:
        """The report's rows from `start`, at most `count`: {"row", "id", "label"}. Only the rows in view are asked
        for, so a list of 30,000 never makes 30,000 labels."""
        return self._reports.rows(start, count)

    def report_position(self, row: int) -> str:
        """The chosen row's place in the list shown, such as "1 of 30,285"."""
        return self._reports.position(row)

    def report_names_job(self) -> dict | None:
        return self._reports.names_job()

    def report_names_read(self, job: dict, cancelled=None) -> list | None:
        return self._reports.names_read(job, cancelled)

    def report_names_finish(self, job: dict, names: list | None) -> Response:
        return self._reports.names_finish(job, names)

    def report_names_now(self) -> Response:
        return self._reports.names_now()

    def _layers_in_order(self, layer_ids) -> list:
        """The layers of these ids, in the catalogue's order; an id the catalogue does not know, last, by id."""
        known = {}
        for layer in self.layers.layers():
            if layer.id in layer_ids:
                known.setdefault(layer.id, layer)
        return list(known.values()) + [SimpleNamespace(id=i, name=i) for i in sorted(set(layer_ids) - set(known))]

    def _moved(self, **extra) -> Response:
        self.selected = None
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
        self.selected = None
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
            self.selected = None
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
        return Response(dialog={"kind": "input", "title": say("typing.bearing_title"),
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
        self.selected = None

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

    def _where_am_i(self, **_a) -> Response:
        """Space. In network mode, the junction you are at or the place along the link, as on arrival, then the place
        (P5-T2o, NAV-11): "Junction of Spring Road and Catherines Close. Spring Road continues ahead. Catherines Close
        on the right. Townhill Park, Southampton, Hampshire." """
        self.areas = self._here()
        said = self._network_here_said()
        if said is not None:
            return Response(panel_stale=True).speak(say("network.where", said=said, place=self._place_and_town()),
                                                    ASSERTIVE)
        return Response(panel_stale=True).speak(self._place_with_town(), ASSERTIVE)

    def _position(self, **_a) -> Response:
        """P (P6-T10, DP314, INF-1): where you are within an area. The area is the current feature, when it is an
        area; otherwise, as in network mode on a road, the smallest area you are in. "3.2 kilometres north-west of the
        centre of Jefferson County. Nearest edge 80 metres north." The centre is the one Enter goes to (centre_of);
        the nearest edge is the nearest point of the area's border or coast, on its real shape, as Nearby measures.
        Outside the area, after Enter on one whose centre is outside it: "Outside Jefferson County. Nearest edge ...".
        Said by the screen reader, as Space is, whatever the verbosity."""
        self.areas = self._here()
        text = self._position_in_area()
        road = self._position_on_road()
        if road is not None:   # P6-T22: on a road, railway or river, the line first
            text = say("position.road_with_area", road=road, area=text)
        return Response().speak(text, ASSERTIVE)

    def _position_in_area(self) -> str:
        """What P says of where you are within the area (P6-T10)."""
        area = self._position_area()
        if area is None:
            return say("position.none")
        w = self.world
        name = words.name_after_of(area.name)
        units = self._units()
        edge = self.store.measure(area, w.lat, w.lon, border=True)
        # Inside by the exact test "where am I" uses: Store.measure's own "inside" comes from the part of the shape
        # nearest you, which can be another tile's, and says outside where you are not.
        inside = any(a.id == area.id for a in self.store.at(w.lat, w.lon))
        if not inside:
            where = say("position.outside", name=area.name)
        else:
            distance, bearing, _ = geodesy.inverse(*centre_of(area.record), w.lat, w.lon)
            if distance <= self._position_centre_m(area):
                where = say("position.centre", name=name)
            else:
                where = say("position.from_centre", name=name, distance=words.distance_text(distance, units),
                            direction=words.direction_text(bearing, self.settings["bearing"]))
        if edge is None:
            return where
        edge_said = say("position.edge", distance=words.distance_text(edge.distance_m, units),
                        direction=words.direction_text(edge.bearing_deg, self.settings["bearing"],
                                                       describer.words_facing(w, self.settings)))
        return say("position.with_edge", where=where, edge=edge_said)

    def _position_on_road(self) -> str | None:
        """P on a road, a railway or a river (P6-T22, DP315, INF-1): in network mode on one, or outside it on the
        current feature when it is a line of the network you are on, as after choosing a road and jumping to it.
        "On the M3. Junction 3, 1.2 kilometres east. Junction 2, 3 kilometres west." At a junction, it is said first:
        "On Spring Road. Junction of Spring Road and Catherines Close, here. ...". Each way along the line, the next
        junction with a choice, as network mode finds it, by how far along the line it is and the direction to it;
        nearest first. Junctions are named as network mode names them: a motorway junction by its number and name,
        another by its roads, the end of a road as a dead end. None elsewhere, and on a border or the coast."""
        w, nets = self.world, self.store.network
        state = w.network
        feature = self.current_feature
        junction = None
        if state is not None:
            if state.network_type not in TRAVELLED_BY_FEATURE:
                return None
            classes = state.classes
            place = self._network_place()
            if place is None:
                return None
            what, it = place
            if what == "junction":
                junction, link, along = it, None, 0.0
            else:
                link, along = it, state.along_m
        else:
            if feature is None or self._geometry(feature) != "line" or not nets.types_at(w.lat, w.lon):
                return None
            found = network_mode.entry(nets, feature, w.lat, w.lon, False)
            if found is None or found.network_type not in TRAVELLED_BY_FEATURE:
                return None
            classes, link, along = found.classes, found.on.link, found.on.along_m
            here = network_mode.junction_here(nets, found.on, classes)
            if here is not None:
                junction = here[0]
        road_id = feature.id if feature is not None else (link.feature if link is not None else None)
        if junction is not None:
            ends = network_mode.choices(junction, classes)
            own = [e for e in ends if road_id is not None and e.link.feature == road_id]
            starts = [(e.link, 0.0 if e.at_start else e.link.length_m, e.at_start) for e in (own or ends)]
            link = link or (own or ends or [None])[0]
            link = getattr(link, "link", link)
        else:
            starts = [(link, along, True), (link, along, False)]
        if link is None:
            return None
        if feature is not None and feature.id == link.feature:
            name = str(feature.name or self._link_name(link))
        else:
            name = self._link_name(link)
        said = [say("position.road", name=words.name_after_at(name))]
        if junction is not None:
            said.append(say("position.road_at", junction=words.sentence_start(self._junction_words(junction, classes))))
        units, style, facing = self._units(), self.settings["bearing"], describer.words_facing(w, self.settings)
        ways, seen = [], []   # a list: two or three ids, compared as they are
        for start_link, start_along, forwards in starts:
            go = network_mode.ahead(nets, start_link, start_along, forwards, classes)
            if go.junction is None or go.junction.id in seen \
                    or (junction is not None and go.junction.id == junction.id):
                continue
            seen.append(go.junction.id)
            _d, bearing, _ = geodesy.inverse(w.lat, w.lon, go.junction.lat, go.junction.lon)
            ways.append((go.distance_m, say("position.road_way",
                                            junction=words.sentence_start(self._junction_words(go.junction, classes)),
                                            distance=words.distance_text(go.distance_m, units),
                                            direction=words.direction_text(bearing, style, facing))))
        said += [text for _m, text in sorted(ways, key=lambda x: x[0])]
        return " ".join(said)

    def _position_area(self):
        """The area P is about: the current feature, when it is an area; otherwise the smallest area here, leaving
        out land in no parish, as Within does. None where there is none."""
        current = self.current_feature
        if current is not None and self._geometry(current) == "area":
            return current
        areas = [a for a in self.areas if self._geometry(a) == "area" and not _unparished(a.id)]
        return min(areas, key=lambda a: getattr(a, "area_km2", 0.0)) if areas else None

    @staticmethod
    def _position_centre_m(area) -> float:
        """How near its centre P says "At the centre of" an area: within 2 percent of its width or height, whichever
        is more, and never more than 500 metres (P6-T10)."""
        bbox = area.record.get("bbox")
        if not bbox:
            return 0.0
        return min(POSITION_CENTRE_MAX_M, POSITION_CENTRE_SHARE * max(geodesy.box_size_m(bbox)))

    # Reference areas (P6-T12, DP311; INF-1, PLT-5, ACC-7) ----------------------------------------------------------

    def _reference_sorted(self, items=None) -> list[dict]:
        """The reference areas smallest first, as the dialog lists them."""
        return sorted(self.settings.reference_areas if items is None else items, key=lambda r: (r["km2"], r["name"]))

    def _reference_add(self, **_a) -> Response:
        """Shift+R: the area P is about, the current feature when it is an area, otherwise the smallest area here,
        goes into the reference areas, kept with your settings with its name, size and feature identifier. On one
        already there, it says so and changes nothing."""
        self.areas = self._here()
        area = self._position_area()
        if area is None or not getattr(area, "area_km2", 0):
            return Response().earcon("blocked").speak(say("reference.none"), ASSERTIVE)
        if any(r["id"] == area.id for r in self.settings.reference_areas):
            return Response().speak(say("reference.already", name=area.name), ASSERTIVE)
        self.settings.reference_areas = self._reference_sorted(
            self.settings.reference_areas + [{"id": area.id, "name": area.name, "km2": float(area.area_km2)}])
        return Response(settings_changed=True, details_stale=True).speak(
            say("reference.added", name=area.name, size=words.area_text(area.area_km2, self._units())), ASSERTIVE)

    def _centre_lines(self, rec: dict) -> list[str]:
        """Details' named centre and admin centre (P6-T13c, DP313), where the pack holds them: each with its name, or
        its coordinates, and its distance and direction from where you are, as Nearby says them."""
        w, out = self.world, []
        for key in ("named_centre", "admin_centre"):
            member = rec.get(key) or {}
            point = member.get("point")
            if not point:
                continue
            lon, lat = point
            name = member.get("name") or words.coordinates_text(lat, lon, self.settings["coordinates"])
            distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, lon)
            if distance < HERE_M:
                out.append(say(f"details.{key}_here", name=name))
            else:
                out.append(say(f"details.{key}", name=name, distance=words.distance_text(distance, self._units()),
                               direction=words.direction_text(bearing, self.settings["bearing"],
                                                              describer.words_facing(w, self.settings))))
        return out

    def _reference_compared(self, area) -> str | None:
        """Details' comparison (DP311): the area's size against the reference area whose size is nearest to it, by
        how many times one is the other, never itself: "About a quarter the size of Hampshire." None with no other
        reference area, or for an area with no size."""
        km2 = getattr(area, "area_km2", 0) or 0
        others = [r for r in self.settings.reference_areas if r["id"] != area.id]
        if km2 <= 0 or not others:
            return None
        nearest = min(others, key=lambda r: abs(math.log(km2 / r["km2"])))
        return say("reference.compare", ratio=words.size_ratio_text(km2 / nearest["km2"]),
                   name=words.name_after_of(nearest["name"]))

    def _reference_open(self, **_a) -> Response:
        """Ctrl+Shift+R: the Reference areas dialog, a list smallest first with Remove, OK and Cancel. Remove changes
        a copy (the draft); OK keeps it (reference.apply), and Cancel runs nothing, so nothing has changed."""
        self._reference_draft: list[dict] | None = [dict(r) for r in self._reference_sorted()]
        words_ = {k: say(f"reference.{k}") for k in ("list", "remove")} | {"ok": say("ui.ok"), "cancel": say("ui.cancel")}
        return Response(dialog={"kind": "reference_areas", "title": say("reference.title"),
                                "help": say("reference.help"), "words": words_, "remove": "reference.remove",
                                "apply": "reference.apply", "listing": self._reference_listing(0)})

    def _reference_listing(self, current: int) -> dict:
        """The draft as the dialog lists it: each "Isle of Wight, 380 square kilometres", or one line saying there
        are none, which Remove cannot be pressed on."""
        draft = getattr(self, "_reference_draft", None) or []
        if not draft:
            return {"items": [{"id": "", "label": say("reference.empty"), "removable": False}], "current": 0}
        items = [{"id": r["id"], "removable": True,
                  "label": say("reference.item", name=r["name"], size=words.area_text(r["km2"], self._units()))}
                 for r in draft]
        return {"items": items, "current": max(0, min(current, len(items) - 1))}

    def _reference_remove(self, index: int = -1, **_a) -> Response:
        """Remove: the reference area at this place in the list, from the draft. The list then stands on the next, or
        the one before the last. On the line saying there are none, or nothing, it does nothing."""
        draft = getattr(self, "_reference_draft", None)
        if not draft or not 0 <= index < len(draft):
            return Response()
        gone = draft.pop(index)
        return Response(reference_areas=self._reference_listing(index)).speak(
            say("reference.removed", name=gone["name"]), ASSERTIVE)

    def _reference_apply(self, **_a) -> Response:
        """OK: the draft becomes your reference areas. Nothing changed says nothing and saves nothing."""
        draft = getattr(self, "_reference_draft", None)
        self._reference_draft = None
        if draft is None or draft == self._reference_sorted():
            return Response()
        self.settings.reference_areas = draft
        return Response(settings_changed=True, details_stale=True)

    def _place_with_town(self) -> str:
        """The place as Space says it: "Near Winchester. Hampshire, England, ..." when a town is near. Space and
        Go to say it; a step says it only when it changes (P3-T28p, P4-T14b, P4-T17am). A current line or place
        you are at comes first, as Within lists it first: "River Itchen, here. Near Winchester. Hampshire, ..." (P4-T14d, the PO's note on
        checklist step 3.3). It is the most exact thing about where you are, and the PO asked that Space start
        with it; a town it is itself is not named again as near."""
        here = self.current_bookmark or self._current_here()   # a current bookmark: you are at it (P4-T8d)
        place = self._place_and_town([here.name] if here is not None else [])
        if here is not None:
            place = say("place.current_here", name=here.name, place=place)
        return place

    def _place_and_town(self, also_said=()) -> str:
        """The areas here, after At, On or Near when there is one (P6-T21): "Near Winchester. Hampshire, ..."."""
        place = self._place_text()
        spot = self._at_on_near(list(also_said))
        if spot is not None:
            place = describer.spot_text(spot, place)
        return place

    def _current_here(self):
        """The current feature when it is a line or a place you are at, under HERE_M from its nearest point, as
        Within says "River Itchen, here" (P3-T29h); otherwise None."""
        current = self.current_feature
        if current is None or self._geometry(current) == "area":
            return None
        distance, _bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, *self._nearest_point_of(current))
        return current if distance < HERE_M else None

    def _at_on_near(self, also_said=(), areas=None):
        """At, On or Near (P6-T21, DP315, LOC-5), by describer.at_on_near's rule, or None: from the visible points
        and lines only, those in a layer that is on, inside its scale range and drawn at this scale (DP160). Lines of
        latitude and longitude and bookmarks are never named. None in network mode, as what is said there names the
        roads or rivers you are on and at, and the points beside them (P5-T2o, P5-T13t); P says the road (P6-T22). The
        current feature said as "here", and a current bookmark, are not said again. `areas` are the areas here, when
        not yet self.areas."""
        w = self.world
        if w.network is not None:
            return None
        zoom = w.zoom_m
        shown = self.visible.shown_layers(zoom)
        widest, geometry = {}, {}
        for layer in self.layers.layers():
            if layer.id in shown and layer.geometry in ("point", "line") and not layer.own \
                    and layer.group != "Graticule":
                widest.setdefault(layer.id, layer.max_zoom_m)
                geometry.setdefault(layer.id, layer.geometry)
        if not widest:
            return None
        near_m = describer.NEAR_SHARE * zoom
        def accept(a) -> bool:
            return self.visible.big_enough(self.layers.get(a.layer), a.record, zoom) and self._interval_ok(a.record)

        nears = self.store.nearby(w.lat, w.lon, near_m, limit=AT_ON_NEAR_LIMIT, layers=frozenset(widest),
                                  shown_m=zoom, zoom_km=zoom / 1000.0, accept=accept)
        # From a near distance of NEAR_COARSE_M (a scale of 250 km) the search measures on the drawing's shapes, up to
        # a two-thousandth of the distance off (P4-T3h). The lines it finds close to On's reach are measured again
        # within that reach, where the shapes are exact.
        on_m = max(ON_LINE_M, describer.ON_SHARE * w.step_m)
        lines = frozenset(k for k, g in geometry.items() if g == "line")
        if lines and near_m >= NEAR_COARSE_M and any(n.area.layer in lines and n.distance_m < on_m + ON_AGAIN_M
                                                     for n in nears):
            ons = self.store.nearby(w.lat, w.lon, on_m, limit=AT_ON_NEAR_LIMIT, layers=lines, shown_m=zoom,
                                    zoom_km=zoom / 1000.0, accept=accept)
            again = {n.area.id: n for n in ons}
            nears = [again.get(n.area.id, n) for n in nears] + [n for n in ons if n.area.id not in
                                                                 {m.area.id for m in nears}]
        leave_out = {getattr(f, "id", None) for f in (self.current_bookmark, self._current_here()) if f is not None}
        said = self._said(self.areas if areas is None else areas)
        return describer.at_on_near(nears, lambda a: geometry.get(a.layer), widest.get, on_m=on_m, near_m=near_m,
                                    leave_out=leave_out, said_names=[a.name for a in said] + list(also_said))

    def _coordinates(self, **_a) -> Response:
        return Response().speak(words.coordinates_text(self.world.lat, self.world.lon, self.settings["coordinates"],
                                                       self._coordinate_step()), ASSERTIVE)

    def _coordinate_step(self) -> float | None:
        """The step the coordinates are rounded to, or None for every place (the setting)."""
        return self.world.step_m if self.settings["coordinate_places"] == "step" else None

    def _heading(self, **_a) -> Response:
        return Response().speak(describer.heading_report(self.world, self._units()), ASSERTIVE)

    def status_text(self) -> str:
        """The status line under the map (P3-T18a): what C and H say, in one line."""
        coordinates = words.coordinates_text(self.world.lat, self.world.lon, self.settings["coordinates"],
                                             self._coordinate_step())
        line = say("status.line", coordinates=coordinates, heading=describer.heading_report(self.world, self._units()))
        if self.current_layer is not None and self._area_of_layer_here() is None:   # P3-T24b, DP202
            layer = self.layers.get(self.current_layer)
            line = say("status.layer_none", line=line, layer=layer.name if layer else self.current_layer)
        if self.drawing_trimmed or self.bookmarks_trimmed:   # the drawing's limit left some out (P3-T24a, DP202)
            key = ("status.trimmed_both" if self.bookmarks_trimmed else "status.trimmed") if self.drawing_trimmed                 else "status.trimmed_bookmarks"
            line = say(key, line=line)
        return line

    def controls(self) -> dict:
        """The status line and the buttons for the shells (P3-T18): whether they show, the line,
        and each button's command and label. The buttons send the commands the keys send (AD-3)."""
        c = say("controls")
        state = {"cardinal": "facing", "free": "facing"}.get(self.moving_state(), self.moving_state())
        return {"show": bool(self.settings["show_controls"]), "status": self.status_text(), "group": c["group"],
                "status_name": c["status"], "buttons": [{"name": n, "label": t, "tooltip": self._button_tooltip(n, t, c)}
                            for n, t in c["labels"][state].items()]}

    def _button_tooltip(self, name: str, label: str, c: dict) -> str:
        """The two zoom buttons say the scale each goes to (DP245); the others have no tooltip."""
        if name not in ("zoom.in", "zoom.out"):
            return ""
        w = self.world
        i = w.zoom_index + (-1 if name == "zoom.in" else 1)
        if not 0 <= i < len(w.zoom_list):
            return c["tooltip_zoom_end"].format(label=label, end=c["tooltip_end_in" if name == "zoom.in" else "tooltip_end_out"])
        return c["tooltip_zoom"].format(label=label, scale=words.distance_text(w.zoom_list[i], self._units()))

    def _visible(self, **_a) -> Response:
        """The size of the visible map, across and up and down the window (DP99).
        Measured along the ground through the centre; never more than the hemisphere."""
        width, height = self.map_size
        from mapcore.render import globe

        radius = globe._radius(self._view_scale(width, height), width, height)

        def across(pixels: float) -> float:
            return 2 * math.asin(min(1.0, pixels / 2 / radius)) * geodesy.R_MEAN_M

        units = self._units()
        return Response().speak(say("visible.area", width=words.distance_text(across(width), units),
                                    height=words.distance_text(across(height), units)), ASSERTIVE)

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
        groups = [group] if group else registry.panel_groups()
        spot = next((self._spots[(g, item)] for g in groups if (g, item) in self._spots), None)
        if spot is None:   # a group heading: nothing is said or done (the PO, 10 November 2026)
            return Response()
        area, lat, lon = spot[:3]
        sound, voice = self._heard_from(area, lat, lon)
        r = Response(sounds=[sound], voice=voice)
        return self._label_out(r, voice["text"])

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

    def _panel_spot(self, item: str | None, group: str | None, nearest: bool = False):
        """The item focused in the Information panel (or the one given), as (group, area, lat, lon, point): where
        Enter goes for it, and whether that is one point the item is about, such as an end of a shared border. None
        for a group heading. nearest keeps the point an item is heard from where it is gone to elsewhere."""
        self.panel()   # the items' places are kept as the panel is made
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        groups = [group] if group else registry.panel_groups()
        found = next(((g, self._spots[(g, item)]) for g in groups if (g, item) in self._spots), None)
        if found is None:
            return None
        group, (area, lat, lon, *point) = found
        if len(point) == 3 and not nearest:   # heard from one point, gone to another: a stretch of coast's half way (P3-T30b)
            lat, lon = point[1], point[2]
        return group, area, lat, lon, bool(point)

    def _panel_go(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Enter on an item of the Information panel: go there, as a jump, so Alt+comma comes back
        (P2-T17k, INF-10, DP155). A point goes to the point; an area to its centre (centre_of), the
        one Within's distance is measured to (P4-T17ad); a line to the place its item is about, the
        nearest point or where it was crossed. The focus stays in the panel, on the heading of the
        group the item was in, as the group's items change with the place (P4-T14e)."""
        if self.shape is not None:   # shape mode's panel (P6-T26)
            chosen = item or (self.panel_item if self.panel_on_item else None) or ""
            if is_report_line(chosen):   # the rest of a level of the Show group's tree (P6-T35)
                return self._reports.open(item=chosen)
            return self._shape_panel_go(chosen) if chosen.startswith("shape:") else Response()
        if is_report_line(item or (self.panel_item if self.panel_on_item else None)):   # P4-T17ba1, DP227
            return self._reports.open(item=item or self.panel_item)
        item_id = item or (self.panel_item if self.panel_on_item else None) or ""
        # A stretch of coast is gone to at its nearest point, on the coast, not half way along (P5-T2d).
        found = self._panel_spot(item, group, nearest=item_id.startswith("stretch:"))
        if found is None:   # a group heading: nothing is said or done (the PO, 10 November 2026)
            return Response()
        group, area, lat, lon, point = found
        focus = self._heading_focus(group, item or self.panel_item)
        if isinstance(area, bookmarks_mod.Spot):   # a bookmark: its point (P4-T8c)
            r = self._go_to_bookmark(area)
            r.focus = focus
            return r
        was = self.world.network.network_type if self.world.network is not None else None
        if item_id.startswith("border:"):   # the nearest point of a neighbour's border (P5-T2d, DP274)
            r = self._go_to_border(area, lat, lon)
        elif item_id.startswith("stretch:"):
            r = self._go_to_coast(item_id, lat, lon)
        # A point of a line, such as a crossing, makes its line the current feature, as Enter on any other item of
        # a line does (P4-T14d, the PO's notes on checklist steps 6.5 and 7.4). A point about an area, such as an
        # end of a shared border, leaves the current feature as it is there.
        elif point and self._geometry(area) == "area":
            r = self._jump_to_point(area, lat, lon)
        else:
            r = self._go_to_item(area, lat, lon)
        if was is not None and self._network_left:   # onto another line of the same network: stay in it (DP283)
            r = self._network_stay(r, was)
        r.focus = focus   # the item's nearest heading (P4-T14e, P4-T17u)
        return r

    def _onto_network(self, feature, lat: float, lon: float, area: bool, coast: bool = False) -> tuple[float, float]:
        """The point on the network's own line nearest to (lat, lon), for a line or an area's border or the coast,
        so N can enter network mode there (P5-T2d, DP274): the item's place is measured on the map's drawing, which
        can be a little off the real line, or more at a wide scale. Where no network has the line within SNAP_M,
        the place is kept."""
        nets = self.store.network
        if not nets.types_at(lat, lon):
            return lat, lon
        found = network_mode.entry(nets, feature, lat, lon, area, within_m=network_mode.SNAP_M, coast=coast)
        return (found.on.lat, found.on.lon) if found is not None else (lat, lon)

    def _border_point(self, area) -> tuple[float, float, float, float] | None:
        """The nearest point of an area's border from where you are, on its own border's line in the network where
        there is one: (lat, lon, distance, bearing), or None where its shape is not found (P5-T2d)."""
        w = self.world
        near = self.store.measure(area, w.lat, w.lon, border=True)
        if near is None:
            return None
        lat, lon = self._onto_network(area, near.lat, near.lon, True)
        distance, bearing, _ = geodesy.inverse(w.lat, w.lon, lat, lon)
        return lat, lon, distance, bearing

    def _its_border_item(self, area, heading) -> list[dict]:
        """A neighbour's first item when it is opened in Bordering (P5-T2d, DP274): the nearest point of its border,
        "Its border, 23 miles east". Enter goes there and makes the neighbour current, so N goes round it."""
        found = self._border_point(area)
        if found is None:
            return []
        lat, lon, distance, _bearing = found
        key = "bordering.its_border_here" if distance < HERE_M else "bordering.its_border"
        return [self._point_item("bordering", area, f"border:{area.id}", key, lat, lon, heading)]

    def _go_to_border(self, area, lat: float, lon: float) -> Response:
        """Enter on a neighbour's "Its border": a jump to that point, the neighbour made current, so N enters network
        mode on its border among the borders of its layer (P5-T2d, DP274)."""
        r = self._jump(lat, lon)
        self.areas = self._here()
        self.set_current_feature(area.id)
        r.panel_stale = r.details_stale = True
        return r.speak(say("panel.border_gone", name=area.name, place=self._place_text()), ASSERTIVE)

    def _go_to_coast(self, item_id: str, lat: float, lon: float) -> Response:
        """Enter on a stretch of coast in Bordering: a jump to its nearest point, on the coast's own line where the
        network has it, with the land Bordering is about made current and the coast chosen, so N enters network mode
        on the coast (P5-T2d)."""
        land = self.store.feature(item_id[len("stretch:"):].rsplit(":", 1)[0])
        if land is not None:
            lat, lon = self._onto_network(land, lat, lon, True, coast=True)
        r = self._jump(lat, lon)
        self.areas = self._here()
        if land is not None:
            self.set_current_feature(land.id)
            self._coast_chosen = self._current
        r.panel_stale = r.details_stale = True
        return r.speak(say("panel.coast_gone", place=self._place_text()), ASSERTIVE)

    def _heading_focus(self, group: str, item: str | None) -> dict:
        """Where the focus goes after Enter on an item: the heading nearest above it, the subgroup's, such as Walks
        or a bookmark list's, or the group's own heading when the item is straight under the group (P4-T17u)."""
        focus = {"region": "panel", "group": group, "heading": True}
        shown = next((g for g in self.panel(open={group}) if g["id"] == group), None)

        def find(items, near):
            for i in items:
                if i["id"] == item:
                    return near
                found = find(i.get("children") or [], i["id"] if panel_table.is_heading(i["id"]) else near)
                if found is not None:
                    return found
            return None
        near = find(shown["items"], None) if shown and item else None
        if near:
            focus["item"] = near
        return focus

    def _go_to_bookmark(self, spot) -> Response:
        """Enter on a bookmark: a jump to its point, so Alt+comma comes back, then its name and the place there.
        It becomes the current feature (P4-T8d; USR-1, DP219 point 6), for Delete, Ctrl+Enter, Ctrl+X and Ctrl+C."""
        mark = self._bookmark_of_id(spot.id)
        r = self._jump(spot.lat, spot.lon)
        self.areas = self._here()
        self._current = None
        if mark is not None:
            self._current_bookmark = (mark, self.world.lat, self.world.lon)
        r.panel_stale = r.details_stale = True
        return r.speak(say("bookmarks_group.gone", name=spot.name, place=self._place_text()), ASSERTIVE)

    def _jump_to_point(self, area, lat: float, lon: float) -> Response:
        """Enter on an item about one point, such as an end of a shared border (P3-T24f): go to that point, as a
        jump, and say the place there. The current feature stays as it was there."""
        r = self._jump(lat, lon)
        self.areas = self._here()
        r.panel_stale = r.details_stale = True
        return r.speak(self._place_text(), ASSERTIVE)

    def _own_point(self, area, lat: float, lon: float) -> tuple[float, float]:
        """The point Enter goes to for an item's feature: a point or line, the item's place; an area, its centre
        (centre_of, P4-T17ad), as search and hierarchy mode use: the centre of its bounding box can be outside it, as for the
        Moselle condominium, a long strip of river (P3-T19g, checklist 13.2)."""
        layer = self.layers.get(area.layer)
        if (layer is None or layer.geometry == "area") and area.record.get("bbox"):
            return self._point_of(area)
        return lat, lon

    def _go_to_item(self, area, lat: float, lon: float) -> Response:
        """Go to an item's feature as a jump: a point or line to the item's place, an area to its own point. It
        becomes the current feature, as after search or hierarchy mode, and its name is said before the place
        there, so Enter on Winchester says "Winchester", not only "Hampshire" (P3-T19a, LOC-4)."""
        lat, lon = self._own_point(area, lat, lon)
        if self._geometry(area) == "line":   # onto the network's own line, ready for N (P5-T2d, DP274)
            lat, lon = self._onto_network(area, lat, lon, False)
        r = self._jump(lat, lon)
        self.areas = self._here()
        self.set_current_feature(area.id)
        r.panel_stale = r.details_stale = True
        place = self._place_text()
        text = place if self.areas and self.areas[0].id == area.id else say("panel.gone", name=area.name, place=place)
        return r.speak(text, ASSERTIVE)

    def _measure_start_set(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Ctrl+Shift+M on an item or bookmark of the Information panel: its own point, the one Enter goes to,
        becomes where Shift+M measures from (USR-4, DP214, R1 of P4-T17x). On a group heading, nothing."""
        found = self._panel_spot(item, group)
        if found is None:
            return Response()
        _group, area, lat, lon, point = found
        mark = None
        if isinstance(area, bookmarks_mod.Spot):
            mark = self._bookmark_of_id(area.id)
        elif not point:
            lat, lon = self._own_point(area, lat, lon)
        return self._start_measuring(area.name, lat, lon, mark)

    def _measure_start_here(self, **_a) -> Response:
        """Ctrl+Shift+M on the map: where you are becomes the measure start, named for the current bookmark or the
        current feature (P4-T17x, R1). Moving away from it, Shift+M on the map says where you are from it."""
        mark = self.current_bookmark
        feature = self.current_feature
        name = mark.name if mark is not None else (feature.name if feature is not None and feature.name else None)
        return self._start_measuring(name, self.world.lat, self.world.lon, None)

    def _start_measuring(self, name: str | None, lat: float, lon: float, mark) -> Response:
        """The measure start set, or ended by Ctrl+Shift+M a second time in the same place (P4-T17x, R1): then
        Shift+M measures from where you are again."""
        st = self._measure_start
        if st is not None and geodesy.inverse(st["lat"], st["lon"], lat, lon)[0] < HERE_M:
            self._measure_start = None
            return Response().speak(say("measure.end"), ASSERTIVE)
        self._measure_start = {"name": name, "lat": lat, "lon": lon, "mark": mark}
        return Response().speak(say("measure.start", name=name) if name else say("measure.start_here"), ASSERTIVE)

    def _start_name(self, name: str | None) -> str:
        return name if name else say("measure.the_start")

    def _measure_origin(self) -> tuple[float, float, str | None]:
        """Where Shift+M measures from: (lat, lon, the start's name, or None for where you are). A start that is
        a bookmark since deleted is dropped, and _measure_lost keeps its name to be said once."""
        st = self._measure_start
        if st is not None and st["mark"] is not None and self._bookmark_place(st["mark"]) is None:
            self._measure_start, self._measure_lost = None, st["name"]
            st = None
        if st is None:
            return self.world.lat, self.world.lon, None
        return st["lat"], st["lon"], self._start_name(st["name"])

    def _with_start(self, text: str, start: str | None) -> str:
        return say("measure.from_start", text=text, name=start) if start else text

    def _measure(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Shift+M, and when the start was a bookmark since deleted, said once first (P4-T9a). On the map, with a
        measure start, it is from the start to where you are (P4-T17x, R1); in the Information panel, or with no
        start, to the item or the current feature."""
        self._measure_lost = None
        self._measure_origin()
        lost, self._measure_lost = self._measure_lost, None
        if not item and self._pressed_in != "panel" and self._measure_start is not None:
            r = self._measure_to_you()
        else:
            r = self._measure_from(item, group)
        if lost:
            r.announcements.insert(0, {"text": say("measure.start_gone", name=lost), "channel": SPEECH,
                                       "priority": ASSERTIVE})
        return r

    def _measure_to_you(self) -> Response:
        """Shift+M on the map with a measure start: the distance and compass direction from the start to where you
        are, "4.3 kilometres south of High Street", or "High Street, here" at the start itself (P4-T17x, R1). The
        direction is from the start, so it is never from the way you face."""
        olat, olon, start = self._measure_origin()
        distance, bearing, _ = geodesy.inverse(olat, olon, self.world.lat, self.world.lon)
        if distance < HERE_M:
            return Response().speak(say("measure.at_start", name=start), ASSERTIVE)
        return Response().speak(say("measure.to_you", distance=words.distance_text(distance, self._units()),
                                    direction=words.direction_text(bearing, self.settings["bearing"]),
                                    name=start), ASSERTIVE)

    def _measure_from(self, item: str | None, group: str | None) -> Response:
        """Shift+M: the distance and bearing from where you are (or from the measure start, USR-4) to the item
        focused in the Information panel, else to the current feature (INF-3, P3-T7a). To its nearest point, or to
        its centre if the Units tab says so; inside an area, to its border. It never moves you."""
        self.panel()
        if not item and self.panel_on_item:
            item, group = self.panel_item, self.panel_group
        groups = [group] if group else registry.panel_groups()
        spot = next((self._spots[(g, item)] for g in groups if (g, item) in self._spots), None)
        w = self.world
        olat, olon, start = self._measure_origin()
        if spot is not None and len(spot) > 3:   # one point, such as an end of a shared border (P3-T24f)
            distance, bearing, _ = geodesy.inverse(olat, olon, spot[1], spot[2])
            if isinstance(spot[0], bookmarks_mod.Spot):   # a bookmark, said with its name (P4-T8c)
                if distance < HERE_M:
                    text = say("measure.bookmark_here", name=spot[0].name)
                else:
                    text = say("measure.bookmark", name=spot[0].name,
                               distance=words.distance_text(distance, self._units()),
                               direction=words.direction_text(bearing, self.settings["bearing"],
                                                              describer.words_facing(w, self.settings)))
                return Response().speak(self._with_start(text, start), ASSERTIVE)
            text = say("measure.point", distance=words.distance_text(distance, self._units()),
                       direction=words.direction_text(bearing, self.settings["bearing"],
                                                      describer.words_facing(w, self.settings)))
            return Response().speak(self._with_start(text, start), ASSERTIVE)
        area = spot[0] if spot else (self.store.feature(item) if item and not panel_table.is_heading(item) else None)
        if area is None and self.current_bookmark is not None:   # you are at it (P4-T8d)
            mark = self.current_bookmark
            if start is None:
                return Response().speak(say("measure.bookmark_here", name=mark.name), ASSERTIVE)
            distance, bearing, _ = geodesy.inverse(olat, olon, mark.lat, mark.lon)
            text = say("measure.bookmark_here", name=mark.name) if distance < HERE_M else say(
                "measure.bookmark", name=mark.name, distance=words.distance_text(distance, self._units()),
                direction=words.direction_text(bearing, self.settings["bearing"],
                                               describer.words_facing(w, self.settings)))
            return Response().speak(self._with_start(text, start), ASSERTIVE)
        if area is None:
            area = self.current_feature
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return self.measure_to(area)

    def _measure_along(self, **_a) -> Response:
        """Shift+N on the map: the distance along the line from the measure start to where you are (P5-T5b, INF-12),
        "1.4 kilometres along Spring Road from Buttercross.", by network_along.along(). The line is the one network
        mode is on, else the current feature where it is a line you are on, else the nearest line. Refused, with
        the blocked sound, with no measure start, off a line, or where the start is not on one continuous line."""
        self._measure_lost = None
        olat, olon, start = self._measure_origin()
        lost, self._measure_lost = self._measure_lost, None
        r = self._along_said(olat, olon, start)
        if lost:
            r.announcements.insert(0, {"text": say("measure.start_gone", name=lost), "channel": SPEECH,
                                       "priority": ASSERTIVE})
        return r

    def _along_said(self, olat: float, olon: float, start: str | None) -> Response:
        if start is None:
            return Response().earcon("blocked").speak(say("measure.along_no_start"), ASSERTIVE)
        w = self.world
        nets = self.store.network
        if not network_along.line_types(nets.types_at(w.lat, w.lon)):
            return Response().earcon("blocked").speak(say("network.none"), ASSERTIVE)
        types, prefer = None, None
        state = w.network
        if state is not None:   # the line network mode is on: the link you are on, or came along, or chose
            types = [state.network_type]
            way = state.link if state.link is not None else (state.came or state.chosen)
            lid = way if state.link is not None else (way.link if way is not None else None)
            if lid is not None:
                prefer = lambda k, lid=lid: network_mode.same_link(k.id, lid)
        else:
            feature = self.current_feature
            if feature is not None and self._geometry(feature) != "area":
                prefer = lambda k, fid=feature.id: k.feature == fid
        found = network_along.along(nets, olat, olon, w.lat, w.lon, types=types, prefer=prefer)
        if found.outcome == "not_on_line":
            return self._not_on_a_line()
        if found.outcome == "not_continuous":
            return Response().earcon("blocked").speak(say("measure.along_not_one_line"), ASSERTIVE)
        line = self._link_name(found.link)
        if found.outcome == "fork":
            return Response().earcon("blocked").speak(say("measure.along_fork", line=line), ASSERTIVE)
        if found.outcome == "here":
            return Response().speak(say("measure.at_start", name=start), ASSERTIVE)
        units = self._units()
        if found.outcome == "two_ways":
            return Response().speak(say("measure.along_two_ways", line=line, name=start,
                                        distance=words.distance_text(found.distance_m, units),
                                        other=words.distance_text(found.other_m, units)), ASSERTIVE)
        return Response().speak(say("measure.along", line=line, name=start,
                                    distance=words.distance_text(found.distance_m, units)), ASSERTIVE)

    def measure_to(self, area) -> Response:
        """Say the distance and bearing from here to a feature, without moving (INF-3, INF-8). Search
        results use this too (P3-T8b)."""
        w = self.world
        olat, olon, start = self._measure_origin()
        if self.settings["measure_to"] == "centre":
            lat, lon = self._spot_of(area)
            distance, bearing, _ = geodesy.inverse(olat, olon, lat, lon)
            key = "measure.centre"
        else:
            border = self._geometry(area) == "area"
            found = self.store.measure(area, olat, olon, border=border)
            if found is None:
                return Response().earcon("blocked").speak(say("measure.none", name=area.name), ASSERTIVE)
            distance, bearing = found.distance_m, found.bearing_deg
            key = "measure.border" if found.inside else "measure.item"
            if distance < 1.0:
                key = "measure.here"
        text = say(key, name=area.name, distance=words.distance_text(distance, self._units()),
                   direction=words.direction_text(bearing, self.settings["bearing"], describer.words_facing(w, self.settings)))
        return Response().speak(self._with_start(text, start), ASSERTIVE)

    # The bookmark dialog (P4-T8b; USR-1, DP219). Ctrl+Enter on the map bookmarks where you are, in the name of the
    # current feature (the smallest area here until another is made current); on an item of the Information panel,
    # the item's own point, the point Enter goes to, in the item's name. The dialog has a Name box, filled and
    # numbered, the feature and coordinates read-only, a list box of bookmark lists on the list used last, New
    # list, OK and Cancel. A new list is made only when OK is pressed, so Cancel leaves nothing behind.

    def _bookmark(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """Ctrl+Enter on an item: the dialog for the item's own point. On a group heading, nothing."""
        found = self._panel_spot(item, group)
        mark = self.current_bookmark
        if mark is not None and (found is None or self._bookmark_of_id(found[1].id) is mark):
            return self._bookmark_rename_dialog(mark)   # on a heading, or on the current bookmark itself (P4-T8d)
        if found is not None:
            own = self._bookmark_of_id(found[1].id)
            if own is not None:   # any bookmark in the group is renamed or moved, never bookmarked again (P4-T17v)
                return self._bookmark_rename_dialog(own)
        if found is None:
            return Response()
        _group, area, lat, lon, point = found
        if not point:
            lat, lon = self._own_point(area, lat, lon)
        return self._bookmark_dialog(lat, lon, area.name)

    def _bookmark_here(self, **_a) -> Response:
        """Ctrl+Enter on the map: the dialog for where you are; with a current bookmark, the dialog to rename it."""
        if self.current_bookmark is not None:
            return self._bookmark_rename_dialog(self.current_bookmark)
        place = self._network_place()
        if place is not None and place[0] == "junction" \
                and not network_mode.is_border(self.world.network.network_type):
            # In network mode the junction is the current place (P5-T2o): "Junction of Spring Road and Catherines
            # Close". A dead end is named by its road, as the current feature.
            name = self._junction_words(place[1], self.world.network.classes)
            if name != say("network.dead_end"):
                return self._bookmark_dialog(self.world.lat, self.world.lon, name)
        area = self.current_feature
        return self._bookmark_dialog(self.world.lat, self.world.lon, area.name if area else "")

    def _bookmark_dialog(self, lat: float, lon: float, feature: str) -> Response:
        self._bookmark_draft = {"lat": lat, "lon": lon, "feature": feature, "new": []}
        keys = ("name_label", "feature_label", "coordinates_label", "list_label", "new_list", "new_list_title",
                "new_list_label", "new_list_help")
        words_ = {k: say(f"bookmark.{k}") for k in keys} | {"ok": say("ui.ok"), "cancel": say("ui.cancel")}
        coordinates = words.coordinates_text(lat, lon, self.settings["coordinates"], self._coordinate_step())
        return Response(dialog={
            "kind": "bookmark", "title": say("bookmark.title"), "help": say("bookmark.help"), "words": words_,
            "name": self.bookmarks.unique_name(feature) if feature else "",
            "feature": feature or say("bookmark.feature_none"), "coordinates": coordinates,
            "lists": self._bookmark_lists(self.bookmarks.last_used),
            "new_list": "bookmark.new_list", "add": "bookmark.add"})

    def _bookmark_lists(self, current: int) -> dict:
        """The list box: every bookmark list, then the lists made in this dialog; one is chosen."""
        names = [l.name for l in self.bookmarks.lists] + self._bookmark_draft["new"]
        return {"items": names, "current": current}

    def _bookmark_new_list(self, text: str = "", **_a) -> Response:
        """New list: a name for it, added to the list box and chosen. Made for real only by OK."""
        d = getattr(self, "_bookmark_draft", None)
        if d is None:
            return Response().earcon("blocked")
        name = " ".join(str(text).split())
        if not name:
            return Response(error=say("bookmark.list_name_empty"))
        taken = [l.name for l in self.bookmarks.lists] + d["new"]
        if name.casefold() in {t.casefold() for t in taken}:
            return Response(error=say("bookmark.list_name_taken", name=name))
        d["new"].append(name)
        return Response(bookmark_lists=self._bookmark_lists(len(taken)))

    def _bookmark_add(self, text: str = "", list: int = -1, **_a) -> Response:
        """OK: the bookmark at the end of the chosen list, which becomes the list used last. Said once, as the
        focus goes back to the map or the item, which tell nothing of it."""
        d = getattr(self, "_bookmark_draft", None)
        if d is None:
            return Response().earcon("blocked")
        name = " ".join(str(text).split())
        if not name:
            return Response(error=say("bookmark.name_empty"))
        have = len(self.bookmarks.lists)
        li = int(list)
        if not 0 <= li < have + len(d["new"]):
            li = self.bookmarks.last_used
        if li >= have:
            li = self.bookmarks.new_list(d["new"][li - have])
        self.bookmarks.add(li, name, d["lat"], d["lon"], d["feature"])
        self._bookmark_draft = None
        r = Response().speak(say("bookmark.added", name=name, list=self.bookmarks.lists[li].name), ASSERTIVE)
        return self.bookmarks_changed(r)

    # A bookmark as the current feature (P4-T8d; USR-1, DP219 point 6, DP211 point 7). Enter on a bookmark in the
    # Bookmarks group makes it current (_go_to_bookmark). Then Delete deletes it after asking, Ctrl+Enter opens the
    # bookmark dialog to rename it or move it to another list, and Ctrl+X, Ctrl+C and Ctrl+V cut, copy and paste it
    # into a bookmark list. The keys are on the map and in the Information panel only, never global, so a text box
    # and Details' text keep them. Each change goes through bookmarks_changed(): the file is written and the group
    # filled again. A message is said after each key, as the focus does not move and nothing else tells it.

    def _no_current_bookmark(self) -> Response:
        return Response().earcon("blocked").speak(say("bookmark_current.none"), ASSERTIVE)

    def _bookmark_rename_dialog(self, mark) -> Response:
        """The bookmark dialog, to rename the current bookmark: Name filled with its name, the list box on its list.
        OK runs bookmark.rename; New list works as when bookmarking; Cancel changes nothing."""
        li, _bi = self._bookmark_place(mark)
        self._bookmark_draft = {"mark": mark, "new": []}
        keys = ("name_label", "feature_label", "coordinates_label", "list_label", "new_list", "new_list_title",
                "new_list_label", "new_list_help")
        words_ = {k: say(f"bookmark.{k}") for k in keys} | {"ok": say("ui.ok"), "cancel": say("ui.cancel")}
        coordinates = words.coordinates_text(mark.lat, mark.lon, self.settings["coordinates"], self._coordinate_step())
        return Response(dialog={
            "kind": "bookmark", "title": say("bookmark_current.rename_title"), "help": say("bookmark_current.rename_help"),
            "words": words_, "name": mark.name, "feature": mark.feature or say("bookmark.feature_none"),
            "coordinates": coordinates, "lists": self._bookmark_lists(li),
            "new_list": "bookmark.new_list", "add": "bookmark.rename"})

    def _bookmark_rename(self, text: str = "", list: int = -1, **_a) -> Response:
        """OK in the dialog to rename: the new name, and to the end of the chosen list if it is another. Said once,
        as the focus goes back to the map or the panel, which tell nothing of it. Nothing changed, nothing said."""
        d = getattr(self, "_bookmark_draft", None)
        mark = d.get("mark") if d else None
        place = self._bookmark_place(mark) if mark is not None else None
        if place is None:
            self._bookmark_draft = None
            return Response().earcon("blocked")
        name = " ".join(str(text).split())
        if not name:
            return Response(error=say("bookmark.name_empty"))
        old_li, bi = place
        have = len(self.bookmarks.lists)
        li = int(list)
        if not 0 <= li < have + len(d["new"]):
            li = old_li
        if li >= have:
            li = self.bookmarks.new_list(d["new"][li - have])
        self._bookmark_draft = None
        old = mark.name
        renamed, moved = name != old, li != old_li
        if not renamed and not moved:
            return Response()
        if renamed:
            self.bookmarks.rename(old_li, bi, name)
        if moved:
            self.bookmarks.move_to(old_li, bi, li, number=False)   # the name as typed
        list_name = self.bookmarks.lists[li].name
        text = say("bookmark_current.renamed_moved", old=old, name=name, list=list_name) if renamed and moved else (
            say("bookmark_current.renamed", old=old, name=name) if renamed else
            say("bookmark_current.moved", name=name, list=list_name))
        return self.bookmarks_changed(Response(details_stale=True).speak(text, ASSERTIVE))

    def _bookmark_target(self):
        """The bookmark Delete, Ctrl+X and Ctrl+C act on: the one the Information panel's focus is on in the
        Bookmarks group, when the key was pressed there; otherwise the current bookmark (P4-T17t)."""
        if self._pressed_in == "panel" and self.panel_group == "bookmarks" and self.panel_on_item:
            mark = self._bookmark_of_id(self.panel_item)
            if mark is not None:
                return mark
        return self.current_bookmark

    def _bookmark_delete_ask(self, **_a) -> Response:
        """Delete: a question, "Delete the bookmark Rome from Castles?", with Delete and Cancel, Cancel first, as
        Reset all settings asks. Cancel runs nothing and says nothing."""
        mark = self._bookmark_target()
        if mark is None:
            return self._no_current_bookmark()
        self._bookmark_deleting = mark
        li, _bi = self._bookmark_place(mark)
        return Response(dialog={
            "kind": "confirm", "title": say("bookmark_current.delete_title"),
            "text": say("bookmark_current.delete_question", name=mark.name, list=self.bookmarks.lists[li].name),
            "ok": say("bookmark_current.delete_ok"), "cancel": say("ui.cancel"), "submit": "bookmark.delete_confirm"})

    def _bookmark_delete(self, **_a) -> Response:
        """Delete in the question: the bookmark goes, and the current feature is again the usual rule's. Said, as
        nothing else tells it: "Deleted Rome." (P4-T14f's rule)."""
        mark, self._bookmark_deleting = self._bookmark_deleting, None
        place = self._bookmark_place(mark) if mark is not None else None
        if place is None:
            return Response().earcon("blocked")
        self.bookmarks.delete(*place)
        if self._current_bookmark is not None and self._current_bookmark[0] is mark:
            self._current_bookmark = None
        r = Response(redraw=True, panel_stale=True, details_stale=True)
        return self.bookmarks_changed(r.speak(say("bookmark_current.deleted", name=mark.name), ASSERTIVE))

    def _bookmark_clip_set(self, how: str) -> Response:
        """Ctrl+C keeps a copy of the bookmark, Ctrl+X the bookmark itself, to move it, until Ctrl+V."""
        mark = self._bookmark_target()
        if mark is None:
            return self._no_current_bookmark()
        if how == "copy":
            self._bookmark_clip = ("copy", copy.copy(mark))
            return Response().speak(say("bookmark_current.copied", name=mark.name), ASSERTIVE)
        self._bookmark_clip = ("cut", mark)
        return Response().speak(say("bookmark_current.cut"), ASSERTIVE)

    def _bookmark_list_focused(self) -> int | None:
        """The bookmark list the Information panel's focus is in: on a list's heading or on a bookmark in it."""
        if self.panel_group != "bookmarks" or not self.panel_on_item or not self.panel_item:
            return None
        parts = str(self.panel_item).split(":")
        try:
            if parts[0] == "bookmark" and len(parts) == 3:
                li = int(parts[1])
            elif str(self.panel_item).startswith(panel_table.HEADING_PREFIX + "bookmarks:"):
                li = int(parts[-1])
            else:
                return None
        except ValueError:
            return None
        return li if 0 <= li < len(self.bookmarks.lists) else None

    def _bookmark_paste(self, li: int | None) -> Response:
        """Ctrl+V on a bookmark list in the Bookmarks group, or on a bookmark in it: a copy goes to the end of that
        list, as a new bookmark numbered if its name is used (Rome_1), and can be pasted again; a cut bookmark
        moves there, once. Anywhere else, where to paste."""
        clip = self._bookmark_clip
        if clip is not None and clip[0] == "cut" and self._bookmark_place(clip[1]) is None:
            clip = self._bookmark_clip = None   # deleted since it was cut
        if clip is None:
            return Response().earcon("blocked").speak(say("bookmark_current.paste_nothing"), ASSERTIVE)
        if li is None:
            key = registry.key_text(registry.key_of(registry.by_name("panel.bookmarks"), self.keys()), self.system)
            return Response().earcon("blocked").speak(say("bookmark_current.paste_where", key=key), ASSERTIVE)
        how, mark = clip
        target = self.bookmarks.lists[li]
        if how == "copy":
            name = self.bookmarks.unique_name(mark.name)
            self.bookmarks.add(li, name, mark.lat, mark.lon, mark.feature, mark.note)
        else:
            old_li, bi = self._bookmark_place(mark)
            if old_li == li:
                return Response().speak(say("bookmark_current.already_there", name=mark.name, list=target.name),
                                        ASSERTIVE)
            self.bookmarks.move_to(old_li, bi, li)
            self._bookmark_clip, name = None, mark.name
        r = Response(redraw=True, panel_stale=True, details_stale=True)
        return self.bookmarks_changed(r.speak(say("bookmark_current.pasted", name=name, list=target.name), ASSERTIVE))

    # Hierarchy mode (P3-T6a; NAV-4, NAV-11, LOC-4, DP77, architecture 7.6) ---------------------------
    # The arrow keys move between features: Up to the area that holds the current feature, Down into what
    # it holds, Left and Right round its neighbours. Each move is a jump to the feature's own point, zoomed
    # to fit it, so Alt+comma comes back with the zoom as it was.

    def _mode_toggle(self, **_a) -> Response:
        """M: stepping or hierarchy mode, and back (NAV-11, the PO's key list). Neither moves you. Entering
        hierarchy mode names the current feature, the smallest area here at first."""
        w = self.world
        if w.network is not None:   # M leaves network mode too, as N does (DP283)
            return self._network_leave(Response(panel_stale=True, details_stale=True, settings_changed=True))
        w.movement_mode = "stepping" if w.movement_mode == "hierarchy" else "hierarchy"
        self._across = None
        r = Response(panel_stale=True, settings_changed=True)
        if w.movement_mode == "stepping":
            return r.speak(say("hierarchy.stepping"), ASSERTIVE)
        current = self.current_feature
        return r.speak(say("hierarchy.on", name=current.name) if current else say("hierarchy.on_nothing"), ASSERTIVE)

    def _hierarchy_key(self, direction: str, held: bool) -> Response:
        if held:   # a held arrow does not repeat in hierarchy mode: each move is a jump
            return Response()
        if self.current_feature is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return {"north": self._hierarchy_up, "south": self._hierarchy_down,
                "west": lambda: self._hierarchy_across(-1), "east": lambda: self._hierarchy_across(+1)}[direction]()

    def _parents(self, feature) -> list:
        """The next areas up from a feature (NAV-4): of the areas that hold it fully, from layers that are on,
        those holding none of the others. One is the way up; two or more, neither inside the other, are the
        ambiguous up. Areas that are the same land as the feature are not its parents (DP71), and of two
        parents that are the same land only the first is kept."""
        rel = self.store.relationships(feature.id)
        same = set(rel.get("same", ()))
        parents = [a for a in (self.store.feature(i) for i in rel.get("in", ()) if i not in same)
                   if a is not None and self._layer_on(a)]
        holders: set = set()
        for a in parents:
            holders.update(self.store.relationships(a.id).get("in", ()))
        out, seen = [], set()
        for a in parents:
            if a.id in holders or a.id in seen:
                continue
            out.append(a)
            seen.update(self.store.relationships(a.id).get("same", ()))
        return out

    def _hierarchy_up(self) -> Response:
        current = self.current_feature
        parents = self._parents(current)
        if not parents:
            return Response().earcon("blocked").speak(say("hierarchy.top", name=current.name), ASSERTIVE)
        if len(parents) == 1:
            return self._hierarchy_go(parents[0], parents[0].name)
        r = self._choose(say("hierarchy.up_title", name=current.name), say("hierarchy.up_help", name=current.name),
                         [say("hierarchy.choice", name=p.name, type=self._type_text(p)) for p in parents],
                         [("feature", p.id) for p in parents])
        return r.earcon("ambiguous_up")

    def _hierarchy_down(self) -> Response:
        """Down: the kinds of visible feature inside the current one, each with its count, the same list as
        Contains (INF-4); then, once a kind is chosen, its features."""
        current = self.current_feature
        kinds = self._contained(current)
        if not kinds:
            return Response().earcon("blocked").speak(say("contains.none", name=current.name), ASSERTIVE)
        # Only the counts are said now; a kind's items are made when it is chosen, so Down from Europe does not
        # make tens of thousands of items to list 41 countries (P3-T20b). Each is measured already (P3-T29c).
        self._down = {"name": current.name, "id": current.id,
                      "kinds": {k: (self.layers.get(k).name, nears) for k, nears in kinds.items()}}
        # Each line says what it counts: those shown at this zoom, and all inside, from the stored counts, when
        # the size rule leaves some out (P3-T25a, DP204, DP188): "Islands: 11 shown at this zoom, 109,292 in all".
        # The totals are "held", those wholly inside, as Down lists (item 4a); a pack written before it has only
        # "counts", which take in those partly inside too, so it says those, as before, until it is rebuilt.
        counts, held = self.store.contents_counts(current.id)   # with the islands in a water (P3-T32g)
        totals = held if held is not None else counts
        lines = []
        for k, (name, areas) in self._down["kinds"].items():
            total = self._inside_total(current, k, totals)[1]
            lines.append(say("hierarchy.down_line", layer=name, count=f"{len(areas):,}", total=f"{total:,}") if total > len(areas)
                         else say("contains.heading", layer=name, count=len(areas)))
        return self._choose(say("hierarchy.down_title", name=current.name), say("hierarchy.down_help"), lines,
                            [("kind", k) for k in kinds])

    def _hierarchy_across(self, step: int) -> Response:
        """Left and Right: round the current feature's neighbours, clockwise from ahead (NAV-4, INF-2): first
        those sharing a border, with its length, then those that nearly touch. The neighbours are those of
        the feature you started from, so Right after Right goes on round it; any other move starts again
        from the feature you are on. Each is said as Bordering says it, from where you started."""
        w = self.world
        cycle = self._across
        if cycle is None or cycle["at"] != (w.lat, w.lon):
            cycle = self._across_cycle()
            if not cycle["items"]:
                return Response().earcon("blocked").speak(say("bordering.none", name=cycle["name"]), ASSERTIVE)
        n = len(cycle["items"])
        cycle["index"] = (step - 1) // 2 % n if cycle["index"] is None else (cycle["index"] + step) % n
        area, text = cycle["items"][cycle["index"]]
        r = self._hierarchy_go(area, text)
        cycle["at"] = (w.lat, w.lon)
        self._across = cycle
        return r

    def _across_cycle(self) -> dict:
        current = self.current_feature
        w = self.world
        heading = describer.words_facing(w, self.settings)
        ahead = describer.facing(w) or 0.0
        units, style = self._units(), self.settings["bearing"]
        neighbours = self._neighbours(self.store.relationships(current.id), current.id)
        # The direction of each neighbour's nearest point, as Bordering says it, and in the same order (P3-T32m).
        nears = self._measured([a for _k, a, _km in neighbours])
        found = []
        for key, area, km in neighbours:
            *_, bearing, inside = self._nearest_of(area, nears.get(area.id))
            direction = say("overlapping.where_inside") if inside else words.direction_text(bearing, style, heading)
            if key == "bordering.near" and _touches(km):
                text = say("hierarchy.across_touches", name=area.name, direction=direction)
            else:
                field = "length" if key == "bordering.item" else "across"
                text = say("hierarchy.across" if key == "bordering.item" else "hierarchy.across_near",
                           name=area.name, direction=direction, **{field: words.distance_text(km * 1000.0, units)})
            found.append(((bearing - ahead) % 360.0, area.name.casefold(), area, text))
        found.sort(key=lambda f: f[:2])
        return {"name": current.name, "items": [(a, t) for *_, a, t in found], "index": None, "at": None}

    def _point_of(self, area) -> tuple[float, float]:
        """Where hierarchy mode puts you for a feature: its centre (centre_of). As (lat, lon)."""
        return centre_of(area.record)

    def _fit_zoom(self, area, lat: float, lon: float) -> float | None:
        """The closest zoom whose view, round the feature's point, reaches its bounding box's edges north,
        south, east and west of it (DP77). None for a place, which keeps the zoom."""
        if self._geometry(area) == "point" or not area.record.get("bbox"):
            return None
        # A country's main land only: the United States without Alaska and Hawaii (DP335). It may run over the
        # view by a tenth, or the United States, 2,740 km to its far edge, would be shown at 10,000 km, not 2,500.
        main = area.record.get("main_box")
        west, south, east, north = main or area.record["bbox"]
        far = max(geodesy.inverse(lat, lon, edge_lat, edge_lon)[0]
                  for edge_lat, edge_lon in ((north, lon), (south, lon), (lat, west), (lat, east)))
        if main:
            far *= MAIN_LAND_FIT
        zooms = self.world.zoom_list
        return next((z for z in zooms if z >= far), zooms[-1])

    def _hierarchy_go(self, area, text: str) -> Response:
        """Move to a feature, as a jump: to its point, zoomed to fit it (DP77). The step changes only when it
        is linked to the zoom. It becomes the current feature (LOC-4), and is said, with the zoom."""
        lat, lon = self._point_of(area)
        r = self._jump(lat, lon, zoom_m=self._fit_zoom(area, lat, lon))
        w = self.world
        if w.link:
            w.step_index = nearest_index(w.step_list, w.zoom_m / 4)
        self.areas = self._here()
        self.set_current_feature(area.id)
        self._across = None
        if self.settings["say_zoom_step"]:
            text = say("hierarchy.moved", text=text,
                       zoom=say("movement.zoom_only", zoom=words.distance_text(w.zoom_m, self._units())))
        return r.speak(text, ASSERTIVE)

    def _choose(self, title: str, help_text: str, lines: list[str], choices: list[tuple],
                go: str = "hierarchy.choose") -> Response:
        """A list to choose from, with Cancel (ACC-7): the ambiguous up and the down lists. The shell runs
        hierarchy.choose with the index of the line chosen; Cancel runs nothing, so you stay."""
        self._choices = choices
        return Response(dialog={"kind": "choose", "title": title, "help": help_text, "lines": lines,
                                "text": "\n".join(lines), "go": go, "current": 0,
                                "cancel": say("ui.cancel")})

    def _hierarchy_choose(self, index: int = -1, **_a) -> Response:
        """A line chosen in the ambiguous up or a down list: go to that feature, or list that kind's
        features."""
        if not 0 <= index < len(self._choices):
            return Response().earcon("blocked")
        kind, value = self._choices[index]
        if kind == "kind":
            label, nears = self._down["kinds"][value]
            heading = describer.words_facing(self.world, self.settings)
            children = self._sorted("contains", self._near_items("contains", nears, heading),
                                    self.panel_sorts.get("contains"))
            return self._choose(say("hierarchy.kind_title", kind=label, name=self._down["name"]),
                                say("hierarchy.kind_help"), [c["label"] for c in children],
                                [("feature", c["id"]) for c in children])
        area = self.store.feature(value)
        if area is None:
            return Response().earcon("blocked")
        return self._hierarchy_go(area, area.name)

    def _focus_back(self, item: str | None = None) -> dict | None:
        """Where the focus goes once Go to's or the bearing's box has its answer: back to the
        Information panel or Details if it was opened there (P2-T17k, desktop checklist 10.5). In
        the panel, after a jump, the first item of the same group, as its items have changed. From
        the map or a menu, None: the shell's box closes into the map."""
        if self._answer_to == "details":
            return {"region": "details"}
        if self._answer_to == "panel":
            return {"region": "panel", "group": self.panel_at_group or "within", "item": item}
        return None

    def voice_problem(self, problem: str) -> Response:
        """The shell's voice could not do something: "missing", "failed" or "loading" (P2-T7)."""
        self._voice_lacking = problem != "loading"
        text = say(f"voice.{problem}")
        if self._shape_drive_running() and self.last_spoken:   # what it was to say on shape mode's drive (P6-T44)
            text += " " + self.last_spoken
        return Response().speak(text, ASSERTIVE)

    def _repeat(self, **_a) -> Response:
        return Response().speak(self.last_spoken or say("history.nothing_to_repeat"), ASSERTIVE)

    def _history(self, **_a) -> Response:
        """The location history (NAV-10, DP158): the places you stopped at, the list that Alt+comma
        and Alt+full stop go through, newest first. Places gone back from come first, then where
        you are now, chosen as the list opens, then the places before it. A place whose areas are
        all in layers not shown is left out."""
        rows, lines = [], []
        for offset in range(len(self.forward_places), -len(self.back_places) - 1, -1):
            if offset == 0:
                areas, why = self._said_at(self.world.lat, self.world.lon)
                text = say("history.here", place=describer.place_text(self._said(areas), why))
            else:
                text = self._history_words(self._history_place(offset))
            if text is not None:
                rows.append(offset)
                lines.append(text)
        self._history_rows = rows
        return Response(dialog={"kind": "history", "title": say("history.title"), "lines": lines,
                                "text": "\n".join(lines), "help": say("history.help"), "go": "history.go",
                                "current": rows.index(0)})

    def _history_go(self, index: int = -1, **_a) -> Response:
        """Enter on a row of the location history: go there, as Alt+comma or Alt+full stop
        pressed until you arrive, so the list keeps its order and you can go on from there
        (DP158). The row where you are now says the place again."""
        if not 0 <= index < len(self._history_rows):
            return Response().earcon("blocked")
        offset = self._history_rows[index]
        if offset == 0:
            return self._land(Response())
        return self._travel(offset)

    def _braille_test(self, **_a) -> Response:
        fallback = say("braille_web") if self.platform == "web" else say("braille_fallback")
        r = Response()
        r.announcements.append({"text": say("braille_test", place=self._place_text()),
                                "channel": BRAILLE, "priority": POLITE, "fallback": fallback})
        return r

    def _mute(self, on: bool | None = None, **_a) -> Response:
        self.settings.set("mute", (not self.settings["mute"]) if on is None else bool(on))
        key = "sound.muted" if self.settings["mute"] else "sound.unmuted"
        return Response(settings_changed=True).speak(say(key), ASSERTIVE)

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
        """The layers dialog (SCP-6, SCP-7): a check box for each layer, in its group, and a Settings
        button for the selected layer. All its words and choices come from here. The shell sends one
        layers.set for each change when OK is pressed, and nothing when Cancel is."""
        from mapcore.describe import earcon_list

        units = self.settings["units"]
        every = say("layers.every_zoom")
        data = self.layer_list()
        # The zoom list, and any zoom a layer already has that is not in it, such as one a pack
        # chose, so the shells can show it in words without making any of their own (3.4).
        values = set(self.world.zoom_list)
        for group in data["groups"]:
            for layer in group["layers"]:
                values.update(z for z in (layer["min_zoom_m"], layer["max_zoom_m"]) if z)
        zooms = [{"value": z, "label": words.distance_text(z, units)} for z in sorted(values)]
        lines = []
        for group in data["groups"]:
            lines.append(group["name"])
            lines.extend(say("layers.item_on" if l["on"] else "layers.item_off", layer=l["name"])
                         for l in group["layers"])
        return Response(dialog={
            "kind": "layers", "title": data["title"], "groups": data["groups"], "text": "\n".join(lines),
            "zooms": zooms, "every_zoom": every,
            "earcons": [{"event": e["event"], "label": e["label"]} for e in earcon_list()],
            "words": {k: say(f"layers.{k}") for k in ("settings_button", "settings_title", "min_zoom", "max_zoom",
                                                      "crossing", "layer_sound", "no_sound", "choose_layer", "list",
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
        announcement at once. Nothing is said: the list the change was made in says it."""
        try:
            self.layers.change_many(layer, values if values is not None else {field: value})
        except (ValueError, TypeError):
            return Response().speak(say("settings.bad_value"), ASSERTIVE)
        self._panel_cache = None
        self.areas = self._here()
        if self.selected and self.store.feature(self.selected) is not None                 and not self.layers.is_on(self.store.feature(self.selected).layer):
            self.selected = None
        if self._bookmark_of_id(self.selected) is not None and not self._bookmarks_layer_on():   # P4-T8f, SCP-6
            self.selected = None
        return Response(settings_changed=True, redraw=True, panel_stale=True, details_stale=True)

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
        region_name = say(f"ui.{'menu_bar' if region == 'menu' else region}")
        lines = [line.format(region=region_name) for line in templates()["dialogs"]["keys_intro_region"]]
        keys = self.keys()
        for c in registry.for_platform(self.platform):
            if c.pointer or c.region not in ("global", region, registry.FALLS_TO.get(region)):
                continue
            key = registry.key_of(c, keys)
            if key and registry.command_for_key(self.platform, key, region, keys) != c and c.region != "global":
                continue   # another command has this key here, as roaming has the arrow keys (P6-T45)
            lines.append(say("dialogs.keys_line", label=c.label, key=self.key_text(key)) if key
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

    def _about(self, **_a) -> Response:
        return Response(dialog={"kind": "text", "title": say("dialogs.about_title"),
                                "text": say("dialogs.about_text", version=mapcore.version())})

    def _about_data(self, **_a) -> Response:
        """The attribution and licence of every pack in use (DAT-9)."""
        from mapcore.packs.map_date import map_date

        parts = []
        for pack in self.store.packs:
            parts.append(say("dialogs.data_pack", name=pack.manifest.get("title") or pack.manifest["name"],
                             version=pack.manifest.get("version", ""), date=map_date(pack)))
            parts.append(pack.attribution)
            parts.append(pack.licence)
        return Response(dialog={"kind": "text", "title": say("dialogs.data_title"),
                                "text": "\n\n".join(parts) or say("dialogs.data_none")})

    def _earcons_help(self, **_a) -> Response:
        from mapcore.describe import earcon_list

        items = [{"event": e["event"], "label": say("dialogs.earcons_line", name=e["label"], file=e["file"],
                                                     meaning=e["meaning"])} for e in earcon_list()]
        return Response(dialog={"kind": "sounds", "title": say("dialogs.earcons_title"), "items": items,
                                "play": say("ui.play"), "text": "\n".join(i["label"] for i in items)})

    def _preview(self, event: str = "", **_a) -> Response:
        """Play one sound from Help, The sounds (DP134). Mute still applies, but the earcon's
        own switch does not, so you can hear one before switching it on (P2-T8)."""
        return Response().earcon(event)

    def _timing(self, **_a) -> Response:
        r = Response()
        if self.last_frame:
            paint = say("timing_unknown") if self.paint_ms is None else f"{round(self.paint_ms):d}"
            r.speak(say("timing", project=f"{round(self.last_frame['project_ms']):d}", paint=paint,
                        points=f"{self.last_frame['points']:,}"))
        if self.startup_ms is not None:
            r.speak(say("timing_startup", seconds=f"{self.startup_ms / 1000:.1f}"))
        return r

    def _diagnostics(self, **_a) -> Response:
        from mapcore import diagnostics

        text = diagnostics.report(self)
        return Response(dialog={"kind": "text", "title": say("diagnostics.title"), "text": text, "copy": text})

    # The mouse (NAV-9, NAV-13, VIS-4) ----------------------------------------

    def _view_scale(self, width: float, height: float):
        from mapcore.render import scene as scene_mod

        return scene_mod.view_for(self.world, width, height, self.settings["heading_up"])

    def _click(self, x: float, y: float, width: float, height: float, **_a) -> Response:
        from mapcore.render import globe

        point = globe.from_screen(self._view_scale(width, height), width, height, x, y)
        if point is None:
            return Response().speak(say("off_globe"), ASSERTIVE)
        self._remember_place()
        self.world.lat = max(-90.0, min(90.0, round(point[0], 6)))
        self.world.lon = round(geodesy.wrap_lon(point[1]), 6)
        self._crossed_clear()
        return self._arrived(self._moved(settings_changed=False))

    def _drag(self, dx: float, dy: float, width: float, height: float, **_a) -> Response:
        """Dragging turns the globe and moves the location with it (VIS-4). Nothing is
        said until the drag ends and the shell calls release()."""
        from mapcore.render import globe

        point = globe.from_screen(self._view_scale(width, height), width, height, width / 2 - dx, height / 2 - dy)
        if point is None:
            return Response()
        self.world.lat = max(-90.0, min(90.0, round(point[0], 6)))
        self.world.lon = round(geodesy.wrap_lon(point[1]), 6)
        self.held_moves += 1
        self._crossed_clear()
        return self._moved()

    def _hover(self, x: float, y: float, width: float, height: float, **_a) -> Response:
        """The place under the mouse, spoken only if the setting is on. The location does not move."""
        from mapcore.render import globe

        if not self.settings["hover_announce"]:
            return Response()
        point = globe.from_screen(self._view_scale(width, height), width, height, x, y)
        if point is None:
            return Response()
        areas, why_none = self._said_at(point[0], point[1])
        return Response().speak(describer.place_text(areas[:1], why_none), POLITE)

    def _zoom_to(self, direction: int = 0, **_a) -> Response:
        """The wheel or a pinch: to the nearest zoom in the list, one step each time (NAV-13)."""
        return self._zoom(+1 if direction > 0 else -1)
