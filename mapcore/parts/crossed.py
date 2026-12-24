"""Crossed and passed: the search along a move's path, in the background (ANN-2; architecture 7.5).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

from mapcore.describe import describer
from mapcore.geo import geodesy
from mapcore.parts.base import Response

CROSSED_STEP_S = 0.02   # the web's search along a path runs this long, then looks for a key (P4-T17bf), as a drawing does


class CrossedSearch:
    """Part of MapSession, which takes these methods in (P6-T64)."""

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
