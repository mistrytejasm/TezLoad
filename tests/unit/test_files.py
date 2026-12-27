import os
import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tezload.core.models import ErrorCode
from tezload.engine import files
from tezload.engine.errors import DownloadError


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("a.zip", "a.zip"),
        ("../../etc/passwd", "passwd"),
        ("C:\\Windows\\x.dll", "x.dll"),
        ("..", "download"),
        ("", "download"),
        ("a.txt. . ", "a.txt"),
        ("CON", "_CON"),
        ("con.tar.gz", "_con.tar.gz"),
        ("COM1.txt", "_COM1.txt"),
        ("CONSOLE.txt", "CONSOLE.txt"),
        ('a<b>:"|?*.txt', "a_b______.txt"),
        ("a.txt:evil.exe", "a.txt_evil.exe"),
        ("photo\u202egpj.exe", "photogpj.exe"),
        ("a\x00\r\nb.txt", "ab.txt"),
        ("ગુજરાતી हिन्दी.pdf", "ગુજરાતી हिन्दी.pdf"),
    ],
)
def test_clean_name(raw, clean):
    assert files.clean_name(raw) == clean


@given(st.text(max_size=400))
def test_any_name_is_safe_and_stable(raw):
    name = files.clean_name(raw)
    assert name and name == files.clean_name(name)
    assert not set(name) & set('/\\<>:"|?*\0') and name[-1] not in ". "
    assert len(name.encode("utf-16-le")) // 2 <= 180


def test_long_name_keeps_its_extension(tmp_path):
    name, part = files.reserve(tmp_path, "😀" * 300 + ".tar.gz")
    assert name.endswith(".tar.gz") and part.exists()


def test_reserve_and_move_never_replace(tmp_path):
    first = files.reserve(tmp_path, "a.txt")
    second = files.reserve(tmp_path, "a.txt")
    assert [first[0], second[0]] == ["a.txt", "a (1).txt"]
    (tmp_path / "a.txt").write_text("appeared meanwhile")
    final = files.move_to_final(first[1], tmp_path, first[0])
    assert final.name not in ("a.txt",) and (tmp_path / "a.txt").read_text().startswith("app")


def test_part_file(tmp_path):
    _, path = files.reserve(tmp_path, "a.bin")
    part = files.PartFile(path)
    began = time.monotonic()
    part.set_size(3_000_000_000)
    part.write_at(2_999_999_997, b"end")
    assert time.monotonic() - began < 1  # no zeros are written, or all downloads would freeze
    assert part.size == 3_000_000_000 and part.sync()
    part.close()
    assert part.sync() is False


def test_disk_errors():
    import errno

    full = files.disk_error(OSError(errno.ENOSPC, "No space"))
    assert full.code is ErrorCode.DISK_FULL
    assert files.disk_error(OSError(errno.EACCES, "Denied")).code is ErrorCode.DISK_ERROR
    with pytest.raises(DownloadError):
        files.PartFile(files.Path(os.devnull + "/no/such/file"))


def test_checksum_text():
    assert files.parse_checksum("MD5:" + "A" * 32) == ("md5", "a" * 32)
    assert files.parse_checksum("b" * 64)[0] == "sha256"
    for bad in ("", "abc", "sha1:" + "a" * 40, "md5:" + "a" * 64, "g" * 32):
        with pytest.raises(ValueError):
            files.parse_checksum(bad)
