from pathlib import Path

import pytest

from l_filer.services.filesystem.duplicates import DuplicateGroup
from l_filer.services.filesystem.trash import UnsafeSelection, trash_files


def group(*names: str) -> DuplicateGroup:
    return DuplicateGroup(size=5, files=[Path(n) for n in names])


def test_trashes_selected_files():
    calls: list[str] = []
    result = trash_files([group("a", "b", "c")], {Path("b"), Path("c")}, trash=calls.append)
    assert sorted(calls) == ["b", "c"]
    assert sorted(result.trashed) == [Path("b"), Path("c")]
    assert result.errors == []


def test_refuses_to_trash_whole_group():
    calls: list[str] = []
    with pytest.raises(UnsafeSelection):
        trash_files([group("a", "b")], {Path("a"), Path("b")}, trash=calls.append)
    assert calls == []


def test_refuses_file_outside_groups():
    calls: list[str] = []
    with pytest.raises(UnsafeSelection):
        trash_files([group("a", "b")], {Path("a"), Path("zzz")}, trash=calls.append)
    assert calls == []


def test_one_unsafe_group_blocks_everything():
    calls: list[str] = []
    groups = [group("a", "b"), group("c", "d")]
    with pytest.raises(UnsafeSelection):
        trash_files(groups, {Path("a"), Path("c"), Path("d")}, trash=calls.append)
    assert calls == []


def test_errors_are_collected_and_others_continue():
    def flaky(path: str) -> None:
        if path == "b":
            raise PermissionError("nope")

    result = trash_files([group("a", "b", "c")], {Path("b"), Path("c")}, trash=flaky)
    assert result.trashed == [Path("c")]
    assert [p for p, _ in result.errors] == [Path("b")]