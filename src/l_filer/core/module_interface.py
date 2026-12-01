from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from PySide6.QtWidgets import QWidget


@dataclass(frozen=True)
class ModuleInfo:
    id: str
    name: str
    version: str
    description: str = ""
    author: str = ""


class BaseModule(ABC):
    info: ModuleInfo

    @abstractmethod
    def create_widget(self) -> QWidget:
        """Retourne l'interface du module."""

    def on_load(self) -> None:
        """Appelé quand le module est activé."""

    def on_unload(self) -> None:
        """Appelé quand le module est désactivé."""