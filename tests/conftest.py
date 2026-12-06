import pytest

from l_filer.app.main_window import MainWindow
from l_filer.core.config import Config
from l_filer.core.module_manager import ModuleManager
from l_filer.core.theme import ThemeManager


@pytest.fixture
def window_factory(qtbot, tmp_path):
    """Crée une fenêtre principale ; chaque appel relit la même config (= un redémarrage)."""

    def make():
        config = Config(tmp_path / "config.json")
        themes = ThemeManager(config, [])
        manager = ModuleManager(include_private=True, theme_manager=themes)
        manager.discover()
        window = MainWindow(manager, themes, config)
        qtbot.addWidget(window)
        return window, config

    return make