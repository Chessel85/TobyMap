"""Map views and the view manager (VIS-1, LOC-2).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import copy

from mapcore import views as views_mod
from mapcore.describe import say
from mapcore.layers.catalogue import GROUP
from mapcore.parts.base import ASSERTIVE, Response


class ViewCommands:
    """Part of MapSession, which takes these methods in (P6-T64)."""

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
        now = {layer.id: {f: getattr(layer, f) for f in fields if getattr(layer, f) is not None}
               | {"on": layer.ticked} for layer in self.layers.layers()}
        # A group switched off is kept as such, with its layers' own switches (P6-T84).
        return now | {GROUP + group: {"on": False} for group in self.layers.groups_off()}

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
