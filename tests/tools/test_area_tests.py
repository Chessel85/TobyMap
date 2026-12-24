"""The areas of tests (P6-T61, tools/area_tests.py): each name is a test file, and each test file is in an area."""
from __future__ import annotations

import sys

import pytest

from tests.conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import area_tests  # noqa: E402


def test_every_test_file_of_the_core_and_the_shells_is_in_an_area():
    listed = {f for area in area_tests.AREAS for f in area_tests.files(area)}
    there = {p.relative_to(ROOT).as_posix() for folder in ("mapcore", "desktop", "web")
             for p in (ROOT / "tests" / folder).glob("test_*.py") if "placeholder" not in p.name}
    assert sorted(there - listed) == []


@pytest.mark.parametrize("area", area_tests.AREAS)
def test_every_name_in_an_area_is_of_a_test_file(area):
    folders = [ROOT / "tests" / f for f in ("mapcore", "desktop", "web")]
    for name in area_tests.AREAS[area][1].split():
        assert any(list(f.glob(f"test_{name}{end}.py")) for f in folders for end in ("", "_desktop", "_page")), name


def test_the_panels_area_has_its_desktop_and_browser_tests():
    found = area_tests.files("panel")
    for file in ("mapcore/test_subgroup_sort", "desktop/test_panel_groups_desktop", "web/test_panel_groups_page"):
        assert f"tests/{file}.py" in found


def test_an_area_not_known_is_said_with_the_list(capsys):
    assert area_tests.main(["pannel"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[0] == "There is no area called pannel." and len(said) == 2 + len(area_tests.AREAS)
