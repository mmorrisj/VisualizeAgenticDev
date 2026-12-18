"""The Dataset Discovery Challenge (docs/DATASET_DISCOVERY_SPEC.md).

Teams design the tools and catalogue notes that let an agent find the right
data among about 200 datasets. This package holds the engine; the catalogue,
questions and designs live in prompt-lab/discovery/.
"""

from .. import LAB_ROOT

DISCOVERY_DIR = LAB_ROOT / "discovery"
SYNTHETIC_DIR = DISCOVERY_DIR / "synthetic"
