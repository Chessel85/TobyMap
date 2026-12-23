"""The writer writes what its format number says (Phase 6, Part 2, section 2; PCK-5).

If the first test fails, what a pack holds has changed. Follow "When the format number goes up" in
docs/developer/pack-format.md: raise the number, make its samples, and write format-N-fields.json for it. Only while a
format is new and nothing is published in it may its own file be changed: run this file with the word write.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from mapcore.packs import formats, pack

FOLDER = Path(__file__).resolve().parents[1] / "samples" / "packs"
AGREED = FOLDER / f"format-{pack.FORMAT}-fields.json"
SAMPLES = [FOLDER / f"format-{pack.FORMAT}-{kind}.pack" for kind in ("world", "region", "network", "records")]


def test_the_writer_writes_the_fields_agreed_for_its_format(continents_pack, test_region_pack, test_network_pack):
    from tests.release import shape

    agreed = json.loads(AGREED.read_text(encoding="utf-8"))
    got = shape.of_packs([continents_pack, test_region_pack, test_network_pack, SAMPLES[-1]])
    changed = {k: (agreed.get(k), got[k]) for k in got if got[k] != agreed.get(k)}
    assert not changed, "What a pack holds has changed, so the format number goes up (docs/developer/pack-format.md)."


def test_the_samples_hold_every_kind_of_record_the_writer_can_write():
    kinds = set()
    for path in SAMPLES:
        with pack.Pack(path, check_app=False) as p:
            assert p.missing_parts() == []
            kinds |= {formats.kind_of(k) for k in p.keys()}
    assert kinds == set(formats.KINDS)


if __name__ == "__main__" and sys.argv[1:] == ["write"]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tests.release import shape

    AGREED.write_text(json.dumps(shape.of_packs(SAMPLES), indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {AGREED.name}.")
