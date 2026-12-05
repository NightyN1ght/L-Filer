from typing import ClassVar

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from l_filer.core.module_interface import BaseModule, ModuleInfo


class TemplateModule(BaseModule):
    info = ModuleInfo(
        id="template",
        name="Template",
        version="0.1.0",
        description="Module d'exemple",
        icon="icon.svg",  # optionnel : sans icône, une pastille avec la 1re lettre est utilisée
    )

    # Personnalité du module : remplace l'accent du thème global.
    theme_defaults: ClassVar[dict[str, str]] = {"accent": "#e0a030"}

    def create_widget(self) -> QWidget:
        label = QLabel("Hello depuis le module template")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if self.theme is not None:
            self.theme.apply(label, "QLabel { color: $accent; font-size: 18pt; }")
        return label