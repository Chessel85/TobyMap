"""Follow a river downstream in network mode, from near its source to its mouth, and check what is said (P5-T4c, NAV-5).

The acceptance script for "down a river to the sea". It starts a session on the
packs given, stands on the river near its source with the river as the current
feature, presses N to go into network mode, turns downstream, and presses Up
until it reaches a mouth, Up is blocked, or it has made --moves moves. Every
move goes through the core's own commands, as a key press does, so what is
checked is what you would hear.

It says, in plain lines for a screen reader:

* each move: where it stopped and what was said;
* the counties the river enters, each once in the order it is first reached,
  from the areas at each stop, and whether its name was said there. A river
  along a border, as the Thames is for most of its way, is in the county on
  one side and then the other many times; each county counts once;
* where the river ended, and whether that was the expected mouth.

With --expect, a YAML file such as tests/acceptance/thames.yaml, it compares
the counties and the last words with the file's and ends with "Passed." or
"Failed.", and an exit code of 0 or 1.

Run: .venv\\Scripts\\python.exe tools\\follow_river.py <pack file>... --expect tests\\acceptance\\thames.yaml
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

COUNTY_LAYERS = ("counties",)


@dataclass
class Journey:
    moves: list[tuple[float, float, str]] = field(default_factory=list)   # (lat, lon, said) after each move
    counties: list[tuple[str, bool]] = field(default_factory=list)        # (county, said on arrival), in order
    last: str = ""            # the last words said
    ended: str = ""           # "mouth", "blocked" or "moves"
    left_river: str = ""      # the name of a line travelled that was not the river, if any


def spoken(response) -> list[str]:
    said = [a["text"] for a in response.announcements if a["channel"] == "speech"]
    if response.voice is not None and response.voice["text"] not in said:
        said.append(response.voice["text"])
    return said


def counties_here(session) -> list[str]:
    """The counties at the place you are, by the store's areas there, whatever the zoom."""
    return sorted(a.name for a in session.store.at(session.world.lat, session.world.lon)
                  if a.layer in COUNTY_LAYERS and a.name)


def follow(session, river: str, lat: float, lon: float, moves: int = 2000, within_m: float = 2000.0) -> Journey:
    """Follow the river named `river` downstream from its nearest point to (lat, lon)."""
    nets = session.store.network
    on = nets.nearest(lat, lon, "waterways", within_m=within_m, accept=lambda k: k.name == river)
    if on is None:
        raise SystemExit(f"No {river} in a waterways network within {within_m:.0f} metres of {lat}, {lon}.")
    along = min(on.link.length_m / 2, 50.0)   # a little way from the start: the link runs downstream
    plat, plon = on.link.point_at(along)
    session._go_to(plat, plon, None, None)
    if on.link.feature:
        session.set_current_feature(on.link.feature)
    j = Journey()
    r = session.run("network.toggle")
    j.moves.append((session.world.lat, session.world.lon, " ".join(spoken(r))))
    state = session.world.network
    if state is None:
        raise SystemExit(f"Network mode did not start: {' '.join(spoken(r))}")
    if not state.at_junction and not state.towards_end:   # facing upstream: Right turns round to face downstream,
        session.run("move.east")                           # as Down keeps the way you face (P5-T13h)
    r = session.run("move.north")
    _record(session, j, r)
    for _ in range(moves - 1):
        state = session.world.network
        if state.at_junction:
            jn = nets.junction(state.junction)
            if jn is not None and jn.kind == "mouth":
                j.ended = "mouth"
                return j
        r = session.run("move.north")
        if "blocked" in r.earcons and not spoken(r):
            j.ended = "blocked"
            return j
        _record(session, j, r)
    j.ended = "moves"
    return j


def _record(session, j: Journey, response) -> None:
    said = " ".join(spoken(response))
    j.moves.append((session.world.lat, session.world.lon, said))
    j.last = said
    for name in counties_here(session):   # each county once, where first reached: a river along a border
        if name not in [c for c, _s in j.counties]:   # is in one side, then the other, many times
            j.counties.append((name, name in said))


def check(j: Journey, expect: dict) -> list[str]:
    """What differs from the expected counties and last words; empty when it passes."""
    problems = []
    got = [c for c, _s in j.counties]
    want = list(expect.get("counties") or [])
    if got != want:
        problems.append(f"The counties entered were {', '.join(got) or 'none'}; expected {', '.join(want)}.")
    unsaid = [c for c, s in j.counties[1:] if not s]
    if unsaid:
        problems.append(f"Not said on arriving: {', '.join(unsaid)}.")
    if j.ended != "mouth":
        problems.append(f"The journey ended by {j.ended}, not at a mouth.")
    last = re.sub(r"^Moved [\d.,]+ \w+ to (.)", lambda m: m.group(1).upper(), j.last)   # without the distance moved (P5-T13f)
    if expect.get("ends_with") and not last.startswith(expect["ends_with"]):
        problems.append(f"The last words were \"{j.last}\"; expected them to start \"{expect['ends_with']}\".")
    return problems


def main(argv=None) -> int:
    from mapcore.session import MapSession

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+", type=Path)
    ap.add_argument("--expect", type=Path, default=None, help="a YAML file of the river, start and expected words")
    ap.add_argument("--river", default=None)
    ap.add_argument("--at", default=None, help="lat,lon near the source")
    ap.add_argument("--moves", type=int, default=2000)
    ap.add_argument("--quiet", action="store_true", help="leave out the line for each move")
    args = ap.parse_args(argv)
    expect = yaml.safe_load(args.expect.read_text(encoding="utf-8")) if args.expect else {}
    river = args.river or expect["river"]
    lat, lon = (float(v) for v in (args.at or f"{expect['start'][0]},{expect['start'][1]}").split(","))
    session = MapSession(packs=list(args.packs), saved_state={"lat": lat, "lon": lon, "zoom_m": 25000,
                                                               "step_m": 1000})
    session.start()
    j = follow(session, river, lat, lon, args.moves)
    if not args.quiet:
        for n, (la, lo, said) in enumerate(j.moves):
            print(f"Move {n} at {la:.5f}, {lo:.5f}: {said}")
    print(f"{len(j.moves) - 1} moves. Ended: {j.ended}.")
    print("Counties entered, in order:")
    for name, said in j.counties:
        print(f"* {name}{'' if said else ' (not said on arriving)'}")
    print(f"Last words: {j.last}")
    if not expect:
        return 0
    problems = check(j, expect)
    for p in problems:
        print(p)
    print("Failed." if problems else "Passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
