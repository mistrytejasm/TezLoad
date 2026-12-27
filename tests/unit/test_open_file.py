"""Opening finished files. Nothing is really started."""

import os

import pytest

from tezload.engine.files import mark_from_internet
from tezload.ui import system
from tezload.ui.patterns import is_full_folder


@pytest.fixture
def started(monkeypatch):
    paths = []
    monkeypatch.setattr(os, "startfile", paths.append)
    return paths


@pytest.mark.parametrize("name", ["a.exe", "a.EXE", "a.lnk", "a.pdf.js"])
def test_programs_need_the_internet_mark(tmp_path, started, name):
    file = tmp_path / name
    file.write_bytes(b"x")
    with pytest.raises(system.NotSure):
        system.open_path(str(file))
    assert not started
    system.open_path(str(file), sure=True)
    mark_from_internet(file)
    system.open_path(str(file))
    assert started == [str(file)] * 2


def test_other_files_open_directly(tmp_path, started):
    file = tmp_path / "a.pdf"
    file.write_bytes(b"x")
    system.open_path(str(file))
    system.open_path(str(tmp_path))
    assert len(started) == 2
    with pytest.raises(system.FileGone):
        system.open_path(str(tmp_path / "gone.exe"))


def test_full_folders():
    assert all(map(is_full_folder, ["D:\\A", "d:/a", "\\\\server\\share"]))
    assert not any(map(is_full_folder, ["", "Videos", "\\A", "D:A", "../a"]))
