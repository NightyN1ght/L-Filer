from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from l_filer.core.module_manager import ModuleManager

MODULE_ID_ROLE = Qt.ItemDataRole.UserRole


class ModulesDialog(QDialog):
    def __init__(self, manager: ModuleManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Gérer les modules")
        self.resize(460, 340)

        self.list = QListWidget()
        for module in manager.modules:
            info = module.info
            item = QListWidgetItem(f"{info.name} (v{info.version})")
            item.setData(MODULE_ID_ROLE, info.id)
            item.setToolTip(info.description)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            enabled = manager.is_enabled(info.id)
            item.setCheckState(Qt.CheckState.Checked if enabled else Qt.CheckState.Unchecked)
            self.list.addItem(item)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Coche les modules à activer :"))
        layout.addWidget(self.list, 1)

        if manager.errors:
            failed = ", ".join(manager.errors)
            error_label = QLabel(f"Modules non chargés (voir les logs) : {failed}")
            error_label.setWordWrap(True)
            layout.addWidget(error_label)

        layout.addWidget(buttons)

    def states(self) -> dict[str, bool]:
        result: dict[str, bool] = {}
        for i in range(self.list.count()):
            item = self.list.item(i)
            result[item.data(MODULE_ID_ROLE)] = item.checkState() == Qt.CheckState.Checked
        return result