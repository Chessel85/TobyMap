"""Network mode on the desktop's map (P5-T2p; VIS-1): the junction ringed and the chosen link drawn in the
highlight colour, where the core put them."""
import pytest
from PySide6.QtGui import QImage, QPainter

from desktop.map_widget import paint_scene
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, _on


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def test_the_junction_and_the_chosen_link_are_painted(qtbot, town):
    k = _link(town, "Beech Road")
    _on(town, k, 0)
    town.run("network.toggle")
    scene = town.scene(400, 300)
    scene["cross"] = scene["heading"] = None
    x, y = scene["network"]["junction"]
    image = QImage(400, 300, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    paint_scene(painter, scene)
    painter.end()
    st = scene["network"]["style"]
    assert image.pixelColor(round(x), round(y)).name() == st["fill"]
    # A point of the link a little way along it is painted in the highlight outline colour.
    xy = scene["network"]["link"]
    mid = len(xy) // 4
    assert image.pixelColor(round(float(xy[2 * mid])), round(float(xy[2 * mid + 1]))).name() == st["stroke"]
