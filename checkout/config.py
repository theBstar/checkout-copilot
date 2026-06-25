"""Global configuration constants — kept tiny and explicit on purpose."""

from __future__ import annotations

import os
from pathlib import Path

# The default model, held constant within a run. A low-level GPT keeps cost down while
# being a capable agent — the demo's point is the harness components, not the model.
# Override with CHECKOUT_MODEL.
WEAK_MODEL = os.environ.get("CHECKOUT_MODEL", "gpt-3.5-turbo")

# Curated models for the UI switcher (OpenAI, called directly).
MODELS = [
    {"id": "gpt-3.5-turbo", "label": "gpt-3.5-turbo — older / weaker tool use"},
    {"id": "gpt-4o-mini", "label": "gpt-4o-mini — low-level (default)"},
    {"id": "gpt-4o", "label": "gpt-4o — stronger"},
]

# Pinned generation params (reproducibility levers).
# Lowering MAX_TOKENS gives the model less room and widens the v0->v4 gap — a more
# honest difficulty knob than reaching for a (nonexistent) weaker model.
TEMPERATURE = float(os.environ.get("CHECKOUT_TEMPERATURE", "0.0"))
MAX_TOKENS = int(os.environ.get("CHECKOUT_MAX_TOKENS", "1024"))

# The seed grid the eval suite sweeps. Same grid for every version (honest denominator).
SEEDS = [0, 1, 2, 3, 4]

# Where transcripts + scorecards land (bind-mounted out of the container).
RUNS_DIR = Path(os.environ.get("CHECKOUT_RUNS_DIR", ".runs"))

# Safety cap so a confused agent can't loop forever. The deal task is two full checkouts
# plus coupon exploration (a cold run tries several codes), so it needs real headroom.
DEFAULT_MAX_STEPS = 60
