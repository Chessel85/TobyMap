"""Which pack formats this TobyMap reads, and whether it uses each rightly (Phase 6, Part 2, section 2; PCK-5).

For each format there are small sample packs in tests/samples/packs, exactly as that format's writer made them, with
the answers TobyMap gave from them. tools/check_release.py runs these tests and says the result in plain lines.
"""
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

import pytest

from mapcore.packs import pack
from mapcore.packs.source import MemorySource
from tests.release import answers

FOLDER = Path(__file__).resolve().parents[1] / "samples" / "packs"
FORMATS = range(pack.OLDEST_FORMAT, pack.FORMAT + 1)
SAMPLES = [f"format-{n}-{kind}.pack" for n in FORMATS for kind in answers.KINDS]


def sums() -> dict[str, str]:
    lines = (FOLDER / "checksums.txt").read_text(encoding="utf-8").split("\n")
    return {name: digest for digest, _, name in (line.strip().partition(" ") for line in lines) if name}


def test_there_are_samples_of_each_format_read_and_of_no_other():
    assert sorted(p.name for p in FOLDER.glob("*.pack")) == sorted(SAMPLES) == sorted(sums())


@pytest.mark.parametrize("name", SAMPLES)
def test_a_sample_is_as_its_writer_made_it(name):
    """A sample is never made again: its point is to be exactly what that format's writer made."""
    data = (FOLDER / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sums()[name], f"{name} has been changed. Put it back from git."
    assert len(data) < 1_000_000
    p = pack.Pack(MemorySource(data, name), check_app=False)
    assert f"format-{p.format}-" in name and p.check() == []


@pytest.mark.parametrize("number", FORMATS)
def test_the_answers_from_a_format_are_right(number):
    want = json.loads((FOLDER / f"format-{number}-answers.json").read_text(encoding="utf-8"))
    got = answers.of_format(FOLDER, number)
    assert list(got) == list(want)
    wrong = [q for q in want if got[q] != want[q]]
    assert not wrong, "\n".join(f"Format {number}, {q}: {got[q]} where it was {want[q]}" for q in wrong)


def renumbered(number: int) -> MemorySource:
    data = bytearray((FOLDER / f"format-{pack.FORMAT}-records.pack").read_bytes())
    data[8:10] = struct.pack("<H", number)
    data[36:40] = struct.pack("<I", pack.check_number(bytes(data[:36])))
    return MemorySource(bytes(data), "england.pack")


def test_a_pack_one_format_above_the_newest_is_refused_as_needing_a_newer_tobymap():
    with pytest.raises(pack.NewerFormat) as caught:
        pack.Pack(renumbered(pack.FORMAT + 1), check_app=False)
    assert caught.value.message == ("england.pack needs a newer version of TobyMap, so it was not opened. "
                                    "Update TobyMap to use it.")


def test_a_pack_below_the_oldest_format_is_refused_as_older():
    with pytest.raises(pack.OlderFormat) as caught:
        pack.Pack(renumbered(pack.OLDEST_FORMAT - 1), check_app=False)
    assert caught.value.message == ("england.pack is in an older pack format that this TobyMap no longer reads, "
                                    "so it was not opened. Install it again from the pack manager.")
