"""Round-trip tests for txt_transfer.py. Run: python3 -m pytest tools/test_txt_transfer.py"""

import json
import os
import pathlib
import stat
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import txt_transfer as tt  # noqa: E402


@pytest.fixture
def tree(tmp_path):
    src = tmp_path / "src"
    (src / "a" / "b").mkdir(parents=True)
    (src / "a" / "page.html").write_text("<p>caf\u00e9</p>\r\n", encoding="utf-8", newline="")
    (src / "a" / "b" / "font.woff2").write_bytes(bytes(range(256)) * 3)
    (src / "notes.txt").write_text("already text\n")
    (src / ".hidden").write_text("")
    (src / "run.sh").write_text("#!/bin/sh\n")
    os.chmod(src / "run.sh", 0o755)
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "x.pyc").write_bytes(b"\0")
    return src


def snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
            for p in root.rglob("*") if p.is_file()}


def test_round_trip_is_byte_for_byte(tree, tmp_path):
    assert tt.convert(tree, tmp_path / "txt") == 0
    assert tt.revert(tmp_path / "txt", tmp_path / "back") == 0
    want = snapshot(tree)
    del want["__pycache__/x.pyc"]  # caches are not carried
    assert snapshot(tmp_path / "back") == want


def test_every_converted_file_is_txt_and_text(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    files = [p for p in (tmp_path / "txt").rglob("*") if p.is_file()]
    assert files and all(p.suffix == ".txt" for p in files)
    assert all(tt.is_text(p.read_bytes()) for p in files)
    names = {p.relative_to(tmp_path / "txt").as_posix() for p in files}
    assert {"notes.txt.txt", "a/page.html.txt", "a/b/font.woff2.b64.txt", tt.MANIFEST} <= names


def test_revert_refuses_a_changed_file_and_writes_nothing(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    (tmp_path / "txt" / "notes.txt.txt").write_text("edited in transit\n")
    with pytest.raises(tt.TransferError):
        tt.revert(tmp_path / "txt", tmp_path / "back")
    assert not (tmp_path / "back").exists()


def test_revert_refuses_a_missing_file(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    (tmp_path / "txt" / "a" / "page.html.txt").unlink()
    with pytest.raises(tt.TransferError):
        tt.revert(tmp_path / "txt", tmp_path / "back")


@pytest.mark.parametrize("bad", ["../escape.txt", "/etc/passwd", "a/../../x", "C:\\x"])
def test_revert_refuses_paths_that_leave_the_folder(tree, tmp_path, bad):
    tt.convert(tree, tmp_path / "txt")
    manifest = tmp_path / "txt" / tt.MANIFEST
    data = json.loads(manifest.read_text())
    data["files"][0]["path"] = bad
    manifest.write_text(json.dumps(data))
    with pytest.raises(tt.TransferError):
        tt.revert(tmp_path / "txt", tmp_path / "back")


def test_convert_refuses_a_destination_that_is_not_empty_or_is_inside(tree, tmp_path):
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "x").write_text("x")
    with pytest.raises(tt.TransferError):
        tt.convert(tree, tmp_path / "full")
    with pytest.raises(tt.TransferError):
        tt.convert(tree, tree / "out")
    assert snapshot(tree).keys() >= {"notes.txt"} and not (tree / "out").exists()


def test_convert_refuses_an_already_converted_copy(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    with pytest.raises(tt.TransferError):
        tt.convert(tmp_path / "txt", tmp_path / "again")
