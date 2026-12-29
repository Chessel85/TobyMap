"""Names for each country's tiers, from Wikidata (DP181, P3-T17, P3-T2a).

Every region is "region" and every county "county" unless the tiers record names them. The PO
chose (DP181, option 1) to take the names from Wikidata's kind of each area ("instance of"), and to
store them in the tiers record, so they are worked out once and then read from there.

`mapdata tier-names <pack>` reads the features the pack's wikidata stage kept, with each area's
kinds, and for each country and layer:

* each area's kinds are cut to the words before " of " or " in ", and a leading "U.S." is dropped,
  so "state of the United States", "U.S. state" and "state of Brazil" are all "state";
* a plural is made singular, words for one thing are said one way ("federated state" is "state"), and any kind that
  is no level of government, such as "administrative territorial entity" or "border city", is left out (P6-T79);
* the word most of the country's areas in the layer share names the layer for that country, if at
  least half have it: Kansas is a "state of the United States";
* an area without that word, but with another, keeps its own, so Yukon is a "territory of Canada"
  among Canada's provinces, and a city among a country's regions is a "city" (P6-T79).

It writes them under "names" in mapdata/config/tiers.yaml, by country, keeping every country already
there; with --again it makes them all again. A name put right by hand goes under "corrected_names", which wins and
which this never writes. Countries with their own tiers in the record, such as the United Kingdom, are left to it.
The report lists every name given.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

LAYERS = ("regions", "counties")
# Kinds that say nothing about which tier an area is.
VAGUE = re.compile(r"administrative|subdivision|entity|disputed|historic|former|ISO 3166|territorial unit|"
                   r"capital|^island|exclave|enclave|human settlement|populated place|^list|^lake|"
                   r"wikimedia|electoral|ecoregion|ceremonial|lieutenancy|preserved|cultural|industrial|geographic|"
                   r"metropolitan (region|area)|puppet|customs|sovereign state|residential|depopulated|abandoned|occupied|indian|reserve|"
                   r"summer village|(garrison|county|municipality|township) seat|seat village|resort|fire district|"
                   r"business district|improvement district|registration district", re.I)
# The words for a level of government (P6-T79): a kind is a tier's name only when its last word is one of these, so
# Wikidata's other kinds, such as "border city", "archaeological site" and "reef island", never are.
LEVELS = frozenset("""
    state province region county department district subdistrict sub-district municipality commune parish canton
    half-canton governorate prefecture subprefecture sub-prefecture oblast krai okrug raion voivodeship powiat emirate
    atoll division township borough ward regency tehsil subtehsil taluka taluk mandal upazila gewog delegation circle
    block eldership amphoe guyok banner zone sector cercle arrondissement sub-county subregion sub-region concelho
    comune partido bezirk inkhundla ressort mukim sheading akimat degmooyin mkhare comarca corregimiento kozhuun
    village hamlet territory community republic quarter constituency shire council akimat suco kecamatan
    commonwealth collectivity demarcation consortium corporation""".split())
# Names whose last word is not a level alone.
EXACT = frozenset(("local government area", "unitary authority area", "unparished area", "council area",
                   "county council area", "principal area", "planning area", "unincorporated area", "unorganized area",
                   "sovereign base area", "regional unit", "census division", "independent city", "county-level city",
                   "autonomous city", "federal city", "component city", "highly urbanized city",
                   "independent component city", "metropolitan city", "provincial city", "statutory city", "state city",
                   "self-governing city", "county-administered city", "city with powiat rights",
                   "consolidated city-county", "overseas department and region", "special administrative region",
                   "autonomous region with special statute", "urban-type settlement", "municipal part"))
# A city that is a region of its own, such as Bangkok.
CITY = re.compile(r"^(big |largest |mega)?city$|^cit(y|ies) (or town )?(of|in) ", re.I)
# One word for one thing.
SAME = {"federated state": "state", "federal state": "state", "federative unit": "state", "charter county": "county",
        "home rule county": "county", "registration county": "county", "non-metropolitan county": "county",
        "insular area": "territory", "dependent territory": "territory", "external territory": "territory",
        "dependency": "territory", "unincorporated territory": "territory", "mainland territory": "territory",
        "taluk": "taluka", "sub-district": "subdistrict", "community and rural development block":
        "community development block", "rural development block": "community development block", "mkhare": "region",
        "federal member state": "state", "decentralized administration": "decentralised administration"}
PLURALS = {"municipalities": "municipality", "counties": "county", "territories": "territory", "cities": "city",
           "communities": "community", "parishes": "parish"}
MARKER = "# Names of each country's tiers"


def word_of(kind: str) -> str | None:
    """A kind as a tier's name, in the singular: "state of the United States" and "U.S. state" are "state",
    "provinces of Vietnam" is "province". None for a kind that is no level of government (P6-T79)."""
    text = re.sub(r"^U\.S\.\s+", "", kind.strip())
    text, *of = re.split(r"\s+(?:of|in)\s+", text, maxsplit=1)
    text = text.strip()
    if not text:
        return None
    text = text.lower()
    if text in ("city", "town") and of:   # "city of Japan" is a level there; "city" alone is any city
        return text
    first, _, last = text.rpartition(" ")
    if last in PLURALS:
        last = PLURALS[last]
    elif last.endswith("s") and last[:-1] in LEVELS:
        last = last[:-1]
    text = f"{first} {last}".strip()
    text = SAME.get(text, text)
    if text in EXACT or text in SAME.values():
        return text
    if VAGUE.search(kind) or last not in LEVELS or " and " in text:
        return None
    return text


def country_of(r: dict, by_id: dict) -> str | None:
    for _ in range(4):
        if r is None or r["layer"] == "countries":
            break
        r = by_id.get(r.get("parent"))
    return r["id"] if r is not None and r["layer"] == "countries" else None


def work_out(records: list[dict], skip: set[str] = frozenset()) -> dict[str, dict]:
    """{country id: {"name": its name, layer: word, "areas": {area id: word}}} for the countries with names."""
    by_id = {r["id"]: r for r in records}
    groups: dict[tuple[str, str], list[dict]] = {}
    for r in records:
        if r["layer"] in LAYERS and r.get("type") not in ("region used as county", "land in no county"):
            c = country_of(r, by_id)
            if c and c not in skip:
                groups.setdefault((c, r["layer"]), []).append(r)
    out: dict[str, dict] = {}
    for (country, layer), areas in sorted(groups.items()):
        words_each = [sorted({w for w in (word_of(k) for k in r.get("kinds") or []) if w}) for r in areas]
        counts = Counter(w for ws in words_each for w in ws)
        if not counts:
            continue
        top, n = min(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        entry = out.setdefault(country, {"name": by_id[country]["name"]})
        if n * 2 >= len(areas):
            entry[layer] = top
        else:
            top = None
        for r, ws in zip(areas, words_each):
            if ws and top not in ws:
                own = min(ws, key=lambda w: (-counts[w], w))
                # A second-level kind that no other area of the country shares is taken as noise. A country has few
                # regions, so one alone counts: the District of Columbia is a federal district (P6-T79).
                if counts[own] >= 2 or layer == "regions":
                    entry.setdefault("areas", {})[r["id"]] = own
            elif top and layer == "regions" and top not in r["name"].lower() and any(
                    CITY.search(k) for k in r.get("kinds") or []):
                entry.setdefault("areas", {})[r["id"]] = "city"   # Bangkok among Thailand's provinces
        if len(entry) == 1:
            del out[country]
    # An area does not take, as its own, the name its country uses for another layer: Spain's single-province
    # communities link their province to the community in Wikidata, so Madrid's county would be "autonomous
    # community of Community of Madrid".
    for entry in out.values():
        others = {entry.get(layer) for layer in LAYERS}
        if entry.get("areas"):
            entry["areas"] = {a: w for a, w in entry["areas"].items() if w not in others}
            if not entry["areas"]:
                del entry["areas"]
    return {c: e for c, e in out.items() if len(e) > 1}


def by_name(areas: dict[str, str]) -> dict[str, list[str]]:
    """{area id: name} as {name: [area ids]}."""
    out: dict[str, list[str]] = {}
    for a, w in areas.items():
        out.setdefault(w, []).append(a)
    return out


def from_record(entry: dict) -> dict:
    """A country's names as the record holds them, with areas as {name: [ids]}, made {area id: name}."""
    out = {k: v for k, v in (entry or {}).items() if k != "areas"}
    areas = (entry or {}).get("areas") or {}
    out["areas"] = {str(a): str(w) for w, ids in areas.items() for a in (ids or [])} if areas else {}
    if not out["areas"]:
        del out["areas"]
    return out


def names_block(names: dict[str, dict]) -> str:
    """The names section of the tiers record, as YAML text, a country to a line or two."""
    lines = [MARKER + ", from Wikidata's kind of each area (DP181), written by mapdata tier-names.",
             "# Each country has the name of its regions' tier and of its counties' tier, and any area named on its",
             "# own. mapdata tier-names <pack> --again writes this section anew, so put a name right under",
             "# corrected_names above, not here. A level with no name is a first-level or second-level division. A name is said in",
             "# Details in place of the tier's word: Kansas, \"state of the United States\".",
             "names:"]
    if not names:
        lines[-1] = "names: {}"
    for cid in sorted(names, key=lambda c: (names[c].get("name", ""), c)):
        e = names[cid]
        lines.append(f"  {cid}:   # {e.get('name', '')}")
        for layer in LAYERS:
            if e.get(layer):
                lines.append(f"    {layer}: {json.dumps(e[layer], ensure_ascii=False)}")
        if e.get("areas"):   # grouped by name, a name to a line: the areas that have it
            lines.append("    areas:")
            for word, ids in sorted(by_name(e["areas"]).items()):
                lines.append(f"      {json.dumps(word, ensure_ascii=False)}: [{', '.join(sorted(ids))}]")
    return "\n".join(lines) + "\n"


def write_names(path: Path, found: dict[str, dict], again: bool = False) -> tuple[dict, list[str]]:
    """Merge the names found into the tiers record, keeping every country already named, or with again none of them.
    Returns the names and the countries added."""
    import yaml

    text = path.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    have = {str(k): from_record(v) for k, v in (data.get("names") or {}).items()} if not again else {}
    added = [c for c in sorted(found) if c not in have]
    for c in added:
        have[c] = found[c]
    for c, e in have.items():   # the country's name, for the comment, if it was lost
        e.setdefault("name", found.get(c, {}).get("name", ""))
    head = text.split(MARKER)[0].rstrip("\n")
    if "\nnames:" in head:   # a names section written by hand, without the marker
        head = head.split("\nnames:")[0].rstrip("\n")
    path.write_text(head + "\n\n" + names_block(have), encoding="utf-8", newline="\n")
    return have, added


def run(pack: str, folders, tiers_path: Path, say=print, again: bool = False) -> int:
    from mapdata.stages.write import load_tiers

    found = sorted((p.parent for p in (folders.working / pack).glob("*-wikidata-*/finished.json")),
                   key=lambda p: p.stat().st_mtime)
    if not found:
        say(f"The pack {pack} has no finished wikidata stage in the working folder. Build it first.")
        return 1
    folder = found[-1]
    records = json.loads((folder / "features.json").read_text(encoding="utf-8"))["records"]
    tiers = load_tiers(tiers_path)
    names = work_out(records, skip=set(tiers["countries"]))
    have, added = write_names(tiers_path, names, again)
    say(f"Read the kinds of each area from {folder}.")
    for c in added:
        e = have[c]
        parts = [f"{layer} are called {e[layer]}" for layer in LAYERS if e.get(layer)]
        if e.get("areas"):
            parts.append(f"{len(e['areas'])} areas have their own: " + ", ".join(
                sorted(set(e["areas"].values()))))
        say(f"{e['name']}: {'; '.join(parts)}.")
    say(f"Names written for {len(added)} countries into {tiers_path.name}; {len(have) - len(added)} were there "
        "already and are kept as they are.")
    return 0
