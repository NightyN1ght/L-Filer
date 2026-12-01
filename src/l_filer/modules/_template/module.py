from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QWidget

from l_filer.core.module_interface import BaseModule, ModuleInfo


class TemplateModule(BaseModule):
    info = ModuleInfo(
        id="template",
        name="Template",
        version="0.1.0",
        description="Module d'exemple",
    )

    def create_widget(self) -> QWidget:
        label = QLabel("Hello depuis le module template")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label