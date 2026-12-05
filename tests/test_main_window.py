from l_filer.app.main_window import MainWindow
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


def test_sidebar_side_is_applied_and_saved(qtbot, tmp_path):
    window, config = make_window(qtbot, tmp_path)
    assert window.splitter.indexOf(window.sidebar) == 0
    window.right_action.setChecked(True)
    assert window.splitter.indexOf(window.sidebar) == 1
    assert config.get("layout")["sidebar_side"] == "right"


def test_sidebar_hidden_state_survives_restart(qtbot, tmp_path):
    window, _config = make_window(qtbot, tmp_path)
    window.toggle_sidebar_action.setChecked(False)
    assert window.sidebar.isHidden()

    again, _ = make_window(qtbot, tmp_path)
    assert again.sidebar.isHidden()
    assert not again.toggle_sidebar_action.isChecked()


def test_reset_layout(qtbot, tmp_path):
    window, config = make_window(qtbot, tmp_path)
    window.right_action.setChecked(True)
    window.toggle_sidebar_action.setChecked(False)
    window._reset_layout()
    assert window.splitter.indexOf(window.sidebar) == 0
    assert not window.sidebar.isHidden()
    assert config.get("layout")["sidebar_side"] == "left"