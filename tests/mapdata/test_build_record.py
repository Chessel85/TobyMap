"""The pack version, worked out by mapdata, and the build record (Phase 6, Part 2, sections 1, 3 and 4; PCK-4, PCK-5,
DMT-1)."""
from __future__ import annotations

import hashlib
import json
import urllib.error

import pytest

from mapcore.packs.pack import FORMAT, Pack
from mapdata.paths import CONFIG_DIR
from mapdata.pipeline import record
from mapdata.pipeline.build import FINGERPRINTED_BEFORE, fingerprint
from mapdata.pipeline.errors import BuildStopped
from mapdata.pipeline.settings import load_pack, stage_sources


def published(**versions) -> str:
    return json.dumps({"format": 1, "packs": [{"name": n, "version": v} for n, v in versions.items()]})


@pytest.mark.parametrize("there, year, number, version", [
    (None, 2026, 6, "2026.6.1"),                             # no published packs
    ({"england": "2026.6.4"}, 2026, 6, "2026.6.1"),          # never published itself: each pack has its own count
    ({"world": "0.1.0"}, 2026, 6, "2026.6.1"),               # as published on 17 December 2026
    ({"world": "2026.6.1"}, 2026, 6, "2026.6.2"),
    ({"world": "2026.6.9"}, 2026, 6, "2026.6.10"),
    ({"world": "2026.6.9"}, 2027, 6, "2027.6.1"),            # a new year starts again at 1
    ({"world": "2026.6.9"}, 2026, 7, "2026.7.1"),            # and a new format
])
def test_the_pack_version_is_year_format_update(there, year, number, version):
    assert record.next_version("world", year, number, published(**there) if there else None) == version


def test_with_no_connection_the_last_copy_of_the_catalogue_is_used(monkeypatch, tmp_path):
    monkeypatch.delenv("TOBYMAP_CATALOGUE")

    class Answer:
        def __enter__(self): return self
        def __exit__(self, *exc): pass
        def read(self): return published(world="2026.6.3").encode()

    monkeypatch.setattr(record.urllib.request, "urlopen", lambda address, timeout: Answer())
    said = []
    assert "2026.6.3" in record.published_catalogue(tmp_path, say=said.append) and said == []

    def none(address, timeout):
        raise urllib.error.URLError("no connection")

    monkeypatch.setattr(record.urllib.request, "urlopen", none)
    assert "2026.6.3" in record.published_catalogue(tmp_path, say=said.append)
    assert "the copy kept from the last build is used" in said[0]
    assert record.published_catalogue(tmp_path / "another", say=said.append) is None   # and the build goes on
    assert "no copy is kept" in said[1]


def test_a_built_pack_says_how_it_was_made(fresh_test_pack, fresh_region_pack):
    with Pack(fresh_test_pack, check_app=False) as world, Pack(fresh_region_pack, check_app=False) as region:
        b = world.build_record
        assert world.manifest["version"] == "2026.6.1" and world.format == FORMAT
        assert b["written"] == "2026-12-23T12:00:00Z" and b["matched_with"] is None
        assert (b["commit"], b["uncommitted"]) == record.code_state()
        assert world.trial == (b["uncommitted"] or not b["commit"])
        assert region.build_record["matched_with"] == {
            "name": "test", "version": "2026.6.1", "sha256": hashlib.sha256(fresh_test_pack.read_bytes()).hexdigest()}
        assert world.missing_parts() == region.missing_parts() == []
        assert world.manifest["description"] and isinstance(world.manifest["whats_new"], str)
        lines = record.record_lines(region)
        assert lines[0].startswith("Written 2026-12-23 at 12:00:00 UTC by TobyMap version ")
        assert any(line.startswith("Matched with the pack test, pack version 2026.6.1") for line in lines)


def test_a_pack_made_from_changed_or_unknown_code_is_a_trial_pack(monkeypatch):
    record.code_state.cache_clear()
    try:
        monkeypatch.setattr(record, "_git", lambda *words: "abc" if words[0] == "rev-parse" else " M mapcore/x.py")
        assert record.code_state() == ("abc", True)
        record.code_state.cache_clear()
        monkeypatch.setattr(record, "_git", lambda *words: "abc" if words[0] == "rev-parse" else "")
        assert record.code_state() == ("abc", False)
        record.code_state.cache_clear()
        monkeypatch.setattr(record, "_git", lambda *words: None)   # no git, or not a repository
        assert record.code_state() == ("", True)
    finally:
        record.code_state.cache_clear()


def _prints(pack) -> dict[str, str]:
    out, before = {}, ""
    for n, stage in enumerate(pack.stages):
        before = fingerprint(pack, stage, before, {k: "x" for k in stage_sources(stage)})
        out[f"{n} {stage['stage']}"] = before
    return out


def test_a_new_title_or_whats_new_builds_only_the_pack_again():
    pack = load_pack("test")
    first = _prints(pack)
    pack.data.update(title="Another", description="Another", whats_new="Another")
    changed = [k for k, v in _prints(pack).items() if v != first[k]]
    names = [k.split()[1] for k in changed]
    assert names[0] == "write" and set(names) <= {"write", "checks"}


def test_the_stages_finished_before_keep_their_fingerprints():
    """The title, version and TobyMap versions these packs had are still in their fingerprints, or hours of finished
    stages would run again."""
    assert set(FINGERPRINTED_BEFORE) == {"world", "england", "san-diego", "louisville"}
    for given in FINGERPRINTED_BEFORE.values():
        assert set(given) == {"title", "version", "app_versions"}


def test_settings_that_still_give_the_versions_are_refused(tmp_path):
    import shutil

    config = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, config, ignore=shutil.ignore_patterns("paths.yaml", "__pycache__"))
    path = config / "packs" / "test.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\nversion: 0.2.0\n", encoding="utf-8")
    with pytest.raises(BuildStopped, match="works out the pack version"):
        load_pack("test", config)


def test_an_older_world_pack_to_match_with_is_warned_of(test_pack, tmp_path):
    data = bytearray(test_pack.read_bytes())
    data[8:10] = (5).to_bytes(2, "little")   # only the format number in its header is read
    sample = tmp_path / "world.pack"
    sample.write_bytes(bytes(data))
    assert "is in format 5, and packs are now written in format 6" in record.older_world({"world-pack": sample})
    assert record.older_world({"world-pack": test_pack}) is None and record.older_world({}) is None


def test_two_builds_differ_only_in_the_build_record(tmp_path):
    """DMT-1: the version and the build record say when a pack was made; everything else is the same."""
    from mapcore.packs import selfcheck

    paths = [tmp_path / f"{n}.pack" for n in range(3)]
    later = {**selfcheck.BUILD, "written": "2027-01-02T03:04:05Z"}
    paths[0].write_bytes(selfcheck.build())
    paths[1].write_bytes(selfcheck.build({**selfcheck.MANIFEST, "version": "2027.6.1", "build": later}))
    paths[2].write_bytes(selfcheck.build({**selfcheck.MANIFEST, "title": "Another"}))
    assert record.differences(paths[0], paths[1]) == []
    assert record.differences(paths[0], paths[2]) == ["manifest"]
