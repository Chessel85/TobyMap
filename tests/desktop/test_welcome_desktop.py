"""The welcome in the desktop window (P6-T115): the real boxes, off the screen. No browser is opened."""
import pytest
from PySide6.QtWidgets import QMessageBox

from desktop.dialogs import ConfirmBox
from tests.desktop.test_pack_manager_desktop import Internet, catalogue, make_window, pack_name  # noqa: F401


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch, test_pack, pack_name):  # noqa: F811
    monkeypatch.setattr("mapcore.pack_manager.WORLD", pack_name)
    w = make_window(qtbot, tmp_path, monkeypatch, Internet({}), installed=test_pack)
    w.offer_world = True
    w.opened = []
    monkeypatch.setattr(w, "open_url", w.opened.append)
    return w


def boxes(w):
    return [d for d in w._dialogs if isinstance(d, ConfirmBox)]


def test_open_the_guide_is_first_and_opens_it(window, qtbot):
    window.handle(window.session.start())
    qtbot.waitUntil(lambda: bool(boxes(window)))
    (box,) = boxes(window)
    assert box.defaultButton() is box.ok_button and box.escapeButton() is box.cancel_button
    assert box.icon() == QMessageBox.Icon.NoIcon
    assert box.check_box.text().replace("&", "") == "Do not show this again" and not box.check_box.isChecked()
    box.ok_button.click()
    qtbot.waitUntil(lambda: not boxes(window))
    assert window.opened == ["help/getting-started.html"] and window.session.settings["offer_guide"] is True


def test_not_now_with_the_box_ticked_ends_it(window, qtbot):
    window.handle(window.session.start())
    qtbot.waitUntil(lambda: bool(boxes(window)))
    (box,) = boxes(window)
    box.check_box.setChecked(True)
    box.cancel_button.click()
    qtbot.waitUntil(lambda: not boxes(window))
    assert window.opened == [] and window.session.settings["offer_guide"] is False
    window.handle(window.session.start())
    qtbot.wait(100)
    assert not boxes(window)


def test_it_follows_the_world_packs_question_after_either_answer(qtbot, tmp_path, monkeypatch, test_pack):
    data = test_pack.read_bytes()
    w = make_window(qtbot, tmp_path, monkeypatch, Internet({}))
    w.offer_world = True
    w.pack_opener = Internet({w.session.defaults["packs"]["catalogue_url_desktop"]:
                              catalogue(data, "world", size=len(data))})
    w.handle(w.session.start())
    qtbot.waitUntil(lambda: bool(boxes(w)), timeout=10000)
    (first,) = boxes(w)
    assert first.ok_button.text().replace("&", "") == "Download" and first.check_box is None
    first.cancel_button.click()
    qtbot.waitUntil(lambda: bool(boxes(w)) and boxes(w) != [first])
    (second,) = boxes(w)
    assert second.ok_button.text().replace("&", "") == "Open the guide"
    second.cancel_button.click()
    qtbot.waitUntil(lambda: not boxes(w))
