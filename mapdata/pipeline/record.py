"""The pack version and the build record: what a pack says of how and when it was made (Phase 6, Part 2, sections 1
and 3; PCK-4, PCK-5, DMT-1).

The pack version is year.format.update, such as 2026.6.3. Nobody types it: the year is the year the pack is written,
the format is its format number, and the update is one more than the published pack's, or 1 when the year or format is
new or the pack was never published. The published pack is looked up in catalogue.json when the pack is written.

Two settings of the environment make a build repeatable, as the tests need:

* SOURCE_DATE_EPOCH: the time to give as when the pack was written, in seconds since 1970, as other build tools use.
* TOBYMAP_CATALOGUE: a file to read in place of the published catalogue.json, or "none" for no published packs.
"""
from __future__ import annotations

import datetime as dt
import functools
import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path

from mapcore.packs.pack import Pack, checksum_path, file_checksum
from mapdata.pipeline.settings import REPO

CODE = ("mapcore", "mapdata", "version.txt")   # what of the repository can change a pack
KEPT = "published catalogue.json"   # the last copy read, in mapdata's own folder, for a build with no connection


def _git(*words: str) -> str | None:
    try:
        done = subprocess.run(["git", *words], cwd=REPO, capture_output=True, text=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


@functools.lru_cache(maxsize=1)
def code_state() -> tuple[str, bool]:
    """(the commit of the code running, whether mapcore, mapdata or version.txt has changes not committed). A commit
    not known is "" and True. Asked once, as a build starts, so work done while a long build runs is not mistaken for
    the code that made it."""
    commit = _git("rev-parse", "HEAD")
    changes = _git("status", "--porcelain", "--", *CODE)
    return (commit, bool(changes)) if commit and changes is not None else ("", True)


def written_now() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    now = dt.datetime.fromtimestamp(int(epoch), dt.timezone.utc) if epoch else dt.datetime.now(dt.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def next_version(name: str, year: int, number: int, catalogue_text: str | None) -> str:
    """The pack version of a pack written now, from the published catalogue's text; None is no published packs."""
    update = 1
    for entry in (json.loads(catalogue_text).get("packs") or []) if catalogue_text else []:
        got = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(entry.get("version", "")))
        if entry.get("name") == name and got and (int(got[1]), int(got[2])) == (year, number):
            update = int(got[3]) + 1
    return f"{year}.{number}.{update}"


def catalogue_address() -> str:
    import mapcore

    defaults = mapcore.load_yaml((Path(mapcore.__file__).parent / "defaults.yaml").read_text(encoding="utf-8"))
    return defaults["packs"]["catalogue_url_desktop"]


def published_catalogue(own: Path | None, claim=lambda path: path, say=lambda line: None) -> str | None:
    """catalogue.json as published, else the last copy kept in mapdata's own folder; None when there is neither, which
    is said. A build is never stopped for want of a connection."""
    setting = os.environ.get("TOBYMAP_CATALOGUE")
    if setting == "none":
        return None
    if setting:
        return Path(setting).read_text(encoding="utf-8")
    kept = own / KEPT if own is not None else None
    try:
        with urllib.request.urlopen(catalogue_address(), timeout=30) as answer:
            text = answer.read().decode("utf-8")
        json.loads(text)
        if kept is not None:
            claim(kept).write_text(text, encoding="utf-8", newline="\n")
        return text
    except (OSError, ValueError) as error:
        why = f"The list of published packs could not be read ({type(error).__name__})"
    if kept is not None and kept.is_file():
        say(why + ", so the copy kept from the last build is used to work out the pack version.")
        return kept.read_text(encoding="utf-8")
    say(why + ", and no copy is kept, so the pack version takes it that none is published. If one is, build the "
        "writing stage again before publishing.")
    return None


def matched_with(path: Path | None) -> dict | None:
    """The World pack a regional pack was matched with: its name, pack version and checksum."""
    if path is None:
        return None
    path = Path(path)
    with Pack(path, check_app=False) as p:
        name, version = p.manifest["name"], str(p.manifest["version"])
    beside = checksum_path(path)
    digest = beside.read_text(encoding="ascii").split()[0] if beside.is_file() else file_checksum(path)
    return {"name": name, "version": version, "sha256": digest}


def build_record(settings_text: str, world: Path | None) -> dict:
    import mapcore

    commit, uncommitted = code_state()
    return {"written": written_now(), "commit": commit, "uncommitted": uncommitted,
            "tobymap_version": mapcore.version(),
            "settings": hashlib.sha256(settings_text.replace("\r\n", "\n").encode("utf-8")).hexdigest(),
            "matched_with": matched_with(world)}


def record_lines(pack) -> list[str]:
    """A pack's build record in plain lines, for mapdata inspect and the build log."""
    m, b = pack.manifest, pack.build_record
    if b is None:
        return [f"Format {pack.format} does not say how the pack was made."]
    code = f"commit {b['commit'][:12]}" if b["commit"] else "code whose commit is not known"
    lines = [f"Written {b['written'].replace('T', ' at ').rstrip('Z')} UTC by TobyMap version {b['tobymap_version']}, "
             f"{code}{', with changes not committed' if b['uncommitted'] else ''}.",
             f"Fingerprint of its settings file: {b['settings'][:12]}."]
    if pack.trial:
        lines.append("This is a trial pack, as it was not made from committed code. It is not to be published.")
    if b["matched_with"]:
        w = b["matched_with"]
        lines.append(f"Matched with the pack {w['name']}, pack version {w['version']}, checksum {w['sha256'][:12]}.")
    lines.append(f"The newest of its sources is dated {m['data_date']}.")
    return lines


def differences(one: Path, two: Path) -> list[str]:
    """The names of the records that are not the same in two packs, leaving out the pack version and the build record,
    which say when each was made; empty when the same build made both (DMT-1)."""
    with Pack(one, check_app=False) as a, Pack(two, check_app=False) as b:
        def check(p, key):   # a record's stored length and check number, not where it is
            return tuple(p.directory[key][1:]) if key in p.directory else None

        out = [k for k in sorted(set(a.directory) | set(b.directory)) if k != "manifest" and check(a, k) != check(b, k)]
        told = [{k: v for k, v in p.manifest.items() if k not in ("version", "build")} for p in (a, b)]
        return out + ([] if told[0] == told[1] else ["manifest"])


def older_world(paths: dict[str, Path]) -> str | None:
    """A warning when the World pack a regional pack would be matched with is in an older format than is written now."""
    from mapcore.packs.pack import FORMAT, read_format
    from mapcore.packs.source import FileSource

    path = paths.get("world-pack")
    if path is None or not Path(path).is_file():
        return None
    source = FileSource(path)
    try:
        number = read_format(source)
    finally:
        source.close()
    if number is None or number >= FORMAT:
        return None
    return (f"Warning: the World pack this pack is matched with, {path}, is in format {number}, and packs are now "
            f"written in format {FORMAT}. The build works, but build the World pack again first if you can.")
