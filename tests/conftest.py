"""Shared test set-up.

Rules this file enforces (architecture 3.5):

1. No window ever opens: QT_QPA_PLATFORM is forced to "offscreen" before
   anything imports PySide6.
2. No network connection is opened: sockets are blocked, except for the local
   web server the browser tests start (tests/web has its own conftest).
3. No audio device is opened: audio backends take a stand-in engine. There are
   none yet; the guard is added with the first backend.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Every pack built in the tests is written at one time, with no published packs looked up, so the same build gives the
# same bytes and opens no connection (mapdata/pipeline/record.py).
os.environ["SOURCE_DATE_EPOCH"] = "1798027200"   # 23 December 2026, 12:00 UTC
os.environ["TOBYMAP_CATALOGUE"] = "none"

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


import pytest  # noqa: E402


def _build_into(data: Path, name: str, config_dir: Path | None = None) -> Path:
    from mapdata.paths import CONFIG_DIR, DataFolders
    from mapdata.pipeline.build import build
    from mapdata.pipeline.switch import Switch
    from tests import kept_packs

    lines: list[str] = []
    switch = Switch(data.parent / "no switch here.txt")  # never the data manager's own continue.txt
    assert build(name, DataFolders(data, "a test"), say=lines.append, switch=switch,
                 config_dir=config_dir or CONFIG_DIR) == 0, "\n".join(lines)
    return kept_packs.pack_in(data, name)


def _build_pack(tmp_path_factory, name: str, config_dir: Path | None = None) -> Path:
    """A pack built afresh, whatever is kept."""
    return _build_into(tmp_path_factory.mktemp("data"), name, config_dir)


_built_now: set[Path] = set()   # the packs of the fixtures below built in this run, not kept from an earlier one


def _kept_pack(tmp_path_factory, name: str, config_dir: Path | None = None, label: str | None = None,
               matched_with: str = "", prints_config: Path | None = None) -> Path:
    """The pack kept from an earlier run if nothing that can change it has changed, else built and kept (P6-T60).
    prints_config: the settings folder to work the fingerprint out from, when it is not the one built from."""
    from mapdata.paths import CONFIG_DIR
    from tests import kept_packs

    if os.environ.get(kept_packs.SETTING) == "build":
        path, now = _build_pack(tmp_path_factory, name, config_dir), True
    else:
        print_ = kept_packs.fingerprint(name, prints_config or config_dir or CONFIG_DIR, matched_with)
        path, now = kept_packs.get(name, print_, lambda data: _build_into(data, name, config_dir), label=label)
    if now:
        _built_now.add(path)
    return path


@pytest.fixture(scope="session")
def test_pack(tmp_path_factory) -> Path:
    """The test pack, built from the samples in tests/samples (architecture 11.1) and kept between runs (P6-T60),
    as are the packs below."""
    return _kept_pack(tmp_path_factory, "test")


@pytest.fixture(scope="session")
def continents_pack(tmp_path_factory) -> Path:
    """The test pack with the continents stage, for the world tree (P3-T9a). The plain
    test pack has no continents, and adding them changed 88 other tests."""
    return _kept_pack(tmp_path_factory, "test-continents")


@pytest.fixture(scope="session")
def test_network_pack(tmp_path_factory) -> Path:
    """The network test pack, test-network (P5-T1i, design docs/plan/p5-t1-design.md 9.3): the made-up network
    town's west sample box, built in about a second."""
    return _kept_pack(tmp_path_factory, "test-network")


@pytest.fixture(scope="session")
def test_network_east_pack(tmp_path_factory) -> Path:
    """test-network's twin, the network town's east sample box (P5-T1i)."""
    return _kept_pack(tmp_path_factory, "test-network-east")


@pytest.fixture(scope="session")
def test_network_main_pack(tmp_path_factory) -> Path:
    """The main roads network test pack, test-network-main (P5-T2n): a world pack of the network town holding only
    its primary, tertiary and unclassified roads, so Long Road goes on beyond the west pack's edge."""
    return _kept_pack(tmp_path_factory, "test-network-main")


@pytest.fixture(scope="session")
def test_network_primary_pack(tmp_path_factory) -> Path:
    """test-network-main built with only the primary roads (P5-T2n): beyond the west pack's edge only the Bypass's
    roads network is there, so Long Road, a tertiary road, stops at the edge of the street detail. Its settings are
    read from a copy of mapdata/config with the pack's road classes changed."""
    import shutil

    from mapdata.paths import CONFIG_DIR

    config = tmp_path_factory.mktemp("config") / "config"
    shutil.copytree(CONFIG_DIR, config, ignore=shutil.ignore_patterns("paths.yaml", "__pycache__"))
    pack = config / "packs" / "test-network-main.yaml"
    text = pack.read_text(encoding="utf-8")
    assert "[primary, tertiary, unclassified]" in text
    pack.write_text(text.replace("[primary, tertiary, unclassified]", "[primary]"), encoding="utf-8")
    return _kept_pack(tmp_path_factory, "test-network-main", config, label="test-network-primary")


@pytest.fixture(scope="session")
def test_borders_pack(tmp_path_factory) -> Path:
    """The borders test pack, test-borders (P5-T2l): Hampshire's east border with its real tripoints, from the
    Hampshire and Wiltshire sample, for network mode on borders."""
    return _kept_pack(tmp_path_factory, "test-borders")


def _config_matched_with(tmp_path_factory, world_pack: Path) -> Path:
    """A copy of mapdata/config in which the world-pack source is the given pack."""
    import shutil

    import yaml

    from mapdata.paths import CONFIG_DIR

    config = tmp_path_factory.mktemp("config") / "config"
    shutil.copytree(CONFIG_DIR, config, ignore=shutil.ignore_patterns("paths.yaml", "__pycache__"))
    sources = yaml.safe_load((config / "sources.yaml").read_text(encoding="utf-8"))
    world = sources["sources"]["world-pack"]
    world.pop("find", None)
    world["repo"] = str(world_pack)   # an absolute path: the repository's folder joined to it is the path itself
    (config / "sources.yaml").write_text(yaml.safe_dump(sources, allow_unicode=True, sort_keys=False),
                                         encoding="utf-8")
    return config


@pytest.fixture(scope="session")
def test_region_pack(tmp_path_factory, test_pack) -> Path:
    """The regional test pack, test-region (P4-T1, design 5.4), built from the samples, after the test pack. Its
    settings are read from a copy of mapdata/config in which the world-pack source is the test pack, so its match
    stage (P4-T1h) gives features the test pack's identifiers. The copy names the test pack by its path, which says
    nothing of its content, so the fingerprint is worked out from mapdata/config and the test pack's fingerprint."""
    from mapdata.paths import CONFIG_DIR
    from tests import kept_packs

    return _kept_pack(tmp_path_factory, "test-region", _config_matched_with(tmp_path_factory, test_pack),
                      matched_with=kept_packs.fingerprint("test", CONFIG_DIR), prints_config=CONFIG_DIR)


@pytest.fixture(scope="session")
def fresh_test_pack(tmp_path_factory, test_pack) -> Path:
    """The test pack built in this run, for the tests of the build itself: a kept one has the commit of the day it
    was built (mapdata/pipeline/record.py)."""
    return test_pack if test_pack in _built_now else _build_pack(tmp_path_factory, "test")


@pytest.fixture(scope="session")
def fresh_region_pack(tmp_path_factory, fresh_test_pack, test_pack, test_region_pack) -> Path:
    """The regional test pack built in this run and matched with fresh_test_pack."""
    if fresh_test_pack == test_pack and test_region_pack in _built_now:
        return test_region_pack
    return _build_pack(tmp_path_factory, "test-region", _config_matched_with(tmp_path_factory, fresh_test_pack))


@pytest.fixture(scope="session")
def fresh_network_pack(tmp_path_factory, test_network_pack) -> Path:
    """The network test pack built in this run."""
    return test_network_pack if test_network_pack in _built_now else _build_pack(tmp_path_factory, "test-network")


@pytest.fixture
def subgroups_open(monkeypatch):
    """Every subgroup of the Information panel open, so its items are listed: for tests of what the lists hold, as one
    of more than 25 items lists nothing while it is closed (P6-T104; tests/mapcore/test_subgroups_open.py)."""
    from mapcore.session import MapSession

    monkeypatch.setattr(MapSession, "_subgroup_open", lambda self, gid, heading, total: True)


@pytest.fixture
def replace_in_core(monkeypatch):
    """replace_in_core(name, value): a constant of the core replaced in every module that has it, until the test ends
    (P6-T64). A module that imports a constant has its own copy, so replacing it in one place, such as mapcore.session,
    could leave the code that uses it as it was, and the test would pass without testing anything."""
    def replace(name: str, value) -> None:
        import mapcore.session  # noqa: F401  (it brings in every part of the core that uses these)

        having = [m for k, m in list(sys.modules.items()) if k.startswith("mapcore.") and name in vars(m)]
        assert having, f"No module of the core has {name}."
        for module in having:
            monkeypatch.setattr(module, name, value)
    return replace
