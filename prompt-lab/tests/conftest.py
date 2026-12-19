import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture(autouse=True)
def _no_instructor_heldback_dir(monkeypatch):
    """Tests use the committed demonstration sets unless a test points PROMPTLAB_HELDBACK_DIR somewhere itself."""
    monkeypatch.delenv("PROMPTLAB_HELDBACK_DIR", raising=False)
