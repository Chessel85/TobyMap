"""The report of a long list (P4-T17ba, DP227, INF-10).

An Information panel list of more than PANEL_FIRST items, a group's own items or those under a heading inside it,
shows its first PANEL_FIRST in the group's order, then a last line, Run report. Enter on it opens the report: every
item of that list, each with its distance and bearing from where you are to its centre, so no outline is read; a
choice of order, nearest, bearing or name; and a filter that keeps the items whose name holds what is typed, with
case and accents ignored (search.normalise).

The report holds its items as arrays, and the shells ask for only the rows in view (MapSession's report.rows), so
the Baltic Sea's 29,972 islands sort and filter in a fraction of a second. Only the standard library and NumPy, so
it runs in Pyodide: indexes are np.intp.
"""
from __future__ import annotations

import numpy as np

from mapcore.geo import geodesy
from mapcore.search import normalise

PANEL_FIRST = 25   # items a list in the Information panel shows before its Run report line (DP227)
SORTS = ("distance", "bearing", "name")   # the report's orders: nearest first, clockwise, by name


def box_centres(boxes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The centre of each box (west, south, east, north), as (lats, lons): the middle of its latitudes, and of its
    longitudes, across the 180 degree line for a box whose west is greater than its east (AD-17)."""
    boxes = np.asarray(boxes, dtype=np.float64).reshape(-1, 4)
    west, south, east, north = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    lons = np.where(west <= east, (west + east) / 2.0, (west + east + 360.0) / 2.0)
    lons = (lons + 180.0) % 360.0 - 180.0
    return (south + north) / 2.0, lons


class Report:
    """Every item of one list: ids, names and centres, with the order and filter chosen. `ahead` is the way you
    face, so bearings are clockwise from it, as in the panel; 0 where no facing is set (north)."""

    def __init__(self, ids: list[str], names: list[str], lats, lons, lat: float, lon: float, ahead: float = 0.0):
        self.ids = list(ids)
        self.names = [str(n) for n in names]
        self.lats = np.asarray(lats, dtype=np.float64)
        self.lons = np.asarray(lons, dtype=np.float64)
        if len(self.ids):
            self.distances, bearings = geodesy.inverse_many(lat, lon, self.lats, self.lons)
        else:
            self.distances, bearings = np.zeros(0), np.zeros(0)
        self.bearings = np.asarray(bearings, dtype=np.float64)   # clockwise from north, for the words
        self.clockwise = (self.bearings - ahead) % 360.0         # clockwise from ahead, for the order
        self._keys: list[str] | None = None
        self._orders: dict[str, np.ndarray] = {}
        self.sort = "distance"
        self.text = ""
        self.order = self._order("distance")

    @property
    def count(self) -> int:
        return len(self.ids)

    @property
    def shown(self) -> int:
        return len(self.order)

    def keys(self) -> list[str]:
        """Each name made plain, as search compares names: no accents, lower case (made once, when first needed)."""
        if self._keys is None:
            self._keys = [normalise(n) for n in self.names]
        return self._keys

    def _order(self, how: str) -> np.ndarray:
        got = self._orders.get(how)
        if got is None:
            if how == "name":
                keys = self.keys()
                got = np.array(sorted(range(self.count), key=lambda k: (keys[k], self.names[k], self.ids[k])),
                               dtype=np.intp)
            elif how == "bearing":   # clockwise from ahead, the nearer first at the same bearing
                got = np.lexsort((self.distances, self.clockwise)).astype(np.intp)
            else:
                got = np.argsort(self.distances, kind="stable").astype(np.intp)
            self._orders[how] = got
        return got

    def choose(self, sort: str | None = None, text: str | None = None) -> None:
        """The order and the filter: the items whose plain name holds the plain text typed, in that order."""
        if sort in SORTS:
            self.sort = sort
        if text is not None:
            self.text = text
        order = self._order(self.sort)
        wanted = normalise(self.text)
        if wanted:
            keys = self.keys()
            order = np.array([k for k in order.tolist() if wanted in keys[k]], dtype=np.intp)
        self.order = order

    def shown_at(self, row: int) -> int | None:
        """The item at this row of the list as it is shown, as its place in ids; None beyond the list."""
        return int(self.order[row]) if 0 <= row < len(self.order) else None
