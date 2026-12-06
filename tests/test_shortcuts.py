import pytest
from PySide6.QtGui import QAction, QKeySequence

from l_filer.core.config import Config
from l_filer.core.shortcuts import PORTABLE, ShortcutManager


def make(tmp_path):
    return ShortcutManager(Config(tmp_path / "config.json"))


def test_defaults(qapp, tmp_path):
    manager = make(tmp_path)
    assert manager.texts("toggle_sidebar") == ["Ctrl+B"]
    assert manager.texts("zoom_in") == ["Ctrl++", "Ctrl+="]
    assert manager.texts("toggle_icons_only") == []


def test_custom_shortcut_is_applied_and_saved(qapp, tmp_path):
    manager = make(tmp_path)
    assert manager.set("toggle_sidebar", "Ctrl+Shift+B") is None
    assert manager.texts("toggle_sidebar") == ["Ctrl+Shift+B"]
    assert make(tmp_path).texts("toggle_sidebar") == ["Ctrl+Shift+B"]


def test_conflict_is_refused_and_nothing_changes(qapp, tmp_path):
    manager = make(tmp_path)
    assert manager.set("toggle_sidebar", "Ctrl+M") == "open_modules"
    assert manager.texts("toggle_sidebar") == ["Ctrl+B"]
    assert manager.set("zoom_out", "Ctrl+=") == "zoom_in"  # le 2e raccourci de zoom_in compte


def test_invalid_shortcut_raises(qapp, tmp_path):
    with pytest.raises(ValueError):
        make(tmp_path).set("toggle_sidebar", "n'importe quoi")


def test_remove_and_reset(qapp, tmp_path):
    manager = make(tmp_path)
    manager.set("toggle_sidebar", "")
    assert manager.texts("toggle_sidebar") == []
    assert make(tmp_path).texts("toggle_sidebar") == []  # "aucun raccourci" est sauvegardé

    assert manager.reset("toggle_sidebar") is None
    assert manager.texts("toggle_sidebar") == ["Ctrl+B"]


def test_reset_is_refused_when_default_is_taken(qapp, tmp_path):
    manager = make(tmp_path)
    manager.set("toggle_sidebar", "Ctrl+Shift+B")
    manager.set("toggle_icons_only", "Ctrl+B")  # prend l'ancien raccourci par défaut
    assert manager.reset("toggle_sidebar") == "toggle_icons_only"
    assert manager.texts("toggle_sidebar") == ["Ctrl+Shift+B"]


def test_bound_action_follows_changes(qapp, tmp_path):
    manager = make(tmp_path)
    action = QAction()
    manager.bind("toggle_sidebar", action)
    assert action.shortcut().toString(PORTABLE) == "Ctrl+B"
    manager.set("toggle_sidebar", "Ctrl+Shift+B")
    assert action.shortcut().toString(PORTABLE) == "Ctrl+Shift+B"
    manager.set("toggle_sidebar", "")
    assert action.shortcut() == QKeySequence()


def test_window_menu_follows_custom_shortcuts(window_factory):
    window, _config = window_factory()
    assert window.toggle_sidebar_action.shortcut().toString(PORTABLE) == "Ctrl+B"
    assert window.shortcuts.set("toggle_sidebar", "Ctrl+Shift+B") is None
    assert window.toggle_sidebar_action.shortcut().toString(PORTABLE) == "Ctrl+Shift+B"

    again, _ = window_factory()
    assert again.toggle_sidebar_action.shortcut().toString(PORTABLE) == "Ctrl+Shift+B"