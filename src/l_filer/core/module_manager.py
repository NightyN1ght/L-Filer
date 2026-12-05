from __future__ import annotations

import importlib
import logging
import pkgutil

from l_filer.core.module_interface import BaseModule
from l_filer.core.theme import ModuleTheme, ThemeManager

log = logging.getLogger(__name__)


class ModuleManager:
    def __init__(
        self,
        package: str = "l_filer.modules",
        include_private: bool = False,
        theme_manager: ThemeManager | None = None,
    ) -> None:
        self._package = package
        self._include_private = include_private
        self._theme_manager = theme_manager
        self._modules: dict[str, BaseModule] = {}
        self._enabled: set[str] = set()
        self.errors: dict[str, str] = {}

    @property
    def modules(self) -> list[BaseModule]:
        return list(self._modules.values())

    def is_enabled(self, module_id: str) -> bool:
        return module_id in self._enabled

    def discover(self) -> None:
        pkg = importlib.import_module(self._package)
        for info in pkgutil.iter_modules(pkg.__path__):
            if info.name.startswith("_") and not self._include_private:
                continue
            try:
                mod = importlib.import_module(f"{self._package}.{info.name}")
                instance = mod.Module()
                if not isinstance(instance, BaseModule):
                    raise TypeError("Module doit hériter de BaseModule")
                if self._theme_manager is not None:
                    instance.theme = ModuleTheme(
                        self._theme_manager, instance.info.id, instance.theme_defaults
                    )
                self._modules[instance.info.id] = instance
            except Exception as exc:  # un module cassé ne doit pas arrêter l'app
                log.exception("Échec du chargement de %s", info.name)
                self.errors[info.name] = repr(exc)

    def enable(self, module_id: str) -> bool:
        module = self._modules[module_id]
        if module_id in self._enabled:
            return True
        try:
            module.on_load()
        except Exception as exc:
            log.exception("on_load a échoué pour %s", module_id)
            self.errors[module_id] = repr(exc)
            return False
        self._enabled.add(module_id)
        return True

    def disable(self, module_id: str) -> None:
        if module_id not in self._enabled:
            return
        try:
            self._modules[module_id].on_unload()
        except Exception as exc:
            log.exception("on_unload a échoué pour %s", module_id)
            self.errors[module_id] = repr(exc)
        self._enabled.discard(module_id)