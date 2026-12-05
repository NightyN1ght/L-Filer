from l_filer.core.module_manager import ModuleManager
from l_filer.core.theme import DEFAULT_TOKENS
from l_filer.ui.icons import colorize_svg, render_icon

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="16" height="16"/></svg>'
)


def test_colorize_replaces_current_color():
    colored = colorize_svg(SVG, "#123456")
    assert "#123456" in colored
    assert "currentColor" not in colored


def test_svg_icon_is_rendered(qapp, tmp_path):
    path = tmp_path / "icon.svg"
    path.write_text(SVG, encoding="utf-8")
    assert not render_icon(path, "X", DEFAULT_TOKENS).isNull()


def test_missing_or_broken_icon_falls_back_to_letter_badge(qapp, tmp_path):
    broken = tmp_path / "icon.svg"
    broken.write_text("pas un svg", encoding="utf-8")
    assert not render_icon(broken, "Doublons", DEFAULT_TOKENS).isNull()
    assert not render_icon(None, "Doublons", DEFAULT_TOKENS).isNull()


def test_real_modules_ship_their_icon():
    manager = ModuleManager(include_private=True)
    manager.discover()
    for module in manager.modules:
        assert module.icon_path() is not None, module.info.id