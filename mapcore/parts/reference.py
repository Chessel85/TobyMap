"""Reference areas: the areas Details compares sizes with (INF-1, PLT-5, ACC-7).

Part of the map session (P6-T64): MapSession in mapcore/session.py takes the class in as a mixin.
"""
from __future__ import annotations

import math

from mapcore.describe import describer, say, words
from mapcore.describe.describer import HERE_M
from mapcore.geo import geodesy
from mapcore.parts.base import ASSERTIVE, Response


class ReferenceAreas:
    """Part of MapSession, which takes these methods in (P6-T64)."""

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
