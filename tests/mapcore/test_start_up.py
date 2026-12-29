"""P4-T17r: a quicker start. The reading the first place needs may begin on threads while the shell makes its window
(MapSession.warm_up_jobs), and the core's YAML files are read with libyaml where PyYAML has it. Nothing said changes."""
from __future__ import annotations

import threading
from pathlib import Path

import yaml

import mapcore
from mapcore.session import MapSession

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 1000, "step_m": 100}


def said(response) -> list[str]:
    return [a["text"] for a in response.announcements]


def test_the_warm_up_jobs_read_each_packs_feature_table_once(test_pack):
    session = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    jobs = session.warm_up_jobs()
    [pack] = session.store.packs
    assert len(jobs) == 1 and not pack._table_tried
    jobs[0]()
    reads = pack.reads
    assert pack._table_tried and pack.table() is not None
    jobs[0]()   # done once: a second run reads nothing
    assert pack.reads == reads


def test_the_start_says_the_same_with_the_jobs_running_beside_it_done_first_or_not_at_all(test_pack):
    plain = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    expected = said(plain.start())
    assert expected

    alongside = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    threads = [threading.Thread(target=job) for job in alongside.warm_up_jobs()]
    for t in threads:
        t.start()
    assert said(alongside.start()) == expected
    for t in threads:
        t.join()

    first = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    for job in first.warm_up_jobs():
        job()
    assert said(first.start()) == expected


def test_search_straight_after_start_finds_the_same_while_the_jobs_still_run(test_pack):
    """A search at once after start, while the feature tables may still be read on their threads, waits for them
    under the pack's lock and finds what it always did."""
    plain = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    plain.start()
    expected = [(f.id, f.name) for f in plain.store.search("Sao Paulo")]
    assert expected

    quick = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    threads = [threading.Thread(target=job) for job in quick.warm_up_jobs()]
    for t in threads:
        t.start()
    quick.start()
    assert [(f.id, f.name) for f in quick.store.search("Sao Paulo")] == expected
    for t in threads:
        t.join()


def test_an_old_world_pack_is_said_and_left_and_the_new_one_offered(test_pack, tmp_path):
    """P6-T78: someone coming from 2026.1.1 has packs in format 5. They are left for the new ones to replace."""
    data = bytearray(test_pack.read_bytes())
    data[8:10] = (5).to_bytes(2, "little")
    old = tmp_path / "world.pack"
    old.write_bytes(bytes(data))
    session = MapSession(packs=[old], saved_state=dict(HAMPSHIRE))
    r = session.start()
    assert r.packs_damaged == [] and r.world_offer
    assert "world.pack is in an older pack format" in " ".join(said(r))


def test_load_yaml_gives_the_same_values_as_the_safe_loader_for_every_core_file():
    files = sorted(Path(mapcore.__file__).resolve().parent.rglob("*.yaml"))
    assert len(files) >= 8
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert mapcore.load_yaml(text) == yaml.safe_load(text), path.name


def test_load_yaml_works_without_libyaml(monkeypatch):
    """As in Pyodide, where PyYAML has no libyaml: the Python reader is used."""
    monkeypatch.setattr(yaml, "__with_libyaml__", False)
    assert mapcore.load_yaml("a: [1, two]\n") == {"a": [1, "two"]}
