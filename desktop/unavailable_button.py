"""Controls that can be unavailable yet stay in the Tab order (P4-T14g, P4-T17p; ACC-7).

Qt skips a disabled control when tabbing, so a screen reader user never learns the
control is there. These controls stay enabled for Qt, so Tab still reaches them, but
while one is unavailable:

* screen readers are told it is disabled, so NVDA says "unavailable" with its name;
* input does nothing and says nothing: pressing a button by Space, Enter, the mouse or
  a screen reader's default action, ticking a check box the same ways, or keys, the wheel
  and the mouse on a number box or a text box, which keep their value;
* it is drawn in the greyed text of a disabled control.

The kinds are UnavailableButton, UnavailableCheckBox (P5-T13s), UnavailableNumberBox and
UnavailableLineEdit. All use
the one UnavailableMixin and the one accessible, given by a factory, as in
desktop/panel_tree.py and desktop/map_widget.py. Its state is Qt's own for the control,
with "disabled" added while it is unavailable, and its name is the control's accessible
name. When a control becomes available or unavailable, screen readers are sent the change.
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible, QAccessibleActionInterface, QAccessibleStateChangeEvent, QKeySequence, QPalette
from PySide6.QtWidgets import QAccessibleWidget, QCheckBox, QLineEdit, QPushButton, QSpinBox

_GREYED_ROLES = (QPalette.ColorRole.ButtonText, QPalette.ColorRole.Text, QPalette.ColorRole.WindowText)


class HomeEnd:
    """In a number box, Home sets the largest value, as Home is above End on the keyboard, and End
    the smallest (P2-T17m, the PO's note on desktop checklist 12.4). A plain spin box moved the
    text cursor instead."""

    def keyPressEvent(self, event):
        if event.modifiers() == Qt.KeyboardModifier.NoModifier and event.key() in (Qt.Key.Key_Home, Qt.Key.Key_End):
            self.setValue(self.maximum() if event.key() == Qt.Key.Key_Home else self.minimum())
            self.selectAll()
            return
        super().keyPressEvent(event)


class UnavailableMixin:
    """`available` and `set_available`, for any widget class. Put it first in the bases."""

    available = True

    def _unavailable_changed(self) -> None:
        """For a kind of control to add its own changes (read-only, for a text box)."""

    def set_available(self, available: bool) -> None:
        available = bool(available)
        if available == self.available:
            return
        self.available = available
        if available:
            self.setPalette(QPalette())   # back to the palette it inherits
        else:
            palette = self.palette()
            for role in _GREYED_ROLES:
                grey = palette.color(QPalette.ColorGroup.Disabled, role)
                for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
                    palette.setColor(group, role, grey)
            self.setPalette(palette)
        self._unavailable_changed()
        if QAccessible.isActive():
            changed = QAccessible.State()
            changed.disabled = True
            QAccessible.updateAccessibility(QAccessibleStateChangeEvent(self, changed))


class UnavailableButton(UnavailableMixin, QPushButton):
    """A push button with `set_available`. Connect with `on_press`, which runs only while it is available."""

    def __init__(self, text: str = "", parent=None):
        install_accessible_factory()
        super().__init__(text, parent)

    def on_press(self, handler) -> None:
        self.clicked.connect(lambda _checked=False: handler() if self.available else None)


class UnavailableCheckBox(UnavailableMixin, QCheckBox):
    """A check box with `set_available` (P5-T13s): while unavailable, Space, the mouse and a screen reader's toggle
    leave it as it is. `setChecked` from the program still works."""

    def __init__(self, text: str = "", parent=None):
        install_accessible_factory()
        super().__init__(text, parent)

    def nextCheckState(self):
        if self.available:
            super().nextCheckState()


class UnavailableNumberBox(UnavailableMixin, HomeEnd, QSpinBox):
    """A whole-number box that, while unavailable, keeps its value: keys, the wheel, the mouse
    and typing change nothing. `setValue` from the program still works."""

    def __init__(self, parent=None):
        install_accessible_factory()
        super().__init__(parent)

    def _unavailable_changed(self) -> None:
        self.lineEdit().setReadOnly(not self.available)

    def keyPressEvent(self, event):
        if self.available:
            super().keyPressEvent(event)
        else:
            event.ignore()

    def wheelEvent(self, event):
        if self.available:
            super().wheelEvent(event)
        else:
            event.ignore()

    def mousePressEvent(self, event):
        if self.available:
            super().mousePressEvent(event)
        else:
            event.ignore()

    def stepBy(self, steps):
        if self.available:
            super().stepBy(steps)


class UnavailableLineEdit(UnavailableMixin, QLineEdit):
    """A text box that, while unavailable, cannot be edited but can still be read and reached."""

    def __init__(self, text: str = "", parent=None):
        install_accessible_factory()
        super().__init__(text, parent)

    def _unavailable_changed(self) -> None:
        self.setReadOnly(not self.available)


def access_key(text: str) -> str:
    """The Alt key a control's "&" marks, as Qt's own button and check box give it to screen readers, "Alt+O" for
    "&Open list"; "" for none. UI Automation passes it to NVDA as the access key, which NVDA says after the
    control's role: "Open list button, Alt+O" (P5-T13ae). QAccessibleWidget, which UnavailableAccessible is built
    on, gives none, so the buttons that can be unavailable lost their keys."""
    match = re.search(r"&([^&])", text.replace("&&", ""))
    if not match:
        return ""
    return QKeySequence(f"Alt+{match.group(1).upper()}").toString(QKeySequence.SequenceFormat.NativeText)


class UnavailableAccessible(QAccessibleWidget):
    """The control to screen readers: its usual role, disabled while it is unavailable, still focusable.
    `owner` is the unavailable control whose state this is; it differs from `widget` for a number
    box's inner text box, which is what holds the focus."""

    def __init__(self, widget, owner, role):
        super().__init__(widget, role)
        self.widget_, self.owner, self._role = widget, owner, role

    def role(self):
        return self._role

    def state(self):
        s = super().state()
        if not self.owner.available:
            s.disabled = True
        if isinstance(self.owner, QCheckBox):
            s.checkable = True
            s.checked = self.owner.isChecked()
        return s

    def text(self, kind):
        if kind == QAccessible.Text.Name:
            name = self.owner.accessibleName()
            if name:
                return name
            if isinstance(self.owner, (QPushButton, QCheckBox)):
                return self.owner.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
        if kind == QAccessible.Text.Value and isinstance(self.owner, QSpinBox):
            return self.owner.text()
        if kind == QAccessible.Text.Accelerator and isinstance(self.owner, (QPushButton, QCheckBox)):
            return access_key(self.owner.text())
        return super().text(kind)

    def actionNames(self):
        names = list(super().actionNames())
        if isinstance(self.owner, QPushButton) and self.owner.available:
            names.insert(0, QAccessibleActionInterface.pressAction())
        if isinstance(self.owner, QCheckBox) and self.owner.available:
            names.insert(0, QAccessibleActionInterface.toggleAction())
        return names

    def doAction(self, name):
        if name == QAccessibleActionInterface.pressAction() and isinstance(self.owner, QPushButton):
            if self.owner.available:
                self.owner.click()
            return
        if name == QAccessibleActionInterface.toggleAction() and isinstance(self.owner, QCheckBox):
            if self.owner.available:
                self.owner.click()
            return
        super().doAction(name)


def _accessible_factory(_key, obj):
    owner = obj
    if isinstance(obj, QLineEdit) and isinstance(obj.parent(), UnavailableNumberBox):
        owner = obj.parent()    # the text box inside a number box holds the focus
    if not isinstance(owner, UnavailableMixin):
        return None
    iface = getattr(obj, "_unavailable_accessible", None)
    if iface is None:
        if isinstance(owner, QPushButton):
            role = QAccessible.Role.Button
        elif isinstance(owner, QCheckBox):
            role = QAccessible.Role.CheckBox
        elif isinstance(owner, QSpinBox):
            role = QAccessible.Role.SpinBox if owner is obj else QAccessible.Role.EditableText
        else:
            role = QAccessible.Role.EditableText
        # Kept on the control: Python must keep the object alive while Qt uses it.
        iface = obj._unavailable_accessible = UnavailableAccessible(obj, owner, role)
    return iface


_factory_installed = False


def install_accessible_factory() -> None:
    global _factory_installed
    if not _factory_installed:
        QAccessible.installFactory(_accessible_factory)
        _factory_installed = True
