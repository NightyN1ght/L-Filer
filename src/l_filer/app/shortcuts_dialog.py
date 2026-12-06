from __future__ import annotations

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from l_filer.core.shortcuts import PORTABLE, ShortcutManager


class ShortcutsDialog(QDialog):
    def __init__(self, shortcuts: ShortcutManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.shortcuts = shortcuts
        self._busy = False  # évite les boucles quand une boîte de message vole le focus
        self.setWindowTitle("Raccourcis clavier")
        self.resize(560, 460)

        self.edits: dict[str, QKeySequenceEdit] = {}
        form = QFormLayout()
        for definition in shortcuts.definitions:
            edit = QKeySequenceEdit()
            edit.setMaximumSequenceLength(1)
            edit.editingFinished.connect(lambda i=definition.id: self._on_edited(i))

            clear_btn = QPushButton("Retirer")
            clear_btn.clicked.connect(lambda _checked=False, i=definition.id: self._assign(i, ""))
            default_btn = QPushButton("Par défaut")
            default_btn.clicked.connect(lambda _checked=False, i=definition.id: self._on_default(i))

            row = QHBoxLayout()
            row.addWidget(edit, 1)
            row.addWidget(clear_btn)
            row.addWidget(default_btn)
            form.addRow(definition.label, row)
            self.edits[definition.id] = edit

        hint = QLabel(
            "Clique dans un champ puis tape la combinaison voulue. Une combinaison déjà utilisée "
            "par une autre action est refusée. Pour éviter de masquer Ctrl+C, Ctrl+V ou Ctrl+Z, "
            "préfère des combinaisons avec Ctrl+Maj ou Alt."
        )
        hint.setWordWrap(True)

        reset_all_btn = QPushButton("Tout réinitialiser")
        close_btn = QPushButton("Fermer")
        buttons = QHBoxLayout()
        buttons.addWidget(reset_all_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addStretch(1)
        layout.addLayout(buttons)

        reset_all_btn.clicked.connect(self._reset_all)
        close_btn.clicked.connect(self.accept)

        self._refresh()

    def _refresh(self) -> None:
        for action_id, edit in self.edits.items():
            texts = self.shortcuts.texts(action_id)
            edit.blockSignals(True)
            edit.setKeySequence(QKeySequence(texts[0] if texts else ""))
            edit.blockSignals(False)

    def _on_edited(self, action_id: str) -> None:
        text = self.edits[action_id].keySequence().toString(PORTABLE)
        current = self.shortcuts.texts(action_id)
        if text == (current[0] if current else ""):
            return  # rien n'a changé (par exemple simple perte de focus)
        self._assign(action_id, text)

    def _assign(self, action_id: str, text: str) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            try:
                conflict = self.shortcuts.set(action_id, text)
            except ValueError as exc:
                QMessageBox.warning(self, "Raccourci invalide", str(exc))
                conflict = None
            if conflict is not None:
                QMessageBox.warning(
                    self,
                    "Raccourci déjà utilisé",
                    f"« {text} » est déjà utilisé par « {self.shortcuts.label(conflict)} ».",
                )
            self._refresh()
        finally:
            self._busy = False

    def _on_default(self, action_id: str) -> None:
        conflict = self.shortcuts.reset(action_id)
        if conflict is not None:
            QMessageBox.warning(
                self,
                "Raccourci déjà utilisé",
                "Le raccourci par défaut est déjà utilisé par "
                f"« {self.shortcuts.label(conflict)} ».",
            )
        self._refresh()

    def _reset_all(self) -> None:
        self.shortcuts.reset_all()
        self._refresh()