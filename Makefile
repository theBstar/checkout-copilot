# Thin wrappers so you never type raw docker. Everything runs in the container.
.PHONY: build test task run eval report shell

# --- run/task: a SINGLE chapter on a SINGLE task ---
V ?= v0          # which harness version
S ?= deal        # which scenario
SEED ?= 0

# --- eval: the MATRIX (override any of these) ---
EV ?= v0,v1,v2,v3,v4      # versions
ES ?= all                  # scenarios
SEEDS ?= 0-4
TRIALS ?= 3

build:
	docker compose build

test:
	docker compose run --rm test

# Print a task + the store it generates (no model calls)
task:
	docker compose run --rm cli task --scenario $(S) --seed $(SEED)

# Watch one harness version shop + check out on one task
run:
	docker compose run --rm cli run --version $(V) --scenario $(S) --seed $(SEED)

# Run the evaluation matrix. Examples:
#   make eval                         # full story, v0..v4, all scenarios
#   make eval EV=v2,v3                # just compare two chapters
#   make eval EV=v3,v4 ES=deal        # one scenario
eval:
	docker compose run --rm cli eval --versions $(EV) --scenarios $(ES) --seeds $(SEEDS) --trials $(TRIALS)

# Regenerate docs/99-results.md from the latest eval run
report:
	docker compose run --rm cli report

# Launch the visual UI at http://localhost:8090 (needs OPENAI_API_KEY in .env)
ui:
	docker compose up ui

shell:
	docker compose run --rm --entrypoint bash cli
