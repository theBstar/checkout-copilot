"""The teaching core: one SELF-CONTAINED file per chapter (v0..v4).

We build the anatomy of a real agent "harness" — everything around the model: the loop, the
tools, the context, the guardrails, the verification, the memory — one piece at a time, on top
of a working agent. The system prompt is the SAME in every chapter (byte-identical), so any
improvement you see comes from the harness, not from a cleverer prompt.

  demo  the gentlest sanity check — order one red t-shirt (uses the v0 agent)
  v0    a working agent: loop + tools + context
  v1    + a harness that owns the environment (setup -> run -> guaranteed cleanup)
  v2    + guardrails (a human approves any order over $20)
  v3    + verification (check the work; find the best discount; never thrash)
  v4    + learning (remember each discount's value and reuse it next run)

Each file is complete on its own, so the UI "chapter source" panel can show the whole harness
for a version in one scroll.
"""

from . import (
    v0_agent,
    v1_harness,
    v2_guardrails,
    v3_verification,
    v4_learning,
)

HARNESSES = {
    # `demo` is the same working agent as v0 — it just runs on the gentle one-t-shirt task,
    # so you can see the basic loop + tools + checkout work before we add harness components.
    "demo": v0_agent,
    "v0": v0_agent,
    "v1": v1_harness,
    "v2": v2_guardrails,
    "v3": v3_verification,
    "v4": v4_learning,
}

# versions that get the `remember` tool (registry built with memory=True)
MEMORY_VERSIONS = {"v4"}

__all__ = ["HARNESSES", "MEMORY_VERSIONS"]
