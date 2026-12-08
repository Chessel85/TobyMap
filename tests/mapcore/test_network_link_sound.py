"""Hearing each link from its direction (P5-T2j; DP270, DP276, SON-2, SON-3, SON-6; roadRoaming.md 5.4).

Right and Left at a junction play a short tone from the chosen link's direction, then its words in the spatial voice
from the same place, as Hear its direction does. The direction is measured from the way you faced on arrival, as the
words are, so each link's words move round you. The tone is an earcon of its own, switchable in Settings; muted, the
screen reader says the words.

On the made-up network town's west test pack, at the junction of Ash, Beech and Cedar Road, arrived facing Beech
Road at 45 degrees: Cedar Road leaves at 135, to the right, and Ash Road at 270, behind on the left.
"""
from __future__ import annotations

import pytest

from mapcore.describe import earcon_list

from tests.mapcore.test_network_choices import _at_ash_beech_cedar, town  # noqa: F401  (the fixture)


def _speech(r):
    return [a["text"] for a in r.announcements if a["channel"] == "speech"]


def test_the_earcon_is_in_the_list_for_settings():
    e = next(e for e in earcon_list() if e["event"] == "network_link")
    assert e["file"] == "network-link.wav" and e["label"] == "Link's direction"


def test_right_plays_the_tone_then_the_words_in_the_spatial_voice(town):
    _at_ash_beech_cedar(town)
    r = town.run("move.east")                  # Cedar Road, 90 degrees right of the way you arrived
    assert [s["sound"] for s in r.sounds] == ["network_link"]
    tone = r.sounds[0]
    assert tone["relative_deg"] == pytest.approx(90, abs=1) and tone["pan"] == pytest.approx(1.0, abs=0.01)
    voice = r.voice
    assert voice["text"] == "Right, Cedar Road, 280 metres, to a dead end."
    assert voice["after"] is True               # the words wait for the tone
    assert voice["placed"]["relative_deg"] == pytest.approx(tone["relative_deg"])
    assert r.label == voice["text"]             # kept for Repeat, and Braille on the desktop
    assert _speech(r) == []                     # not said twice


def test_the_direction_is_from_the_way_you_arrived_not_the_way_you_now_face(town):
    _at_ash_beech_cedar(town)
    town.run("move.east")                       # now facing Cedar Road
    r = town.run("move.east")                   # Ash Road, 270: 225 from the arrival, behind on the left
    tone = r.sounds[0]
    assert tone["relative_deg"] == pytest.approx(225, abs=1) and tone["pan"] < 0 and tone["behind"]
    assert r.voice["placed"]["pan"] == pytest.approx(tone["pan"])


def test_the_tone_can_be_switched_off_and_the_words_are_still_said(town):
    town.run("settings.set", field="earcon_on_network_link", value=False)
    _at_ash_beech_cedar(town)
    r = town.run("move.east")
    assert r.sounds == [] and r.voice["text"] == "Right, Cedar Road, 280 metres, to a dead end."


def test_its_own_volume_goes_with_it(town):
    _at_ash_beech_cedar(town)
    full = town.run("move.east").sounds[0]["gain"]
    town.run("settings.set", field="earcon_volume_network_link", value=50)
    town.run("move.west")
    assert town.run("move.east").sounds[0]["gain"] == pytest.approx(full * 0.5)


def test_muted_the_screen_reader_says_the_words(town):
    _at_ash_beech_cedar(town)
    town.press("Ctrl+M")
    r = town.run("move.east")
    assert r.sounds == [] and r.voice is None
    assert _speech(r) == ["Right, Cedar Road, 280 metres, to a dead end."]


def test_also_speak_spatial_labels_gives_the_words_to_the_screen_reader_too(town):
    town.run("settings.set", field="voice_also_speak", value=True)
    _at_ash_beech_cedar(town)
    r = town.run("move.east")
    assert r.voice is not None and _speech(r) == ["Right, Cedar Road, 280 metres, to a dead end."]


def test_repeat_says_the_last_link(town):
    _at_ash_beech_cedar(town)
    town.run("move.east")
    assert _speech(town.run("speech.repeat")) == ["Right, Cedar Road, 280 metres, to a dead end."]
