from l_filer.app.main_window import MODULE_ID_ROLE, MainWindow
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


def displayed(window):
    return [window.sidebar.item(i).data(MODULE_ID_ROLE) for i in range(window.sidebar.count())]


def test_pin_moves_module_to_top_and_is_saved(qtbot, tmp_path):
    window, config = make_window(qtbot, tmp_path)
    last = displayed(window)[-1]
    window._toggle_pin(last)
    assert displayed(window)[0] == last
    assert window.sidebar.item(0).text().startswith("★")
    assert config.get("sidebar")["pinned"] == [last]

    window._toggle_pin(last)
    assert not window.sidebar.item(0).text().startswith("★")


def test_move_module_is_saved_and_restored(qtbot, tmp_path):
    window, _config = make_window(qtbot, tmp_path)
    before = displayed(window)
    window._move_module(before[1], -1)
    after = displayed(window)
    assert after[0] == before[1]

    again, _ = make_window(qtbot, tmp_path)
    assert displayed(again) == after


def test_reset_layout_clears_order_and_pins(qtbot, tmp_path):
    window, config = make_window(qtbot, tmp_path)
    first = displayed(window)[0]
    window._toggle_pin(displayed(window)[-1])
    window._reset_layout()
    assert displayed(window)[0] == first
    assert config.get("sidebar")["pinned"] == []