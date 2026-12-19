"""Prompt Lab: prompt quality, model generations, and token cost (docs/PROMPT_LAB_SPEC.md)."""

import os
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = LAB_ROOT.parent
TASKS_DIR = LAB_ROOT / "tasks"
CONFIG_DIR = LAB_ROOT / "config"

# Held-back sets for a scored challenge session live outside the repository. The ones committed
# under discovery/synthetic/ and verify/synthetic/ are public demonstration sets: fine for practice
# runs, never for scoring. Set this to the instructor's folder; it holds discovery/heldback.yaml,
# verify/heldback.yaml and verify/heldback-key.yaml.
HELDBACK_ENV = "PROMPTLAB_HELDBACK_DIR"


def heldback_dir(challenge: str) -> Path | None:
    """The instructor's held-back folder for one challenge, or None to use the committed demo sets."""
    value = os.environ.get(HELDBACK_ENV, "").strip()
    return Path(value).expanduser().resolve() / challenge if value else None


def inside_repository(path: Path) -> bool:
    """Held-back files must not sit in the repository, where a commit or a transfer would carry them."""
    path = Path(path).resolve()
    return path == REPO_ROOT or REPO_ROOT in path.parents
