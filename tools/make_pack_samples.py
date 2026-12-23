"""Make the sample packs of the current pack format, for the release tests (Phase 6, Part 2, section 2).

    .venv\\Scripts\\python.exe tools\\make_pack_samples.py

It builds a world pack (test-continents), a regional pack (test-region) and a network pack (test-network) from the samples in
tests/samples, and a small one with the kinds of record those have none of, copies them into tests/samples/packs as format-N-world.pack and so on, and writes each one's checksum
into checksums.txt and its answers into format-N-answers.json, by tests/release/answers.py. Read the answers before
committing them: they are what every later TobyMap is held to.

A sample is never made again: its point is to be exactly what that format's writer made. So the tool refuses a format
that has its samples. While a new format is still being made, and nothing has been published in it, delete its samples
by hand first.

    .venv\\Scripts\\python.exe tools\\make_pack_samples.py --answers 5 6

writes the answers of formats 5 and 6 again from the samples as they are, for when TobyMap's words change on purpose.
Read what git shows as changed before keeping it.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FOLDER = ROOT / "tests" / "samples" / "packs"


def build(name: str, data: Path, config: Path) -> Path:
    from mapdata.paths import DataFolders
    from mapdata.pipeline.build import build as build_pack
    from mapdata.pipeline.switch import Switch

    data.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    switch = Switch(data / "no switch here.txt")
    if build_pack(name, DataFolders(data, "make_pack_samples"), say=lines.append, switch=switch, config_dir=config):
        raise SystemExit("\n".join(lines))
    return data / "tobymap" / "output" / name / f"{name}.pack"


def config_with_world(folder: Path, world: Path) -> Path:
    """A copy of mapdata/config in which the World pack a regional pack is matched with is the one given."""
    import yaml

    from mapdata.paths import CONFIG_DIR

    config = folder / "config"
    shutil.copytree(CONFIG_DIR, config, ignore=shutil.ignore_patterns("paths.yaml", "__pycache__"))
    sources = yaml.safe_load((config / "sources.yaml").read_text(encoding="utf-8"))
    entry = sources["sources"]["world-pack"]
    entry.pop("find", None)
    entry["repo"] = str(world)
    (config / "sources.yaml").write_text(yaml.safe_dump(sources, allow_unicode=True, sort_keys=False),
                                         encoding="utf-8")
    return config


def records_pack(path: Path) -> None:
    """A small pack with the kinds of record the other three hold none of: where lines cross, and scales features are
    shown from."""
    from mapcore.packs import coords, pack, selfcheck, tiles

    features = selfcheck.sample_features()
    for f in features:
        if f["id"] in ("test:regions:1", "test:regions:2"):
            f["shown_from_km"] = 250.0 if f["id"].endswith("1") else 25.0
    writer = pack.PackWriter(path)
    numbers = writer.add_features(features)
    groups = len(writer.group_starts)
    crossings = {"test:regions:1": [["test:regions:2", 0.1, 50.5, "bridge", 1]],
                 "test:regions:2": [["test:regions:1", 0.1, 50.5, "bridge", 2]]}
    per: dict[int, dict] = {}
    for fid, rows in crossings.items():
        per.setdefault(pack.feature_group(fid, groups), {})[fid] = rows
    writer.add_crossing_groups(sorted(per.items()))
    writer.add_drawing_tile(0, 1, 1, [(numbers["test:countries:7"], tiles.COMPACT,
                                       coords.encode(selfcheck.sample_shape()))])
    selfcheck.add_sample_network(writer)
    writer.finish(selfcheck.MANIFEST, selfcheck.ATTRIBUTION, selfcheck.LAYERS)


def main() -> int:
    from mapcore.packs.pack import FORMAT
    from mapdata.paths import CONFIG_DIR

    if sys.argv[1:2] == ["--answers"]:
        for number in sys.argv[2:]:
            write_answers(int(number))
        return 0
    if list(FOLDER.glob(f"format-{FORMAT}-*")):
        print(f"Format {FORMAT} has its samples already, and a sample is never made again.")
        return 1
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        built = {"world": build("test-continents", temp / "data", CONFIG_DIR)}
        config = config_with_world(temp, built["world"])
        built["region"] = build("test-region", temp / "data", config)
        built["network"] = build("test-network", temp / "data", config)
        built["records"] = temp / "records.pack"
        records_pack(built["records"])
        FOLDER.mkdir(parents=True, exist_ok=True)
        with open(FOLDER / "checksums.txt", "a", encoding="utf-8", newline="\n") as sums:
            for kind, path in built.items():
                out = FOLDER / f"format-{FORMAT}-{kind}.pack"
                shutil.copyfile(path, out)
                sums.write(f"{hashlib.sha256(out.read_bytes()).hexdigest()} {out.name}\n")
                print(f"{out.name}: {out.stat().st_size / 1e6:.2f} MB.")
    write_answers(FORMAT)
    return 0


def write_answers(number: int) -> None:
    from tests.release import answers

    got = answers.of_format(FOLDER, number)
    (FOLDER / f"format-{number}-answers.json").write_text(
        json.dumps(got, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"format-{number}-answers.json: {len(got)} answers.")


if __name__ == "__main__":
    sys.exit(main())
