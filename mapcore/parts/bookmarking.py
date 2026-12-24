"""Bookmarks: the dialog, the Bookmarks group, the current bookmark, and cut, copy, paste and delete (USR-1, USR-3).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import copy

import numpy as np

from mapcore import bookmarks as bookmarks_mod, network_mode, panel as panel_table
from mapcore.commands import registry
from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response
from mapcore.report import PANEL_FIRST


class BookmarkCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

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

    def bookmarks_changed(self, response: Response) -> Response:
        """Hands the shell the bookmarks file's new text, after any change to the bookmarks (P4-T8a).
        Kept apart from save(): the bookmarks are not settings, and Reset all settings leaves them (DP209)."""
        response.bookmarks = self.bookmarks.to_text()
        self._bookmarks_rev += 1
        response.panel_stale = True
        response.redraw = True   # the bookmarks are on the map (P4-T8f)
        return response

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
