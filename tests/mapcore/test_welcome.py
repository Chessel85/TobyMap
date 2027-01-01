"""The offer of the Getting started guide as TobyMap starts (P6-T115; ACC-3, ACC-7)."""
import pytest

from mapcore.session import MapSession
from tests.mapcore.test_pack_manager import bare, entry, s, text  # noqa: F401


@pytest.fixture
def world(s, monkeypatch):  # noqa: F811
    """A session whose pack counts as the World pack."""
    monkeypatch.setattr("mapcore.pack_manager.WORLD", s.store.packs[0].manifest["name"])
    return s


def test_it_is_offered_at_start_in_these_words(world):
    assert world.start().welcome
    d = world.run("help.welcome").dialog
    assert d == {"kind": "confirm", "title": "Welcome to TobyMap",
                 "text": "The Getting started guide has ten keys to begin with, a first journey, and what the sounds "
                         "mean. Open it now? It is always in the Help menu.",
                 "ok": "Open the guide", "cancel": "Not now", "check": "Do not show this again",
                 "submit": "help.welcome_answer"}


def test_open_the_guide_opens_it_and_it_is_offered_next_time(world):
    r = world.run("help.welcome_answer", yes=True, checked=False)
    assert r.open_url == "help/getting-started.html" and not r.settings_changed
    assert world.start().welcome


@pytest.mark.parametrize("yes", [True, False])
def test_do_not_show_this_again_counts_with_either_button_and_is_kept(world, yes):
    r = world.run("help.welcome_answer", yes=yes, checked=True)
    assert bool(r.open_url) is yes and r.settings_changed
    assert not world.start().welcome and world.run("help.welcome").dialog is None
    kept = world.save()
    again = MapSession(store=world.store, settings=kept["settings"], saved_state=kept["state"])
    assert not again.start().welcome


def test_one_question_at_a_time_a_newer_pack_waits_for_the_answer(world):
    assert world.start().update_check is None
    assert world.run("help.welcome_answer").update_check["catalogue_urls"]
    world.settings.set("offer_guide", False)
    assert world.start().update_check["catalogue_urls"]


def test_with_no_world_pack_it_follows_that_question(bare):  # noqa: F811
    r = bare.start()
    assert r.world_offer and not r.welcome
    assert bare.run("packs.first_run", text=text(entry("world"))).dialog["then"] == "help.welcome"
    assert bare.run("help.welcome").dialog


def test_it_can_be_turned_on_again_in_settings(world):
    world.run("help.welcome_answer", checked=True)
    world.run("settings.set", field="offer_guide", value=True)
    assert world.start().welcome
