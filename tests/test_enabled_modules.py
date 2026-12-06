from l_filer.app.main_window import MODULE_ID_ROLE


def displayed(window):
    return [window.sidebar.item(i).data(MODULE_ID_ROLE) for i in range(window.sidebar.count())]


def test_disabled_modules_are_saved_and_restored(window_factory):
    window, config = window_factory()
    assert window.manager.is_enabled("template")

    window._apply_states({"template": False, "duplicate_finder": True})
    assert not window.manager.is_enabled("template")
    assert config.get("modules")["disabled"] == ["template"]

    again, _config = window_factory()
    assert not again.manager.is_enabled("template")
    assert "template" not in displayed(again)
    assert "duplicate_finder" in displayed(again)


def test_reenabling_removes_module_from_saved_list(window_factory):
    window, config = window_factory()
    window._apply_states({"template": False})
    window._apply_states({"template": True})
    assert config.get("modules")["disabled"] == []
    assert window.manager.is_enabled("template")