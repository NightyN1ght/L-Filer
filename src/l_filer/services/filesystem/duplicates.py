from __future__ import annotations

import hashlib
import os
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

CHUNK_SIZE = 1024 * 1024
PARTIAL_SIZE = 64 * 1024


class ScanCancelled(Exception):
    pass


@dataclass
class DuplicateGroup:
    size: int
    files: list[Path]

    @property
    def wasted(self) -> int:
        """Espace récupérable en gardant un seul fichier."""
        return self.size * (len(self.files) - 1)


@dataclass
class ScanResult:
    groups: list[DuplicateGroup] = field(default_factory=list)
    errors: list[tuple[Path, str]] = field(default_factory=list)


def _hash_file(path: Path, limit: int | None = None) -> bytes:
    h = hashlib.blake2b()
    remaining = limit
    with open(path, "rb") as f:
        while True:
            n = CHUNK_SIZE if remaining is None else min(CHUNK_SIZE, remaining)
            if n == 0:
                break
            data = f.read(n)
            if not data:
                break
            h.update(data)
            if remaining is not None:
                remaining -= len(data)
    return h.digest()


def find_duplicates(
    roots: Iterable[Path],
    min_size: int = 1,
    skip_hidden: bool = False,
    should_cancel: Callable[[], bool] = lambda: False,
    on_progress: Callable[[str, int], None] | None = None,
) -> ScanResult:
    result = ScanResult()

    def progress(stage: str, count: int) -> None:
        if should_cancel():
            raise ScanCancelled
        if on_progress:
            on_progress(stage, count)

    # Étape 1 : regroupement par taille
    by_size: dict[int, list[Path]] = defaultdict(list)
    seen_inodes: set[tuple[int, int]] = set()
    count = 0
    for root in roots:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if skip_hidden:
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]
                filenames = [n for n in filenames if not n.startswith(".")]
            for name in filenames:
                path = Path(dirpath) / name
                try:
                    if path.is_symlink():
                        continue
                    st = path.stat()
                except OSError as exc:
                    result.errors.append((path, repr(exc)))
                    continue
                if st.st_size < min_size:
                    continue
                key = (st.st_dev, st.st_ino)
                if st.st_ino and key in seen_inodes:
                    continue  # lien physique ou dossier scanné deux fois
                seen_inodes.add(key)
                by_size[st.st_size].append(path)
                count += 1
                if count % 200 == 0:
                    progress("Parcours", count)

    # Étapes 2 et 3 : hash partiel, puis hash complet
    done = 0
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        for partial_group in _split(paths, size, PARTIAL_SIZE, result, progress):
            for full_group in _split(partial_group, size, None, result, progress):
                done += 1
                result.groups.append(DuplicateGroup(size=size, files=sorted(full_group)))
        progress("Comparaison", done)

    result.groups.sort(key=lambda g: g.wasted, reverse=True)
    return result


def _split(paths, size, limit, result, progress) -> list[list[Path]]:
    """Regroupe par hash et garde seulement les groupes de 2 fichiers ou plus."""
    if limit is not None and size <= limit:
        return [paths]  # le hash partiel couvre déjà tout le fichier, étape inutile
    buckets: dict[bytes, list[Path]] = defaultdict(list)
    for path in paths:
        progress("Hash", 0)
        try:
            buckets[_hash_file(path, limit)].append(path)
        except OSError as exc:
            result.errors.append((path, repr(exc)))
    return [g for g in buckets.values() if len(g) >= 2]