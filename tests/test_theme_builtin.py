from l_filer.core.config import Config
from l_filer.core.theme import BUILTIN_THEMES_DIR, DEFAULT_TOKENS, ThemeManager


def make_manager(tmp_path):
    return ThemeManager(Config(tmp_path / "config.json"), [BUILTIN_THEMES_DIR])


def test_builtin_themes_are_valid(tmp_path):
    manager = make_manager(tmp_path)
    assert {"dark", "light", "contrast", "ocean"} <= {t.id for t in manager.themes}
    assert manager.errors == {}
    for theme in manager.themes:
        assert set(DEFAULT_TOKENS) <= set(theme.tokens)


def test_follow_system_switches_theme(tmp_path, monkeypatch):
    manager = make_manager(tmp_path)
    manager.set_theme("ocean")
    monkeypatch.setattr(manager, "system_scheme", lambda: "light")
    assert manager.current.id == "ocean"

    manager.set_follow_system(True)
    assert manager.current.id == "light"

    monkeypatch.setattr(manager, "system_scheme", lambda: None)
    assert manager.current.id == "ocean"  # système inconnu : on garde le thème choisi


def test_follow_system_is_persisted(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_follow_system(True)
    assert make_manager(tmp_path).follow_system is True