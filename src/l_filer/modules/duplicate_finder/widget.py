from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from l_filer.services.filesystem.duplicates import ScanCancelled, find_duplicates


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

    def __init__(self, roots: list[Path]) -> None:
        super().__init__()
        self._roots = roots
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

        self.folder_label = QLabel(str(self._folder))
        self.choose_btn = QPushButton("Choisir un dossier…")
        self.scan_btn = QPushButton("Scanner")
        self.cancel_btn = QPushButton("Annuler")
        self.cancel_btn.setEnabled(False)
        self.status = QLabel("Prêt")
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Fichier", "Taille"])
        self.tree.setColumnWidth(0, 600)

        top = QHBoxLayout()
        top.addWidget(self.folder_label, 1)
        top.addWidget(self.choose_btn)
        top.addWidget(self.scan_btn)
        top.addWidget(self.cancel_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.status)
        layout.addWidget(self.tree, 1)

        self.choose_btn.clicked.connect(self._choose_folder)
        self.scan_btn.clicked.connect(self._start_scan)
        self.cancel_btn.clicked.connect(self._cancel_scan)
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier à scanner", str(self._folder))
        if folder:
            self._folder = Path(folder)
            self.folder_label.setText(folder)

    def _set_scanning(self, scanning: bool) -> None:
        self.scan_btn.setEnabled(not scanning)
        self.choose_btn.setEnabled(not scanning)
        self.cancel_btn.setEnabled(scanning)

    def _start_scan(self) -> None:
        self.tree.clear()
        self.status.setText("Scan en cours…")
        self._set_scanning(True)
        self._thread = ScanThread([self._folder])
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
        for group in result.groups:
            parent = QTreeWidgetItem(
                [f"{len(group.files)} fichiers identiques", human_size(group.size)]
            )
            for path in group.files:
                parent.addChild(QTreeWidgetItem([str(path), human_size(group.size)]))
            self.tree.addTopLevelItem(parent)
        wasted = sum(g.wasted for g in result.groups)
        msg = f"{len(result.groups)} groupes de doublons, {human_size(wasted)} récupérables"
        if result.errors:
            msg += f" ({len(result.errors)} fichiers illisibles)"
        self._finish(msg)

    def shutdown(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.requestInterruption()
            self._thread.wait(3000)