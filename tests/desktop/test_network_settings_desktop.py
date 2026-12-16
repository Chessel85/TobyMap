"""The Network tab of Settings on the desktop (P5-T13s, P5-T13t; NAV-6, ACC-7): the kinds of stop in a group under
"Stop at points of interest", unavailable while it is off but still in the Tab order, as the earcons' controls are,
and "Stop beside the road at" with a check box for each point layer of the packs open. No window is shown on screen
(offscreen) and no sound device is opened."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QGroupBox

from desktop.announcer import RecordingAnnouncer
from desktop.dialogs import LayerChecks
from desktop.sounds import RecordingSounds
from desktop.unavailable_button import UnavailableCheckBox
from desktop.window import MainWindow
from mapcore.session import MapSession
from tests.desktop.test_earcons_desktop import open_settings
from tests.mapcore.test_network_choices import TOWN

KINDS = ("network_stop_bus_stop", "network_stop_crossing", "network_stop_level_crossing", "network_stop_station",
         "network_stop_bridge", "network_stop_tunnel")


@pytest.fixture
def window(qtbot, test_network_pack, tmp_path):
    session = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    w = MainWindow(session=session, announcer=RecordingAnnouncer(), sounds=RecordingSounds(), data_folder=tmp_path)
    qtbot.addWidget(w)
    w.show()
    yield w
    w.close()


def _unavailable(control) -> bool:
    return QAccessible.queryAccessibleInterface(control).state().disabled


def test_the_kinds_of_stop_are_in_a_group_unavailable_while_stopping_is_off(window):
    dialog = open_settings(window)
    switch = dialog.controls["network_stop"]
    assert not switch.isChecked()
    kinds = [dialog.controls[k] for k in KINDS]
    group = kinds[0].parentWidget()
    assert isinstance(group, QGroupBox) and group.title() == "Stop on the road at"
    for check in kinds:
        assert isinstance(check, UnavailableCheckBox) and check.parentWidget() is group
        assert check.isEnabled() and check.focusPolicy() & Qt.FocusPolicy.TabFocus   # still reached by Tab
        assert not check.available and _unavailable(check)
        state = QAccessible.queryAccessibleInterface(check).state()
        assert state.checkable and state.checked
    dialog.cancel_button.click()


def test_space_on_an_unavailable_kind_does_nothing_and_ticking_the_switch_makes_it_available(window):
    dialog = open_settings(window)
    bus = dialog.controls["network_stop_bus_stop"]
    bus.setFocus()
    QTest.keyClick(bus, Qt.Key.Key_Space)
    bus.click()
    assert bus.isChecked()
    dialog.controls["network_stop"].setChecked(True)
    assert bus.available and not _unavailable(bus)
    QTest.keyClick(bus, Qt.Key.Key_Space)
    assert not bus.isChecked()
    dialog.ok_button.click()
    assert window.session.settings["network_stop"] is True
    assert window.session.settings["network_stop_bus_stop"] is False


def test_stop_beside_the_road_has_a_check_box_for_each_point_layer_kept_on_ok(window):
    window.session.run("settings.set", field="network_stop_beside", value=["a-layer-of-a-pack-not-open"])
    dialog = open_settings(window)
    beside = dialog.controls["network_stop_beside"]
    assert isinstance(beside, LayerChecks) and beside.title() == "Stop beside the road at"
    assert "street-furniture" in beside.checks and "bookmarks" not in beside.checks
    furniture = beside.checks["street-furniture"]
    assert furniture.text() == "Post boxes, benches and bins"
    assert not furniture.isChecked() and not furniture.available   # stopping is off
    dialog.controls["network_stop"].setChecked(True)
    QTest.keyClick(furniture, Qt.Key.Key_Space)
    assert furniture.isChecked()
    dialog.ok_button.click()
    assert window.session.settings["network_stop_beside"] == ["a-layer-of-a-pack-not-open", "street-furniture"]
