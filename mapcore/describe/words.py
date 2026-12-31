"""Turning the numbers of mapcore.geo.formats into words (ANN-5, LOC-1, LOC-7).

All the words come from templates.yaml (architecture 3.4). This module only
chooses singular or plural and puts the parts together.
"""
from __future__ import annotations

import re

from mapcore.describe import say, templates
from mapcore.geo import formats


def _unit(unit: str, value: str) -> str:
    singular, plural = templates()["units"][unit]
    return singular if value == "1" else plural


def distance_text(metres: float, system: str = "metric") -> str:
    """For example "250 metres", "1 kilometre", "0.4 miles"."""
    d = formats.distance_parts(metres, system)
    return f"{d.value} {_unit(d.unit, d.value)}"


def view_text(zoom_m: float, system: str = "metric") -> str:
    """A view, as said and shown: how much of the world is seen across, "10 kilometres" (P6-T110). It is twice the
    distance kept, which goes from where you are to the edge of the view and is what everything else measures by."""
    across = 2 * zoom_m
    if system == "imperial" and across < formats.METRES_PER_MILE / 2:   # "500 yards", not "0.3 miles"
        yards = str(round(across / formats.METRES_PER_YARD / 10) * 10)
        return f"{yards} {_unit('yd', yards)}"
    return distance_text(across, system)


def name_after_of(name: str) -> str:
    """A name as said after "of": "the United Kingdom", "the Isle of Wight", "the Gambia", but "France"
    (P3-T17). A name takes "the" when it has one of the words in templates.yaml, details, the_words."""
    if name.startswith("The "):
        return "the " + name[4:]
    words = set(name.replace(",", " ").split())
    return f"the {name}" if words & set(templates()["details"]["the_words"]) else name


# A road number, such as M3, A27, A3(M), I-64 or US 31: said with "the" after At, On and Near (P6-T21).
_ROAD_NUMBER = re.compile(r"^[A-Z]{1,3}[- ]?\d{1,4}[A-Z]?(\(M\))?$")


def name_after_at(name: str) -> str:
    """A name as said after At, On and Near (P6-T21, DP315): "the M3", "the River Itchen", "the Isle of Wight", but
    "Spring Road" and "Fletching". A road number takes "the", as does a name that starts with one of the words in
    templates.yaml, place, the_first_words, or takes "the" after "of" (name_after_of)."""
    if _ROAD_NUMBER.match(name) or name.split(" ", 1)[0] in templates()["place"]["the_first_words"]:
        return "the " + name
    return name_after_of(name)


def point_text(key: str) -> str:
    return templates()["points"][key]


def bearing_text(bearing: float, style: str = "points8") -> str:
    """For 47 degrees: "47 degrees", "about 50 degrees", "2 o'clock", "north-east"."""
    b = formats.bearing_parts(bearing, style)
    value = point_text(b.value) if b.kind == "point" else b.value
    return say(f"bearing.{b.kind}", value=value)


def direction_text(bearing: float, style: str = "points8", heading: float | None = None) -> str:
    """The direction to something (NAV-12, ANN-5). With heading None, a compass direction
    in the chosen format: "north-east", "47 degrees". With the heading the user faces, the
    same format measured from it, with "at your" (DP159): "at your north-east" is ahead
    right, "at your 2 o'clock", "at your 47 degrees"."""
    if heading is None:
        return bearing_text(bearing, style)
    b = formats.bearing_parts(formats.relative_bearing(bearing, heading), style)
    value = point_text(b.value) if b.kind == "point" else b.value
    return say(f"relative.{b.kind}", value=value)


def network_direction_text(bearing: float, setting: str, style: str = "points8", arrival: float = 0.0) -> str:
    """A link's direction at a junction in network mode (P5-T2f, DP277), by the setting Network mode directions:
    "absolute", the bearing in the Directions format, "north-east"; "relative", the same format measured from
    arrival, "at your 2 o'clock"; "words", "slightly left". Relative directions are measured from the way you faced
    on arrival, not the way you face now (DP276)."""
    if setting == "absolute":
        return bearing_text(bearing, style)
    if setting == "relative":
        return direction_text(bearing, style, arrival)
    return templates()["network_words"][formats.turn_word(formats.relative_bearing(bearing, arrival))]


def network_side_text(bearing: float, setting: str, style: str = "points8", arrival: float = 0.0) -> str:
    """Where a road leading away from a junction is, as said on arrival (P5-T2g): with Words, "on the right",
    "slightly to the left"; with the other settings as network_direction_text says them."""
    if setting != "words":
        return network_direction_text(bearing, setting, style, arrival)
    return templates()["network_sides"][formats.turn_word(formats.relative_bearing(bearing, arrival))]


def sentence_start(text: str) -> str:
    """Words that begin a sentence, with a capital: "at your 2 o'clock" as "At your 2 o'clock"."""
    return text[:1].upper() + text[1:]


def _angle_text(angle: formats.Angle, dms: bool) -> str:
    key = ("dms_angle" if dms else "decimal_angle") + ("" if angle.hemisphere else "_plain")
    return say(f"coordinates.{key}", degrees=angle.degrees, minutes=angle.minutes, seconds=angle.seconds,
               hemisphere=templates()["hemispheres"].get(angle.hemisphere, ""))


def coordinates_text(lat: float, lon: float, style: str = "decimal", step_m: float | None = None) -> str:
    """For example "51.50740 degrees north, 0.12780 degrees west" (LOC-1). With
    step_m, only the decimal places that step needs: "51.5 degrees north"."""
    c = formats.coordinate_parts(lat, lon, style, step_m)
    dms = style == "dms"
    return say("coordinates.pair", lat=_angle_text(c.lat, dms), lon=_angle_text(c.lon, dms))


def heading_text(heading: float) -> str:
    return point_text(formats.compass_point(heading, 8))


def area_text(km2: float, system: str = "metric") -> str:
    """An area, such as "41,680,000 square kilometres" (Details)."""
    if system == "metric" or system == "nautical":
        value, unit = km2, "km2"
    else:
        value, unit = km2 / (formats.METRES_PER_MILE / 1000) ** 2, "mi2"
    if value >= 1000:  # three significant figures: 41,682,627 is "41,700,000"
        digits = len(str(int(value))) - 3
        number = f"{round(value, -digits):,.0f}"
    else:
        number = formats.spoken_number(value)
    if number == "0":   # an islet is "less than 0.1 square kilometres", not "0 square kilometres" (P4-T17k)
        least = formats.spoken_number(0.1)
        return say("area_under", value=least, unit=_unit(unit, least))
    return f"{number} {_unit(unit, number)}"


def size_ratio_text(ratio: float) -> str:
    """How many times one area's size is another's, in words (P6-T12, DP311): from a tenth to one and a half, the
    nearest of templates.yaml's list, by how many times one is the other; from there to ten and beyond, a whole
    number, "40 times the size of", but "twice"; below a tenth, a fraction in words, "a fiftieth of", rounded to its
    tens and then its hundreds; below a thousandth, "less than a thousandth the size of"."""
    import math

    t = templates()["reference"]
    if ratio >= 1.0:
        best = min(t["ratios"], key=lambda r: abs(math.log(ratio / r[0])))
        whole = round(ratio)
        if whole >= 2 and abs(math.log(ratio / whole)) < abs(math.log(ratio / best[0])):
            return t["twice"] if whole == 2 else t["times"].format(count=f"{_round_count(whole):,}")
        return best[1]
    n = round(1.0 / ratio)
    if n <= 10:
        return min(t["ratios"], key=lambda r: abs(math.log(ratio / r[0])))[1]
    return _fraction(n, t)


def _round_count(n: int) -> int:
    """A whole number of times, rounded as a distance is: to the ten from 20, to two figures from 100."""
    if n < 20:
        return n
    digits = len(str(n)) - 2
    return int(round(n, -digits)) if digits > 0 else int(round(n, -1))


def _fraction(n: int, t: dict) -> str:
    """"a fiftieth of": n to the ten from 20, to the hundred from 100."""
    if n > 20:
        n = int(round(n, -1)) if n < 100 else int(round(n, -2))
    if n > 1000:
        return t["fraction_least"]
    if n < 100 or n == 1000:
        ordinal = t["ordinals"][n]
    else:
        ordinal = t["hundreds"][n // 100] + t["ordinals"][100]
    article = t["article_an"] if n in t["an_before"] else t["article"]
    return t["fraction"].format(article=article, ordinal=ordinal)


def date_text(date: str) -> str:
    """A date as said: "2020", "March 2020" or "1 March 2020", from "2020", "2020-03" or "2020-03-01" (P3-T2b)."""
    parts = date.split("-") if not date.startswith("-") else [date]
    months = templates()["details"]["months"]
    if len(parts) == 3:
        return f"{int(parts[2])} {months[int(parts[1]) - 1]} {parts[0]}"
    if len(parts) == 2:
        return f"{months[int(parts[1]) - 1]} {parts[0]}"
    return date


def height_text(metres: float, system: str = "metric") -> str:
    """A height, such as "4,808 metres" or "15,774 feet", to the nearest whole unit (P3-T2b)."""
    if system == "metric":
        value, unit = metres, "m"
    else:
        value, unit = metres / 0.3048, "ft"
    number = f"{round(value):,}"
    return f"{number} {_unit(unit, number)}"


def fact_value_text(key: str, value, system: str = "metric") -> str:
    """A fact's value in words: a population as a whole number with commas, an area or a height in the units
    chosen, a capital or a list of capitals joined as a list is (P3-T2b)."""
    if key == "population":
        return f"{int(value):,}"
    if key == "area_km2":
        return area_text(float(value), system)
    if key == "elevation_m":
        return height_text(float(value), system)
    if key == "length_km":
        return distance_text(float(value) * 1000, system)
    if isinstance(value, list):
        return say("place.list_separator").join(str(v) for v in value)
    return str(value)
