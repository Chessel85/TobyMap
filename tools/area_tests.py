"""Run the tests of one area of TobyMap (P6-T61).

    python tools/area_tests.py                      the areas, and what each covers
    python tools/area_tests.py panel                run the tests of the Information panel
    python tools/area_tests.py panel search -x      two areas; anything beginning with - goes to pytest
    python tools/area_tests.py --files panel        only name the test files

The browser tests of an area are named after its run, not run: they take minutes, and continuous integration runs
them all on every push. tests/tools/test_area_tests.py holds that every test file of the core, the desktop version
and the web version is in an area, so a new test file must be added here.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Area: (what it covers, the names of its test files without "test_" and ".py"; * stands for anything). A name is looked
# for in tests/mapcore, and also with "_desktop" in tests/desktop and "_page" in tests/web.
AREAS: dict[str, tuple[str, str]] = {
    "core": ("the rules of the core, the command registry, the session's exact wording and the settings",
             "core_rules registry session settings reset describe formats verbosity crashlog diagnostics problem_watch "
             "start_up app_start accessibility window shell getting_started welcome quick_start tidy_up tidy_up_desktop keeping_up"),
    "panel": ("the Information panel, its groups, Details and Run report",
              "panel_* subgroup_sort subgroups_open contains_* overlapping borders_and_shores coast_heading crossed_by listed_once "
              "nearby_window within_* water_holds islands_in_water island_and_area named_apart named_centres_details "
              "width_height wikipedia report_* report disputes_grouped territories_said tiers unparished "
              "unnamed_islands condominium distant_parts_pack current_layer measuring measure_start poi_words "
              "layers_off_listed"),
    "position": ("where am I, moving, turning, jumping, history and P",
                 "at_on_near number_pad position position_road orientation jumps_and_typing world_state shift_goes_back "
                 "crossed_passed crossing_sounds path_ruler hierarchy_mode hierarchy geodesy panel_actions"),
    "search": ("search, the query builder and the World list",
               "search search_* combined_search road_names_search query world_tree"),
    "network": ("network mode, and driving in it", "network network_* scratch pack_network world_network driving_network"),
    "driving": ("driving, its sounds and the hum", "driving driving_*"),
    "sound": ("sounds in space, the voice, the beacon and look around",
              "sound_* beacon beacon_bookmark hear_direction look_around layer_sounds earcons stretch listening_* "
              "audio spatial_player voice listening_window s1_sound listening"),
    "shape": ("shape mode, its scan, trace, drive and roaming", "shape_*"),
    "bookmarks": ("bookmarks, their dialogs and files", "bookmark_* bookmarks bookmarks_*"),
    "map": ("the drawn map, layers, views and themes",
            "bridges tunnels clip draw_map drawing_* globe scene map_* visible wide_views themes_and_names layers layers_* shown_from_core "
            "magnifier names reference_areas controls view_words"),
    "keys": ("key maps, keys and NVDA", "keymaps key_maps registry alt_keys_said keys_and_nvda controls"),
    "packs": ("packs: the format, the store, several together, the pack manager",
              "pack_* catalogue combining combining_records coords feature_table install map_date session_packs "
              "store tile_entries samples_* downloads pack_set_aside keep_packs two_packs s3_hosting pack_download pack_format"),
}
ALWAYS = ("tests/mapcore/test_core_rules.py", "tests/mapcore/test_registry.py")


def files(area: str) -> list[str]:
    """The test files of an area, as paths from the top of the repository."""
    found = set(ALWAYS)
    for name in AREAS[area][1].split():
        for folder, ending in (("mapcore", ""), ("desktop", ""), ("desktop", "_desktop"), ("web", "_page")):
            found.update(p.relative_to(ROOT).as_posix()
                         for p in (ROOT / "tests" / folder).glob(f"test_{name}{ending}.py"))
    return sorted(found)


def main(words: list[str]) -> int:
    only_names = "--files" in words
    areas = [w for w in words if not w.startswith("-")]
    unknown = [a for a in areas if a not in AREAS]
    if unknown:
        print(f"There is no area called {unknown[0]}.")
    if unknown or not areas:
        print("The areas are:")
        for name, (covers, _) in AREAS.items():
            print(f"{name}: {covers}.")
        return 1 if unknown else 0
    found = sorted({f for a in areas for f in files(a)})
    here = [f for f in found if not f.startswith("tests/web/")]
    browser = [f for f in found if f.startswith("tests/web/")]
    if only_names:
        print("\n".join(found))
        return 0
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", *here,
                           *(w for w in words if w.startswith("-"))], cwd=ROOT).returncode
    if browser:
        print("Browser tests of this area, not run: " + " ".join(browser))
    return done


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
