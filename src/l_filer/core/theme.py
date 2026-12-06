from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from string import Template

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from l_filer.core.config import Config

log = logging.getLogger(__name__)

BUILTIN_THEMES_DIR = Path(__file__).resolve().parent.parent / "ui" / "themes"

MIN_FONT_PT = 6
MAX_FONT_PT = 32

# Caractères interdits dans les valeurs d'un thème (ils pourraient casser la feuille de style).
FORBIDDEN_CHARS = set(';{}"\n\r')

DEFAULT_TOKENS: dict[str, str] = {
    "bg": "#1e1f24",
    "surface": "#2a2c33",
    "text": "#e6e6e6",
    "text_muted": "#9aa0a6",
    "accent": "#4f8cff",
    "accent_text": "#ffffff",
    "border": "#3a3d46",
    "danger": "#e5534b",
    "radius": "6px",
    "border_width": "1px",
    "button_padding": "6px 14px",
    "input_padding": "4px 8px",
    "item_padding": "3px 6px",
    "density": "normal",
    "font_family": "",
    "font_size": "10pt",
}

DENSITY_PRESETS: dict[str, dict[str, str]] = {
    "compact": {
        "button_padding": "3px 10px",
        "input_padding": "2px 6px",
        "item_padding": "1px 4px",
    },
    "normal": {
        "button_padding": "6px 14px",
        "input_padding": "4px 8px",
        "item_padding": "3px 6px",
    },
    "comfortable": {
        "button_padding": "10px 20px",
        "input_padding": "7px 12px",
        "item_padding": "7px 10px",
    },
}

BASE_QSS = Template("""
QWidget {
    background-color: $bg;
    color: $text;
    font-size: $font_size;
    $font_rule
}
QLabel { background: transparent; }
QMainWindow, QDialog { background-color: $bg; }
QMenuBar, QStatusBar { background-color: $surface; }
QMenu {
    background-color: $surface;
    border: $border_width solid $border;
}
QMenuBar::item:selected, QMenu::item:selected {
    background-color: $accent;
    color: $accent_text;
}
QPushButton {
    background-color: $surface;
    border: $border_width solid $border;
    border-radius: $radius;
    padding: $button_padding;
}
QPushButton:hover { border-color: $accent; }
QPushButton:pressed { background-color: $accent; color: $accent_text; }
QPushButton:disabled { color: $text_muted; }
QLineEdit, QSpinBox, QComboBox {
    background-color: $surface;
    border: $border_width solid $border;
    border-radius: $radius;
    padding: $input_padding;
}
QComboBox QAbstractItemView {
    background-color: $surface;
    selection-background-color: $accent;
    selection-color: $accent_text;
}
QListWidget, QTreeWidget {
    background-color: $surface;
    border: $border_width solid $border;
    border-radius: $radius;
}
QListWidget::item, QTreeWidget::item { padding: $item_padding; }
QListWidget::item:selected, QTreeWidget::item:selected {
    background-color: $accent;
    color: $accent_text;
}
QHeaderView::section {
    background-color: $bg;
    color: $text_muted;
    border: none;
    border-bottom: $border_width solid $border;
    padding: 4px 8px;
}
QToolTip {
    background-color: $surface;
    color: $text;
    border: $border_width solid $border;
}
QSplitter::handle { background-color: $border; }
""")


def render(template: Template | str, tokens: dict[str, str]) -> str:
    """Remplace les $tokens d'un gabarit QSS. Les tokens inconnus sont laissés tels quels."""
    values = dict(tokens)
    family = values.get("font_family", "").strip()
    values["font_rule"] = f'font-family: "{family}";' if family else ""
    tpl = template if isinstance(template, Template) else Template(template)
    return tpl.safe_substitute(values)


def slugify(name: str) -> str:
    """Nom lisible -> identifiant de fichier sûr (a-z, 0-9, tirets)."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-") or "theme"


@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    tokens: dict[str, str]


def load_theme(path: Path) -> Theme:
    data = json.loads(path.read_text(encoding="utf-8"))
    tokens = dict(DEFAULT_TOKENS)
    for key, value in data.get("tokens", {}).items():
        text = str(value)
        if FORBIDDEN_CHARS & set(text):
            raise ValueError(f"Valeur interdite pour « {key} »")
        tokens[str(key)] = text
    return Theme(
        id=str(data.get("id", path.stem)),
        name=str(data.get("name", path.stem)),
        tokens=tokens,
    )


def write_theme_file(path: Path, theme_id: str, name: str, tokens: dict[str, str]) -> None:
    data = {"id": theme_id, "name": name, "tokens": tokens}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, config: Config, theme_dirs: list[Path]) -> None:
        super().__init__()
        self._config = config
        self._dirs = theme_dirs
        self._themes: dict[str, Theme] = {}
        self._module_defaults: dict[str, dict[str, str]] = {}
        self.errors: dict[str, str] = {}

        prefs = config.get("theme", {})
        if not isinstance(prefs, dict):
            prefs = {}
        self._current_id: str = str(prefs.get("current", "dark"))
        self._follow_system: bool = bool(prefs.get("follow_system", False))
        self._global: dict[str, str] = dict(prefs.get("global", {}))
        self._modules: dict[str, dict[str, str]] = {
            module_id: dict(values) for module_id, values in prefs.get("modules", {}).items()
        }
        self.discover()

    # --- thèmes disponibles -------------------------------------------------

    def discover(self) -> None:
        self._themes.clear()
        for directory in self._dirs:  # un thème utilisateur remplace un thème du même id
            if not directory.is_dir():
                continue
            for path in sorted(directory.glob("*.json")):
                try:
                    theme = load_theme(path)
                except (OSError, ValueError, AttributeError, TypeError) as exc:
                    log.warning("Thème ignoré (%s) : %r", path.name, exc)
                    self.errors[path.name] = repr(exc)
                    continue
                self._themes[theme.id] = theme

    @property
    def themes(self) -> list[Theme]:
        return sorted(self._themes.values(), key=lambda t: t.name)

    @property
    def current(self) -> Theme:
        theme_id = self._current_id
        if self._follow_system:
            theme_id = self.system_scheme() or theme_id  # "dark" ou "light"
        theme = self._themes.get(theme_id) or self._themes.get("dark")
        return theme or Theme("default", "Défaut", dict(DEFAULT_TOKENS))

    def set_theme(self, theme_id: str) -> bool:
        if theme_id not in self._themes:
            return False
        self._current_id = theme_id
        self._commit()
        return True

    # --- thèmes de l'utilisateur : enregistrer, exporter, importer ----------

    @property
    def user_dir(self) -> Path | None:
        """Dossier des thèmes de l'utilisateur (le dernier de la liste)."""
        return self._dirs[-1] if self._dirs else None

    def _install_theme(self, name: str, tokens: dict[str, str]) -> str:
        directory = self.user_dir
        if directory is None:
            raise OSError("Aucun dossier de thèmes utilisateur")
        theme_id = slugify(name)
        if theme_id in self._themes and not (directory / f"{theme_id}.json").exists():
            theme_id += "-perso"  # ne jamais remplacer un thème intégré
        write_theme_file(directory / f"{theme_id}.json", theme_id, name, tokens)
        self.discover()
        return theme_id

    def save_user_theme(self, name: str) -> str:
        """Enregistre le thème actuel (réglages globaux inclus) comme nouveau thème."""
        theme_id = self._install_theme(name, self.global_tokens())
        self._global.clear()  # les réglages sont désormais dans le thème
        self._current_id = theme_id
        self._follow_system = False
        self._commit()
        return theme_id

    def export_theme(self, path: Path) -> None:
        """Écrit le thème actuel (réglages globaux inclus) dans un fichier."""
        write_theme_file(path, slugify(self.current.name), self.current.name, self.global_tokens())

    def import_theme(self, path: Path) -> str:
        """Ajoute un thème depuis un fichier et le sélectionne."""
        try:
            theme = load_theme(path)
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            raise ValueError(f"Thème illisible : {exc}") from exc
        theme_id = self._install_theme(theme.name, theme.tokens)
        self._global.clear()
        self._current_id = theme_id
        self._follow_system = False
        self._commit()
        return theme_id

    # --- thème du système ---------------------------------------------------

    @property
    def follow_system(self) -> bool:
        return self._follow_system

    def set_follow_system(self, enabled: bool) -> None:
        self._follow_system = enabled
        self._commit()

    def system_scheme(self) -> str | None:
        """'dark' ou 'light' selon le système, None si Qt ne peut pas le savoir."""
        app = QGuiApplication.instance()
        if not isinstance(app, QGuiApplication):
            return None
        scheme = QGuiApplication.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return "dark"
        if scheme == Qt.ColorScheme.Light:
            return "light"
        return None

    def watch_system(self) -> None:
        """Réagit au changement clair/sombre du système (à appeler une fois l'app créée)."""
        app = QGuiApplication.instance()
        if isinstance(app, QGuiApplication):
            QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_system_scheme)

    def _on_system_scheme(self, _scheme) -> None:
        if self._follow_system:
            self.apply()

    # --- tokens -------------------------------------------------------------

    def register_module(self, module_id: str, defaults: dict[str, str]) -> None:
        self._module_defaults[module_id] = dict(defaults)

    def global_tokens(self) -> dict[str, str]:
        return {**self.current.tokens, **self._global}

    def tokens_for(self, module_id: str | None) -> dict[str, str]:
        if module_id is None:
            return self.global_tokens()
        return {
            **self.global_tokens(),
            **self._module_defaults.get(module_id, {}),
            **self._modules.get(module_id, {}),
        }

    def overrides(self, module_id: str | None = None) -> dict[str, str]:
        source = self._global if module_id is None else self._modules.get(module_id, {})
        return dict(source)

    def set_overrides(self, values: dict[str, str | None], module_id: str | None = None) -> None:
        """Change plusieurs réglages d'un coup (None = retirer le réglage)."""
        if module_id is None:
            target = self._global
        else:
            target = self._modules.setdefault(module_id, {})
        for name, value in values.items():
            if value is None:
                target.pop(name, None)
            else:
                target[name] = value
        if module_id is not None and not target:
            self._modules.pop(module_id, None)
        self._commit()

    def set_override(self, name: str, value: str | None, module_id: str | None = None) -> None:
        self.set_overrides({name: value}, module_id)

    def reset_overrides(self, module_id: str | None = None) -> None:
        if module_id is None:
            self._global.clear()
        else:
            self._modules.pop(module_id, None)
        self._commit()

    # --- densité et zoom ----------------------------------------------------

    def set_density(self, name: str, module_id: str | None = None) -> bool:
        preset = DENSITY_PRESETS.get(name)
        if preset is None:
            return False
        self.set_overrides({"density": name, **preset}, module_id)
        return True

    def zoom(self, step: int) -> None:
        """Agrandit (+) ou réduit (-) la taille du texte de toute l'application."""
        match = re.match(r"\d+", self.global_tokens().get("font_size", "10pt").strip())
        current = int(match.group()) if match else 10
        new = min(max(current + step, MIN_FONT_PT), MAX_FONT_PT)
        if new != current:
            self.set_override("font_size", f"{new}pt")

    def reset_zoom(self) -> None:
        """Revient à la taille de texte du thème."""
        self.set_override("font_size", None)

    # --- feuilles de style --------------------------------------------------

    def global_stylesheet(self) -> str:
        return render(BASE_QSS, self.global_tokens())

    def module_stylesheet(self, module_id: str, extra: str = "") -> str:
        """Style d'un module : vide s'il suit simplement le thème global."""
        tokens = self.tokens_for(module_id)
        parts: list[str] = []
        if self._module_defaults.get(module_id) or self._modules.get(module_id):
            parts.append(render(BASE_QSS, tokens))
        if extra:
            parts.append(render(extra, tokens))
        return "\n".join(parts)

    def apply(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(self.global_stylesheet())
        self.changed.emit()

    def _commit(self) -> None:
        self._config.set(
            "theme",
            {
                "current": self._current_id,
                "follow_system": self._follow_system,
                "global": self._global,
                "modules": self._modules,
            },
        )
        self.apply()


class ModuleTheme:
    """API de thème donnée à chaque module (accessible via `self.theme`)."""

    def __init__(
        self, manager: ThemeManager, module_id: str, defaults: dict[str, str] | None = None
    ) -> None:
        self._manager = manager
        self.module_id = module_id
        self._targets: list[tuple[QWidget, str]] = []
        manager.register_module(module_id, defaults or {})
        manager.changed.connect(self._reapply)

    @property
    def tokens(self) -> dict[str, str]:
        return self._manager.tokens_for(self.module_id)

    def token(self, name: str, default: str = "") -> str:
        return self.tokens.get(name, default)

    @property
    def changed(self) -> Signal:
        return self._manager.changed

    def apply(self, widget: QWidget, extra_qss: str = "") -> None:
        """Applique le thème (et un QSS propre au module, avec des $tokens) à un widget racine."""
        self._targets.append((widget, extra_qss))
        widget.setStyleSheet(self._manager.module_stylesheet(self.module_id, extra_qss))

    def _reapply(self) -> None:
        alive: list[tuple[QWidget, str]] = []
        for widget, extra in self._targets:
            if isValid(widget):
                widget.setStyleSheet(self._manager.module_stylesheet(self.module_id, extra))
                alive.append((widget, extra))
        self._targets = alive