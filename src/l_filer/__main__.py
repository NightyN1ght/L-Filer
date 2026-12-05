import logging
import sys

from PySide6.QtWidgets import QApplication

from l_filer.app.main_window import MainWindow
from l_filer.core.config import Config
from l_filer.core.module_manager import ModuleManager
from l_filer.core.theme import BUILTIN_THEMES_DIR, ThemeManager


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    app = QApplication(sys.argv)

    config = Config()
    themes = ThemeManager(config, [BUILTIN_THEMES_DIR, config.path.parent / "themes"])
    themes.watch_system()
    themes.apply()

    manager = ModuleManager(include_private=True, theme_manager=themes)  # _template visible en dev
    manager.discover()

    window = MainWindow(manager, themes, config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())