"""P4-T16b: a move lets the Information panel and Details wait until the keys stop (NFR-1)."""
from mapcore.session import MapSession

KENT = {"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000}


def session(test_pack):
    return MapSession(packs=[test_pack], saved_state=dict(KENT))


def test_a_step_and_a_release_let_the_panel_wait(test_pack):
    s = session(test_pack)
    r = s.run("move.south")
    assert r.panel_stale and r.panel_later
    s.run("move.south", held=True, repeat=True)
    assert s.release().panel_later


def test_other_commands_do_not(test_pack):
    s = session(test_pack)
    assert not s.run("zoom.in").panel_later


def test_joined_commands_wait_only_if_every_one_may(test_pack):
    s = session(test_pack)
    assert s.run_many([("move.south", {}), ("move.south", {})]).panel_later
    assert not s.run_many([("move.south", {}), ("zoom.in", {})]).panel_later
    assert not s.run_many([("zoom.in", {}), ("move.south", {})]).panel_later


def test_the_crossed_list_waits_too(test_pack):
    s = session(test_pack)
    s.run("move.south")
    job = s.crossed_job()
    if job is not None:
        assert s.crossed_finish(job, s.crossed_search(job)).panel_later
