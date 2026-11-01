.PHONY: setup check test lint fmt m3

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
