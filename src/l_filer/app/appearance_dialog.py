from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from l_filer.core.theme import ThemeManager, slugify

COLOR_TOKENS = [
    ("accent", "Couleur d'accent"),
    ("accent_text", "Texte sur l'accent"),
    ("bg", "Fond"),
    ("surface", "Surfaces"),
    ("text", "Texte"),
    ("text_muted", "Texte secondaire"),
    ("border", "Bordures"),
]

# (token, libellé, minimum, maximum, unité, valeur par défaut)
NUMBER_TOKENS = [
    ("font_size", "Taille du texte", 6, 32, "pt", 10),
    ("radius", "Arrondi des coins", 0, 24, "px", 6),
    ("border_width", "Épaisseur des bordures", 0, 6, "px", 1),
]

DENSITIES = [
    ("compact", "Compact"),
    ("normal", "Normal"),
    ("comfortable", "Confortable"),
]


def _number(value: str, default: int) -> int:
    match = re.match(r"\d+", value.strip())
    return int(match.group()) if match else default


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
        self.resize(460, 740)

        self.scope = QComboBox()
        self.scope.addItem("Toute l'application", None)
        for module_id, name in module_names.items():
            self.scope.addItem(f"Module : {name}", module_id)

        self.follow_check = QCheckBox("Suivre le thème clair/sombre du système")
        self.theme_combo = QComboBox()
        self._reload_theme_list()

        form = QFormLayout()
        form.addRow("Portée", self.scope)
        form.addRow(self.follow_check)
        form.addRow("Thème de base", self.theme_combo)

        self.color_buttons: dict[str, QPushButton] = {}
        for token, label in COLOR_TOKENS:
            button = QPushButton()
            button.clicked.connect(lambda _checked=False, t=token: self._pick_color(t))
            self.color_buttons[token] = button
            form.addRow(label, button)

        self.font_combo = QFontComboBox()
        form.addRow("Police", self.font_combo)

        self.spins: dict[str, QSpinBox] = {}
        for token, label, low, high, unit, _default in NUMBER_TOKENS:
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setSuffix(f" {unit}")
            spin.valueChanged.connect(
                lambda value, t=token, u=unit: self._on_number_changed(t, value, u)
            )
            self.spins[token] = spin
            form.addRow(label, spin)

        self.density_combo = QComboBox()
        for key, label in DENSITIES:
            self.density_combo.addItem(label, key)
        form.addRow("Densité", self.density_combo)

        save_btn = QPushButton("Enregistrer comme thème…")
        export_btn = QPushButton("Exporter…")
        import_btn = QPushButton("Importer…")
        self.theme_buttons = [save_btn, export_btn, import_btn]
        theme_row = QHBoxLayout()
        for button in self.theme_buttons:
            theme_row.addWidget(button)

        hint = QLabel(
            "Le thème de base, le suivi du système et les thèmes personnalisés concernent toute "
            "l'application. Le suivi du système bascule entre les thèmes « Sombre » et « Clair »."
        )
        hint.setWordWrap(True)

        reset_btn = QPushButton("Réinitialiser cette portée")
        close_btn = QPushButton("Fermer")
        buttons = QHBoxLayout()
        buttons.addWidget(reset_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addLayout(theme_row)
        layout.addWidget(hint)
        layout.addStretch(1)
        layout.addLayout(buttons)

        self.scope.currentIndexChanged.connect(lambda _index: self._refresh())
        self.follow_check.toggled.connect(self._on_follow_toggled)
        self.theme_combo.activated.connect(self._on_theme_chosen)
        self.font_combo.currentFontChanged.connect(self._on_font_chosen)
        self.density_combo.activated.connect(self._on_density_chosen)
        save_btn.clicked.connect(self._save_theme)
        export_btn.clicked.connect(self._export_theme)
        import_btn.clicked.connect(self._import_theme)
        reset_btn.clicked.connect(self._reset)
        close_btn.clicked.connect(self.accept)

        self._refresh()

    def _scope_id(self) -> str | None:
        return self.scope.currentData()

    def _reload_theme_list(self) -> None:
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()
        for theme in self.themes.themes:
            self.theme_combo.addItem(theme.name, theme.id)
        self.theme_combo.blockSignals(False)

    def _refresh(self) -> None:
        module_id = self._scope_id()
        tokens = self.themes.tokens_for(module_id)
        global_scope = module_id is None

        blocked = [self.follow_check, self.theme_combo, self.font_combo, *self.spins.values()]
        for widget in blocked:
            widget.blockSignals(True)

        self.follow_check.setChecked(self.themes.follow_system)
        self.follow_check.setEnabled(global_scope)
        self.theme_combo.setCurrentIndex(max(self.theme_combo.findData(self.themes.current.id), 0))
        self.theme_combo.setEnabled(global_scope and not self.themes.follow_system)

        family = tokens.get("font_family") or QApplication.font().family()
        self.font_combo.setCurrentFont(QFont(family))
        for token, _label, _low, _high, _unit, default in NUMBER_TOKENS:
            self.spins[token].setValue(_number(tokens.get(token, ""), default))

        for widget in blocked:
            widget.blockSignals(False)

        index = self.density_combo.findData(tokens.get("density", "normal"))
        self.density_combo.setCurrentIndex(max(index, 0))

        for button in self.theme_buttons:
            button.setEnabled(global_scope)

        for token, button in self.color_buttons.items():
            value = tokens.get(token, "#000000")
            button.setText(value)
            button.setIcon(_swatch(value))

    def _on_follow_toggled(self, checked: bool) -> None:
        self.themes.set_follow_system(checked)
        self._refresh()

    def _on_theme_chosen(self, _index: int) -> None:
        self.themes.set_theme(self.theme_combo.currentData())
        self._refresh()

    def _on_font_chosen(self, font: QFont) -> None:
        self.themes.set_override("font_family", font.family(), self._scope_id())
        self._refresh()

    def _on_number_changed(self, token: str, value: int, unit: str) -> None:
        self.themes.set_override(token, f"{value}{unit}", self._scope_id())
        self._refresh()

    def _on_density_chosen(self, _index: int) -> None:
        self.themes.set_density(self.density_combo.currentData(), self._scope_id())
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

    # --- thèmes personnalisés -----------------------------------------------

    def _save_theme(self) -> None:
        name, ok = QInputDialog.getText(self, "Enregistrer comme thème", "Nom du thème :")
        name = name.strip()
        if not ok or not name:
            return
        try:
            self.themes.save_user_theme(name)
        except OSError as exc:
            QMessageBox.warning(self, "Enregistrement impossible", str(exc))
            return
        self._reload_theme_list()
        self._refresh()

    def _export_theme(self) -> None:
        suggested = Path.home() / f"{slugify(self.themes.current.name)}.json"
        path, _filter = QFileDialog.getSaveFileName(
            self, "Exporter le thème", str(suggested), "Thème (*.json)"
        )
        if not path:
            return
        try:
            self.themes.export_theme(Path(path))
        except OSError as exc:
            QMessageBox.warning(self, "Export impossible", str(exc))

    def _import_theme(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "Importer un thème", str(Path.home()), "Thème (*.json)"
        )
        if not path:
            return
        try:
            self.themes.import_theme(Path(path))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Import impossible", str(exc))
            return
        self._reload_theme_list()
        self._refresh()