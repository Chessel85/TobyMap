"""The test packs kept between test runs (P6-T60).

Building the test packs took about 57 of the 150 seconds of tests/mapcore, and most changes cannot alter them. Each
built pack is kept, with its working folder, in .kept_test_packs at the top of the repository (not in git), named by
the pack and a fingerprint of the content of everything that can change it. It is used again while the fingerprint is
the same.

The fingerprint covers all of mapdata's code and settings, tests/samples, the files the pack's settings name, and the
mapcore modules the build uses with the YAML files they read. Those modules are found from the imports, inside
functions too, so there is no list to keep up to date. mapcore/session.py must stay out of it, or nearly every change
would build the packs again: tests/test_kept_packs.py holds that.

TOBYMAP_TEST_PACKS=build builds every pack afresh, and neither uses nor keeps any.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import os
import re
import shutil
import sys
import time
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEPT = ROOT / ".kept_test_packs"
SETTING = "TOBYMAP_TEST_PACKS"
START = "mapdata.pipeline.build"
# It opens a finished pack in a session to time its drawing, and builds nothing.
LEFT_OUT = {"mapdata.pipeline.tune_scales"}
# An older pack goes when it has not been used for this long, so one in use by another run is left alone.
OLD_AFTER_S = 3600


def _module_file(root: Path, name: str) -> Path | None:
    base = root.joinpath(*name.split("."))
    for path in (base.with_suffix(".py"), base / "__init__.py"):
        if path.is_file():
            return path
    return None


@lru_cache(maxsize=1000)
def _read(package: tuple[str, ...], code: bytes) -> tuple[frozenset[str], frozenset[str], bool]:
    """(every module the code imports, wherever in it, every string in it on one line, and whether it makes the name
    of a YAML file as it runs). package is the package the code is in."""
    imported: set[str] = set()
    strings: set[str] = set()
    made = False
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[:len(package) - node.level + 1] if node.level else ()
            source = ".".join([*base, *([node.module] if node.module else [])])
            imported.add(source)
            imported.update(f"{source}.{a.name}" for a in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and "\n" not in node.value:
            strings.add(node.value)
        elif isinstance(node, ast.JoinedStr) and node.values:
            last = node.values[-1]
            made = made or isinstance(last, ast.Constant) and str(last.value).endswith(".yaml")
    return frozenset(imported), frozenset(strings), made


def _read_module(name: str, path: Path) -> tuple[frozenset[str], frozenset[str], bool]:
    parts = name.split(".")
    return _read(tuple(parts if path.name == "__init__.py" else parts[:-1]), path.read_bytes())


def _named_modules(root: Path, name: str, path: Path) -> set[str]:
    """Every mapcore or mapdata module a module imports, or names in a string, as build.STAGES does."""
    imported, strings, _ = _read_module(name, path)
    out = imported | {s for s in strings if re.fullmatch(r"(mapcore|mapdata)(\.\w+)+", s)}
    # A module's packages run before it does.
    out |= {".".join(m.split(".")[:n]) for m in out for n in range(1, m.count(".") + 1)}
    return {m for m in out if m.split(".")[0] in ("mapcore", "mapdata") and _module_file(root, m)}


@lru_cache(maxsize=8)
def modules_used(root: Path) -> dict[str, Path]:
    """The mapcore and mapdata modules a build can reach, with their files."""
    found: dict[str, Path] = {}
    waiting = [START]
    while waiting:
        name = waiting.pop()
        if name in found or name in LEFT_OUT:
            continue
        path = _module_file(root, name)
        found[name] = path
        waiting += _named_modules(root, name, path)
    return found


@lru_cache(maxsize=8)
def _files_named(root: Path) -> frozenset[Path]:
    """The YAML files of mapcore the modules name, and any other file of the repository they name by its path. A name
    made as it runs, such as f"{name}.yaml", takes in every YAML file under the folder of its module."""
    by_name: dict[str, list[Path]] = {}
    for path in (root / "mapcore").rglob("*.yaml"):
        by_name.setdefault(path.name, []).append(path)
    out: set[Path] = set()
    for name, module in modules_used(root).items():
        _, strings, made = _read_module(name, module)
        if made and name.startswith("mapcore."):
            out.update(module.parent.rglob("*.yaml"))
        for text in strings:
            out.update(by_name.get(text, ()))
            out.update(_repository_file(root, text))
    return frozenset(out)


def _repository_file(root: Path, text: str) -> list[Path]:
    if "/" not in text or "\n" in text or len(text) > 200 or not re.match(r"\w", text):
        return []
    path = root / text
    return [path] if path.is_file() else []


def _strings(value) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []


def _under(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


def inputs(name: str, config_dir: Path, root: Path = ROOT) -> dict[str, Path]:
    """Every file that can change the pack, by the name it has in the fingerprint."""
    import yaml

    config = root / "mapdata" / "config"
    files = {p for p in _under(root / "mapdata") if config not in p.parents}
    files -= {_module_file(root, m) for m in LEFT_OUT}
    files |= set(modules_used(root).values()) | _files_named(root)
    files |= set(_under(root / "tests" / "samples")) | {root / "version.txt"}
    settings = yaml.safe_load((config_dir / "packs" / f"{name}.yaml").read_text(encoding="utf-8"))
    files |= {p for s in _strings(settings) for p in _repository_file(root, s)}
    out = {p.relative_to(root).as_posix(): p for p in files if config not in p.parents}
    out.update({f"mapdata/config/{p.relative_to(config_dir).as_posix()}": p
                for p in _under(config_dir) if p.name != "paths.yaml"})
    return out


@lru_cache(maxsize=None)
def _file_print(path: Path) -> str:
    # Files are read once in a run: what the run imported is what it builds with.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def surroundings() -> list[str]:
    """What besides files can change a pack: Python, the libraries, and the settings conftest.py gives the build."""
    libraries = sorted(f"{d.name} {d.version}" for d in importlib.metadata.distributions())
    return [sys.version, sys.platform, *libraries,
            *(f"{k}={os.environ.get(k)}" for k in ("SOURCE_DATE_EPOCH", "TOBYMAP_CATALOGUE"))]


def fingerprint(name: str, config_dir: Path, matched_with: str = "", root: Path = ROOT) -> str:
    """matched_with is the fingerprint of the pack a regional pack is matched with."""
    h = hashlib.sha256()
    for line in (name, matched_with, _file_print(Path(__file__)), *surroundings()):
        h.update(f"{line}\n".encode())
    for key, path in sorted(inputs(name, config_dir, root).items()):
        h.update(f"{key} {_file_print(path)}\n".encode())
    return h.hexdigest()


def pack_in(data: Path, name: str) -> Path:
    return data / "tobymap" / "output" / name / f"{name}.pack"


def _sound(pack: Path) -> bool:
    """Whether a kept pack is there and still what was built, so a test that spoiled one does not spoil later runs."""
    beside = pack.with_name(pack.name + ".sha256")
    return (pack.is_file() and beside.is_file()
            and beside.read_text(encoding="ascii").split()[0] == hashlib.sha256(pack.read_bytes()).hexdigest())


def _delete_old(kept: Path, label: str, now: float) -> None:
    """Delete this pack's folders of other fingerprints, and half-made ones, when not used for an hour."""
    for folder in kept.iterdir():
        if folder.is_dir() and re.fullmatch(re.escape(label) + r" [0-9a-f]{16}( .*)?", folder.name):
            try:
                if now - folder.stat().st_mtime > OLD_AFTER_S:
                    shutil.rmtree(folder, ignore_errors=True)
            except OSError:
                pass   # another run has just deleted or renamed it


def get(name: str, print_: str, build, kept: Path = KEPT, label: str | None = None) -> tuple[Path, bool]:
    """(the pack, whether it was built now). build(data) builds it into a data folder, which must be there. label
    tells apart two packs of one name with different settings."""
    label = label or name
    final = kept / f"{label} {print_[:16]}"
    if _sound(pack_in(final, name)):
        os.utime(final)
        return pack_in(final, name), False
    part = kept / f"{final.name} part {os.getpid()} {time.time_ns()}"
    part.mkdir(parents=True)
    try:
        build(part)
    except BaseException:
        shutil.rmtree(part, ignore_errors=True)
        raise
    if final.exists() and not _sound(pack_in(final, name)):
        shutil.rmtree(final, ignore_errors=True)
    folder = part
    for _ in range(20):   # Windows refuses for a moment while a virus checker reads the new files
        try:
            part.rename(final)
            folder = final
            break
        except OSError:
            if _sound(pack_in(final, name)):   # another run finished the same pack first, so this one is not kept
                break
            time.sleep(0.1)
    os.utime(folder)
    _delete_old(kept, label, time.time())
    return pack_in(folder, name), True
