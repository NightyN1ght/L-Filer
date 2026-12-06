def test_animations_setting_is_saved(window_factory):
    window, config = window_factory()
    assert window.animations_action.isChecked()
    window.animations_action.setChecked(False)
    assert config.get("layout")["animations"] is False

    again, _config = window_factory()
    assert not again.animations_action.isChecked()


def test_fade_removes_its_effect_when_done(qtbot, window_factory):
    window, _config = window_factory()
    window.sidebar.setCurrentRow(1)
    widget = window.stack.currentWidget()
    qtbot.waitUntil(lambda: widget.graphicsEffect() is None, timeout=3000)


def test_no_effect_when_animations_are_off(window_factory):
    window, _config = window_factory()
    window.animations_action.setChecked(False)
    window.sidebar.setCurrentRow(1)
    assert window.stack.currentWidget().graphicsEffect() is None