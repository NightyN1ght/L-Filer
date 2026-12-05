from __future__ import annotations

import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from l_filer.app.appearance_dialog import AppearanceDialog
from l_filer.app.modules_dialog import ModulesDialog
from l_filer.core.module_manager import ModuleManager
from l_filer.core.theme import ThemeManager

log = logging.getLogger(__name__)

MODULE_ID_ROLE = Qt.ItemDataRole.UserRole


class MainWindow(QMainWindow):
    def __init__(self, manager: ModuleManager, themes: ThemeManager) -> None:
        super().__init__()
        self.manager = manager
        self.themes = themes
        self._widgets: dict[str, QWidget] = {}

        self.setWindowTitle("L-Filer")
        self.resize(1000, 650)

        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(220)
        self.stack = QStackedWidget()

        self.placeholder = QLabel("Aucun module actif.\nParamètres → Gérer les modules…")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.placeholder)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self._build_menu()

        for module in self.manager.modules:  # tout est activé au démarrage
            self.manager.enable(module.info.id)

        self.sidebar.currentItemChanged.connect(self._on_selection)
        self._refresh_sidebar()

    def _build_menu(self) -> None:
        settings_menu = self.menuBar().addMenu("Paramètres")

        modules_action = QAction("Gérer les modules…", self)
        modules_action.setShortcut(QKeySequence("Ctrl+M"))
        modules_action.triggered.connect(self._open_modules_dialog)
        settings_menu.addAction(modules_action)

        appearance_action = QAction("Apparence…", self)
        appearance_action.setShortcut(QKeySequence("Ctrl+T"))
        appearance_action.triggered.connect(self._open_appearance_dialog)
        settings_menu.addAction(appearance_action)

    def _open_modules_dialog(self) -> None:
        dialog = ModulesDialog(self.manager, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._apply_states(dialog.states())

    def _open_appearance_dialog(self) -> None:
        names = {
            m.info.id: m.info.name
            for m in self.manager.modules
            if self.manager.is_enabled(m.info.id)
        }
        AppearanceDialog(self.themes, names, self).exec()

    def _apply_states(self, states: dict[str, bool]) -> None:
        failed: list[str] = []
        for module_id, wanted in states.items():
            enabled = self.manager.is_enabled(module_id)
            if wanted and not enabled:
                if not self.manager.enable(module_id):
                    failed.append(module_id)
            elif not wanted and enabled:
                self.manager.disable(module_id)
                widget = self._widgets.pop(module_id, None)
                if widget is not None:
                    self.stack.removeWidget(widget)
                    widget.deleteLater()
        self._refresh_sidebar()
        if failed:
            self.statusBar().showMessage(
                f"Activation impossible : {', '.join(failed)} (voir les logs)", 6000
            )

    def _refresh_sidebar(self) -> None:
        current = self.sidebar.currentItem()
        current_id = current.data(MODULE_ID_ROLE) if current else None

        self.sidebar.blockSignals(True)
        self.sidebar.clear()
        row_to_select = 0
        for module in self.manager.modules:
            if not self.manager.is_enabled(module.info.id):
                continue
            item = QListWidgetItem(module.info.name)
            item.setData(MODULE_ID_ROLE, module.info.id)
            item.setToolTip(module.info.description)
            self.sidebar.addItem(item)
            if module.info.id == current_id:
                row_to_select = self.sidebar.count() - 1
        self.sidebar.blockSignals(False)

        if self.sidebar.count():
            self.sidebar.setCurrentRow(row_to_select)
            self._show_module(self.sidebar.currentItem().data(MODULE_ID_ROLE))
        else:
            self.stack.setCurrentWidget(self.placeholder)

    def _ensure_widget(self, module_id: str) -> QWidget | None:
        if module_id in self._widgets:
            return self._widgets[module_id]
        module = next(m for m in self.manager.modules if m.info.id == module_id)
        try:
            widget = module.create_widget()
        except Exception:
            log.exception("create_widget a échoué pour %s", module_id)
            return None
        self._widgets[module_id] = widget
        self.stack.addWidget(widget)
        return widget

    def _show_module(self, module_id: str) -> None:
        widget = self._ensure_widget(module_id)
        self.stack.setCurrentWidget(widget or self.placeholder)

    def _on_selection(self, current: QListWidgetItem | None, _previous) -> None:
        if current is not None:
            self._show_module(current.data(MODULE_ID_ROLE))