"""The Verification Challenge (docs/VERIFICATION_CHALLENGE_SPEC.md).

Teams receive finished analyses an agent produced, half of them confidently
wrong, and write the checks that tell which. This package holds the engine;
the reports, keys and teams' checks live in prompt-lab/verify/.
"""

from .. import LAB_ROOT

VERIFY_DIR = LAB_ROOT / "verify"
SYNTHETIC_DIR = VERIFY_DIR / "synthetic"

FAULTS = ("duplicate-rows", "join-fan-out", "number-mismatch", "unit-change", "date-boundary",
          "stale-source", "dropped-rows")
