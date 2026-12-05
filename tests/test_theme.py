import json

from PySide6.QtWidgets import QLabel

from l_filer.core.config import Config
from l_filer.core.theme import DEFAULT_TOKENS, ModuleTheme, ThemeManager, render


def make_manager(tmp_path):
    themes_dir = tmp_path / "themes"
    themes_dir.mkdir(exist_ok=True)
    ocean = {"id": "ocean", "name": "Ocean", "tokens": {"accent": "#00aaff"}}
    (themes_dir / "ocean.json").write_text(json.dumps(ocean), encoding="utf-8")
    return ThemeManager(Config(tmp_path / "config.json"), [themes_dir])


def test_partial_theme_is_completed_with_defaults(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_theme("ocean")
    assert manager.global_tokens()["accent"] == "#00aaff"
    assert manager.global_tokens()["bg"] == DEFAULT_TOKENS["bg"]


def test_invalid_theme_file_is_reported_not_fatal(tmp_path):
    manager = make_manager(tmp_path)
    (tmp_path / "themes" / "bad.json").write_text("{oops", encoding="utf-8")
    manager.discover()
    assert "bad.json" in manager.errors
    assert any(t.id == "ocean" for t in manager.themes)


def test_unknown_theme_is_refused(tmp_path):
    assert make_manager(tmp_path).set_theme("nope") is False


def test_override_priority(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_theme("ocean")
    manager.register_module("m", {"accent": "#111111"})

    assert manager.tokens_for(None)["accent"] == "#00aaff"
    assert manager.tokens_for("m")["accent"] == "#111111"

    manager.set_override("accent", "#222222")
    assert manager.tokens_for(None)["accent"] == "#222222"
    assert manager.tokens_for("m")["accent"] == "#111111"

    manager.set_override("accent", "#333333", module_id="m")
    assert manager.tokens_for("m")["accent"] == "#333333"

    manager.reset_overrides("m")
    assert manager.tokens_for("m")["accent"] == "#111111"


def test_preferences_are_persisted(tmp_path):
    manager = make_manager(tmp_path)
    manager.set_theme("ocean")
    manager.set_override("font_size", "14pt")
    manager.set_override("accent", "#abcdef", module_id="m")

    again = make_manager(tmp_path)
    assert again.current.id == "ocean"
    assert again.global_tokens()["font_size"] == "14pt"
    assert again.tokens_for("m")["accent"] == "#abcdef"


def test_module_without_style_has_no_stylesheet(tmp_path):
    manager = make_manager(tmp_path)
    assert manager.module_stylesheet("plain") == ""
    assert "#00aaff" not in manager.module_stylesheet("plain")


def test_render_substitutes_tokens():
    assert render("color: $accent;", {"accent": "#123456"}) == "color: #123456;"


def test_changed_signal_is_emitted(qtbot, tmp_path):
    manager = make_manager(tmp_path)
    with qtbot.waitSignal(manager.changed, timeout=500):
        manager.set_theme("ocean")


def test_module_theme_reapplies_on_change(qtbot, tmp_path):
    manager = make_manager(tmp_path)
    theme = ModuleTheme(manager, "m", {"accent": "#111111"})
    label = QLabel()
    qtbot.addWidget(label)
    theme.apply(label, "QLabel { color: $accent; }")
    assert "#111111" in label.styleSheet()

    manager.set_override("accent", "#abcdef", module_id="m")
    assert "#abcdef" in label.styleSheet()