.PHONY: exploit headline screenshots web setup check test lint fmt m3 m4 fit m5 beliefs ablations variants

setup:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

test:
	uv run pytest

check: lint test

fmt:
	uv run ruff format .
	uv run ruff check --fix .

# Milestone 3: baselines. 10,000 games per matchup, dev seeds from 0.
m3:
	uv run python -m figgie.sim roundrobin --agents random,noise --games 10000 --seed 0 --out results/m3

# Milestone 4: calibration of the exact posterior (100,000 deals each).
m4:
	uv run python -m figgie.analysis.calibration --players 4
	uv run python -m figgie.analysis.calibration --players 5

# Fit the opponent-reading model (practice seeds 2e9+, tuning seeds 3e9+). ~1 min.
fit:
	uv run python -m figgie.analysis.fit_likelihood

# Milestone 5: every agent vs the previous ones, 10,000 games each. ~3 min.
m5:
	uv run python -m figgie.analysis.m5

# How much MyAgent learns from opponents (2,000 games per field).
beliefs:
	uv run python -m figgie.analysis.beliefs

# Milestone 6: ablations on dev seeds, and the variant count. The held-out run
# (python -m figgie.analysis.m6 final) is locked after its single use.
ablations:
	uv run python -m figgie.analysis.m6 ablations

variants:
	uv run python -m figgie.analysis.m6 variants

# Play against the bots in your browser: http://localhost:8000
web:
	uv run uvicorn web.server:app --port 8000

# Gather every quoted number (README, CV) into results/headline.json.
headline:
	uv run python -m figgie.analysis.headline

# Regenerate docs/img screenshots from a real round (needs Google Chrome).
screenshots:
	uv run python scripts/screenshots.py

# Optional: attack MyAgent with spoofing bots (dev seeds), then confirm on fresh seeds 4e9+.
exploit:
	uv run python -m figgie.analysis.exploit explore
	uv run python -m figgie.analysis.exploit beliefs --games 2000
	uv run python -m figgie.analysis.exploit confirm
