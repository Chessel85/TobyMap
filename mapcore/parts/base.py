"""What the parts of the map session share (P6-T64): Response, which every command gives the shells, and the constants and
helper functions more than one part uses. mapcore/session.py gives them all by the same names.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from mapcore.geo import geodesy
from mapcore.store.store import UNPARISHED_PREFIX

SPEECH, BRAILLE = "speech", "braille"
ASSERTIVE, POLITE = "assertive", "polite"
PLACE_LIMIT = 1000   # places kept in the location history (NAV-10, DP142, DP158)
# Network types whose links are lines of their own, a road or a river: travel makes the link's feature current
# (P5-T2h). On a border or the coast, the area chosen stays current.
TRAVELLED_BY_FEATURE = ("roads", "railways", "waterways")
SEARCH_LIMIT = 25    # results the search dialog lists (P3-T8b; 25, up from 20, P4-T17ba4, DP235)
TURN_FRAME_S = 0.025   # a network turn places the beacon this often, 10 times in the 0.25 seconds at first (P5-T2i)


@dataclass
class Response:
    announcements: list[dict] = field(default_factory=list)
    earcons: list[str] = field(default_factory=list)
    redraw: bool = False
    panel_stale: bool = False
    details_stale: bool = False
    focus: dict | None = None
    # A double click on an item of the Information panel that only opens: the shell opens or closes each of these,
    # {"group", "item"}, as Right and Left do; item is None for the group's own heading (P6-T83, INF-10). It is named, as
    # the focus can have moved on before a browser has the answer.
    toggle_items: list[dict] = field(default_factory=list)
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
    # At start: the shell runs help.welcome, which offers the Getting started guide (P6-T115). update_check then waits
    # for its answer, so there is one question at a time.
    welcome: bool = False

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


def _unparished(identifier) -> bool:
    """Land in no parish, such as Winchester's "Unparished area": never said, nor listed in Within, Nearby or
    Contained by (P5-T8a, P5-T13ab, DP243)."""
    return str(identifier).startswith(UNPARISHED_PREFIX)


def _touches(km: float) -> bool:
    """Whether a nearly touching area's stored gap is 0: the build keeps it to 10 metres, and an area that meets
    with under 10 metres of border is not a neighbour, so 0 is a meeting at a point, or a gap under 5 metres too
    small for the map to measure, as Belgium and the Moselle condominium on the river Our (P3-T32b)."""
    return km < 0.005
