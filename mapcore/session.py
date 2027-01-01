"""The map session: the one object both shells talk to (AD-2, architecture 5.3).

A shell sends a command name and its arguments to run(), or a key to press(),
and gets a Response back: what to announce, which earcons to play, and whether
the map, the Information panel or Details need refreshing, where focus should
go, a dialog to open, or an action such as exit. The shells then ask for
scene(), panel() and details() as needed.

Phase 1 (P1-T7, P1-T8): the location is a WorldState stepped north-fixed over
the packs through the Store. Every word comes from the templates (3.4).

This file holds the start, the table of commands and what every command goes
through. The other methods are in mapcore/parts, one file for each part of
TobyMap (P6-T64). The names imported from there and not used here are given on
to the shells, the tools and the tests, which import them from this file.
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, urlencode

from mapcore import load_yaml

import mapcore
from mapcore import bookmarks as bookmarks_mod
from mapcore.bookmark_dialogs import BookmarkDialogs
from mapcore.pack_manager import PackManager
from mapcore.report import ReportDialog
from mapcore import views as views_mod
from mapcore import names as names_mod
from mapcore import settings as settings_mod
from mapcore.commands import keys as keymaps
from mapcore.commands import registry
from mapcore.describe import describer, say, templates, words
from mapcore.geo import geodesy
from mapcore import panel as panel_table
from mapcore.layers import LayerCatalogue
from mapcore.layers.catalogue import own_layers
from mapcore.layers.visible import VisibleRule
from mapcore.world import WorldState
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
from mapcore.parts.driving import (
    DRIVE_JUNCTIONS_PER_MOVE, DRIVE_SPEEDS, DRIVE_SWING_FRAMES, DRIVE_SWING_MIN_DEG, DrivingCommands,
    HUM_BASE_SPEED, HUM_GAIN, HUM_OCTAVES, HUM_PITCH, HUM_STOP_FALL, HUM_STOP_S,
)
from mapcore.parts.crossed import CROSSED_STEP_S, CrossedSearch
from mapcore.parts.travel import PAD_MOVES, TravelCommands
from mapcore.parts.hierarchy import HierarchyCommands, MAIN_LAND_FIT
from mapcore.parts.bookmarking import BookmarkCommands
from mapcore.parts.position import (
    AT_ON_NEAR_LIMIT, ON_AGAIN_M, POSITION_CENTRE_MAX_M, POSITION_CENTRE_SHARE, PositionCommands,
)
from mapcore.parts.reference import ReferenceAreas
from mapcore.parts.measuring import MeasureCommands
from mapcore.parts.go_to import GoToCommands
from mapcore.parts.beacon import BeaconCommands
from mapcore.parts.hearing import HearingCommands, SCAN_GAP_S, SCAN_LIMIT
from mapcore.parts.views import ViewCommands
from mapcore.parts.drawing import DRAW_LIMIT, DrawingSteps, OCEAN_TYPES, SEA_TYPES, outlined
from mapcore.parts.options import OptionCommands, REGIONS
from mapcore.shape.commands import SHAPE_INSTEAD, SHAPE_TALKS_ON, ShapeCommands

DEFAULTS_FILE = Path(__file__).resolve().parent / "defaults.yaml"


def _region_of(name: str) -> str | None:
    """A command's region in the command list, or None for a name that is not in it."""
    try:
        return registry.by_name(name).region
    except KeyError:
        return None


PHYSICAL_LAYERS = ("islands", "island-groups", "mountain-ranges", "physical-regions")   # said by size together (P5-T8d, DP250)
# Holding an arrow key (DP129, DP140). The shells step on a timer of their own, at
# the times the core gives, so the clicks never wait for the map to be drawn.
PANEL_SETTLE_S = 0.5    # the panel and Details wait this long after the last move (P4-T16b)
HOLD_SILENCE_S = 1.5     # no key repeat from the system for this long: the key was let go unseen
HOLD_LOOKAHEAD_S = 2.0   # how far ahead the core says whether held steps will move (the web's clicks)
# The movement keys: while driving, any of these only stops the drive, and does nothing else (NAV-14). Ctrl+Up is not
# one: pressed while driving it changes nothing and says nothing, so pressing it again never stops and starts the
# drive and breaks the rhythm of the clicks (P5-T13y).
DRIVE_STOPS = frozenset({*(f"move.pad_{n}" for n in PAD_MOVES), "move.north", "move.south", "move.west", "move.east", "turn.left", "turn.right",
                         "turn.fine_left", "turn.fine_right", "network.scratch_north", "network.scratch_south"})


@dataclass(frozen=True)
class _Said:
    """Something said among the areas that is not an area itself, such as a territory's sovereign state after it
    (P3-T24d): its id, its name and the layer it is said with."""
    id: str
    name: str
    layer: str
    record: dict = field(default_factory=dict)


class MapSession(PanelCommands, BorderingGroup, ContainsGroup, OverlappingGroup, DetailsText, SearchCommands,
                 BrowseCommands, NetworkCommands, BorderAndCoast, NetworkWords, DrivingCommands, CrossedSearch,
                 TravelCommands, HierarchyCommands, BookmarkCommands, PositionCommands, ReferenceAreas, MeasureCommands,
                 GoToCommands, BeaconCommands, HearingCommands, ViewCommands, DrawingSteps, OptionCommands,
                 ShapeCommands):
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
        self.panel_item: str | None = None  # the item last focused there, for F3 (DP106)
        self.panel_group: str | None = None  # and its group, as an area can be in two groups
        self.panel_on_item = True            # False while a group heading has the focus (P2-T17f)
        self.panel_at_group: str | None = None   # the group the focus is in, on an item or its heading
        # The groups the shell has open (P3-T4a): a lazy group is filled only when open, or when the focus
        # is in it, so a step never waits for it (NFR-1). Each shell passes it to panel().
        self.panel_open: frozenset = frozenset()
        self.panel_sorts: dict[str, str] = {}   # each group's order chosen with Ctrl+S (P3-T4d)
        # The subgroups that are open, by (group, heading id), each with what its list was made from (P6-T104).
        self._subgroups: dict[tuple[str, str], tuple | None] = {}
        self._focus_subgroup: tuple[str, str] | None = None   # the one the panel's focus is in
        self._in_subgroup: dict[tuple[str, str], str] = {}    # (group, item id): the heading it is under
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
        self._selected_again = False   # the last panel.select was of the item already selected (P6-T94)
        self._voice_unasked = False   # the last command only moved through the Information panel (P6-T94)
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
            **{f"move.pad_{n}": (lambda n=n, **a: self._move_pad(n, **a)) for n in PAD_MOVES},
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
            "help.getting_started": self._getting_started,
            "help.welcome": self._welcome,
            "help.welcome_answer": self._welcome_answer,
            "help.about": self._about,
            "help.about_data": self._about_data,
            "help.earcons": self._earcons_help,
            "help.licences": self._licences,
            "help.report_problem": self._report_problem,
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
        return [pack.table for pack in self.store.packs]

    def start(self) -> Response:
        """The first announcement: the place the application starts at."""
        self.areas = self._here()
        from mapcore.packs.pack import is_damage

        r = Response(redraw=True, panel_stale=True, details_stale=True, bookmarks_damaged=self.bookmarks_damaged)
        r.packs_damaged = [e.pack for e in self.packs_failed if is_damage(e)]
        # With no World pack, the question about it comes first, and the welcome after it (P6-T115).
        r.welcome = self.settings["offer_guide"] and self._pack_manager.has_world()
        if self.store.packs and not r.welcome:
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
            elif not self._shape_has(registry.by_name(name)):   # only its own work in it (P6-T67)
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
            merged.toggle_items += r.toggle_items
            merged.dialog = r.dialog or merged.dialog
            merged.action = r.action or merged.action
            merged.settings_changed |= r.settings_changed
            merged.menus_changed |= r.menus_changed
            merged.background |= r.background
            merged.error = r.error or merged.error
            merged.sounds += r.sounds
            moved_on = name == "panel.select" and r.stop_voice   # to a heading: the item before it is not said (P6-T94)
            merged.voice = r.voice or (None if moved_on else merged.voice)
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
        if self.shape is not None:   # only its own keys work in it (P6-T67)
            commands = [c for c in commands if self._shape_has(c)]
        key = self.key_text(key)
        if not commands:
            return say("describer.unassigned", key=key)
        if len(commands) == 1:
            return say("describer.key", key=key, label=self._shape_label(commands[0]))
        regions = templates()["describer"]["regions"]
        return say("describer.several", key=key, list=" ".join(
            say("describer.in_region", label=self._shape_label(c), region=regions.get(c.region, c.region)) for c in commands))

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

    def name_languages(self) -> dict[str, str]:
        """The names in another language put into words since this was last asked, {name: language code}, such as
        {"Deutschland": "de"} (P3-T12b). The web page marks each one it shows with its lang attribute, so a screen
        reader set to switch voices can. English names, and names whose language the pack does not know, are not
        in it."""
        return names_mod.take()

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

    def registry(self) -> dict:
        return registry.describe(self.platform, self.keys(), self.system, self.moving_state())

    def moving_state(self) -> str:
        """The way of moving, which names the arrow keys in the Navigation menu: fixed (north-fixed),
        cardinal, free, or hierarchy (hierarchy mode, which comes first, as it does when a key is pressed)."""
        w = self.world
        return "hierarchy" if w.movement_mode == "hierarchy" else "fixed" if w.orientation == "north-fixed" else w.orientation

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
        self._voice_unasked = name == "panel.select"
        # Shape mode's drive goes on talking through its own beats and the keys that steer it (P6-T41).
        # The web version tells of an item twice, as it is moved to and as it takes the focus: the second changes
        # nothing, so what the first began to say goes on (P6-T94).
        talks_on = name in SHAPE_TALKS_ON or name == "panel.select" and self._selected_again
        response.stop_voice = response.voice is None and not talks_on or self.settings["mute"]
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
        return {"show": bool(self.settings["show_controls"]) and self.shape is None,   # none in shape mode (P6-T67)
                 "status": self.status_text(), "group": c["group"],
                "status_name": c["status"], "buttons": [{"name": n, "label": t, "tooltip": self._button_tooltip(n, t, c)}
                            for n, t in c["labels"][state].items()]}

    def _button_tooltip(self, name: str, label: str, c: dict) -> str:
        """The two zoom buttons say the view each goes to (DP245); the others have no tooltip."""
        if name not in ("zoom.in", "zoom.out"):
            return ""
        w = self.world
        i = w.zoom_index + (-1 if name == "zoom.in" else 1)
        if not 0 <= i < len(w.zoom_list):
            return c["tooltip_zoom_end"].format(label=label, end=c["tooltip_end_in" if name == "zoom.in" else "tooltip_end_out"])
        return c["tooltip_zoom"].format(label=label, view=words.view_text(w.zoom_list[i], self._units()))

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

    def _getting_started(self, **_a) -> Response:
        """The Getting started page (P6-T114), which comes with TobyMap. Its address is within the web folder, so
        each shell opens its own copy, and the desktop needs no connection."""
        r = Response().speak(say("dialogs.getting_started"))
        r.open_url = "help/getting-started.html"
        return r

    def _licences(self, **_a) -> Response:
        """Every library, its licence, and the data's sources, as a page that comes with TobyMap (P6-T121, DAT-9)."""
        r = Response().speak(say("dialogs.licences"))
        r.open_url = "help/licences.html"
        return r

    def _report_problem(self, **_a) -> Response:
        """GitHub's form for a new issue, .github/ISSUE_TEMPLATE/problem.yml, with the version and the packs in use
        filled in (P6-T117, DP345). It holds no place the user has been, as an issue is public (SCP-1); the form says
        the pack names can be deleted."""
        r = Response().speak(say("dialogs.report_problem"))
        kind = "browser" if self.platform == "browser" else "desktop"
        packs = ", ".join(f"{p.manifest.get('title') or p.manifest['name']} {p.manifest.get('version', '')}".strip()
                          for p in self.store.packs)
        fields = {"template": "problem.yml",
                  "version": say("dialogs.report_version", version=mapcore.version(),
                                 platform=say(f"dialogs.report_platform.{kind}")),
                  "packs": packs or say("dialogs.report_no_packs")}
        r.open_url = "https://github.com/Chessel85/TobyMap/issues/new?" + urlencode(fields, quote_via=quote)
        return r

    def _welcome(self, **_a) -> Response:
        """The offer of the Getting started guide as TobyMap starts (P6-T115), until it is not wanted again. Its check
        box counts with either button, so both answers go to help.welcome_answer."""
        if not self.settings["offer_guide"]:
            return Response()
        return Response(dialog={"kind": "confirm", "title": say("dialogs.welcome_title"), "text": say("dialogs.welcome"),
                                "ok": say("dialogs.welcome_ok"), "cancel": say("dialogs.welcome_cancel"),
                                "check": say("dialogs.welcome_check"), "submit": "help.welcome_answer"})

    def _welcome_answer(self, yes: bool = False, checked: bool = False, **_a) -> Response:
        r = self._getting_started() if yes else Response()
        if checked:
            self.settings.set("offer_guide", False)
            r.settings_changed = True
        if self.store.packs:   # held back at start, so that there was one question at a time
            r.update_check = {"catalogue_urls": self._pack_manager.urls()}
        return r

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
