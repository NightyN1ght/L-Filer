from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from send2trash import send2trash

from l_filer.services.filesystem.duplicates import DuplicateGroup


class UnsafeSelection(Exception):
    pass


@dataclass
class TrashResult:
    trashed: list[Path] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)


def validate_selection(groups: Iterable[DuplicateGroup], selected: set[Path]) -> None:
    groups = list(groups)
    known = {p for g in groups for p in g.files}
    if selected - known:
        raise UnsafeSelection("La sélection contient des fichiers hors des groupes de doublons")
    for group in groups:
        if all(p in selected for p in group.files):
            raise UnsafeSelection("Il faut garder au moins un fichier par groupe")


def trash_files(
    groups: Iterable[DuplicateGroup],
    selected: Iterable[Path],
    trash: Callable[[str], None] = send2trash,
) -> TrashResult:
    selected = set(selected)
    validate_selection(groups, selected)  # tout est vérifié AVANT de toucher un fichier
    result = TrashResult()
    for path in sorted(selected):
        try:
            trash(str(path))
        except OSError as exc:
            result.errors.append((path, repr(exc)))
        else:
            result.trashed.append(path)
    return result