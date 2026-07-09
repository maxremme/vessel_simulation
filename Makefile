.PHONY: install test lint fmt sim clean kafka-up kafka-down produce consume viz3d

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

kafka-up:
	docker compose up -d

kafka-down:
	docker compose down -v

produce:
	uv run python -m sim.producer

consume:
	uv run python -m sim.consumer

viz3d:
	uv run python -m sim.viz3d
