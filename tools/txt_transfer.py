#!/usr/bin/env python3
"""Convert every file in a folder to a .txt file, and turn them back again.

Some transfer routes only accept .txt files. This script makes a copy of a
folder in which every file is a .txt file, and rebuilds the original folder
from such a copy, byte for byte.

    python3 tools/txt_transfer.py convert                 # this repository -> ../<its name>-txt
    python3 tools/txt_transfer.py convert DEST            # this repository -> DEST
    python3 tools/txt_transfer.py convert DEST --src DIR  # any folder -> DEST
    python3 tools/txt_transfer.py revert SRC              # a converted copy -> beside it
    python3 tools/txt_transfer.py revert SRC DEST         # a converted copy -> DEST

How a file is stored:
  - Every name in the copy has exactly one dot, the one before "txt", because
    some transfer filters reject a file whose name merely contains ".js" or
    ".py". Other dots become underscores, in folder names too:
    site.css -> site_css.txt, notes.txt -> notes_txt.txt.
  - A text file (valid UTF-8, no NUL bytes) is copied unchanged.
  - An empty file (such as an empty __init__.py) holds one placeholder line in
    the copy, because transfer filters reject empty files. `revert` writes it
    back empty.
  - Any other file, such as a font or an image, is left out: transfer filters
    reject encoded content. The manifest and the report list what was left out.
  - A name that starts with a dot is hidden on most systems, so in the copy the
    dot becomes "dot-": .github/ -> dot-github/, .gitignore -> dot-gitignore.txt.
  - If two files would get the same name (a.js and a_js, say), the second gets
    "_2" added. Nothing is lost: the manifest maps every stored name back.
  - TXT_MANIFEST.txt at the top of the copy lists every file with its
    original path, its name in the copy, permission bits and SHA-256 (written
    in dash-separated groups of eight, because some filters flag one long run
    of letters and digits as encoded content). `revert`
    rebuilds from that list, so it restores the real names, and checks every
    checksum. Copies made by earlier versions (TXT_MANIFEST.json.txt, names
    like site.css.txt) revert the same way.

The source folder is never changed. DEST must be empty or not exist yet.
Without DEST, `convert` writes next to the source folder, in <its name>-txt,
and `revert` writes next to the copy, under the copy's name without "-txt"
(or with "-restored" added when the name does not end in "-txt").
Only the standard library is used, so it runs on an offline machine.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import stat
import subprocess
import sys

MANIFEST = "TXT_MANIFEST.txt"
OLD_MANIFEST = "TXT_MANIFEST.json.txt"  # written by earlier versions; `revert` still reads it
FORMAT = 1
HIDDEN_PREFIX = "dot-"
EMPTY_PLACEHOLDER = b"This file is empty in the original. The revert step of txt_transfer restores it as an empty file.\n"
DEFAULT_SUFFIX = "-txt"
# Skipped when the source is not a git repository (git's own list is used when it is).
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


class TransferError(Exception):
    """A problem the user can fix; reported without a traceback."""


def list_files(src: pathlib.Path) -> list[pathlib.PurePosixPath]:
    """Files to convert, relative to src: git's list when src is a repository."""
    try:
        out = subprocess.run(
            ["git", "-C", str(src), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True, check=True,
        ).stdout
        names = [n for n in out.decode("utf-8", "surrogateescape").split("\0") if n]
        return sorted(pathlib.PurePosixPath(n) for n in names if (src / n).is_file() and not (src / n).is_symlink())
    except (OSError, subprocess.CalledProcessError):
        pass
    found = []
    for root, dirs, files in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in files:
            path = pathlib.Path(root) / name
            if path.is_file() and not path.is_symlink():
                found.append(pathlib.PurePosixPath(path.relative_to(src).as_posix()))
    return sorted(found)


def is_text(data: bytes) -> bool:
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def plain(part: str) -> str:
    """One folder or file name with no dots: a leading dot becomes "dot-", any other dot "_"."""
    if part.startswith("."):
        part = HIDDEN_PREFIX + part[1:]
    return part.replace(".", "_")


def stored_name(rel: pathlib.PurePosixPath) -> pathlib.PurePosixPath:
    """Where rel goes in the copy: no dots anywhere except the final ".txt"."""
    *folders, name = (plain(part) for part in rel.parts)
    return pathlib.PurePosixPath(*folders, name + ".txt")


def grouped(digest: str) -> str:
    """A hex digest in dash-separated groups of eight: no long run that looks encoded."""
    return "-".join(digest[i:i + 8] for i in range(0, len(digest), 8))


def unique(stored: pathlib.PurePosixPath, taken: set[str]) -> pathlib.PurePosixPath:
    """stored, or stored with _2, _3 ... added, whichever no other file has (ignoring case)."""
    candidate, n = stored, 1
    while str(candidate).lower() in taken:
        n += 1
        candidate = stored.with_name(f"{stored.stem}_{n}.txt")
    taken.add(str(candidate).lower())
    return candidate


def require_empty(dest: pathlib.Path) -> None:
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise TransferError(f"{dest} already exists and is not empty. Choose a new folder.")


def default_dest(src: pathlib.Path) -> pathlib.Path:
    """Where `convert` writes when no folder is given: beside src, named <src>-txt."""
    src = src.resolve()
    return src.parent / f"{src.name}{DEFAULT_SUFFIX}"


def default_restore_dest(src: pathlib.Path) -> pathlib.Path:
    """Where `revert` writes when no folder is given: beside the copy, minus its -txt ending."""
    src = src.resolve()
    name = src.name[: -len(DEFAULT_SUFFIX)] if src.name.endswith(DEFAULT_SUFFIX) else ""
    return src.parent / (name or f"{src.name}-restored")


def report_left_out(left_out: list[str]) -> None:
    if left_out:
        print(f"Left out {len(left_out)} files that are not text:")
        for name in left_out:
            print(f"  {name}")


def convert(src: pathlib.Path, dest: pathlib.Path | None = None) -> int:
    src = src.resolve()
    dest = default_dest(src) if dest is None else dest.resolve()
    if not src.is_dir():
        raise TransferError(f"{src} is not a folder.")
    if dest == src or src in dest.parents:
        raise TransferError("DEST must be outside the folder being converted.")
    require_empty(dest)

    files = list_files(src)
    if pathlib.PurePosixPath(MANIFEST) in files or pathlib.PurePosixPath(OLD_MANIFEST) in files:
        raise TransferError(f"{src} is already a converted copy (it has {MANIFEST}). Use `revert`.")
    # Read and name everything first, so a problem leaves no half-built copy.
    planned, left_out, taken = [], [], {MANIFEST.lower()}
    for rel in files:
        data = (src / rel).read_bytes()
        if not is_text(data):
            left_out.append(str(rel))
            continue
        planned.append((rel, unique(stored_name(rel), taken), data))

    entries = []
    for rel, stored, data in planned:
        target = dest / stored
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data or EMPTY_PLACEHOLDER)
        entry = {
            "path": str(rel),
            "stored": str(stored),
            "encoding": "text",
            "mode": stat.S_IMODE((src / rel).stat().st_mode),
            "sha256": grouped(hashlib.sha256(data).hexdigest()),
        }
        if not data:
            entry["empty"] = True
        entries.append(entry)

    dest.mkdir(parents=True, exist_ok=True)
    (dest / MANIFEST).write_text(json.dumps({"format": FORMAT, "files": entries, "left_out": left_out}, indent=1) + "\n", encoding="utf-8")
    print(f"Converted {len(entries)} files to .txt in {dest}.")
    report_left_out(left_out)
    return 0


def safe_relative(name: str) -> pathlib.PurePosixPath:
    """A manifest path, refused if it could land outside the folder."""
    path = pathlib.PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in path.parts[0]:
        raise TransferError(f"The manifest names an unsafe path: {name!r}")
    return path


def revert(src: pathlib.Path, dest: pathlib.Path | None = None) -> int:
    src = src.resolve()
    dest = default_restore_dest(src) if dest is None else dest.resolve()
    manifest_path = src / MANIFEST
    if not manifest_path.is_file():
        manifest_path = src / OLD_MANIFEST
    if not manifest_path.is_file():
        raise TransferError(f"{src} has no {MANIFEST}, so it is not a converted copy.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest["files"]
        version = manifest["format"]
    except (ValueError, KeyError, TypeError) as error:
        raise TransferError(f"{MANIFEST} cannot be read: {error}") from error
    if version != FORMAT:
        raise TransferError(f"{MANIFEST} is format {version}; this script reads format {FORMAT}.")
    if dest == src or src in dest.parents or dest in src.parents:
        raise TransferError("DEST must be a separate folder from the converted copy.")
    require_empty(dest)

    # Check everything before writing anything, so a bad copy leaves no half-built folder.
    problems, ready = [], []
    for entry in entries:
        rel, stored = safe_relative(entry["path"]), safe_relative(entry["stored"])
        source = src / stored
        if not source.is_file():
            problems.append(f"missing: {stored}")
            continue
        if entry.get("encoding", "text") != "text":
            problems.append(f"stored encoded, which this version does not restore: {stored}")
            continue
        data = source.read_bytes()
        if entry.get("empty"):
            if data != EMPTY_PLACEHOLDER:
                problems.append(f"changed in transfer (should hold only the empty-file placeholder): {stored}")
                continue
            data = b""
        if hashlib.sha256(data).hexdigest() != str(entry["sha256"]).replace("-", ""):
            problems.append(f"changed in transfer (checksum differs): {stored}")
            continue
        ready.append((rel, data, int(entry["mode"])))
    if problems:
        for line in problems:
            print(f"  {line}", file=sys.stderr)
        raise TransferError(f"{len(problems)} of {len(entries)} files failed their check. Nothing was written.")

    for rel, data, mode in ready:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        os.chmod(target, mode)
    print(f"Restored {len(ready)} files to {dest}. Every checksum matched.")
    left_out = manifest.get("left_out") or []
    report_left_out([str(name) for name in left_out])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert every file in a folder to .txt, and back.")
    commands = parser.add_subparsers(dest="command", required=True)
    to_txt = commands.add_parser("convert", help="write a .txt copy of a folder")
    to_txt.add_argument("dest", type=pathlib.Path, nargs="?",
                        help="new folder for the .txt copy (default: next to the source, named <source>-txt)")
    to_txt.add_argument("--src", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent,
                        help="folder to convert (default: this repository)")
    # Accepted so older instructions still work; files that are not text are always left out now.
    to_txt.add_argument("--text-only", action="store_true", help=argparse.SUPPRESS)
    back = commands.add_parser("revert", help="rebuild the original folder from a .txt copy")
    back.add_argument("src", type=pathlib.Path, help="the converted copy")
    back.add_argument("dest", type=pathlib.Path, nargs="?",
                      help="new folder for the restored files (default: next to the copy, its name without -txt)")
    args = parser.parse_args(argv)
    try:
        return convert(args.src, args.dest) if args.command == "convert" else revert(args.src, args.dest)
    except TransferError as error:
        print(f"txt_transfer: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
