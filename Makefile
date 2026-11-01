.PHONY: setup check test lint fmt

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
