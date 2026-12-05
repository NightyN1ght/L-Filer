from l_filer.app.main_window import ICON_STRIP_WIDTH, MainWindow
from l_filer.core.config import Config
from l_filer.core.module_manager import ModuleManager
from l_filer.core.theme import ThemeManager


def make_window(qtbot, tmp_path):
    config = Config(tmp_path / "config.json")
    themes = ThemeManager(config, [])
    manager = ModuleManager(include_private=True, theme_manager=themes)
    manager.discover()
    window = MainWindow(manager, themes, config)
    qtbot.addWidget(window)
    return window, config


def test_every_module_has_a_sidebar_icon(qtbot, tmp_path):
    window, _config = make_window(qtbot, tmp_path)
    assert window.sidebar.count() > 0
    for i in range(window.sidebar.count()):
        assert not window.sidebar.item(i).icon().isNull()


def test_icons_only_hides_text_and_is_saved(qtbot, tmp_path):
    window, config = make_window(qtbot, tmp_path)
    window.icons_action.setChecked(True)
    assert window.sidebar.item(0).text() == ""
    assert window.sidebar.maximumWidth() == ICON_STRIP_WIDTH
    assert config.get("layout")["sidebar_icons_only"] is True

    window.icons_action.setChecked(False)
    assert window.sidebar.item(0).text() != ""