"""The problem log's entries (P4-T17b): errors with what was being done."""
import sys

from mapcore import crashlog
from mapcore.session import MapSession


def test_an_error_in_a_command_is_written_with_the_command_and_the_place(test_pack, tmp_path, monkeypatch):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.2, "lon": 1.2, "zoom_m": 25000, "step_m": 25000})
    s.start()
    s.run("where.am_i")

    def broken(**args):
        raise ValueError("a broken handler")

    monkeypatch.setitem(s._handlers, "where.am_i", broken)
    try:
        s.run("where.am_i")
    except ValueError:
        detail = crashlog.error_text(*sys.exc_info())
    log = crashlog.ProblemLog(tmp_path / crashlog.FILE_NAME)
    log.add(crashlog.entry("Error", detail, s))
    text = log.path.read_text(encoding="utf-8")
    assert "Error" in text.splitlines()[0]
    assert "Command being carried out: where.am_i" in text
    assert "Last commands finished: " in text and "where.am_i (" in text
    assert "Location 51.20000, 1.20000" in text
    assert "ValueError: a broken handler" in text and "in broken" in text


def test_a_finished_command_is_not_said_to_be_running(test_pack):
    s = MapSession(packs=[test_pack], saved_state={"lat": 51.2, "lon": 1.2})
    s.start()
    s.run("where.am_i")
    assert s.running is None
    assert "No command being carried out." in crashlog.doing(s)


def test_what_was_being_done_never_fails():
    assert crashlog.doing(None) == "No session yet."
    assert "could not be read" in crashlog.doing(object())


def test_the_file_is_kept_small(tmp_path):
    log = crashlog.ProblemLog(tmp_path / "problems.log", max_bytes=100)
    log.add("a" * 80)
    log.add("b" * 80)
    assert (tmp_path / "problems.log").read_text() == "b" * 80
    assert (tmp_path / "problems.old.log").read_text() == "a" * 80


def test_a_log_that_cannot_be_written_is_quiet(tmp_path):
    (tmp_path / "file").write_text("")
    crashlog.ProblemLog(tmp_path / "file" / "problems.log").add("x")   # its folder is a file
