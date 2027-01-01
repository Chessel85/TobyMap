"""The dialogs of the desktop shell (UX section 14, ACC-7).

Every dialog has a Close, OK or Cancel button, so Escape is never needed. What
is in the settings dialog comes from the core (session.settings_schema()), so
the web version shows the same settings.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGroupBox, QFileDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QDoubleSpinBox, QLineEdit, QListView, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QTabWidget,
                               QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from desktop.keys import key_name
from desktop.panel_tree import PanelTree, set_item_available
from desktop.unavailable_button import (HomeEnd as _HomeEnd, UnavailableButton, UnavailableCheckBox)


def button_row(parent_layout, labels: list[str], default: bool = True, cls=QPushButton) -> list[QPushButton]:
    """Buttons in a row, in the order given, which is also their Tab order. A
    button with the focus takes Enter, as Space does: Cancel cancels (P2-T17b,
    ACC-7). Anywhere else in the dialog, Enter presses the first button, OK,
    unless `default` is False, as for a row with no OK. (QDialogButtonBox put
    Cancel before OK in the Tab order: PO feedback on checklist 11, second pass.) `cls` is the kind of
    button, such as UnavailableButton."""
    row = QHBoxLayout()
    row.addStretch(1)
    buttons = []
    for label in labels:
        b = cls(label)
        b.setAutoDefault(True)   # Qt's word for "takes Enter while it has the focus"
        row.addWidget(b)
        buttons.append(b)
    if default:
        buttons[0].setDefault(True)
    for a, b in zip(buttons, buttons[1:]):
        QWidget.setTabOrder(a, b)
    parent_layout.addLayout(row)
    return buttons


def with_access(label: str, letter: str | None) -> str:
    """The label with its access letter marked with "&", so Alt with the letter presses the button or reaches the
    box (P4-T17w). The letter comes from the core; the first place it is in the label is marked."""
    label = label.replace("&", "&&")
    i = label.lower().find(letter.lower()) if letter else -1
    return label if i < 0 else f"{label[:i]}&{label[i:]}"


class NumberBox(_HomeEnd, QSpinBox):
    """A number box in whole numbers."""


class DecimalBox(_HomeEnd, QDoubleSpinBox):
    """A number box whose setting has a step with a fraction, such as the beacon's 0.5 seconds. A
    whole number box showed 0 for 0.5 and could not be set to it (P2-T17m)."""

class TextDialog(QDialog):
    """A read-only text with a Close button, so Escape is never needed (ACC-7)."""

    def __init__(self, parent, title: str, text: str, close_label: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        self.text = QPlainTextEdit(text)
        self.text.setReadOnly(True)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByKeyboard
                                          | Qt.TextInteractionFlag.TextSelectableByMouse)
        self.text.setTabChangesFocus(True)
        self.text.setAccessibleName(title)
        # One line of text, one line on screen, so the screen reader moves a line
        # at a time (PO feedback on checklist 2, second pass).
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.text)
        buttons = QDialogButtonBox()
        self.close_button = buttons.addButton(close_label, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(720, 460)
        self.text.setFocus()


class ListDialog(QDialog):
    """A list of lines, one per item, with a Close button: the location history (NAV-10). With `ok_label`, a
    button before it, such as Save to a file's Save (P4-T17w); `list_name` is the list's own name, the title if
    not given."""

    def __init__(self, parent, title: str, lines: list[str], close_label: str, ok_label: str | None = None,
                 list_name: str | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.addItems(lines)
        self.list.setAccessibleName(title if list_name is None else list_name)
        if lines:
            self.list.setCurrentRow(0)
        layout.addWidget(self.list)
        buttons = QDialogButtonBox()
        self.ok_button = buttons.addButton(ok_label, QDialogButtonBox.ButtonRole.AcceptRole) if ok_label else None
        self.close_button = buttons.addButton(close_label, QDialogButtonBox.ButtonRole.RejectRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(560, 420)
        self.list.setFocus()


class HistoryDialog(ListDialog):
    """The location history, newest first, opened on where you are now. Enter on a place goes
    there (NAV-10, DP158); if the core refuses, it says why and the list stays open. A Help line
    above the list says what Enter does."""

    def __init__(self, parent, title: str, lines: list[str], close_label: str, help_text: str, go, speak=None,
                 current: int = 0, ok_label: str | None = None, list_name: str | None = None):
        super().__init__(parent, title, lines, close_label, ok_label, list_name)
        if 0 <= current < len(lines):
            self.list.setCurrentRow(current)
        self._go, self._speak = go, speak
        self.response = None
        self.help = QLabel(help_text)
        self.help.setWordWrap(True)
        self.help.setVisible(bool(help_text))   # no help: only the title is said as it opens (P4-T17w)
        self.list.setAccessibleDescription(help_text)
        if self.ok_button is not None:   # such as Save, which goes on with the chosen line
            self.ok_button.clicked.connect(self.go_to_selected)
        self.message = QLabel("")
        self.layout().insertWidget(0, self.help)
        self.layout().insertWidget(2, self.message)
        self.list.itemActivated.connect(lambda _item: self.go_to_selected())

    def go_to_selected(self):
        if self.response is not None:   # Enter reaches both the list and the dialog: go once
            return
        row = self.list.currentRow()
        response = self._go(row)
        if response.error:
            self.message.setText(response.error)
            self.message.setAccessibleDescription(response.error)
            if self._speak is not None:
                self._speak(response.error)
            self.list.setFocus()
        else:
            self.response = response
            self.accept()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):   # Enter goes there and never just closes
            self.go_to_selected()
            return
        super().keyPressEvent(event)


class SearchDialog(QDialog):
    """Search (P3-T8c, P3-T8d; SRB-1, SRB-2, NAV-8): a field, a choice of where to search, and the results
    below, found after a short pause in typing. Down in the field moves into the list; Enter on a result,
    or in the field, goes to the selected result and closes. Go and Cancel are buttons (ACC-7). The core
    does the searching and gives every word; `run` is session.run."""

    def __init__(self, parent, dialog: dict, run, speak=None):
        from PySide6.QtCore import QTimer

        super().__init__(parent)
        self._run, self._speak, self._dialog = run, speak, dialog
        self._ids: list[str] = []
        self.response = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        label = QLabel(dialog["label"])
        layout.addWidget(label)
        self.field = QLineEdit()
        self.field.setAccessibleName(dialog["label"])
        self.field.setAccessibleDescription(dialog["help"])
        label.setBuddy(self.field)
        layout.addWidget(self.field)
        scope_label = QLabel(dialog["scope_label"])
        layout.addWidget(scope_label)
        self.scope = QComboBox()
        self.scope.setAccessibleName(dialog["scope_label"])
        for s in dialog["scopes"]:
            self.scope.addItem(s["label"], s["id"])
        scope_label.setBuddy(self.scope)
        layout.addWidget(self.scope)
        results_label = QLabel(dialog["results_label"])
        layout.addWidget(results_label)
        self.list = QListWidget()
        self.list.setAccessibleName(dialog["results_label"])
        results_label.setBuddy(self.list)
        layout.addWidget(self.list)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.go_button, self.cancel_button = button_row(layout, [dialog["go_label"], dialog["cancel"]])
        self.go_button.setAutoDefault(False)
        self.go_button.setDefault(False)
        self.go_button.clicked.connect(self.go_to_selected)
        self.cancel_button.clicked.connect(self.reject)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(int(dialog["delay_ms"]))
        self._timer.timeout.connect(self.search_now)
        self.field.textChanged.connect(lambda _t: self._timer.start())
        self.scope.currentIndexChanged.connect(lambda _i: self._timer.start())
        self.field.installEventFilter(self)
        self.list.installEventFilter(self)
        self.list.itemActivated.connect(lambda _item: self.go_to_selected())
        self.resize(560, 480)
        self.field.setFocus()

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if event.type() == QEvent.Type.KeyPress and not event.modifiers():
            key = event.key()
            if obj is self.field and key == Qt.Key.Key_Down:
                self._flush()
                if self.list.count():
                    self.list.setCurrentRow(max(0, self.list.currentRow()))
                    self.list.setFocus()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and obj in (self.field, self.list):
                self.go_to_selected()
                return True
        return super().eventFilter(obj, event)

    def reject(self) -> None:
        """Cancel, or Escape: the core puts the Search group back as it was (P4-T17ah)."""
        self._timer.stop()
        self._run(self._dialog["cancel_command"])
        super().reject()

    def _flush(self) -> None:
        """Search at once if a search is waiting for the pause to end."""
        if self._timer.isActive():
            self._timer.stop()
            self.search_now()

    def search_now(self) -> None:
        response = self._run(self._dialog["query"], text=self.field.text(), scope=self.scope.currentData())
        found = response.found or {"lines": [], "ids": [], "none": ""}
        self._ids = list(found["ids"])
        self.list.clear()
        self.list.addItems(found["lines"])
        if self._ids:
            self.list.setCurrentRow(0)
        self.message.setText(found["none"])
        self.message.setAccessibleDescription(found["none"])
        if found["none"] and self._speak is not None:
            self._speak(found["none"])

    def go_to_selected(self) -> None:
        if self.response is not None:   # Enter can reach the list and the dialog: go once
            return
        self._flush()
        row = self.list.currentRow()
        if not 0 <= row < len(self._ids):
            return
        response = self._run(self._dialog["go"], id=self._ids[row])
        if response.error:
            self.message.setText(response.error)
            if self._speak is not None:
                self._speak(response.error)
            return
        self.response = response
        self.accept()


class QueryDialog(QDialog):
    """The query builder (P3-T10b, INF-9): three lists, Find (layers), Relation and Of, a distance field shown
    only when the chosen relation has a distance, and OK and Cancel (ACC-7). OK runs the core's query.run with
    the chosen ids; an error is shown and spoken and the form stays open, an answer closes it. The core gives
    every word; `run` is session.run."""

    def __init__(self, parent, dialog: dict, run, speak=None):
        super().__init__(parent)
        self._run, self._speak, self._dialog = run, speak, dialog
        self.response = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        self.help = QLabel(dialog["help"])
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        self.layer_list = self._list(layout, dialog["find_label"], dialog["layers"])
        self.relation_list = self._list(layout, dialog["relation_label"], dialog["relations"])
        self.of_list = self._list(layout, dialog["of_label"], dialog["of"])
        self.distance_label = QLabel(dialog["distance_label"])
        self.distance = QLineEdit(str(dialog["distance"]))
        self.distance.setAccessibleName(dialog["distance_label"])
        self.distance_label.setBuddy(self.distance)
        for box, key in ((self.layer_list, "layer"), (self.relation_list, "relation"), (self.of_list, "of")):
            self._select(box, (dialog.get("chosen") or {}).get(key))   # coming back from search (P3-T28q)
        layout.addWidget(self.distance_label)
        layout.addWidget(self.distance)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.ok_button, self.cancel_button = button_row(layout, [dialog["ok"], dialog["cancel"]])
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.distance.returnPressed.connect(self.apply)
        self.relation_list.currentRowChanged.connect(lambda _r: self._show_distance())
        self._show_distance()
        self.resize(560, 560)
        self.layer_list.setFocus()

    @staticmethod
    def _list(layout, label_text: str, items: list[dict]) -> QListWidget:
        label = QLabel(label_text)
        box = QListWidget()
        box.setAccessibleName(label_text)
        label.setBuddy(box)
        for item in items:
            row = QListWidgetItem(item["label"])
            row.setData(Qt.ItemDataRole.UserRole, item["id"])
            box.addItem(row)
        if items:
            box.setCurrentRow(0)
        layout.addWidget(label)
        layout.addWidget(box)
        return box

    @staticmethod
    def _select(box: QListWidget, identifier) -> None:
        for row in range(box.count()):
            if identifier and box.item(row).data(Qt.ItemDataRole.UserRole) == identifier:
                box.setCurrentRow(row)

    def _show_distance(self) -> None:
        row = self.relation_list.currentRow()
        wanted = 0 <= row < len(self._dialog["relations"]) and bool(self._dialog["relations"][row].get("distance"))
        self.distance_label.setVisible(wanted)
        self.distance.setVisible(wanted)

    @staticmethod
    def _chosen(box: QListWidget) -> str:
        item = box.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else ""

    def apply(self) -> None:
        if self.response is not None:   # Enter can arrive twice: answer once
            return
        args = {"layer": self._chosen(self.layer_list), "relation": self._chosen(self.relation_list),
                "of": self._chosen(self.of_list)}
        if self.distance.isVisible():
            args["distance"] = self.distance.text()
        response = self._run(self._dialog["run"], **args)
        if response.error:
            self.message.setText(response.error)
            self.message.setAccessibleDescription(response.error)
            if self._speak is not None:
                self._speak(response.error)
            return
        self.response = response
        self.accept()


class WorldTreeDialog(QDialog):
    """The world tree (P3-T9a, SRB-3): World, then its continents, countries and so on, in the Information
    panel's own tree, so NVDA says each item's level and position. A branch is read from the core, with the
    command in dialog["children"], only when it is opened. Enter, or Go, on an item goes there and closes;
    Cancel closes (ACC-7). The core gives every word; `run` is session.run."""

    def __init__(self, parent, dialog: dict, run, speak=None):
        super().__init__(parent)
        self._run, self._speak, self._dialog = run, speak, dialog
        self.response = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        self.tree = PanelTree()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(dialog["title"])
        self.tree.setAccessibleDescription(dialog["help"])
        layout.addWidget(self.tree)
        root = dialog["root"]
        self.world = self._item(root["label"], root["id"])
        self.tree.addTopLevelItem(self.world)
        self._fill(self.world, root["items"])
        self.world.setExpanded(True)
        self.go_button, self.cancel_button = button_row(layout, [dialog["go_label"], dialog["cancel"]])
        self.go_button.setAutoDefault(False)
        self.go_button.setDefault(False)
        self.go_button.clicked.connect(self.go_to_selected)
        self.cancel_button.clicked.connect(self.reject)
        self.tree.itemExpanded.connect(self._opened)
        self.tree.itemActivated.connect(lambda _item, _c: self.go_to_selected())
        self.tree.installEventFilter(self)
        first = self.world.child(0)
        self.tree.setCurrentItem(self._reopen(dialog) or (first if first is not None else self.world))
        # Each move tells the core where the focus is, so W opens the tree there again (P3-T19e).
        self.tree.currentItemChanged.connect(self._moved)
        self.resize(560, 480)
        self.tree.setFocus()

    def _reopen(self, dialog: dict) -> QTreeWidgetItem | None:
        """The branches open when the tree last closed, with their items from the core, and the item that had
        the focus; None the first time."""
        node = self.world
        for branch in dialog.get("open") or []:
            child = next((node.child(i) for i in range(node.childCount())
                          if node.child(i).data(0, Qt.ItemDataRole.UserRole) == branch["id"]), None)
            if child is None:
                return None
            if not child.childCount():
                child.setData(0, Qt.ItemDataRole.UserRole + 1, True)   # read already
                self._fill(child, branch["items"])
            child.setExpanded(True)
            node = child
        focus = dialog.get("focus")
        if not focus:
            return None
        if node.data(0, Qt.ItemDataRole.UserRole) == focus:
            return node
        return next((node.child(i) for i in range(node.childCount())
                     if node.child(i).data(0, Qt.ItemDataRole.UserRole) == focus), None)

    def _moved(self, current, _previous) -> None:
        if current is None or not self._dialog.get("at"):
            return
        path = []
        while current is not None:
            path.insert(0, current.data(0, Qt.ItemDataRole.UserRole))
            current = current.parent()
        self._run(self._dialog["at"], path=path)

    @staticmethod
    def _item(label: str, identifier: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([label])
        item.setData(0, Qt.ItemDataRole.UserRole, identifier)
        return item

    def _fill(self, parent: QTreeWidgetItem, nodes: list[dict]) -> None:
        for node in nodes:
            child = self._item(node["label"], node["id"])
            # Opened when asked for: a branch is read only then (SRB-3). An item the core knows has nothing
            # under it is not a branch, so NVDA does not say "collapsed" (P3-T19e).
            child.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator if node.get("leaf")
                                          else QTreeWidgetItem.ChildIndicatorPolicy.ShowIndicator)
            parent.addChild(child)

    def _opened(self, item: QTreeWidgetItem) -> None:
        if item.childCount() or item is self.world or item.data(0, Qt.ItemDataRole.UserRole + 1):
            return
        item.setData(0, Qt.ItemDataRole.UserRole + 1, True)   # read once
        branch = self._run(self._dialog["children"], id=item.data(0, Qt.ItemDataRole.UserRole)).branch or {}
        self._fill(item, branch.get("items", []))
        if not item.childCount():   # nothing below it: not a branch after all, and it is said
            item.setChildIndicatorPolicy(QTreeWidgetItem.ChildIndicatorPolicy.DontShowIndicator)
            if branch.get("none") and self._speak is not None:
                self._speak(branch["none"])

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if obj is self.tree and event.type() == QEvent.Type.KeyPress and not event.modifiers() \
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.go_to_selected()
            return True
        return super().eventFilter(obj, event)

    def go_to_selected(self) -> None:
        item = self.tree.currentItem()
        if self.response is not None or item is None:   # Enter can arrive twice: go once
            return
        response = self._run(self._dialog["go"], id=item.data(0, Qt.ItemDataRole.UserRole))
        if response.error:
            if self._speak is not None:
                self._speak(response.error)
            return
        self.response = response
        self.accept()


class InputDialog(QDialog):
    """A box to type in, with OK and Cancel (ACC-7): a bearing or coordinates. The core reads what
    was typed; if it can't, its words open in a message box with an OK button, and after OK you are
    back in the box with your text (P2-T17o, the PO's notes on desktop checklist 3.5 and 5.3). The
    screen reader reads the message box as it opens, so the words are not spoken as well."""

    def __init__(self, parent, dialog: dict, submit):
        super().__init__(parent)
        self._submit = submit
        self._ok_word = dialog["ok"]
        self.response = None
        self.error_box: QMessageBox | None = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        label = QLabel(dialog["label"])
        layout.addWidget(label)
        self.field = QLineEdit()
        self.field.setAccessibleName(dialog["label"])
        label.setBuddy(self.field)
        layout.addWidget(self.field)
        if dialog.get("value"):   # Go to starts with where you are, chosen, so typing replaces it (P4-T17aj)
            self.field.setText(dialog["value"])
            self.field.selectAll()
        self.help = QLabel(dialog["help"])
        self.help.setWordWrap(True)
        if dialog["help"]:   # neither box has one now: their labels are enough (the PO, P2-T17o)
            self.field.setAccessibleDescription(dialog["help"])
            layout.addWidget(self.help)
        self.ok_button, self.cancel_button = button_row(layout, [dialog["ok"], dialog["cancel"]])
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.field.returnPressed.connect(self.apply)
        self.resize(520, 140)
        self.field.setFocus()

    def apply(self):
        if self.error_box is not None:   # Enter can reach the box twice: one message box at a time
            return
        response = self._submit(self.field.text())
        if response.error:
            self._show_error(response.error)
        else:
            self.response = response
            self.accept()

    def _show_error(self, text: str) -> None:
        """The core's words in a message box, titled as this box, with one OK button. It is opened,
        not run, so nothing waits on it; OK, Enter or Space close it, and the focus comes back to
        the field with the text chosen, so typing replaces it."""
        box = QMessageBox(QMessageBox.Icon.Warning, self.windowTitle(), text, QMessageBox.StandardButton.NoButton, self)
        ok = box.addButton(self._ok_word, QMessageBox.ButtonRole.AcceptRole)
        box.setDefaultButton(ok)
        box.setEscapeButton(ok)
        box.finished.connect(self._error_closed)
        self.error_box = box
        box.open()

    def _error_closed(self, _result) -> None:
        self.error_box.deleteLater()
        self.error_box = None
        self.field.setFocus()
        self.field.selectAll()


class FieldsDialog(InputDialog):
    """A few settings in a box of their own, with OK and Cancel (ACC-7), such as shape mode's colours (P6-T28):
    each field as the Settings dialog shows it, from the core. Nothing changes until OK, which runs the core's
    submit command with every value; a refusal, such as rows that are not a multiple of 3, opens in a message box with an
    OK button, as InputDialog's does, and after it you are back in the first field."""

    def __init__(self, parent, dialog: dict, run):
        QDialog.__init__(self, parent)
        self._run, self._submit_name = run, dialog["submit"]
        self._ok_word = dialog["ok"]
        self.response = None
        self.error_box: QMessageBox | None = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.controls: dict = {}
        for f in dialog["fields"]:
            control = SettingsDialog._control(self, f, f["value"])
            control.setAccessibleName(f["label"])
            label = QLabel(f["label"])
            label.setBuddy(control)
            form.addRow(label, control)
            self.controls[f["id"]] = control
        layout.addLayout(form)
        self.field = next(iter(self.controls.values()))
        self.ok_button, self.cancel_button = button_row(layout, [dialog["ok"], dialog["cancel"]])
        self.ok_button.setDefault(True)
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.resize(460, 220)
        self.field.setFocus()

    def _submit(self, _text):
        values = {k: SettingsDialog._value(c) for k, c in self.controls.items()}
        return self._run(self._submit_name, values=values)

    def apply(self):
        if self.error_box is not None:
            return
        response = self._submit(None)
        if response.error:
            self._show_error(response.error)
        else:
            self.response = response
            self.accept()

    def _error_closed(self, _result) -> None:
        self.error_box.deleteLater()
        self.error_box = None
        self.field.setFocus()


class BookmarkDialog(QDialog):
    """The bookmark dialog (P4-T8b, USR-1, DP219), in Tab order: Name (filled and numbered), Feature and Coordinates
    (read-only, but reached by Tab so the screen reader reads them), the Bookmark list box on the list used last,
    New list, OK and Cancel (ACC-7). Every word and value comes from the core; OK runs its bookmark.add with the
    name and the chosen list, and a refusal opens in a message box with an OK button, as InputDialog's does.
    New list asks for a name in an InputDialog and the core adds it to the list box, chosen. `run` is session.run."""

    def __init__(self, parent, dialog: dict, run):
        super().__init__(parent)
        self._dialog, self._run = dialog, run
        words = dialog["words"]
        self.response = None
        self.input_box: InputDialog | None = None
        self.error_box: QMessageBox | None = None
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        self.help = QLabel(dialog["help"])
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        self.name = self._field(layout, words["name_label"], dialog["name"], False)
        self.feature = self._field(layout, words["feature_label"], dialog["feature"], True)
        self.coordinates = self._field(layout, words["coordinates_label"], dialog["coordinates"], True)
        label = QLabel(words["list_label"])
        self.list = QListWidget()
        self.list.setAccessibleName(words["list_label"])
        label.setBuddy(self.list)
        self.list.setMaximumHeight(120)
        layout.addWidget(label)
        layout.addWidget(self.list)
        self.new_button, self.ok_button, self.cancel_button = button_row(
            layout, [words["new_list"], words["ok"], words["cancel"]], default=False)
        self.ok_button.setDefault(True)
        self.new_button.setDefault(False)
        self.new_button.clicked.connect(self.new_list)
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.name.returnPressed.connect(self.apply)
        self.fill(dialog["lists"])
        self.resize(520, 420)
        self.name.setFocus()
        self.name.selectAll()

    @staticmethod
    def _field(layout, label_text: str, value: str, read_only: bool) -> QLineEdit:
        label = QLabel(label_text)
        field = QLineEdit(value)
        field.setReadOnly(read_only)
        field.setAccessibleName(label_text)
        label.setBuddy(field)
        layout.addWidget(label)
        layout.addWidget(field)
        return field

    def fill(self, lists: dict) -> None:
        self.list.clear()
        self.list.addItems(lists["items"])
        self.list.setCurrentRow(lists["current"])

    def new_list(self) -> None:
        words = self._dialog["words"]
        box = InputDialog(self, {"title": words["new_list_title"], "label": words["new_list_label"],
                                 "help": words["new_list_help"], "ok": words["ok"], "cancel": words["cancel"]},
                          submit=lambda text: self._run(self._dialog["new_list"], text=text))
        self.input_box = box
        box.finished.connect(lambda _r, b=box: self._new_list_closed(b))
        box.open()

    def _new_list_closed(self, box) -> None:
        self.input_box = None
        if box.response is not None and box.response.bookmark_lists is not None:
            self.fill(box.response.bookmark_lists)
        self.list.setFocus()

    def apply(self) -> None:
        if self.response is not None or self.error_box is not None or self.input_box is not None:
            return   # Enter can arrive twice: answer once
        response = self._run(self._dialog["add"], text=self.name.text(), list=self.list.currentRow())
        if response.error:
            box = QMessageBox(QMessageBox.Icon.Warning, self.windowTitle(), response.error,
                              QMessageBox.StandardButton.NoButton, self)
            ok = box.addButton(self._dialog["words"]["ok"], QMessageBox.ButtonRole.AcceptRole)
            box.setDefaultButton(ok)
            box.setEscapeButton(ok)
            box.finished.connect(self._error_closed)
            self.error_box = box
            box.open()
            return
        self.response = response
        self.accept()

    def _error_closed(self, _result) -> None:
        self.error_box.deleteLater()
        self.error_box = None
        self.name.setFocus()
        self.name.selectAll()


class ConfirmBox(QMessageBox):
    """A question in a message box, such as Reset all settings (P2-T18h): the core's title and
    words, its button to go ahead and Cancel. Cancel has the focus first and is the default, so
    Enter straight away changes nothing; Enter on the other button presses it (P2-T17b).
    `confirmed` says which was pressed, once the box has closed. An offer with a check box, such as
    the welcome (P6-T115), is no warning: its button to go ahead has the focus, and `checked` says the box."""

    def __init__(self, parent, dialog: dict):
        super().__init__(QMessageBox.Icon.Warning, dialog["title"], dialog["text"], QMessageBox.StandardButton.NoButton,
                         parent)
        self.ok_button = self.addButton(dialog["ok"], QMessageBox.ButtonRole.AcceptRole)
        self.cancel_button = self.addButton(dialog["cancel"], QMessageBox.ButtonRole.RejectRole)
        self.setDefaultButton(self.cancel_button)
        self.setEscapeButton(self.cancel_button)
        self.check_box = None
        if dialog.get("check"):
            self.setIcon(QMessageBox.Icon.NoIcon)
            # Kept here: with no other holder Python frees it, and reading it as the box closes crashes TobyMap.
            self.check_box = QCheckBox(dialog["check"], self)
            self.setCheckBox(self.check_box)
            self.setDefaultButton(self.ok_button)

    @property
    def checked(self) -> bool:
        return self.check_box is not None and self.check_box.isChecked()

    @property
    def confirmed(self) -> bool:
        return self.clickedButton() is self.ok_button


class SoundsDialog(ListDialog):
    """Help, The sounds: each sound with its file and meaning. Enter, Space or
    Play plays the selected one (DP134, PO feedback on checklist 12); Close leaves."""

    def __init__(self, parent, title: str, items: list[dict], play_label: str, close_label: str, play):
        super().__init__(parent, title, [i["label"] for i in items], close_label)
        self._events = [i["event"] for i in items]
        self._play = play
        self.play_button = QPushButton(play_label)
        self.play_button.setAutoDefault(False)
        self.play_button.clicked.connect(self.play_selected)
        self.layout().insertWidget(1, self.play_button)
        self.list.installEventFilter(self)

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if obj is self.list and event.type() == QEvent.Type.KeyPress and not event.modifiers() \
                and event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.play_selected()
            return True
        return super().eventFilter(obj, event)

    def play_selected(self):
        row = self.list.currentRow()
        if 0 <= row < len(self._events):
            self._play(self._events[row])

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):   # Enter plays and never closes the dialog
            self.play_selected()
            return
        super().keyPressEvent(event)


class KeyCaptureDialog(QDialog):
    """Press the key you want. OK applies it; the core says if it is taken (ACC-3).
    The message is shown and spoken, and goes when the key is changed or cleared
    (PO feedback on checklist 2.6)."""

    def __init__(self, parent, session, command: dict, words: dict, speak=None):
        super().__init__(parent)
        self.session, self.command, self.key = session, command, command["key"]
        self._speak = speak
        self.setWindowTitle(command["label"])
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(words["key_prompt"]))
        self.field = QLineEdit(session.key_text(self.key))
        self.field.setReadOnly(True)
        self.field.setAccessibleName(words["key_field"])
        self.field.installEventFilter(self)
        layout.addWidget(self.field)
        self.message = QLabel("")
        self.message.setAccessibleName(words["key_message"])
        layout.addWidget(self.message)
        self.ok_button, self.clear_button, self.cancel_button = button_row(
            layout, [words["ok"], words["key_clear"], words["cancel"]])
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.clear_button.clicked.connect(self._clear)
        self.field.setFocus()

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if obj is self.field and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                return False   # Tab still leaves the field
            name = key_name(event, mac=self.session.system == "mac")
            if name:
                self.key = name
                self.field.setText(self.session.key_text(name))
                self._show_message("")
            return True
        return super().eventFilter(obj, event)

    def _clear(self):
        self.key = ""
        self.field.setText("")
        self._show_message("")

    def _show_message(self, text: str) -> None:
        self.message.setText(text)
        self.message.setAccessibleDescription(text)
        if text and self._speak is not None:
            self._speak(text, "assertive")

    def apply(self):
        response = self.session.run("keys.remap", command=self.command["name"], key=self.key)
        text = " ".join(a["text"] for a in response.announcements)
        if response.settings_changed:
            self.result_response = response
            self.accept()
        else:
            self._show_message(text)
            self.result_response = response
            self.field.setFocus()


class LayerSettingsDialog(QDialog):
    """The settings of one layer: the minimum and maximum zoom it is visible at, and the sound when
    a line or border of it is crossed (SCP-7). OK checks the range with the core and stays open, saying
    why, if the minimum zoom is larger than the maximum. Every word and choice comes from the core."""

    def __init__(self, parent, layer: dict, dialog: dict, check, speak=None):
        super().__init__(parent)
        words = dialog["words"]
        self._check, self._speak = check, speak
        self.setWindowTitle(words["settings_title"].format(layer=layer["name"]))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.min_zoom = self._zoom_box(dialog, "zooms", words["min_zoom"], layer["min_zoom_m"] or 0.0, 0.0)
        self.max_zoom = self._zoom_box(dialog, "zooms_farthest", words["max_zoom"], layer["max_zoom_m"], None)
        self.crossing = QComboBox()
        self.crossing.setAccessibleName(words["crossing"])
        self.crossing.addItem(words["no_sound"], None)
        for e in dialog["earcons"]:
            self.crossing.addItem(e["label"], e["event"])
        self.crossing.setCurrentIndex(max(0, self.crossing.findData(layer.get("crossing_earcon"))))
        self.sound = QComboBox()
        self.sound.setAccessibleName(words["layer_sound"])
        self.sound.addItem(words["no_sound"], None)
        for e in dialog["earcons"]:
            self.sound.addItem(e["label"], e["event"])
        self.sound.setCurrentIndex(max(0, self.sound.findData(layer.get("sound"))))
        for label, box in ((words["min_zoom"], self.min_zoom), (words["max_zoom"], self.max_zoom),
                           (words["crossing"], self.crossing), (words["layer_sound"], self.sound)):
            form.addRow(label, box)
        layout.addLayout(form)
        # Whether its areas' outlines are drawn on the map, for an area layer (P3-T23, DP198).
        self.outline = QCheckBox(words["outline"])
        self.outline.setChecked(bool(layer.get("outline", True)))
        self.outline.setVisible(layer.get("geometry", "area") == "area")
        layout.addWidget(self.outline)
        self.range_only = bool(layer.get("range_only"))   # a bookmark list has a scale range and no sounds (P6-T84)
        if self.range_only:
            form.setRowVisible(self.crossing, False)
            form.setRowVisible(self.sound, False)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])
        self.ok_button.clicked.connect(self._ok)
        self.cancel_button.clicked.connect(self.reject)
        self.min_zoom.setFocus()

    @staticmethod
    def _zoom_box(dialog: dict, zooms: str, name: str, current, none_value) -> QComboBox:
        """A choice of one of the core's zoom lists, with "no limit" first. The list already holds any zoom
        a layer has that is not one of the usual ones, such as one a pack chose."""
        box = QComboBox()
        box.setAccessibleName(name)
        box.addItem(dialog["every_zoom"], none_value)
        for z in dialog[zooms]:
            box.addItem(z["label"], z["value"])
        box.setCurrentIndex(max(0, box.findData(current)))
        return box

    def values(self) -> dict:
        scale_range = {"min_zoom_m": self.min_zoom.currentData() or 0.0, "max_zoom_m": self.max_zoom.currentData()}
        return scale_range if self.range_only else {
                **scale_range, "crossing_earcon": self.crossing.currentData(), "sound": self.sound.currentData(),
                "outline": self.outline.isChecked()}

    def _ok(self):
        v = self.values()
        response = self._check(v["min_zoom_m"], v["max_zoom_m"])
        if response.error:
            self.message.setText(response.error)
            self.message.setAccessibleDescription(response.error)
            if self._speak is not None:
                self._speak(response.error)
            self.min_zoom.setFocus()
            return
        self.accept()


class ViewsDialog(QDialog):
    """The map types (P3-T23, P3-T28h, P4-T14g; ACC-7): the list of views, open on the one in use, with Add,
    Save changes, Rename and Delete buttons, and OK and Cancel. Enter is OK and Escape is Cancel. The core keeps
    the changes in a copy: the four buttons only change that, and OK (views.apply, run by the window) keeps them
    and uses the view chosen, which is `row`; Cancel runs nothing. `run` is session.run.

    Save changes, Rename and Delete are unavailable on a line the core marks so (a built-in view, Custom, or for
    Save changes a view holding the layers as they are): they stay in the Tab order and NVDA says "unavailable"
    (desktop/unavailable_button.py), and pressing one does nothing."""

    def __init__(self, parent, dialog: dict, run, speak=None):
        super().__init__(parent)
        self._dialog, self._run, self._speak = dialog, run, speak
        self.items: list[dict] = []
        self.input_box: InputDialog | None = None
        words = dialog["words"]
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        help_label = QLabel(dialog["help"])
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.list = QListWidget()
        self.list.setAccessibleName(words["list"])
        self.list.setAccessibleDescription(dialog["help"])
        layout.addWidget(self.list)
        self.add_button, self.save_button, self.rename_button, self.delete_button = button_row(
            layout, [words["add"], words["save"], words["rename"], words["delete"]], default=False,
            cls=UnavailableButton)
        self.add_button.on_press(self.add)
        self.save_button.on_press(self.save)
        self.rename_button.on_press(self.rename)
        self.delete_button.on_press(self.delete)
        self.list.currentRowChanged.connect(lambda _row: self._mark_buttons())
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        self.fill(dialog["views"])
        self.resize(520, 420)
        self.list.setFocus()   # on the view in use

    @property
    def row(self) -> int:
        return self.list.currentRow()

    def fill(self, listing: dict) -> None:
        self.items = listing["items"]
        self.list.clear()
        self.list.addItems([i["label"] for i in self.items])
        self.list.setCurrentRow(listing["current"])
        self._mark_buttons()

    def _mark_buttons(self) -> None:
        """Save changes, Rename and Delete can be pressed only where the core's line says so."""
        row = self.row
        item = self.items[row] if 0 <= row < len(self.items) else {}
        self.save_button.set_available(item.get("save", False))
        self.rename_button.set_available(item.get("own", False))
        self.delete_button.set_available(item.get("own", False))

    def _input(self, title: str, name: str, submit) -> None:
        words = self._dialog["words"]
        box = InputDialog(self, {"title": title, "label": words["name_label"], "help": words["name_help"],
                                 "ok": words["ok"], "cancel": words["cancel"]}, submit=submit)
        self.input_box = box
        box.finished.connect(lambda _r, b=box: self._input_closed(b))
        box.open()
        box.field.setText(name)
        box.field.selectAll()

    def _input_closed(self, box) -> None:
        self.input_box = None
        if box.response is not None and box.response.views is not None:
            self.fill(box.response.views)
            self._say(box.response)
        self.list.setFocus()

    def _say(self, response) -> None:
        if self._speak is not None:
            for a in response.announcements:
                self._speak(a["text"])

    def add(self) -> None:
        self._input(self._dialog["words"]["add_title"], "",
                    lambda text: self._run(self._dialog["add"], text=text))

    def rename(self) -> None:
        row = self.row
        if not 0 <= row < len(self.items) or not self.items[row]["own"]:
            return
        name = self.items[row]["id"]
        self._input(self._dialog["words"]["rename_title"].replace("{name}", name), name,
                    lambda text: self._run(self._dialog["rename"], index=row, text=text))

    def delete(self) -> None:
        self._change(self._run(self._dialog["delete"], index=self.row))

    def save(self) -> None:
        self._change(self._run(self._dialog["save"], index=self.row))

    def _change(self, response) -> None:
        """The list as the core now has it, what it says, and the focus back on the list."""
        if response.views is None:   # nothing changed
            return
        self.fill(response.views)
        self._say(response)
        self.list.setFocus()


class ReferenceAreasDialog(QDialog):
    """The Reference areas dialog (P6-T12, DP311; ACC-7): the list, smallest first, Remove, OK and Cancel. The core
    keeps the changes in a copy: Remove changes only that, and OK (reference.apply, run by the window) keeps them;
    Cancel, Escape or the window's close button runs nothing. Remove is unavailable on the line saying there are
    none: it stays in the Tab order and NVDA says "unavailable". Every word comes from the core."""

    def __init__(self, parent, dialog: dict, run, speak=None):
        super().__init__(parent)
        self._dialog, self._run, self._speak = dialog, run, speak
        self.items: list[dict] = []
        words = dialog["words"]
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        help_label = QLabel(dialog["help"])
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.list = QListWidget()
        self.list.setAccessibleName(words["list"])
        self.list.setAccessibleDescription(dialog["help"])
        layout.addWidget(self.list)
        (self.remove_button,) = button_row(layout, [words["remove"]], default=False, cls=UnavailableButton)
        self.remove_button.on_press(self.remove)
        self.list.currentRowChanged.connect(lambda _row: self._mark_buttons())
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        self.fill(dialog["listing"])
        self.resize(480, 360)
        self.list.setFocus()

    def fill(self, listing: dict) -> None:
        self.items = listing["items"]
        self.list.clear()
        self.list.addItems([i["label"] for i in self.items])
        self.list.setCurrentRow(listing["current"])
        self._mark_buttons()

    def _mark_buttons(self) -> None:
        row = self.list.currentRow()
        self.remove_button.set_available(0 <= row < len(self.items) and self.items[row].get("removable", False))

    def remove(self) -> None:
        response = self._run(self._dialog["remove"], index=self.list.currentRow())
        if response.reference_areas is None:   # nothing to remove
            return
        self.fill(response.reference_areas)
        self.list.setFocus()   # first: the screen reader stops speaking as the focus moves, so the words follow it
        if self._speak is not None:
            for a in response.announcements:
                self._speak(a["text"])


def save_text_file(parent, spec: dict) -> str | None:
    """The standard Save box for the core's Response.save_file (P4-T9d): the text is written as UTF-8 with LF line
    ends. Returns what the core says (saved, or could not be saved), or None on Cancel."""
    path, _ = QFileDialog.getSaveFileName(parent, spec["title"], spec["name"], spec["filter"])
    if not path:
        return None
    try:
        with open(path, "w", encoding="utf-8", newline=chr(10)) as f:
            f.write(spec["text"])
    except OSError:
        return spec["failed"]
    return spec["saved"]


def ask_text_file(parent, spec: dict) -> tuple[str, str] | None:
    """The standard Open box for the core's Response.open_file: (text, file name), the text "" if the file cannot be
    read (the core says why it is not a bookmark file), or None on Cancel."""
    path, _ = QFileDialog.getOpenFileName(parent, spec["title"], "", spec["filter"])
    if not path:
        return None
    try:
        with open(path, "r", encoding="utf-8", errors="replace", newline=None) as f:
            text = f.read()
    except OSError:
        text = ""
    return text, Path(path).name


class _BookmarkListsDialog(QDialog):
    """What the bookmark manager and the bookmark list dialog share (P4-T8e; USR-3, ACC-7). Each has OK, the default
    button, and Cancel (P4-T17w): each change is run in the core at once, which holds it until the manager's OK, and
    `handle` (the window's) speaks what the core said and, after OK, writes the bookmarks file and fills the panel
    again. Cancel, Escape or closing the window runs the core's Cancel, which drops the dialog's changes. Delete in the
    core is a question, shown in a ConfirmBox with Cancel the default; Delete runs the core's submit. Every word and
    every line comes from the core, and so does each button's access letter."""

    def __init__(self, parent, dialog: dict, run, handle, speak=None):
        super().__init__(parent)
        self._dialog, self._run, self._handle, self._speak = dialog, run, handle, speak
        self._access = dialog.get("access", {})
        self._ended = False
        self.items: list[dict] = []
        self.child_box: QDialog | None = None
        self.setWindowTitle(dialog["title"])

    def _label(self, key: str) -> str:
        return with_access(self._dialog["words"][key], self._access.get(key))

    def _ok_cancel(self, layout) -> None:
        words = self._dialog["words"]
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])   # OK the default
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)

    def _end(self, which: str) -> None:
        """The core's OK or Cancel, once, however the dialog closes."""
        if not self._ended:
            self._ended = True
            self._handle(self._run(self._dialog["commands"][which]))

    def accept(self) -> None:
        self._end("ok")
        super().accept()

    def reject(self) -> None:   # Cancel, Escape and the window's close button
        self._end("cancel")
        super().reject()

    def _do(self, command: str, **args):
        """Run a command; a question is asked here, and any other answer is handled. Returns the response, or None
        when it was a question or was refused (a refusal is spoken)."""
        response = self._run(command, **args)
        if response.dialog and response.dialog.get("kind") == "confirm":
            self._ask(response.dialog)
            return None
        if response.error:
            if self._speak is not None:
                self._speak(response.error)
            return None
        self._apply(response)
        return response

    def _apply(self, response) -> None:
        self._handle(response)
        if response.open_file:   # Open a file (P4-T9d): the standard Open box; the core takes the text
            self._open_file(response.open_file)
        listing = response.bookmark_manager if response.bookmark_manager is not None else response.bookmark_list
        if listing is not None:
            self.fill(listing)

    def _open_file(self, spec: dict) -> None:
        """The standard Open box; the file is read as UTF-8 and its text and name go to the core's command. Cancel
        does nothing. The focus comes back to the list."""
        chosen = ask_text_file(self, spec)
        self.list.setFocus()   # first: the screen reader stops speaking as the focus moves, so the words follow it (P4-T17n)
        if chosen is not None:
            self._apply(self._run(spec["submit"], text=chosen[0], file=chosen[1]))

    def _ask(self, dialog: dict) -> None:
        box = ConfirmBox(self, dialog)
        self.child_box = box
        box.finished.connect(lambda _r, b=box, d=dialog: self._asked(b, d))
        box.open()

    def _asked(self, box, dialog: dict) -> None:
        self.child_box = None
        if box.confirmed:
            self._apply(self._run(dialog["submit"]))
        self.list.setFocus()

    def _buttons(self, layout, keys: list[str]):
        return button_row(layout, [self._label(k) for k in keys], default=False, cls=UnavailableButton)

    def keyPressEvent(self, event):
        """Enter anywhere but on a button does what the dialog's main action is (_enter), once: Qt would press
        whichever button came first, which is not always the one that makes sense."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not isinstance(self.focusWidget(), QPushButton):
            event.accept()
            self._enter()
            return
        super().keyPressEvent(event)

    def _enter(self) -> None:
        pass


class BookmarkManagerDialog(_BookmarkListsDialog):
    """The bookmark manager (P4-T8e; USR-3, DP219 point 7), for the bookmark lists themselves. In Tab order: the lists
    (a check box for each, Space switches it on or off, Enter is OK), Open list, New list, Rename, Move up,
    Move down, Delete list, Zoom range, Save to a file, Load a file, OK and Cancel; each but OK and Cancel has an Alt
    key (P4-T17w). It opens saying only its title, with the focus on the first list. Move up is unavailable on the
    first list and Move down on the last: they stay in the Tab order and NVDA says "unavailable"."""

    def __init__(self, parent, dialog: dict, run, handle, speak=None):
        super().__init__(parent, dialog, run, handle, speak)
        words, commands = dialog["words"], dialog["commands"]
        self._words, self._commands = words, commands
        self.input_box: InputDialog | None = None
        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setAccessibleName(words["list"])
        layout.addWidget(self.list)
        self.route_box = QCheckBox(words["route"])   # for the chosen list (P4-T17bg, DP236)
        layout.addWidget(self.route_box)
        (self.open_button, self.new_button, self.rename_button, self.up_button, self.down_button, self.delete_button,
         self.zoom_button) = self._buttons(layout, ["open_list", "new", "rename", "up", "down", "delete", "zoom"])
        self.save_button, self.open_file_button = self._buttons(layout, ["save_file", "open_file"])
        self._ok_cancel(layout)
        self.open_button.on_press(self.open_list)
        self.new_button.on_press(self.new)
        self.rename_button.on_press(self.rename)
        self.up_button.on_press(lambda: self.move(-1))
        self.down_button.on_press(lambda: self.move(1))
        self.delete_button.on_press(lambda: self._do(commands["delete"], index=self.row))
        self.zoom_button.on_press(self.zoom)
        self.save_button.on_press(lambda: self._do(commands["save_file"], index=self.row))
        self.open_file_button.on_press(lambda: self._do(commands["open_file"]))
        chain = [self.list, self.route_box, self.open_button, self.new_button, self.rename_button, self.up_button,
                 self.down_button, self.delete_button, self.zoom_button, self.save_button, self.open_file_button, self.ok_button,
                 self.cancel_button]
        for a, b in zip(chain, chain[1:]):
            QWidget.setTabOrder(a, b)
        self.list.currentRowChanged.connect(lambda _row: self._mark_buttons())
        self.list.itemChanged.connect(self._item_changed)
        self.route_box.toggled.connect(self._route_toggled)
        self.fill(dialog["lists"])
        self.resize(560, 460)
        self.list.setFocus()

    @property
    def row(self) -> int:
        return self.list.currentRow()

    def fill(self, listing: dict) -> None:
        self.items = listing["items"]
        self.list.blockSignals(True)
        self.list.clear()
        for item in self.items:
            line = QListWidgetItem(item["label"])
            line.setFlags(line.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            line.setCheckState(Qt.CheckState.Checked if item["on"] else Qt.CheckState.Unchecked)
            self.list.addItem(line)
        self.list.setCurrentRow(listing["current"])
        self.list.blockSignals(False)
        self._mark_buttons()

    def _mark_buttons(self) -> None:
        item = self.items[self.row] if 0 <= self.row < len(self.items) else {}
        self.up_button.set_available(item.get("up", False))
        self.down_button.set_available(item.get("down", False))
        self.route_box.blockSignals(True)
        self.route_box.setChecked(bool(item.get("route", False)))
        self.route_box.setEnabled(bool(item))
        self.route_box.blockSignals(False)

    def _route_toggled(self, route: bool) -> None:
        row = self.row
        if 0 <= row < len(self.items) and route != self.items[row]["route"]:
            self._do(self._commands["route"], index=row, route=route)

    def _item_changed(self, line) -> None:
        row = self.list.row(line)
        on = line.checkState() == Qt.CheckState.Checked
        if 0 <= row < len(self.items) and on != self.items[row]["on"]:
            self._do(self._commands["on"], index=row, on=on)

    def _enter(self) -> None:   # OK is the default button; opening a list is Alt+O or its button (P5-T8i, DP256)
        self.accept()

    def move(self, by: int) -> None:
        self._do(self._commands["move"], index=self.row, by=by)
        self.list.setFocus()

    def _input(self, title: str, name: str, submit) -> None:
        words = self._words
        box = InputDialog(self, {"title": title, "label": words["name_label"], "help": words["name_help"],
                                 "ok": words["ok"], "cancel": words["cancel"]}, submit=submit)
        self.input_box = box
        box.finished.connect(lambda _r, b=box: self._input_closed(b))
        box.open()
        box.field.setText(name)
        box.field.selectAll()

    def _input_closed(self, box) -> None:
        self.input_box = None
        if box.response is not None:
            self._apply(box.response)
        self.list.setFocus()

    def new(self) -> None:
        self._input(self._words["new_title"], "", lambda text: self._run(self._commands["new"], text=text))

    def rename(self) -> None:
        row = self.row
        if not 0 <= row < len(self.items):
            return
        name = self.items[row]["name"]
        self._input(self._words["rename_title"].replace("{name}", name), name,
                    lambda text: self._run(self._commands["rename"], index=row, text=text))

    def zoom(self) -> None:
        row = self.row
        if not 0 <= row < len(self.items):
            return
        box = BookmarkZoomDialog(self, self._dialog, self.items[row], check=lambda low, high: self._run(
            self._commands["zoom"], index=row, low=low, high=high), speak=self._speak)
        self.child_box = box
        box.finished.connect(lambda _r, b=box: self._zoom_closed(b))
        box.open()

    def _zoom_closed(self, box) -> None:
        self.child_box = None
        if box.response is not None:
            self._apply(box.response)
        self.list.setFocus()

    def open_list(self) -> None:
        """The bookmark list dialog for the chosen list; the lines are counted again when it closes."""
        row = self.row
        if not 0 <= row < len(self.items):
            return
        response = self._run(self._commands["open_list"], index=row)
        box = BookmarkListDialog(self, response.dialog, self._run, self._handle, self._speak)
        self.child_box = box
        box.finished.connect(lambda _r, r=row: self._list_closed(r))
        box.open()

    def _list_closed(self, row: int) -> None:
        self.child_box = None
        self.fill(self._run(self._commands["listing"], index=row).bookmark_manager)
        self.list.setFocus()


class BookmarkZoomDialog(QDialog):
    """The zoom range of one bookmark list (P4-T8e), as a layer's (LayerSettingsDialog): Minimum view and Maximum
    view, each a choice of the zoom list with "No limit", OK and Cancel. OK runs the core's command through `check`, which
    changes it; a refusal stays here and is said. `response` is the core's answer after OK."""

    def __init__(self, parent, dialog: dict, item: dict, check, speak=None):
        super().__init__(parent)
        words = dialog["words"]
        self._check, self._speak = check, speak
        self.response = None
        self.setWindowTitle(words["zoom_title"].replace("{name}", item["name"]))
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.min_zoom = self._box(dialog, "zooms", words["min_zoom"], item["min_zoom_m"] or 0.0, 0.0)
        self.max_zoom = self._box(dialog, "zooms_farthest", words["max_zoom"], item["max_zoom_m"], None)
        form.addRow(words["min_zoom"], self.min_zoom)
        form.addRow(words["max_zoom"], self.max_zoom)
        layout.addLayout(form)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])
        self.ok_button.clicked.connect(self._ok)
        self.cancel_button.clicked.connect(self.reject)
        self.min_zoom.setFocus()

    @staticmethod
    def _box(dialog: dict, zooms: str, name: str, current, none_value) -> QComboBox:
        box = QComboBox()
        box.setAccessibleName(name)
        box.addItem(dialog["every_zoom"], none_value)
        for z in dialog[zooms]:
            box.addItem(z["label"], z["value"])
        box.setCurrentIndex(max(0, box.findData(current)))
        return box

    def _ok(self) -> None:
        response = self._check(self.min_zoom.currentData() or 0.0, self.max_zoom.currentData())
        if response.error:
            self.message.setText(response.error)
            self.message.setAccessibleDescription(response.error)
            if self._speak is not None:
                self._speak(response.error)
            self.min_zoom.setFocus()
            return
        self.response = response
        self.accept()


class BookmarkListDialog(_BookmarkListsDialog):
    """The bookmark list dialog (P4-T8e; USR-3, DP219 point 7), for one list's bookmarks. In Tab order: the
    bookmarks, Move up, Move down, Other list (the lists a bookmark can go to; Alt+O), Copy to list (Alt+C), Move to
    list (Alt+M), Delete (Alt+T), OK and Cancel (P4-T17w). OK keeps its changes for the manager; Cancel drops them;
    Enter in the list is OK. Move up, Move down, Copy to list, Move to list and Delete are unavailable where they
    cannot act: they stay in the Tab order and NVDA says "unavailable"."""

    def __init__(self, parent, dialog: dict, run, handle, speak=None):
        super().__init__(parent, dialog, run, handle, speak)
        words, commands = dialog["words"], dialog["commands"]
        self._words, self._commands, self._li = words, commands, dialog["list"]
        self.targets = dialog["lists"]["targets"]
        layout = QVBoxLayout(self)
        help_label = QLabel(dialog["help"])
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        self.list = QListWidget()
        self.list.setAccessibleName(words["list"])
        layout.addWidget(self.list)
        self.up_button, self.down_button = self._buttons(layout, ["up", "down"])
        label = QLabel(self._label("target_label"))
        self.target = QComboBox()
        self.target.setAccessibleName(words["target_label"])
        label.setBuddy(self.target)
        for t in self.targets:
            self.target.addItem(t["name"], t["index"])
        if not self.targets:
            self.target.addItem(words["no_target"], None)
        layout.addWidget(label)
        layout.addWidget(self.target)
        self.copy_button, self.move_button, self.delete_button = self._buttons(layout, ["copy", "move", "delete"])
        self._ok_cancel(layout)
        self.up_button.on_press(lambda: self.move(-1))
        self.down_button.on_press(lambda: self.move(1))
        self.copy_button.on_press(lambda: self._to("copy"))
        self.move_button.on_press(lambda: self._to("move_to"))
        self.delete_button.on_press(lambda: self._do(commands["delete"], list=self._li, index=self.row))
        chain = [self.list, self.up_button, self.down_button, self.target, self.copy_button, self.move_button,
                 self.delete_button, self.ok_button, self.cancel_button]
        for a, b in zip(chain, chain[1:]):
            QWidget.setTabOrder(a, b)
        self.list.currentRowChanged.connect(lambda _row: self._mark_buttons())
        self.fill(dialog["lists"])
        self.resize(520, 440)
        self.list.setFocus()

    @property
    def row(self) -> int:
        return self.list.currentRow()

    def fill(self, listing: dict) -> None:
        """The lines as the core gives them, changed as little as can be, so NVDA reads no line it has no need to
        (P5-T13ad): after Copy to list nothing changes here, so nothing is read after "Copied ..."; after Move to list
        only the moved line is taken out, and the line after it, now current, is read once, after "Moved ...". NVDA
        queues TobyMap's words and reads a focus change after them; rebuilding the list read the current line
        again."""
        self.items = listing["items"]
        labels = [i["label"] for i in self.items]
        shown = [self.list.item(k).text() for k in range(self.list.count())]
        current = listing["current"] if self.items else -1
        self.list.blockSignals(True)
        gone = next((k for k in range(len(shown)) if shown[:k] + shown[k + 1:] == labels), None) \
            if len(shown) == len(labels) + 1 else None
        if gone is not None:
            self.list.takeItem(gone)
        elif shown != labels:
            self.list.clear()
            self.list.addItems(labels)
        if self.list.currentRow() != current:
            self.list.setCurrentRow(current)
        self.list.blockSignals(False)
        self.list.setAccessibleDescription(listing["empty"])
        self._mark_buttons()

    def _mark_buttons(self) -> None:
        item = self.items[self.row] if 0 <= self.row < len(self.items) else None
        self.up_button.set_available(bool(item and item["up"]))
        self.down_button.set_available(bool(item and item["down"]))
        can_go = item is not None and bool(self.targets)
        self.copy_button.set_available(can_go)
        self.move_button.set_available(can_go)
        self.delete_button.set_available(item is not None)

    def move(self, by: int) -> None:
        self._do(self._commands["move"], list=self._li, index=self.row, by=by)
        self.list.setFocus()

    def _to(self, which: str) -> None:
        """Copy to list or Move to list. After Copy the focus stays where it is, so only "Copied ..." is said; after
        Move it goes to the list, on the bookmark after the one moved, read once after "Moved ..." (P5-T13ad)."""
        target = self.target.currentData()
        if target is not None and 0 <= self.row < len(self.items):
            self._do(self._commands[which], list=self._li, index=self.row, target=target)
        if which == "move_to":
            self.list.setFocus()

    def _enter(self) -> None:   # OK is the default button
        self.accept()

class LayersDialog(QDialog):
    """The layers list (SCP-6, SCP-7): a check box for each group and each layer under it, Space switches it,
    and a Settings button opens the selected layer's zoom range and crossing sound. While a group's box is clear, its
    layers cannot be changed, and keep their own boxes (P6-T84). OK keeps the changes, which `changes` lists as
    (layer or group id, {field: value}), one entry for each one changed; Cancel keeps none."""

    def __init__(self, parent, dialog: dict, check, speak=None):
        super().__init__(parent)
        self.dialog, self._check, self._speak = dialog, check, speak
        words = dialog["words"]
        self.setWindowTitle(dialog["title"])
        self.groups = {g["id"]: g for g in dialog["groups"]}
        self.layers = {l["id"]: dict(l) for g in dialog["groups"] for l in [g] + g["layers"]}
        self._start = {k: dict(v) for k, v in self.layers.items()}
        layout = QVBoxLayout(self)
        # The Information panel's tree, whose accessibility stays right as groups close (P2-T18b, DP135).
        self.tree = PanelTree()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(dialog["title"])
        self.items: dict[str, QTreeWidgetItem] = {}
        self.group_items: dict[str, QTreeWidgetItem] = {}
        for group in dialog["groups"]:
            top = self.group_items[group["id"]] = self._item(group)
            self.tree.addTopLevelItem(top)
            for layer in group["layers"]:
                child = self.items[layer["id"]] = self._item(layer)
                top.addChild(child)
                set_item_available(child, group["on"])
            top.setExpanded(True)
        layout.addWidget(self.tree)
        (self.settings_button,) = button_row(layout, [words["settings_button"]], default=False, cls=UnavailableButton)
        self.settings_button.on_press(self.open_settings)
        self.ok_button, self.cancel_button = button_row(layout, [words["ok"], words["cancel"]])
        self.ok_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        self.tree.itemChanged.connect(self._item_changed)
        self.tree.currentItemChanged.connect(lambda *_a: self._settings_available())
        first = self.tree.topLevelItem(0)   # the first group's heading, Boundaries (P6-T98)
        if first is not None:
            self.tree.setCurrentItem(first)
        self.resize(560, 460)
        self.tree.setFocus()

    @staticmethod
    def _item(entry: dict) -> QTreeWidgetItem:
        item = QTreeWidgetItem([entry["name"]])
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(0, Qt.CheckState.Checked if entry["on"] else Qt.CheckState.Unchecked)
        item.setData(0, Qt.ItemDataRole.UserRole, entry["id"])
        return item

    def _item_changed(self, item, _column):
        entry = self.layers[item.data(0, Qt.ItemDataRole.UserRole)]
        on = item.checkState(0) == Qt.CheckState.Checked
        if on == entry["on"]:
            return   # drawn grey, or no longer: not ticked or cleared
        entry["on"] = on
        self.tree.blockSignals(True)   # their boxes do not change, so screen readers are not told they did
        for i in range(item.childCount()):   # a group's layers can be changed only while it is on
            set_item_available(item.child(i), on)
        self.tree.blockSignals(False)
        self._settings_available()

    def _settings_available(self) -> None:
        """The settings of a layer whose group is off cannot be changed either, and a group's heading has none
        (P6-T99), but for the Bookmarks one, which has the layer's."""
        item = self.tree.currentItem()
        group = item.parent() if item is not None else None
        if group is not None:
            available = group.checkState(0) == Qt.CheckState.Checked
        else:
            available = item is not None and self.groups[self.selected_layer()]["settings"]
        self.settings_button.set_available(available)

    def selected_layer(self) -> str | None:
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None

    def open_settings(self):
        layer_id = self.selected_layer()
        box = LayerSettingsDialog(self, self.layers[layer_id], self.dialog, self._check, self._speak)
        box.accepted.connect(lambda: self.layers[layer_id].update(box.values()))
        box.exec()
        self.tree.setFocus()

    def changes(self) -> list[tuple[str, dict]]:
        out = []
        for layer_id, now in self.layers.items():
            changed = {f: now.get(f) for f in ("on", "min_zoom_m", "max_zoom_m", "crossing_earcon", "sound", "outline")
                       if now.get(f) != self._start[layer_id].get(f)}
            if changed:
                out.append((layer_id, changed))
        return out


class SoundFileField(QWidget):
    """Your own sound file for an earcon (P2-T8, SON-8): its path, Choose file and Use the
    default. A chosen file that is not a WAV sound TobyMap can play is refused, and you are
    told why, so the sound is not changed. The words stay on screen under the field and take
    the focus: spoken alone, NVDA read the focus coming back from the file dialog over them
    (PO note on checklist 14.5)."""

    def __init__(self, value: str, field: dict, words: dict, speak=None, choose=None):
        super().__init__()
        from desktop.sounds import readable_wav

        self._readable, self._speak, self.words = readable_wav, speak, words
        self._choose_dialog = choose or self._ask
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        column.addLayout(row)
        self.edit = QLineEdit(value)
        self.choose_button = QPushButton(words["choose_file"])
        self.choose_button.setAccessibleName(words["choose_file_for"].format(name=field["name"]))
        self.default_button = QPushButton(words["use_default"])
        self.default_button.setAccessibleName(words["use_default_for"].format(name=field["name"]))
        for w in (self.edit, self.choose_button, self.default_button):
            row.addWidget(w)
        self.choose_button.clicked.connect(lambda: self.choose())
        self.default_button.clicked.connect(lambda: self.use_default())
        # Shown only when there is something to say; it can take the focus, so Tab and the
        # screen reader reach it, and its name is its words.
        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByKeyboard
                                             | Qt.TextInteractionFlag.TextSelectableByMouse)
        self.message.hide()
        column.addWidget(self.message)

    def _tell(self, text: str) -> None:
        self.message.setText(text)
        self.message.setAccessibleName(text)
        self.message.setVisible(bool(text))

    def setAccessibleName(self, name: str) -> None:   # the field's label goes on the path box
        self.edit.setAccessibleName(name)

    def show_for(self, field: dict, value: str) -> None:
        """The same controls for another earcon, chosen in the Earcons tab's list (P2-T17p): its
        file, and names that say which earcon they are for."""
        self.edit.setText(value)
        self.edit.setAccessibleName(field["label"])
        self.choose_button.setAccessibleName(self.words["choose_file_for"].format(name=field["name"]))
        self.default_button.setAccessibleName(self.words["use_default_for"].format(name=field["name"]))
        self._tell("")

    def _ask(self) -> str:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(self, self.choose_button.accessibleName(), self.edit.text(),
                                              self.words["sound_files"])
        return path

    def choose(self) -> None:
        path = self._choose_dialog()
        if not path:
            return
        if self._readable(Path(path)):
            self.edit.setText(path)
            self._tell("")
            self.choose_button.setFocus()
        else:
            self._tell(self.words["file_unreadable"].format(file=Path(path).name))
            self.message.setFocus()

    def use_default(self) -> None:
        self.edit.clear()
        self._tell("")
        self.edit.setFocus()

    def text(self) -> str:
        return self.edit.text()


class EarconsPage(QWidget):
    """The Earcons tab (P2-T17p; SON-6, SON-7, SON-8, DP163, desktop checklist 10.6). One list of
    every earcon, each with a check box to play it or not: Space ticks it. Below the list, one set
    of controls for the earcon chosen in it: its own volume, your own file (empty for the
    default), Browse and Default. Their labels and names say which earcon they are
    for. What is changed is kept for each earcon until OK or Cancel."""

    def __init__(self, tab: dict, values: dict, words: dict, speak=None):
        super().__init__()
        self.rows = tab["earcons"]
        self.fields = {f["id"]: f for f in tab["fields"]}
        self.values = {fid: values[fid] for fid in self.fields}
        self._row: dict | None = None
        layout = QVBoxLayout(self)
        label = QLabel(tab["list_label"])
        self.list = QListWidget()
        self.list.setAccessibleName(tab["list_label"])
        label.setBuddy(self.list)
        for r in self.rows:
            item = QListWidgetItem(r["label"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if self.values[r["on"]] else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        layout.addWidget(label)
        layout.addWidget(self.list)
        form = QFormLayout()
        self.volume_label, self.file_label = QLabel(), QLabel()
        self.volume = NumberBox()
        self.volume_label.setBuddy(self.volume)
        first = self.fields[self.rows[0]["file"]]
        self.file = SoundFileField("", first, words, speak=speak)
        self.file_label.setBuddy(self.file.edit)
        form.addRow(self.volume_label, self.volume)
        form.addRow(self.file_label, self.file)
        layout.addLayout(form)
        self.list.itemChanged.connect(self._ticked)
        self.list.currentRowChanged.connect(self._show)
        self.volume.valueChanged.connect(lambda v: self._keep("volume", v))
        self.file.edit.textChanged.connect(lambda text: self._keep("file", text))
        self.list.setCurrentRow(0)

    def _keep(self, which: str, value) -> None:
        if self._row is not None:
            self.values[self._row[which]] = value

    def _ticked(self, item) -> None:
        r = self.rows[self.list.row(item)]
        self.values[r["on"]] = item.checkState() == Qt.CheckState.Checked
        if r is self._row:
            self._enable(self.values[r["on"]])

    def _enable(self, on: bool) -> None:
        """An earcon switched off has its volume and file controls disabled, so Tab goes from the
        list straight to OK (P6-T89, the PO's request; P4-T17p had kept them in the Tab order)."""
        self.volume.setEnabled(on)
        self.file.setEnabled(on)

    def _show(self, i: int) -> None:
        if i < 0:
            return
        self._row = None    # nothing is kept while the controls change to the new earcon
        r = self.rows[i]
        volume = self.fields[r["volume"]]
        self.volume.setRange(int(volume["min"]), int(volume["max"]))
        self.volume.setValue(int(self.values[r["volume"]]))
        self.volume_label.setText(volume["label"])
        self.volume.setAccessibleName(volume["label"])
        self.file_label.setText(self.fields[r["file"]]["label"])
        self.file.show_for(self.fields[r["file"]], str(self.values[r["file"]]))
        self._row = r
        self._enable(bool(self.values[r["on"]]))


class LayerChecks(QGroupBox):
    """A setting of layers (P5-T13t): a group, named by the setting, with a check box for each layer the core offers,
    such as "Stop beside the road at" with Post boxes, benches and bins. Its value is the layers checked, with any
    layer already chosen that is not offered now, from a pack not open, kept. Hidden when nothing is offered."""

    def __init__(self, f: dict, value):
        super().__init__(f["label"])
        self.chosen = list(value or [])
        self.checks: dict[str, UnavailableCheckBox] = {}
        inner = QVBoxLayout(self)
        for lid, name in f.get("choices", []):
            check = UnavailableCheckBox(name)
            check.setChecked(lid in self.chosen)
            self.checks[lid] = check
            inner.addWidget(check)
        self.setVisible(bool(self.checks))

    def value(self) -> list:
        kept = [lid for lid in self.chosen if lid not in self.checks]
        return kept + [lid for lid, check in self.checks.items() if check.isChecked()]

    def set_available(self, available: bool) -> None:
        for check in self.checks.values():
            check.set_available(available)


class SettingsDialog(QDialog):
    """The settings, from the core's schema, with OK and Cancel (PLT-5, ACC-7)."""

    def __init__(self, parent, session, words: dict, export_cb=None, import_cb=None, reset_cb=None):
        super().__init__(parent)
        self.session, self.words = session, words
        self.setWindowTitle(words["settings_title"])
        schema = session.settings_schema()
        # The values as the dialog opened: OK sends only what was changed here, so a verbosity
        # preset sent first is not undone by its switches, which the core has just set (P2-T11).
        self._opened = dict(schema["values"])
        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName(words["settings_title"])
        self.controls: dict[str, QWidget] = {}
        self.earcons: EarconsPage | None = None
        for tab in schema["tabs"]:
            if tab.get("earcons"):    # one list, and one set of controls for its chosen earcon (P2-T17p)
                announcer = getattr(self.parent(), "announcer", None)
                page = self.earcons = EarconsPage(tab, schema["values"], words,
                                                  speak=announcer.speak if announcer is not None else None)
                tab = {**tab, "fields": []}
            else:
                page = QWidget()
            form = QFormLayout() if tab["fields"] else None
            if form is not None:
                page.setLayout(form)
            groups: dict[str, QFormLayout] = {}
            for f in tab["fields"]:
                control = self._control(f, schema["values"][f["id"]])
                control.setAccessibleName(f["label"])
                self.controls[f["id"]] = control
                if isinstance(control, LayerChecks):   # a group of its own, named by the setting (P5-T13t)
                    form.addRow(control)
                elif f.get("group"):   # shown together in a group, such as the kinds of stop (P5-T13s)
                    if f["group"] not in groups:
                        box = QGroupBox(f["group"])
                        groups[f["group"]] = QFormLayout(box)
                        form.addRow(box)
                    groups[f["group"]].addRow(f["label"], control)
                elif isinstance(control, SoundFileField):
                    # The label belongs to the path box. Given the whole field, Qt named what holds the box and
                    # its buttons too, and NVDA said it as a grouping before the box (P6-T92).
                    label = QLabel(f["label"])
                    label.setBuddy(control.edit)
                    form.addRow(label, control)
                else:
                    form.addRow(f["label"], control)
                self._depends(f, control)
            scroll = QScrollArea()   # the Earcons tab is taller than the dialog (P2-T8)
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            # Tab goes from the tabs straight to the first setting: the scroll area took the
            # focus first, and NVDA called it "grouping" (P2-T17g, ACC-1). It still scrolls to
            # the setting with the focus.
            scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            scroll.setWidget(page)
            self.tabs.addTab(scroll, tab["label"])
        self.keys_page = QWidget()
        key_layout = QVBoxLayout(self.keys_page)
        self.keymap_box = QComboBox()   # a key map applies at once, as a changed key does (P3-T31b)
        self.keymap_box.setAccessibleName(words["keymap_label"])
        for k in session.keymap_choices():
            self.keymap_box.addItem(k["label"], k["id"])
            if k["chosen"]:
                self.keymap_box.setCurrentIndex(self.keymap_box.count() - 1)
        self.keymap_box.currentIndexChanged.connect(self._choose_keymap)
        key_layout.addWidget(QLabel(words["keymap_label"]))
        key_layout.addWidget(self.keymap_box)
        self.key_list = QListWidget()
        self.key_list.setAccessibleName(words["keys_tab"])
        key_layout.addWidget(self.key_list)
        self.change_key = QPushButton(words["key_change"])
        self.change_key.clicked.connect(self._change_key)
        key_layout.addWidget(self.change_key)
        self.save_keys = QPushButton(words["keys_save"])
        self.save_keys.clicked.connect(self._save_keys)
        self.open_keys = QPushButton(words["keys_open"])
        self.open_keys.clicked.connect(self._open_keys)
        self.reset_keys = QPushButton(words["keys_reset"])
        self.reset_keys.clicked.connect(self._reset_keys)
        for b in (self.save_keys, self.open_keys, self.reset_keys):
            key_layout.addWidget(b)
        self.keys_message = QLabel("")
        self.keys_message.setAccessibleName(words["key_message"])
        self.keys_message.setWordWrap(True)
        key_layout.addWidget(self.keys_message)
        self._commands: list[dict] = []
        self._fill_keys()
        self.tabs.addTab(self.keys_page, words["keys_tab"])
        layout.addWidget(self.tabs)
        # The tab bar's scroll arrows, shown when the tabs do not fit, are not stops for Tab:
        # Left and Right on the tabs already go to every tab (P2-T17g).
        for arrow in self.tabs.tabBar().findChildren(QToolButton):
            arrow.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # Reset all settings comes after Cancel (the PO, 30 November 2026): it closes Settings, then asks.
        labels = [words["ok"], words["cancel"]] + ([words["reset_settings"]] if reset_cb else []) \
            + ([words["export"]] if export_cb else []) + ([words["import"]] if import_cb else [])
        buttons = button_row(layout, labels)
        self.ok_button, self.cancel_button = buttons[0], buttons[1]
        rest = buttons[2:]
        if reset_cb:
            self.reset_button = rest.pop(0)
            self.reset_button.clicked.connect(lambda: (self.reject(), reset_cb()))
        if export_cb:
            self.export_button = rest.pop(0)
            self.export_button.clicked.connect(export_cb)
        if import_cb:
            self.import_button = rest.pop(0)
            self.import_button.clicked.connect(lambda: (import_cb(), self.reject()))
        self.ok_button.clicked.connect(self.apply)
        self.cancel_button.clicked.connect(self.reject)
        self.resize(560, 460)
        self.tabs.setFocus()
        self.responses: list = []

    def _depends(self, f: dict, control) -> None:
        """A setting under a switch, such as each kind of stop under "Stop at points of interest" (P5-T13s), is
        unavailable while the switch is off: it stays in the Tab order and NVDA says "unavailable", and
        ticking it does nothing. A setting that needs a switch, such as the orientation beacon's volume, is disabled
        while the switch is off, and Tab passes over it (P6-T93)."""
        needed = self.controls.get(f.get("needs"))
        if isinstance(needed, QCheckBox):
            needed.toggled.connect(control.setEnabled)
            control.setEnabled(needed.isChecked())
        switch = self.controls.get(f.get("under"))
        if switch is None or not isinstance(switch, QCheckBox):
            return
        switch.toggled.connect(control.set_available)
        control.set_available(switch.isChecked())

    def _control(self, f: dict, value):
        if f["kind"] == "layers":
            return LayerChecks(f, value)
        if f["kind"] == "sound_file":
            announcer = getattr(self.parent(), "announcer", None)
            return SoundFileField(str(value), f, self.words, speak=announcer.speak if announcer is not None else None)
        if f["kind"] == "choice":
            box = QComboBox()
            for v, label in f["choices"]:
                box.addItem(label, v)
            box.setCurrentIndex(max(0, box.findData(value)))
            return box
        if f["kind"] == "yes_no":
            check = UnavailableCheckBox() if f.get("under") else QCheckBox()
            check.setChecked(bool(value))
            return check
        if f["kind"] == "number":
            step = f.get("step", 1)
            if step == int(step):
                spin = NumberBox()
                spin.setSingleStep(int(step))
                spin.setRange(int(f["min"]), int(f["max"]))
                spin.setValue(int(value))
            else:
                spin = DecimalBox()
                spin.setDecimals(len(str(step).rstrip("0").partition(".")[2]) or 1)   # 0.05 shows 0.25, not 0.3 (P5-T2i)
                spin.setSingleStep(float(step))
                spin.setRange(float(f["min"]), float(f["max"]))
                spin.setValue(float(value))
            return spin
        return QLineEdit(str(value))

    @staticmethod
    def _value(control):
        if isinstance(control, LayerChecks):
            return control.value()
        if isinstance(control, QComboBox):
            return control.currentData()
        if isinstance(control, QCheckBox):
            return control.isChecked()
        if isinstance(control, (QSpinBox, QDoubleSpinBox)):
            return control.value()
        return control.text()

    def _fill_keys(self, keep: int | None = None):
        self._commands = self.session.key_table()
        self.key_list.clear()
        for c in self._commands:
            key = c["key_text"] or self.words["no_key"]
            self.key_list.addItem(f"{c['label']}: {key}")
        self.key_list.setCurrentRow(keep if keep is not None else 0)

    def _keys_ran(self, response) -> None:
        """A key map, key file or reset command ran: its words are shown and spoken, the list is made again."""
        text = self._said_now(response)
        self.keys_message.setText(text)
        self.keys_message.setAccessibleDescription(text)
        self._fill_keys(self.key_list.currentRow())

    def _said_now(self, response) -> str:
        """Speak a response's words now and keep the response for Settings closing, without its words, so
        they are not said again then. Everything else it carries is still handled on close."""
        text = " ".join(a["text"] for a in response.announcements)
        announcer = getattr(self.parent(), "announcer", None)
        if text and announcer is not None:
            announcer.speak(text, "assertive")
        response.announcements = []
        self.responses.append(response)
        return text

    def _show_chosen_keymap(self) -> None:
        self.keymap_box.blockSignals(True)
        for k in self.session.keymap_choices():
            if k["chosen"]:
                self.keymap_box.setCurrentIndex(self.keymap_box.findData(k["id"]))
        self.keymap_box.blockSignals(False)

    def _choose_keymap(self, _index=None):
        self._keys_ran(self.session.run("keys.keymap", keymap=self.keymap_box.currentData()))

    def _reset_keys(self):
        self._keys_ran(self.session.run("keys.reset"))

    def _save_keys(self):
        name, _ = QFileDialog.getSaveFileName(self, self.words["keys_save"], self.words["key_file_name"],
                                              self.words["key_files"])
        if name:
            with open(name, "w", encoding="utf-8") as f:
                f.write(self.session.key_file())

    def _open_keys(self):
        name, _ = QFileDialog.getOpenFileName(self, self.words["keys_open"], "", self.words["key_files"])
        if not name:
            return
        try:
            with open(name, encoding="utf-8") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError):
            text = ""   # not readable: the core says it is not a key file
        self._keys_ran(self.session.run("keys.open", text=text))
        self._show_chosen_keymap()

    def _change_key(self):
        row = self.key_list.currentRow()
        if row < 0:
            return
        announcer = getattr(self.parent(), "announcer", None)
        dialog = KeyCaptureDialog(self, self.session, self._commands[row], self.words,
                                  speak=announcer.speak if announcer is not None else None)
        dialog.exec()
        response = getattr(dialog, "result_response", None)
        if response is not None:
            if response.settings_changed:
                self._said_now(response)   # the new key is said now, not when Settings closes
            else:
                response.announcements = []   # a refusal: the capture dialog has already said it
                self.responses.append(response)
        self._fill_keys(row)
        self.key_list.setFocus()

    def apply(self):
        values = {field_id: self._value(control) for field_id, control in self.controls.items()}
        if self.earcons is not None:
            values.update(self.earcons.values)
        for field_id, value in values.items():
            if value != self._opened.get(field_id):
                self.responses.append(self.session.run("settings.set", field=field_id, value=value))
        self.accept()


class PackManagerDialog(QDialog):
    """P (P4-T6d; PCK-2, ACC-7): the packs, each with its name, size, date and state, and Install, Update, Remove,
    Cancel download (P4-T6f) and Close, in that Tab order after the list. A button that cannot act on the chosen line is unavailable: it stays in
    the Tab order and NVDA says "unavailable". The catalogue is read on a thread of its own from the address the core
    gives, and the core builds every line and says what each button may do. Remove asks first, in a ConfirmBox with
    Cancel the default. Every word comes from the core."""

    def __init__(self, parent, dialog: dict, run, handle, speak=None, fetch=None, status=None, choose=None, move=None):
        super().__init__(parent)
        self._dialog, self._run, self._handle, self._speak, self._fetch = dialog, run, handle, speak, fetch
        self._choose, self._move = choose, move   # the folder box and the move itself, for Move packs folder (P4-T6g)
        self._status = status   # the shell's downloads and .part files, handed with every listing (P4-T6f)
        self._commands = dialog["commands"]
        self.items: list[dict] = []
        self.child_box: QDialog | None = None
        self._open = True
        words = dialog["words"]
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        self.help = QLabel(dialog["help"])
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        self.list = QListWidget()
        self.list.setAccessibleName(words["list"])
        self.list.setAccessibleDescription(dialog["help"])
        layout.addWidget(self.list)
        self.note = QLabel(words["loading"])
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.space = QLineEdit(dialog["lines"].get("space", ""))   # the packs folder and its free space (P4-T6g); a
        self.space.setReadOnly(True)                               # read-only field, so Tab brings NVDA to it (P4-T17ag)
        self.space.setAccessibleName(words["space_name"])
        self.space.setCursorPosition(0)
        layout.addWidget(self.space)
        labels = [words["install"], words["update"], words["remove"], words["cancel"]]
        if dialog.get("can_move"):
            labels.append(words["move"])
        buttons = button_row(layout, labels + [words["close"]], default=False, cls=UnavailableButton)
        self.install_button, self.update_button, self.remove_button, self.cancel_button = buttons[:4]
        self.close_button = buttons[-1]
        self.move_button = buttons[4] if dialog.get("can_move") else None
        if self.move_button is not None:
            self.move_button.on_press(self._move_folder)
        for button, command in ((self.install_button, "install"), (self.update_button, "update"),
                                (self.remove_button, "remove"), (self.cancel_button, "cancel")):
            button.on_press(lambda c=command: self._press(c))
        self.close_button.clicked.connect(self.reject)
        self.list.currentRowChanged.connect(self._mark)
        self.resize(640, 420)
        self.fill(dialog["lines"])
        self.list.setFocus()
        self._load()

    # The lines ---------------------------------------------------------------------------------

    def fill(self, listing: dict) -> None:
        self.items = listing["items"]
        self.list.blockSignals(True)
        self.list.clear()
        self.list.addItems([i["label"] for i in self.items])
        if self.items:
            self.list.setCurrentRow(listing["current"])
        self.list.blockSignals(False)
        self.note.setText(listing["note"] or listing["none"])
        self.space.setText(listing.get("space", ""))
        self.space.setCursorPosition(0)
        self._mark(self.list.currentRow())

    def _mark(self, row: int) -> None:
        item = self.items[row] if 0 <= row < len(self.items) else {}
        self.install_button.set_available(bool(item.get("install")))
        self.update_button.set_available(bool(item.get("update")))
        self.remove_button.set_available(bool(item.get("remove")))
        self.cancel_button.set_available(bool(item.get("cancel")))

    # The catalogue ------------------------------------------------------------------------------

    def _listing(self, **args) -> None:
        self._apply(self._run(self._commands["listing"], **args, **(self._status() if self._status else {})))

    def _load(self) -> None:
        url = self._dialog["catalogue_urls"]["desktop"]
        if not url or self._fetch is None:
            self._listing(unset=True)
            return
        self._fetch(url, self._got)

    def _got(self, text: str, ok: bool) -> None:
        if not self._open:   # closed while it was being read
            return
        self._listing(**({"text": text} if ok else {"failed": True}), index=self.list.currentRow())

    def refresh(self) -> None:
        """The lines again from the last catalogue, after a pack was installed, removed or its download stopped."""
        if self._open:
            self._listing(index=self.list.currentRow())

    # The buttons --------------------------------------------------------------------------------

    def _press(self, command: str) -> None:
        response = self._run(self._commands[command], index=self.list.currentRow())
        if response.dialog and response.dialog.get("kind") == "confirm":
            box = ConfirmBox(self, response.dialog)
            self.child_box = box
            box.finished.connect(lambda _r, b=box, d=response.dialog: self._asked(b, d))
            box.open()
            return
        self._apply(response)

    def _move_folder(self) -> None:
        """Move packs folder: the standard folder box, then the window does the move (P4-T6g)."""
        if self._choose is None or self._move is None:
            return
        chosen = self._choose(self, self._dialog["words"]["move_choose"], str(self._dialog.get("start", "")))
        if chosen:
            self._move(chosen)
            self.refresh()
        self.list.setFocus()

    def _asked(self, box, dialog: dict) -> None:
        self.child_box = None
        if box.confirmed:
            self._apply(self._run(dialog["submit"]))
        self.list.setFocus()

    def _apply(self, response) -> None:
        self._handle(response)
        if response.pack_manager is not None:
            self.fill(response.pack_manager)

    def done(self, result):
        self._open = False
        super().done(result)


class ReportModel(QAbstractListModel):
    """The report's rows, asked for from the core only as they come into view (P4-T17ba2, DP227): data() reads the
    run of rows holding the one asked for, once, so a list of 30,000 rows is never made whole."""

    def __init__(self, rows, run_length: int):
        super().__init__()
        self._rows, self._run = rows, max(1, int(run_length))
        self._count = 0
        self._cache: dict[int, str] = {}

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self._count

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return None
        row = index.row()
        if row not in self._cache:
            start = row - row % self._run
            for r in self._rows(start, self._run):
                self._cache[r["row"]] = r["label"]
        return self._cache.get(row, "")

    def reset(self, count: int) -> None:
        self.beginResetModel()
        self._count = int(count)
        self._cache.clear()
        self.endResetModel()


class ReportDialog(QDialog):
    """The report of a long list (P4-T17ba2; INF-10, DP227, ACC-7): the order, the filter, the count shown, the
    rows (a list that fills only the rows in view, with the chosen row's place, such as "1 of 30,285"), Go to and
    Close. The core makes every word, the order and the rows; `run` is session.run, `rows` is session.report_rows,
    `position` is session.report_position and `handle` is the window's, which speaks what the core says. Enter on a
    row goes to it. Close, Escape and the window's close button all run the core's close."""

    FILTER_DELAY_MS = 200

    def __init__(self, parent, dialog: dict, run, rows, position, handle):
        from PySide6.QtCore import QTimer

        super().__init__(parent)
        self._dialog, self._run, self._position, self._handle = dialog, run, position, handle
        self.response = None
        self._ended = False
        self._rev = None
        words = dialog["words"]
        self.setWindowTitle(dialog["title"])
        layout = QVBoxLayout(self)
        help_label = QLabel(dialog["help"])
        help_label.setWordWrap(True)
        layout.addWidget(help_label)
        sort_label = QLabel(words["sort_label"])
        layout.addWidget(sort_label)
        self.sort = QComboBox()
        self.sort.setAccessibleName(words["sort_label"])
        for s in dialog["sorts"]:
            self.sort.addItem(s["label"], s["id"])
        self.sort.setCurrentIndex(max(0, self.sort.findData(dialog.get("sort"))))
        sort_label.setBuddy(self.sort)
        layout.addWidget(self.sort)
        filter_label = QLabel(words["filter_label"])
        layout.addWidget(filter_label)
        self.filter = QLineEdit()
        self.filter.setAccessibleName(words["filter_label"])
        filter_label.setBuddy(self.filter)
        layout.addWidget(self.filter)
        self.shown = QLabel("")
        layout.addWidget(self.shown)
        list_label = QLabel(words["list_label"])
        layout.addWidget(list_label)
        self.model = ReportModel(rows, dialog.get("rows", 25))
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setUniformItemSizes(True)   # so only the rows in view are asked for
        self.list.setEditTriggers(QListView.EditTrigger.NoEditTriggers)
        self.list.setAccessibleName(words["list_label"])
        list_label.setBuddy(self.list)
        layout.addWidget(self.list)
        self.place = QLabel("")
        layout.addWidget(self.place)
        self.go_button, self.close_button = button_row(layout, [words["go"], words["close"]], default=False)
        self.go_button.clicked.connect(self.go_to_selected)
        self.close_button.clicked.connect(self.reject)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.FILTER_DELAY_MS)
        self._timer.timeout.connect(self._filter_now)
        self.filter.textChanged.connect(lambda _t: self._timer.start())
        self.sort.currentIndexChanged.connect(lambda _i: self._sort_now())
        self.list.activated.connect(lambda _i: self.go_to_selected())
        self.list.installEventFilter(self)
        self.list.selectionModel().currentChanged.connect(lambda *_: self._place())
        self.resize(640, 520)
        self.update_state(dialog["state"])
        self.list.setFocus()

    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent

        if obj is self.list and event.type() == QEvent.Type.KeyPress and not event.modifiers() \
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.go_to_selected()
            return True
        return super().eventFilter(obj, event)

    def update_state(self, state: dict) -> None:
        """The core's list after a change: the rows asked for again when they changed, the count shown, the order
        in force. The chosen row stays where it was."""
        if not state.get("open"):
            return
        if state["rev"] != self._rev:
            self._rev = state["rev"]
            row = self.list.currentIndex().row()
            self.model.reset(state["shown"])
            if state["shown"]:
                self.list.setCurrentIndex(self.model.index(min(max(row, 0), state["shown"] - 1)))
        self.shown.setText(state["shown_text"])
        self.shown.setAccessibleName(state["shown_text"])
        i = self.sort.findData(state["sort"])
        if i >= 0 and i != self.sort.currentIndex():
            self.sort.blockSignals(True)
            self.sort.setCurrentIndex(i)
            self.sort.blockSignals(False)
        self._place()

    def _place(self) -> None:
        """The chosen row's place, such as "1 of 30,285", shown and held as the list's description."""
        index = self.list.currentIndex()
        text = self._position(index.row()) if index.isValid() else ""
        self.place.setText(text)
        self.list.setAccessibleDescription(text)

    def _sort_now(self) -> None:
        self._apply(self._run(self._dialog["sort_command"], sort=self.sort.currentData()))

    def _filter_now(self) -> None:
        self._apply(self._run(self._dialog["filter_command"], text=self.filter.text()))

    def _apply(self, response) -> None:
        self._handle(response)
        if response.report is not None:
            self.update_state(response.report)

    def go_to_selected(self) -> None:
        if self.response is not None or self._ended:   # Enter can reach the list and the dialog: go once
            return
        if self._timer.isActive():
            self._timer.stop()
            self._filter_now()
        row = self.list.currentIndex().row()
        if row < 0:
            return
        response = self._run(self._dialog["go"], row=row)
        if response.report is None or response.report.get("open", True):   # nothing to go to
            return
        self._ended = True
        self.response = response
        self.accept()

    def reject(self) -> None:   # Close, Escape and the window's close button
        self._timer.stop()
        if not self._ended:
            self._ended = True
            self._handle(self._run(self._dialog["close"]))
        super().reject()
