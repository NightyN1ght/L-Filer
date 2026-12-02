from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from l_filer.services.filesystem.duplicates import (
    DuplicateGroup,
    ScanCancelled,
    find_duplicates,
)
from l_filer.services.filesystem.trash import UnsafeSelection, trash_files


def human_size(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "o" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} Po"


class ScanThread(QThread):
    progress = Signal(str, int)
    done = Signal(object)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self, roots: list[Path], skip_hidden: bool) -> None:
        super().__init__()
        self._roots = roots
        self._skip_hidden = skip_hidden
        self._last_emit = 0.0

    def _on_progress(self, stage: str, count: int) -> None:
        now = time.monotonic()
        if now - self._last_emit > 0.1:  # évite d'inonder l'interface
            self._last_emit = now
            self.progress.emit(stage, count)

    def run(self) -> None:
        try:
            result = find_duplicates(
                self._roots,
                skip_hidden=self._skip_hidden,
                should_cancel=self.isInterruptionRequested,
                on_progress=self._on_progress,
            )
        except ScanCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 - frontière de thread, rien ne doit sortir
            self.failed.emit(repr(exc))
        else:
            self.done.emit(result)


class DuplicateFinderWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._folder = Path.home()
        self._thread: ScanThread | None = None
        self._groups: list[DuplicateGroup] = []

        self.folder_label = QLabel(str(self._folder))
        self.hidden_check = QCheckBox("Ignorer les fichiers cachés")
        self.hidden_check.setChecked(True)
        self.choose_btn = QPushButton("Choisir un dossier…")
        self.scan_btn = QPushButton("Scanner")
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setEnabled(False)
        self.auto_btn = QPushButton("Cocher tout sauf le premier")
        self.auto_btn.setEnabled(False)
        self.trash_btn = QPushButton("Mettre à la corbeille")
        self.trash_btn.setEnabled(False)
        self.status = QLabel("Prêt")
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Fichier", "Taille"])
        self.tree.setColumnWidth(0, 600)

        top = QHBoxLayout()
        top.addWidget(self.folder_label, 1)
        top.addWidget(self.hidden_check)
        top.addWidget(self.choose_btn)
        top.addWidget(self.scan_btn)
        top.addWidget(self.cancel_btn)

        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.auto_btn)
        bottom.addWidget(self.trash_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.tree, 1)
        layout.addLayout(bottom)

        self.choose_btn.clicked.connect(self._choose_folder)
        self.scan_btn.clicked.connect(self._start_scan)
        self.cancel_btn.clicked.connect(self._cancel_scan)
        self.auto_btn.clicked.connect(self._select_all_but_first)
        self.trash_btn.clicked.connect(self._trash_selected)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier à scanner", str(self._folder))
        if folder:
            self._folder = Path(folder)
            self.folder_label.setText(folder)

    def _set_scanning(self, scanning: bool) -> None:
        has_groups = bool(self._groups)
        self.scan_btn.setEnabled(not scanning)
        self.choose_btn.setEnabled(not scanning)
        self.hidden_check.setEnabled(not scanning)
        self.cancel_btn.setEnabled(scanning)
        self.auto_btn.setEnabled(not scanning and has_groups)
        self.trash_btn.setEnabled(not scanning and has_groups)

    def _start_scan(self) -> None:
        self.tree.clear()
        self._groups = []
        self.status.setText("Scan en cours…")
        self._set_scanning(True)
        self._thread = ScanThread([self._folder], self.hidden_check.isChecked())
        self._thread.progress.connect(lambda stage, n: self.status.setText(f"{stage}… {n or ''}"))
        self._thread.done.connect(self._on_done)
        self._thread.cancelled.connect(lambda: self._finish("Scan annulé"))
        self._thread.failed.connect(lambda msg: self._finish(f"Erreur : {msg}"))
        self._thread.start()

    def _cancel_scan(self) -> None:
        if self._thread is not None:
            self._thread.requestInterruption()

    def _finish(self, message: str) -> None:
        self.status.setText(message)
        self._set_scanning(False)

    def _on_done(self, result) -> None:
        self._groups = result.groups
        self._show_groups()
        wasted = sum(g.wasted for g in self._groups)
        msg = f"{len(self._groups)} groupes de doublons, {human_size(wasted)} récupérables"
        if result.errors:
            msg += f" ({len(result.errors)} fichiers illisibles)"
        self._finish(msg)

    def _show_groups(self) -> None:
        self.tree.clear()
        for group in self._groups:
            parent = QTreeWidgetItem(
                [f"{len(group.files)} fichiers identiques", human_size(group.size)]
            )
            for path in group.files:
                child = QTreeWidgetItem([str(path), human_size(group.size)])
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                child.setCheckState(0, Qt.CheckState.Unchecked)
                parent.addChild(child)
            self.tree.addTopLevelItem(parent)
            parent.setExpanded(True)

    def _select_all_but_first(self) -> None:
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            for j in range(parent.childCount()):
                state = Qt.CheckState.Unchecked if j == 0 else Qt.CheckState.Checked
                parent.child(j).setCheckState(0, state)

    def _checked_paths(self) -> set[Path]:
        checked: set[Path] = set()
        for i in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(i)
            for j in range(parent.childCount()):
                child = parent.child(j)
                if child.checkState(0) == Qt.CheckState.Checked:
                    checked.add(Path(child.text(0)))
        return checked

    def _trash_selected(self) -> None:
        selected = self._checked_paths()
        if not selected:
            self.status.setText("Aucun fichier coché")
            return

        answer = QMessageBox.question(
            self,
            "Confirmer",
            f"Envoyer {len(selected)} fichier(s) à la corbeille ?\n"
            "Ils pourront être restaurés depuis la corbeille.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            result = trash_files(self._groups, selected)
        except UnsafeSelection as exc:
            QMessageBox.warning(self, "Sélection refusée", str(exc))
            return

        trashed = set(result.trashed)
        remaining = [
            DuplicateGroup(size=g.size, files=[p for p in g.files if p not in trashed])
            for g in self._groups
        ]
        self._groups = [g for g in remaining if len(g.files) >= 2]
        self._show_groups()

        msg = f"{len(result.trashed)} fichier(s) envoyé(s) à la corbeille"
        if result.errors:
            msg += f", {len(result.errors)} erreur(s)"
        self._finish(msg)

    def shutdown(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.requestInterruption()
            self._thread.wait(3000)