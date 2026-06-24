"""Global configuration constants — kept tiny and explicit on purpose."""

from __future__ import annotations

import os
from pathlib import Path

# The deliberately WEAK model, held constant across every harness version.
# The whole demo's thesis: harness engineering — not a bigger model — buys reliability.
# Haiku still accepts temperature, which we pin to 0 for reproducible evals.
WEAK_MODEL = "claude-haiku-4-5"

# Pinned generation params (reproducibility levers).
TEMPERATURE = 0.0
MAX_TOKENS = 1024

# The seed grid the eval suite sweeps. Same grid for every version (honest denominator).
SEEDS = [0, 1, 2, 3, 4]

# Where transcripts + scorecards land (bind-mounted out of the container).
RUNS_DIR = Path(os.environ.get("CHECKOUT_RUNS_DIR", ".runs"))

# Safety cap so a confused agent can't loop forever.
DEFAULT_MAX_STEPS = 30
