"""Every control with an Alt key gives the key to screen readers (P5-T13ae; ACC-1, ACC-7; checklist 14.8).

NVDA said none of the bookmark manager's Alt keys, though they worked: the buttons that can be unavailable use
TobyMap's own accessible (desktop/unavailable_button.py), and Qt's QAccessibleWidget it is built on gives no access
key, where Qt's own button gives "Alt+O" from the "&" in "&Open list". UI Automation passes it to NVDA, which says
"Open list button, Alt+O". Each dialog is opened here, and every button and check box whose words
mark a letter with "&" is asked for its key, as NVDA asks.
"""
import re

import pytest
from PySide6.QtGui import QAccessible, QKeySequence
from PySide6.QtWidgets import QAbstractButton, QApplication, QDialog

from desktop.announcer import RecordingAnnouncer
from desktop.unavailable_button import UnavailableButton, UnavailableCheckBox, access_key
from desktop.window import MainWindow
from mapcore.session import MapSession
from desktop.sounds import RecordingSounds

HAMPSHIRE = {"lat": 51.06, "lon": -1.31, "zoom_m": 25000, "step_m": 1000}
DIALOGS = ["bookmark.manager_open", "bookmark.list_open", "bookmark.open", "views.open", "layers.open",
           "settings.open", "search.open", "query.open", "history.list", "goto.coordinates", "packs.manager_open"]


@pytest.fixture
def window(qtbot, test_pack, tmp_path):
    session = MapSession(packs=[test_pack], saved_state=dict(HAMPSHIRE))
    b = session.bookmarks
    b.add(0, "Winchester", 51.06, -1.31)
    b.new_list("Holidays")
    b.use(0)
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    return w


def alt(letter: str) -> str:
    """Alt with the letter as Qt writes it for the system: "Alt+O" on Windows, "⌥O" on a Mac."""
    return QKeySequence(f"Alt+{letter}").toString(QKeySequence.SequenceFormat.NativeText)


def marked(text: str) -> str:
    """The letter "&" marks in a control's words, or ""."""
    match = re.search(r"&([^&])", text.replace("&&", ""))
    return match.group(1).upper() if match else ""


def keys_said(dialog) -> list[tuple[str, str, str]]:
    """(the control's words, the letter marked, the key its accessible gives) for each marked control."""
    out = []
    for w in dialog.findChildren(QAbstractButton):
        if marked(w.text()):
            out.append((w.text(), marked(w.text()),
                        QAccessible.queryAccessibleInterface(w).text(QAccessible.Text.Accelerator)))
    # A labelled box, such as the bookmark list dialog's "&Other list", is left out: Qt's combo box gives screen
    # readers its own key, "Down", for Alt+Down, which opens it. Alt+O still reaches it.
    return out


def test_an_unavailable_button_and_check_box_give_their_alt_key_as_qts_own_do(qtbot):
    assert access_key("&Open list") == alt("O") and access_key("Save to a &file") == alt("F")
    assert access_key("Fish && chips") == "" and access_key("OK") == ""
    for control in (UnavailableButton("&Open list"), UnavailableCheckBox("&Open list")):
        assert QAccessible.queryAccessibleInterface(control).text(QAccessible.Text.Accelerator) == alt("O")
        assert QAccessible.queryAccessibleInterface(control).text(QAccessible.Text.Name) == "Open list"
        control.set_available(False)   # still said while unavailable, as Tab still reaches it
        assert QAccessible.queryAccessibleInterface(control).text(QAccessible.Text.Accelerator) == alt("O")


def test_every_dialogs_marked_controls_give_their_alt_key(window):
    checked = {}
    for command in DIALOGS:
        window.dispatch(command)
        QApplication.processEvents()
        boxes = [d for d in window.findChildren(QDialog) if d.isVisible()]
        for box in boxes:
            said = keys_said(box)
            wrong = [(text, alt(letter), key) for text, letter, key in said if key != alt(letter)]
            assert not wrong, (command, wrong)
            checked[command] = checked.get(command, 0) + len(said)
        for box in reversed(boxes):
            box.reject()
            QApplication.processEvents()
    # The bookmark dialogs, where the PO heard none, have their keys: Open list to Load a file, and the list dialog's.
    assert checked["bookmark.manager_open"] >= 9 and checked["bookmark.list_open"] >= 3
