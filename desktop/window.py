"""The main window: the four regions (UX section 2) around one map session.

Tab and Shift+Tab move between the map, the Information panel and Details,
wrapping round. Alt reaches the menu bar, and Tab leaves it (DP93). Every key
and menu entry comes from the command registry (AD-3), and every word from the
core's templates (3.4). This module only translates: keys and clicks into
commands, responses into speech, sound, painting and focus.

Keys are handled in one place, an application-wide key filter, which asks the
session what a key means in the focused region. So remapped keys, the key
describer and F1 for the focused region all work the same everywhere.

Holding an arrow key (ANN-3, DP129, DP140): the first press is described at
once. Then the window's own hold clock, a small thread, makes each step, with
its click, at the times the core gives; the system's key repeats only show that the key is
still down. Speech is held back, and when the key is let go only the final
place is spoken. The map is drawn in a thread of its own (map_widget.py), so a
slow drawing never delays a click.

Driving (P5-T6a, NAV-14, architecture 7.7): a second clock of the same kind sends each drive.step when the core's
drive_due() says, so the moves keep their time as a held key's steps do. It is armed again after every response.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QEvent, QEventLoop, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QPlainTextEdit, QPushButton, QSplitter, QTreeWidgetItem, QVBoxLayout, QWidget)

from desktop import on_top
from desktop import problem_watch, storage
from desktop.announcer import Announcer
from desktop.dialogs import BookmarkDialog, BookmarkListDialog, BookmarkManagerDialog, ConfirmBox, FieldsDialog, HistoryDialog, InputDialog, LayersDialog, ListDialog, PackManagerDialog, QueryDialog, ReferenceAreasDialog, ReportDialog, save_text_file, SearchDialog, SettingsDialog, SoundsDialog, TextDialog, ViewsDialog, WorldTreeDialog
from desktop.keys import key_name, system
from desktop.map_widget import MapWidget
from desktop.panel_tree import PanelTree, can_open
from desktop.scan import ScanPlayer
from desktop.sounds import SoundPlayer
from mapcore.packs import install
from mapcore.session import HOLD_SILENCE_S, PANEL_SETTLE_S, MapSession, Response

ITEM_ID = Qt.ItemDataRole.UserRole
# A quick start (P4-T17r): the spatial voice begins loading this long after the window is shown, or at once if a label
# is asked for before then. Piper's onnxruntime holds all of Python for over 2 seconds as it is imported: so the
# screen reader has read the first place first, and the window waits while the screen reader is still saying it.
VOICE_AFTER_SHOWN_S = 1.5


class _Beacon(QObject):
    """The orientation beacon (P2-T9, P2-T16h; SON-10): the core's beacon, handed to the sound
    player, which plays it at once and then every interval on the sound card's own clock, so
    drawing the map after a turn never delays a beat. Each response's beacon replaces the sound
    from the next beat on, so a turn or a step moves it without a new beat. A response's beacon
    of None changes nothing; a placed sound of None stops it."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self._window = window

    def update(self, beacon: dict | None, turn: dict | None = None) -> None:
        """turn, a turn in network mode (P5-T2i), moves the beat through its placements; any new beacon finishes
        the one before at once."""
        if beacon is None:
            return
        if beacon["placed"] is None:
            self.stop()
            return
        self._window._beat(beacon["placed"], beacon["interval_s"], beacon.get("once"))
        if turn:
            self._window.spatial.steer(turn)

    def stop(self) -> None:
        self._window.spatial.stop_beat()


class _HoldClock(QObject):
    """The held key's clock (P2-T14, DP140): a thread of its own sleeps until
    each step is due and then tells the window at once. Qt's timers on Windows
    keep to a 15.6 ms beat, which made the clicks uneven by up to 16 ms; Python's
    sleep is exact to about a millisecond."""

    due = Signal()

    def __init__(self, parent, name: str = "held key clock"):
        super().__init__(parent)
        self._wake = threading.Condition()
        self._at: float | None = None
        self._stopped = False
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self._thread.start()

    def arm(self, at: float) -> None:
        """Send due at time.perf_counter() == at."""
        with self._wake:
            self._at = at
            self._wake.notify()

    def cancel(self) -> None:
        with self._wake:
            self._at = None
            self._wake.notify()

    def stop(self) -> None:
        with self._wake:
            self._stopped = True
            self._at = None
            self._wake.notify()
        self._thread.join(timeout=2)

    def _run(self) -> None:
        while True:
            with self._wake:
                while self._at is None and not self._stopped:
                    self._wake.wait()
                if self._stopped:
                    return
                at = self._at
            left = at - time.perf_counter()
            if left > 0:
                time.sleep(min(left, 0.05))   # in short sleeps, so a new time or a cancel is seen soon
                continue
            with self._wake:
                if self._at != at:
                    continue
                self._at = None
            self._fire()

    def _fire(self) -> None:
        """Woken: tell the window. A method of its own so a test can see when the clock woke."""
        self.due.emit()


class _Background(QObject):
    """Crossed and passed (P2-T5, architecture 7.5): the search along a move's path runs on a
    thread of its own, so the announcement never waits for it. The result comes back to the
    window's thread through a signal. A newer move makes the core throw an older search away.
    stop() ends a search before the window closes the store it reads (P2-T17w)."""

    done = Signal(object, object)

    def __init__(self, parent, session, quiet: threading.Event | None = None):
        super().__init__(parent)
        self.session = session
        self.thread: threading.Thread | None = None
        self._stopping = threading.Event()
        # Set when no key is being answered: the search waits between its steps while one is (P5-T13q).
        self._quiet = quiet

    def _cancelled(self) -> bool:
        """Asked between the search's steps: whether to stop. While a key is answered, it waits first, for up to
        a second at a time, so the key has Python to itself: the search for a move round a county's border was
        still running when Up was pressed again, and made that move two or three times as slow."""
        if self._quiet is not None:
            self._quiet.wait(timeout=1.0)
        return self._stopping.is_set()

    def start(self) -> None:
        if self._stopping.is_set():
            return
        job = self.session.crossed_job()
        if job is None:
            return
        self.thread = threading.Thread(target=self._run, args=(job,), name="crossed and passed", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        """Tell the search to stop, and wait for it. Closing the store under a search still
        reading it made Windows stop the program with a memory fault."""
        self._stopping.set()
        if self.thread is not None:
            self.thread.join(timeout=10)

    def _run(self, job) -> None:
        try:
            found = self.session.crossed_search(job, cancelled=self._cancelled)
        except Exception:   # a damaged pack tile must never stop the window; the list stays empty
            problem_watch.report_caught()   # but it is written in the problem log (P4-T17b)
            found = None
        if not self._stopping.is_set():
            self.done.emit(job, found)


class _ReportNames(QObject):
    """The report's names (P4-T17ba2, P4-T17ba1): read on a thread of its own after the report opens, so nothing
    waits for them. The result comes back to the window's thread through a signal; closing the report or opening
    another makes the core throw an older read away. stop() ends a read before the store closes."""

    done = Signal(object, object)

    def __init__(self, parent, session):
        super().__init__(parent)
        self.session = session
        self.thread: threading.Thread | None = None
        self._stopping = threading.Event()

    def start(self) -> None:
        if self._stopping.is_set():
            return
        job = self.session.report_names_job()
        if job is None:
            return
        self.thread = threading.Thread(target=self._run, args=(job,), name="report names", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self.thread is not None:
            self.thread.join(timeout=10)

    def _run(self, job) -> None:
        try:
            names = self.session.report_names_read(job, cancelled=self._stopping.is_set)
        except Exception:   # a damaged pack must never stop the window; the names stay unread
            problem_watch.report_caught()
            names = None
        if not self._stopping.is_set():
            self.done.emit(job, names)


class _MenuTabFilter(QObject):
    """Tab inside an open menu closes it and moves on to the next region."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self._window = window

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            forward = event.key() == Qt.Key.Key_Tab and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            obj.hide()
            self._window.menuBar().setActiveAction(None)
            self._window.focus_region("map" if forward else "details")
            return True
        return False


class _KeyFilter(QObject):
    """Every key press and release in the main window goes through here."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self._window = window

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            return False
        window = self._window
        if QApplication.activeWindow() is not window or QApplication.activePopupWidget() is not None \
                and kind == QEvent.Type.KeyRelease:
            return False
        if kind == QEvent.Type.KeyRelease:
            return window.key_released(event)
        return window.key_pressed(event)


class MainWindow(QMainWindow):
    REGIONS = ("map", "panel", "details")  # Tab never goes to the menu bar (DP93)

    def __init__(self, session: MapSession | None = None, announcer=None, sounds=None, data_folder=None,
                 install_filter: bool = True, start_at: str | None = None, spatial=None, voice=None, offer_world: bool = False,
                 quick_start: bool = False):
        """quick_start, as the program starts (P4-T17r): only what the first place needs is done before the window
        is shown. The packs' feature tables are read on threads of their own while the window is made, the sound
        device is opened on one, the Information panel and Details are made once the window is shown, as after a
        move, and the spatial voice loads after the first place is said. What is said is the same."""
        super().__init__()
        self.data_folder = data_folder
        self.session = session or self._new_session(start_at)
        self._warm_up: list[threading.Thread] = []
        if quick_start:
            for job in self.session.warm_up_jobs():
                thread = threading.Thread(target=self._warm_up_job, args=(job,), name="start-up reading", daemon=True)
                thread.start()
                self._warm_up.append(thread)
        self._closed = False
        self._shown_once = False
        self.words = self.session.words()
        self.setWindowTitle(self.words["window_title"])
        self.announcer = announcer or Announcer(self)
        # Sounds placed in space (P2-T6b). A window given stand-in sounds, as in the tests, never
        # opens the sound device (rule 5).
        if spatial is None:
            from desktop.audio.player import RecordingSpatial, SpatialPlayer

            spatial = (SpatialPlayer(open_stream="background" if quick_start else True) if sounds is None
                       else RecordingSpatial())
        self.spatial = spatial
        # The earcons go through the same mixer (P2-T16h).
        self.sounds = sounds if sounds is not None else SoundPlayer(spatial)
        # The spatial voice (P2-T7a): loaded on a thread of its own, at a quick start once the first place is said.
        if voice is None:
            from desktop.audio.voice import RecordingVoice, SpatialVoice

            voice = SpatialVoice(spatial, start=not quick_start) if sounds is None else RecordingVoice()
        self.voice = voice
        self._told: set[str] = set()   # sound problems already told, each said once
        self.scan = ScanPlayer(self)   # look around (P3-T11a)
        self._registry = self.session.registry()
        self._dialogs: list[QDialog] = []
        self._answer_words: list[str] | None = None   # while a dialog's answer is carried out (P2-T17c)
        self._said_on_return: list[str] = []          # what it said, for the map's name as focus comes back
        self._opened_in: dict = {}                     # each open dialog: the region it was opened in
        self._held_key: str | None = None
        self._held_seen = 0.0              # when the system last said the held key is down
        self._held_vk = 0                  # the held key's Windows key code, to ask the keyboard (P4-T16c)
        # The Information panel and Details, made after the keys stop (P4-T16b): what is waiting, and the timer.
        self._regions_waiting = {"panel": False, "details": False}
        self.panel_settle_s = PANEL_SETTLE_S   # 0 makes them at once; the tests that read them after a move use it
        self._map_sized = False   # the map has had its first size, as the window opens (DP230)
        self._busy_timer = QTimer(self)   # shape mode working (P6-T36)
        self._busy_info: dict | None = None
        self._busy_timer.timeout.connect(lambda: self._busy_info and self.sounds.play(self._busy_info))
        self._regions_timer = QTimer(self)
        self._regions_timer.setSingleShot(True)
        self._regions_timer.timeout.connect(self._regions_settled)
        QApplication.instance().focusChanged.connect(self._focus_moved)
        self._hold_clock = _HoldClock(self)
        self._hold_clock.due.connect(self._hold_step)
        self._drive_clock = _HoldClock(self, "driving clock")   # P5-T6a
        self._drive_clock.due.connect(self._drive_step)
        self._beacon = _Beacon(self)
        self._humming = False   # the driving hum is looping (P5-T6f)
        self._keys_quiet = threading.Event()   # no key being answered (P5-T13q)
        self._keys_quiet.set()
        self._background = _Background(self, self.session, self._keys_quiet)
        self._report_names = _ReportNames(self, self.session)
        self._report_names.done.connect(lambda job, names: self._read_done(self.session.report_names_finish, job, names))
        self._background.done.connect(lambda job, found: self._read_done(self.session.crossed_finish, job, found))
        self.spoken_times: list[float] = []
        self._downloader = None   # made on the first install (P4-T6b)
        self.free_space = storage.free_space   # the tests give a stand-in (P4-T6g)
        self.folder_chooser = None   # asks for a folder: (parent, title, start) -> path or ""; the tests give a stand-in
        self._catalogues = None   # made on the first fetch of the catalogue (P4-T6d)
        self.offer_world = offer_world   # at start, offer the world pack if it is missing (P4-T6d): the program says yes
        self.pack_opener = None   # the internet, for the catalogue and the packs; the tests give a stand-in (rule 5)

        self.map = MapWidget(self, self.session)
        # Our own tree accessibility, so NVDA says level 1 for a group and level 2
        # for an item in it (DP135, INF-10). See desktop/panel_tree.py.
        self.tree = PanelTree()
        self.tree.setObjectName("panel")
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(self.words["panel"])
        self.tree.currentItemChanged.connect(self._tree_item_changed)
        # A group not yet filled is filled when it is opened (P3-T4a, NFR-1).
        self.tree.itemExpanded.connect(self._tree_item_expanded)
        self.tree.itemCollapsed.connect(lambda item: self._tell_subgroup(item, False))
        # A double click is Enter, but also opens or closes an item that only opens: the core says which (P6-T83). A
        # click only highlights, and a click on an item's arrow opens or closes it, as in any Windows tree.
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.itemDoubleClicked.connect(lambda _item, _column: self.dispatch("panel.go", click=True))
        self.details = QPlainTextEdit()
        self.details.setObjectName("details")
        self.details.setReadOnly(True)
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByKeyboard
                                             | Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.setTabChangesFocus(True)
        self.details.setAccessibleName(self.words["details"])
        # One entry, one line. A wrapped entry made NVDA read it again on each
        # screen line when arrowing down (PO feedback on spike S5).
        self.details.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        side = self.side = QSplitter(Qt.Orientation.Vertical)
        side.addWidget(self.tree)
        side.addWidget(self.details)
        # The status line and the move and zoom buttons under the map (P3-T18, VIS-1, SCP-2, ACC-2).
        # None of them takes the focus, so Tab keeps its three regions and the screen reader reads the
        # map as before; the line is a plain label, not a live region.
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        self._shape_full = False   # the window fills the screen for shape mode (P6-T67)
        self._on_top = False   # and is held above the taskbar (P6-T68)
        left_layout.addWidget(self.map, 1)
        self.controls = QWidget()
        controls_layout = QVBoxLayout(self.controls)
        controls_layout.setContentsMargins(4, 2, 4, 2)
        self.status_line = QLabel()
        self.status_line.setObjectName("status")
        self.status_line.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.status_line.setWordWrap(True)
        controls_layout.addWidget(self.status_line)
        buttons_row = QHBoxLayout()
        self.control_buttons: dict[str, QPushButton] = {}
        for b in self.session.controls()["buttons"]:
            button = QPushButton(b["label"])
            button.setToolTip(b["tooltip"])
            button.setObjectName("control_" + b["name"])
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.clicked.connect(lambda _=False, n=b["name"]: self.dispatch(n))
            buttons_row.addWidget(button)
            self.control_buttons[b["name"]] = button
        controls_layout.addLayout(buttons_row)
        left_layout.addWidget(self.controls, 0)
        main = QSplitter(Qt.Orientation.Horizontal)
        main.addWidget(left)
        main.addWidget(side)
        main.setStretchFactor(0, 3)
        main.setStretchFactor(1, 1)
        main.setSizes([800, 400])
        self.setCentralWidget(main)

        self._menu_filter = _MenuTabFilter(self)
        self.actions_by_name: dict[str, QAction] = {}
        self._build_menus()
        self.menuBar().setAccessibleName(self.words["menu_bar"])
        self.resize(1200, 800)

        self._key_filter = _KeyFilter(self)
        if install_filter:
            QApplication.instance().installEventFilter(self._key_filter)

        self.preload_sounds()
        # The start is not spoken: as the window appears, NVDA reads its title and then the map's
        # name, which cut the start off, so "Press F1 for keys" was never heard. The map is named
        # with the rest of the start instead, so it is heard once, in full (P2-T17d, checklist 1.2).
        # Shift+Space still repeats it.
        start = self.session.start()
        if quick_start:   # the Information panel and Details wait, as after a move, and are made first when needed
            start.panel_later = True
        self._carry_out_answer([start])
        self._said_on_return = []
        self._refresh_controls()
        self.map.name_at_start()
        self.map.setFocus()

    def _warm_up_job(self, job) -> None:
        """One of the core's start-up jobs, on its own thread (P4-T17r). One that fails is done again when needed."""
        try:
            job()
        except Exception:
            problem_watch.report_caught()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._shown_once:
            self._shown_once = True
            QTimer.singleShot(int(VOICE_AFTER_SHOWN_S * 1000), self, self._load_voice)

    def _read_done(self, finish, job, found) -> None:
        """What a thread read, back on the window's thread. One already on its way as the window closed is
        dropped: it started the panel's timer again, and the panel was made from a closed store."""
        if not self._closed:
            self.handle(finish(job, found))

    def _load_voice(self) -> None:
        """Begin loading the spatial voice, if it waits (P4-T17r)."""
        begin = getattr(self.voice, "start_loading", None)
        if begin is not None and not self._closed:
            begin()

    def preload_sounds(self) -> None:
        """Every earcon loaded and the sound device opened before the first step."""
        from mapcore.describe import earcon_list

        preload = getattr(self.sounds, "preload", None)
        if preload is not None:
            preload([self.session.earcon_file(e["event"]) for e in earcon_list()])

    def _new_session(self, start_at: str | None = None) -> MapSession:
        saved = storage.load(self.data_folder)
        return MapSession(platform="desktop", system=system(), packs=storage.find_packs(self.data_folder),
                          settings=saved.get("settings"), saved_state=saved.get("state"), start_at=start_at,
                          bookmarks=storage.load_bookmarks(self.data_folder))

    # Installing a pack (P4-T6b, PCK-5) ----------------------------------------
    # The pack manager (P4-T6d) calls install_pack with a catalogue entry. The bytes come on a thread of
    # their own; the words, and the pack opened in the session, come back on the window's thread.

    def install_pack(self, entry, opener=None) -> bool:
        """Download a catalogue entry into the packs folder and open it. False, with the reason said, when
        it is refused at once: a pack this version cannot use, or another download still running."""
        from desktop.downloads import Downloader
        from mapcore.session import ASSERTIVE

        if self._downloader is None:
            self._downloader = Downloader(self)
            self._downloader.said.connect(lambda text: self.handle(Response().speak(text)))
            self._downloader.finished.connect(self._pack_installed)
        opener = opener or self.pack_opener
        if opener is not None:
            self._downloader.opener = opener
        refused = self._downloader.start(entry, storage.packs_folder(self.data_folder))
        if refused:
            self.handle(Response().speak(refused, ASSERTIVE))
            return False
        return True

    def download_status(self) -> dict:
        """For the pack manager's lines (P4-T6f): the pack downloading now and the .part files in the packs folder."""
        from desktop.downloads import parts

        downloading = self._downloader.downloading if self._downloader is not None else []
        folder = storage.packs_folder(self.data_folder)
        shown = storage.folder_in_use(self.data_folder)   # with --pack, the folder given (P4-T17ag)
        return {"downloading": downloading, "parts": parts(folder), "free": self.free_space(shown),
                "folder": str(shown)}

    def choose_packs_folder(self, parent, title: str, start: str) -> str:
        """The standard folder box (the words are the core's), or the stand-in the tests give."""
        if self.folder_chooser is not None:
            return self.folder_chooser(parent, title, start)
        return QFileDialog.getExistingDirectory(parent, title, start)

    def move_packs_folder(self, chosen) -> bool:
        """Move packs folder (P4-T6g): the core accepts the folder, the packs are closed, their files moved, the choice
        saved and the packs opened again. A failure part way puts everything back and says so. True when moved."""
        new, old = Path(chosen), storage.packs_folder(self.data_folder)
        busy = self._downloader is not None and bool(self._downloader.downloading)
        problem = "busy" if busy else storage.move_problem(old, new)
        files = storage.pack_files(old)
        r = self.session.run("packs.manager_move", folder=str(new), problem=problem,
                             need=sum(f.stat().st_size for f in files), free=self.free_space(new))
        self.handle(r)
        if not r.move_packs:
            return False
        names = [f.name for f in files if f.name.endswith(".pack")]
        self.session.remove_packs(names)
        ok = storage.move_pack_files(old, new)
        if ok:
            storage.set_packs_folder(new, self.data_folder)
        self.handle(self.session.add_packs(storage.find_packs(self.data_folder)))
        self.handle(self.session.run("packs.manager_moved", folder=str(new), ok=ok))
        self._refresh_pack_manager()
        return ok

    def _pack_installed(self, entry, path, text: str) -> None:
        from mapcore.session import ASSERTIVE

        if path is None:   # failed or cancelled: the pack manager shows what is held (P4-T6f)
            if text:
                self.handle(Response().speak(text, ASSERTIVE))
            self._refresh_pack_manager()
            return
        if path.name.endswith(install.PART):   # an update: the pack in use is closed, then replaced (P4-T6d)
            final = path.with_name(path.name[:-len(install.PART)])
            self.session.remove_packs([final.name])
            try:
                os.replace(path, final)
            except OSError:
                path.unlink(missing_ok=True)
                self.handle(Response().speak(install.failed(entry), ASSERTIVE))
                return
            path = final
        response = self.session.add_packs([path])
        if not response.packs_damaged and len(response.announcements) == 0:
            response.speak(text, ASSERTIVE)
        self.handle(response)
        self._refresh_pack_manager()

    # The catalogue, read on a thread of its own (P4-T6d). The callback gets the text and whether it was read.

    def fetch_catalogue(self, url: str, callback) -> None:
        from desktop.downloads import CatalogueFetcher

        if self._catalogues is None:
            self._catalogues = CatalogueFetcher(self)
            self._catalogues.done.connect(lambda cb, text, ok: cb(text, ok))
        self._catalogues.opener = self.pack_opener
        self._catalogues.start(url, callback)

    def _offer_world(self, offer: dict) -> None:
        """At the first start with no world pack: the catalogue is read, and the core offers it (P4-T6d)."""
        def answer(text: str, ok: bool) -> None:
            self.handle(self.session.run("packs.first_run", **({"text": text} if ok else {"failed": True})))

        url = offer["catalogue_urls"]["desktop"]
        if url:
            self.fetch_catalogue(url, answer)
        else:
            self.handle(self.session.run("packs.first_run", unset=True))

    def _offer_update(self, check: dict) -> None:
        """At start: the catalogue is read in the background, and the core offers a newer pack once. Nothing is said
        when it cannot be read (P4-T6e)."""
        url = check["catalogue_urls"]["desktop"]
        if url:
            self.fetch_catalogue(url, lambda text, ok: ok and self.handle(self.session.run("packs.update_offer", text=text)))

    def _delete_pack_files(self, names) -> None:
        """Packs just removed: their files go (the core has closed them). Only a file's own name, in the packs folder."""
        folder = storage.packs_folder(self.data_folder)
        for name in names:
            if name and Path(name).name == name:
                try:
                    (folder / name).unlink(missing_ok=True)
                except OSError:
                    pass

    def _refresh_pack_manager(self) -> None:
        for box in self._dialogs:
            if isinstance(box, PackManagerDialog):
                box.refresh()

    def closeEvent(self, event):
        if self._downloader is not None:
            self._downloader.cancel()
        self.save()
        self._regions_timer.stop()   # what waits for the keys to stop is not made from a closed store
        self._regions_waiting = {"panel": False, "details": False}
        try:
            QApplication.instance().focusChanged.disconnect(self._focus_moved)
        except (RuntimeError, TypeError):
            pass
        self._closed = True
        self._hold_clock.stop()
        self._drive_clock.stop()
        self._beacon.stop()
        self._hum({"placed": None})
        self.scan.stop()
        QApplication.instance().removeEventFilter(self._key_filter)
        self.map.stop_drawing()
        self.voice.close()
        self.spatial.close()
        self._report_names.stop()
        self._background.stop()   # before the store it reads is closed (P2-T17w)
        for thread in self._warm_up:   # and the start-up reading (P4-T17r)
            thread.join(timeout=10)
        self.session.store.close()
        super().closeEvent(event)

    def save(self) -> None:
        """Settings, changed keys and the last place, zoom and step (PLT-5)."""
        storage.save(self.session.save(), self.data_folder)

    # Menus, from the registry -------------------------------------------

    def _build_menus(self):
        self.menuBar().clear()
        self.actions_by_name.clear()
        for menu in self._registry["menus"]:
            qmenu: QMenu = self.menuBar().addMenu(self._with_access(menu["label"], menu.get("access", "")))
            qmenu.installEventFilter(self._menu_filter)
            for item in menu["items"]:
                if item.get("section"):
                    qmenu.addSeparator()
                name = item["name"]
                text = f"{item['label']}\t{item['key_text']}" if item["key"] else item["label"]
                action = QAction(text, self)
                if item["toggle"]:
                    action.setCheckable(True)
                    action.setChecked(bool(self.session.toggles().get(name)))
                action.triggered.connect(lambda _checked=False, n=name: self._menu_command(n))
                qmenu.addAction(action)
                self.actions_by_name[name] = action

    def _refresh_toggles(self):
        for name, on in self.session.toggles().items():
            action = self.actions_by_name.get(name)
            if action is not None:
                action.setChecked(on)

    @staticmethod
    def _with_access(label: str, letter: str) -> str:
        """Mark the access letter with "&", so Alt+letter opens the menu."""
        i = label.lower().find(letter.lower()) if letter else -1
        return label if i < 0 else f"{label[:i]}&{label[i:]}"

    def _menu_command(self, name: str):
        self.dispatch(name)
        if self.focusWidget() is None or self.focusWidget() is self.menuBar():
            self.map.setFocus()

    # Focus between the regions -------------------------------------------

    def region_of(self, widget) -> str | None:
        while widget is not None:
            if widget is self.map:
                return "map"
            if widget is self.tree:
                return "panel"
            if widget is self.details:
                return "details"
            if widget is self.menuBar() or isinstance(widget, QMenu):
                return "menu"
            widget = widget.parentWidget()
        return None

    def focus_region(self, region: str):
        if region == "map":
            self.map.setFocus(Qt.FocusReason.TabFocusReason)
        elif region == "panel":
            if self.tree.currentItem() is None and self.tree.topLevelItemCount():
                self.tree.setCurrentItem(self.tree.topLevelItem(0))
            self.tree.setFocus(Qt.FocusReason.TabFocusReason)
        elif region == "details":
            self.details.setFocus(Qt.FocusReason.TabFocusReason)
        elif region == "menu":
            bar = self.menuBar()
            bar.setFocus(Qt.FocusReason.TabFocusReason)
            if bar.actions():
                bar.setActiveAction(bar.actions()[0])

    def focusNextPrevChild(self, forward: bool) -> bool:
        current = self.region_of(self.focusWidget()) or "map"
        if current == "menu":  # leaving the menu bar: on to the map, or back to Details
            current, forward = ("details", True) if forward else ("map", False)
        shown = {"map": self.map, "panel": self.tree, "details": self.details}
        i, step = self.REGIONS.index(current), 1 if forward else -1
        for _ in self.REGIONS:   # past a region that is hidden, as Details is in shape mode (P6-T66)
            i = (i + step) % len(self.REGIONS)
            if shown[self.REGIONS[i]].isVisibleTo(self):
                break
        self.focus_region(self.REGIONS[i])
        return True

    # Keys -----------------------------------------------------------------

    def key_pressed(self, event) -> bool:
        """Returns True when the key was ours. Keys in dialogs and other windows are never touched."""
        name = key_name(event, mac=self.session.system == "mac")
        if name is None or name in ("Tab", "Shift+Tab") and not self.session.describing:
            return False
        region = self.region_of(QApplication.focusWidget()) or "map"
        if region in ("panel", "details") and any(self._regions_waiting.values()):
            self.flush_regions()   # a key in the panel or Details reads what it shows (P4-T16b)
        started = time.time()
        command = self.session.command_for_key(name, region)
        if command is None and not self.session.describing:
            return False
        held = command is not None and not self.session.describing and command.held
        if held:
            if event.isAutoRepeat():   # the hold timer steps; a repeat only shows the key is still down
                if self._held_key == command.name:
                    self._held_seen = time.perf_counter()
                return True
            self._held_key = command.name
            self._held_seen = time.perf_counter()
            self._held_vk = event.nativeVirtualKey() if sys.platform == "win32" else 0
        if command is not None and not self.session.describing:
            self._shape_first(command.name)
        line = self.details.textCursor().blockNumber() if region == "details" else None   # for Enter on a line
        with self._answering():   # the key's work first, then the drawing and the search (P5-T13q)
            response = self.session.press(name, region, line=line)
        if response is None:
            return False
        self.handle(response, key_at=started)
        if held:
            self._arm_hold()
        return True

    def key_released(self, event) -> bool:
        if event.key() == Qt.Key.Key_Shift and not event.isAutoRepeat():
            self.scratch_end()
        if event.isAutoRepeat() or self._held_key is None:
            return False
        key = key_name(event, mac=self.session.system == "mac")
        command = self.session.command_for_key(key, "map") if key else None
        if command is not None and command.name == self._held_key:
            self.release_held()
        return False

    def scratch_end(self) -> None:
        """Shift was let go: a scratch journey goes back (P5-T2k, DP280). The core says whether one is open; with
        none, nothing is sent. Sent at once, with no waiting for the screen reader (P5-T0f)."""
        if self.session.scratch_open:
            self.handle(self.session.run("network.scratch_end"))

    def release_held(self) -> None:
        """The held key or the drag ended: only the final place is spoken, and it interrupts older speech (ANN-3)."""
        self._held_key = None
        self._hold_clock.cancel()
        self.handle(self.session.release())

    def _arm_hold(self) -> None:
        due = self.session.hold_due()
        if due is not None and self._held_key is not None:
            self._hold_clock.arm(time.perf_counter() + due)

    def _hold_step(self) -> None:
        """The hold clock: the next step and its click, on time (DP129, DP140)."""
        if self._held_key is None:
            return
        if time.perf_counter() - self._held_seen > HOLD_SILENCE_S or not self.key_still_down():
            self.release_held()   # the key was let go without our hearing of it
            return
        self.handle(self.session.run(self._held_key, held=True, repeat=True))
        self._arm_hold()

    def _arm_drive(self) -> None:
        """After every response: the driving clock is set for the next move, or cancelled when not driving."""
        if self._closed:
            return
        due = self.session.drive_due()
        if due is None:
            self._drive_clock.cancel()
        else:
            self._drive_clock.arm(time.perf_counter() + due)

    def _drive_step(self) -> None:
        """The driving clock: the next move and its click, on time (P5-T6a)."""
        if self._closed or self.session.drive_due() is None:
            return
        self.handle(self.session.run("drive.step"))

    def key_still_down(self) -> bool:
        """Whether the held key is down now, asked of the keyboard on Windows (P4-T16c). The release can be
        read late, behind slow work or the screen reader, and the hold's clock then stepped a second time for
        one tap. Elsewhere, and for keys the tests make, the release alone ends the hold."""
        if not self._held_vk or sys.platform != "win32":
            return True
        import ctypes

        return bool(ctypes.windll.user32.GetAsyncKeyState(self._held_vk) & 0x8000)

    def changeEvent(self, event):
        # Another window took the keyboard while a key was held: its release will never come here.
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            if self._held_key:
                self.release_held()
            self.scratch_end()   # nor will Shift's (P5-T2k)
        if event.type() == QEvent.Type.ActivationChange and self._shape_full:
            self._keep_on_top()
        super().changeEvent(event)

    # Commands and responses ---------------------------------------------

    @contextmanager
    def _answering(self):
        """While a key is answered, the map's drawing and the search along the last move's path wait between their
        steps, so the key has Python to itself (P5-T13q). Each goes on after it, or is dropped for the newer one
        the key asks for."""
        self._keys_quiet.clear()
        try:
            with self.map.drawing_held():
                yield
        finally:
            self._keys_quiet.set()

    def dispatch_key(self, key: str, region: str) -> bool:
        with self._answering():   # P5-T13q
            response = self.session.press(key, region)
        if response is None:
            return False
        self.handle(response)
        return True

    def open_url(self, url: str) -> None:
        """Open an address in the default browser (P3-T5b). Tests replace this method, so none opens."""
        QDesktopServices.openUrl(self.address_of(url))

    @staticmethod
    def address_of(url: str) -> QUrl:
        """An address with no https: is a page that comes with TobyMap, in its web folder (P6-T114)."""
        if QUrl(url).isRelative():
            return QUrl.fromLocalFile(str(Path(__file__).resolve().parent.parent / "web" / url))
        return QUrl(url)

    def dispatch(self, name: str, **args):
        self._shape_first(name)
        self.handle(self.session.run(name, **args))

    def handle(self, response, key_at: float | None = None):
        if response.stop_voice:
            self.voice.stop()   # a key press stops the voice before anything is said (P2-T17n, SON-3)
            if self.scan.playing:   # and look around with it (P3-T11a)
                self.scan.stop()
                self.spatial.stop("scan")
        # Focus moved within the window, as after Enter on an item of the Information panel, goes
        # first: the screen reader stops speaking when the focus moves, so the place said after the
        # move is heard (P2-T17k). The panel is brought up to date first, so the item is there.
        focus_first = bool(response.focus) and response.focus["region"] in ("panel", "details")
        if focus_first:
            self._refresh_regions(response)
            self._apply_focus(response.focus)
        for a in response.announcements:
            if a["channel"] == "braille":
                if not self.announcer.braille(a["text"]) and a.get("fallback"):
                    self.announcer.speak(a["fallback"], "polite")
            elif self._answer_words is not None:
                self._answer_words.append(a["text"])   # said once, by the map's name, as the dialog closes
                self.spoken_times.append(time.time())
            else:
                self.announcer.speak(a["text"], a["priority"])
                self.spoken_times.append(time.time())
        for event in response.earcons:
            self._play(event)
        for placed in response.sounds:
            self._play_placed(placed)
        if response.sweep is not None:   # shape mode's scan (P6-T27): played, or a sweep playing stopped
            _played, custom_failed = self.spatial.sweep(response.sweep)
            if response.sweep:
                self._tell_placed_problems(response.sweep[0], custom_failed)
        if response.voice:
            self._say(response.voice, self.spatial.last_end if response.voice["after"] and response.sounds else None)
        self._beacon.update(response.beacon, response.turn)
        self._hum(response.hum)
        if response.tones is not None:   # the beacons of shape mode's drive, which never stop (P6-T39)
            _played, custom_failed = self.spatial.tones(response.tones)
            if response.tones["placed"]:
                self._tell_placed_problems(response.tones["placed"][0], custom_failed)
        if response.scan:
            self.scan.start(response.scan)
        if response.announcements or response.earcons:
            from mapcore import diagnostics

            diagnostics.add_shell(self.session, key_pressed_at=key_at, handed_over_at=time.time())
        if response.redraw:
            self.map.redraw()
        self._refresh_controls()
        if not focus_first:
            if response.panel_later and self.panel_settle_s > 0                     and self.region_of(QApplication.focusWidget()) not in ("panel", "details"):   # read now there
                self._regions_later(response)
            else:
                self._refresh_regions(response)
        if response.bookmarks_damaged:   # kept, renamed, before anything is written in its place (P4-T8a)
            storage.set_aside_bookmarks(self.data_folder)
        for name in response.packs_damaged:   # kept, renamed, so it is not opened again (P4-T7a)
            for path in storage.find_packs(self.data_folder):
                if path.name == name:
                    storage.set_aside_pack(path)
        if response.bookmarks is not None:
            storage.save_bookmarks(response.bookmarks, self.data_folder)
        if response.settings_changed:
            self.save()
        if response.settings_changed or response.menus_changed:   # menus_changed: the Navigation menu's words
            self._registry = self.session.registry()
            self._build_menus()
        self._refresh_toggles()
        self._apply_shape()
        for opener in response.toggle_items:
            self._toggle_tree_item(opener)
        if response.focus and not focus_first:
            self._apply_focus(response.focus)
        if response.dialog:
            self._open_dialog(response.dialog)
        if response.save_file:
            self._save_file(response.save_file)
        if response.remove_files:   # the pack manager's Remove (P4-T6d)
            self._delete_pack_files(response.remove_files)
        if response.install:   # the pack manager's Install and Update, and the world pack's offer (P4-T6d)
            from mapcore.packs.catalogue import Entry

            self.install_pack(Entry.from_dict(response.install["entry"]))
            self._refresh_pack_manager()
        if response.cancel_download and self._downloader is not None:   # Cancel download (P4-T6f): the part is kept
            self._downloader.cancel(response.cancel_download)
        if response.world_offer and self.offer_world:
            self._offer_world(response.world_offer)
        if response.welcome and self.offer_world:   # once the window is up (P6-T115)
            QTimer.singleShot(0, self, lambda: self.dispatch("help.welcome"))
        if response.update_check and self.offer_world:
            self._offer_update(response.update_check)
        if response.open_url:
            self.open_url(response.open_url)
        if response.action == "exit":
            self.close()
        if response.background:
            self._background.start()
        if response.report is not None:   # the report dialog's list changed, as when its names arrive (P4-T17ba2)
            for box in self._dialogs:
                if isinstance(box, ReportDialog):
                    box.update_state(response.report)
        if response.report_names:
            self._report_names.start()
        self._arm_drive()

    def _shape_first(self, command: str) -> None:
        """Before shape mode is entered the window fills the screen, so the core fits the view, and says its scale,
        at the full size (P6-T67)."""
        if command == "shape.toggle" and self.session.shape_here():
            self._fill_screen(True)
            # The new sizes reach the map, and the core, now. No key is let in meanwhile.
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
            self._lay_out()

    def _fill_screen(self, on: bool) -> None:
        """Shape mode's window (P6-T67): the map and the Information panel alone, with no title bar, menu bar, status
        line, buttons or Details, over the taskbar. Off, the window is as it was."""
        if on == self._shape_full:
            return
        self._shape_full = on
        if self.details.hasFocus() or on and self.region_of(QApplication.focusWidget()) == "menu":
            self.map.setFocus()
        self.menuBar().setVisible(not on)
        self.controls.setVisible(not on and self.session.controls()["show"])
        self.details.setVisible(not on)
        self._lay_out()   # without the buttons' width, which a small or much enlarged screen may not have
        state = self.windowState()
        full = Qt.WindowState.WindowFullScreen
        self.setWindowState(state | full if on else state & ~full)   # maximised before, it is maximised again
        self._keep_on_top()
        if on and self.tree.topLevelItemCount():   # the panel starts at its first group
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(self.tree.topLevelItem(0))
            self.tree.blockSignals(False)

    def _keep_on_top(self) -> None:
        """In shape mode, and only while this window is the active one, it is held above the taskbar (P6-T68)."""
        want = self._shape_full and self.isActiveWindow()
        if want == self._on_top or not on_top.works():
            return
        self._on_top = want
        (on_top.hold if want else on_top.let_go)(int(self.winId()))

    @staticmethod
    def _lay_out() -> None:
        """The layouts brought up to date now: a layout asks the one around it, three deep, each by a posted event."""
        for _ in range(3):
            QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)

    def _apply_shape(self) -> None:
        """Shape mode (P6-T26): the window fills the screen, and the Information panel is hidden when its key hides
        it. The core says how things are after every response; the map's keys are shape mode's in the core itself."""
        view = self.session.shape_view()
        self._fill_screen(view is not None)
        title = self.words["window_title"] if view is None else view["title"]
        if self.windowTitle() != title:
            self.setWindowTitle(title)
        hide = view is not None and not view["panel"]
        if hide and self.tree.hasFocus():
            self.map.setFocus()
        self.side.setVisible(not hide)   # so the map fills the window (P6-T34)
        # A click every second while the shape is worked out (P6-T36): the core says which and how often.
        busy = view["busy"] if view is not None else None
        if busy is None:
            self._busy_timer.stop()
        elif not self._busy_timer.isActive():
            self._busy_info = busy["earcon"]
            self._busy_timer.start(int(busy["every_ms"]))

    def drawing_shown(self) -> None:
        """A new drawing of the map is on the screen: the status line may now say some small areas are not
        drawn (P3-T24a)."""
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        """The status line says what C and H say, after every move; a setting hides it and the buttons (P3-T18)."""
        c = self.session.controls()
        self.controls.setVisible(c["show"] and not self._shape_full)   # not as shape mode is entered (P6-T67)
        self.status_line.setText(c["status"])
        self.status_line.setAccessibleName(c["status_name"])
        for b in c["buttons"]:   # named for what the key does now: North or Forward or Up (P3-T18b)
            self.control_buttons[b["name"]].setText(b["label"])
            self.control_buttons[b["name"]].setToolTip(b["tooltip"])

    def _refresh_regions(self, response) -> None:
        """The panel and Details brought up to date, with what was waiting for the keys to stop (P4-T16b)."""
        panel = response.panel_stale or self._regions_waiting["panel"]
        details = response.details_stale or self._regions_waiting["details"]
        if response.panel_stale or response.details_stale or response.focus:
            self.flush_regions(panel, details)

    def flush_regions(self, panel: bool | None = None, details: bool | None = None) -> None:
        """Make what is waiting now: before a key that reads the panel, as the focus goes to it, and after a
        move once the keys stop."""
        panel = self._regions_waiting["panel"] if panel is None else panel
        details = self._regions_waiting["details"] if details is None else details
        self._regions_waiting = {"panel": False, "details": False}
        self._regions_timer.stop()
        if panel:
            self.map.refresh_name()
            self._fill_tree()
        if details:
            self.details.setPlainText(self.session.details())

    def _regions_later(self, response) -> None:
        """A move: the panel and Details wait until the keys stop (P4-T16b, NFR-1). Making them after every
        tap took up to a second with England's pack open, and the next keys queued behind it. The map's name,
        which NVDA reads, costs nothing and is kept up to date at once."""
        if response.panel_stale:
            self._regions_waiting["panel"] = True
            self.map.refresh_name()
        if response.details_stale:
            self._regions_waiting["details"] = True
        self._regions_timer.start(int(self.panel_settle_s * 1000))

    def _focus_moved(self, _old, new) -> None:
        """Tab or a click into the panel or Details: what waits is made first, so they are read as they are."""
        if any(self._regions_waiting.values()) and self.region_of(new) in ("panel", "details"):
            self.flush_regions()

    def map_resized(self, width: int, height: int) -> None:
        """The map has a new size: the core is told, and the panel, whose Nearby and Contained by list from the
        map window, is made again (DP230, NAV-13). As the window first opens it is made at once, so it is right
        when first read; later, as for a move, once the resizing stops."""
        response = self.session.map_resized(width, height)
        first, self._map_sized = not self._map_sized, True
        if not response.panel_stale:
            return
        if first:
            if not self._regions_waiting["panel"]:   # a quick start makes it soon, at this size (P4-T3)
                self.flush_regions(panel=True, details=self._regions_waiting["details"])
        else:
            self._regions_later(response)

    def _regions_settled(self) -> None:
        if self._held_key is not None:   # still moving: wait for the release
            self._regions_timer.start(int(self.panel_settle_s * 1000))
            return
        self.flush_regions()

    def _play(self, event: str) -> None:
        info = self.session.earcon_file(event)
        played, custom_failed = self.sounds.play(info)
        self._tell_own_file_failed(info, custom_failed)

    def _tell_own_file_failed(self, info: dict, failed: bool) -> None:
        """Your own file could not be played, so the default was: said once for each file,
        not at every step (SON-8)."""
        told = f"own_file {info['event']} {info.get('custom')}"
        if failed and told not in self._told:
            self._told.add(told)
            self.handle(self.session.earcon_failed(info["event"]))

    def _say(self, voice: dict, start_frame: int | None) -> None:
        """A label in the spatial voice (P2-T7). While the voice is starting, each label says so;
        a voice that is missing or would not start is told once."""
        self._load_voice()   # still waiting at a quick start: it begins now, and says it is starting (P4-T17r)
        state = self.voice.say(voice, start_frame)
        if state == "loading" or (state in ("missing", "failed") and f"voice_{state}" not in self._told):
            self._told.add(f"voice_{state}")
            self.handle(self.session.voice_problem(state))

    def play_scan_item(self, item: dict, first: bool) -> None:
        """One item of look around (P3-T11a): its sound, under the tag "scan", then its label when the
        sound ends. A voice still starting, missing or failed is told at the first item only."""
        if item["sound"] is not None:
            self._play_placed(item["sound"], tag="scan")
        start = self.spatial.last_end if item["sound"] is not None else None
        if first:
            self._say(item["voice"], start)
        else:
            self.voice.say(item["voice"], start)

    def scan_sounding(self) -> bool:
        """Whether the item look around is playing still sounds: its sound, or its label being made or played."""
        return self.spatial.playing("scan") or self.voice.busy

    def _play_placed(self, placed: dict, tag: str | None = None) -> None:
        """A sound placed in space by the core (P2-T6). A missing sound device, or HRTF data, is
        told once, in the core's words, and the sound carries on as well as it can. A tag stops
        the last sound with the same tag, so they never pile up."""
        _played, custom_failed = self.spatial.play(placed, tag=tag)
        self._tell_placed_problems(placed, custom_failed)

    def _beat(self, placed: dict, interval_s: float, once: dict | None = None) -> None:
        """The beacon's sound, repeated by the sound player (P2-T16h), and once, a sound in place of the next one
        (P6-T49)."""
        _played, custom_failed = self.spatial.beat(placed, interval_s)
        self._tell_placed_problems(placed, custom_failed)
        if once is not None:
            _played, custom_failed = self.spatial.beat_once(once)
            self._tell_placed_problems(once, custom_failed)

    def _hum(self, hum: dict | None) -> None:
        """The driving hum (P5-T6f, NAV-14): the core's hum looped by the sound player, at its new pitch at once, or
        stopped, at once or falling in pitch as the core's stop says (P5-T13z). A response's hum of None changes
        nothing."""
        if hum is None:
            return
        placed = hum["placed"]
        if placed is None:
            if self._humming:
                self.spatial.stop_hum(hum.get("stop"))
            self._humming = False
            return
        _played, custom_failed = self.spatial.hum(placed)
        self._humming = True
        self._tell_placed_problems(placed, custom_failed)

    def _tell_placed_problems(self, placed: dict, custom_failed: bool) -> None:
        self._tell_own_file_failed(placed["file"], custom_failed)
        for problem, happened in (("no_device", self.spatial.missing), ("no_hrtf", self.spatial.hrtf_missing)):
            if happened and problem not in self._told:
                self._told.add(problem)
                self.handle(self.session.sound_problem(problem))

    def _apply_focus(self, focus: dict):
        if focus["region"] == "map":
            self.map.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if focus["region"] == "details":
            self.details.moveCursor(self.details.textCursor().MoveOperation.Start)
            self.details.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if focus["region"] == "menu":
            self.focus_region("menu")
            return
        if focus["region"] == "panel":
            target = self._item_by_id(focus.get("item"), focus.get("group")) if focus.get("item") else None
            if target is None:
                group = self._group_item(focus.get("group") or "within")
                if focus.get("heading") and group is not None:   # Shift and a number: the heading, opened
                    group.setExpanded(True)
                    target = group
                else:
                    target = group.child(0) if group is not None and group.childCount() else group
            if target is not None:
                parent = target.parent()
                while parent is not None:   # an item under a heading inside a group, as in Contains
                    parent.setExpanded(True)
                    parent = parent.parent()
                self.tree.setCurrentItem(target)
            self.tree.setFocus(Qt.FocusReason.OtherFocusReason)

    # Dialogs --------------------------------------------------------------

    def _open_dialog(self, dialog: dict):
        kind = dialog.get("kind", "text")
        if dialog.get("copy"):
            QGuiApplication.clipboard().setText(dialog["copy"])
        if kind == "settings":
            box = SettingsDialog(self, self.session, self.words, export_cb=self._export_settings,
                                 import_cb=self._import_settings, reset_cb=lambda: self.dispatch("settings.reset"))
            box.finished.connect(lambda _r, b=box: [self.handle(r) for r in b.responses])   # never moves you
        elif kind == "sounds":
            box = SoundsDialog(self, dialog["title"], dialog["items"], dialog["play"], self.words["close"],
                               play=lambda event: self.dispatch("sound.preview", event=event))
        elif kind in ("history", "choose"):
            # Hierarchy mode's lists, the ambiguous up and Down's two lists, are the location history's
            # list with Cancel in place of Close (P3-T6b, ACC-7). Cancel runs nothing, so you stay.
            close = dialog["cancel"] if kind == "choose" else self.words["close"]
            box = HistoryDialog(self, dialog["title"], dialog["lines"], close, dialog["help"],
                                go=lambda index: self.session.run(dialog["go"], index=index),
                                speak=lambda text: self.announcer.speak(text, "assertive"),
                                current=dialog.get("current", 0), ok_label=dialog.get("ok"),
                                list_name=dialog.get("list"))
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "search":   # Ctrl+F (P3-T8c): the core searches and says every word
            box = SearchDialog(self, dialog, run=self.session.run,
                               speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
            if dialog.get("back"):   # opened by the query builder: Cancel goes back to it (P3-T28q)
                box.rejected.connect(lambda: self._carry_out_answer([self.session.run(dialog["back"])]))
        elif kind == "query":   # Q (P3-T10b): three lists, a distance for "within a distance of", OK and Cancel
            box = QueryDialog(self, dialog, run=self.session.run,
                              speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "tree":   # W (P3-T9a): the world as a tree, each branch read when opened
            box = WorldTreeDialog(self, dialog, run=self.session.run,
                                  speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "layers":
            box = LayersDialog(self, dialog, check=lambda low, high: self.session.run(dialog["check"], low=low, high=high),
                               speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda b=box: self._carry_out_answer(
                self.session.run(dialog["set"], layer=i, values=v) for i, v in b.changes()))
        elif kind == "views":   # the map views (P3-T28h): changes are kept by OK only
            box = ViewsDialog(self, dialog, run=self.session.run,
                              speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda b=box: self._carry_out_answer([self.session.run(dialog["apply"], index=b.row)]))
        elif kind == "reference_areas":   # Ctrl+Shift+R (P6-T12): removals held until OK
            box = ReferenceAreasDialog(self, dialog, run=self.session.run,
                                       speak=lambda text: self.announcer.speak(text, "assertive"))
            box.accepted.connect(lambda: self._carry_out_answer([self.session.run(dialog["apply"])]))
        elif kind == "input":
            box = InputDialog(self, dialog, submit=lambda text: self.session.run(dialog["submit"], text=text))
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "fields":   # a few settings with OK and Cancel, such as shape mode's colours (P6-T28)
            box = FieldsDialog(self, dialog, run=self.session.run)
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "bookmark":   # Ctrl+Enter (P4-T8b): the core fills it and carries out OK
            box = BookmarkDialog(self, dialog, run=self.session.run)
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind in ("bookmark_manager", "bookmark_list"):   # P4-T8e: changes held until the manager's OK (P4-T17w)
            box = (BookmarkManagerDialog if kind == "bookmark_manager" else BookmarkListDialog)(
                self, dialog, run=self.session.run, handle=self.handle,
                speak=lambda text: self.announcer.speak(text, "assertive"))
        elif kind == "pack_manager":   # P (P4-T6d): the packs, each change kept at once
            box = PackManagerDialog(self, dialog, run=self.session.run, handle=self.handle,
                                    speak=lambda text: self.announcer.speak(text, "assertive"),
                                    fetch=self.fetch_catalogue, status=self.download_status,
                                    choose=self.choose_packs_folder, move=self.move_packs_folder)
        elif kind == "report":   # Enter on Run report (P4-T17ba2): the core makes the list, its order and its rows
            box = ReportDialog(self, dialog, run=self.session.run, rows=self.session.report_rows,
                               position=self.session.report_position, handle=self.handle)
            box.accepted.connect(lambda b=box: self._carry_out_answer([b.response]))
        elif kind == "confirm":   # a question, such as Reset all settings (P2-T18h)
            box = ConfirmBox(self, dialog)
            box.finished.connect(lambda _r, b=box: self._confirm_answered(b, dialog))
        else:
            box = TextDialog(self, dialog["title"], dialog["text"], self.words["close"])
        self._dialogs.append(box)
        # The focus goes back to where the box was opened: the Information panel or Details, or else
        # the map (P2-T17k, desktop checklist 10.5).
        opened_in = self.region_of(QApplication.focusWidget())
        self._opened_in[box] = opened_in if opened_in in ("panel", "details") else "map"
        box.finished.connect(lambda _r, b=box: self._dialog_closed(b))
        box.open()

    def _confirm_answered(self, box, dialog: dict) -> None:
        """A question's answer. One with a check box is told of either button, and "then" is a command to run after
        either, such as the welcome after the world pack's question (P6-T115)."""
        if dialog.get("check"):
            self._carry_out_answer([self.session.run(dialog["submit"], yes=box.confirmed, checked=box.checked)])
        elif box.confirmed:
            self._carry_out_answer([self.session.run(dialog["submit"])])
        if dialog.get("then"):
            self._carry_out_answer([self.session.run(dialog["then"])])

    def _carry_out_answer(self, responses) -> None:
        """A dialog's answer, such as Go to's place or the layers changed. What it says is kept, not
        spoken: the dialog closes into the map, and NVDA reads the map's name as the focus arrives,
        so speaking it too said the place twice (P2-T17c, desktop checklist 5.2, 5.4, 7.4)."""
        self._answer_words = []
        try:
            for r in responses:
                self.handle(r)
        finally:
            self._said_on_return.extend(self._answer_words)
            self._answer_words = None

    def _dialog_closed(self, box):
        """The focus comes back to the map, named with what the dialog's answer said, or else with
        the place as it is now, after the dialog's changes: said once, and never the old place."""
        if box in self._dialogs:
            self._dialogs.remove(box)
        region = self._opened_in.pop(box, "map")
        if self._dialogs:
            # The answer opened another box, as choosing a kind in Down's first list does (P3-T6b): the
            # focus stays in it, and comes back to where the first was opened when it closes.
            self._opened_in[self._dialogs[-1]] = region
            return
        said, self._said_on_return = self._said_on_return, []
        if region != "map":
            # Back in the panel or Details, the focus arrives on an item or the text, which the
            # screen reader reads; what the answer said follows it, spoken (P2-T17k).
            (self.tree if region == "panel" else self.details).setFocus(Qt.FocusReason.OtherFocusReason)
            for text in said:
                self.announcer.speak(text, "assertive")
            return
        self.map.name_on_return(" ".join(said) or None)
        self.map.setFocus()

    def _save_file(self, spec: dict) -> None:
        """The core's file to save (P4-T9d): the standard Save box, then the core's words, with the focus back on the
        bookmark manager's list when it is open. Cancel says nothing."""
        manager = next((b for b in self._dialogs if isinstance(b, BookmarkManagerDialog)), None)
        said = save_text_file(manager or self, spec)
        if manager is not None:
            manager.list.setFocus()
        if said:
            self.announcer.speak(said, "assertive")

    def _export_settings(self):
        path, _ = QFileDialog.getSaveFileName(self, self.words["export"], "tobymap-settings.json", "JSON (*.json)")
        if path:
            storage.export_to(self.session.save(), Path(path))

    def _import_settings(self):
        path, _ = QFileDialog.getOpenFileName(self, self.words["import"], "", "JSON (*.json)")
        if not path:
            return
        try:
            data = storage.import_from(Path(path))
        except (OSError, ValueError):
            return
        storage.save(data, self.data_folder)
        saved = storage.load(self.data_folder)
        self.session.settings = type(self.session.settings).from_dict(saved.get("settings"))
        self.session.world.use_units(self.session.settings["units"])
        self.session.world.restore(saved.get("state", self.session.world.to_dict()))
        self.session.areas = self.session._here()
        self.handle(self.session.run("where.am_i"))
        self.handle(Response(redraw=True, panel_stale=True, details_stale=True, settings_changed=True))

    # The Information panel ------------------------------------------------

    def _group_item(self, group_id: str | None):
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            if item.data(0, ITEM_ID) == f"group:{group_id}":
                return item
        return None

    def _item_by_id(self, item_id: str, group_id: str | None = None):
        """An area can be in two groups, so the item is looked for in its own group first. An item
        may be under a heading inside its group, as in Contains (P3-T4a)."""
        groups = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        groups.sort(key=lambda g: g.data(0, ITEM_ID) != f"group:{group_id}")

        def find(node):
            for j in range(node.childCount()):
                child = node.child(j)
                if child.data(0, ITEM_ID) == item_id:
                    return child
                found = find(child)
                if found is not None:
                    return found
            return None

        for group in groups:
            found = find(group)
            if found is not None:
                return found
        return None

    def _open_groups(self) -> set[str]:
        """The groups open in the tree, which the core fills (P3-T4a), and the items open in them, such as a
        neighbour in Bordering, which lists the ends of the shared border (P3-T24f)."""
        out = set()

        def walk(node, top):
            if not node.isExpanded():
                return
            item_id = str(node.data(0, ITEM_ID))
            if top:
                out.add(item_id.removeprefix("group:"))
            elif not item_id.startswith("heading:"):
                out.add(item_id)
            for k in range(node.childCount()):
                walk(node.child(k), False)

        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i), True)
        return out

    def _fill_tree(self):
        """Bring the tree up to date in place: existing items keep their identity and only
        change their words, so NVDA reads the item F3 moves to without Up then Down."""
        groups = self.session.panel(open=self._open_groups())
        if self.session.crossed_due():   # Passed over opened: the search kept while it was closed (DP234)
            self._background.start()
        self.tree.blockSignals(True)
        try:
            while self.tree.topLevelItemCount() > len(groups):
                self.tree.takeTopLevelItem(self.tree.topLevelItemCount() - 1)
            for gi, group in enumerate(groups):
                if gi < self.tree.topLevelItemCount():
                    g = self.tree.topLevelItem(gi)
                else:
                    g = QTreeWidgetItem()
                    self.tree.addTopLevelItem(g)
                    g.setExpanded(group["id"] == "within")
                g.setText(0, group["label"])
                g.setData(0, ITEM_ID, f"group:{group['id']}")
                # A group not yet filled shows it can be opened, though it has no items yet (P3-T4a).
                g.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator
                                          if not group.get("filled", True)
                                          else QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicatorWhenChildless)
                items = group["items"] or ([{"id": None, "label": group["empty"]}] if group["empty"] else [])
                self._fill_children(g, items)
        finally:
            self.tree.blockSignals(False)

    def _fill_children(self, node, items: list[dict]) -> None:
        """An item's children, in place; a heading's own items under it, as in Contains (P3-T4a)."""
        while node.childCount() > len(items):
            node.takeChild(node.childCount() - 1)
        for ii, item in enumerate(items):
            child = node.child(ii) if ii < node.childCount() else None
            if child is None:
                child = QTreeWidgetItem()
                node.addChild(child)
            if child.text(0) != item["label"]:
                child.setText(0, item["label"])
            child.setData(0, ITEM_ID, item["id"])
            if child.font(0).bold() != bool(item.get("bold")):   # what shape mode shows (P6-T35)
                font = child.font(0)
                font.setBold(bool(item.get("bold")))
                child.setFont(0, font)
            # An item that can be opened before it has items, such as a neighbour in Bordering (P3-T24f).
            child.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator
                                          if item.get("expandable") and not item.get("children")
                                          else QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicatorWhenChildless)
            self._fill_children(child, item.get("children") or [])
            if "open" in item and child.isExpanded() != item["open"]:   # the core opens and closes subgroups (P6-T104)
                child.setExpanded(item["open"])

    def _toggle_tree_item(self, opener: dict) -> None:
        """A double click on an item that only opens: open or close it, as Right and Left do (P6-T83)."""
        item = self._item_by_id(opener["item"], opener["group"]) if opener["item"] else self._group_item(opener["group"])
        at = self.tree.currentItem()
        if not opener["item"] and at is not None and at.parent() is item:
            return   # on the words of an empty group, which have no id
        if item is not None and can_open(item):
            item.setExpanded(not item.isExpanded())

    def _tree_item_expanded(self, item) -> None:
        """A group opened: fill it if it was not. Its items appear under the focused heading. An item opened
        with nothing under it yet, such as a neighbour in Bordering, is filled the same way (P3-T24f)."""
        self._tell_subgroup(item, True)
        if item.childCount() == 0:
            self._fill_tree()

    def _tell_subgroup(self, item, is_open: bool) -> None:
        """A subgroup's heading opened or closed: the core keeps which are open (P6-T104)."""
        group = item.parent()
        if group is not None and group.parent() is None and str(item.data(0, ITEM_ID)).startswith("heading:"):
            self.session.open_subgroup(str(group.data(0, ITEM_ID)).removeprefix("group:"), item.data(0, ITEM_ID), is_open)

    def _tree_item_changed(self, current, _previous):
        item_id = current.data(0, ITEM_ID) if current is not None else None
        if current is not None and current.parent() is None:
            # A heading is known by its place at the top of the tree, not by its id: an island group's own id
            # starts "group:" too, as "group:record:british-isles" (P5-T8e, DP251).
            item_id = None
        # A group heading is in its own group: Go to comes back to it (P2-T17k). An item under a
        # heading inside a group, as in Contains, is in the group at the top (P3-T4a).
        heading = current
        while heading is not None and heading.parent() is not None:
            heading = heading.parent()
        group = str(heading.data(0, ITEM_ID)).removeprefix("group:") if heading is not None else None
        self.dispatch("panel.select", item=item_id, group=group)
