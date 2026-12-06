from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QKeySequence

from l_filer.core.config import Config

PORTABLE = QKeySequence.SequenceFormat.PortableText


@dataclass(frozen=True)
class ShortcutDef:
    id: str
    label: str
    defaults: tuple[str, ...] = ()


DEFINITIONS: tuple[ShortcutDef, ...] = (
    ShortcutDef("toggle_sidebar", "Afficher/masquer la barre latérale", ("Ctrl+B",)),
    ShortcutDef("toggle_icons_only", "Barre latérale : icônes seules"),
    ShortcutDef("toggle_animations", "Activer/désactiver les animations"),
    ShortcutDef("zoom_in", "Agrandir l'interface", ("Ctrl++", "Ctrl+=")),
    ShortcutDef("zoom_out", "Réduire l'interface", ("Ctrl+-",)),
    ShortcutDef("zoom_reset", "Taille normale", ("Ctrl+0",)),
    ShortcutDef("open_modules", "Gérer les modules", ("Ctrl+M",)),
    ShortcutDef("open_appearance", "Apparence", ("Ctrl+T",)),
    ShortcutDef("open_shortcuts", "Raccourcis clavier", ("Ctrl+,",)),
)


def portable(text: str) -> str:
    """Écriture normalisée d'un raccourci ("ctrl+b" devient "Ctrl+B")."""
    return QKeySequence(text).toString(PORTABLE)


class ShortcutManager(QObject):
    """Raccourcis par défaut + réglages de l'utilisateur, appliqués aux QAction enregistrées."""

    changed = Signal()

    def __init__(self, config: Config, definitions: tuple[ShortcutDef, ...] = DEFINITIONS) -> None:
        super().__init__()
        self._config = config
        self._defs = {d.id: d for d in definitions}
        self._actions: dict[str, QAction] = {}
        self._overrides: dict[str, str] = {}

        saved = config.get("shortcuts", {})
        if isinstance(saved, dict):
            for action_id, value in saved.items():
                if action_id in self._defs and isinstance(value, str):
                    self._overrides[action_id] = portable(value)

    # --- lecture ------------------------------------------------------------

    @property
    def definitions(self) -> list[ShortcutDef]:
        return list(self._defs.values())

    def label(self, action_id: str) -> str:
        return self._defs[action_id].label

    def texts(self, action_id: str) -> list[str]:
        """Raccourcis actifs d'une action (liste vide = aucun raccourci)."""
        if action_id in self._overrides:
            text = self._overrides[action_id]
            return [text] if text else []
        return [portable(t) for t in self._defs[action_id].defaults]

    def find_conflict(self, action_id: str, text: str) -> str | None:
        wanted = portable(text)
        if not wanted:
            return None
        for other in self._defs:
            if other != action_id and wanted in self.texts(other):
                return other
        return None

    # --- modification -------------------------------------------------------

    def set(self, action_id: str, text: str) -> str | None:
        """Change le raccourci. Retourne l'action en conflit (rien n'est alors modifié)."""
        text = text.strip()
        if text and QKeySequence(text).isEmpty():
            raise ValueError(f"Raccourci invalide : {text}")
        wanted = portable(text)
        conflict = self.find_conflict(action_id, wanted)
        if conflict is not None:
            return conflict
        defaults = [portable(t) for t in self._defs[action_id].defaults]
        if ([wanted] if wanted else []) == defaults:
            self._overrides.pop(action_id, None)
        else:
            self._overrides[action_id] = wanted
        self._commit()
        return None

    def reset(self, action_id: str) -> str | None:
        """Remet le raccourci par défaut. Retourne l'action en conflit, le cas échéant."""
        for text in self._defs[action_id].defaults:
            conflict = self.find_conflict(action_id, text)
            if conflict is not None:
                return conflict
        self._overrides.pop(action_id, None)
        self._commit()
        return None

    def reset_all(self) -> None:
        self._overrides.clear()
        self._commit()

    # --- application aux actions --------------------------------------------

    def bind(self, action_id: str, action: QAction) -> None:
        """Associe une QAction à un raccourci réglable (mis à jour à chaque changement)."""
        self._actions[action_id] = action
        self._apply(action_id)

    def _apply(self, action_id: str) -> None:
        action = self._actions.get(action_id)
        if action is not None:
            action.setShortcuts([QKeySequence(t) for t in self.texts(action_id)])

    def _commit(self) -> None:
        self._config.set("shortcuts", self._overrides)
        for action_id in self._actions:
            self._apply(action_id)
        self.changed.emit()