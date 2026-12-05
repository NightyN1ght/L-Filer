from __future__ import annotations

import inspect
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from l_filer.core.theme import ModuleTheme


@dataclass(frozen=True)
class ModuleInfo:
    id: str
    name: str
    version: str
    description: str = ""
    author: str = ""
    icon: str = ""  # nom d'un fichier SVG/PNG dans le dossier du module


class BaseModule(ABC):
    info: ModuleInfo

    # Personnalité visuelle du module : tokens qui remplacent ceux du thème global.
    theme_defaults: ClassVar[dict[str, str]] = {}

    # Rempli par le ModuleManager (None s'il n'y a pas de système de thèmes).
    theme: ModuleTheme | None = None

    @abstractmethod
    def create_widget(self) -> QWidget:
        """Retourne l'interface du module."""

    def icon_path(self) -> Path | None:
        """Chemin de l'icône déclarée dans `info.icon` (relatif au dossier du module)."""
        if not self.info.icon:
            return None
        path = Path(inspect.getfile(type(self))).parent / self.info.icon
        return path if path.is_file() else None

    def on_load(self) -> None:
        """Appelé quand le module est activé."""

    def on_unload(self) -> None:
        """Appelé quand le module est désactivé."""