# 00 — Repo hygiene & Python tooling

## What we did
Purged a 7000-file virtualenv that had been committed, retired the legacy Java
GUI, and set up a modern Python project with `uv`, `ruff`, `pytest`, and CI.

## Why it matters
- **Never commit a virtualenv.** It bloats the repo, is machine-specific, and
  is trivially recreated. `.gitignore` + a lockfile is the correct mechanism.
- **`uv`** is a fast, modern dependency manager/resolver. `uv sync` creates a
  reproducible `.venv` from `pyproject.toml` + `uv.lock`. The lockfile is what
  makes an environment reproducible across machines and CI.
- **`ruff`** is linter + formatter in one, extremely fast. It replaces
  flake8/isort/black.
- **CI on every push** catches regressions before they land. Lint + test is the
  minimum viable gate.

## Industry practice
`pyproject.toml` is the standard project descriptor (PEP 621). Lockfiles,
pinned CI Python versions, and a one-command dev setup (`make install`) are
table stakes on real teams.

## Reading
- uv docs: https://docs.astral.sh/uv/
- ruff docs: https://docs.astral.sh/ruff/
- PEP 621 (project metadata)
