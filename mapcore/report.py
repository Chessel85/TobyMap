"""The report of a long list (P4-T17ba, DP227, INF-10).

An Information panel list of more than PANEL_FIRST items, a group's own items or those under a heading inside it,
shows its first PANEL_FIRST in the group's order, then a last line, Run report. Enter on it opens the report: every
item of that list, each with its distance and bearing from where you are to its centre, so no outline is read; a
choice of order, nearest, bearing or name; and a filter that keeps the items whose name holds what is typed, with
case and accents ignored (search.normalise).

The report holds its items as arrays, and the shells ask for only the rows in view (MapSession.report_rows), so
the Baltic Sea's 29,972 islands sort and filter in a fraction of a second. Only the standard library and NumPy, so
it runs in Pyodide: indexes are np.intp.

Names are read only when needed (P4-T17ba1, choice 1 of docs/plan/p4-t17ba-timing-report.md): reading the Baltic's
30,285 names takes 0.8 seconds, as its islands are spread across every feature group of the pack. The report opens
with its distances and bearings only, to each feature's centre in the feature table (P4-T17ad); the rows in view read their own names; the rest
are read in the background (MapSession.report_names_job). Name order and the filter need every name: asked for
before they are read, they wait (`pending`) and are made when the names come (give_all_names).
"""
from __future__ import annotations

import numpy as np

from mapcore import panel as panel_table
from mapcore.geo import geodesy
from mapcore.search import normalise

# A plain-ASCII name made plain as search.normalise makes it, quicker (P4-T17ba5): no accents to take off, so
# lower case, the apostrophe and backquote left out, any other mark a space. Kept here, as mapcore.search is in the
# build's fingerprints.
_ASCII_PLAIN = str.maketrans({chr(c): (None if chr(c) in "'`" else " ")
                              for c in range(128) if not chr(c).isalnum()})


def plain(name: str) -> str:
    """search.normalise(name), the same words, a few times quicker for a name in plain ASCII."""
    if name.isascii():
        return " ".join(name.lower().translate(_ASCII_PLAIN).split())
    return normalise(name)


PANEL_FIRST = 25   # items a list in the Information panel shows before its Run report line (DP227)
SORTS = ("distance", "bearing", "name")   # the report's orders: nearest first, clockwise, by name
SIZE = "size"   # the order a list was given in, largest first: shape mode's parts and groups (P6-T35)


class Report:
    """Every item of one list: ids and centres, with names as they are read, and the order and filter chosen. `ahead`
    is the way you face, so bearings are clockwise from it, as in the panel; 0 where no facing is set (north)."""

    def __init__(self, ids: list[str], lats, lons, lat: float, lon: float, ahead: float = 0.0,
                 names: list[str] | None = None, extras: list[str] | None = None):
        self.ids = list(ids)
        # Words said after each name in place of its distance and direction, as a part's share of its area, with
        # the order it was given in, largest first, as the first order (P6-T35).
        self.extras = list(extras) if extras is not None else None
        self.sorts = ((SIZE,) + SORTS) if extras is not None else SORTS
        self.lats = np.asarray(lats, dtype=np.float64)
        self.lons = np.asarray(lons, dtype=np.float64)
        if len(self.ids):
            self.distances, bearings = geodesy.inverse_many(lat, lon, self.lats, self.lons)
        else:
            self.distances, bearings = np.zeros(0), np.zeros(0)
        self.distances = np.asarray(self.distances, dtype=np.float64)
        self.bearings = np.asarray(bearings, dtype=np.float64)   # clockwise from north, for the words
        self.clockwise = (self.bearings - ahead) % 360.0         # clockwise from ahead, for the order
        # Each name, or None until it is read; names_read once every one is.
        self.names: list[str | None] = [None] * len(self.ids) if names is None else [str(n) for n in names]
        self.names_read = names is not None
        self.pending: dict | None = None   # an order or filter asked for before the names were read
        self._keys: list[str] | None = None
        self._orders: dict[str, np.ndarray] = {}
        self.sort = self.sorts[0]
        self.text = ""
        self.order = self._order(self.sort)

    @property
    def count(self) -> int:
        return len(self.ids)

    @property
    def shown(self) -> int:
        return len(self.order)

    @property
    def waiting(self) -> bool:
        """An order or filter waits for the names."""
        return self.pending is not None

    def unnamed(self, places) -> list[int]:
        """Of these places in ids, those whose names are not read yet."""
        return [k for k in places if self.names[k] is None]

    def give_names(self, places, names) -> None:
        """Names read for some of the items, such as the rows in view: (place in ids, name)."""
        for k, name in zip(places, names):
            self.names[k] = str(name)

    def give_all_names(self, names) -> bool:
        """Every name, read in the background, in the order of ids. A name read already for a row in view is kept.
        Any order or filter that waited is made now; True when one did."""
        for k, name in enumerate(names):
            if self.names[k] is None:
                self.names[k] = str(name)
        self.names_read = True
        waited, self.pending = self.pending, None
        if waited is not None:
            self.choose(**waited)
        return waited is not None

    def keys(self) -> list[str]:
        """Each name made plain, as search compares names: no accents, lower case (made once, when first needed,
        once every name is read)."""
        if self._keys is None:
            self._keys = [plain(n or "") for n in self.names]
        return self._keys

    def _order(self, how: str) -> np.ndarray:
        got = self._orders.get(how)
        if got is None:
            if how == "name":
                keys = self.keys()
                got = np.array(sorted(range(self.count), key=lambda k: (keys[k], self.names[k], self.ids[k])),
                               dtype=np.intp)
            elif how == SIZE:
                got = np.arange(self.count, dtype=np.intp)
            elif how == "bearing":   # clockwise from ahead, the nearer first at the same bearing
                got = np.lexsort((self.distances, self.clockwise)).astype(np.intp)
            else:
                got = np.argsort(self.distances, kind="stable").astype(np.intp)
            self._orders[how] = got
        return got

    def choose(self, sort: str | None = None, text: str | None = None) -> bool:
        """The order and the filter: the items whose plain name holds the plain text typed, in that order. Name
        order or a filter before every name is read waits (pending), and the list stays as it is: False then."""
        sort = sort if sort in self.sorts else None
        # What waits already is kept: name order chosen, then a filter typed, both wait.
        was = self.pending or {"sort": self.sort, "text": self.text}
        new_sort = was["sort"] if sort is None else sort
        new_text = was["text"] if text is None else text
        if not self.names_read and (new_sort == "name" or normalise(new_text)):
            self.pending = {"sort": new_sort, "text": new_text}
            return False
        self.pending = None
        self.sort, self.text = new_sort, new_text
        order = self._order(self.sort)
        wanted = normalise(self.text)
        if wanted:
            keys = self.keys()
            order = np.array([k for k in order.tolist() if wanted in keys[k]], dtype=np.intp)
        self.order = order
        return True

    def shown_at(self, row: int) -> int | None:
        """The item at this row of the list as it is shown, as its place in ids; None beyond the list."""
        return int(self.order[row]) if 0 <= row < len(self.order) else None


REPORT_PREFIX = "heading:report:"   # a Run report line's id: a heading, so Space, sorting and the map pass it by


def is_report_line(item_id: str | None) -> bool:
    """A Run report line of the Information panel, not a feature."""
    return bool(item_id) and str(item_id).startswith(REPORT_PREFIX)


ROWS_AT_A_TIME = 25   # the shells ask for the rows in view in runs of this many


class ReportDialog:
    """The report dialog's side in the core (P4-T17ba1, DP227, INF-10, ACC-7), for MapSession, as BookmarkDialogs
    is for the bookmark dialogs. The panel's fillers make a Run report line for a list of more than PANEL_FIRST
    items (line, capped); Enter on it opens the report (open). The shells then ask for the rows in view
    (MapSession.report_rows), and run report.sort, report.filter, report.go and report.close. Each response that
    changes the list has `report` (state). The names are read in the background: a response with report_names set
    asks the shell to run MapSession.report_names_job, report_names_read off its own thread, then
    report_names_finish (the web: report_names_now when the worker is idle)."""

    def __init__(self, session, response):
        self.s = session
        self.Response = response
        self.lists: dict[str, tuple] = {}   # line id: (group, title template, its values, every id)
        # line id: (lats, lons, names) of a list that is not of features, a bookmark list's (P4-T17ba5, DP236)
        self.points: dict[str, tuple] = {}
        self.report: Report | None = None
        self.group: str | None = None
        self.title = ""
        self._gen = 0
        self._job: dict | None = None

    # The panel's line. -----------------------------------------------------------------------------------------

    def line(self, gid: str, key: str, ids, title: str, level: int = 2, points=None, count: int | None = None,
             **values) -> dict:
        """The Run report line for a list: "Run report, 30,285 items". `title` is the report's title template,
        filled with `values` and the count when it opens. `points`, (lats, lons, names) in the order of ids, is
        for a list that is not of features, such as a bookmark list (P4-T17ba5): its report is made from them,
        with no store read. `ids` may be a function giving them, with `count`, how many: they are then found only
        when the report opens (DP338)."""
        from mapcore.describe import say
        line_id = f"{REPORT_PREFIX}{gid}:{key}"
        if callable(ids):
            self.points.pop(line_id, None)
        elif points is None:
            ids = list(dict.fromkeys(ids))
            self.points.pop(line_id, None)
        else:
            self.points[line_id] = points
        self.lists[line_id] = (gid, title, values, ids)
        n = len(ids) if count is None else count
        label = say("report.line_one") if n == 1 else say("report.line", count=f"{n:,}")
        return {"id": line_id, "label": label, "level": level, "name": label, "report": True}

    def capped(self, gid: str, key: str, items: list[dict], ids, title: str, level: int = 2, beyond: bool = False,
               more: tuple | None = None, **values) -> list[dict]:
        """A list's items for the panel: all of them, or, when `ids` holds more than PANEL_FIRST, the PANEL_FIRST
        nearest of the items, in their own order, then the Run report line holding every id. With `beyond`, the
        items are only some of `ids`, such as those in the map window (P4-T17bd), so the line comes whenever `ids`
        holds one that is not an item. A subgroup sorted by size shows its PANEL_FIRST largest instead (DP338).
        `more`, (how many, a function giving their ids), is for a list with more than `ids` (DP338): the line then
        says that many, and the function is asked only when the report opens."""
        ids = list(dict.fromkeys(ids))
        more = more if more is not None and more[0] > len(ids) else None
        if more is None and len(ids) <= PANEL_FIRST and not (beyond and set(ids) - {i["id"] for i in items}):
            return items
        how = self.s.subgroup_sort(gid, f"heading:{key}" if gid == "contains" else f"heading:{gid}:{key}")
        first = (self.s.largest_items(gid, items, how, PANEL_FIRST) if how in panel_table.SIZES else
                 sorted(items, key=lambda i: (i["distance_m"], i["id"]))[:PANEL_FIRST])
        kept = {id(i) for i in first}
        line = (self.line(gid, key, ids, title, level, **values) if more is None else
                self.line(gid, key, lambda: list(dict.fromkeys(ids + more[1]())), title, level, count=more[0], **values))
        return [i for i in items if id(i) in kept] + [line]

    # The dialog. -----------------------------------------------------------------------------------------------

    def open(self, item: str | None = None, **_a):
        """Enter on a Run report line: the report dialog, with every item of the list, nearest first, each measured
        to its centre (its box's, until P4-T17ad stores one), so no outline and no feature record is read."""
        from mapcore.describe import describer, say
        held = self.lists.get(item or "")
        if held is None:
            return self.Response()
        gid, title, values, ids = held
        if callable(ids):
            ids = ids()
        w = self.s.world
        points = self.points.get(item or "")
        if points is not None:   # a bookmark list: its own points and names, so nothing waits (P4-T17ba5)
            lats, lons, names = points[:3]
            extras = points[3] if len(points) > 3 else None
            self.report = Report(ids, lats, lons, w.lat, w.lon, ahead=describer.facing(w) or 0.0, names=names,
                                 extras=extras)
            kept = []
        else:
            # To each feature's centre, the one Within and Enter use, from the feature table (P4-T17ad).
            lats, lons, found = self.s.store.centres_of(ids)
            kept = [ids[k] for k in np.flatnonzero(found).tolist()]
            lats, lons = lats[found], lons[found]
            self.report = Report(kept, lats, lons, w.lat, w.lon, ahead=describer.facing(w) or 0.0)
        self.group = gid
        self.title = say(title, count=f"{self.report.count:,}", **values)
        self._gen += 1
        self._job = {"gen": self._gen, "ids": kept} if kept else None
        words = {k: say(f"report.{k}") for k in ("sort_label", "filter_label", "list_label", "go", "centre")}
        words["close"] = say("ui.close")
        r = self.Response(dialog={
            # "text": the help again, for a shell that shows a dialog it does not know as plain text.
            "kind": "report", "title": self.title, "help": say("report.help"), "text": say("report.help"),
            "words": words,
            "sorts": [{"id": how, "label": say(f"report.sort_{how}")} for how in self.report.sorts],
            "sort": self.report.sort, "filter": "", "count": self.report.count,
            "state": self.state(), "rows": ROWS_AT_A_TIME,
            "sort_command": "report.sort", "filter_command": "report.filter", "go": "report.go",
            "close": "report.close"})
        r.report = self.state()
        r.report_names = self._job is not None
        return r

    def state(self) -> dict:
        """What the shell shows of the list after a change: how many rows, the words for the count shown, the order
        and filter in force, and whether one waits for the names. `rev` changes whenever the rows do."""
        from mapcore.describe import say
        rep = self.report
        if rep is None:
            return {"open": False}
        shown = say("report.shown", shown=f"{rep.shown:,}", count=f"{rep.count:,}")
        return {"open": True, "shown": rep.shown, "count": rep.count, "shown_text": shown, "sort": rep.sort,
                "filter": rep.text, "waiting": rep.waiting, "names_read": rep.names_read,
                "rev": [self._gen, rep.sort, rep.text, rep.names_read]}

    def rows(self, start: int, count: int) -> list[dict]:
        """The rows in view, from `start`: {"row", "id", "label"}, such as "Gotland, 120 kilometres north-east".
        Those whose names are not read yet are read now, about 25 at a time, which is quick."""
        from mapcore.describe import describer, say, words
        rep = self.report
        if rep is None:
            return []
        start = max(0, int(start))
        places = [k for k in (rep.shown_at(r) for r in range(start, start + max(0, int(count)))) if k is not None]
        missing = rep.unnamed(places)
        if missing:
            rep.give_names(missing, self._named(self.s.store.names_of([rep.ids[k] for k in missing])))
        units = self.s.settings["units"]
        style = self.s.settings["bearing"]
        heading = describer.words_facing(self.s.world, self.s.settings)
        out = []
        for row, k in enumerate(places, start=start):
            if rep.extras is not None:   # "Skye, 2 percent" (P6-T35)
                out.append({"row": row, "id": rep.ids[k], "label": say("report.item_extra", name=rep.names[k],
                                                                         extra=rep.extras[k])})
                continue
            label = say("report.item", name=rep.names[k],
                        distance=words.distance_text(float(rep.distances[k]), units),
                        direction=words.direction_text(float(rep.bearings[k]), style, heading))
            out.append({"row": row, "id": rep.ids[k], "label": label})
        return out

    def position(self, row: int) -> str:
        """Where the chosen row is in the list shown, such as "1 of 30,285" (row from 0), or "" with no row."""
        from mapcore.describe import say
        rep = self.report
        if rep is None or not 0 <= int(row) < rep.shown:
            return ""
        return say("report.position", row=f"{int(row) + 1:,}", count=f"{rep.shown:,}")

    @staticmethod
    def _named(names) -> list[str]:
        from mapcore.describe import say
        return [n if n else say("report.unnamed") for n in names]

    def choose(self, sort: str | None = None, text: str | None = None, **_a):
        """report.sort and report.filter: the order, or the filter's text. Before the names are read, name order and
        the filter wait for them, and say so; the list stays as it was until then."""
        from mapcore.describe import say
        rep = self.report
        if rep is None:
            return self.Response()
        r = self.Response()
        if not rep.choose(sort=sort, text=text):
            r.speak(say("report.waiting"))
        r.report = self.state()
        return r

    def go(self, row=None, **_a):
        """Go to: the chosen row's feature, as Enter on an item of the panel goes (P2-T17k): a jump, so Alt+comma
        comes back, and it becomes the current feature. The report closes and the focus goes to the group's heading
        in the panel, as after Enter there (P4-T14e)."""
        rep = self.report
        k = rep.shown_at(int(row)) if rep is not None and row is not None else None
        if k is not None and self.group == "shape_choice":   # a part or group of shape mode, shown alone (P6-T35)
            group = self.group
            self.close()
            r = self.s._shape_panel_go(rep.ids[k])
            r.focus = {"region": "panel", "group": group, "heading": True}
            r.report = {"open": False}
            return r
        if k is not None and self.group == "bookmarks":   # a bookmark: its point, as Enter in the panel (P4-T17ba5)
            from mapcore.bookmarks import Spot
            mark = self.s._bookmark_of_id(rep.ids[k])
            if mark is None:
                return self.Response()
            group = self.group
            self.close()
            r = self.s._go_to_bookmark(Spot(rep.ids[k], mark.name, mark.lat, mark.lon))
            r.focus = {"region": "panel", "group": group, "heading": True}
            r.report = {"open": False}
            return r
        area = self.s.store.feature(rep.ids[k]) if k is not None else None
        if area is None:
            return self.Response()
        group = self.group
        self.close()
        r = self.s._go_to_item(area, *self.s._spot_of(area))
        r.focus = {"region": "panel", "group": group, "heading": True}
        r.report = {"open": False}
        return r

    def close(self, **_a):
        """Close (ACC-7): the report is let go, and a names read still running is thrown away."""
        self.report = None
        self.group = None
        self._gen += 1
        self._job = None
        return self.Response(report={"open": False})

    # The names, in the background. ---------------------------------------------------------------------------

    def names_job(self) -> dict | None:
        """The names read waiting to be done, taken, or None. Call on the shell's own thread."""
        job, self._job = self._job, None
        return job

    def names_read(self, job: dict, cancelled=None) -> list | None:
        """Read the job's names. Safe on another thread: it only reads the store. None when the report has closed
        or another has opened since, or `cancelled` says to stop."""
        from mapcore.store.store import Cancelled

        def stale() -> bool:
            return job["gen"] != self._gen or (cancelled is not None and cancelled())

        try:
            names = self.s.store.names_of(job["ids"], cancelled=stale)
        except Cancelled:
            return None
        return None if stale() else names

    def names_finish(self, job: dict, names: list | None):
        """The names are read: name order and the filter can be made now. An order or filter that waited is made,
        and how many are shown is said. Call on the shell's thread."""
        from mapcore.describe import say
        rep = self.report
        if names is None or rep is None or job["gen"] != self._gen:
            return self.Response()
        r = self.Response()
        if rep.give_all_names(self._named(names)):
            r.speak(say("report.ready", shown=f"{rep.shown:,}", count=f"{rep.count:,}"))
        r.report = self.state()
        return r

    def names_now(self):
        """The whole read at once, for the web worker when it is idle, and for tests."""
        job = self.names_job()
        if job is None:
            return self.Response()
        return self.names_finish(job, self.names_read(job))
