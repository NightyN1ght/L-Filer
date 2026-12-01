import sys

import pytest

from l_filer.core.module_manager import ModuleManager

GOOD = '''
from PySide6.QtWidgets import QLabel
from l_filer.core.module_interface import BaseModule, ModuleInfo

class Module(BaseModule):
    info = ModuleInfo(id="good", name="Good", version="1.0")
    def create_widget(self):
        return QLabel("ok")
'''

BROKEN = "raise RuntimeError('boom')"


@pytest.fixture
def fake_package(tmp_path, monkeypatch):
    pkg = tmp_path / "fakemods"
    (pkg / "good").mkdir(parents=True)
    (pkg / "broken").mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "good" / "__init__.py").write_text(GOOD)
    (pkg / "broken" / "__init__.py").write_text(BROKEN)
    monkeypatch.syspath_prepend(str(tmp_path))
    yield "fakemods"
    for name in [n for n in sys.modules if n.startswith("fakemods")]:
        del sys.modules[name]


def test_discovers_good_module_and_survives_broken_one(fake_package):
    manager = ModuleManager(package=fake_package)
    manager.discover()
    assert [m.info.id for m in manager.modules] == ["good"]
    assert "broken" in manager.errors


def test_enable_disable(fake_package):
    manager = ModuleManager(package=fake_package)
    manager.discover()
    assert manager.enable("good")
    assert manager.is_enabled("good")
    manager.disable("good")
    assert not manager.is_enabled("good")


def test_real_template_is_loadable():
    manager = ModuleManager(include_private=True)
    manager.discover()
    assert "template" in [m.info.id for m in manager.modules]