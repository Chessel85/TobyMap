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
import dataclasses
from collections import Counter
from collections.abc import Iterable
import math
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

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
from mapcore.store import contents
from mapcore.store.store import END_PROBE_M, NEAR_COARSE_M, UNPARISHED_PREFIX, Found, Near, listed_as, special_kind
from mapcore.world import WorldState
from mapcore.sound.stretch import split_rate
from mapcore.store.network import BESIDE
from mapcore.world.network import NetworkState, Way
from mapcore.world.state import nearest_index
from mapcore import network_mode
from mapcore import network_along
from mapcore.shape.commands import SHAPE_INSTEAD, SHAPE_TALKS_ON, ShapeCommands

CROSSED_STEP_S = 0.02   # the web's search along a path runs this long, then looks for a key (P4-T17bf), as a drawing does

DEFAULTS_FILE = Path(__file__).resolve().parent / "defaults.yaml"
SPEECH, BRAILLE = "speech", "braille"
ASSERTIVE, POLITE = "assertive", "polite"


def _region_of(name: str) -> str | None:
    """A command's region in the command list, or None for a name that is not in it."""
    try:
        return registry.by_name(name).region
    except KeyError:
        return None
PLACE_LIMIT = 1000   # places kept in the location history (NAV-10, DP142, DP158)
PHYSICAL_LAYERS = ("islands", "island-groups", "mountain-ranges", "physical-regions")   # said by size together (P5-T8d, DP250)
# Network types whose links are lines of their own, a road or a river: travel makes the link's feature current
# (P5-T2h). On a border or the coast, the area chosen stays current.
TRAVELLED_BY_FEATURE = ("roads", "railways", "waterways")
TRAIL_LIMIT = 1000   # junctions kept in the route behind you in network mode, for Down (P5-T13h)
SEARCH_LIMIT = 25    # results the search dialog lists (P3-T8b; 25, up from 20, P4-T17ba4, DP235)
# A search by name's best matches kept for the Search group, whose report holds them all (P4-T17ba4, DP235).
# Browse by category and the query builder keep all they find.
SEARCH_REPORT_LIMIT = 500
# An island and a political area of one name on the same land are one row of the search index (P4-T17ab, R3). The
# build keeps a country's, region's or county's row over an island's, and an island's over a district's or parish's
# (mapdata.stages.search_index: ADMIN, then the layer's rank). So search narrowed to a layer also asks for the
# layers whose row may stand in for it, and only those, as asking for more makes it slow.
SEARCH_KEPT_FOR = {"islands": ("countries", "regions", "counties"),
                   "island-groups": ("countries", "regions", "counties"),
                   "districts": ("islands", "island-groups"), "parishes": ("islands", "island-groups")}
OUTSIDE_ZOOM_M = 100_000.0   # Contains leaves out boxes outside the area's shape first only at this zoom or closer (P4-T17q)
# How far the Search group measures its items to their nearest point (P3-T32l); beyond it, towards their own point,
# so the thousands browsing can list are quick (2,000 lakes of Europe took 1.6 seconds measured to half the world).
SEARCH_MEASURE_M = 100_000.0
SEARCH_DELAY_MS = 300   # the pause in typing before the search dialog searches (P3-T8c)
QUERY_RELATIONS = ("inside", "crossing", "bordering", "near")   # the query builder's relations (P3-T10a, INF-9)
QUERY_SEARCH = "search"   # the Of entry that opens search for the feature (P3-T28q)
SAME_END_M = 100.0   # ends of a shared border closer than this are one end, said once (P3-T32c)
COAST_MOUTH_M = 150.0   # a mouth of the coast is named by the waterway this near it (P5-T13r)
ISLAND_LEAST_KM = 1.0   # Coast of islands opens to the islands with at least this much coast (P3-T30b)
POSITION_CENTRE_SHARE = 0.02   # P says "At the centre" within this share of the area's width or height (P6-T10)
POSITION_CENTRE_MAX_M = 500.0  # and never further than this from it
DRAW_LIMIT = 15000   # features a drawing holds at most; the smallest are left out (P3-T24a, DP202)
SCAN_LIMIT = 12    # items look around plays (P3-T11a, SON-4)
ON_AGAIN_M = 50.0   # a line the search near finds this much beyond On's reach is measured again (P6-T21)
AT_ON_NEAR_LIMIT = 100   # the visible points and lines, nearest first, At, On and Near choose from (P6-T21)
HALF_WORLD_M = geodesy.A_M * math.pi   # no point on the Earth is further than this: Overlapping measures to it (P3-T29e)
# Contains' and Down's kinds that hold another layer too (P3-T29c, INF-4): bays and straits that are only places
# are listed with the seas, bays and straits drawn as areas, under "Seas, bays and straits".
CONTAINS_KIND = {"sea-places": "seas"}
SCAN_GAP_S = 0.3   # the pause after one item's label before the next item's sound
TURN_FRAME_S = 0.025   # a network turn places the beacon this often, 10 times in the 0.25 seconds at first (P5-T2i)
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


@dataclass
class Response:
    announcements: list[dict] = field(default_factory=list)
    earcons: list[str] = field(default_factory=list)
    redraw: bool = False
    panel_stale: bool = False
    details_stale: bool = False
    focus: dict | None = None
    dialog: dict | None = None
    action: str | None = None
    settings_changed: bool = False
    # The menus changed with the way of moving (the PO, 30 November 2026): the shell builds them again from registry().
    menus_changed: bool = False
    error: str | None = None    # a typed answer was refused: the box stays open and shows and says this
    # The crossing sounds among the earcons, kept so that joined moves lose none (SCP-7, ANN-3).
    # Not sent to the shells: the earcons already hold them.
    crossings: list[str] = field(default_factory=list)
    # Work for the shell to start in the background after this response is handled:
    # the Crossed and passed search (P2-T5). The shell calls crossed_job() and so on.
    background: bool = False
    # The Information panel and Details may wait until the keys stop (P4-T16b, NFR-1): set on a move. The
    # shell brings them up to date PANEL_SETTLE_S after the last such response, or at once when any other
    # response comes, or the focus goes to them. Making the panel after every tap, about a second with
    # England's pack open, kept the next keys waiting.
    panel_later: bool = False
    # Sounds placed in space by the sound scene (P2-T6, AD-10): each is mapcore.sound.scene.Placed
    # as a dict, with "file", the earcon_file() to play. The shells' sound players carry them out.
    sounds: list[dict] = field(default_factory=list)
    # A label in the spatial voice (P2-T7, SON-3, AD-10): {"text", "placed", "rate", "stretch", "after"}.
    # placed is the sound scene's Placed as a dict, for the voice; rate is the speed Piper is
    # asked for, 1 normal; stretch is how many times faster mapcore.sound.stretch.speed_up then
    # makes it, at the same pitch, 1 for none; pitch is the voice's own, lower behind you, made
    # without slowing it (P2-T16g). Both go to stretch.shape_voice; placed["pitch"] is then 1;
    # after says the label waits for the sounds of this response to finish. A newer label
    # stops an older one that is still playing (ANN-3), unless it has "queue_s": then it waits until every label
    # before it has ended, and that many seconds more, and stops none of them (P6-T44).
    voice: dict | None = None
    # True when the shell stops the spatial voice before anything else in this response, so it never
    # talks over the screen reader (P2-T17n, SON-3). Every command's response has it, except one that
    # starts a label, which stops the older label itself (ANN-3).
    stop_voice: bool = False
    # A spatial label, kept for Repeat even when muted (ANN-4). Not sent to the shells.
    label: str | None = None
    # The orientation beacon now (P2-T9, SON-10): {"on", "placed", "interval_s"}, as beacon() gives it.
    # Every command's response has it; None, as in a sound problem's response, means no change. The
    # shell repeats placed every interval_s on its own timer, from where it is now; placed is None
    # when the beacon is off, muted or silent near the North Pole. With "once", a placed sound, that is
    # played whole in place of the next one, and then placed goes on (roaming at a side, P6-T49).
    beacon: dict | None = None
    # A turn in network mode (P5-T2i, NAV-5, architecture 7.7): {"seconds", "frames": [{"at_s", "placed"}]}, the
    # beacon placed every TURN_FRAME_S from the way you faced to the way you face now, the first at 0 and the last,
    # at seconds, the same as beacon's. The shell's player moves the beacon through them, the one sounding and any
    # that starts during the turn. Any later response with a beacon finishes the turn at once. Speech never waits
    # for it. None when nothing turns, the turn time is 0, or the beacon is silent.
    turn: dict | None = None
    # The driving hum now (P5-T6f, NAV-14): {"placed"}, as hum() gives it. Every command's response has it; None means
    # no change. placed is the sound scene's Placed as a dict, from straight ahead, its pitch the playback rate for the
    # speed: the shell loops it, and at a new pitch or loudness changes the loop sounding at once. placed is None when
    # not driving, or with the hum or all sound off: the shell stops the loop.
    hum: dict | None = None
    # The sounds that never stop, now (P6-T39, AD-10): {"glide_s", "placed": [...]}, the beacons of shape mode's drive.
    # The shell loops each, known by its "sound", and glides from how it is heard now to these numbers over glide_s;
    # one not sounding fades in, and one sounding but not here fades out, over the same time. None changes nothing.
    tones: dict | None = None
    # An address for the shell to open in the browser: the desktop through Qt, the web version in a new
    # tab (P3-T5b, INF-1). Only ever a Wikipedia article; the pack holds only its title (DAT-9).
    open_url: str | None = None
    # The search dialog's results for what was typed (P3-T8c): {"lines", "ids", "none"}.
    found: dict | None = None
    # A branch of the world tree, opened (P3-T9a): {"id", "items": [{"id", "label"}], "none"}.
    branch: dict | None = None
    # Look around (P3-T11a, SON-4): {"items": [{"id", "sound", "voice"}], "gap_s"}, Nearby's first items
    # clockwise from ahead. The shell plays them one after another on its own sound player: each item's
    # sound (None when switched off), then its voice label after it, then gap_s, then the next. As each
    # item starts, the shell calls MapSession.scan_item(index) and handles its response; at the end,
    # scan_item(None). A response with stop_voice stops the scan too, as it stops the voice.
    scan: dict | None = None
    # Shape mode's scan (P6-T27, AD-10): the notes of a sweep, each a placed sound with "at_s", when it starts in
    # seconds from now. The shell plays every one at its time, in place of a sweep still playing; [] stops a sweep
    # playing; None leaves it.
    sweep: list | None = None
    # The view manager's list (P3-T28h): {"items": [{"id", "label", "own"}], "current"}, after each Add, Rename or Delete.
    views: dict | None = None
    # The Reference areas dialog's list (P6-T12): {"items": [{"id", "label", "removable"}], "current"}, after Remove.
    reference_areas: dict | None = None
    # The bookmarks file's new text, whenever the bookmarks change (P4-T8a, USR-5): the shell writes it, safely,
    # to its bookmarks file. None when they have not changed. Reset all settings never sets it (DP209).
    bookmarks: str | None = None
    # At start: the bookmarks file the shell gave could not be read. The shell renames it aside, so it is kept,
    # before writing anything; the session has started one empty "Bookmarks" list (P4-T8a).
    bookmarks_damaged: bool = False
    # At start: the file names of packs that failed their checks by being damaged. The desktop shell renames
    # each aside so it is kept and not opened again; the web shell has nothing to rename (P4-T7a, NFR-4).
    packs_damaged: list = field(default_factory=list)
    # The bookmark dialog's list box after New list (P4-T8b): {"items": [name], "current"}.
    bookmark_lists: dict | None = None
    # The bookmark manager's and the bookmark list dialog's lines after a change (P4-T8e): {"items", "current", ...}.
    bookmark_manager: dict | None = None
    bookmark_list: dict | None = None
    # A file for the shell to save (P4-T9b, P4-T9c; USR-5): {"title", "name", "filter", "extension", "mime", "text",
    # "saved", "failed"}. The desktop shows the standard Save box with title, the suggested file name name and the one
    # type filter, writes text to the file chosen as UTF-8, and says saved, or failed if it could not write; Cancel
    # writes and says nothing. The web version downloads text as name, of type mime, and says saved.
    save_file: dict | None = None
    # A file for the shell to ask for (P4-T9b, P4-T9c): {"title", "filter", "accept", "submit"}. The desktop shows the
    # standard Open box with title and filter, the web version the browser's file chooser with accept. The shell reads
    # the file as UTF-8 text ("" if it cannot) and runs submit with text and file, the file's name; Cancel runs nothing.
    open_file: dict | None = None
    # The pack manager's lines after the catalogue is read or a pack removed (P4-T6d): {"items", "current", "note", "none"}.
    pack_manager: dict | None = None
    # A catalogue entry for the shell to download (P4-T6d): {"entry", "update"}. The shell runs its own download, which
    # opens the pack; an update replaces the pack in use.
    install: dict | None = None
    # File names, in the packs folder (or private storage), the shell deletes: packs just removed (P4-T6d).
    remove_files: list = field(default_factory=list)
    # A pack's name, for the shell to stop its download and keep its .part file to carry on next time (P4-T6f).
    cancel_download: str | None = None
    # The desktop is to move its packs folder (P4-T6g): {"folder"}, once the core has accepted the folder.
    move_packs: dict | None = None
    # The report dialog's list after a change (P4-T17ba1): ReportDialog.state, {"open", "shown", "count",
    # "shown_text", "sort", "filter", "waiting", "names_read", "rev"}. The shell asks report_rows again when rev
    # changes; {"open": False} when it has closed.
    report: dict | None = None
    # The report's names are to be read in the background (P4-T17ba1): the desktop runs report_names_job,
    # report_names_read on a thread of its own, then report_names_finish; the web, report_names_now when idle.
    report_names: bool = False
    # At start: no pack named world is installed, so the shell may fetch the catalogue from catalogue_urls and run
    # packs.first_run (P4-T6d): {"catalogue_urls": {"desktop", "web"}}.
    world_offer: dict | None = None
    # At start, when a pack is installed: the shell may read the catalogue from catalogue_urls and run packs.update_offer
    # with its text; nothing is said if it cannot be read (P4-T6e).
    update_check: dict | None = None

    def speak(self, text: str, priority: str = POLITE) -> "Response":
        self.announcements.append({"text": text, "channel": SPEECH, "priority": priority})
        return self

    def earcon(self, name: str) -> "Response":
        self.earcons.append(name)
        return self

    def to_dict(self) -> dict:
        out = asdict(self)
        out.pop("crossings")
        out.pop("label")
        return out


MAIN_LAND_FIT = 0.9   # how much of the way to its main land's far edge the view must reach (DP335)


def centre_of(record: dict) -> tuple[float, float]:
    """A feature's centre, as (lat, lon): the point the build stored for it, else the centre of its bounding box.
    For an area the build stores the centroid of its largest part, kept inside it (P4-T17ad); a pack built before
    that holds a point on its land. Within's distance, Enter, Space and hierarchy mode all use it, so they name
    one spot: Gibraltar is no longer 440 metres from itself (13.2)."""
    point = record.get("point")
    if point:
        return point[1], point[0]
    return box_centre(record["bbox"])


def box_centre(bbox) -> tuple[float, float]:
    """The centre of an area's bounding box (west, south, east, north), as (lat, lon). A bounding box across the
    180 degree line has west greater than east (AD-17)."""
    west, south, east, north = bbox
    if west > east:
        east += 360.0
    return (south + north) / 2.0, geodesy.wrap_lon((west + east) / 2.0)


def stored_line(values):
    """A stretch of coast's stored line (P3-T30b) as a line; a single point as a point."""
    import shapely

    from mapcore.packs.coords import decode_stretch

    pts = decode_stretch(values)
    return shapely.LineString(pts) if len(pts) >= 2 else shapely.Point(pts[0])


def _unparished(identifier) -> bool:
    """Land in no parish, such as Winchester's "Unparished area": never said, nor listed in Within, Nearby or
    Contained by (P5-T8a, P5-T13ab, DP243)."""
    return str(identifier).startswith(UNPARISHED_PREFIX)


def _related(rel: dict) -> set[str]:
    """The areas a feature's stored relationships put it inside, the same as it, or overlapping it (P4-T17j)."""
    return {i if isinstance(i, str) else i[0] for k in ("in", "same", "overlaps") for i in rel.get(k, ())}


def _touches(km: float) -> bool:
    """Whether a nearly touching area's stored gap is 0: the build keeps it to 10 metres, and an area that meets
    with under 10 metres of border is not a neighbour, so 0 is a meeting at a point, or a gap under 5 metres too
    small for the map to measure, as Belgium and the Moselle condominium on the river Our (P3-T32b)."""
    return km < 0.005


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


class MapSession(ShapeCommands):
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

    def panel(self, open: Iterable[str] | None = None) -> list[dict]:
        """The Information panel groups (UX section 6, P3-T4a), as plain data, in the registry's order.

        open is the set of groups the shell has open; it is kept until the next call that gives it.
        A lazy group (mapcore/panel.py) is filled only when it is open or the focus is in it; otherwise
        it comes with "filled" False, no items and a heading with no count, and the shell shows it as a
        group that can be opened. Opening it, the shell asks again with it in open."""
        if open is not None:
            self.panel_open = frozenset(open)
        if self.shape is not None:   # shape mode's groups (P6-T26)
            return self._shape_groups()
        wanted = self.panel_open | ({self.panel_at_group} if self.panel_at_group else set())
        if self._crossed_waiting is not None and self._crossed_wanted():
            # Passed over opened: the last move's search, kept while it was closed, is done now (DP234).
            self._crossed_job, self._crossed_waiting = self._crossed_waiting, None
        current = self.current_feature
        base = self._panel_base()
        out, cached = [], base["lazy"]
        # A lazy group is made again when the place, a setting, the current feature or the way you face
        # changes, as its bearing order is clockwise from ahead.
        context = (base["key"], current.id if current else None, describer.facing(self.world),
                   frozenset(layer.id for layer in self.layers.layers() if layer.on), tuple(self.search_found),
                   self.search_title, self.panel_open, self._bookmarks_rev, id(self.current_bookmark))
        for gid in registry.panel_groups():
            g = panel_table.GROUPS[gid]
            if g.lazy and gid not in wanted:
                out.append(self._closed_group(gid, current))
                continue
            if gid in base["groups"]:
                out.append(base["groups"][gid])
                continue
            hit = cached.get(gid)
            # Which of the Search group's, and of a long bookmark list, are shown follows its order (P4-T17ba4,
            # P4-T17ba5; DP235, DP236).
            mine = context + (self._sort_of(gid),) if gid in ("search", "bookmarks") else context
            mine += self._subgroup_sorts(gid)
            if hit is None or hit[0] != mine:
                hit = cached[gid] = (mine, self._fill_group(gid, current, base["heading"]))
            out.append(hit[1])
        return [self._in_chosen_order(g) for g in out]

    def _subgroup_sorts(self, gid: str) -> tuple:
        """The orders chosen for a group's subgroups alone, as which items a long one shows can follow them: its
        largest, not its nearest (DP338)."""
        return tuple(sorted((k, v) for k, v in self.panel_sorts.items() if k.startswith(gid + "/")))

    def _sort_cycle(self, gid: str) -> tuple[str, ...]:
        """The orders Ctrl+S goes through for a group: name, distance, bearing, with "natural" first for a
        group whose first order is natural (P3-T4d, UX 6.1). The Bookmarks group has "route" first while a list is a
        route (P4-T17bg)."""
        if gid == "bookmarks":
            return (("route",) if self._has_route() else ()) + panel_table.SORTS
        size = self._flat_size(gid)
        return (("natural",) if self._first_order(gid) == "natural" else ()) + panel_table.SORTS + \
            ((size,) if size else ())

    def _flat_size(self, gid: str) -> str | None:
        """The order by size of a group whose own items are all areas or all lines (DP338): Bordering's neighbours,
        and Search when everything found is one or the other, as after browsing Hawaii's islands."""
        if gid == "bordering":
            return "area"
        if gid != "search":
            return None
        found = {self._size_of_layer(layer) for layer in {f.layer for f in self.search_found.values()}}
        return found.pop() if len(found) == 1 else None

    def _size_of_layer(self, layer_id: str) -> str | None:
        layer = self.layers.get(layer_id)
        return {"area": "area", "line": "length"}.get(layer.geometry) if layer is not None else None

    def _subgroup_cycle(self, gid: str, heading: str) -> tuple[str, ...]:
        """The orders Ctrl+S goes through for one subgroup (DP338): its group's, with largest first for a layer of
        areas and longest first for lines. `heading` is the subgroup's id, such as "heading:islands"."""
        if gid == "bookmarks":
            li = int(heading.rsplit(":", 1)[1])
            route = li < len(self.bookmarks.lists) and self.bookmarks.lists[li].route
            return (("route",) if route else ()) + panel_table.SORTS
        key = heading.rsplit(":", 1)[1]
        size = {"heading:overlapping:crossing": "length", "heading:overlapping:along": "length",
                "heading:overlapping:passes": "area"}.get(heading) or self._size_of_layer(key)
        return tuple(how for how in self._sort_cycle(gid) if how not in panel_table.SIZES) + ((size,) if size else ())

    def subgroup_sort(self, gid: str, heading: str) -> str | None:
        """The order chosen for one subgroup alone, or None where it follows its group's (DP338)."""
        how = self.panel_sorts.get(f"{gid}/{heading}")
        return how if how is not None and how in self._subgroup_cycle(gid, heading) else None

    def _subgroup_at(self) -> str | None:
        """The id of the subgroup the focus is in, on its heading or on an item under it; None on the group's own
        heading or an item straight under the group."""
        if self.shape is not None or not self.panel_on_item:
            return None
        items = next((g["items"] for g in self.panel() if g["id"] == self.panel_at_group), [])
        for i in items:
            if panel_table.is_heading(i["id"]) and i.get("children") and (
                    i["id"] == self.panel_item
                    or any(c["id"] == self.panel_item for c in panel_table.walk(i["children"]))):
                return i["id"]
        return None

    def largest_items(self, gid: str, items: list[dict], how: str, most: int | None = None) -> list[dict]:
        """Items by size, largest first: by area, or by length measured on the line's shape (DP338). One with no size
        comes last, as it was made. With `most`, that many: for lines, those reaching farthest end to end, so only
        their lengths are measured."""
        def feature(i):
            spot = self._spots.get((gid, i["id"]))
            return spot[0] if spot else self.store.feature(i["id"])

        def record(i):
            return getattr(feature(i), "record", None) or {}

        if how == "area":
            out = sorted(items, key=lambda i: -float(record(i).get("area_km2") or 0.0))
            return out if most is None else out[:most]
        if most is not None and len(items) > most:
            items = sorted(items, key=lambda i: -float(record(i).get("width_km") or 0.0))[:most]
        return sorted(items, key=lambda i: -(self.store.length_km(feature(i)) if record(i) else 0.0))

    def _ordered(self, gid: str, items: list[dict], how: str) -> list[dict]:
        return self.largest_items(gid, items, how) if how in panel_table.SIZES else self._sorted(gid, items, how)

    def _has_route(self) -> bool:
        return any(lst.route and lst.on for lst in self.bookmarks.lists)

    def _first_order(self, gid: str) -> str:
        """A group's first order: its own, but for Overlapping about a line, the order the line meets the areas
        from its start (P3-T29e, INF-6)."""
        if gid == "overlapping":
            current = self.current_feature
            if current is not None and self._geometry(current) == "line":
                return "natural"
        if gid == "bookmarks":   # route order when a list is a route, else nearest first (P4-T17bg, DP236)
            return "route" if self._has_route() else "distance"
        if gid == "search" and self.search_order == "name":   # browsing, and most queries, find them by name
            return "name"
        return panel_table.GROUPS[gid].default_sort

    def _sort_of(self, gid: str) -> str:
        how = self.panel_sorts.get(gid)
        return how if how is not None and how in self._sort_cycle(gid) else self._first_order(gid)

    def _in_chosen_order(self, g: dict) -> dict:
        """The group with its items in the order chosen with Ctrl+S, as a copy, so the cache keeps the first
        order. Items under a heading are sorted within it; the headings stay in the layers' order."""
        if not g["items"]:
            return g   # no items, no order: "Nearby, no items"
        how = self.panel_sorts.get(g["id"])
        if g["id"] == "bookmarks" and g["items"]:   # ordered where it is made, as a route's own order is not a sort
            how = None
        # The heading says the order after its count, made here so that it follows Ctrl+S and the cache is
        # kept (P3-T29g, INF-10). Headings inside the group keep their own words.
        label = say("panel.ordered", label=g["label"], order=self._order_words(g["id"], self._sort_of(g["id"])))
        g = dict(g, label=label)
        if how is None and not any(k.startswith(g["id"] + "/") for k in self.panel_sorts):
            return g
        items = [self._subgroup_in_order(g["id"], i, how) if i.get("children") is not None else i for i in g["items"]]
        if how is None:
            return dict(g, items=items)
        # Items not under a heading are sorted among themselves, before the headings, as Bordering's neighbours
        # come before its Shores and Coast (P3-T24e).
        plain = [i for i in items if not panel_table.is_heading(i["id"])]
        if plain:
            items = self._ordered(g["id"], plain, how) + [i for i in items if panel_table.is_heading(i["id"])]
        return dict(g, items=items)

    def _subgroup_in_order(self, gid: str, item: dict, how: str | None) -> dict:
        """A heading's items in the order chosen for it alone, which its heading then says, "Islands, 5 of 86 shown,
        largest first" (DP338); else in the group's."""
        own = self.subgroup_sort(gid, item["id"]) if panel_table.is_heading(item["id"]) else None
        if own is not None:
            item = dict(item, label=say("panel.ordered", label=item["label"], order=self._order_words(gid, own)))
            how = None if gid == "bookmarks" else own   # a bookmark list is put in order where it is made
        return item if how is None else dict(item, children=self._sorted_lines_last(gid, item["children"], how))

    def _sorted_lines_last(self, gid: str, items: list[dict], how: str) -> list[dict]:
        """Items sorted, with a line that is not a feature, such as Shores' "29,472 more", kept last (P4-T17q)."""
        lines = [i for i in items if panel_table.is_heading(i["id"])]
        return self._ordered(gid, [i for i in items if not panel_table.is_heading(i["id"])], how) + lines

    def _order_words(self, gid: str, how: str) -> str:
        """The words for a group's order: "by distance", "smallest first" (P3-T29g)."""
        if how == "natural":
            key = f"panel.order_natural_{gid}"
            if gid == "overlapping" or (gid == "search" and self.search_order == "from_start"):
                return say("overlapping.order_from_start")
            if gid == "search":   # as the search ranked them, or nearest first (P3-T32k)
                return say("panel.order_natural_nearest" if self.search_order == "nearest"
                           else "panel.order_natural_search")
            return say(key) if gid == "within" else say("panel.order_natural")
        if how == "route":
            return say("panel.order_route" if all(l.route for l in self.bookmarks.lists if l.on and l.bookmarks)
                       else "panel.order_route_mixed")
        if how == "bearing" and describer.facing(self.world) is None:
            return say("panel.order_bearing_north")
        return say(f"panel.order_{how}")

    def _sort(self, step: int, **_a) -> Response:
        """Ctrl+S and Ctrl+Shift+S in the Information panel: the next or the previous order for the group
        the focus is in. The focus goes to the group's heading, which now says the order (P3-T29g, INF-10).
        From an item the focus moving makes the screen reader say the heading, so nothing is spoken. With
        the focus already on the heading nothing moves, so the heading is said here, once.

        In a subgroup, such as Contained by's Islands, only that subgroup is sorted, and the focus goes to its heading
        (DP338). On the group's heading, every subgroup takes the group's order again."""
        gid = self.panel_at_group or "within"
        heading = self._subgroup_at()
        if heading is not None:
            return self._sort_subgroup(gid, heading, step)
        cycle = self._sort_cycle(gid)
        how = cycle[(cycle.index(self._sort_of(gid)) + step) % len(cycle)]
        self.panel_sorts = {k: v for k, v in self.panel_sorts.items() if not k.startswith(gid + "/")}
        self.panel_sorts[gid] = how
        on_heading = not self.panel_on_item
        response = self._go_to_group(gid)
        if on_heading:
            label = next(g["label"] for g in self.panel() if g["id"] == gid)
            response.speak(label, ASSERTIVE)
        return response

    def _sort_subgroup(self, gid: str, heading: str, step: int) -> Response:
        cycle = self._subgroup_cycle(gid, heading)
        now = self.subgroup_sort(gid, heading) or self._sort_of(gid)
        # A group's order its subgroup does not have, as route order for a list that is not a route: from the start.
        how = cycle[(cycle.index(now) + step) % len(cycle)] if now in cycle else cycle[0 if step > 0 else -1]
        self.panel_sorts[f"{gid}/{heading}"] = how
        response = Response(focus={"region": "panel", "group": gid, "item": heading}, panel_stale=True)
        if self.panel_item == heading:   # the focus does not move, so its heading is said here
            items = next(g["items"] for g in self.panel() if g["id"] == gid)
            response.speak(next((i["label"] for i in items if i["id"] == heading), ""), ASSERTIVE)
        return response

    def _step_group(self, step: int) -> Response:
        """Ctrl+Down and Ctrl+Up in the Information panel: the next or previous group's heading, from an item or
        a heading (P4-T17ak). At the last or first group the focus stays on that heading and it is said, as the
        focus would not move to make the screen reader say it."""
        ids = registry.panel_groups()
        here = self.panel_at_group if self.panel_at_group in ids else ids[0]
        there = ids.index(here) + step
        if not 0 <= there < len(ids):
            response = self._go_to_group(here)
            response.speak(next(g["label"] for g in self.panel() if g["id"] == here), ASSERTIVE)
            return response
        return self._go_to_group(ids[there])

    def _go_to_group(self, group: str) -> Response:
        """Shift and a number: go to that group (INF-10, DP109). The focus is then in it, so a lazy
        group is filled, whether or not the shell has it open yet."""
        if self.shape is not None:
            return self._shape_go_to_group(group)
        self.panel_at_group = group
        # On the group's heading, opened, so its count is heard first (P3-T19c, checklist 6.3).
        return Response(focus={"region": "panel", "group": group, "heading": True}, panel_stale=True)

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

    def _closed_group(self, gid: str, current) -> dict:
        """A lazy group not yet opened: its heading, with no count, and no items."""
        return {"id": gid, "label": self._heading_name(gid, current), "items": [], "empty": None,
                "filled": False}

    def _heading_name(self, gid: str, current) -> str:
        """The group's name, with the current feature's for a group about it: "Bordering France"."""
        name = say(f"panel.{gid}")
        if gid == "search" and self.search_title:   # after a query: "Rivers crossing Germany" (P3-T10a)
            return self.search_title
        if panel_table.GROUPS[gid].about_current and current is not None and self.current_bookmark is None:
            if gid == "overlapping" and self._geometry(current) == "line":   # DP231, P4-T17bd
                return say("overlapping.heading_line", name=current.name)
            return say("panel.about", group=name, name=current.name)
        return name

    def _fill_group(self, gid: str, current, heading: float | None) -> dict:
        """A lazy group, filled. Each filler gives its items, and keeps each item's place for Enter and
        Space in self._spots, under (group, item id). A group about the current feature is empty where
        there is none, as at a place in no area."""
        name = self._heading_name(gid, current)
        mark = self.current_bookmark
        if panel_table.GROUPS[gid].about_current and mark is not None:   # a point has no relationships (P4-T8d)
            items, empty = [], say("bookmark_current.group", name=mark.name)
        elif panel_table.GROUPS[gid].about_current and current is None:
            items, empty = [], say("place.none")
        else:
            items, empty = getattr(self, f"_group_{gid}")(current, heading)
        if gid != "search":
            self._apart_items(items)
        label = self._count_label(name, items)
        if items and items[-1].get("report"):   # the first PANEL_FIRST, then Run report: the count is of them all
            label = self._count_label(name, self._reports.lists[items[-1]["id"]][3])
        return {"id": gid, "label": label, "items": items, "empty": empty, "filled": True}

    def _spot_of(self, area) -> tuple[float, float]:
        """Where Enter goes for a feature in a group about the current feature, and where Space hears it
        from: an area's centre, as Within's (DP155, P4-T17ad); a point's own point; a line's point on it."""
        return centre_of(area.record)

    def _near_items(self, gid: str, nears: list, heading: float | None) -> list[dict]:
        """Items for many features at once, each already measured to its nearest point (Store.nearest_many), as
        Contains and Down list them (P3-T29c, INF-4): "River Itchen, 4.5 kilometres north-west"; an area you are
        in, "Hampshire, you are inside"; a line or a place where you are, "River Itchen, here". Enter and Space use
        that nearest point."""
        out = []
        for near in nears:
            area = near.area
            if self._geometry(area) == "area":
                key = "contains.inside" if near.inside else "contains.item"
            else:
                key = "contains.here" if near.distance_m < HERE_M else "contains.item"
            self._spots[(gid, area.id)] = (area, near.lat, near.lon)
            out.append(self._item_at(gid, area, area.id, key, near.lat, near.lon, heading, near.distance_m,
                                     near.bearing_deg))
        return out

    def _item_at(self, gid: str, area, item_id: str, label_key: str, lat: float, lon: float, heading,
                 distance: float, bearing: float, **fields) -> dict:
        label = say(label_key, name=area.name, distance=words.distance_text(distance, self._units()),
                    direction=words.direction_text(bearing, self.settings["bearing"], heading), **fields)
        ahead = describer.facing(self.world) or 0.0
        return panel_table.item(item_id, label, area.name, distance, bearing - ahead)

    def _point_item(self, gid: str, area, item_id: str, label_key: str, lat: float, lon: float, heading,
                    **fields) -> dict:
        """An item about one point, such as the end of a shared border or a crossing (P3-T24f): Space hears it
        from there, and Enter goes there, not to the feature's own point."""
        distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
        self._spots[(gid, item_id)] = (area, lat, lon, True)
        return self._item_at(gid, area, item_id, label_key, lat, lon, heading, distance, bearing, **fields)

    # The groups' fillers (P3-T4). Each takes the current feature and the heading directions are said
    # from, and gives (items, the words for an empty group). ---------------------------------------

    def _group_bordering(self, current, heading) -> tuple[list[dict], str]:
        """Bordering (INF-2): the current feature's neighbours in its layer, from the stored relationships,
        each with its shared border; then the areas that only nearly touch, with the distance across. Not
        limited by the zoom (DP80), but only from layers that are on. Each is said at its nearest point from where
        you are, as Overlapping says its items (P3-T32m, the PO's decision of 20 November 2026), and sorted by that
        bearing at first; Enter goes to its own point, as on an Overlapping item."""
        rel = self.store.relationships(current.id)
        units = self._units()
        whole = rel.get("outline_km")
        neighbours = self._neighbours(rel, current.id)
        _listed, kept, coast_km = self._coast_of(rel)
        shores, shores_more = self._nearest_shores(rel.get("shores", ()))
        nears = self._measured([a for _k, a, _km in neighbours] + [a for a, _km in shores] + [a for a, _km in kept])
        items = []
        for key, area, km in neighbours:
            near = nears.get(area.id)
            text = words.distance_text(km * 1000.0, units)
            if key == "bordering.item" and whole:   # its share of the whole border (P3-T24f, DP201)
                item = self._measured_item(area, near, "bordering.item_share", heading, gid="bordering", length=text,
                                           share=self._percent(km / whole))
            elif key == "bordering.near" and _touches(km):
                item = self._measured_item(area, near, "bordering.touches", heading, gid="bordering")
            else:
                field = "length" if key == "bordering.item" else "across"
                item = self._measured_item(area, near, key, heading, gid="bordering", **{field: text})
            # Each opens to the nearest point of its border (P5-T2d, DP274), then, sharing a border, to the ends of
            # the shared border (P3-T24f, DP201).
            item["expandable"] = True
            if area.id in self.panel_open:
                children = self._its_border_item(area, heading)
                if key == "bordering.item":
                    children += self._border_ends(current, area, heading)
                item["children"] = [dict(c, level=2) for c in children]
            items.append(item)
        items = self._sorted("bordering", items)
        return items + self._shores_and_coast(shores, kept, coast_km, nears, heading, current, rel, shores_more), \
            say("bordering.none", name=current.name)

    def _nearest_shores(self, stored) -> tuple[list, dict[str, list]]:
        """The land round a lake or sea, as (area, km), of layers that are on, at most PANEL_FIRST of each layer:
        those whose boxes come nearest you, in their stored order (P4-T17q, P4-T17ba1). The Baltic Sea's 29,972 islands took
        over 30 seconds to read and measure, and as long again in the shell's tree. Also how many of each layer are
        left out: by layer, every id of a layer with more, for its Run report line. Each feature's layer is from the
        feature table, so no record of one left out is read."""
        by_layer: dict[str, list] = {}
        on: dict[str, bool] = {}
        for n, (identifier, km) in enumerate(stored):
            layer_id = self.store.layer_of(identifier) or ""
            if layer_id not in on:
                on[layer_id] = self.layers.is_on(layer_id)
            if on[layer_id]:
                by_layer.setdefault(layer_id, []).append((n, identifier, km))
        w = self.world
        kept, more = [], {}
        for layer_id, rows in by_layer.items():
            ids = [i for _n, i, _km in rows]
            how = self.subgroup_sort("bordering", "heading:shores:" + layer_id)
            if how in panel_table.SIZES and len(ids) > PANEL_FIRST:   # the largest, not the nearest (DP338)
                first = set(self.store.largest_first(ids, how)[:PANEL_FIRST])
                places = [k for k, i in enumerate(ids) if i in first]
            else:
                places = self.store.nearest_boxes(ids, w.lat, w.lon, PANEL_FIRST)
            if len(places) < len(rows):
                more[layer_id] = [i for _n, i, _km in rows]
            kept.extend(rows[k] for k in places)
        kept.sort(key=lambda row: row[0])
        return [(area, km) for area, km in (self._on_feature(i, km) for _n, i, km in kept) if area], more

    def _neighbours(self, rel: dict, identifier: str) -> list[tuple[str, object, float]]:
        """The current feature's neighbours in layers that are on, as (template, area, km): those sharing a border,
        with its length, then those that nearly touch, with the distance across. Bordering and hierarchy mode's
        Left and Right both list these.

        An area it is inside, that is inside it, that is the same land or that overlaps it is not a neighbour
        (P4-T17j): the build counts where two outlines run together as a shared border, so a mountain range and
        the range it is part of, such as the Northern Scandes in the Arctic Scandes, "shared" 19,096 km, most of it
        the coast both reach. Overlapping and Contains list those."""
        out = []
        for key, entries in (("bordering.item", self._next_of(rel, identifier)), ("bordering.near", rel.get("near", []))):
            for other, km in entries:
                area, km = self._on_feature(other, km)
                if area is not None:
                    out.append((key, area, km))
        return out

    def _next_of(self, rel: dict, identifier: str) -> list:
        """A feature's stored neighbours sharing a border, [(identifier, km)], but those it is inside, that are
        inside it, the same land or overlapping it (see _neighbours). Bordering, Details' land border and the
        query builder's "bordering" use these."""
        own = _related(rel)
        return [(other, km) for other, km in rel.get("next", ())
                if other not in own and identifier not in _related(self.store.relationships(other))]

    def _on_feature(self, identifier: str, km: float) -> tuple:
        """A stored (identifier, km) as (area, km), with area None when it is not found or its layer is off."""
        area = self.store.feature(identifier)
        return (area if area is not None and self._layer_on(area) else None), km

    def _border_ends(self, current, other, heading) -> list[dict]:
        """The ends of the border two areas share, each an item with its direction and distance, saying what is
        there: the coast and its sea, or the area of their layer where three borders meet (P3-T24f, DP201). A
        stretch with no ends, as round an enclave, is one item, with its length round and its nearest point."""
        import shapely

        units = self._units()
        out, said = [], []
        # Parts whose ends meet, or with only water or a break in the shapes between, are one border, so where they
        # meet is not an end (P3-T32c, P4-T17h).
        for k, line in enumerate(self.store.border_stretches(current, other)):
            coords = shapely.get_coordinates(line)
            if shapely.is_closed(line) or len(coords) < 2:
                from mapcore.store.projection import Flat

                flat = Flat(self.world.lat, self.world.lon)   # its nearest point to where you are
                x, y = shapely.get_coordinates(shapely.shortest_line(flat.transform(line), shapely.Point(0.0, 0.0)))[0]
                lat, lon = (float(v) for v in flat.inverse(x, y))
                length = sum(geodesy.inverse(a[1], a[0], b[1], b[0])[0] for a, b in zip(coords[:-1], coords[1:]))
                out.append(self._point_item("bordering", other, f"end:{other.id}:{k}:ring", "bordering.ring", lat, lon,
                                            heading, length=words.distance_text(length, units)))
                continue
            for e, (lon, lat) in enumerate((coords[0], coords[-1])):
                lat, lon = float(lat), float(lon)
                if any(geodesy.inverse(lat, lon, p, q)[0] < SAME_END_M for p, q in said):
                    continue   # an end at the same place as one listed, as where a border forks, is said once (P3-T32c)
                said.append((lat, lon))
                key, extra = self._what_is_at_end(current, other, lat, lon)
                out.append(self._point_item("bordering", other, f"end:{other.id}:{k}:{e}", key, lat, lon, heading,
                                            **extra))
        if not out:
            return [panel_table.item(f"heading:no-ends:{other.id}", say("bordering.no_ends"), "", 0.0, 0.0)]
        # Clockwise from north, or from ahead when the words are said from the way you face (P3-T28i): the same
        # bearing the words are made from. An item's bearing_deg is from ahead (0 in north-fixed), so a compass
        # order adds the facing back. Equal bearings keep the nearest first.
        base = 0.0 if heading is not None else (describer.facing(self.world) or 0.0)
        return sorted(out, key=lambda i: ((i["bearing_deg"] + base) % 360.0, i["distance_m"]))

    def _what_is_at_end(self, a, b, lat: float, lon: float) -> tuple[str, dict]:
        """What is at an end of the border of a and b: the sea, or a third area of their layer, found just round
        the end; else nothing named."""
        seas, others = {}, {}
        for bearing in range(0, 360, 45):
            probe = geodesy.WGS84.Direct(lat, lon, bearing, END_PROBE_M)
            plat, plon = probe["lat2"], geodesy.wrap_lon(probe["lon2"])
            for area in self.store.at(plat, plon):
                if area.id in (a.id, b.id) or not self._layer_on(area):   # P3-T33b
                    continue
                if area.layer in ("oceans", "seas"):
                    seas[area.id] = seas.get(area.id, 0) + 1 + (area.layer == "seas")
                elif area.layer == a.layer:
                    others[area.id] = others.get(area.id, 0) + 1
        if others:
            third = self.store.feature(max(others, key=others.get))
            return "bordering.end_meets", {"other": third.name}
        if seas:
            sea = self.store.feature(max(seas, key=seas.get))
            return "bordering.end_coast", {"sea": sea.name}
        return "bordering.end", {}

    def _coast_of(self, rel: dict, visible_only: bool = True) -> tuple[list, list, float]:
        """The coast of an area, one rule for Bordering's Coast heading and Details' whole border (P3-T28b,
        P3-T28g): the waters it touches with their lengths, the most detailed only (a water is left out when
        another listed water is inside it, by the pack's "in" and, for a partial overlap, when most of the other
        water lies in it and less than half of it in the other), and the whole coast's length, counted once.
        Returns (all listed, kept, whole km). Details counts every water, whatever layers are on."""
        listed = []
        for identifier, km in rel.get("coast", []):
            area = self.store.feature(identifier)
            if area is not None and (not visible_only or self._layer_on(area)):
                listed.append((area, km))
        ids = {a.id for a, _km in listed}
        outer = set()
        for area, _km in listed:
            rel_w = self.store.relationships(area.id)
            outer.update(i for i in rel_w.get("in", ()) if i in ids)
            if any(o[0] in ids and o[2] >= 0.5 > o[1] for o in rel_w.get("overlaps", ())):
                outer.add(area.id)
        kept = [(a, km) for a, km in listed if a.id not in outer]
        whole = max(sum(km for _a, km in kept), max((km for _a, km in listed), default=0.0))   # the outer water holds it all
        return listed, kept, whole

    def _shores_and_coast(self, shores: list, kept: list, whole: float, nears: dict, heading, current=None,
                          rel: dict | None = None, shores_more: dict | None = None) -> list[dict]:
        """Bordering's two headings for land and water (P3-T24e, DP200): for a lake or sea, "Shores", the land
        round it, a heading for each layer, with its length of shore; for land, "Coast", the oceans and seas it
        touches (_coast_of's kept, and its whole length), with its length of coast. Longest first. Each is said at
        its nearest point in nears, as the neighbours are (P3-T32m). For an area whose pack stores its stretches of
        coast (P3-T30b), Coast lists those instead, west to east, then the coast of its islands."""
        units = self._units()
        out = []
        by_layer: dict[str, list] = {}
        for area, km in shores:
            by_layer.setdefault(area.layer, []).append(
                self._measured_item(area, nears.get(area.id), "bordering.shore", heading, gid="bordering",
                                    length=words.distance_text(km * 1000.0, units)))
        for layer in self.layers.layers():
            children = by_layer.get(layer.id)
            if children:
                every = (shores_more or {}).get(layer.id)
                total = len(every or children)
                shown_here = len(children)
                if every:   # the first PANEL_FIRST, then Run report holding them all (P4-T17ba1, DP227)
                    children = children + [self._reports.line(
                        "bordering", "shores:" + layer.id, every, "report.title_shores", layer=layer.name,
                        name=current.name if current is not None else "")]
                label = (say("bordering.shores_heading", layer=layer.name, count=f"{total:,}") if shown_here == total
                         else say("bordering.shores_heading_limited", layer=layer.name, shown=f"{shown_here:,}",
                                  total=f"{total:,}"))
                out.append(panel_table.heading("shores:" + layer.id, label, children))
        stretches = (rel or {}).get("coast_stretches") or {}
        if stretches.get("stretches") and current is not None and whole > 0:
            coast = self._coast_stretch_items(current, stretches, whole, heading)
        else:
            coast = [self._measured_item(a, nears.get(a.id), "bordering.coast", heading, gid="bordering",
                                         length=words.distance_text(km * 1000.0, units)) for a, km in kept]
        if coast:
            length = words.distance_text(whole * 1000.0, units)
            border = (rel or {}).get("outline_km")   # its share of the whole border (P4-T17ae)
            label = (say("bordering.coast_heading_share", length=length, share=self._percent(min(whole / border, 1.0)))
                     if border else say("bordering.coast_heading", length=length))
            out.append(panel_table.heading("coast", label, coast))
        return out

    def _coast_stretch_items(self, current, stored: dict, whole: float, heading) -> list[dict]:
        """The Coast heading's items from the stored stretches of coast (P3-T30b, INF-2): each stretch, west to east,
        said like a neighbour, at its nearest point from where you are, with its length and its share of the whole
        coast: "Coast from Southampton to Portsmouth, English Channel, 33 kilometres south, 53 kilometres, 28
        percent". It opens to its two ends, as a shared border does. Space and Shift+M use its nearest point; Enter
        goes there too, on the coast, ready for network mode (_go_to_coast, P5-T2d), not to its point half way along.
        Then "Coast of islands", the rest of the coast with no ends, which opens to the islands."""
        units = self._units()
        out = []
        for k, s in enumerate(stored["stretches"]):
            item_id = f"stretch:{current.id}:{k}"
            west, east = (self._name_of(e[2]) for e in s["ends"])
            water = self.store.feature(s["water"]) if s.get("water") else None
            water = water if water is not None and self._layer_on(water) else None
            if west and east:
                key = "bordering.stretch_both" if west == east else "bordering.stretch_from_to"
            else:
                key = "bordering.stretch_from" if west else "bordering.stretch_to" if east else "bordering.stretch_none"
            name = say(key, west=west, east=east)
            if water is not None:
                name = say("bordering.stretch_sea", name=name, sea=water.name)
            lat, lon, distance, bearing = self._nearest_on(stored_line(s["line"]))
            where = (say("overlapping.where_here") if distance < HERE_M else
                     say("overlapping.where", distance=words.distance_text(distance, units),
                         direction=words.direction_text(bearing, self.settings["bearing"], heading)))
            label = say("bordering.stretch", name=name, where=where,
                        length=words.distance_text(s["km"] * 1000.0, units), share=self._percent(s["km"] / whole))
            ahead = describer.facing(self.world) or 0.0
            item = panel_table.item(item_id, label, name, distance, bearing - ahead)
            half_lon, half_lat = s["half"]
            # Heard from its nearest point, gone to half way along; heard with its water's sound, else the area's.
            self._spots[("bordering", item_id)] = (water or current, lat, lon, True, half_lat, half_lon)
            item["expandable"] = True
            if item_id in self.panel_open:
                item["children"] = [dict(c, level=3) for c in self._stretch_ends(item_id, water or current, s, heading)]
            out.append(item)
        islands = float(stored.get("islands_km") or 0.0)
        if islands > 0:
            item_id = f"coast-islands:{current.id}"
            label = say("bordering.islands", length=words.distance_text(islands * 1000.0, units),
                        share=self._percent(islands / whole))
            item = panel_table.item(item_id, label, label, 0.0, 0.0)
            item["expandable"] = True
            if item_id in self.panel_open:
                item["children"] = [dict(c, level=3) for c in self._coast_islands(current, heading)]
            out.append(item)
        return out

    def _name_of(self, identifier: str | None) -> str | None:
        """A feature's name, or None when it is not found or its layer is off (P3-T33b)."""
        area = self.store.feature(identifier) if identifier else None
        return area.name if area is not None and self._layer_on(area) else None

    def _stretch_ends(self, item_id: str, area, stretch: dict, heading) -> list[dict]:
        """The two ends of a stretch of coast, west then east, each with what meets it there (P3-T30b)."""
        out = []
        for e, (lon, lat, other) in enumerate(stretch["ends"]):
            name = self._name_of(other)
            key, extra = ("bordering.stretch_end_meets", {"other": name}) if name else ("bordering.stretch_end", {})
            out.append(self._point_item("bordering", area, f"{item_id}:end:{e}", key, float(lat), float(lon), heading,
                                        **extra))
        return out

    def _coast_islands(self, current, heading) -> list[dict]:
        """Coast of islands, opened (P3-T30b): the islands in the current area, fully or partly, with at least
        ISLAND_LEAST_KM of coast, longest first, each said at its nearest point with its length round."""
        units = self._units()
        found = []
        for f in self.store.browse("islands", current.id):
            area = self.store.feature(f.id)
            if area is None or not self._layer_on(area):
                continue
            km = max((km for _w, km in self.store.relationships(area.id).get("coast", ())), default=0.0)
            if km >= ISLAND_LEAST_KM:
                found.append((area, km))
        if not found:
            return [panel_table.item(f"heading:no-islands:{current.id}",
                                     say("bordering.islands_none",
                                         length=words.distance_text(ISLAND_LEAST_KM * 1000.0, units)), "", 0.0, 0.0)]
        found.sort(key=lambda x: (-x[1], x[0].name))
        nears = self._measured([a for a, _km in found])
        return [self._measured_item(a, nears.get(a.id), "bordering.island", heading, gid="bordering",
                                    length=words.distance_text(km * 1000.0, units)) for a, km in found]

    def _nearest_on(self, line) -> tuple[float, float, float, float]:
        """A line's nearest point to where you are, (lat, lon, distance, bearing), found in a flat view round you."""
        import shapely

        from mapcore.store.projection import Flat

        flat = Flat(self.world.lat, self.world.lon)
        x, y = shapely.get_coordinates(shapely.shortest_line(flat.transform(line), shapely.Point(0.0, 0.0)))[0]
        lat, lon = (float(v) for v in flat.inverse(x, y))
        distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
        return lat, lon, distance, bearing

    def _contained(self, current, limit: int | None = None) -> dict[str, list]:
        """What Contains lists and hierarchy mode's Down counts (P3-T29c, INF-4, the PO's answer R2): the visible
        features wholly inside the current feature whose nearest point, measured on their real shapes, is within
        the zoom distance of you; and, whatever the view, the areas the World list puts under it and wholly inside
        it (P4-T17i, _world_list_inside). Each is Store.nearest_many's Near: the feature, with its nearest point and
        the distance and bearing to it. By kind, a layer id, in the layer order; bays and straits that are only places
        are under the seas, bays and straits drawn as areas (CONTAINS_KIND). With a limit, at most that many
        (_contained_upto)."""
        return self._contained_upto(current, limit)[0]

    def _contained_upto(self, current, limit: int | None) -> tuple[dict[str, list], dict[str, list]]:
        """_contained, with at most `limit` features of each kind measured (None: no limit), and by kind, those left
        out (P4-T17a, P4-T17ba1).

        Within a kind the features whose boxes come nearest come first, so the limit stops the work early: once it
        is reached, no later feature's record is read or measured. Those left out are found inside by what the packs
        store or by their boxes (Store.wholly_in_ids), not measured, for the kind's Run report line."""
        lat, lon, zoom = self.world.lat, self.world.lon, self.world.zoom_m
        window = self._window()   # only what has some part in the map window is listed (P4-T17az, DP230)
        box = current.record.get("bbox")
        # Area layers outside their zoom range count, as the PO chose, so Down from England, fitted at 250 km,
        # still lists its counties; the size rule still leaves out what is too small to see (DP188). Line and point
        # layers, which the size rule does not thin, keep their zoom ranges (P4-T17a): Somerset at 100 km listed
        # some 70,000 streets, paths and shops, and took over a minute.
        # A feature whose bounding box does not meet the current feature's cannot be inside it, and one whose box
        # does not reach the window's farthest corner cannot be in it, so the boxes are a first filter only (P3-T20b);
        # the window's edge is decided by each feature's nearest point and, past the window's nearest edge, its
        # shape (Store.in_window), below.
        layer_of: list[str] = []   # each candidate's layer, from the feature table, as it is found (P4-T17q)
        # A feature whose shown from scale is closer than the zoom is not listed, but its report holds it (P4-T17bh).
        hidden: list[tuple[str, str]] = []
        candidates = (self.visible.features_meeting(lat, lon, zoom, box, layer_of, reach_m=window.reach_m,
                                                    hidden=hidden)
                      if box is not None
                      else self.visible.features(lat, lon, zoom, any_zoom_range=True))
        if len(layer_of) != len(candidates):
            layer_of = [self.store.layer_of(i) for i in candidates]
        rank: dict[str, int] = {}
        for k, layer in enumerate(self.layers.layers()):
            rank.setdefault(layer.id, k)
        by_kind: dict = {}
        listed_ids = set()
        for identifier, layer_id in zip(candidates, layer_of):   # nearest box first (features_meeting)
            if identifier == current.id or identifier in listed_ids or _unparished(identifier):
                continue   # land in no parish is never listed (P5-T13ab, DP243)
            listed_ids.add(identifier)
            if contents.water_may_hold(current.layer, layer_id):
                by_kind.setdefault(CONTAINS_KIND.get(layer_id, layer_id), []).append(identifier)
        not_shown: dict = {}
        for identifier, layer_id in hidden:
            if identifier == current.id or identifier in listed_ids or _unparished(identifier):
                continue
            listed_ids.add(identifier)
            if contents.water_may_hold(current.layer, layer_id):
                not_shown.setdefault(CONTAINS_KIND.get(layer_id, layer_id), []).append(identifier)
        held = self.store.held_numbers(current)   # read once, for every candidate (P4-T17q)
        if box is not None and current.layer not in contents.HOLDER_LAYERS and zoom <= OUTSIDE_ZOOM_M:
            # With nothing stored of what it holds, as for a national park, a feature whose box does not meet the
            # current feature's shape at all is left out before its relationships are read (P4-T17q). Only at a
            # close zoom, as the shape is read from the exact pack tiles across the view: England's, at 500 km, took
            # 18 seconds.
            outside = self.store.boxes_outside(current, [i for k, ids in by_kind.items() if k in rank for i in ids])
            by_kind = {k: [i for i in ids if i not in outside] for k, ids in by_kind.items()}
        found: dict[str, list] = {}
        seen: set[str] = set()
        # The packs holding the current feature: a feature no pack holds with it, such as a village of the England
        # pack inside Exmoor of the world pack's mountain ranges, has nothing stored about it, so its shape decides
        # (P4-T17g).
        holder_packs = self.store.packs_of(current.id)
        listed_nears = self._world_list_inside(current, seen, holder_packs, held)
        rest: dict[str, list[str]] = {}
        for kind in sorted(set(by_kind) | set(not_shown), key=lambda k: rank.get(k, len(rank))):
            if kind not in rank:
                continue   # a layer the catalogue does not have is never listed
            ids, i, nears = by_kind.get(kind, []), 0, []
            how = self.subgroup_sort("contains", "heading:" + kind)
            if limit is not None and how in panel_table.SIZES and len(ids) > limit:   # the largest first (DP338)
                inside = self.store.largest_first(self.store.wholly_in_ids(current, ids, held), how)
                kept = set(inside)
                ids = inside + [x for x in ids if x not in kept]
            # Read and measured in batches no bigger than the room left, as some are not wholly inside and some
            # are beyond the view's edge; with no limit, all in one batch.
            while i < len(ids) and (limit is None or len(nears) < limit):
                room = None if limit is None else limit - len(nears)
                batch, by_shape = [], []
                while i < len(ids) and (room is None or len(batch) + len(by_shape) < room):
                    area, stored = self._wholly_in_current(current, ids[i], seen, holder_packs, held)
                    i += 1
                    if area is not None:
                        (batch if stored else by_shape).append(area)
                if by_shape:
                    inside = self.store.wholly_in_by_shape(current, by_shape)
                    for area in by_shape:
                        if area.id in inside and area.id not in seen:
                            seen.add(area.id)
                            batch.append(area)
                if batch:
                    got = self.store.nearest_many(batch, lat, lon, window.reach_m)
                    nears.extend(got[a.id] for a in batch if a.id in got and self.store.in_window(got[a.id], window))
            left = [identifier for identifier in ids[i:] + not_shown.get(kind, [])
                    if contents.water_may_hold(current.layer, self.store.layer_of(identifier))]
            if left:
                rest[kind] = left
            listed_nears.extend(nears)
        if rest:
            # Every kind's together, so each pack record of relationships is read once (P4-T17au).
            inside = set(self.store.wholly_in_ids(current, [i for ids in rest.values() for i in ids], held))
            rest = {kind: [i for i in ids if i in inside] for kind, ids in rest.items()}
        # Each under its kind by its record's layer, which the feature table's gave in the order above.
        for near in listed_nears:
            found.setdefault(CONTAINS_KIND.get(near.area.layer, near.area.layer), []).append(near)
        found = {k: found[k] for k in sorted(found, key=lambda k: rank.get(k, len(rank))) if k in rank}
        return found, {k: ids for k, ids in rest.items() if ids}

    def _world_list_inside(self, current, seen: set, holder_packs, held: dict | None = None) -> list:
        """The areas the World list puts under the current feature (Store.tree_children) and wholly inside it, of
        layers that are on, each measured to its nearest point at any distance (P4-T17i): Contains and Down list
        them whatever the view, so they agree with the World list. Malaysia, under Asia, was left out of Asia's
        Contains at Asia's point at 2,500 kilometres, beyond the view; Liechtenstein, under Europe, even at the zoom
        that fits Europe, by the size rule. One only partly inside, such as Russia in Europe, is left to
        Overlapping. Each is added to `seen`, so the view's search does not list it again."""
        areas, by_shape = [], []
        for identifier, _name in self.store.tree_children(current.id):
            if identifier == current.id or not self._on(identifier) or _unparished(identifier):
                continue
            area, stored = self._wholly_in_current(current, identifier, seen, holder_packs, held)
            if area is not None:
                (areas if stored else by_shape).append(area)
        if by_shape:
            inside = self.store.wholly_in_by_shape(current, by_shape)
            for area in by_shape:
                if area.id in inside and area.id not in seen:
                    seen.add(area.id)
                    areas.append(area)
        if not areas:
            return []
        nears = self._measured(areas)
        return [nears[a.id] for a in areas if a.id in nears]

    def _wholly_in_current(self, current, identifier: str, seen: set, holder_packs=None, held: dict | None = None):
        """(the feature, True) if it may be listed in Contains of the current feature: wholly inside it, the
        stored "in", made by the build from the real shapes, allowing 0.5 percent, or, for an island, a water round
        it, by its shore (P3-T32g). A feature only partly inside ("partly" for a line, "overlaps" for an area) is not
        listed here: Overlapping lists it (P3-T29e). One already listed under another identifier is not again.
        (the feature, False) for one that no pack holds together with the current feature, of `holder_packs`, so
        nothing stored says: Store.wholly_in_by_shape decides (P4-T17g). Else (None, False).
        One that what each pack stores as inside the current feature leaves out is not inside, so neither its record
        nor its relationships are read (Store.not_held, P4-T17q); `held` is Store.held_numbers of it, if read."""
        held = self.store.held_numbers(current) if held is None else held
        if self.store.not_held(held, identifier):
            return None, False
        # An area or a place it stores as inside it, not only partly, and not the same land, is wholly inside with no
        # relationships of its own read: a line stored so may only cross it (P4-T17q).
        surely = (self.store.surely_held(held, identifier)
                  and self.store._geometry_of(self.store.layer_of(identifier) or "") != "line"
                  and identifier not in self.store.relationships(current.id).get("same", ()))
        area = self.store.feature(identifier)
        if area is None or area.id in seen:
            return None, False
        if not contents.water_may_hold(current.layer, area.layer):   # P3-T29d
            return None, False
        if surely:
            seen.add(area.id)
            return area, True
        if not contents.wholly_in(self.store.relationships(identifier), current.id, area.layer):
            if holder_packs is not None and self.store.packs_of(identifier).isdisjoint(holder_packs):
                return area, False
            return None, False
        seen.add(area.id)
        return area, True

    def _group_contains(self, current, heading) -> tuple[list[dict], str]:
        """Contains (INF-4, ANN-7): what _contained finds, under a heading for each kind, such as "Regions 13", in
        the catalogue's layer order, only for kinds with something listed. Under each its PANEL_FIRST nearest, then
        a last line, Run report, holding every one found (P4-T17ba1, DP227, DP230), which is not a feature."""
        items = []
        kinds, more = self._contained_upto(current, PANEL_FIRST)
        totals = self.store.contents_counts(current.id)[1] or {}   # all wholly inside, whatever the scale (DP338)
        # A kind with none shown at this scale, only some its shown from scale leaves out, is listed too, with only
        # its Run report (P4-T17bh).
        order = {layer.id: k for k, layer in enumerate(self.layers.layers())}
        for layer_id in sorted(set(kinds) | set(more), key=lambda k: order.get(k, len(order))):
            nears = kinds.get(layer_id, [])
            layer = self.layers.get(layer_id)
            children = self._near_items("contains", nears, heading)
            every = [n.area.id for n in nears] + more.get(layer_id, [])
            # beyond: a Run report line also when only features the scale hides are left out (P4-T17bh). The total is
            # all of them, those too small for the scale or outside the map window too: "Islands, 5 of 86 shown" (DP338).
            layers, total = self._inside_total(current, layer_id, totals)
            total = max(total, len(set(every)))
            children = self._reports.capped(
                "contains", layer.id, self._sorted("contains", children), every, "report.title_contains", beyond=True,
                more=(total, lambda layers=layers: [i for i in self.store.held_ids(current, layers) if not _unparished(i)]),
                layer=layer.name, name=current.name)
            items.append(panel_table.heading(layer.id, self._heading_count(layer.name, children, total),
                                             children, name=layer.name))
        return items, say("contains.none", name=current.name)

    def _inside_total(self, current, kind: str, totals: dict) -> tuple[list[str], int]:
        """The layers that are on listed under a kind of Contained by and Down, and how many of their features the
        stored totals say the current feature holds (P3-T25a, DP204, DP338)."""
        layers = [x for x in (kind, *(x for x, k in CONTAINS_KIND.items() if k == kind))
                  if contents.water_may_hold(current.layer, x) and self.layers.is_on(x)]   # P3-T33b
        return layers, sum(totals.get(x, 0) for x in layers)

    def _group_overlapping(self, current, heading) -> tuple[list[dict], str]:
        """Overlapping (INF-5, INF-6, P3-T29e, P4-T17bd), from the stored relationships only, which the build made
        from the real shapes: a bounding box never puts anything here. Every distance is to the item's nearest point
        on its real shape, or, for a line crossing the border, to its nearest crossing in the map window.

        * For an area, "Overlapping Somerset": the areas that cover part of it ("overlaps"), under a heading for each
          layer, each with how much each covers of the other, leaving out the land round a lake or sea and the
          waters on a coast, which are in Bordering; then "Lines crossing its border", the lines partly inside it
          ("partly_by"; in a pack written before it, "crossed_by" and "crossed_at", less any line whose "in" holds
          the area), each with how many times it crosses and its nearest crossing, opening to each crossing; then
          "Lines along its border" ("along"), such as the Rhine for Switzerland.
        * For a line, "Crossings of River Itchen": _areas_of_line.
        * For a place: nothing, as a place is either inside an area or not.

        The panel lists only what is shown here (_overlap_shown, DP231): of a layer that is on and in its scale
        range, passing the size rule, with some part in the map window, tested as Nearby tests it (P4-T17az); a line
        crossing the border when one of its crossings is in the window, and opened, only those crossings. Each
        subgroup with nothing shown is left out. Each subgroup's Run report holds all of it, of layers that are on,
        with no window or scale limit, whenever it holds more than is listed; and when a subgroup is left out, a
        last Run report line holds everything the group would hold."""
        empty = say("overlapping.none", name=current.name)
        kind = self._geometry(current)
        if kind == "line":
            return self._areas_of_line(current, heading), say("overlapping.none_line", name=current.name)
        if kind != "area":
            return [], empty
        rel = self.store.relationships(current.id)
        # The land round a lake or sea is in Bordering's Shores, and the waters of a coast in its Coast (P3-T24e).
        bordering = {i for i, _km in (*rel.get("shores", ()), *rel.get("coast", ()))}
        areas = []
        for identifier, mine, theirs in rel.get("overlaps", ()):
            if identifier not in bordering and self._on(identifier):
                area = self.store.feature(identifier)
                if area is not None:
                    areas.append((area, mine, theirs))
        along_ids = [i for i in dict.fromkeys(rel.get("along", ())) if self._on(i)]
        crossed_at = {i: pts for i, pts in rel.get("crossed_at", ())}   # stored by the build (P3-T24f)
        along_at = {i: pts for i, pts in rel.get("along_at", ())}   # where each runs along the border (P5-T13ac)
        crossing = []
        # The lines partly inside it, kept by the build (item 4b), so no line's own relationships are read; a pack
        # written before has none, so each crossing line's "in" is read, as before.
        partly_by = rel.get("partly_by")
        for identifier in dict.fromkeys(partly_by if partly_by is not None
                                        else (*rel.get("crossed_by", ()), *crossed_at)):
            if identifier in along_ids or not self._on(identifier):
                continue   # a line along the border weaves across it, so it is said as along, not crossing
            line = self.store.feature(identifier)
            if line is None or self._geometry(line) != "line":
                continue
            if partly_by is None and current.id in self.store.relationships(identifier).get("in", ()):
                continue   # all of it is inside, allowing 0.5 percent: Contains lists it
            # Crossings metres apart, such as one on each carriageway, are one (P3-T32d); a pack written before
            # the build kept one for them stores both.
            crossing.append((line, geodesy.merge_close(crossed_at.get(identifier, ()), geodesy.ONE_CROSSING_M)))
        along = [a for a in (self.store.feature(i) for i in along_ids) if a is not None]
        window = self._window()
        every_crossing = [ln.id for ln, _p in crossing]
        # A crossing line is shown by its crossings in the window; one with no crossing stored, by its shape.
        crossing = [(line, [p for p in points if window.contains(p[0], p[1])] if points else None)
                    for line, points in crossing if self._shown_at_scale(line)]
        # A line along the border is listed where its stretch along the border is in the window, measured to that
        # stretch (P5-T13ac): near Monmouth the Severn, the Teme and the Camlad follow England's border 50 to 100
        # kilometres north, so only the Wye, the Monnow and those whose stretch is in view are listed. A pack
        # written before keeps no stretch: the line is listed by its shape, as before.
        stretches = {line.id: self._stretch_near(line, along_at[line.id]) for line in along
                     if along_at.get(line.id) and any(window.contains(p[0], p[1]) for p in along_at[line.id])}
        nears = self._overlap_shown([a for a, _m, _t in areas] + [a for a in along if not along_at.get(a.id)]
                                    + [ln for ln, pts in crossing if pts is None], window)
        nears.update(stretches)
        everything = [a.id for a, _m, _t in areas] + every_crossing + [a.id for a in along]
        items, left_out = [], False
        by_layer: dict[str, list] = {}
        every_of_layer: dict[str, list] = {}
        for area, mine, theirs in areas:
            every_of_layer.setdefault(area.layer, []).append(area.id)
            if area.id in nears:
                by_layer.setdefault(area.layer, []).append(self._measured_item(
                    area, nears[area.id], "overlapping.item", heading, mine=self._percent(mine),
                    theirs=self._percent(theirs), current=current.name))
        for layer in self.layers.layers():
            children = by_layer.get(layer.id)
            if not children:
                left_out = left_out or bool(every_of_layer.get(layer.id))
                continue
            count = len(children)
            children = self._reports.capped("overlapping", layer.id, self._sorted("overlapping", children),
                                            every_of_layer[layer.id], "report.title_overlapping", beyond=True,
                                            layer=layer.name, name=current.name)
            items.append(panel_table.heading("overlapping:" + layer.id, self._heading_count(
                layer.name, children, count), children, name=layer.name))
        lines = [self._crossing_item(line, points, heading) if points else
                 self._measured_item(line, nears[line.id], "overlapping.crosses", heading)
                 for line, points in crossing if points or line.id in nears]
        if lines:
            label = say("overlapping.crossing_heading", count=f"{len(lines):,}")
            lines = self._reports.capped("overlapping", "crossing", self._sorted("overlapping", lines),
                                         every_crossing, "report.title_crossing", beyond=True,
                                         name=current.name)
            items.append(panel_table.heading("overlapping:crossing", label, lines))
            for line in lines:   # each crossing point, one level below its line
                for point in line.get("children", ()):
                    point["level"] = 3
        else:
            left_out = left_out or bool(every_crossing)
        alongside = [self._measured_item(line, nears[line.id], "overlapping.along", heading)
                     for line in along if line.id in nears and (line.id in stretches or not along_at.get(line.id))]
        if alongside:
            label = say("overlapping.along_heading", count=f"{len(alongside):,}")
            alongside = self._reports.capped("overlapping", "along", self._sorted("overlapping", alongside),
                                             [a.id for a in along], "report.title_along", beyond=True,
                                             name=current.name)
            items.append(panel_table.heading("overlapping:along", label, alongside))
        else:
            left_out = left_out or bool(along)
        if left_out:
            items.append(self._reports.line("overlapping", "all", everything, "report.title_overlapping_all", 1,
                                            name=current.name))
        return items, say("overlapping.none_shown", name=current.name) if everything else empty

    def _areas_of_line(self, line, heading) -> list[dict]:
        """Overlapping for a line, "Crossings of River Itchen" (INF-6, P3-T29e, P4-T17bd): under "Passes through",
        the areas it passes through, in the order it meets them from its start (the stored "crosses"), then any
        other area it is partly inside, each with its share of the line. An area that holds all of it is left out:
        Up in hierarchy mode reaches it. Only those shown here are listed (_overlap_shown), and the Run report holds
        them all, of layers that are on. Then "Crossed by", the lines crossing it, where the pack stores them
        (_crossed_by, P4-T17au)."""
        rel = self.store.relationships(line.id)
        holds_all = set(rel.get("in", ()))
        share = {i: s for i, s in rel.get("partly", ())}
        ids = [i for i in dict.fromkeys((*rel.get("crosses", ()), *share))
               if i not in holds_all and i != line.id and self._on(i)]
        areas = [a for a in (self.store.feature(i) for i in ids) if a is not None]
        nears = self._overlap_shown(areas, self._window())
        out = []
        for area in areas:
            if area.id not in nears:
                continue
            if area.id in share:
                out.append(self._measured_item(area, nears[area.id], "overlapping.partly", heading,
                                               share=self._percent(share[area.id]), current=line.name))
            else:   # it passes through, but less than 0.5 percent of the line is inside
                out.append(self._measured_item(area, nears[area.id], "overlapping.partly_little", heading,
                                               current=line.name))
        crossed = self._crossed_by(line, heading)
        if not areas:
            return crossed
        if not out:
            return [self._reports.line("overlapping", "all", [a.id for a in areas], "report.title_passes_through",
                                       1, name=line.name)] + crossed
        count = len(out)
        out = self._reports.capped("overlapping", "passes", out, [a.id for a in areas],
                                   "report.title_passes_through", beyond=True, name=line.name)
        return [panel_table.heading("overlapping:passes", say("overlapping.passes_heading", count=f"{count:,}"),
                                    out)] + crossed

    # The words of each kind of crossing, by (kind, by), in templates overlapping.crossed_kinds; a kind with no
    # "by" is the same at each.
    CROSSED_KEYS = {("bridge", 2): "bridge_over", ("bridge", 1): "bridge_under", ("bridge", 0): "bridge",
                    ("tunnel", 2): "tunnel_under", ("tunnel", 1): "tunnel_over", ("tunnel", 0): "tunnel",
                    ("culvert", 2): "culvert_under", ("culvert", 1): "culvert_over", ("culvert", 0): "culvert",
                    # The joinings (the PO, 11 December 2026): by 2, the other flows into this line; 1, this into it.
                    ("flows into", 2): "flows_in", ("flows into", 1): "flows_into", ("flows into", 0): "flows_in"}
    CROSSED_PLAIN = {"ford": "ford", "level crossing": "level_crossing", "junction": "junction", "meets": "meets"}

    def _crossed_by(self, line, heading) -> list[dict]:
        """"Crossed by" under "Crossings of River Itchen" (P4-T17au, DP231, DP240): each point where another line
        crosses or joins it, as the build stored them (Store.crossings), said with its kind, such as "B3330, on a
        bridge over it, 40 metres north" or "Musgrove Road, junction, here" (the PO, 11 December 2026), nearest first. Only crossings in the map window, of lines whose layer is on and
        in its scale range and which pass the size rule and their shown from scale, are listed; Enter goes to the
        crossing. The Run report holds every line crossing it, of layers that are on, with no window or scale
        limit. Empty for a line with none stored."""
        stored = self.store.crossings(line.id)
        if not stored:
            return []
        window = self._window()
        kinds = templates()["overlapping"]["crossed_kinds"]
        every: list[str] = []
        shown: dict[str, bool] = {}
        features: dict = {}
        out = []
        of_lines_on = 0   # the crossings of lines whose layer is on, listed or not
        for k, (other_id, lon, lat, kind, by) in enumerate(stored):
            if other_id not in shown:
                other = self.store.feature(other_id) if self._on(other_id) else None
                features[other_id] = other
                shown[other_id] = other is not None and self._shown_at_scale(other)
                if other is not None:
                    every.append(other_id)
            of_lines_on += features[other_id] is not None
            # One where you are is listed whatever the scale, as the line you are on is in Within, if its layer is
            # on: a junction at 1 kilometre, where streets are not drawn (the PO, 11 December 2026).
            here = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)[0] < ON_LINE_M
            if not (here and features[other_id] is not None) and (not shown[other_id] or not window.contains(lat, lon)):
                continue
            key = self.CROSSED_PLAIN.get(kind) or self.CROSSED_KEYS.get((kind, int(by or 0)), "crossed")
            out.append(self._point_item("overlapping", features[other_id], f"crossedby:{line.id}:{k}",
                                        "overlapping.crossed_here" if here else "overlapping.crossed_item",
                                        lat, lon, heading, what=kinds[key]))
        if not every:
            return []
        if not out:
            return [self._reports.line("overlapping", "crossedby", every, "report.title_crossed_by", 1,
                                       name=line.name)]
        count = len(out)
        # The items are crossing points and the report holds lines, so the report's line comes when a crossing is
        # not listed, or there are more than the panel lists.
        out = self._reports.capped("overlapping", "crossedby", self._sorted("overlapping", out, "distance"),
                                   every, "report.title_crossed_by", beyond=count < of_lines_on, name=line.name)
        return [panel_table.heading("overlapping:crossedby",
                                    say("overlapping.crossed_heading", count=f"{count:,}"), out)]

    def _shown_at_scale(self, feature) -> bool:
        """Whether a feature's layer is on and in its scale range, and it passes the size rule (DP80, DP231)."""
        layer = self.layers.get(feature.layer)
        zoom = self.world.zoom_m
        return (layer is None or (layer.on and layer.in_zoom(zoom))) and \
            self.visible.big_enough(layer, feature.record, zoom)

    def _overlap_shown(self, features: list, window) -> dict:
        """Of Overlapping's features, those shown here (P4-T17bd, DP231), each with its nearest point to you, by
        identifier: of a layer on and in its scale range, passing the size rule, and with some part in the map
        window, cheapest test first: the bounding box against the window's reach, then the nearest point within
        the window's farthest corner, then the window's own test (Store.in_window), as Nearby's (P4-T17az)."""
        keep = []
        for f in features:
            box = f.record.get("bbox")
            if self._shown_at_scale(f) and (box is None or window.box_may_meet(box)):
                keep.append(f)
        if not keep:
            return {}
        got = self.store.nearest_many(keep, self.world.lat, self.world.lon, window.reach_m)
        return {i: near for i, near in got.items() if self.store.in_window(near, window)}

    def _on(self, identifier: str) -> bool:
        """Whether a feature's layer is on, from the feature table, so no record of a layer that is off is read."""
        layer = self.layers.get(self.store.layer_of(identifier) or "")
        return layer is None or layer.on

    def _measured(self, features: list, reach: float = HALF_WORLD_M) -> dict:
        """Each feature's nearest point to you on its real shape, by identifier (Store.nearest_many), at any
        distance, as Overlapping is not limited by the view (P3-T29e): first within the view, then in circles
        four times as wide each time, to half the world, so each is measured on a drawing as fine as its distance
        asks for, as Contains measures. reach stops the circles sooner, leaving out what is farther (P3-T32l)."""
        lat, lon = self.world.lat, self.world.lon
        reach = min(reach, HALF_WORLD_M)
        radius, out = min(max(self.world.zoom_m, 1000.0), reach), {}
        left = list(features)
        while left:
            out.update(self.store.nearest_many(left, lat, lon, radius))
            left = [f for f in left if f.id not in out]
            if radius >= reach:
                break
            radius = min(radius * 4.0, reach)
        return out

    def _nearest_of(self, area, near) -> tuple[float, float, float, float, bool]:
        """A feature's nearest point as _measured found it, (lat, lon, distance, bearing, inside); for a feature
        whose shape is not found, its own point (_spot_of)."""
        if near is None:
            lat, lon = self._spot_of(area)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, lat, lon)
            return lat, lon, distance, bearing, False
        return near.lat, near.lon, near.distance_m, near.bearing_deg, near.inside

    def _measured_item(self, area, near, label_key: str, heading, gid: str = "overlapping", **fields) -> dict:
        """An item of Overlapping, or of Bordering (P3-T32m), about a whole feature, said at its nearest point: "you
        are inside" for an area you are in, "here" for a line you are on, else its distance and direction, as
        {where}. Space hears it from that point; Enter goes to an area's own point (_go_to_item), a line's nearest
        point. A feature whose shape is not found is said at its own point."""
        lat, lon, distance, bearing, inside = self._nearest_of(area, near)
        is_area = self._geometry(area) == "area"
        if is_area and inside:
            where = say("overlapping.where_inside")
        elif not is_area and distance < HERE_M:
            where = say("overlapping.where_here")
        else:
            where = say("overlapping.where", distance=words.distance_text(distance, self._units()),
                        direction=words.direction_text(bearing, self.settings["bearing"], heading))
        self._spots[(gid, area.id)] = (area, lat, lon)
        return self._item_at(gid, area, area.id, label_key, lat, lon, heading, distance, bearing, where=where,
                             **fields)

    def _stretch_near(self, line, points: list) -> Near:
        """A line along the current feature's border, measured to the nearest of the points the build kept along
        its stretch on the border, about every 500 metres (P5-T13ac)."""
        w = self.world
        dist, bear = geodesy.inverse_many(w.lat, w.lon, [p[0] for p in points], [p[1] for p in points])
        k = min(range(len(points)), key=lambda j: float(dist[j]))
        return Near(line, float(dist[k]), float(bear[k]) % 360.0, points[k][0], points[k][1], False)

    def _crossing_item(self, line, points: list, heading) -> dict:
        """A line crossing the current feature's border (P3-T24f, DP201): "A8, crosses twice, nearest 6
        kilometres south-west", opening to each crossing point, nearest first. Enter goes to the nearest crossing,
        and on a crossing point to that point."""
        w = self.world
        dist, _bear = geodesy.inverse_many(w.lat, w.lon, [p[0] for p in points], [p[1] for p in points])
        order = sorted(range(len(points)), key=lambda k: float(dist[k]))
        n = len(points)
        times = say("overlapping.times_1") if n == 1 else say("overlapping.times_2") if n == 2 else \
            say("overlapping.times_n", count=n)
        lat, lon = points[order[0]]
        item = self._point_item("overlapping", line, line.id, "overlapping.crosses_border", lat, lon, heading,
                                times=times)
        item["name"] = str(line.name)
        if line.id in self.panel_open:
            # One crossing has no number: "Crossing of M3", not "Crossing 1 of M3" (P3-T32k).
            key = "overlapping.point_one" if n == 1 else "overlapping.point"
            item["children"] = [self._point_item("overlapping", line, f"crossing:{line.id}:{k}", key,
                                                 points[j][0], points[j][1], heading, number=k + 1)
                                for k, j in enumerate(order)]
        item["expandable"] = True
        return item

    @staticmethod
    def _percent(share: float) -> str:
        """A share as said (P3-T32a): a whole percentage, at most 100, or "less than 1 percent" for a share under 1
        percent, so a small share is neither said as none nor rounded up to 1, as Burrow Island's of Hampshire was.
        The build stores shares to 4 decimal places, and an overlap is stored only when one of its two shares is
        large enough, so a share stored as 0 is still a real one."""
        if share < 0.01:
            return say("share.little")
        return say("share.percent", share=min(100, round(share * 100)))

    # Search in the core (P3-T8b; SRB-1, SRB-2, NAV-8, INF-8) ---------------------------------------------
    # The search dialog (P3-T8c) and its narrowing choice (P3-T8d) call these; every word is from the templates.

    def search(self, text: str, limit: int = SEARCH_LIMIT, layers=None, near_m: float | None = None,
               inside: str | None = None) -> list[dict]:
        """The features whose names match what was typed, best first (Store.search), each as a dict: id, name,
        description, layer, and label, the line said and shown, such as "Paris, Île-de-France, France, city or
        town". Narrowing (SRB-2): layers, a collection of layer ids; near_m, within that many metres of where
        you are; inside, a feature's identifier, such as the current feature's. The results are kept, so
        search_go and search_measure say the same description.

        The Search group keeps more than are given back: the best SEARCH_REPORT_LIMIT, so its report holds them
        (P4-T17ba4, DP235). Only the first are put into words, reading their records; the rest are kept as the
        search index gives them, with no record read, so typing stays quick."""
        w = self.world
        # A layer that is off is in no list, search's results too (SCP-6, DP186, P3-T33b): the store is asked only
        # for the layers that are on, so the results it gives are not used up by features that would be left out.
        on = self.layers.active()
        if any(not layer.on for layer in self.layers.layers()):
            layers = on if layers is None else set(layers) & on
        # Ranked from where you are, so of equals the nearest comes first (P3-T32f).
        # Twice as many are put into words, so results listed once for being said alike leave no gap (P3-T32j);
        # the best SEARCH_REPORT_LIMIT are asked for, for the Search group's report (P4-T17ba4).
        worded = 2 * limit
        # An island and a political area of one name on the same land are one row of the search index, the build's
        # choice of the two, so narrowed to one kind the other kind's rows are asked for too, and such a row found
        # in its partner's place (P4-T17ab, R3): Sark narrowed to the islands is found through its region.
        asked = layers
        if layers is not None:
            asked = set(layers).union(*(SEARCH_KEPT_FOR.get(layer, ()) for layer in layers))
        found = self.store.search(text, max(worded, SEARCH_REPORT_LIMIT + limit), asked,
                                  None if near_m is None else (w.lat, w.lon, near_m), inside, here=(w.lat, w.lon))
        # "disputed" or "unclaimed" lists those areas first (P3-T16a), within the narrowing chosen.
        word = text.strip().casefold()
        for kind in ("disputed", "unclaimed"):
            if word in (say("search.word_" + kind), say("tree." + kind).casefold()) and layers is None and near_m is None:
                special = self.store.special_areas(kind, inside)
                have = {f.id for f in special}
                found = special + [f for f in found if f.id not in have]
        out = []
        kept = []
        rest = []   # beyond those put into words: for the report only, as the index gives them
        listed: set[str] = set()
        looked = 0   # results of the other kind looked at for their partner: the best `limit`, so a search stays quick
        for f in found:
            if len(kept) >= worded:
                if layers is None or f.layer in layers:
                    rest.append(f)
                continue
            if layers is not None and f.layer not in layers:   # asked for only to find an island or area through it
                looked += 1
                partner = self._same_named_land(f, layers) if looked <= limit else []
                if not partner:
                    continue
                f = dataclasses.replace(f, id=partner[0].id, layer=partner[0].layer)
            area = self.store.feature(f.id)
            if area is None or not self._layer_on(area):   # disputed and unclaimed land is listed apart
                continue
            if listed_as(area) in listed:
                continue   # a street whose parts are in two layers, such as Church Lane, is listed once (P4-T17c)
            listed.add(listed_as(area))
            row = self.store.tree_row(contents.DISPUTE_PREFIX + f.name) if special_kind(area.record) else None
            if row is not None:   # one dispute, named by it, going to its largest area (P3-T26a)
                f = dataclasses.replace(f, description=f.name)
            else:
                f = self._found_named(f, area)
            kept.append(f)
            key = "search.result_via" if f.via else "search.result"
            label = say(key, description=f.description, type=self._type_text(area), via=f.via)
            if special_kind(area.record):   # disputed and unclaimed land says its claimants (P3-T16a)
                label = self._dispute_label(row) if row else self._special_label(area)
            out.append({"id": f.id, "name": f.name, "description": f.description, "layer": f.layer,
                        "label": label})
        out, kept = self._said_once(out, kept)
        group = {f.id: f for f in kept[:max(limit, SEARCH_REPORT_LIMIT)]}
        unworded = []
        if len(kept) >= worded:   # more may follow: the rest, to the report's limit, after the worded
            for f in rest:
                if len(group) >= SEARCH_REPORT_LIMIT:
                    break
                if f.id not in group:
                    group[f.id] = f
                    unworded.append(f.id)
        self.search_found = group
        self._search_unworded = frozenset(unworded)
        self.search_title, self.search_order = None, "relevance"
        return out[:limit]

    def _said_once(self, out: list[dict], kept: list) -> tuple[list[dict], list]:
        """Search results said with the same words told apart, or listed once (P3-T32j, SRB-1, ACC-9). Features
        of one name and the same description, such as the two points and the relation OpenStreetMap has for
        Winchester Inlet, or two islands of one name in one province, would sound the same. Each such result
        gets its distance and direction from where you are; those still said alike are at the same place in
        words, and only the best ranked is kept."""
        counts: dict[str, int] = {}
        for item in out:
            key = item["label"].casefold()
            counts[key] = counts.get(key, 0) + 1
        w = self.world
        said_out, said_kept, seen = [], [], set()
        for item, f in zip(out, kept):
            label = item["label"]
            if counts[label.casefold()] > 1 and f.lat is not None and f.lon is not None:
                distance, bearing, _ = geodesy.inverse(w.lat, w.lon, f.lat, f.lon)
                label = say("search.result_apart", label=label,
                            distance=words.distance_text(distance, self._units()),
                            direction=words.direction_text(bearing, self.settings["bearing"]))
            if label.casefold() in seen:
                continue
            seen.add(label.casefold())
            said_out.append({**item, "label": label})
            said_kept.append(f)
        return said_out, said_kept

    def name_languages(self) -> dict[str, str]:
        """The names in another language put into words since this was last asked, {name: language code}, such as
        {"Deutschland": "de"} (P3-T12b). The web page marks each one it shows with its lang attribute, so a screen
        reader set to switch voices can. English names, and names whose language the pack does not know, are not
        in it."""
        return names_mod.take()

    def _found_named(self, f, area):
        """A search result with its own name as the Names setting chooses (P3-T12a). The search index holds the
        English name and a description that starts with it, made by the build, so under "local" that start is
        put in the local name; the names of the areas after it stay as the build made them."""
        import dataclasses

        name = area.name
        names_mod.hear(name)
        if str(name) == f.name:
            return f
        description = f.description
        if description.startswith(f.name):
            description = str(name) + description[len(f.name):]
        via = "" if f.via == str(name) else f.via
        return dataclasses.replace(f, name=name, description=description, via=via)

    def search_go(self, identifier: str) -> Response:
        """Enter on a search result (NAV-8): a jump to it, as hierarchy mode moves, so Alt+comma comes back.
        An area is zoomed to fit; a place keeps the zoom. It becomes the current feature (LOC-4), and its
        description is said, with the zoom."""
        area = self.store.feature(identifier)
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        found = self.search_found.get(identifier)
        return self._hierarchy_go(area, say("search.gone", description=found.description if found else area.name))

    def search_measure(self, identifier: str) -> Response:
        """The distance and bearing to a search result, without moving (INF-8): "Distance to" (P3-T7)."""
        area = self.store.feature(identifier)
        if area is None:
            return Response().earcon("blocked").speak(say("place.none"), ASSERTIVE)
        return self.measure_to(area)

    def _group_search(self, current, heading) -> tuple[list[dict], str]:
        """Search (P3-T8c): the last search's results, in the order they came, each with its direction from where
        you are. Empty until you have searched. Those within SEARCH_MEASURE_M are measured to their nearest point, as
        Overlapping's are (_measured), so a place or line you stand at, as after Enter on it, is "here", and an area
        you are in "you are inside" (P3-T32l); the rest are said towards their own point (_spot_of), which is quick
        for the thousands browsing can list.

        More than PANEL_FIRST: the first PANEL_FIRST in the group's order, then Run report holding them all
        (P4-T17ba4, DP235). Those first are picked with no record read (_search_first), so only they are read and
        measured, however many browsing or a query found."""
        # A result whose layer has been switched off since is left out, until it is on again (SCP-6, P3-T33b).
        ids = [i for i in self.search_found if self._on(i)]
        every = ids if len(ids) > PANEL_FIRST else None
        if every is not None:
            ids = self._search_first(ids)
        areas = [a for a in (self.store.feature(i) for i in ids) if a is not None and self._layer_on(a)]
        nears = self._measured(areas, reach=SEARCH_MEASURE_M)
        items = []
        for area in areas:
            lat, lon, distance, bearing, inside = self._nearest_of(area, nears.get(area.id))
            is_area = self._geometry(area) == "area"
            if is_area and inside:
                where = say("overlapping.where_inside")
            elif not is_area and distance < HERE_M:
                where = say("overlapping.where_here")
            else:
                where = words.direction_text(bearing, self.settings["bearing"], heading)
            self._spots[("search", area.id)] = (area, lat, lon)
            found = self.search_found[area.id]
            if area.id in self._search_unworded:   # kept as the index gave it: its name as the Names setting says
                found = self._found_named(found, area)
            items.append(self._item_at("search", area, area.id, "search.item", lat, lon, heading, distance, bearing,
                                       description=found.description, where=where))
        if every is not None:
            items.append(self._reports.line("search", "all", every, "report.title_search", level=1,
                                            name=self._heading_name("search", None)))
        return items, say("search.none")

    def _search_first(self, ids: list[str]) -> list[str]:
        """The first PANEL_FIRST of the Search group's features in its order (P4-T17ba4, DP235), so Ctrl+S changes
        which are shown: as found, by name, or nearest or by direction to each feature's box in the feature table.
        No record is read, so a query's thousands are quick; only those picked are then measured to their shape."""
        how = self._sort_of("search")
        if how in panel_table.SIZES:
            return self.store.largest_first(ids, how)[:PANEL_FIRST]
        if how == "natural":
            return ids[:PANEL_FIRST]
        if how == "name":
            names = {i: self.search_found[i].name for i in ids}
            return sorted(ids, key=lambda i: (str(names[i]).casefold(), i))[:PANEL_FIRST]
        w = self.world
        if how == "bearing":
            lats, lons, _found = self.store.centres_of(ids)   # each one's centre, from the feature table (P4-T17ad)
            distances, bearings = geodesy.inverse_many(w.lat, w.lon, lats, lons)
            clockwise = (np.asarray(bearings) - (describer.facing(w) or 0.0)) % 360.0
            order = np.lexsort((np.asarray(distances), clockwise))[:PANEL_FIRST]
            return [ids[k] for k in order.tolist()]
        return [ids[k] for k in self.store.nearest_boxes(ids, w.lat, w.lon, PANEL_FIRST)]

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

    # The search dialog (P3-T8c, P3-T8d; SRB-1, SRB-2, NAV-8) -----------------------------------------------

    def _search_open(self, **_a) -> Response:
        """Ctrl+F: a field, a choice of where to search, and the results as you type. The shell waits delay_ms
        after typing stops, then runs search.query with the text and the chosen scope; Enter on a result runs
        search.go with its identifier. Every word is from the templates; Cancel runs nothing (ACC-7).
        Opened afresh, it ends any wait of the query builder for a feature (P3-T28q)."""
        self._query_form = None
        self._search_before = (self.search_found, self.search_title, self.search_order)   # for Cancel (P4-T17ah)
        return self._search_dialog()

    def _search_cancel(self, **_a) -> Response:
        """Cancel in the search dialog: the Search group is as it was when the dialog opened, so results seen
        while typing are not kept (P4-T17ah, checklist 8.5)."""
        if self._search_before is not None:
            self.search_found, self.search_title, self.search_order = self._search_before
            self._search_before = None
        return Response(panel_stale=True)

    def _search_dialog(self, back: str = "") -> Response:
        scopes = [{"id": "all", "label": say("search.scope_all")}]
        current = self.current_feature
        if current is not None:
            scopes.append({"id": "inside", "label": say("search.scope_inside", name=current.name)})
        scopes.append({"id": "near", "label": say("search.scope_near",
                                                  distance=words.distance_text(self._near_m(), self._units()))})
        for group in self.layer_list()["groups"]:
            scopes.extend({"id": "layer:" + layer["id"], "label": say("search.scope_layer", layer=layer["name"])}
                          for layer in group["layers"] if layer["on"])
        return Response(dialog={
            "kind": "search", "title": say("search.title"), "label": say("search.label"),
            "scope_label": say("search.scope_label"), "scopes": scopes, "results_label": say("search.results_label"),
            "help": say("search.help"), "delay_ms": SEARCH_DELAY_MS, "query": "search.query", "go": "search.go",
            "cancel_command": "search.cancel",
            "text": "", "cancel": say("ui.cancel"), "go_label": say("search.go_button"),
            **({"back": back} if back else {})})

    def _near_m(self) -> float:
        """How far "near where you are" reaches (SRB-2): the view's radius, so what is on the map is near."""
        return max(1000.0, float(self.world.zoom_m))

    def _search_query(self, text: str = "", scope: str = "all", **_a) -> Response:
        """The results for what has been typed, in the chosen scope: found gives their lines and identifiers,
        or the words for none. Nothing typed gives no lines and no words. The Search group is refilled."""
        text = (text or "").strip()
        kwargs: dict = {}
        if scope == "inside":
            current = self.current_feature
            if current is not None:
                kwargs["inside"] = current.id
        elif scope == "near":
            kwargs["near_m"] = self._near_m()
        elif scope.startswith("layer:"):
            kwargs["layers"] = {scope[len("layer:"):]}
        found = self.search(text, **kwargs) if text else []
        if not text:
            self.search_found, self.search_title = {}, None
        r = Response(panel_stale=True)
        r.found = {"lines": [f["label"] for f in found], "ids": [f["id"] for f in found],
                   "none": say("search.nothing", text=text) if text and not found else ""}
        return r

    def _search_go(self, id: str = "", **_a) -> Response:
        """Enter on a result: go there (search_go). An unknown identifier is refused, so the box stays open."""
        if id not in self.search_found:
            return Response(error=say("place.none"))
        self._search_before = None   # chosen: what the search found stays
        form = self._query_form
        if form is not None:   # searching for the query builder's feature: back to the form, nothing moves
            self._query_form = None
            return self._query_open(form=form, chosen=id)
        return self.search_go(id)

    # The world tree (P3-T9a; SRB-3) and browsing by category (P3-T9b; SRB-4) ------------------------------------

    def _tree_node(self, identifier: str, name: str) -> dict:
        area = self.store.feature(identifier)
        label = say("tree.item", name=name, type=self._type_text(area)) if area is not None else name
        # An item with nothing under it is shown as one, so it is not said as "collapsed" (P3-T19e, P3-T20c).
        return {"id": identifier, "label": label, "leaf": not self._tree_has_items(identifier)}

    def _tree_on(self, identifier: str) -> list[tuple[str, str]]:
        """The world tree's items under one, as (identifier, name), by name: an item of a layer that is off is passed
        over, and what is under it is listed in its place (SCP-6, P3-T33b), so with Countries off Europe lists
        England and Brittany."""
        children = self.store.tree_children(identifier)
        if all(self._on(i) for i, _n in children):
            return children
        out = []
        for i, n in children:
            out.extend([(i, n)] if self._on(i) else self._tree_on(i))
        return sorted(dict(out).items(), key=lambda t: (t[1].casefold(), t[0]))

    def _tree_has_items(self, identifier: str) -> bool:
        """Whether an item of the world tree has anything under it from layers that are on."""
        return any(self._on(i) or self._tree_has_items(i) for i, _n in self.store.tree_children(identifier))

    def _special_label(self, area) -> str:
        """An item of Disputed areas or Unclaimed areas, with its claimants or "no claimant" (P3-T16a)."""
        rec, kind = area.record, self._type_text(area)
        if rec.get("claimants"):
            names = [c.name if c is not None else i for c, i in
                     ((self.store.feature(i), i) for i in rec["claimants"])]
            return say("tree.special_claimed", name=area.name, type=kind, claimants=say("place.list_separator").join(names))
        if rec.get("dispute"):
            return say("tree.special_view", name=area.name, type=kind, view=rec["dispute"]["view"])
        return say("tree.special_unclaimed", name=area.name, type=kind)

    def _special_nodes(self) -> list[dict]:
        return [{"id": "special:" + k, "label": say("tree." + k), "leaf": not self.store.has_tree_children("special:" + k)}
                for k in ("disputed", "unclaimed")]

    def _dispute_label(self, row: dict) -> str:
        """A dispute's item in Disputed areas (P3-T26a, DP205): its name, its claimants or Natural Earth's note,
        and how many areas it holds, "Jammu and Kashmir, claimed by India and Pakistan, 82 areas"."""
        name = row["names"]["en"]
        if row.get("claimants"):
            names = [c.name if c is not None else i for c, i in ((self.store.feature(i), i) for i in row["claimants"])]
            return say("tree.dispute_claimed", name=name, count=row["count"],
                       claimants=say("place.list_separator").join(names))
        if row.get("view"):
            return say("tree.dispute_view", name=name, count=row["count"], view=row["view"])
        return say("tree.dispute", name=name, count=row["count"])

    def _special_items(self, parent: str) -> list[dict]:
        """The items of Disputed areas, Unclaimed areas or a dispute, by parent id."""
        out = []
        for identifier, name in self.store.tree_children(parent):
            if identifier.startswith(contents.DISPUTE_PREFIX):
                row = self.store.tree_row(identifier)
                out.append({"id": identifier, "label": self._dispute_label(row) if row else name, "leaf": False})
                continue
            if not self._on(identifier):   # P3-T33b
                continue
            area = self.store.feature(identifier)
            out.append({"id": identifier, "label": self._special_label(area) if area is not None else name, "leaf": True})
        return out

    def _tree_open(self, **_a) -> Response:
        """W: the world as a tree, World, then its continents, which each open to their countries, and so on
        (SRB-3). The shell reads each branch as it is opened with tree.children, and Enter on an item runs
        tree.go. The shells' own tree gives the screen reader each item's level and position."""
        continents = [self._tree_node(i, n) for i, n in self._tree_on("world")] + self._special_nodes()
        # Where you were when it last closed: each branch from World down to the item focused is opened again,
        # with its items, and the focus goes back to that item (P3-T19e, checklist 11.5).
        reopen, at = [], "world"
        for identifier in self._tree_path[1:-1]:
            items = self._branch_items(identifier)
            if not items:
                break
            reopen.append({"id": identifier, "items": items})
        if self._tree_path and len(reopen) == len(self._tree_path[1:-1]):
            at = self._tree_path[-1]
        return Response(dialog={
            "kind": "tree", "title": say("tree.title"), "help": say("tree.help"),
            "root": {"id": "world", "label": say("tree.world"), "items": continents},
            "open": reopen, "focus": at if self._tree_path else None,
            "children": "tree.children", "go": "tree.go", "at": "tree.at", "go_label": say("tree.go_button"),
            "cancel": say("ui.cancel")})

    def _tree_at(self, path: list | None = None, **_a) -> Response:
        """The shell tells the core which item of the world tree has the focus, as its path of ids from World,
        so W opens the tree there again until TobyMap closes (P3-T19e). Nothing is said."""
        self._tree_path = [str(i) for i in (path or [])]
        return Response()

    def _branch_items(self, id: str) -> list[dict]:
        if id.startswith(("special:", contents.DISPUTE_PREFIX)):
            return self._special_items(id)
        return [self._tree_node(i, n) for i, n in self._tree_on(id)]

    def _tree_children(self, id: str = "world", **_a) -> Response:
        """One branch of the tree, opened: its items by name, or the words for a branch with none."""
        items = self._branch_items(id)
        if id.startswith("special:"):
            kind = say("tree." + id[len("special:"):]).lower()
            return Response(branch={"id": id, "items": items,
                                    "none": "" if items else say("tree.special_none", kind=kind)})
        if id.startswith(contents.DISPUTE_PREFIX):
            return Response(branch={"id": id, "items": items, "none": ""})
        area = self.store.feature(id)
        return Response(branch={"id": id, "items": items,
                                "none": "" if items else say("tree.leaf", name=area.name if area else say("tree.world"))})

    def _tree_go(self, id: str = "", **_a) -> Response:
        """Enter on a tree item: go there, as hierarchy mode moves. The World is the top, not a place."""
        if id == "world":
            return Response(error=say("tree.world_go"))
        if id.startswith("special:"):
            return Response(error=say("tree.special_go", name=say("tree." + id[len("special:"):])))
        if id.startswith(contents.DISPUTE_PREFIX):   # a dispute is a list of areas (P3-T26a)
            return Response(error=say("tree.special_go", name=id[len(contents.DISPUTE_PREFIX):]))
        area = self.store.feature(id)
        if area is None:
            return Response(error=say("place.none"))
        return self._hierarchy_go(area, say("tree.gone", name=area.name))

    def _browse_open(self, **_a) -> Response:
        """Ctrl+Shift+F: a list of the kinds of feature inside the current feature, each with its count from
        the stored relationships, whatever the zoom (SRB-4). Choosing one lists every feature of that kind in
        the Search group."""
        current = self.current_feature
        if current is None:
            return Response().earcon("blocked").speak(say("browse.none_here"), ASSERTIVE)
        counts, _held = self.store.contents_counts(current.id)   # with the islands in a water (P3-T32g)
        # Only the layers that are on are counted and offered (SCP-6, P3-T33b).
        layers = [layer for layer in self.layers.layers() if layer.on and counts.get(layer.id)]
        lines = [say("contains.heading", layer=layer.name, count=counts[layer.id]) for layer in layers]
        choices = [("layer", layer.id) for layer in layers]
        for kind in ("disputed", "unclaimed"):   # categories of their own (P3-T16a)
            inside = self._special_on(kind, current.id)
            if inside:
                lines.append(say("contains.heading", layer=say("tree." + kind), count=len(inside)))
                choices.append(("special", kind))
        if not choices:
            return Response().earcon("blocked").speak(say("browse.nothing_inside", name=current.name), ASSERTIVE)
        return self._choose(say("browse.title", name=current.name), say("browse.help", name=current.name),
                            lines, choices, go="browse.choose")

    def _special_on(self, kind: str, inside: str | None = None) -> list:
        """The disputed or unclaimed areas (Store.special_areas), less those of a layer that is off (P3-T33b)."""
        return [f for f in self.store.special_areas(kind, inside) if self._on(f.id)]

    def _browse_choose(self, index: int = -1, **_a) -> Response:
        """A kind chosen: every feature of it inside the current feature goes into the Search group, by name: its
        first PANEL_FIRST, then Run report holding them all (P4-T17ba4, DP235)."""
        current = self.current_feature
        if current is None or not 0 <= index < len(self._choices):
            return Response().earcon("blocked")
        kind, which = self._choices[index]
        if kind == "special":
            found, label = self._special_on(which, current.id), say("tree." + which)
        else:
            layer = self.layers.get(which)
            found, label = self.store.browse(layer.id, current.id), layer.name
        self.search_found = {f.id: f for f in found}
        self._search_unworded = frozenset()
        self.search_title, self.search_order = None, "name"
        text = say("browse.done", count=f"{len(found):,}", layer=label, name=current.name)
        return Response(panel_stale=True).speak(text, ASSERTIVE)

    # The query builder (P3-T10a; INF-9) -----------------------------------------------------------------------
    # Three parts: find (a layer), the relation (inside, crossing, bordering, or within a distance of), and of
    # what (the current feature, or a feature in the Search group; later a bookmark). Each is answered from the
    # stored relationships; "within a distance of" reads only the pack tiles near the feature. The answer goes
    # into the Search group under a heading such as "Rivers crossing Germany". No field names from the data.

    def _query_open(self, form: dict | None = None, chosen: str = "", **_a) -> Response:
        """The form's three lists, with OK and Cancel (ACC-7): the layers that are on, the relations, and the
        features to ask about, the current one first, then the Search group's, up to SEARCH_LIMIT. A distance
        field is for "within a distance of" only, in the user's units. The shell runs query.run on OK.
        The last entry of "Of" is "Search for a feature" (P3-T28q): OK with it chosen opens search, and the
        feature chosen there comes back here, in "Of", with the other fields as they were. `form` (layer,
        relation, distance) and `chosen` are for that return, and for Cancel of that search (query.back)."""
        self._query_form = None
        form = form or {}
        of = []
        current = self.current_feature
        if current is not None:
            of.append({"id": current.id, "label": say("query.of_current", name=current.name)})
        for identifier, found in self.search_found.items():
            if len(of) > SEARCH_LIMIT:
                break
            if not self._on(identifier):   # a result of a layer switched off since (P3-T33b)
                continue
            if current is None or identifier != current.id:
                of.append({"id": identifier, "label": say("query.of_found", description=found.description)})
        if chosen and all(o["id"] != chosen for o in of):
            area = self.store.feature(chosen)
            if area is not None:
                of.append({"id": chosen, "label": say("query.of_found", description=area.name)})
        of.append({"id": QUERY_SEARCH, "label": say("query.of_search")})
        layers = [{"id": layer.id, "label": layer.name} for layer in self.layers.layers() if layer.on and not layer.own]
        relations = [{"id": r, "label": say("query.relation_" + r), "distance": r == "near"} for r in QUERY_RELATIONS]
        unit = "mi" if self._units() == "imperial" else "km"
        return Response(dialog={
            "kind": "query", "title": say("query.title"), "help": say("query.help"),
            "find_label": say("query.find_label"), "layers": layers,
            "relation_label": say("query.relation_label"), "relations": relations,
            "of_label": say("query.of_label"), "of": of,
            "distance_label": say("query.distance_label_" + unit), "distance": str(form.get("distance") or "10"),
            "chosen": {"layer": form.get("layer") or "", "relation": form.get("relation") or "",
                       "of": chosen or (of[0]["id"] if of[0]["id"] != QUERY_SEARCH else "")} if form else {},
            "run": "query.run", "ok": say("ui.ok"), "cancel": say("ui.cancel")})

    def _query_back(self, **_a) -> Response:
        """Cancel on the search opened for the query builder: the form again, as it was (P3-T28q)."""
        form, self._query_form = self._query_form, None
        if form is None:
            return Response()
        return self._query_open(form=form)

    def _query_run(self, layer: str = "", relation: str = "", of: str = "", distance="", **_a) -> Response:
        """OK on the form: the answer into the Search group, said with its count. A choice missing, a distance
        that is not a number above 0, or nothing found, is an error, so the form stays open to change it.
        With "Search for a feature" as the Of, it opens search instead, and the form waits for the choice."""
        if of == QUERY_SEARCH:
            self._query_form = {"layer": layer, "relation": relation, "distance": str(distance or "")}
            return self._search_dialog(back="query.back")
        chosen = self.layers.get(layer)
        if chosen is None or not chosen.on or relation not in QUERY_RELATIONS or self.store.feature(of) is None:
            return Response(error=say("query.bad_choice"))
        metres = None
        if relation == "near":
            try:
                value = float(str(distance).strip().replace(",", ""))
            except ValueError:
                value = 0.0
            if not math.isfinite(value) or value <= 0:
                return Response(error=say("query.bad_distance"))
            metres = value * (formats.METRES_PER_MILE if self._units() == "imperial" else 1000.0)
        heading, found = self.query(layer, relation, of, metres)
        if not found:
            return Response(error=say("query.nothing", heading=heading[:1].lower() + heading[1:]))
        self.search_found = {f.id: f for f in found}   # all of it: Run report holds them (P4-T17ba4, DP235)
        self._search_unworded = frozenset()
        self.search_title = heading
        # The order the answer came in (P3-T32k): nearest first, a line's areas from its start, else by name.
        line = relation == "crossing" and self._geometry(self.store.feature(of)) == "line"
        self.search_order = "nearest" if relation == "near" else "from_start" if line else "name"
        text = say("query.done", heading=heading, count=f"{len(found):,}")
        return Response(panel_stale=True).speak(text, ASSERTIVE)

    def query(self, layer: str, relation: str, identifier: str, metres: float | None = None) -> tuple[str, list[Found]]:
        """A query's heading and answer (INF-9): the features of a layer that are inside, crossing, bordering,
        or within `metres` of the feature, as search results.

        * inside: the features the stored relationships put inside it, fully or partly, or crossing it (as
          browsing does, SRB-4).
        * crossing: for an area, the lines that cross it or run along its border, by name; for a line, the
          areas it passes through, in order from its start, said as "crossed by".
        * bordering: for an area, the areas of its layer sharing a border with it, and the lines along its
          border, by name; for a line, the areas it runs along the border of.
        * near: everything within the distance, inside counting as 0, nearest first (Store.within_distance).

        A point has nothing inside, crossing or bordering it, so only "near" finds anything for one."""
        holder = self.store.feature(identifier)
        name = words.name_after_of(holder.name)
        layer_name = self.layers.get(layer).name
        kind = self._geometry(holder)
        rel = self.store.relationships(identifier)
        if relation == "near":
            distance = words.distance_text(metres, self._units())
            heading = say("query.heading_near", layer=layer_name, distance=distance, name=name)
            found = []
            for f, apart in self.store.within_distance(layer, identifier, metres):
                text = f.name if apart <= 0 else say("query.item_near", name=f.name, of=name,
                                                     distance=words.distance_text(apart, self._units()))
                found.append(replace(f, description=text))
            return heading, found
        if relation == "inside":
            found = self.store.browse(layer, identifier) if kind == "area" else []
            return say("query.heading_inside", layer=layer_name, name=name), found
        if relation == "crossing":
            if kind == "line":
                return (say("query.heading_crossed_by", layer=layer_name, name=name),
                        self._found_of(rel.get("crosses", ()), layer, by_name=False))
            ids = [*rel.get("crossed_by", ()), *rel.get("along", ())] if kind == "area" else []
            return say("query.heading_crossing", layer=layer_name, name=name), self._found_of(ids, layer)
        heading = say("query.heading_bordering", layer=layer_name, name=name)
        if kind == "area":
            return heading, self._found_of([i for i, _km in self._next_of(rel, identifier)] + list(rel.get("along", ())),
                                           layer)
        if kind == "line":   # the areas whose border it runs along, among those it passes through or is in
            near = [*rel.get("crosses", ()), *(x[0] for x in rel.get("partly", ())), *rel.get("in", ())]
            ids = [i for i in near if identifier in self.store.relationships(i).get("along", ())]
            return heading, self._found_of(ids, layer)
        return heading, []

    def _found_of(self, identifiers, layer: str, by_name: bool = True) -> list[Found]:
        """The features of a layer among the identifiers, each once, as search results: by name, or as given."""
        out, seen = [], set()
        for identifier in identifiers:
            if identifier in seen:
                continue
            seen.add(identifier)
            if self.store.layer_of(identifier) != layer:   # from the table in memory: no record read
                continue
            area = self.store.feature(identifier)
            if area is None or area.layer != layer:
                continue
            point = area.record.get("point")
            out.append(Found(area.pack, area.id, area.name, layer, 0, point[1] if point else None,
                             point[0] if point else None, area.name, "", 0, 1.0))
        if by_name:
            out.sort(key=lambda f: (f.name.casefold(), f.id))
        return out

    def _layer_on(self, area) -> bool:
        layer = self.layers.get(area.layer)
        return layer is None or layer.on

    @staticmethod
    def _sorted(gid: str, items: list[dict], how: str | None = None) -> list[dict]:
        """Items in a sort order: name, distance, or bearing clockwise from ahead; the group's own
        default when how is None. "natural" keeps them as made. P3-T4d adds Ctrl+S's choice."""
        how = how or panel_table.GROUPS[gid].default_sort
        if how == "natural":
            return items
        key = {"name": lambda i: (i["name"].casefold(), i["id"]),
               "distance": lambda i: (i["distance_m"], i["id"]),
               "bearing": lambda i: (i["bearing_deg"], i["id"])}[how]
        return sorted(items, key=key)

    def _panel_base(self) -> dict:
        """Within, Nearby, and Crossed and passed, made as in Phase 2, at every refresh: their headings
        keep their counts at every step. Kept until the place, the zoom or a setting they use changes."""
        zoom = self.world.zoom_m
        shown = self.visible.shown_layers(zoom)
        heading = describer.words_facing(self.world, self.settings)
        # A line or a place that is the current feature is Within's first item (P3-T29h, INF-10, LOC-4), so
        # the key holds the current feature: the item appears and goes at once.
        current = self.current_feature
        current = current if current is not None and self._geometry(current) != "area" else None
        key = (self.world.lat, self.world.lon, self.settings["units"], self.settings["bearing"],
               self.settings["nearby_count"], zoom, shown, heading, self._interval(), self._crossed_gen,
               id(self.crossed), self._crossed_waiting is not None, current.id if current is not None else None,
               tuple(self.map_size),
               self._window().view.up, self._subgroup_sorts("crossed"))
        if self._panel_cache and self._panel_cache["key"] == key:
            return self._panel_cache
        units = self.settings["units"]
        within = []
        within_spots = {}
        if current is not None:
            near_lat, near_lon = self._nearest_point_of(current)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, near_lat, near_lon)
            within.append(panel_table.item(current.id, say(
                "within.current_here" if distance < HERE_M else "within.current_item", name=current.name,
                distance=words.distance_text(distance, units),
                direction=words.direction_text(bearing, self.settings["bearing"], heading)),
                current.name, distance, bearing - (describer.facing(self.world) or 0.0)))
            within_spots[("within", current.id)] = (current, near_lat, near_lon)
        listed = []
        # Smallest first by the area's size alone, whatever its layer: the Territorial waters of France, smaller
        # than the North Atlantic Ocean, come before it (P4-T17ac). "Where am I" keeps the view's layer order.
        for a in sorted(self.areas, key=lambda a: getattr(a, "area_km2", 0.0)):   # stable: ties and unsized keep their order
            if _unparished(a.id):
                continue   # land in no parish is left out of Within (P5-T8a, DP243)
            if self._same_as_one_before(a, listed):
                continue   # the same land under the same name, listed once, as Space says it (P4-T14k, DP198)
            listed.append(a)
        named = self._named_apart(listed)
        area_items = []
        for a in listed:   # the distance and direction to its centre, as Nearby has (P2-T17k, DP155)
            distance, bearing, _ = geodesy.inverse(self.world.lat, self.world.lon, *centre_of(a.record))
            area_items.append(panel_table.item(a.id, say(
                "within.here" if distance < HERE_M else "within.item", name=named[a.id],
                distance=words.distance_text(distance, units),
                direction=words.direction_text(bearing, self.settings["bearing"], heading)),
                a.name, distance, bearing - (describer.facing(self.world) or 0.0)))
        inside = {a.id for a in self.areas}   # Contains is never limited by the zoom (ANN-7)
        count = self.settings["nearby_count"]
        # Nearby searches the map window, never listing a feature wholly outside it (P4-T17az, NAV-13), and lists
        # only visible features.
        window = self._window()
        limit = count + len(inside) + 1
        while True:
            near = self.store.nearby(self.world.lat, self.world.lon, window.reach_m, limit=limit, exclude=inside,
                                     window=window, shown_m=zoom,
                                     layers=shown, zoom_km=zoom / 1000.0, accept=lambda a: not _unparished(a.id)
                                     and self.visible.big_enough(self.layers.get(a.layer), a.record, zoom)
                                     and self._interval_ok(a.record))
            # A line you are on, such as the graticule's 100 degrees west at 100 degrees west, is not
            # nearby, as an area you are in is not: it was listed as "0 metres north" (P2-T18e); Within lists it,
            # "On A2" (the PO, 11 December 2026). Nor is a place you are at, such as Winchester on its point
            # (P3-T29b, INF-7).
            found = len(near)
            near = [n for n in near if self._geometry(n.area) == "area"
                    or n.distance_m >= (ON_LINE_M if self._geometry(n.area) == "line" else HERE_M)]
            if len(near) >= count or found < limit:   # enough, or there are no more to ask for
                break
            limit += count   # some were left out: ask for more so that Nearby still has its count
        # The lines you are on, after the current feature and before the areas; Enter on one makes it current, so N
        # can enter network mode on it. The current feature is not listed again. As the areas you are in, they are
        # not limited by the scale (ANN-7): a street you are on at 1 kilometres, where streets are not drawn, is
        # listed, but only from layers that are on (the PO, 11 December 2026).
        line_layers = {layer.id for layer in self.layers.layers() if layer.on and layer.geometry == "line"}
        on_lines = [n for n in self.store.nearby(self.world.lat, self.world.lon, ON_LINE_M, limit=20,
                                                 layers=line_layers, exclude=inside,
                                                 accept=lambda a: self._interval_ok(a.record))
                    if self._geometry(n.area) == "line" and n.distance_m < ON_LINE_M]
        on_items = []
        for n in on_lines:
            if current is not None and n.area.id == current.id:
                continue
            on_items.append(panel_table.item(n.area.id, say("within.on", name=n.area.name), n.area.name,
                                             n.distance_m, n.bearing_deg - (describer.facing(self.world) or 0.0)))
            within_spots[("within", n.area.id)] = (n.area, n.lat, n.lon)
        within += on_items + area_items
        # Within: you are inside, so its place is the centre of the area (the PO's answer, 8 November 2026): the
        # centre the build stored, where Enter in hierarchy mode and search go too (P4-T17ad).
        self._spots = {("within", a.id): (a, *centre_of(a.record)) for a in self.areas}
        self._spots.update(within_spots)
        self._spots.update({("nearby", n.area.id): (n.area, n.lat, n.lon) for n in near[:count]})
        self._spots.update({("crossed", c.area.id): (c.area, c.lat, c.lon) for c in self.crossed})
        ahead = describer.facing(self.world) or 0.0
        nearby = [panel_table.item(n.area.id, describer.nearby_label(n, units, self.settings["bearing"], heading),
                                   n.area.name, n.distance_m, n.bearing_deg - ahead) for n in near[:count]]
        self._apart_items(nearby)
        crossed = self._crossed_items(heading)
        self._apart_items(crossed)
        groups = {g["id"]: dict(g, filled=True) for g in [
            {"id": "within", "label": self._group_label("within", within), "items": within, "empty": say("place.none")},
            {"id": "nearby", "label": self._group_label("nearby", nearby), "items": nearby, "empty": say("nearby.none")},
            {"id": "crossed", "label": self._group_label("crossed", self.crossed), "items": crossed,
             "empty": say("crossed.none")},
        ]}
        if self._crossed_waiting is not None:   # kept until the group is opened: no count yet (DP234)
            groups["crossed"] = self._closed_group("crossed", None)
        # "lazy" keeps the lazy groups once filled, by group: (what they were made from, the group).
        self._panel_cache = {"key": key, "groups": groups, "heading": heading, "lazy": {}}
        return self._panel_cache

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

    def _nearest_point_of(self, feature) -> tuple[float, float]:
        """The point of a line or a place that Within's first item measures to and Enter goes to: its nearest
        point to where you are, measured on its real shape by Store.measure, as Nearby measures it, not to its
        bounding box. For a place that is its point, the same one a search or Enter on Nearby arrives at
        (P3-T29h)."""
        near = self.store.measure(feature, self.world.lat, self.world.lon)
        if near is not None:
            return near.lat, near.lon
        return self._spot_of(feature)

    def _geometry(self, area) -> str:
        layer = self.layers.get(area.layer)
        return layer.geometry if layer is not None else "area"

    @classmethod
    def _group_label(cls, group: str, items: list) -> str:
        """A group heading with how many items it holds, such as "Nearby, 5 items" (P2-T17k,
        desktop checklist 10.4). Go to Nearby and the like keep the plain name."""
        return cls._count_label(say(f"panel.{group}"), items)

    @staticmethod
    def _count_label(name: str, items: list) -> str:
        """A heading's name with how many items it holds: "Bordering France, 8 items". A heading inside the
        group counts as one item, as NVDA's "1 of 3" does."""
        n = len(items)
        return say("panel.count_none", group=name) if n == 0 else (
            say("panel.count_one", group=name) if n == 1 else say("panel.count", group=name, count=f"{n:,}"))

    def _details_feature(self):
        """The feature Details is about: the selected item, or the current feature, the smallest area here or
        the one hierarchy mode moved you to (DAT-9, DP170, LOC-4)."""
        return self.store.feature(self.selected) if self.selected else self.current_feature

    def _wikipedia(self, **a) -> Response:
        """Open the article of the feature Details is about in the browser (P3-T5b, INF-1). Says which
        feature (LOC-4); with no article, says so. A bookmark has none (P4-T8d)."""
        mark = self._details_bookmark()
        if mark is not None:
            return Response().speak(say("details.wikipedia_none", name=mark.name))
        return self._open_article(self._details_feature())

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

    def _wikipedia_current(self, **a) -> Response:
        """Ctrl+Alt+W, from anywhere: the article of the current feature, the one the panel and hierarchy
        mode treat as current, whatever item is selected (P3-T28l, INF-1)."""
        return self._open_article(self.current_feature)

    def _open_article(self, area) -> Response:
        if area is None:
            return Response().speak(say("details.nothing"))
        title = area.record.get("wikipedia")
        if not title:
            return Response().speak(say("details.wikipedia_none", name=area.name))
        r = Response().speak(say("details.wikipedia_opening", name=area.name))
        r.open_url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"), safe="_(),:;@$!*'~")
        return r

    def _open_line(self, line: int | None = None, **a) -> Response:
        """Enter in Details: on the Wikipedia article line, opens the article as W does (P3-T28g, INF-1); on
        any other line, nothing. `line` counts from 0."""
        lines = self.details().split(chr(10))
        if line is None or not 0 <= line < len(lines) or not lines[line].startswith(
                say("details.wikipedia", value="")):
            return Response()
        return self._wikipedia()

    def details(self) -> str:
        """Details of the selected item, or of the smallest area here (DAT-9)."""
        mark = self._details_bookmark()
        if mark is not None:
            return self._bookmark_details(mark)
        if not self.selected:   # in network mode, the junction or the link you are on (P5-T2o, NAV-11)
            place = self._network_place()
            if place is not None:
                return self._network_details(place)
        area = self._details_feature()
        if area is None:
            return say("details.nothing")
        rec = area.record
        lines = [area.name, say("details.type", value=self._type_text(area))]
        # The areas it is related to are named only from layers that are on (SCP-6, P3-T33b); the claimants and the
        # sovereign are facts about it, said whatever is on.
        parents = [p for p in (self.store.feature(i) for i in rec.get("parents", [])) if p and self._layer_on(p)]
        if parents:
            lines.append(say("details.part_of", value=say("place.list_separator").join(p.name for p in parents)))
        if rec.get("disputed"):
            lines.append(say("details.disputed"))
            if rec.get("claimants"):   # each with equal credit, in the order of their names (DP119)
                claimants = [self.store.feature(i) for i in rec["claimants"]]
                lines.append(say("details.claimants", value=say("place.list_separator").join(
                    c.name if c is not None else i for c, i in zip(claimants, rec["claimants"]))))
            if rec.get("dispute"):
                d = rec["dispute"]
                key = "details.dispute_view" if d["name"] == area.name else "details.dispute_view_named"
                lines.append(say(key, source=d["source"], name=d["name"], view=d["view"]))
        sep = say("place.list_separator")
        related = lambda ids: [a for a in (self.store.feature(i) for i in ids or ())   # noqa: E731
                               if a is not None and self._layer_on(a)]
        if rec.get("exclave"):   # P3-T24g, DP207: where it lies is a fact about it, said whatever is on
            lines.append(say("details.exclave_of", sovereign=rec["exclave"].get("sovereign", ""), where=sep.join(
                str(a.name) for a in (self.store.feature(i) for i in rec["exclave"].get("beside", ())) if a is not None)))
        if exclaves := related(rec.get("exclaves")):
            lines.append(say("details.exclaves", value=sep.join(str(a.name) for a in exclaves)))
        if enclaves := related(rec.get("enclaves")):
            lines.append(say("details.enclaves", value=sep.join(
                f"{a.name}, {a.record.get('exclave', {}).get('sovereign') or a.name}" if a.record.get("exclave")
                else str(a.name) for a in enclaves)))
        if enclave_in := related(rec.get("enclave_in")):
            lines.append(say("details.enclave_in", value=sep.join(str(a.name) for a in enclave_in)))
        if rec.get("status") and rec.get("sovereign"):   # from the territories list (P3-T24d, DP199)
            lines.append(say(f"details.status.{rec['status']}", sovereign=words.name_after_of(rec["sovereign"])))
            if rec.get("claimed_by"):
                lines.append(say("details.claimed_by", claimant=rec["claimed_by"]))
        if rec.get("also_held_as"):   # held twice in one layer (DP104), said as disputed only in disputed land
            other = rec["also_held_as"]
            lines.append(say("details.also_held_as", name=other.get("name_en") or other.get("name")))
        layer = self.layers.get(area.layer)
        if layer is None or layer.geometry == "area":   # a line or a point has no area (P2-T5)
            lines.append(say("details.area", value=words.area_text(area.area_km2, self.settings["units"])))
            if rec.get("bbox"):   # its width and height, from its bounding box (P6-T11, DP312)
                width, height = geodesy.box_size_m(rec["bbox"])
                lines.append(say("details.size_across", width=words.distance_text(width, self.settings["units"]),
                                 height=words.distance_text(height, self.settings["units"])))
            compared = self._reference_compared(area)
            if compared:
                lines.append(compared)
            lines += self._centre_lines(rec)
            rel = self.store.relationships(area.id)
            if rel.get("outline_km"):   # the whole border, land and coast (P3-T24f, DP201)
                units = self.settings["units"]
                land = sum(km for _i, km in self._next_of(rel, area.id))
                coast = self._coast_of(rel, visible_only=False)[2]
                whole = rel["outline_km"]
                key = ("details.border" if land and coast else "details.border_land" if land >= 0.99 * whole
                       else "details.border_coast" if coast >= 0.99 * whole else "details.border_whole")
                lines.append(say(key, whole=words.distance_text(rel["outline_km"] * 1000.0, units),
                                 land=words.distance_text(land * 1000.0, units),
                                 coast=words.distance_text(coast * 1000.0, units)))
        lines += self._fact_lines(rec, places_only_elevation=layer is not None and layer.geometry == "point")
        s = self.world
        if self.selected and (not self.areas or self.areas[0].id != self.selected):
            lines.append(say("details.centre", value=words.coordinates_text(s.lat, s.lon, self.settings["coordinates"],
                                                                          self._coordinate_step())))
        lines.append(self._source_line(area))
        return "\n".join(lines)

    def _fact_lines(self, rec: dict, places_only_elevation: bool = True) -> list[str]:
        """The facts of a feature, each with its source and date, in the order of templates.yaml, then its
        Wikipedia article (P3-T2b, INF-1). A pack written before P3-T2 has none."""
        facts, out = rec.get("facts") or {}, []
        names = templates()["details"]["facts"]
        for key, name in names.items():
            fact = facts.get(key)
            if not fact or fact.get("value") in (None, "", []):
                continue
            if key == "elevation_m" and not places_only_elevation:   # for places only (P3-T28g, Q1)
                continue
            if key == "capital" and fact["value"] == [rec.get("names", {}).get("en")]:   # a town is its own seat
                continue
            value = words.fact_value_text(key, fact["value"], self.settings["units"])
            if not self.settings["show_sources"]:
                out.append(say("details.fact_bare", name=name, value=value))
            else:   # the fact's own date, such as a census's, else when it was fetched
                out.append(say("details.fact", name=name, value=value, source=fact["source"],
                               date=words.date_text(fact.get("date") or fact["fetched"])))
        if rec.get("wikipedia"):
            out.append(say("details.wikipedia", value=rec["wikipedia"]))
        return out

    def _named_apart(self, areas) -> dict:
        """Each area's name as a list says it: with its kind where another in the list has the same name, so
        Within at Valletta says "Malta, island" and "Malta, country" (DP242). {id: name}."""
        counts = Counter(str(a.name).casefold() for a in areas)
        return {a.id: say("within.name_kind", name=a.name, kind=self._type_text(a))
                if counts[str(a.name).casefold()] > 1 else a.name for a in areas}

    def _heading_count(self, name: str, children: list[dict], total: int) -> str:
        """A group's heading for one kind, such as "Rivers 3", or when its list shows fewer than there are, "Rivers, 2
        of 23 shown", so the numbers always agree with what you hear (P5-T8f, DP253). The Run report line is not one of
        those shown."""
        shown = sum(1 for c in children if not c.get("report"))
        if shown >= total:
            return say("contains.heading", layer=name, count=f"{total:,}")
        return say("contains.heading_limited", layer=name, shown=f"{shown:,}", total=f"{total:,}")

    def _apart_items(self, items: list[dict]) -> None:
        """In one list, two features of one name each say their kind, such as "St Peter Port, town" and "St Peter
        Port, parish of Guernsey", for any two features (P5-T8c, DP248, following DP242). The kind goes after the name
        at the start of the item's words; a heading's children count as part of the list. Items are changed in
        place; an item that is not a feature, or the same feature twice, is left as it is."""
        flat, stack = [], list(items)
        while stack:   # an item's own children, such as a line's crossings, are not features of the list
            i = stack.pop(0)
            if panel_table.is_heading(i.get("id")):
                stack = list(i.get("children") or []) + stack
            elif i.get("name"):
                flat.append(i)
        twice: dict[str, set] = {}   # a name with two ids is looked at; no feature is read for the rest
        for i in flat:
            twice.setdefault(str(i["name"]).casefold(), set()).add(i["id"])
        flat = [i for i in flat if len(twice[str(i["name"]).casefold()]) > 1]
        features = {i["id"]: self.store.feature(i["id"]) for i in flat}
        ids: dict[str, set] = {}
        for i in flat:
            f = features[i["id"]]
            if f is not None and str(f.name) == str(i["name"]):
                ids.setdefault(str(i["name"]).casefold(), set()).add(i["id"])
        for i in flat:
            if len(ids.get(str(i["name"]).casefold(), ())) < 2 or not str(i["label"]).startswith(str(i["name"])):
                continue
            feature = features[i["id"]]
            if feature is None:
                continue
            named = say("within.name_kind", name=i["name"], kind=self._type_text(feature))
            i["label"] = named + i["label"][len(str(i["name"])):]

    def _type_text(self, area) -> str:
        """What an area is, wherever its kind is said: Details, search's results, the World list and Up's choices.
        An island and a political area of its name that are the same land are one place (P4-T17ab, R3), so either
        is said with both kinds, the island's first: "island and county of England"."""
        pair = self._island_and_area(area)
        if pair is None:
            return self._own_type_text(area)
        island, political = pair
        return say("details.kinds_joined", island=self._own_type_text(island),
                   political=self._own_type_text(political))

    def _same_named_land(self, area, layers) -> list:
        """The areas of the given layers that the build found to be the same land as an area (relationships
        "same"), under its name, and whose layer is on: the Isle of Wight the island, for the county. Only their
        layers' records are read. The area may be a search result, with its identifier and name."""
        same = self.store.relationships(area.id).get("same", ()) if area is not None else ()
        if not same:
            return []
        name, out = str(area.name).casefold(), []
        for identifier in same:
            if self.store.layer_of(identifier) not in layers:
                continue
            other = self.store.feature(identifier)
            if other is not None and str(other.name).casefold() == name and self._layer_on(other):
                out.append(other)
        return out

    def _island_and_area(self, area):
        """(island, political area) when an area is one of an island, or group of islands, and a political area
        of one name on the same land (P4-T17ab, R3), else None. Of several, the island before the group, and the
        smallest political area, as the Political view says it first: Sark's county before its region."""
        islands, political = views_mod.island_layers(), views_mod.political_layers()
        if area is None or area.layer not in (*islands, *political):
            return None
        if area.layer in political:
            # Most political areas have no island like them: the feature table says so with no record read.
            if not self.store.box_like((getattr(area, "record", None) or {}).get("bbox"), islands):
                return None
            found = self._same_named_land(area, islands)
            return (min(found, key=lambda o: islands.index(o.layer)), area) if found else None
        found = self._same_named_land(area, political)
        return (area, max(found, key=lambda o: political.index(o.layer))) if found else None

    def _own_type_text(self, area) -> str:
        """What an area is by itself: its tier and the area above it, such as "constituent country of
        the United Kingdom" or "region of France" (P3-T17); or, in a pack written before tiers, its layer's
        word. The area above is the nearest of its parents of a higher tier, so Berlin, a region used as its
        own county, is a region of Germany, not of Berlin."""
        words_for = templates()["details"]
        rec = area.record
        if rec.get("status") and rec["status"] != "integral part" and rec.get("sovereign"):
            # A territory, such as Jersey or Puerto Rico, by its status (P3-T24d, DP199): "Crown Dependency of the
            # British Crown", "overseas territory of the United States".
            return say("details.tier_of", tier=rec["status"], owner=words.name_after_of(rec["sovereign"]))
        if rec.get("type") in words_for["own_types"]:   # such as Crimea, "disputed land" (P3-T2c)
            return rec["type"]
        tier = rec.get("tier")
        sovereign = rec.get("sovereign")
        if (area.layer == describer.COUNTRY_LAYER and sovereign and sovereign != area.name
                and (rec.get("sovereign_id") or rec.get("type") not in (None, "country"))):
            # A country's distant part, an area of its own though not inside its country (DP191): its region's
            # tier, "region of the United States", or "part of" where it has none, such as Wake Island. A country
            # unit (DP86) by its type: "overseas region of France". Gibraltar, a country, is said as one.
            if rec.get("sovereign_id"):
                word = rec.get("tier_name") or (words_for["tiers"][tier] if tier in words_for["tiers"]
                                                and tier != "country" else words_for["distant_part"])
            else:
                word = rec["type"]
            return say("details.tier_of", tier=word, owner=words.name_after_of(sovereign))
        if tier not in words_for["tiers"]:
            return words_for["layers"].get(area.layer, area.layer)
        tiers = self.store.tiers
        mine = tiers.index(tier) if tier in tiers else len(tiers)
        above, seen = self.store.feature(area.record["parent"]) if area.record.get("parent") else None, 0
        while above is not None and seen < 4:
            if above.record.get("sovereign_id"):   # a region of a distant part: "region of France" (DP191)
                return say("details.tier_of", tier=area.record.get("tier_name") or words_for["tiers"][tier],
                           owner=words.name_after_of(above.record["sovereign"]))
            theirs = above.record.get("tier")
            if theirs in tiers and tiers.index(theirs) < mine:
                return say("details.tier_of", tier=area.record.get("tier_name") or words_for["tiers"][tier],
                           owner=words.name_after_of(above.name))
            parent = above.record.get("parent")
            above, seen = (self.store.feature(parent) if parent else None), seen + 1
        return area.record.get("tier_name") or words_for["tiers"][tier]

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

    def _crossed_items(self, heading: float | None) -> list[dict]:
        """The list's items under a heading for each layer, in the layer order, such as "Rivers 3" (P4-T17bf, DP233),
        each nearest first (P4-T14h), with its distance and direction from where you are now, relative to the way
        you face (ANN-2, NAV-12). Under each its first PANEL_FIRST, then Run report holding every one of the move's
        of that layer."""
        units, style, w = self.settings["units"], self.settings["bearing"], self.world
        by_layer: dict[str, list[dict]] = {}
        for c in self.crossed:
            distance, bearing, _ = geodesy.inverse(w.lat, w.lon, c.lat, c.lon)
            fields = {"name": c.area.name, "distance": words.distance_text(distance, units),
                      "direction": words.direction_text(bearing, style, heading),
                      "closest": words.distance_text(c.closest_m, units)}
            kind = {"crossed": "crossed", "passed over": "passed_over", "passed": "passed"}[c.kind]
            if distance < HERE_M:   # the step ended on it: "here", not "0 metres north" (P2-T18e)
                kind += "_here"
            by_layer.setdefault(c.area.layer, []).append(panel_table.item(
                c.area.id, say(f"crossed.{kind}", **fields), c.area.name, distance,
                bearing - (describer.facing(w) or 0.0)))
        out = []
        for layer in self._layers_in_order(by_layer):
            items = sorted(by_layer[layer.id], key=lambda i: (i["distance_m"], i["id"]))
            children = self._reports.capped("crossed", layer.id, items, [i["id"] for i in items],
                                            "report.title_crossed", layer=layer.name)
            out.append(panel_table.heading("crossed:" + layer.id,
                                           self._heading_count(layer.name, children, len(items)),
                                           children, name=layer.name))
        return out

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

    def _focus_panel(self, **_a) -> Response:
        item, group = self.panel_item, self.panel_group
        known = {(g["id"], i["id"]) for g in self.panel() for i in panel_table.walk(g["items"])}
        if (group, item) not in known:
            group = next((g for g, i in known if i == item), None)
        if group is None:
            item = self.areas[0].id if self.areas else None
        return Response(focus={"region": "panel", "group": group or "within", "item": item}, panel_stale=True)

    def _select(self, item: str | None = None, group: str | None = None, **_a) -> Response:
        """The item focused in the Information panel, and its group (within, nearby or crossed).
        A group heading comes with no item: F3 still goes back to the item last focused, but
        Hear its direction is then on the heading, not on that item (P2-T17f)."""
        self.panel_on_item = bool(item)
        self.panel_at_group = group or self.panel_at_group
        if item:
            self.panel_item, self.panel_group = item, group
        if panel_table.is_heading(item):   # a heading inside a group, such as Contains' "Regions 13"
            item = None
        if item == self.selected:
            return Response()
        self.selected = item
        r = Response(redraw=True, details_stale=True)
        if self.shape is not None and item:
            r.sweep = self._shape_item_beep(item)   # where the part or group lies (P6-T30, P6-T33)
        return r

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

    # Network mode (P5-T2c; NAV-5, NAV-12, DP274, DP275, DP283; user experience description 5.5) ------------
    # N enters network mode on the line that is the current feature, where you are on it, and leaves it again.
    # Entering never moves you: it faces you along the line towards the nearer junction, in free facing. Leaving
    # with N or M puts back the orientation you had; a jump leaves it too, and says so first.

    def _network_toggle(self, **_a) -> Response:
        if self.world.network is not None:
            return self._network_leave(Response(panel_stale=True, details_stale=True, settings_changed=True))
        return self._network_enter()

    def _not_on_a_line(self) -> Response:
        return Response().earcon("blocked").speak(say("network.not_on_line"), ASSERTIVE)

    def _network_enter(self) -> Response:
        w = self.world
        nets = self.store.network
        if not nets.types_at(w.lat, w.lon):
            return Response().earcon("blocked").speak(say("network.none"), ASSERTIVE)
        feature = self.current_feature
        if feature is None:
            return self._not_on_a_line()
        layer = self.layers.get(feature.layer)
        area = layer is None or layer.geometry == "area"
        # An area is entered only on its border, and only when chosen, as Enter in Bordering chooses it (DP274):
        # the first area Space says, current by default, is not a line you are on.
        if area and self._current is None:
            return self._not_on_a_line()
        found = network_mode.entry(nets, feature, w.lat, w.lon, area, coast=self._coast_is_chosen())
        if found is None:
            return self._not_on_a_line()
        text = self._network_begin(found, feature)
        return Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True).speak(text, ASSERTIVE)

    def _coast_is_chosen(self) -> bool:
        """Whether Enter on a stretch of coast chose the coast where you are now (P5-T2d)."""
        return self._coast_chosen is not None and self._coast_chosen == self._current

    def _network_stay(self, r: Response, network_type: str) -> Response:
        """Enter in the Information panel on another line of the network you were in keeps you in network mode, on
        that line (DP283): the jump's words, then what entering says. Any other item leaves it, as a jump does."""
        w = self.world
        feature = self.current_feature
        if feature is None or self._current is None:
            return r
        area = self._geometry(feature) == "area"
        found = network_mode.entry(self.store.network, feature, w.lat, w.lon, area, only=network_type,
                                   coast=self._coast_is_chosen())
        if found is None:
            return r
        self._network_left = False
        text = self._network_begin(found, feature)
        r.redraw = r.panel_stale = r.details_stale = r.settings_changed = True
        for a in r.announcements:
            if a["channel"] == SPEECH:
                a["text"] = f"{a['text']} {text}"
                return r
        return r.speak(text, ASSERTIVE)

    def _network_begin(self, found, feature) -> str:
        """Start network mode on the line found, where you are, and give what entering says."""
        w = self.world
        nets = self.store.network
        on, classes = found.on, found.classes
        line = self._network_line_name(found.network_type, feature, on.link)
        here = network_mode.junction_here(nets, on, classes)
        if here is not None:
            junction, end = here
            state = NetworkState(found.network_type, w.orientation, junction=junction.id, classes=classes)
            heading = end.bearing
            state.at(junction.id, heading, chosen=Way(end.link.id, end.at_start))
            if network_mode.is_border(found.network_type):
                go = network_mode.ahead(nets, end.link, 0.0 if end.at_start else end.link.length_m, end.at_start,
                                        classes)
                text = self._border_entered(state, feature, end.link, end.at_start, go, heading)
            elif found.network_type == "coast":   # P5-T13r
                go = network_mode.ahead(nets, end.link, 0.0 if end.at_start else end.link.length_m, end.at_start,
                                        classes)
                text = self._coast_entered(end.link, end.at_start, go, heading)
            else:
                text = say("network.entered_at", said=self._junction_said(junction, None, heading, classes))
        else:
            onward = network_mode.ahead(nets, on.link, on.along_m, True, classes)
            back = network_mode.ahead(nets, on.link, on.along_m, False, classes)
            towards_end = onward.distance_m <= back.distance_m
            if on.link.one_way is not None and found.network_type == "roads" and classes is not None:
                towards_end = on.link.one_way == "forwards"   # a one-way road faces the traffic's way (P5-T13at)
            go = onward if towards_end else back
            heading = on.link.bearing_at(on.along_m, towards_end)
            state = NetworkState(found.network_type, w.orientation, link=on.link.id, along_m=on.along_m,
                                 towards_end=towards_end, arrival=heading, classes=classes)
            if network_mode.is_border(found.network_type):
                text = self._border_entered(state, feature, on.link, towards_end, go, heading)
            elif found.network_type == "coast":   # P5-T13r
                text = self._coast_entered(on.link, towards_end, go, heading)
            else:
                text = say("network.entered_on", line=self._flowing(line, on.link, towards_end),
                           where=self._leads_to(go, line, classes),
                           distance=words.distance_text(go.distance_m, self._units()))
        w.enter_network(state, heading)
        self._panel_cache = None
        return text

    def _network_leave(self, r: Response) -> Response:
        """Leave network mode with N or M: the orientation you had is put back, and said with the way you face."""
        self.world.leave_network()
        self._panel_cache = None
        r.redraw = True
        orientation = say(f"movement.orientation_changed.{self.world.orientation}",
                          heading=describer.facing_text(self.world))
        return r.speak(say("network.left_to", orientation=orientation), ASSERTIVE)

    def _network_leave_on_jump(self) -> None:
        """A jump leaves network mode (DP283); run() says so before the jump's own words."""
        if self.world.leave_network():
            self._network_left = True
            self._panel_cache = None

    def _left_network_said(self, r: Response) -> Response:
        """"Left network mode." before the first thing a jump says, in one announcement, so neither cuts off the
        other."""
        left = say("network.left")
        for a in r.announcements:
            if a["channel"] == SPEECH:
                a["text"] = f"{left} {a['text']}"
                return r
        return r.speak(left, ASSERTIVE)

    # Scratch journeys (P5-T2k, DP280, architecture 7.7) -------------------------------------------------------------
    # Moves with Shift held try a route: the first keeps where you are, and letting go of Shift goes back there.

    @property
    def scratch_open(self) -> bool:
        """A scratch journey is open: Shift let go now goes back (network.scratch_end). The shells ask, so a Shift
        let go with none open sends nothing."""
        return self._scratch is not None

    def _scratch_move(self, direction: str, held: bool = False, repeat: bool = False, **_a) -> Response:
        """An arrow with Shift held in network mode: the first keeps a copy of the network state, the place and the
        way you face; each is then the arrow as usual, but does not go into Passed over or the location history and
        does not change the current feature. Outside network mode it does nothing and plays nothing. A held key does
        not repeat, as in network mode."""
        w = self.world
        if w.network is None or held or repeat:
            return Response()
        if self._scratch is None:
            self._scratch = {"network": w.network.copy(), "lat": w.lat, "lon": w.lon, "heading": w.heading,
                             "current": (self._current, self._current_bookmark, self._coast_chosen)}
        return self._network_key(direction, False, scratch=True)

    def _scratch_end(self, **_a) -> Response:
        """Shift let go after a scratch journey: back where it began, facing the same way, with no sound, and where
        you are said as Space says it. The shells send it each time Shift is let go; run() answers nothing when no
        scratch journey is open."""
        if self._scratch is None or self.world.network is None:
            self._scratch = None
            return Response()
        self._scratch_put_back()
        r = self._where_am_i()
        r.redraw = r.details_stale = True
        return r

    def _scratch_put_back(self) -> None:
        start, self._scratch = self._scratch, None
        w = self.world
        self._go_to(start["lat"], start["lon"], None, None)
        w.network = start["network"]
        w.face(start["heading"])
        # The current feature is kept with its place, and a move away forgets it: back at the place, it is put back.
        self._current, self._current_bookmark, self._coast_chosen = start["current"]
        self._turning = None
        self._panel_cache = None

    def _network_key(self, direction: str, held: bool, scratch: bool = False) -> Response:
        """The arrow keys in network mode (P5-T2e). At a junction, Right and Left go round its links, clockwise and
        anticlockwise, the way you came among them; part way along a link, either turns you round. Up travels
        along the chosen link, or on the way you face; Down back the way you came (P5-T2h). Up with no choice, and
        Down at a junction you did not arrive at, play the blocked sound. A held arrow does not repeat."""
        if held:
            return Response()
        if not scratch and self._scratch is not None:   # Shift was let go unheard: the journey goes back first
            self._scratch_put_back()
        state = self.world.network
        if direction in ("west", "east"):
            if state.at_junction:
                return self._network_round(clockwise=direction == "east")
            return self._network_turn_round(clockwise=direction == "east")
        return self._network_travel(back=direction == "south", scratch=scratch)

    # The setting names of the stop point categories (P5-T3a, NAV-6); a culvert goes with the tunnels.
    STOP_SETTINGS = {"bus stop": "network_stop_bus_stop", "pedestrian crossing": "network_stop_crossing",
                     "level crossing": "network_stop_level_crossing", "station": "network_stop_station",
                     "bridge": "network_stop_bridge", "tunnel": "network_stop_tunnel",
                     "culvert": "network_stop_tunnel"}

    def stop_categories(self) -> frozenset:
        """The stop point categories that stop travel in network mode: none while "Stop at points of interest" is
        off, else those chosen in the Network tab (P5-T3a). Each layer checked in "Stop beside the road at" that a
        pack open holds is one more, as "beside:" and its id (P5-T13t)."""
        if not self.settings["network_stop"]:
            return frozenset()
        chosen = [c for c, name in self.STOP_SETTINGS.items() if self.settings[name]]
        offered = {layer.id for layer in self.beside_layers()}
        chosen += [BESIDE + lid for lid in self.settings["network_stop_beside"] if lid in offered]
        return frozenset(chosen)

    def _network_travel(self, back: bool, scratch: bool = False) -> Response:
        """Up or Down in network mode (P5-T2h, user experience description 5.5). From a junction, Up goes along the
        chosen link and Down back along the way you came; part way along a link, Up goes on the way you face and
        Down goes back. Down keeps the way you face, as stepping backwards does (P5-T13h), except on a border or the
        coast, where it turns you round. Travel stops at the next junction with a choice, passing through bends and
        name changes, or part way at the step distance when "Respect step distance on networks" is on (DP284).

        As after a step: the place before is kept in the location history, the crossing sounds play, what changed
        is said after the junction or the place part way along, and the search for what you passed runs in the
        background along the real shape travelled, for Passed over. The current feature becomes the line travelled
        along: a road, railway or river by its own feature; on a border or the coast, the area chosen stays. On a scratch journey none of these three is touched (P5-T2k)."""
        w, state, nets = self.world, self.world.network, self.store.network
        border = network_mode.is_border(state.network_type)
        # Down keeps the way you face (P5-T13h), but on a border or the coast, where it goes back the way you came
        backwards = back and not border and state.network_type != "coast"
        leaving = None   # the junction Up leaves, kept in the route behind you for Down to go back over
        if state.at_junction:
            if not back:
                leaving = (state.junction, state.came, state.chosen)
            junction = nets.junction(state.junction)
            end = network_mode.end_of_way(junction, state.came if back else state.chosen) \
                if junction is not None else None
            if end is None:
                return Response().earcon("blocked")
            link, along, forwards = end.link, (0.0 if end.at_start else end.link.length_m), end.at_start
            # Up back the way you came along a carriageway of a pair: along the other one, with its traffic (P5-T13at)
            other = network_mode.other_carriageway(nets, link, along, forwards) \
                if not back and self._keeps_to_traffic(state) else None
            if other is not None:
                link, along, forwards = other[0].link, other[0].along_m, other[1]
        else:
            link = nets.link(state.link)
            if link is None:
                return Response().earcon("blocked")
            along, forwards = state.along_m, state.towards_end != back
        limit = w.step_m if self.settings["network_step_distance"] else None
        went = network_mode.travel(nets, link, along, forwards, state.classes, limit_m=limit,
                                   stops=self.stop_categories())
        if went.junction is None and went.distance_m < 0.5:   # nowhere to go, such as a damaged record ahead
            return Response().earcon("blocked")
        if leaving is not None:
            state.trail.append(leaving)
            del state.trail[:-TRAIL_LIMIT]
        area_before = state.area
        if border:   # round the same area, or off round another along a third border (P5-T2l, DP279)
            state.area, state.area_left = network_mode.kept(state.area, state.area_left, went.link, went.forwards)
        before = self._place_now()
        kept = self.current_feature
        coast = self._coast_is_chosen()
        if not scratch:
            self._remember_place(before)
        self._held_path = []
        if went.junction is not None:
            lat, lon = went.junction.lat, went.junction.lon
        else:
            lat, lon = went.link.point_at(went.along_m)
        self._go_to(lat, lon, None, None)
        if state.network_type in TRAVELLED_BY_FEATURE:
            feature = went.link.feature
        elif border and state.area is not None:   # the area you go round, which a third border changes
            feature = state.area
        else:
            feature = kept.id if kept is not None else None
        if feature is not None and not scratch:
            self.set_current_feature(feature)
            if coast:
                self._coast_chosen = self._current
        if went.junction is not None:
            if backwards:
                said = self._network_arrive_backwards(went.junction, went.came, went.heading)
            else:
                said = self._network_arrive(went.junction, went.came, went.heading, area_before=area_before)
            if not border:
                said = self._moved_said(went.distance_m, said, name=getattr(went.junction, "name", None))
        else:
            facing = (went.heading + 180.0) % 360.0 if backwards else went.heading
            state.on(went.link.id, went.along_m, went.forwards != backwards, facing)
            w.face(facing)
            self._panel_cache = None
            state.stop = went.stop
            if went.stop is not None and went.stop.feature and not scratch \
                    and self.store.feature(went.stop.feature) is not None:
                self.set_current_feature(went.stop.feature)   # a bus stop is the current feature (P5-T3c)
            said = self._stop_said(went.link, went.stop, went.distance_m) if went.stop is not None \
                else self._part_way_said(went.link)
        r = self._moved()
        changed = self._changes_said()
        r.speak(f"{said} {changed}" if changed else said, ASSERTIVE)
        path = list(went.path)
        along = went.features   # the lines travelled along are not crossed or passed
        r = self._crossing_sounds(r, path, along)
        return r if scratch else self._crossed_after(r, path, along)

    def _changes_said(self, always: bool | None = None) -> str:
        """What changed since the last place described, as a step says it (ANN-1), for travel in network mode to
        say after where it stops; "" when nothing did. always=False says nothing where nothing changed, even with
        "say the place after every step" on, as for each move of a drive (P5-T6c)."""
        old_near = self.near
        new = self._here()
        always = self.settings["say_place_always"] if always is None else always
        text = describer.announcement(self._said(self.areas), self._said(new), self.why_none_here,
                                      self.settings["say_area"], always,
                                      old_near=old_near, new_near=self.near)
        self.areas = new
        return text or ""

    def _network_arrive(self, junction, came, arrival: float, area_before=None) -> str:
        """Arrive at a junction along came (the junction's end of the link you came along), facing arrival, the
        last stretch of the real line: Up's choice is set as DP282 says (network_mode.arrival_choice), and what is
        said there is given (P5-T2g). Travel calls it (_network_travel, P5-T2h). On a border, Up's choice is the
        way on round the area, and what is said is what changes (P5-T2l); area_before is the area you went round
        before this journey."""
        state = self.world.network
        border = network_mode.is_border(state.network_type)
        coast = state.network_type == "coast"
        if border:
            choice = network_mode.round_end(junction, came, state.area, state.area_left, state.classes)
        elif coast:   # on along the coast, however sharply it turns (P5-T13r)
            choice = self._coast_on(junction, came)
        else:
            choice = network_mode.arrival_choice(junction, came, arrival, state.classes)
        state.at(junction.id, arrival, came=None if came is None else Way(came.link.id, came.at_start),
                 chosen=None if choice is None else Way(choice.link.id, choice.at_start))
        self.world.face(arrival)
        self._panel_cache = None
        if border:
            return self._border_arrived(came, choice, area_before)
        if coast:
            return self._coast_arrived(junction, came, choice)
        return self._junction_said(junction, came, arrival, state.classes)

    def _network_arrive_backwards(self, junction, came, heading: float) -> str:
        """Arrive at a junction by Down, going backwards along came (the junction's end of the link travelled),
        the last stretch of it running heading: you still face the way you did, back along that link, and it is
        Up's choice, so Up takes you forward again (P5-T13h). The way behind you, which Down goes on along, is the
        way you had come into this junction, where the route behind you says so; else the link Up would choose
        were you to turn round, if any. The roads are said from the way you face, every one of them, the way behind
        you among them, as the road you came back along is ahead (P5-T13au)."""
        state = self.world.network
        facing = (heading + 180.0) % 360.0
        ahead = Way(came.link.id, came.at_start)
        if state.trail and state.trail[-1][0] == junction.id and ahead.same(state.trail[-1][2]):
            behind = state.trail.pop()[1]
            behind_end = network_mode.end_of_way(junction, behind)
        else:
            behind_end = network_mode.arrival_choice(junction, came, heading, state.classes)
            behind = None if behind_end is None else Way(behind_end.link.id, behind_end.at_start)
        state.at(junction.id, facing, came=behind, chosen=ahead, backwards=True)
        self.world.face(facing)
        self._panel_cache = None
        return self._junction_said(junction, None, facing, state.classes)

    # Borders (P5-T2l; DP275, DP279; user experience description 5.5) ------------------------------------------
    # You go round the area you chose, keeping it on the same side; each border is said by the area on the other
    # side, the area you go round once on entering. At a tripoint you hear what changes; a third border, said by
    # the two areas it separates, takes you off round the area on the same side of it.

    def _area_name(self, identifier) -> str:
        feature = self.store.feature(identifier) if identifier is not None else None
        return feature.name if feature is not None and feature.name else say("network.border_nothing")

    def _border_where(self, go, area, area_left: bool, classes) -> str:
        """Where a border leads, going round an area: "where Kent begins", the next tripoint where the area on
        the other side stays the same, where the mapped areas end, or the end of the border."""
        junction = go.junction
        if junction is None:
            return say("network.border_end")
        came = network_mode.end_of(junction, go.by, not go.forwards)
        on = network_mode.round_end(junction, came, area, area_left, classes)
        if on is None:
            return say("network.border_end")
        before = network_mode.other_side(area, area_left, go.by, go.forwards)
        after = network_mode.other_side(area, area_left, on.link, on.at_start)
        if after is None:
            return say("network.border_where_none")
        if after == before:
            return say("network.border_next_tripoint")
        return say("network.border_where_begins", name=self._area_name(after))

    def _facing_words(self, heading: float) -> str:
        """The way you face, "south-west", in the Directions setting's words; the clock face, which is measured
        from the way you face, as a compass point (P5-T13o)."""
        style = self.settings["bearing"]
        return words.bearing_text(heading, "points8" if style == "clock" else style)

    @staticmethod
    def _side_word(left: bool) -> str:
        return say("network.sides.left" if left else "network.sides.right")

    def _border_sides(self, area, area_left: bool, link, forwards: bool) -> str:
        """The two areas beside you going along a border link, the one on the other side first: "Hampshire on the
        right, West Sussex on the left." (P5-T13o)."""
        area, area_left = network_mode.kept(area, area_left, link, forwards)
        other = network_mode.other_side(area, area_left, link, forwards)
        return say("network.border_sides", other=words.sentence_start(self._area_name(other)),
                   other_side=self._side_word(not area_left), area=self._area_name(area),
                   area_side=self._side_word(area_left))

    def _border_entered(self, state, feature, link, forwards: bool, go, heading: float) -> str:
        """Entering on a border: the area chosen is the one you go round, on whichever side it is the way you face,
        said once: "Network mode, border of West Sussex. Facing south-west. Hampshire on the right, West Sussex on
        the left. 19 kilometres to where English Channel begins." (P5-T13o)."""
        state.area, state.area_left = network_mode.kept(feature.id, True, link, forwards)
        return say("network.entered_border", area=self._area_name(state.area), facing=self._facing_words(heading),
                   sides=self._border_sides(state.area, state.area_left, link, forwards),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._border_where(go, state.area, state.area_left, state.classes))

    def _border_part_way(self, link) -> str:
        """Part way along a border: "Border of West Sussex. Facing north. Surrey on the right, West Sussex on the
        left. 3 kilometres along, 37 kilometres to where Kent begins." """
        state, nets = self.world.network, self.store.network
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        units = self._units()
        return say("network.border_part_way", area=self._area_name(state.area),
                   facing=self._facing_words(link.bearing_at(state.along_m, state.towards_end)),
                   sides=self._border_sides(state.area, state.area_left, link, state.towards_end),
                   along=words.sentence_start(words.distance_text(behind.distance_m, units)),
                   distance=words.distance_text(go.distance_m, units),
                   where=self._border_where(go, state.area, state.area_left, state.classes))

    def _border_arrived(self, came, choice, area_before) -> str:
        """Arriving at a tripoint going round an area: what changes, "Now Kent on the right."; after a third
        border, the area you now go round first; where the border goes no further round it, that it ends."""
        state = self.world.network
        if choice is None:
            return say("network.border_ends_here")
        after = network_mode.other_side(state.area, state.area_left, choice.link, choice.at_start)
        name = self._area_name(after)
        side = self._side_word(not state.area_left)
        if area_before is not None and area_before != state.area:
            return say("network.border_now_round", area=self._area_name(state.area), other=name, side=side)
        if came is not None and after == network_mode.other_side(state.area, state.area_left, came.link,
                                                                   not came.at_start):
            return say("network.border_still", other=words.sentence_start(name), side=side)
        return say("network.border_now", other=name, side=side)

    def _border_choice(self, end) -> tuple[str, str, bool]:
        """A link at a tripoint, going round the area: its name, where it leads, and whether it is the way you
        came. The way on round the area is said by the area on the other side, on its side going along that link,
        "Kent on the right"; a third border by the two areas it separates, the one it takes you round first,
        "between Surrey and Kent"."""
        state = self.world.network
        area, area_left = network_mode.kept(state.area, state.area_left, end.link, end.at_start)
        other = self._area_name(network_mode.other_side(area, area_left, end.link, end.at_start))
        back = state.came is not None and state.came.same(Way(end.link.id, end.at_start))
        if area == state.area:
            name = say("network.border_other", other=other, side=self._side_word(not area_left))
        else:
            name = say("network.border_between", one=self._area_name(area), two=other)
        if back:
            return name, "", True
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return name, self._border_where(go, area, area_left, state.classes), False

    # The coast (P5-T13o, P5-T13r) ---------------------------------------------------------------------------------
    # Each coast link has its land on its left and its sea on its right, going forwards. The land and the sea are said
    # by the side they are on, from the way you face, as the areas of a border are; its junctions are tripoints, where
    # a border reaches the coast, said by the two areas, and mouths, said by the river there. Up goes on along the
    # coast, however sharply it turns.

    def _coast_sides(self, link, forwards: bool) -> str:
        """"Hampshire on the left, English Channel on the right." """
        land, sea = link.left, link.right
        return say("network.coast_sides", land=words.sentence_start(self._area_name(land)),
                   land_side=self._side_word(forwards), sea=self._area_name(sea), sea_side=self._side_word(not forwards))

    def _coast_on(self, junction, came):
        """The way on along the coast at a junction: the one other coast link; None at its end, or where more than
        one leaves, as where an island touches, which Right and Left choose between."""
        others = [e for e in network_mode.choices(junction, None) if e is not came]
        return others[0] if len(others) == 1 else None

    def _coast_mouth_river(self, junction) -> str | None:
        """The name of the river or stream that reaches the coast at a mouth, by the waterway there: the coast's
        mouth is where the waterway crosses the coast, which the waterways network goes on past."""
        nets = self.store.network
        if "waterways" not in nets.types_at(junction.lat, junction.lon):
            return None
        on = nets.nearest(junction.lat, junction.lon, "waterways", within_m=COAST_MOUTH_M)
        if on is None or not (on.link.name or on.link.ref):
            return None
        return self._the_river(self._link_name(on.link))

    def _coast_junction_words(self, junction, came=None) -> str:
        """A tripoint of the coast by its two areas, "Where Portsmouth and Hampshire meet on the coast", the land
        you came along first; a mouth by its river and sea, "Mouth of Eastney Lake, English Channel"."""
        ends = network_mode.choices(junction, None)   # the coast network holds only the coast
        if junction.kind == "mouth":
            # The sea beside the coast, not the mouth's own water, which on the coast is often the creek itself.
            seas = [self._area_name(e.link.right) for e in ends if e.link.right is not None]
            river, water = self._coast_mouth_river(junction), (seas[0] if seas else None)
            if river:
                return say("network.mouth_of", name=river, water=water) if water \
                    else say("network.mouth_of_only", name=river)
            return say("network.coast_river_mouth", water=water) if water else say("network.coast_river_mouth_only")
        lands = list(dict.fromkeys(e.link.left for e in sorted(ends, key=lambda e: e is not came)))
        if len(lands) >= 2:
            return say("network.coast_tripoint", one=self._area_name(lands[0]), two=self._area_name(lands[1]))
        if len(ends) <= 1:
            return say("network.coast_ends")
        return say("network.junction", names=say("network.coast"))

    def _coast_where(self, go) -> str:
        """Where the coast leads: "where West Sussex begins", "the mouth of Eastney Lake", "a river mouth", the end
        of the coast, or what the next junction is."""
        junction = go.junction
        if junction is None:
            return say("network.coast_end")
        if junction.kind == "mouth":
            river = self._coast_mouth_river(junction)
            return say("network.coast_to_mouth", name=river) if river else say("network.coast_to_river_mouth")
        came = network_mode.end_of(junction, go.by, not go.forwards)
        on = self._coast_on(junction, came)
        if on is not None and on.link.left != go.by.left:
            return say("network.border_where_begins", name=self._area_name(on.link.left))
        if len(network_mode.choices(junction, None)) <= 1:
            return say("network.coast_end")
        what = self._coast_junction_words(junction, came)
        return what[:1].lower() + what[1:]

    def _coast_entered(self, link, forwards: bool, go, heading: float) -> str:
        """Entering on the coast: "Network mode, coast. Facing east. Hampshire on the left, English Channel on the
        right. 6.8 kilometres to where West Sussex begins." """
        return say("network.entered_coast", facing=self._facing_words(heading), sides=self._coast_sides(link, forwards),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._coast_where(go))

    def _coast_part_way(self, link) -> str:
        state, nets = self.world.network, self.store.network
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        units = self._units()
        return say("network.coast_part_way",
                   facing=self._facing_words(link.bearing_at(state.along_m, state.towards_end)),
                   sides=self._coast_sides(link, state.towards_end),
                   along=words.sentence_start(words.distance_text(behind.distance_m, units)),
                   distance=words.distance_text(go.distance_m, units), where=self._coast_where(go))

    def _coast_arrived(self, junction, came, choice) -> str:
        """Arriving at a tripoint or mouth of the coast: what it is, then what changes: "Where Portsmouth and
        Hampshire meet on the coast. Now Hampshire on the left." """
        what = self._coast_junction_words(junction, came)
        if choice is None or came is None:
            return say("network.at_junction", junction=what)
        said = [say("network.at_junction", junction=what)]
        if choice.link.left != came.link.left:
            said.append(say("network.coast_now", land=self._area_name(choice.link.left),
                            side=self._side_word(choice.at_start)))
        elif choice.link.right != came.link.right:
            said.append(say("network.coast_now", land=self._area_name(choice.link.right),
                            side=self._side_word(not choice.at_start)))
        return " ".join(said)

    def _coast_here(self, junction) -> str:
        """Space at a tripoint or mouth of the coast: what it is, and the way on, Up's choice."""
        state = self.world.network
        came = network_mode.end_of_way(junction, state.came)
        what = self._coast_junction_words(junction, came)
        end = network_mode.end_of_way(junction, state.chosen)
        if end is None:
            return say("network.at_junction", junction=what)
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return say("network.coast_at", junction=what, facing=self._facing_words(end.bearing),
                   sides=self._coast_sides(end.link, end.at_start),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._coast_where(go))

    def _coast_link(self, link, forwards: bool) -> str:
        """A coast link among the choices, by the land beside it going along it: "coast, Portsmouth on the left"."""
        return say("network.coast_link", land=self._area_name(link.left), side=self._side_word(forwards))

    def _network_round(self, clockwise: bool) -> Response:
        """Right or Left at a junction: the next link round, chosen, faced and said (user experience description
        5.5). The world faces the link at once; the beacon follows over the turn time (_turn, P5-T2i)."""
        w, state, nets = self.world, self.world.network, self.store.network
        junction = nets.junction(state.junction)
        chosen = network_mode.end_of_way(junction, state.chosen) if junction is not None else None
        came = network_mode.end_of_way(junction, state.came) if junction is not None else None
        nxt = None if junction is None else network_mode.next_choice(junction, chosen, w.heading, clockwise,
                                                                      state.classes, came=came)
        if nxt is None:
            return Response().earcon("blocked")
        state.chosen = Way(nxt.link.id, nxt.at_start)
        self._turning = (w.heading, clockwise)
        w.face(nxt.bearing)
        self._panel_cache = None
        return self._link_heard(Response(redraw=True, panel_stale=True), nxt.bearing, self._choice_words(nxt))

    def _link_heard(self, r: Response, bearing: float, text: str) -> Response:
        """A link chosen at a junction heard from its direction (P5-T2j, DP270, roadRoaming.md 5.4): a short tone,
        then its words in the spatial voice from the same place, as Hear its direction does, so each link's words
        move round you as you press Right. Its direction is measured from the way you faced on arrival, as the
        words are (DP276): you face the link at once, so from the way you face it would always be ahead. The tone
        is the earcon network_link, which can be switched off; the words are still said. Muted, the screen reader
        says them, as before."""
        from mapcore.sound.scene import place

        if self.settings["mute"]:
            return r.speak(text, ASSERTIVE)
        arrival = self.world.network.arrival
        sound = place("network_link", bearing, 0.0, arrival, self.world.zoom_m, self.curve(),
                      self.settings["sound_mode"]).to_dict()
        sound["file"] = self.earcon_file("network_link")
        sound["gain"] *= sound["file"]["gain"]   # the earcon's own volume (P2-T17p)
        r.sounds.append(sound)
        r.voice = self._spatial_voice(text, bearing, 0.0, arrival)
        return self._label_out(r, text)

    def _choice_words(self, end) -> str:
        """A link at a junction: "Chessel Avenue, 220 metres, to Westfield Road and Hill Lane.", or the way you
        came, "Back, Spring Road, the way you came." The direction by the setting Network mode directions (P5-T2f,
        DP277): relative, first, "Right, Chessel Avenue, ...", measured from the way you faced on arrival (DP276);
        absolute, after the name, "Chessel Avenue, north-east, ...". A one-way street says which way the traffic
        goes, a dual carriageway says so (DP269, P5-T2g). At a roundabout, an exit says its number first, counted
        from the one after the way you came in, the way the traffic goes: "First exit, left, Station Road, ..."
        (P5-T2m, DP267)."""
        state = self.world.network
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        if network_mode.is_border(state.network_type):   # P5-T2l
            name, where, back = self._border_choice(end)
            if back:
                return say("network.choice_back", name=name)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, self._units()), where=where)
        elif state.network_type == "coast":   # P5-T13r
            name = self._coast_link(end.link, end.at_start)
            if state.came is not None and state.came.same(Way(end.link.id, end.at_start)):
                return say("network.choice_back", name=name)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, self._units()),
                          where=self._coast_where(go))
        else:
            name = self._link_name(end.link)
            if state.came is not None and state.came.same(Way(end.link.id, end.at_start)):
                return say("network.choice_back", name=self._flowing(name, end.link, end.at_start))
            here = self.store.network.junction(state.junction) if state.at_junction else None
            split = here is not None and network_mode.is_split_arm(here, end, state.classes)
            fields = dict(name=self._link_name_with(end.link, end.at_start, split),
                          distance=words.distance_text(go.distance_m, self._units()),
                          where=self._leads_to(go, name, state.classes, here=state.junction))
        setting = self.settings["network_directions"]
        direction = words.network_direction_text(end.bearing, setting, self.settings["bearing"], state.arrival)
        number = self._exit_number(end)
        if number is not None:
            fields["exit"] = self._exit_words(number)
            if setting == "absolute":
                return say("network.exit_choice_absolute", direction=direction, **fields)
            return say("network.exit_choice", direction=direction, **fields)
        if setting == "absolute":
            return say("network.choice_absolute", direction=direction, **fields)
        return say("network.choice", direction=words.sentence_start(direction), **fields)

    def _exit_number(self, end) -> int | None:
        """The roundabout exit a link at the junction you are at is, counted from the way you came in; None
        elsewhere, or with no way in (P5-T2m)."""
        state = self.world.network
        if not state.at_junction or state.came is None:
            return None
        junction = self.store.network.junction(state.junction)
        if junction is None or not network_mode.is_roundabout(junction):
            return None
        return network_mode.exit_number(junction, network_mode.end_of_way(junction, state.came), end, state.classes)

    @staticmethod
    def _exit_words(number: int) -> str:
        """"First exit", ..., "Tenth exit", then "Exit 11"."""
        named = say("network.exits")
        return named[number - 1] if number <= len(named) else say("network.exit_number", number=number)

    def _network_turn_round(self, clockwise: bool | None = None) -> Response:
        """Left or Right part way along a link: turn round to face the other way along it, and hear where it leads
        now (user experience description 5.5). The beacon goes round over the turn time, clockwise for Right
        (P5-T2i). On one carriageway of a dual carriageway or motorway you cross to the other, at the point beside
        you, going with its traffic, so the exits ahead are the ones you can take (P5-T13at)."""
        w, state, nets = self.world, self.world.network, self.store.network
        link = nets.link(state.link)
        if link is None:
            return Response().earcon("blocked")
        towards_end = not state.towards_end
        along = state.along_m
        other = network_mode.other_carriageway(nets, link, along, towards_end) \
            if self._keeps_to_traffic(state) else None
        if other is not None:
            on, towards_end = other
            feature = self.current_feature
            link, along = on.link, on.along_m
            lat, lon = link.point_at(along)
            self._go_to(lat, lon, None, None)
            if feature is not None:   # the road stays current: its other carriageway's own feature, if it has one
                self.set_current_feature(link.feature if link.feature and self.store.feature(link.feature)
                                         is not None else feature.id)
        heading = link.bearing_at(along, towards_end)
        state.on(link.id, along, towards_end, heading)
        if network_mode.is_border(state.network_type):   # the area you go round is now on your other side
            state.area, state.area_left = network_mode.kept(state.area, state.area_left, link, towards_end)
        self._turning = (w.heading, clockwise)
        w.face(heading)
        self._panel_cache = None
        return Response(redraw=True, panel_stale=True, details_stale=True).speak(self._part_way_said(link), ASSERTIVE)

    @staticmethod
    def _keeps_to_traffic(state) -> bool:
        """Whether travel keeps to the way the traffic goes on one-way roads (P5-T13at): on roads, where only roads
        show. Entered on a footpath, every link shows and you may walk either way along a one-way street."""
        return state.network_type == "roads" and state.classes is not None

    def _moved_said(self, distance_m: float, said: str, name: str | None = None) -> str:
        """What is said on arriving, led by the distance moved (P5-T13f): "94 metres to junction of Peartree Avenue
        and Brownlow Avenue. ..." The application's own first word starts small; name, when said starts with it,
        keeps its capital: "1.3 kilometres to Stoneham, junction 5, ..." (P5-T13as)."""
        place = said if name and said.startswith(str(name)) else said[:1].lower() + said[1:]
        return say("network.moved", distance=words.distance_text(distance_m, self._units()), place=place)

    def _stop_said(self, link, stop, moved_m: float | None = None) -> str:
        """A stop point travel stopped at (P5-T3b, NAV-6): "Bus stop, Spring Road (Stop B), 60 metres along Spring
        Road." or "Bridge over the River Itchen, 120 metres along Bridge Street."""
        state = self.world.network
        feature = self.current_feature
        if feature is None or (state.network_type in TRAVELLED_BY_FEATURE and feature.id != link.feature):
            line = self._link_name(link)
        else:
            line = self._network_line_name(state.network_type, feature, link)
        behind = network_mode.ahead(self.store.network, link, state.along_m, not state.towards_end, state.classes)
        t = templates()["network"]["stop_kinds"]
        key = stop.category.replace(" ", "_")
        name = None   # a name of its own, which keeps its capital after the distance moved (P5-T13as)
        if stop.category == "beside":   # a point beside the road, by its name as the Names setting says it (P5-T13t)
            area = self.store.feature(stop.feature) if stop.feature else None
            what = str(area.name) if area is not None else (stop.words or "")
            if area is not None and what.casefold() != str(area.record.get("type") or "").casefold():
                name = what   # not a point named only by its kind, such as "Post box"
        elif stop.category == "pedestrian crossing":
            what = t["crossing_kinds"].get(stop.words or "", t["pedestrian_crossing"])
        elif stop.words:
            on_waterway = state.network_type == "waterways"
            what = say("network.stop_with_" + ("on" if on_waterway else "over"), kind=t[key], words=stop.words) \
                if stop.category in ("bridge", "tunnel", "culvert") else say("network.stop_named", kind=t[key],
                                                                             words=stop.words)
        else:
            what = t[key]
        side = self._stop_side(link, stop, state.towards_end)
        if side is not None:   # a bus stop's or a point's side of the road, the way you travel (P5-T13k, P5-T13t)
            what = say("network.stop_side", what=what, side=templates()["network_sides"][side])
        if moved_m is not None:   # travel stopped here: the distance moved first (P5-T13f)
            return self._moved_said(moved_m, f"{what}.", name=name)
        return say("network.stop", what=what, along=words.distance_text(behind.distance_m, self._units()), line=line)

    def _stop_side(self, link, stop, forwards: bool) -> str | None:
        """"left" or "right": which side of the road a bus stop or a point beside the road is on, going along the
        link forwards or back (P5-T13k, P5-T13t), from the stop's own point, so no build is needed. None for another
        kind of stop point, a bus stop with no point of interest, or one mapped on the road itself."""
        if stop.category not in ("bus stop", "beside") or not stop.feature:
            return None
        area = self.store.feature(stop.feature)
        if area is None:
            return None
        lat, lon = centre_of(area.record)
        return network_mode.side_of(link, stop.along_m, forwards, lat, lon)

    def _part_way_said(self, link) -> str:
        """Where you are part way along a link, facing along it: "Spring Road, 100 metres along, 40 metres to
        Catherines Close." (P5-T2g): how far behind the last junction is, how far ahead the next, and where it
        leads. Travel says it when it stops part way (P5-T2h); turning round says it too."""
        state, nets = self.world.network, self.store.network
        if network_mode.is_border(state.network_type):
            return self._border_part_way(link)
        if state.network_type == "coast":   # P5-T13r
            return self._coast_part_way(link)
        go = network_mode.ahead(nets, link, state.along_m, state.towards_end, state.classes)
        behind = network_mode.ahead(nets, link, state.along_m, not state.towards_end, state.classes)
        feature = self.current_feature
        own = state.network_type in TRAVELLED_BY_FEATURE   # a road is named by its own feature, if it is current
        if feature is None or (own and feature.id != link.feature):
            line = self._link_name(link)
        else:
            line = self._network_line_name(state.network_type, feature, link)
        units = self._units()
        return say("network.part_way", line=self._flowing(line, link, state.towards_end),
                   along=words.distance_text(behind.distance_m, units),
                   distance=words.distance_text(go.distance_m, units), where=self._leads_to(go, line, state.classes))

    # Where you are in network mode (P5-T2o, NAV-11, user experience description 5.5) ------------------------------
    # The current place is the junction you are at, or the link you are part way along: Space says it as on arrival,
    # with the area; Details lists the roads at the junction, or describes the link. The line's own feature stays the
    # current feature for the Information panel's groups, so Overlapping still gives a road's crossings.

    def _network_place(self):
        """("junction", Junction) or ("link", Link) in network mode; None outside it, or where the record cannot be
        read."""
        state = self.world.network
        if state is None:
            return None
        nets = self.store.network
        if state.at_junction:
            junction = nets.junction(state.junction)
            return None if junction is None else ("junction", junction)
        link = nets.link(state.link)
        return None if link is None else ("link", link)

    def _network_here_said(self) -> str | None:
        """What Space says of the junction or link you are at, as on arrival, measured from the way you faced then
        (DP276); None outside network mode."""
        place = self._network_place()
        if place is None:
            return None
        what, it = place
        if what == "link":
            stop = self.world.network.stop
            return self._stop_said(it, stop) if stop is not None else self._part_way_said(it)
        state = self.world.network
        if network_mode.is_border(state.network_type):
            return self._border_here(it)
        if state.network_type == "coast":   # P5-T13r
            return self._coast_here(it)
        # after Down, every road, as Down said them (P5-T13au)
        came = None if state.backwards else network_mode.end_of_way(it, state.came)
        return self._junction_said(it, came, state.arrival, state.classes)

    def _border_here(self, junction) -> str:
        """Space at a tripoint going round an area: "Border of West Sussex. Facing east. Kent on the right, West
        Sussex on the left. 30 kilometres to where Sussex begins.", by the way on round it, Up's choice."""
        state = self.world.network
        end = network_mode.end_of_way(junction, state.chosen)
        if end is None:
            return say("network.border_at_end", area=self._area_name(state.area))
        area, left = network_mode.kept(state.area, state.area_left, end.link, end.at_start)
        go = network_mode.ahead(self.store.network, end.link, 0.0 if end.at_start else end.link.length_m,
                                end.at_start, state.classes)
        return say("network.border_at", area=self._area_name(area), facing=self._facing_words(end.bearing),
                   sides=self._border_sides(area, left, end.link, end.at_start),
                   distance=words.sentence_start(words.distance_text(go.distance_m, self._units())),
                   where=self._border_where(go, area, left, state.classes))

    def _network_kind(self, link) -> str | None:
        """A link's kind in words, "residential street", "railway line"; None for a border or the coast, whose kind
        its name says, and for a link with no name or number, which is named by its kind."""
        if network_mode.is_border(self.world.network.network_type) or self.world.network.network_type == "coast":
            return None
        if not link.name and not link.ref:
            return None
        d = templates().get("details", {})
        return d.get("street_types", {}).get(link.kind) or d.get("network_kinds", {}).get(link.kind) \
            or link.kind.replace("_", " ") or None

    def _network_details(self, place) -> str:
        """Details in network mode (P5-T2o, UX 5.5). At a junction: what it is, then each road there from left to
        right, from the way you faced on arrival, with its kind, its length to the next junction, its direction and
        where it leads. Part way along a link: its name, kind, length from junction to junction, and how far each
        way to where it leads."""
        what, it = place
        state, nets, units = self.world.network, self.store.network, self._units()
        border = network_mode.is_border(state.network_type)
        if what == "link":
            go = network_mode.ahead(nets, it, state.along_m, state.towards_end, state.classes)
            behind = network_mode.ahead(nets, it, state.along_m, not state.towards_end, state.classes)
            if border:
                name = say("network.border_of", name=self._area_name(state.area))
                back_area, back_left = network_mode.kept(state.area, state.area_left, it, not state.towards_end)
                ahead_to = self._border_where(go, state.area, state.area_left, state.classes)
                behind_to = self._border_where(behind, back_area, back_left, state.classes)
            else:
                name = say("network.coast") if state.network_type == "coast" \
                    else self._link_name_with(it, state.towards_end)
                line = self._link_name(it)
                ahead_to = self._leads_to(go, line, state.classes)
                behind_to = self._leads_to(behind, line, state.classes)
            lines = [name] if state.stop is None else [self._stop_said(it, state.stop), name]   # P5-T3c
            kind = self._network_kind(it)
            if kind:
                lines.append(say("details.type", value=kind))
            lines.append(say("details.network_length",
                             value=words.distance_text(go.distance_m + behind.distance_m, units)))
            lines.append(say("details.network_ahead", distance=words.distance_text(go.distance_m, units),
                             where=ahead_to))
            lines.append(say("details.network_behind", distance=words.distance_text(behind.distance_m, units),
                             where=behind_to))
            return "\n".join(lines)
        came = network_mode.end_of_way(it, state.came)
        head = say("network.border_of", name=self._area_name(state.area)) if border \
            else self._junction_words(it, state.classes)
        lines = [head]
        behind_bearing = (state.arrival + 180.0) % 360.0
        ends = sorted(network_mode.choices(it, state.classes, came),
                      key=lambda e: ((e.bearing - behind_bearing) % 360.0, e.bearing))
        setting, style = self.settings["network_directions"], self.settings["bearing"]
        for e in ends:
            go = network_mode.ahead(nets, e.link, 0.0 if e.at_start else e.link.length_m, e.at_start, state.classes)
            back = state.came is not None and state.came.same(Way(e.link.id, e.at_start))
            if border:
                name, where, _back = self._border_choice(e)
            elif state.network_type == "coast":   # P5-T13r
                name = self._coast_link(e.link, e.at_start)
                where = "" if back else self._coast_where(go)
            else:
                name = self._link_name_with(e.link, e.at_start, network_mode.is_split_arm(it, e, state.classes))
                where = "" if back else self._leads_to(go, self._link_name(e.link), state.classes, here=state.junction)
            kind = self._network_kind(e.link)
            if kind:
                name = say("details.network_name_kind", name=name, kind=kind)
            fields = dict(name=name, distance=words.distance_text(go.distance_m, units),
                          direction=words.network_side_text(e.bearing, setting, style, state.arrival))
            line = say("details.network_road_back", **fields) if back \
                else say("details.network_road", where=where, **fields)
            number = None if back else self._exit_number(e)
            if number is not None:
                line = say("details.network_exit", exit=self._exit_words(number), line=line)
            lines.append(line)
        return "\n".join(lines)

    def _network_line_name(self, network_type: str, feature, link) -> str:
        """The line you enter on, by its feature: a road or river by its name, an area's border as its border."""
        if network_type.startswith("borders-"):
            return say("network.border_of", name=feature.name)
        if network_type == "coast":
            return say("network.coast")
        return feature.name or self._link_name(link)

    @classmethod
    def _link_name(cls, link) -> str:
        """A link by its name, else its number, else its kind: "footpath" (DP273). A slip road by where its signs
        say it goes, "Slip road to Eastleigh and Southampton Airport", as it is numbered as its motorway (P5-T13e);
        one with no signs by its name, else "Slip road"."""
        if getattr(link, "slip", False):
            to = list(getattr(link, "to", ()) or ())
            if to:
                return say("network.slip_road_to", places=cls._names_listed(to))
            return link.name or say("network.slip_road")
        if link.name:
            return link.name
        if link.ref:
            return link.ref
        return templates().get("details", {}).get("street_types", {}).get(link.kind) or link.kind

    @staticmethod
    def _flowing(name: str, link, forwards: bool) -> str:
        """A river's name with which way you face along it, going along the link forwards (towards its end) or not:
        "River Test, downstream" (P5-T13l); any other line's name as it is."""
        if not link.flows:
            return name
        return say("network.downstream" if forwards else "network.upstream", name=name)

    def _link_name_with(self, link, forwards: bool, split: bool = False) -> str:
        """A link's name with what it is, going along it forwards or not (DP269, P5-T2g): "Market Street, one way,
        against the traffic"; "Bypass, dual carriageway", said once, as one road. split says the link is one arm of
        a road split by a traffic island, said by its name alone, as the arm is one way only for its few metres
        (P5-T13b)."""
        name = self._link_name(link)
        if link.flows:   # a river, said by which way the water goes (P5-T4a)
            return self._flowing(name, link, forwards)
        if getattr(link, "slip", False):   # a slip road is one way and never a carriageway (P5-T13e)
            return name
        if link.partner:
            return say("network.dual_carriageway", name=name)
        if link.one_way is not None and not split:
            key = "one_way_with" if (link.one_way == "forwards") == forwards else "one_way_against"
            return say(f"network.{key}", name=name)
        return name

    def _junction_said(self, junction, came, arrival: float, classes) -> str:
        """What is said at a junction (P5-T2g, user experience description 5.5): what it is, then each road leading
        away, from left to right, measured from arrival, the way you came left out. The road you came along
        "continues ahead" only when it carries on within 15 degrees of ahead; a dead end says the road ends here.
        With came None, as on entering, every road is said, from the way you face. The other carriageway of a dual
        carriageway is not said again. At a roundabout you came into, the exits are said in the order the traffic
        goes, each with its number: "Roundabout, 4 exits. First exit, West Avenue on the left. ..." (P5-T2m)."""
        what = self._junction_words(junction, classes, came)
        ends = network_mode.choices(junction, classes, came)
        if len(ends) <= 1 and junction.kind == "road left out":   # the end of the main roads (P5-T13d)
            return say("network.at_junction", junction=what)
        if len(ends) <= 1:
            ending = self._detail_ends(junction, "detail_ends")
            if ending is not None:   # the edge of the street detail, not a dead end (P5-T2n)
                return ending
            only = came if came is not None else (ends[0] if ends else None)
            if only is None:
                return say("network.at_junction", junction=what)
            return say("network.at_junction_roads", junction=what,
                       roads=say("network.ends_here", name=words.sentence_start(self._link_name(only.link))))
        setting, style = self.settings["network_directions"], self.settings["bearing"]
        if came is not None and came in ends and network_mode.is_roundabout(junction):
            i = ends.index(came)
            said = []
            for n, e in enumerate(ends[i + 1:] + ends[:i], start=1):
                key = "network.exit_away_absolute" if setting == "absolute" else "network.exit_away"
                said.append(say(key, exit=self._exit_words(n), name=self._link_name(e.link),
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
            return say("network.at_junction_roads", junction=what, roads=" ".join(said))
        behind = (arrival + 180.0) % 360.0
        came_name = network_mode._line_name(came.link) if came is not None else None
        # The road you came along is not said, nor another link of it that leaves behind you, as at a staggered
        # crossroads (P5-T13g); it stays in Details and among the links Right and Left go round, as "Back".
        away = sorted((e for e in ends if e is not came and not (
            came_name is not None and network_mode._line_name(e.link) == came_name
            and formats.turn_word(formats.relative_bearing(e.bearing, arrival)) == "back")),
            key=lambda e: (e.bearing - behind) % 360.0)
        said = []
        divide = network_mode.divides(junction, classes) is not None   # each channel with its way (P5-T13n)
        for e in away:
            name = words.sentence_start(self._link_name(e.link))
            turn = formats.turn_word(formats.relative_bearing(e.bearing, arrival))
            if divide:
                way = say("network.ways.downstream" if e.at_start else "network.ways.upstream")
                if came_name is not None and network_mode._line_name(e.link) == came_name and turn == "ahead":
                    said.append(say("network.continues_flowing", name=name, way=way))
                else:
                    key = "network.flowing_away_absolute" if setting == "absolute" else "network.flowing_away"
                    said.append(say(key, name=name, way=way,
                                    direction=words.network_side_text(e.bearing, setting, style, arrival)))
            elif came_name is not None and network_mode._line_name(e.link) == came_name and turn == "ahead":
                said.append(say("network.continues", name=name))
            elif setting == "absolute":
                said.append(say("network.leads_away_absolute", name=name,
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
            else:
                said.append(say("network.leads_away", name=name,
                                direction=words.network_side_text(e.bearing, setting, style, arrival)))
        if not said:
            return say("network.at_junction", junction=what)
        return say("network.at_junction_roads", junction=what, roads=" ".join(said))

    @staticmethod
    def _names_listed(names: list[str]) -> str:
        if len(names) == 1:
            return names[0]
        return say("network.list_and", rest=", ".join(names[:-1]), last=names[-1])

    def _junction_words(self, junction, classes, came=None) -> str:
        """What a junction is: "Junction of Spring Road and Catherines Close", or "Dead end". The roads leading away
        are _junction_said's (P5-T2g). A roundabout by its exits, "Roundabout, 4 exits", and a staggered crossroads
        as one, "Staggered crossroads of High Street, Mill Lane and Church Road" (P5-T2m, DP267, DP268)."""
        ends = network_mode.choices(junction, classes)
        if junction.kind == "road left out":   # P5-T13d
            road = getattr(junction, "name", None)
            return say("network.left_out", road=words.sentence_start(road)) if road else \
                say("network.left_out_unnamed")
        if junction.id.network_type == "coast":   # P5-T13r
            return self._coast_junction_words(junction, came)
        motorway = self._motorway_junction_words(junction, ends, came)
        if motorway is not None:
            return motorway
        if junction.kind == "mouth" and len(ends) == 1:   # P5-T4b
            water = self._water_name(junction)
            return say("network.mouth_of", name=self._the_river(self._link_name(ends[0].link)), water=water) \
                if water else say("network.mouth_of_only", name=self._the_river(self._link_name(ends[0].link)))
        if len(ends) <= 1:
            return say("network.dead_end")
        into = network_mode.divides(junction, classes)
        if into is not None:   # P5-T13n
            return say("network.divides", name=self._the_river(self._link_name(into.link)))
        if junction.kind == "confluence" and junction.main:
            main = next((e.link for e in ends if e.link.id.number == junction.main), None)
            if main is not None:
                rest = list(dict.fromkeys(self._link_name(e.link) for e in ends if e.link.id.number != junction.main
                                          and self._link_name(e.link) != self._link_name(main)))
                if rest:
                    return say("network.confluence", names=self._names_listed(
                        [self._link_name(main)] + rest))
        if network_mode.is_roundabout(junction):
            key = "network.roundabout" if junction.kind == "roundabout" else "network.mini_roundabout"
            return say(key, count=len(ends))
        names = list(dict.fromkeys(self._link_name(e.link) for e in ends))
        if network_mode.is_staggered(junction, classes):
            return say("network.staggered", names=self._names_listed(names))
        return say("network.junction", names=self._names_listed(names))

    def _motorway_junction_words(self, junction, ends, came=None) -> str | None:
        """A junction where a slip road leaves a main road (P5-T13e, DP293): by its number, its name first where it
        has one, and where the slip roads leaving it go: "Junction 5, exit to Eastleigh and Southampton Airport",
        "Stoneham, junction 5, exit to Eastleigh"; with no number or name, "Exit to Eastleigh". A numbered junction
        with no exit, where a slip road only joins, by its number alone. Arriving along came, an exit behind you,
        as when you travel a carriageway against the traffic, is not said. None for any other junction."""
        ref, name = getattr(junction, "ref", None), getattr(junction, "name", None)
        if ref and name:
            label = say("network.motorway_junction_named", name=name, ref=ref)
        elif ref:
            label = say("network.motorway_junction", ref=ref)
        else:
            label = name
        main = any(not getattr(e.link, "slip", False) for e in ends)
        exits = [e for e in ends if getattr(e.link, "slip", False) and e.link.one_way is not None
                 and network_mode._with_traffic(e) and (came is None or not network_mode.slip_behind(e, came))] \
            if main else []
        if not exits:
            return label
        places = list(dict.fromkeys(p for e in exits for p in (getattr(e.link, "to", ()) or ())))
        if label and places:
            return say("network.exit_to", junction=label, places=self._names_listed(places))
        if label:
            return say("network.exit_unsigned", junction=label)
        if places:
            return say("network.exit_only_to", places=self._names_listed(places))
        return None

    def _leads_to(self, go, line: str, classes, here=None) -> str:
        """Where the way you face leads: the other roads at the next junction ("Spring Road and Chessel Avenue"),
        or "a dead end". here is the junction you are at, if any: a loop back to it leads "to the other end of Loop
        Road". A link of LONG_LINK_M or more reaching another place says it: "Moorgreen Road, in West End"
        (P5-T2g)."""
        junction = go.junction
        by = getattr(go, "by", None)
        if by is not None and by.id.network_type == "coast":   # P5-T13r
            return self._coast_where(go)
        if junction is None:
            return say("network.to_dead_end")
        if junction.kind == "road left out":   # P5-T13d
            return say("network.to_left_out")
        ending = self._detail_ends(junction, "to_detail_end")
        if ending is not None:
            return ending
        if here is not None and (here.pack, here.network_type, here.number) == \
                (junction.id.pack, junction.id.network_type, junction.id.number):
            return say("network.to_other_end", name=line)
        where = self._leads_to_names(go, line, classes)
        if go.distance_m >= network_mode.LONG_LINK_M and where != say("network.to_dead_end"):
            there = self._smallest_place(junction.lat, junction.lon)
            now = self._smallest_place(self.world.lat, self.world.lon)
            if there is not None and (now is None or there.id != now.id) and there.name:
                return say("network.in_place", where=where, place=there.name)
        return where

    def _detail_ends(self, junction, key: str) -> str | None:
        """At the edge of the street detail (network_mode.detail_ends, P5-T2n, DP271), the words for it: key
        detail_ends on arrival, "End of the street detail. Only main roads beyond here.", or to_detail_end for
        where a line leads, "the end of the street detail"; None elsewhere, or for a network type with no words
        for it, which is said as a dead end."""
        words_for = say(f"network.{key}")
        t = junction.id.network_type
        if t not in words_for or not network_mode.detail_ends(self.store.network, junction):
            return None
        return words_for[t]

    def _smallest_place(self, lat: float, lon: float):
        """The smallest area said at a point, or None."""
        areas, _why = self._said_at(lat, lon)
        said = self._said(areas)
        return said[0] if said else None

    @staticmethod
    def _the_river(name: str) -> str:
        """"the River Thames", but "Foudry Brook" as it is (P5-T4b)."""
        return f"the {name}" if name.startswith("River ") else name

    def _water_name(self, junction) -> str | None:
        """The name of the sea or lake a mouth reaches: the pack stores its feature identifier, said by the
        feature's name (P5-T4c); None where no open pack holds it, or it has no name, so an identifier is never
        said."""
        feature = self.store.feature(junction.water) if junction.water else None
        return feature.name if feature is not None and feature.name else None

    def _river_joins(self, go, line: str) -> str | None:
        """Where a river flowing down reaches a confluence or its mouth (P5-T4b): "where Foudry Brook joins" for the
        main river, "where it joins the River Thames" for the one that joins it, "the mouth, North Sea" at the sea;
        None elsewhere."""
        junction = go.junction
        if not go.by.flows or not go.forwards:
            return None
        if junction.kind == "mouth":
            water = self._water_name(junction)
            return say("network.to_mouth", water=water) if water else say("network.to_mouth_only")
        if junction.kind != "confluence" or not junction.main:
            return None
        if go.by.id.number == junction.main:
            others = list(dict.fromkeys(
                self._link_name(e.link) for e in junction.ends
                if not e.at_start and e.link.flows and e.link.id.number != junction.main))
            if not others:
                return None
            return say("network.where_joins" if len(others) == 1 else "network.where_join",
                       names=self._names_listed(others))
        main = next((e.link for e in junction.ends if e.link.id.number == junction.main), None)
        if main is None:
            return None
        return say("network.where_it_joins", name=self._the_river(self._link_name(main)))

    def _leads_to_names(self, go, line: str, classes) -> str:
        junction = go.junction
        into = network_mode.divides(junction, classes)
        if into is not None:   # P5-T13n
            return say("network.to_divide", name=self._the_river(self._link_name(into.link)))
        river = self._river_joins(go, line)
        if river is not None:
            return river
        came = network_mode.end_of(junction, go.by, not go.forwards)
        ends = network_mode.choices(junction, classes, came)
        if came in ends:   # clockwise from the way you arrive by, so from left to right
            i = ends.index(came)
            ends = ends[i + 1:] + ends[:i]
        others = [e for e in ends if e is not came]
        if not others:
            return say("network.to_dead_end")
        names = list(dict.fromkeys(self._link_name(e.link) for e in others))
        names = [n for n in names if n != line] or names
        return self._names_listed(names)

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

    # Which of a pack's sources each record's source code means, by words in the source's name (P3-T19j). A code
    # matched by its own letters alone went wrong: "ne", Natural Earth, is in "planet", and "part" and
    # "continent", made from OpenStreetMap's countries, are in no source's name, so Hawaii said "Source: part".
    # Natural Earth has several sources, so its code is matched by layer.
    _SOURCE_WORDS = {"osm": "openstreetmap", "part": "openstreetmap",
                     "continent": "openstreetmap", "island": "land polygons", "water": "land polygons",
                     "gmba": "gmba", "vliz": "vliz", "special": "geographic lines"}
    _NE_WORDS = {"seas": "marine areas", "physical-regions": "physical regions", "rivers": "rivers",
                 "special-lines": "geographic lines"}

    def _source_line(self, area) -> str:
        """Details' last line: where the shape and name come from (P3-T28g, Q2). OpenStreetMap's are "Shape and
        name: OpenStreetMap, ODbL licence"; any other source is "Source:" with its name and licence."""
        source = area.record.get("source", "")
        if source == "graticule":   # lines TobyMap draws itself
            return say("details.source", value=say("details.source_tobymap"))
        words_in = self._NE_WORDS.get(area.layer, "natural earth") if source == "ne" else self._SOURCE_WORDS.get(source)
        for pack in self.store.packs:
            for s in pack.manifest.get("sources", []):
                name = s["name"].lower()
                if (words_in and words_in in name) or (not words_in and source and source.lower() in name):
                    if words_in == "openstreetmap":
                        return say("details.source_osm", licence=str(s["licence"]).split()[0])
                    return say("details.source", value=f"{s['name']}, {s['licence']}")
        return say("details.source", value=source)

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
