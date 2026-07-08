.PHONY: install test lint fmt sim clean

install:
	uv sync

test:
	uv run pytest

lint:
	uv run ruff check .

fmt:
	uv run ruff format .

sim:
	uv run python -m sim.runner

clean:
	rm -rf .venv .pytest_cache .ruff_cache out
