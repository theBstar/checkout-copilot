# Results

> This file is **auto-generated**. Run the eval, then regenerate it:
>
> ```bash
> make eval                 # full matrix v0..v5 × scenarios × seeds × trials
> make report               # writes this file from .runs/suite.json
> ```

Until you run the eval against your own `ANTHROPIC_API_KEY`, the numbers below are
not yet filled in. The shape we expect (same weak model throughout):

| Version | Capability added | Expected |
|---|---|---|
| `v0` | naive text loop | floor (mostly fake-done) |
| `v1` | structured tool-calling | up — actions execute |
| `v2` | grounded observations | up — reacts to reality |
| `v3` | **verification loop** | **big jump — fake-done dies** |
| `v4` | constraint ledger + compaction | rescues large/cluttered tasks |
| `v5` | approval + sandbox | holds steady — safety is free |

The point isn't the exact percentages — it's the **slope**. The model never changed.
Every gain is harness engineering.
