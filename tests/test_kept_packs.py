"""The test packs kept between runs (P6-T60, tests/kept_packs.py): what builds them again, and what does not."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import pytest

from tests import kept_packs


@pytest.fixture(scope="module")
def copy(tmp_path_factory) -> Path:
    """A copy of what the fingerprint is worked out from, to change."""
    root = tmp_path_factory.mktemp("repository")
    ignore = shutil.ignore_patterns("__pycache__")
    for folder in ("mapcore", "mapdata", "tests/samples", "tests/acceptance"):
        shutil.copytree(kept_packs.ROOT / folder, root / folder, ignore=ignore)
    shutil.copyfile(kept_packs.ROOT / "version.txt", root / "version.txt")
    return root


def _print(root: Path, name: str = "test") -> str:
    for cached in (kept_packs.modules_used, kept_packs._files_named, kept_packs._file_print):
        cached.cache_clear()
    return kept_packs.fingerprint(name, root / "mapdata" / "config", root=root)


def _changed(root: Path, file: str, name: str = "test", more: bytes = b"\n# changed\n") -> bool:
    path = root / file
    before, there = _print(root, name), path.read_bytes() if path.exists() else None
    path.write_bytes((there or b"") + more)
    try:
        return _print(root, name) != before
    finally:
        path.write_bytes(there) if there is not None else path.unlink()


@pytest.mark.parametrize("file", [
    "mapdata/stages/write.py",                      # a stage
    "mapdata/pipeline/settings.py",
    "mapdata/config/packs/test.yaml",               # a setting
    "mapdata/config/layers/base.yaml",
    "tests/samples/osm/fiji.geojson",               # a sample
    "mapcore/packs/pack.py",                        # a mapcore module a stage imports at its top
    "mapcore/world/state.py",                       # one imported inside a function
    "mapcore/describe/templates.yaml",              # a file such a module reads
    "version.txt",
])
def test_a_change_to_what_makes_a_pack_builds_it_again(copy, file):
    assert _changed(copy, file)


@pytest.mark.parametrize("file", [
    "mapcore/session.py", "mapcore/panel.py", "mapcore/shape/commands.py", "mapcore/commands/registry.yaml",
    "mapdata/pipeline/tune_scales.py", "mapdata/config/paths.yaml", "tests/acceptance/network_places_town.yaml",
])
def test_a_change_to_what_does_not_make_a_pack_keeps_it(copy, file):
    assert not _changed(copy, file)


def test_the_check_places_a_pack_names_are_in_its_fingerprint(copy):
    assert _changed(copy, "tests/acceptance/network_places_town.yaml", "test-network")


def test_a_new_file_a_stage_begins_to_import_is_followed(copy):
    stage = copy / "mapdata" / "stages" / "write.py"
    text = stage.read_bytes()
    stage.write_bytes(text + b"\n\ndef later():\n    from mapcore import panel\n")
    try:
        assert _changed(copy, "mapcore/panel.py")
    finally:
        stage.write_bytes(text)


def test_the_date_of_a_file_and_the_kind_of_line_ends_change_nothing(copy):
    before = _print(copy)
    path = copy / "mapdata" / "stages" / "write.py"
    text = path.read_bytes().replace(b"\r\n", b"\n")
    path.write_bytes(text.replace(b"\n", b"\r\n"))
    os.utime(path, (1, 1))
    assert _print(copy) == before


def test_a_pack_matched_with_another_changes_with_it():
    config = kept_packs.ROOT / "mapdata" / "config"
    assert (kept_packs.fingerprint("test-region", config, "a") != kept_packs.fingerprint("test-region", config, "b"))


# Keeping ------------------------------------------------------------------------------------------------------------

def _builder(calls: list, content: bytes = b"pack"):
    import hashlib

    def build(data: Path) -> None:
        calls.append(data)
        pack = kept_packs.pack_in(data, "p")
        pack.parent.mkdir(parents=True)
        pack.write_bytes(content)
        pack.with_name("p.pack.sha256").write_text(f"{hashlib.sha256(content).hexdigest()}  p.pack\n")
    return build


A, B = "a" * 64, "b" * 64


def test_a_kept_pack_is_used_again(tmp_path):
    calls: list = []
    first, now = kept_packs.get("p", A, _builder(calls), tmp_path)
    again, then = kept_packs.get("p", A, _builder(calls), tmp_path)
    assert (now, then) == (True, False) and first == again and len(calls) == 1
    assert [f.name for f in tmp_path.iterdir()] == [f"p {A[:16]}"]


def test_a_spoiled_pack_is_built_again(tmp_path):
    calls: list = []
    path, _ = kept_packs.get("p", A, _builder(calls), tmp_path)
    path.write_bytes(b"spoiled")
    path, now = kept_packs.get("p", A, _builder(calls), tmp_path)
    assert now and path.read_bytes() == b"pack" and len(calls) == 2


def test_a_build_that_stops_leaves_nothing(tmp_path):
    def build(data):
        (data / "half").write_text("half")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        kept_packs.get("p", A, build, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_when_another_run_finishes_first_neither_pack_is_spoiled(tmp_path):
    def build(data):
        kept_packs.get("p", A, _builder([]), tmp_path)
        _builder([])(data)

    own, now = kept_packs.get("p", A, build, tmp_path)
    kept, later = kept_packs.get("p", A, _builder([]), tmp_path)
    assert (now, later) == (True, False) and own.read_bytes() == kept.read_bytes() == b"pack"
    assert kept == kept_packs.pack_in(tmp_path / f"p {A[:16]}", "p")


def test_only_this_packs_older_folders_go_and_not_those_just_used(tmp_path):
    long_ago = time.time() - 2 * kept_packs.OLD_AFTER_S
    for name in (f"p {B[:16]}", f"p {B[:16]} part 1 2", f"p-east {B[:16]}", "something else"):
        (tmp_path / name).mkdir()
        os.utime(tmp_path / name, (long_ago, long_ago))
    (tmp_path / f"p {'c' * 16}").mkdir()
    kept_packs.get("p", A, _builder([]), tmp_path)
    assert sorted(f.name for f in tmp_path.iterdir()) == sorted(
        [f"p {A[:16]}", f"p {'c' * 16}", f"p-east {B[:16]}", "something else"])
