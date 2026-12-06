from __future__ import annotations

import logging

from PySide6.QtCore import (
    QAbstractAnimation,
    QByteArray,
    QEvent,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QGraphicsOpacityEffect,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QSplitter,
    QStackedWidget,
    QWidget,
)

from l_filer.app.appearance_dialog import AppearanceDialog
from l_filer.app.modules_dialog import ModulesDialog
from l_filer.app.shortcuts_dialog import ShortcutsDialog
from l_filer.core.config import Config
from l_filer.core.module_interface import BaseModule
from l_filer.core.module_manager import ModuleManager
from l_filer.core.ordering import move_id, normalize, sort_ids
from l_filer.core.shortcuts import ShortcutManager
from l_filer.core.theme import ThemeManager
from l_filer.ui.icons import render_icon

log = logging.getLogger(__name__)

MODULE_ID_ROLE = Qt.ItemDataRole.UserRole

DEFAULT_LAYOUT = {
    "sidebar_side": "left",
    "sidebar_visible": True,
    "sidebar_width": 220,
    "sidebar_icons_only": False,
    "animations": True,
}
SIDEBAR_MIN_WIDTH = 140
SIDEBAR_MAX_WIDTH = 500
ICON_STRIP_WIDTH = 60
WHEEL_NOTCH = 120  # une "encoche" de molette
FADE_MS = 150  # durée du fondu entre deux modules


def load_layout(config: Config) -> dict:
    prefs = dict(DEFAULT_LAYOUT)
    saved = config.get("layout", {})
    if isinstance(saved, dict):
        prefs.update({k: v for k, v in saved.items() if k in DEFAULT_LAYOUT})
    if prefs["sidebar_side"] not in ("left", "right"):
        prefs["sidebar_side"] = "left"
    prefs["sidebar_visible"] = bool(prefs["sidebar_visible"])
    prefs["sidebar_icons_only"] = bool(prefs["sidebar_icons_only"])
    prefs["animations"] = bool(prefs["animations"])
    try:
        width = int(prefs["sidebar_width"])
    except (TypeError, ValueError):
        width = DEFAULT_LAYOUT["sidebar_width"]
    prefs["sidebar_width"] = min(max(width, SIDEBAR_MIN_WIDTH), SIDEBAR_MAX_WIDTH)
    return prefs


def load_sidebar_prefs(config: Config) -> tuple[list[str], set[str]]:
    saved = config.get("sidebar", {})
    if not isinstance(saved, dict):
        saved = {}
    raw_order = saved.get("order")
    raw_pinned = saved.get("pinned")
    order = [i for i in raw_order if isinstance(i, str)] if isinstance(raw_order, list) else []
    pinned = {i for i in raw_pinned if isinstance(i, str)} if isinstance(raw_pinned, list) else set()
    return order, pinned


def load_disabled(config: Config) -> set[str]:
    """Modules que l'utilisateur a désactivés (un nouveau module est actif par défaut)."""
    saved = config.get("modules", {})
    raw = saved.get("disabled") if isinstance(saved, dict) else None
    return {i for i in raw if isinstance(i, str)} if isinstance(raw, list) else set()


class MainWindow(QMainWindow):
    def __init__(self, manager: ModuleManager, themes: ThemeManager, config: Config) -> None:
        super().__init__()
        self.manager = manager
        self.themes = themes
        self.config = config
        self.shortcuts = ShortcutManager(config)
        self._layout_prefs = load_layout(config)
        self._order, self._pinned = load_sidebar_prefs(config)
        self._disabled = load_disabled(config)
        self._widgets: dict[str, QWidget] = {}
        self._wheel_delta = 0

        self.setWindowTitle("L-Filer")
        self.resize(1000, 650)
        self._restore_geometry()

        self.sidebar = QListWidget()
        self.sidebar.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.sidebar.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.sidebar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.sidebar.customContextMenuRequested.connect(self._show_sidebar_menu)
        self.sidebar.model().rowsMoved.connect(
            lambda *_args: QTimer.singleShot(0, self._on_reordered)
        )
        self.stack = QStackedWidget()

        self.placeholder = QLabel("Aucun module actif.\nParamètres → Gérer les modules…")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self.placeholder)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.stack)
        self.setCentralWidget(self.splitter)

        self._build_menu()

        for module in self.manager.modules:  # tout est activé, sauf ce que l'utilisateur a coupé
            if module.info.id not in self._disabled:
                self.manager.enable(module.info.id)

        self.sidebar.currentItemChanged.connect(self._on_selection)
        self.splitter.splitterMoved.connect(lambda *_args: self._remember_width())
        self.themes.changed.connect(self._update_icons)
        self._refresh_sidebar()
        self._apply_layout()

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)  # pour le zoom Ctrl+molette

    # --- menus --------------------------------------------------------------

    def _build_menu(self) -> None:
        view_menu = self.menuBar().addMenu("Affichage")

        self.toggle_sidebar_action = QAction("Barre latérale", self)
        self.toggle_sidebar_action.setCheckable(True)
        self.toggle_sidebar_action.setChecked(self._layout_prefs["sidebar_visible"])
        self.toggle_sidebar_action.toggled.connect(self._set_sidebar_visible)
        self.shortcuts.bind("toggle_sidebar", self.toggle_sidebar_action)
        view_menu.addAction(self.toggle_sidebar_action)

        self.right_action = QAction("Barre latérale à droite", self)
        self.right_action.setCheckable(True)
        self.right_action.setChecked(self._layout_prefs["sidebar_side"] == "right")
        self.right_action.toggled.connect(self._set_sidebar_right)
        view_menu.addAction(self.right_action)

        self.icons_action = QAction("Barre latérale : icônes seules", self)
        self.icons_action.setCheckable(True)
        self.icons_action.setChecked(self._layout_prefs["sidebar_icons_only"])
        self.icons_action.toggled.connect(self._set_icons_only)
        self.shortcuts.bind("toggle_icons_only", self.icons_action)
        view_menu.addAction(self.icons_action)

        self.animations_action = QAction("Animations", self)
        self.animations_action.setCheckable(True)
        self.animations_action.setChecked(self._layout_prefs["animations"])
        self.animations_action.toggled.connect(self._set_animations)
        self.shortcuts.bind("toggle_animations", self.animations_action)
        view_menu.addAction(self.animations_action)

        view_menu.addSeparator()

        zoom_in = QAction("Agrandir l'interface", self)
        zoom_in.triggered.connect(lambda *_args: self.themes.zoom(1))
        self.shortcuts.bind("zoom_in", zoom_in)
        view_menu.addAction(zoom_in)

        zoom_out = QAction("Réduire l'interface", self)
        zoom_out.triggered.connect(lambda *_args: self.themes.zoom(-1))
        self.shortcuts.bind("zoom_out", zoom_out)
        view_menu.addAction(zoom_out)

        zoom_reset = QAction("Taille normale", self)
        zoom_reset.triggered.connect(lambda *_args: self.themes.reset_zoom())
        self.shortcuts.bind("zoom_reset", zoom_reset)
        view_menu.addAction(zoom_reset)

        view_menu.addSeparator()
        reset_action = QAction("Réinitialiser la disposition", self)
        reset_action.triggered.connect(self._reset_layout)
        view_menu.addAction(reset_action)

        settings_menu = self.menuBar().addMenu("Paramètres")

        modules_action = QAction("Gérer les modules…", self)
        modules_action.triggered.connect(self._open_modules_dialog)
        self.shortcuts.bind("open_modules", modules_action)
        settings_menu.addAction(modules_action)

        appearance_action = QAction("Apparence…", self)
        appearance_action.triggered.connect(self._open_appearance_dialog)
        self.shortcuts.bind("open_appearance", appearance_action)
        settings_menu.addAction(appearance_action)

        shortcuts_action = QAction("Raccourcis clavier…", self)
        shortcuts_action.triggered.connect(self._open_shortcuts_dialog)
        self.shortcuts.bind("open_shortcuts", shortcuts_action)
        settings_menu.addAction(shortcuts_action)

    # --- zoom Ctrl+molette --------------------------------------------------

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Wheel and (
            event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self._wheel_delta += event.angleDelta().y()
            while abs(self._wheel_delta) >= WHEEL_NOTCH:
                step = 1 if self._wheel_delta > 0 else -1
                self.themes.zoom(step)
                self._wheel_delta -= WHEEL_NOTCH * step
            return True
        return super().eventFilter(obj, event)

    # --- fenêtre et disposition ---------------------------------------------

    def _restore_geometry(self) -> None:
        saved = self.config.get("window", {})
        encoded = saved.get("geometry") if isinstance(saved, dict) else None
        if isinstance(encoded, str):
            self.restoreGeometry(QByteArray.fromBase64(encoded.encode("ascii")))

    def _save_geometry(self) -> None:
        encoded = self.saveGeometry().toBase64().data().decode("ascii")
        self.config.set("window", {"geometry": encoded})

    def _apply_layout(self) -> None:
        prefs = self._layout_prefs
        on_left = prefs["sidebar_side"] == "left"
        self.splitter.insertWidget(0 if on_left else 1, self.sidebar)
        sidebar_index = self.splitter.indexOf(self.sidebar)
        self.splitter.setStretchFactor(sidebar_index, 0)
        self.splitter.setStretchFactor(1 - sidebar_index, 1)

        if prefs["sidebar_icons_only"]:
            self.sidebar.setMinimumWidth(ICON_STRIP_WIDTH)
            self.sidebar.setMaximumWidth(ICON_STRIP_WIDTH)
            self.sidebar.setIconSize(QSize(28, 28))
            width = ICON_STRIP_WIDTH
        else:
            self.sidebar.setMinimumWidth(SIDEBAR_MIN_WIDTH)
            self.sidebar.setMaximumWidth(SIDEBAR_MAX_WIDTH)
            self.sidebar.setIconSize(QSize(20, 20))
            width = prefs["sidebar_width"]
        self.sidebar.setVisible(prefs["sidebar_visible"])

        total = max(self.splitter.width(), 1000)
        self.splitter.setSizes([width, total - width] if on_left else [total - width, width])

    def _remember_width(self) -> None:
        if self.sidebar.isHidden() or self._layout_prefs["sidebar_icons_only"]:
            return
        size = self.splitter.sizes()[self.splitter.indexOf(self.sidebar)]
        if size > 0:
            self._layout_prefs["sidebar_width"] = min(max(size, SIDEBAR_MIN_WIDTH), SIDEBAR_MAX_WIDTH)

    def _save_layout(self) -> None:
        self.config.set("layout", self._layout_prefs)

    def _set_sidebar_visible(self, visible: bool) -> None:
        self._remember_width()
        self._layout_prefs["sidebar_visible"] = visible
        self._apply_layout()
        self._save_layout()

    def _set_sidebar_right(self, right: bool) -> None:
        self._remember_width()
        self._layout_prefs["sidebar_side"] = "right" if right else "left"
        self._apply_layout()
        self._save_layout()

    def _set_icons_only(self, enabled: bool) -> None:
        self._remember_width()  # sauvegarde la largeur du mode complet avant de basculer
        self._layout_prefs["sidebar_icons_only"] = enabled
        self._refresh_sidebar()
        self._apply_layout()
        self._save_layout()

    def _set_animations(self, enabled: bool) -> None:
        self._layout_prefs["animations"] = enabled
        self._save_layout()

    def _reset_layout(self) -> None:
        self._layout_prefs = dict(DEFAULT_LAYOUT)
        self._order = []
        self._pinned = set()
        for action, checked in (
            (self.toggle_sidebar_action, True),
            (self.right_action, False),
            (self.icons_action, False),
            (self.animations_action, True),
        ):
            action.blockSignals(True)
            action.setChecked(checked)
            action.blockSignals(False)
        self._refresh_sidebar()
        self._apply_layout()
        self._save_layout()
        self._save_sidebar_prefs()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._remember_width()
        self._save_layout()
        self._save_geometry()
        super().closeEvent(event)

    # --- dialogues ----------------------------------------------------------

    def _open_modules_dialog(self) -> None:
        dialog = ModulesDialog(self.manager, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._apply_states(dialog.states())

    def _open_appearance_dialog(self) -> None:
        names = {
            m.info.id: m.info.name
            for m in self.manager.modules
            if self.manager.is_enabled(m.info.id)
        }
        AppearanceDialog(self.themes, names, self).exec()

    def _open_shortcuts_dialog(self) -> None:
        ShortcutsDialog(self.shortcuts, self).exec()

    # --- modules ------------------------------------------------------------

    def _save_disabled(self) -> None:
        self.config.set("modules", {"disabled": sorted(self._disabled)})

    def _apply_states(self, states: dict[str, bool]) -> None:
        failed: list[str] = []
        for module_id, wanted in states.items():
            if wanted:
                self._disabled.discard(module_id)
            else:
                self._disabled.add(module_id)
            enabled = self.manager.is_enabled(module_id)
            if wanted and not enabled:
                if not self.manager.enable(module_id):
                    failed.append(module_id)
            elif not wanted and enabled:
                self.manager.disable(module_id)
                widget = self._widgets.pop(module_id, None)
                if widget is not None:
                    self.stack.removeWidget(widget)
                    widget.deleteLater()
        self._save_disabled()
        self._refresh_sidebar()
        if failed:
            self.statusBar().showMessage(
                f"Activation impossible : {', '.join(failed)} (voir les logs)", 6000
            )

    # --- ordre et favoris ---------------------------------------------------

    def _displayed_ids(self) -> list[str]:
        return [self.sidebar.item(i).data(MODULE_ID_ROLE) for i in range(self.sidebar.count())]

    def _save_sidebar_prefs(self) -> None:
        self.config.set("sidebar", {"order": self._order, "pinned": sorted(self._pinned)})

    def _store_order(self, displayed: list[str]) -> None:
        """Mémorise l'ordre affiché ; les modules désactivés gardent leur place à la suite."""
        rest = [module_id for module_id in self._order if module_id not in displayed]
        self._order = displayed + rest
        self._save_sidebar_prefs()
        self._refresh_sidebar()

    def _on_reordered(self) -> None:
        """Appelé après un glisser-déposer : on remonte les épinglés et on sauvegarde."""
        self._store_order(normalize(self._displayed_ids(), self._pinned))

    def _toggle_pin(self, module_id: str) -> None:
        if module_id in self._pinned:
            self._pinned.discard(module_id)
        else:
            self._pinned.add(module_id)
        self._store_order(sort_ids(self._displayed_ids(), self._displayed_ids(), self._pinned))

    def _move_module(self, module_id: str, delta: int) -> None:
        self._store_order(move_id(self._displayed_ids(), module_id, delta, self._pinned))

    def _show_sidebar_menu(self, pos) -> None:
        item = self.sidebar.itemAt(pos)
        if item is None:
            return
        module_id = item.data(MODULE_ID_ROLE)
        menu = QMenu(self)
        pin_text = "Désépingler" if module_id in self._pinned else "Épingler en haut"
        menu.addAction(pin_text).triggered.connect(lambda *_args: self._toggle_pin(module_id))
        menu.addAction("Monter").triggered.connect(lambda *_args: self._move_module(module_id, -1))
        menu.addAction("Descendre").triggered.connect(lambda *_args: self._move_module(module_id, 1))
        menu.exec(self.sidebar.viewport().mapToGlobal(pos))

    # --- barre latérale -----------------------------------------------------

    def _make_item(self, module: BaseModule) -> QListWidgetItem:
        icons_only = self._layout_prefs["sidebar_icons_only"]
        name = module.info.name
        pinned = module.info.id in self._pinned
        label = f"★ {name}" if pinned else name
        item = QListWidgetItem("" if icons_only else label)
        item.setData(MODULE_ID_ROLE, module.info.id)
        title = f"{name} (épinglé)" if pinned else name
        item.setToolTip(f"{title}\n{module.info.description}".strip())
        item.setIcon(render_icon(module.icon_path(), name, self.themes.global_tokens()))
        if icons_only:
            item.setSizeHint(QSize(40, 44))
        return item

    def _update_icons(self) -> None:
        tokens = self.themes.global_tokens()
        modules = {m.info.id: m for m in self.manager.modules}
        for i in range(self.sidebar.count()):
            item = self.sidebar.item(i)
            module = modules.get(item.data(MODULE_ID_ROLE))
            if module is not None:
                item.setIcon(render_icon(module.icon_path(), module.info.name, tokens))

    def _refresh_sidebar(self) -> None:
        current = self.sidebar.currentItem()
        current_id = current.data(MODULE_ID_ROLE) if current else None
        enabled = {
            m.info.id: m for m in self.manager.modules if self.manager.is_enabled(m.info.id)
        }

        self.sidebar.blockSignals(True)
        self.sidebar.clear()
        row_to_select = 0
        for module_id in sort_ids(enabled, self._order, self._pinned):
            self.sidebar.addItem(self._make_item(enabled[module_id]))
            if module_id == current_id:
                row_to_select = self.sidebar.count() - 1
        self.sidebar.blockSignals(False)

        if self.sidebar.count():
            self.sidebar.setCurrentRow(row_to_select)
            self._show_module(self.sidebar.currentItem().data(MODULE_ID_ROLE))
        else:
            self.stack.setCurrentWidget(self.placeholder)

    def _ensure_widget(self, module_id: str) -> QWidget | None:
        if module_id in self._widgets:
            return self._widgets[module_id]
        module = next(m for m in self.manager.modules if m.info.id == module_id)
        try:
            widget = module.create_widget()
        except Exception:
            log.exception("create_widget a échoué pour %s", module_id)
            return None
        self._widgets[module_id] = widget
        self.stack.addWidget(widget)
        return widget

    def _show_module(self, module_id: str) -> None:
        widget = self._ensure_widget(module_id) or self.placeholder
        changed = widget is not self.stack.currentWidget()
        self.stack.setCurrentWidget(widget)
        if changed and self._layout_prefs["animations"]:
            self._fade_in(widget)

    def _fade_in(self, widget: QWidget) -> None:
        """Fondu court à l'apparition d'un module ; l'effet est retiré à la fin."""
        for old in widget.findChildren(QPropertyAnimation):
            old.stop()
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", widget)
        animation.setDuration(FADE_MS)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.finished.connect(lambda: widget.setGraphicsEffect(None))
        animation.start(QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)

    def _on_selection(self, current: QListWidgetItem | None, _previous) -> None:
        if current is not None:
            self._show_module(current.data(MODULE_ID_ROLE))