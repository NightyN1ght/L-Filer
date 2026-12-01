from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from l_filer.core.module_manager import ModuleManager

log = logging.getLogger(__name__)

MODULE_ID_ROLE = Qt.ItemDataRole.UserRole


class MainWindow(QMainWindow):
    def __init__(self, manager: ModuleManager) -> None:
        super().__init__()
        self.manager = manager
        self._widgets: dict[str, QWidget] = {}

        self.setWindowTitle("L-Filer")
        self.resize(1000, 650)

        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(220)
        self.stack = QStackedWidget()

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self._populate()
        self.sidebar.currentItemChanged.connect(self._on_selection)
        if self.sidebar.count():
            self.sidebar.setCurrentRow(0)

    def _populate(self) -> None:
        for module in self.manager.modules:
            item = QListWidgetItem(module.info.name)
            item.setData(MODULE_ID_ROLE, module.info.id)
            item.setToolTip(module.info.description)
            self.sidebar.addItem(item)

    def _on_selection(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            return
        module_id = current.data(MODULE_ID_ROLE)
        if not self.manager.enable(module_id):
            return
        if module_id not in self._widgets:
            module = next(m for m in self.manager.modules if m.info.id == module_id)
            try:
                widget = module.create_widget()
            except Exception:
                log.exception("create_widget a échoué pour %s", module_id)
                return
            self._widgets[module_id] = widget
            self.stack.addWidget(widget)
        self.stack.setCurrentWidget(self._widgets[module_id])