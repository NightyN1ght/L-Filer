import json

import pytest

from l_filer.core.config import Config
from l_filer.core.theme import BUILTIN_THEMES_DIR, ThemeManager, slugify


def make_manager(tmp_path, name="config.json", user="user-themes"):
    return ThemeManager(Config(tmp_path / name), [BUILTIN_THEMES_DIR, tmp_path / user])


def test_slugify():
    assert slugify("Mon Thème Été!") == "mon-theme-ete"
    assert slugify("???") == "theme"


def test_save_user_theme_creates_file_and_selects_it(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_override("accent", "#ff00aa")
    theme_id = manager.save_user_theme("Mon thème")
    assert theme_id == "mon-theme"
    assert (tmp_path / "user-themes" / "mon-theme.json").is_file()
    assert manager.current.id == "mon-theme"
    assert manager.global_tokens()["accent"] == "#ff00aa"
    assert manager.overrides() == {}  # les réglages sont désormais dans le thème


def test_saved_theme_never_replaces_a_builtin(tmp_path):
    manager = make_manager(tmp_path)
    assert manager.save_user_theme("Dark") == "dark-perso"
    assert any(t.id == "dark" for t in manager.themes)


def test_export_then_import_roundtrip(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_theme("ocean")
    exported = tmp_path / "ocean-copy.json"
    manager.export_theme(exported)

    other = make_manager(tmp_path, name="other.json", user="other-themes")
    theme_id = other.import_theme(exported)
    assert other.current.id == theme_id
    assert other.global_tokens()["accent"] == manager.global_tokens()["accent"]


def test_import_refuses_invalid_file(tmp_path):
    manager = make_manager(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    with pytest.raises(ValueError):
        manager.import_theme(bad)


def test_import_refuses_dangerous_values(tmp_path):
    manager = make_manager(tmp_path)
    evil = tmp_path / "evil.json"
    payload = {"name": "Evil", "tokens": {"accent": "red; } QWidget { display: none"}}
    evil.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError):
        manager.import_theme(evil)