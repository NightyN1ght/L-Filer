from __future__ import annotations

import re

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from l_filer.core.theme import ThemeManager

COLOR_TOKENS = [
    ("accent", "Couleur d'accent"),
    ("accent_text", "Texte sur l'accent"),
    ("bg", "Fond"),
    ("surface", "Surfaces"),
    ("text", "Texte"),
    ("text_muted", "Texte secondaire"),
    ("border", "Bordures"),
]


def _points(value: str) -> int:
    match = re.match(r"\d+", value.strip())
    return int(match.group()) if match else 10


def _swatch(color: str) -> QIcon:
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor(color))
    return QIcon(pixmap)


class AppearanceDialog(QDialog):
    def __init__(
        self, themes: ThemeManager, module_names: dict[str, str], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.themes = themes
        self.setWindowTitle("Apparence")
        self.resize(420, 360)

        self.scope = QComboBox()
        self.scope.addItem("Toute l'application", None)
        for module_id, name in module_names.items():
            self.scope.addItem(f"Module : {name}", module_id)

        self.theme_combo = QComboBox()
        for theme in themes.themes:
            self.theme_combo.addItem(theme.name, theme.id)

        self.color_buttons: dict[str, QPushButton] = {}
        form = QFormLayout()
        form.addRow("Portée", self.scope)
        form.addRow("Thème de base", self.theme_combo)
        for token, label in COLOR_TOKENS:
            button = QPushButton()
            button.clicked.connect(lambda _checked=False, t=token: self._pick_color(t))
            self.color_buttons[token] = button
            form.addRow(label, button)

        self.font_spin = QSpinBox()
        self.font_spin.setRange(6, 32)
        self.font_spin.setSuffix(" pt")
        form.addRow("Taille du texte", self.font_spin)

        hint = QLabel("Le thème de base est commun à toute l'application.")
        hint.setWordWrap(True)

        reset_btn = QPushButton("Réinitialiser cette portée")
        close_btn = QPushButton("Fermer")
        buttons = QHBoxLayout()
        buttons.addWidget(reset_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addStretch(1)
        layout.addLayout(buttons)

        self.scope.currentIndexChanged.connect(lambda _index: self._refresh())
        self.theme_combo.activated.connect(self._on_theme_chosen)
        self.font_spin.valueChanged.connect(self._on_font_changed)
        reset_btn.clicked.connect(self._reset)
        close_btn.clicked.connect(self.accept)

        self._refresh()

    def _scope_id(self) -> str | None:
        return self.scope.currentData()

    def _refresh(self) -> None:
        module_id = self._scope_id()
        tokens = self.themes.tokens_for(module_id)

        self.theme_combo.blockSignals(True)
        self.font_spin.blockSignals(True)
        self.theme_combo.setCurrentIndex(max(self.theme_combo.findData(self.themes.current.id), 0))
        self.theme_combo.setEnabled(module_id is None)
        self.font_spin.setValue(_points(tokens.get("font_size", "10pt")))
        self.theme_combo.blockSignals(False)
        self.font_spin.blockSignals(False)

        for token, button in self.color_buttons.items():
            value = tokens.get(token, "#000000")
            button.setText(value)
            button.setIcon(_swatch(value))

    def _on_theme_chosen(self, _index: int) -> None:
        self.themes.set_theme(self.theme_combo.currentData())
        self._refresh()

    def _on_font_changed(self, value: int) -> None:
        self.themes.set_override("font_size", f"{value}pt", self._scope_id())
        self._refresh()

    def _pick_color(self, token: str) -> None:
        module_id = self._scope_id()
        current = self.themes.tokens_for(module_id).get(token, "#000000")
        color = QColorDialog.getColor(QColor(current), self, "Choisir une couleur")
        if color.isValid():
            self.themes.set_override(token, color.name(), module_id)
            self._refresh()

    def _reset(self) -> None:
        self.themes.reset_overrides(self._scope_id())
        self._refresh()