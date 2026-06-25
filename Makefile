# Thin wrappers so you never type raw docker. Everything runs in the container.
.PHONY: build test task run eval report shell benchmark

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

# Watch one harness version shop + check out on one task.
# Pass extra CLI flags with ARGS, e.g.  make run V=v2 ARGS=--no-approve-all
run:
	docker compose run --rm cli run --version $(V) --scenario $(S) --seed $(SEED) $(ARGS)

# Run the evaluation matrix. Examples:
#   make eval                         # full story, v0..v4, all scenarios
#   make eval EV=v2,v3                # just compare two chapters
#   make eval EV=v3,v4 ES=deal        # one scenario
eval:
	docker compose run --rm cli eval --versions $(EV) --scenarios $(ES) --seeds $(SEEDS) --trials $(TRIALS)

# Regenerate docs/99-results.md from the latest eval run
report:
	docker compose run --rm cli report

# OPTIONAL benchmark: run every version on real models, then build the HTML report.
# Needs an OpenAI key WITH QUOTA in .env. Tune with SIM_MODELS / SIM_RUNS / SIM_WORKERS, e.g.
#   make benchmark SIM_MODELS=gpt-3.5-turbo SIM_RUNS=3   # quick, cheap smoke test
# Output: .runs/benchmark_report.html (also served by the UI at /report).
benchmark:
	docker compose run --rm \
		-e SIM_MODELS -e SIM_RUNS -e SIM_WORKERS -e SIM_OUT \
		--entrypoint sh cli -c "python simulate.py && python make_report.py"

# Launch the visual UI at http://localhost:8090 (needs OPENAI_API_KEY in .env)
ui:
	docker compose up ui

shell:
	docker compose run --rm --entrypoint bash cli
