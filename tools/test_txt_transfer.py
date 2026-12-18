"""Round-trip tests for txt_transfer.py. Run: python3 -m pytest tools/test_txt_transfer.py"""

import json
import os
import re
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
    (src / ".github" / "workflows").mkdir(parents=True)
    (src / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
    (src / "a" / ".keep.bin").write_bytes(b"\0\1")
    (src / "run.sh").write_text("#!/bin/sh\n")
    os.chmod(src / "run.sh", 0o755)
    (src / "__pycache__").mkdir()
    (src / "__pycache__" / "x.pyc").write_bytes(b"\0")
    return src


def snapshot(root):
    return {p.relative_to(root).as_posix(): (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
            for p in root.rglob("*") if p.is_file()}


NOT_CARRIED = ("__pycache__/x.pyc", "a/.keep.bin", "a/b/font.woff2")  # caches, and files that are not text


def carried(root):
    """What a round trip must bring back: everything but caches and files that are not text."""
    want = snapshot(root)
    for name in NOT_CARRIED:
        del want[name]
    return want


def test_round_trip_is_byte_for_byte(tree, tmp_path):
    assert tt.convert(tree, tmp_path / "txt") == 0
    assert tt.revert(tmp_path / "txt", tmp_path / "back") == 0
    assert snapshot(tmp_path / "back") == carried(tree)


def test_every_converted_file_is_txt_and_text(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    files = [p for p in (tmp_path / "txt").rglob("*") if p.is_file()]
    assert files and all(p.suffix == ".txt" for p in files)
    assert all(tt.is_text(p.read_bytes()) for p in files)
    names = {p.relative_to(tmp_path / "txt").as_posix() for p in files}
    assert {"notes_txt.txt", "a/page_html.txt", tt.MANIFEST} <= names


def test_revert_refuses_a_changed_file_and_writes_nothing(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    (tmp_path / "txt" / "notes_txt.txt").write_text("edited in transit\n")
    with pytest.raises(tt.TransferError):
        tt.revert(tmp_path / "txt", tmp_path / "back")
    assert not (tmp_path / "back").exists()


def test_revert_refuses_a_missing_file(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    (tmp_path / "txt" / "a" / "page_html.txt").unlink()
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


def test_no_hidden_names_in_the_copy(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    names = {p.relative_to(tmp_path / "txt").as_posix() for p in (tmp_path / "txt").rglob("*")}
    assert not [n for n in names if any(part.startswith(".") for part in n.split("/"))]
    assert {"dot-hidden.txt", "dot-github/workflows/ci_yml.txt"} <= names


def test_files_that_would_share_a_name_both_survive(tree, tmp_path):
    (tree / "dot-hidden").write_text("clash")
    (tree / "a" / "page_html").write_text("another clash")
    (tree / "v1.2").mkdir()
    (tree / "v1.2" / "page.html").write_text("folder with a dot")
    (tree / "v1_2").mkdir()
    (tree / "v1_2" / "page.html").write_text("folder that becomes the same name")
    tt.convert(tree, tmp_path / "txt")
    names = {p.relative_to(tmp_path / "txt").as_posix() for p in (tmp_path / "txt").rglob("*") if p.is_file()}
    assert {"dot-hidden.txt", "dot-hidden_2.txt", "a/page_html.txt", "a/page_html_2.txt",
            "v1_2/page_html.txt", "v1_2/page_html_2.txt"} <= names
    tt.revert(tmp_path / "txt", tmp_path / "back")
    assert snapshot(tmp_path / "back") == carried(tree)


def test_every_name_has_one_dot_before_txt(tree, tmp_path):
    """Some transfer filters reject a name that merely contains ".js", ".py" or ".yml"."""
    tt.convert(tree, tmp_path / "txt")
    for path in (tmp_path / "txt").rglob("*"):
        rel = path.relative_to(tmp_path / "txt")
        for part in rel.parts[:-1] if path.is_file() else rel.parts:
            assert "." not in part, rel
        if path.is_file():
            assert path.name.count(".") == 1 and path.name.endswith(".txt"), rel


def test_revert_reads_a_copy_made_by_the_earlier_version(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    copy = tmp_path / "txt"
    manifest = json.loads((copy / tt.MANIFEST).read_text())
    # Lay the copy out the old way: original names plus .txt, manifest as TXT_MANIFEST.json.txt.
    for entry in manifest["files"]:
        old = entry["path"] + ".txt"
        old = "/".join("dot-" + p[1:] if p.startswith(".") else p for p in old.split("/"))
        (copy / old).parent.mkdir(parents=True, exist_ok=True)
        (copy / entry["stored"]).rename(copy / old)
        entry["stored"] = old
    (copy / tt.MANIFEST).unlink()
    for entry in manifest["files"]:
        entry["sha256"] = entry["sha256"].replace("-", "")  # the old version wrote one unbroken digest
    (copy / tt.OLD_MANIFEST).write_text(json.dumps(manifest))
    assert tt.revert(copy, tmp_path / "back") == 0
    assert snapshot(tmp_path / "back") == carried(tree)


def test_convert_without_a_destination_writes_beside_the_source(tree, tmp_path):
    assert tt.main(["convert", "--src", str(tree)]) == 0
    assert (tmp_path / "src-txt" / tt.MANIFEST).is_file()
    assert tt.main(["convert", "--src", str(tree)]) == 1  # the default folder is now in use
    assert tt.revert(tmp_path / "src-txt", tmp_path / "back") == 0


def test_revert_without_a_destination_writes_beside_the_copy(tree, tmp_path):
    other = tmp_path / "elsewhere"
    other.mkdir()
    tt.convert(tree, other / "course-txt")
    tt.convert(tree, other / "plain")
    assert tt.main(["revert", str(other / "course-txt")]) == 0
    assert tt.main(["revert", str(other / "plain")]) == 0
    assert snapshot(other / "course") == carried(tree) == snapshot(other / "plain-restored")
    assert tt.main(["revert", str(other / "course-txt")]) == 1  # the default folder is now in use


def test_files_that_are_not_text_are_left_out_and_listed(tree, tmp_path, capsys):
    assert tt.main(["convert", str(tmp_path / "txt"), "--src", str(tree)]) == 0
    assert "a/b/font.woff2" in capsys.readouterr().out
    manifest = json.loads((tmp_path / "txt" / tt.MANIFEST).read_text())
    assert manifest["left_out"] == ["a/.keep.bin", "a/b/font.woff2"]
    assert tt.revert(tmp_path / "txt", tmp_path / "back") == 0
    assert "a/b/font.woff2" in capsys.readouterr().out
    assert snapshot(tmp_path / "back") == carried(tree)


def test_the_old_text_only_flag_is_still_accepted(tree, tmp_path):
    assert tt.main(["convert", str(tmp_path / "txt"), "--src", str(tree), "--text-only"]) == 0


def test_nothing_in_the_copy_looks_encoded(tree, tmp_path):
    """Filters flag long runs of letters and digits; the manifest's checksums are broken up."""
    tt.convert(tree, tmp_path / "txt")
    manifest = (tmp_path / "txt" / tt.MANIFEST).read_text()
    assert not re.search(r"[A-Za-z0-9+/]{20,}", manifest)
    assert all(re.fullmatch(r"([0-9a-f]{8}-){7}[0-9a-f]{8}", e["sha256"]) for e in json.loads(manifest)["files"])
    source = (pathlib.Path(tt.__file__)).read_text().lower()
    assert "base" + "64" not in source


def test_an_empty_file_gets_a_placeholder_and_comes_back_empty(tree, tmp_path):
    """Transfer filters reject empty files, such as an empty __init__.py."""
    (tree / "a" / "__init__.py").write_bytes(b"")
    tt.convert(tree, tmp_path / "txt")
    files = [p for p in (tmp_path / "txt").rglob("*") if p.is_file()]
    assert all(p.stat().st_size > 0 for p in files)
    assert (tmp_path / "txt" / "a" / "__init___py.txt").read_bytes() == tt.EMPTY_PLACEHOLDER
    tt.revert(tmp_path / "txt", tmp_path / "back")
    assert (tmp_path / "back" / "a" / "__init__.py").read_bytes() == b""
    assert snapshot(tmp_path / "back") == carried(tree)


def test_revert_refuses_an_edited_placeholder(tree, tmp_path):
    tt.convert(tree, tmp_path / "txt")
    (tmp_path / "txt" / "dot-hidden.txt").write_text("not the placeholder\n")
    with pytest.raises(tt.TransferError):
        tt.revert(tmp_path / "txt", tmp_path / "back")
    assert not (tmp_path / "back").exists()
