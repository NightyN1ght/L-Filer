import logging
import sys

from PySide6.QtWidgets import QApplication

from l_filer.app.main_window import MainWindow
from l_filer.core.module_manager import ModuleManager


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    app = QApplication(sys.argv)

    manager = ModuleManager(include_private=True)  # _template visible pendant le dev
    manager.discover()

    window = MainWindow(manager)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())