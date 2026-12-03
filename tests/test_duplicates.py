import os

import pytest

from l_filer.services.filesystem.duplicates import (
    PARTIAL_SIZE,
    ScanCancelled,
    find_duplicates,
)


def write(path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def names(result):
    return [sorted(p.name for p in g.files) for g in result.groups]


def test_finds_identical_files(tmp_path):
    write(tmp_path / "a.txt", b"hello")
    write(tmp_path / "sub" / "b.txt", b"hello")
    write(tmp_path / "c.txt", b"world")
    assert names(find_duplicates([tmp_path])) == [["a.txt", "b.txt"]]


def test_same_size_different_content_is_not_duplicate(tmp_path):
    write(tmp_path / "a.txt", b"hello")
    write(tmp_path / "b.txt", b"hellp")
    assert find_duplicates([tmp_path]).groups == []


def test_same_start_different_end_is_not_duplicate(tmp_path):
    base = b"x" * (PARTIAL_SIZE + 1000)
    write(tmp_path / "a.bin", base + b"A")
    write(tmp_path / "b.bin", base + b"B")
    assert find_duplicates([tmp_path]).groups == []


def test_empty_files_ignored(tmp_path):
    write(tmp_path / "a", b"")
    write(tmp_path / "b", b"")
    assert find_duplicates([tmp_path]).groups == []


def test_hardlink_is_not_a_duplicate(tmp_path):
    a = write(tmp_path / "a.txt", b"hello")
    os.link(a, tmp_path / "b.txt")
    assert find_duplicates([tmp_path]).groups == []


def test_symlink_ignored(tmp_path):
    a = write(tmp_path / "a.txt", b"hello")
    try:
        (tmp_path / "link.txt").symlink_to(a)
    except OSError:
        pytest.skip("Création de liens symboliques non autorisée (droits Windows)")
    assert find_duplicates([tmp_path]).groups == []


def test_wasted_space(tmp_path):
    for n in "abc":
        write(tmp_path / f"{n}.txt", b"12345")
    group = find_duplicates([tmp_path]).groups[0]
    assert group.wasted == 10


def test_cancel_stops_scan(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"hello")
    (tmp_path / "b.txt").write_bytes(b"hello")
    with pytest.raises(ScanCancelled):
        find_duplicates([tmp_path], should_cancel=lambda: True)


def test_skip_hidden(tmp_path):
    write(tmp_path / "a.txt", b"hello")
    write(tmp_path / ".cache" / "b.txt", b"hello")
    write(tmp_path / ".c.txt", b"hello")
    assert find_duplicates([tmp_path], skip_hidden=True).groups == []
    assert len(find_duplicates([tmp_path]).groups) == 1