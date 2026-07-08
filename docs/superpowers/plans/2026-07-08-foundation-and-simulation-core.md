# Foundation & Simulation Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reset the repo to a clean, tooled, CI-backed Python project, then build a standalone, physically-plausible vessel-motion simulation core (route → Gerstner wave field → 6-DOF seakeeping → sensor emulation) that runs locally and produces plots — with no streaming infrastructure yet.

**Architecture:** A `sim/` Python package with focused modules communicating through small dataclasses. Environment is abstracted behind a `SeaState` value object and an `EnvironmentSource` protocol; Phase 1 uses a `ConstantEnvironmentSource` so the physics is runnable offline. Real data adapters (open-meteo, CMEMS) arrive in Phase 2 implementing the same protocol. Everything is TDD with pytest.

**Tech Stack:** Python 3.12, uv (dependency management), numpy + scipy (numerics), matplotlib (visualization), requests (later phases), pytest (tests), ruff (lint/format), GitHub Actions (CI).

## Global Constraints

- Python 3.12 (matches installed `python3 --version` = 3.12.11).
- Dependency management via `uv`; declare deps in `pyproject.toml`.
- No committed virtualenvs, build artifacts, or OS cruft (`.DS_Store`, `*.class`, `out/`).
- Commits: logical, human-style, Conventional Commits. **No `Co-Authored-By` / "Generated with" trailers.** (Per `CLAUDE.md`.)
- Learning-first: this plan's two phases each end with a runnable artifact and a `docs/learning/NN-*.md` explainer. No black boxes.
- Physics uses deep-water linear dispersion (ω² = g·k) and Gerstner/linear wave superposition; no full nonlinear hydrodynamics (spec §7).
- Determinism: any randomness (wave phases, sensor noise) takes an explicit seeded `numpy.random.Generator`. Tests must be reproducible.
- Lint gate: run `uv run ruff check .` before every commit and fix all findings — CI runs the same check, so a commit that lints dirty breaks the build. (ruff config selects E, F, I, UP, B; line-length 100.)

---

## File Structure

```
pyproject.toml                 uv project, deps, ruff + pytest config
Makefile                       common tasks (install, test, lint, sim)
.gitignore                     python + venv + OS + IDE + build artifacts
.github/workflows/ci.yml       lint + test on push/PR
README.md                      rewritten overview (stub now, grows per phase)
sim/
  __init__.py
  seastate.py                  SeaState dataclass + EnvironmentSource protocol + ConstantEnvironmentSource
  route.py                     Route: waypoints -> position(t), heading(t), speed
  waves.py                     WaveComponent, components_from_sea_state(), elevation(), slope()
  dynamics.py                  VesselState, SeakeepingModel (6-DOF: heave/pitch/roll driven; surge/sway/yaw kinematic), rk4 step
  sensors.py                   SensorSuite: imu(), gps(), wave_radar() with noise+bias
  runner.py                    CLI: run a simulation, emit plots to out/
tests/
  test_route.py
  test_waves.py
  test_dynamics.py
  test_sensors.py
docs/
  learning/00-repo-and-tooling.md
  learning/01-ocean-waves-and-seakeeping.md
```

Retired (removed from tree, kept in git history): `java_gui/`, `python_backend/`, `kafka_env/`.

---

## PHASE 0 — Repo Reset & Hygiene

### Task 0.1: Purge tracked cruft and write a real .gitignore

**Files:**
- Delete from index: `kafka_env/**`, `java_gui/out/**`, all `*.class`, all `.DS_Store`
- Create/replace: `.gitignore`

- [ ] **Step 1: Replace `.gitignore` with a complete ruleset**

```gitignore
# Python
__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/
.ruff_cache/
.venv/
venv/
kafka_env/

# Build / output artifacts
out/
build/
dist/
*.class

# OS / IDE
.DS_Store
.idea/
.vscode/

# Simulation output
/out/
*.png
!docs/**/*.png
```

- [ ] **Step 2: Remove tracked cruft from the index (keep working-tree files)**

Run:
```bash
git rm -r --cached --quiet kafka_env java_gui/out 2>/dev/null || true
git ls-files -z | grep -zZE '\.DS_Store$|\.class$' | xargs -0 git rm --cached --quiet 2>/dev/null || true
```
Expected: index no longer tracks those paths.

- [ ] **Step 3: Verify cruft is untracked**

Run: `git ls-files | grep -E 'kafka_env|java_gui/out|\.DS_Store|\.class$' | wc -l | tr -d ' '`
Expected: `0`

- [ ] **Step 4: Physically delete the venv from the working tree**

Run: `rm -rf kafka_env`
Expected: directory gone (it is a disposable virtualenv; uv recreates env in `.venv`).

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: purge committed venv and build artifacts, add real .gitignore"
```

---

### Task 0.2: Retire the legacy Java GUI and old Python scripts

**Files:**
- Delete: `java_gui/**` (whole dir), `python_backend/maritime_data.py`, `python_backend/kafka_reader.py`
- Create: `docs/adr/0001-retire-java-gui-and-legacy-scripts.md`

**Interfaces:**
- Produces: nothing consumed by code; establishes the clean slate the `sim/` package builds on.

- [ ] **Step 1: Write the ADR**

```markdown
# ADR 0001: Retire the Java Swing GUI and legacy producer/reader scripts

## Status
Accepted — 2026-07-08

## Context
The original repo displayed a single open-meteo point as text in a Java Swing
GUI, with a Python producer/reader pair. The redesign (see
docs/superpowers/specs/2026-07-08-vessel-digital-twin-design.md) synthesizes a
physics wave field and visualizes via Grafana. The Swing GUI and the old
scripts are superseded and would only add maintenance surface.

## Decision
Remove `java_gui/`, `python_backend/maritime_data.py`, and
`python_backend/kafka_reader.py` from the tree. They remain in git history
(commit a64af41 and earlier) for reference.

## Consequences
- Clean Python-only tree going forward.
- The route waypoints from the old producer are preserved by re-encoding them
  in `sim/route.py` (Task 1.2).
- Grafana replaces the GUI as the visualization surface (Phase 6).
```

- [ ] **Step 2: Remove the legacy files**

Run:
```bash
git rm -r --quiet java_gui python_backend
```
Expected: both directories gone from tree and index.

- [ ] **Step 3: Verify**

Run: `ls java_gui python_backend 2>&1 | head -1`
Expected: `No such file or directory` (or similar).

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "chore: retire legacy Java GUI and Python scripts (ADR 0001)"
```

---

### Task 0.3: Initialize uv project, dependencies, tooling, Makefile

**Files:**
- Create: `pyproject.toml`, `Makefile`, `sim/__init__.py`, `tests/__init__.py`

**Interfaces:**
- Produces: an installable dev environment (`uv sync`), test runner (`pytest`), linter (`ruff`), and `make` targets used by every later task.

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[project]
name = "vessel-digital-twin"
version = "0.1.0"
description = "Physics-driven streaming digital twin of the Gedser-Rostock ferry"
requires-python = ">=3.12"
dependencies = [
    "numpy>=2.0",
    "scipy>=1.13",
    "matplotlib>=3.8",
    "requests>=2.32",
]

[dependency-groups]
dev = [
    "pytest>=8.0",
    "ruff>=0.6",
]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["sim"]
```

- [ ] **Step 2: Create empty package/test init files**

```bash
mkdir -p sim tests docs/learning docs/adr
touch sim/__init__.py tests/__init__.py
```

- [ ] **Step 3: Write `Makefile`**

```makefile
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
```

- [ ] **Step 4: Sync the environment**

Run: `uv sync`
Expected: creates `.venv`, resolves numpy/scipy/matplotlib/requests + pytest/ruff, prints an install summary with no errors.

- [ ] **Step 5: Sanity-check the toolchain**

Run: `uv run python -c "import numpy, scipy, matplotlib; print('ok')" && uv run pytest -q`
Expected: prints `ok`; pytest reports `no tests ran` (exit 5 is fine at this point) — no import/config errors.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml Makefile sim/__init__.py tests/__init__.py uv.lock
git commit -m "build: initialize uv project with numpy/scipy/matplotlib and tooling"
```

---

### Task 0.4: CI workflow + README stub + learning doc 00

**Files:**
- Create: `.github/workflows/ci.yml`, `docs/learning/00-repo-and-tooling.md`
- Replace: `README.md`

- [ ] **Step 1: Write `.github/workflows/ci.yml`**

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:

jobs:
  lint-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Install uv
        uses: astral-sh/setup-uv@v3
        with:
          python-version: "3.12"
      - name: Sync dependencies
        run: uv sync
      - name: Lint
        run: uv run ruff check .
      - name: Test
        run: uv run pytest
```

- [ ] **Step 2: Replace `README.md` with a redesign-oriented stub**

```markdown
# Vessel Digital Twin — Streaming Seakeeping Platform

A physics-driven digital twin of the Gedser–Rostock Baltic ferry. It synthesizes
a high-resolution ocean wave field and 6-DOF vessel motion, streams high-rate
sensor telemetry through Kafka, processes it with PyFlink, stores it in
TimescaleDB, and visualizes it in Grafana.

> Redesign in progress. See the [design spec](docs/superpowers/specs/2026-07-08-vessel-digital-twin-design.md)
> and [learning notes](docs/learning/).

## Status
- [x] Phase 0 — repo reset & tooling
- [ ] Phase 1 — simulation core (route, waves, seakeeping, sensors)
- [ ] Phase 2 — environment data sources (open-meteo, CMEMS)
- [ ] Phase 3 — Kafka streaming backbone
- [ ] Phase 4 — PyFlink motion analytics
- [ ] Phase 5 — safety/anomaly detection
- [ ] Phase 6 — TimescaleDB + Grafana
- [ ] Phase 7 — full stack polish

## Quickstart (dev)
```bash
uv sync          # install
make test        # run tests
make sim         # run the simulation and write plots to out/
```
```

- [ ] **Step 3: Write `docs/learning/00-repo-and-tooling.md`**

```markdown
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
```

- [ ] **Step 4: Verify CI file is valid YAML**

Run: `uv run python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml')); print('yaml ok')"`
Expected: `yaml ok` (if PyYAML absent, instead run `python3 -c "import ast; print('skip')"` — non-blocking; YAML is validated by GitHub on push).

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/ci.yml README.md docs/learning/00-repo-and-tooling.md
git commit -m "ci: add lint+test workflow, rewrite README, add tooling learning notes"
```

---

## PHASE 1 — Simulation Core (runnable, no Kafka)

### Task 1.1: SeaState value object + EnvironmentSource protocol

**Files:**
- Create: `sim/seastate.py`
- Test: `tests/test_seastate.py` (created here, exercised implicitly by later tasks)

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) SeaState` with fields: `hs: float` (significant wave height, m), `tp: float` (peak period, s), `mean_dir_deg: float` (direction waves travel toward, deg, 0=+x/East), `spread_deg: float` (directional spread, deg), `depth: float = 1e4` (water depth, m; large = deep water).
  - `class EnvironmentSource(Protocol)` with `def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState`.
  - `class ConstantEnvironmentSource` implementing the protocol, constructed with a fixed `SeaState`, returning it for any query.
  - Module constant `GRAVITY = 9.80665`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_seastate.py
import pytest
from sim.seastate import SeaState, ConstantEnvironmentSource, GRAVITY


def test_seastate_is_frozen():
    s = SeaState(hs=2.0, tp=6.0, mean_dir_deg=270.0, spread_deg=20.0)
    with pytest.raises(Exception):
        s.hs = 3.0  # frozen dataclass -> FrozenInstanceError


def test_constant_source_returns_same_seastate():
    s = SeaState(hs=1.5, tp=5.0, mean_dir_deg=180.0, spread_deg=15.0)
    src = ConstantEnvironmentSource(s)
    assert src.sea_state(54.4, 11.9, 0.0) is s
    assert src.sea_state(0.0, 0.0, 9999.0) is s


def test_gravity_constant():
    assert GRAVITY == pytest.approx(9.80665)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_seastate.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim.seastate'`.

- [ ] **Step 3: Write minimal implementation**

```python
# sim/seastate.py
"""Sea-state value object and the environment-source abstraction.

The `EnvironmentSource` protocol is the seam between "where sea-state data comes
from" and "the physics that consumes it". Phase 1 ships only a constant source
so the simulation runs offline; Phase 2 adds open-meteo and CMEMS adapters that
implement the same protocol without touching the physics.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

GRAVITY = 9.80665  # m/s^2


@dataclass(frozen=True)
class SeaState:
    """Bulk sea-state parameters describing the wave environment at a location.

    hs:           significant wave height [m]
    tp:           peak wave period [s]
    mean_dir_deg: direction waves travel toward [deg], 0 = +x (East), CCW
    spread_deg:   directional spreading [deg]
    depth:        water depth [m]; the default is effectively deep water
    """

    hs: float
    tp: float
    mean_dir_deg: float
    spread_deg: float
    depth: float = 1.0e4


class EnvironmentSource(Protocol):
    """Anything that can supply a SeaState for a location and time."""

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState: ...


class ConstantEnvironmentSource:
    """Returns a fixed SeaState regardless of location/time. Offline default."""

    def __init__(self, sea_state: SeaState) -> None:
        self._sea_state = sea_state

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState:
        return self._sea_state
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_seastate.py -q`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add sim/seastate.py tests/test_seastate.py
git commit -m "feat(sim): add SeaState value object and EnvironmentSource protocol"
```

---

### Task 1.2: Route — waypoints to position/heading over time

**Files:**
- Create: `sim/route.py`
- Test: `tests/test_route.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `WAYPOINTS_GEDSER_ROSTOCK: list[tuple[float, float]]` — (lat, lon) pairs from the original producer.
  - `@dataclass Route` built from `waypoints: list[tuple[float,float]]` and `speed_mps: float`.
  - `Route.total_distance_m -> float`.
  - `Route.duration_s -> float`.
  - `Route.position(t: float) -> tuple[float, float]` — (lat, lon) at time t seconds, linearly interpolated along the polyline, clamped at the ends.
  - `Route.heading_deg(t: float) -> float` — bearing of travel [deg], 0=North, clockwise.
  - `Route.local_xy(t: float) -> tuple[float, float]` — position in meters in a local East-North tangent plane anchored at the first waypoint (used by the wave field).
  - Helper `haversine_m(lat1, lon1, lat2, lon2) -> float`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_route.py
import math
import pytest
from sim.route import Route, WAYPOINTS_GEDSER_ROSTOCK, haversine_m


def test_waypoints_span_gedser_to_rostock():
    assert WAYPOINTS_GEDSER_ROSTOCK[0] == pytest.approx((54.56, 11.93), abs=1e-6)
    assert WAYPOINTS_GEDSER_ROSTOCK[-1] == pytest.approx((54.19, 12.09), abs=1e-6)
    assert len(WAYPOINTS_GEDSER_ROSTOCK) >= 10


def test_haversine_known_distance():
    # 1 degree of latitude ~ 111 km
    d = haversine_m(54.0, 12.0, 55.0, 12.0)
    assert d == pytest.approx(111_195, rel=0.01)


def test_position_endpoints_and_midpoint():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    assert r.position(0.0) == pytest.approx((54.56, 11.93), abs=1e-9)
    assert r.position(r.duration_s) == pytest.approx((54.19, 12.09), abs=1e-6)
    mid = r.position(r.duration_s / 2)
    assert mid[0] == pytest.approx((54.56 + 54.19) / 2, abs=1e-3)


def test_position_clamps_past_end():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    assert r.position(r.duration_s + 1000) == pytest.approx((54.19, 12.09), abs=1e-6)


def test_heading_is_southward_ish():
    # Route goes south and slightly east -> bearing between 90 and 180 deg
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    h = r.heading_deg(10.0)
    assert 135.0 <= h <= 180.0


def test_local_xy_origin_at_start():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    x, y = r.local_xy(0.0)
    assert (x, y) == pytest.approx((0.0, 0.0), abs=1e-6)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_route.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim.route'`.

- [ ] **Step 3: Write minimal implementation**

```python
# sim/route.py
"""The vessel's path: Gedser -> Rostock, and how to place the ship in space/time.

Provides both geographic position (lat/lon) for realism/GPS and a local
East-North tangent-plane position in metres, which is the coordinate frame the
wave field and dynamics operate in.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# Interpolated Gedser (start) -> Rostock (end) ferry route, from the original
# producer's comments. (lat, lon).
WAYPOINTS_GEDSER_ROSTOCK: list[tuple[float, float]] = [
    (54.56, 11.93),
    (54.53, 11.94),
    (54.51, 11.95),
    (54.48, 11.95),
    (54.46, 11.96),
    (54.43, 11.97),
    (54.41, 11.97),
    (54.38, 11.99),
    (54.35, 12.00),
    (54.32, 12.01),
    (54.30, 12.02),
    (54.29, 12.02),
    (54.26, 12.03),
    (54.23, 12.04),
    (54.20, 12.05),
    (54.19, 12.09),
]

_EARTH_R = 6_371_008.8  # mean Earth radius [m]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * _EARTH_R * math.asin(math.sqrt(a))


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


@dataclass
class Route:
    waypoints: list[tuple[float, float]]
    speed_mps: float
    _cum: list[float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        cum = [0.0]
        for (a_lat, a_lon), (b_lat, b_lon) in zip(self.waypoints, self.waypoints[1:]):
            cum.append(cum[-1] + haversine_m(a_lat, a_lon, b_lat, b_lon))
        self._cum = cum

    @property
    def total_distance_m(self) -> float:
        return self._cum[-1]

    @property
    def duration_s(self) -> float:
        return self.total_distance_m / self.speed_mps

    def _segment_at(self, dist: float) -> tuple[int, float]:
        """Return (segment index i, fraction f in [0,1]) for a distance along the path."""
        dist = max(0.0, min(dist, self._cum[-1]))
        for i in range(len(self._cum) - 1):
            if dist <= self._cum[i + 1]:
                seg_len = self._cum[i + 1] - self._cum[i]
                f = 0.0 if seg_len == 0 else (dist - self._cum[i]) / seg_len
                return i, f
        return len(self.waypoints) - 2, 1.0

    def position(self, t: float) -> tuple[float, float]:
        i, f = self._segment_at(t * self.speed_mps)
        (a_lat, a_lon), (b_lat, b_lon) = self.waypoints[i], self.waypoints[i + 1]
        return (a_lat + f * (b_lat - a_lat), a_lon + f * (b_lon - a_lon))

    def heading_deg(self, t: float) -> float:
        i, _ = self._segment_at(t * self.speed_mps)
        (a_lat, a_lon), (b_lat, b_lon) = self.waypoints[i], self.waypoints[i + 1]
        return _bearing_deg(a_lat, a_lon, b_lat, b_lon)

    def local_xy(self, t: float) -> tuple[float, float]:
        """East-North metres relative to the first waypoint (equirectangular approx)."""
        lat, lon = self.position(t)
        lat0, lon0 = self.waypoints[0]
        east = math.radians(lon - lon0) * _EARTH_R * math.cos(math.radians(lat0))
        north = math.radians(lat - lat0) * _EARTH_R
        return east, north
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_route.py -q`
Expected: PASS (6 passed).

- [ ] **Step 5: Commit**

```bash
git add sim/route.py tests/test_route.py
git commit -m "feat(sim): add Gedser-Rostock route with position/heading interpolation"
```

---

### Task 1.3: Waves — Gerstner components, elevation, and slope

**Files:**
- Create: `sim/waves.py`
- Test: `tests/test_waves.py`

**Interfaces:**
- Consumes: `SeaState`, `GRAVITY` from `sim.seastate`.
- Produces:
  - `@dataclass(frozen=True) WaveComponent` with `amp: float`, `omega: float`, `kx: float`, `ky: float`, `phase: float`.
  - `components_from_sea_state(sea: SeaState, n: int, rng: numpy.random.Generator) -> list[WaveComponent]` — samples `n` components from a Pierson–Moskowitz spectrum around `tp`, amplitudes `a_i = sqrt(2 S(ω_i) Δω)`, directions spread around `mean_dir_deg`, random phases. Deep-water dispersion `k = ω²/g`.
  - `class WaveField` built from `list[WaveComponent]`:
    - `elevation(x: float, y: float, t: float) -> float` — surface elevation η [m] (linear superposition).
    - `slope(x: float, y: float, t: float) -> tuple[float, float]` — (∂η/∂x, ∂η/∂y) [rad, small-angle].
  - `pierson_moskowitz(omega: float, omega_p: float, hs: float) -> float` — spectral density S(ω).

- [ ] **Step 1: Write the failing test**

```python
# tests/test_waves.py
import math
import numpy as np
import pytest
from sim.seastate import SeaState, GRAVITY
from sim.waves import (
    WaveComponent,
    WaveField,
    components_from_sea_state,
    pierson_moskowitz,
)


def test_single_component_elevation_is_cosine():
    # One unit wave travelling +x: eta = amp*cos(kx*x - omega*t + phase)
    c = WaveComponent(amp=1.0, omega=1.0, kx=0.5, ky=0.0, phase=0.0)
    field = WaveField([c])
    assert field.elevation(0.0, 0.0, 0.0) == pytest.approx(1.0)          # cos(0)
    assert field.elevation(math.pi / 0.5, 0.0, 0.0) == pytest.approx(-1.0)  # cos(pi)
    # exercise the temporal term: eta(0,0,t) = cos(-omega*t) = cos(t)
    assert field.elevation(0.0, 0.0, math.pi) == pytest.approx(-1.0)     # cos(-pi)


def test_slope_matches_finite_difference():
    rng = np.random.default_rng(42)
    comps = components_from_sea_state(SeaState(2.0, 6.0, 30.0, 20.0), n=8, rng=rng)
    field = WaveField(comps)
    x, y, t = 12.0, -7.0, 3.0
    h = 1e-4
    dfx = (field.elevation(x + h, y, t) - field.elevation(x - h, y, t)) / (2 * h)
    dfy = (field.elevation(x, y + h, t) - field.elevation(x, y - h, t)) / (2 * h)
    sx, sy = field.slope(x, y, t)
    assert sx == pytest.approx(dfx, abs=1e-6)
    assert sy == pytest.approx(dfy, abs=1e-6)


def test_components_are_deterministic_given_seed():
    s = SeaState(2.5, 7.0, 90.0, 25.0)
    a = components_from_sea_state(s, n=16, rng=np.random.default_rng(7))
    b = components_from_sea_state(s, n=16, rng=np.random.default_rng(7))
    assert [c.amp for c in a] == [c.amp for c in b]
    assert [c.phase for c in a] == [c.phase for c in b]


def test_deep_water_dispersion_holds():
    comps = components_from_sea_state(
        SeaState(2.0, 6.0, 0.0, 10.0), n=12, rng=np.random.default_rng(1)
    )
    for c in comps:
        k = math.hypot(c.kx, c.ky)
        assert c.omega ** 2 == pytest.approx(GRAVITY * k, rel=1e-9)


def test_significant_height_is_approximately_recovered():
    # Hs ~ 4 * std(eta). Sample eta over space/time, check within tolerance.
    s = SeaState(hs=2.0, tp=6.0, mean_dir_deg=0.0, spread_deg=10.0)
    field = WaveField(components_from_sea_state(s, n=64, rng=np.random.default_rng(3)))
    rng = np.random.default_rng(99)
    samples = [
        field.elevation(rng.uniform(0, 500), rng.uniform(0, 500), rng.uniform(0, 300))
        for _ in range(4000)
    ]
    hs_est = 4.0 * float(np.std(samples))
    assert hs_est == pytest.approx(2.0, rel=0.15)


def test_pm_zeroth_moment_recovers_hs_analytically():
    # Deterministic guard on the spectral normalization: m0 = integral of S(w) dw
    # equals (Hs/4)^2, so 4*sqrt(m0) == Hs. No sampling noise, so this catches an
    # ~11% normalization bias that the Monte-Carlo test above cannot.
    hs, tp = 2.5, 7.0
    omega_p = 2.0 * math.pi / tp
    ws = np.linspace(1e-3, 8.0 * omega_p, 200_000)
    s_vals = np.array([pierson_moskowitz(float(w), omega_p, hs) for w in ws])
    m0 = float(np.trapezoid(s_vals, ws))
    assert 4.0 * math.sqrt(m0) == pytest.approx(hs, rel=0.01)


def test_pierson_moskowitz_peaks_near_omega_p():
    op = 2 * math.pi / 6.0
    s_peak = pierson_moskowitz(op, op, hs=2.0)
    s_low = pierson_moskowitz(op * 0.5, op, hs=2.0)
    s_high = pierson_moskowitz(op * 2.0, op, hs=2.0)
    assert s_peak > s_low
    assert s_peak > s_high
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_waves.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim.waves'`.

- [ ] **Step 3: Write minimal implementation**

```python
# sim/waves.py
"""Synthetic ocean wave field.

The sea surface is modelled as a sum of many sinusoidal components (the standard
random-phase / linear-superposition model of ocean waves). Component amplitudes
are drawn from a Pierson-Moskowitz spectrum seeded by the SeaState, directions
are spread around the mean wave direction, and phases are random. Because the
field is analytic, we can evaluate elevation and slope at ANY (x, y, t) at any
resolution -- which is exactly why the coarse API granularity stops mattering.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from sim.seastate import GRAVITY, SeaState


@dataclass(frozen=True)
class WaveComponent:
    amp: float      # amplitude [m]
    omega: float    # angular frequency [rad/s]
    kx: float       # wavenumber x-component [rad/m]
    ky: float       # wavenumber y-component [rad/m]
    phase: float    # phase offset [rad]


def pierson_moskowitz(omega: float, omega_p: float, hs: float) -> float:
    """Pierson-Moskowitz spectral density S(omega) [m^2 s], scaled to Hs.

    Shape: S(w) = (alpha / w^5) * exp(-B * (w_p / w)^4) with B = 1.25, with alpha
    chosen so that the zeroth moment m0 = (Hs/4)^2. For this PM shape the closed
    form is m0 = alpha / (4 * B * w_p^4) = alpha / (5 w_p^4), hence
    alpha = 5 w_p^4 * (Hs/4)^2  (equivalently alpha = (5/16) Hs^2 w_p^4).
    """
    if omega <= 0.0:
        return 0.0
    alpha = 5.0 * omega_p ** 4 * (hs / 4.0) ** 2
    return (alpha / omega ** 5) * math.exp(-1.25 * (omega_p / omega) ** 4)


def components_from_sea_state(
    sea: SeaState, n: int, rng: np.random.Generator
) -> list[WaveComponent]:
    """Discretise the PM spectrum into n wave components with spread directions."""
    omega_p = 2.0 * math.pi / sea.tp
    # Sample frequency band around the peak: [0.4, 3.0] * omega_p is plenty.
    omega_lo, omega_hi = 0.4 * omega_p, 3.0 * omega_p
    edges = np.linspace(omega_lo, omega_hi, n + 1)
    d_omega = edges[1] - edges[0]
    centers = 0.5 * (edges[:-1] + edges[1:])

    mean_dir = math.radians(sea.mean_dir_deg)
    spread = math.radians(sea.spread_deg)

    comps: list[WaveComponent] = []
    for w in centers:
        s_val = pierson_moskowitz(float(w), omega_p, sea.hs)
        amp = math.sqrt(max(0.0, 2.0 * s_val * d_omega))
        k = w * w / GRAVITY  # deep-water dispersion
        theta = mean_dir + rng.normal(0.0, spread) if spread > 0 else mean_dir
        kx = k * math.cos(theta)
        ky = k * math.sin(theta)
        phase = float(rng.uniform(0.0, 2.0 * math.pi))
        comps.append(WaveComponent(amp=amp, omega=float(w), kx=kx, ky=ky, phase=phase))
    return comps


class WaveField:
    def __init__(self, components: list[WaveComponent]) -> None:
        self.components = components

    def elevation(self, x: float, y: float, t: float) -> float:
        total = 0.0
        for c in self.components:
            total += c.amp * math.cos(c.kx * x + c.ky * y - c.omega * t + c.phase)
        return total

    def slope(self, x: float, y: float, t: float) -> tuple[float, float]:
        """Analytic (d_eta/dx, d_eta/dy). Small-angle: slope ~ tan(angle) ~ angle."""
        sx = 0.0
        sy = 0.0
        for c in self.components:
            s = math.sin(c.kx * x + c.ky * y - c.omega * t + c.phase)
            sx += -c.amp * c.kx * s
            sy += -c.amp * c.ky * s
        return sx, sy
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_waves.py -q`
Expected: PASS (6 passed). (If `test_significant_height_is_approximately_recovered` is flaky at the 20% tolerance, it indicates too few components — n=64 with the fixed seeds above satisfies it.)

- [ ] **Step 5: Commit**

```bash
git add sim/waves.py tests/test_waves.py
git commit -m "feat(sim): add Gerstner/PM wave field with elevation and slope"
```

---

### Task 1.4: Dynamics — 6-DOF seakeeping model + RK4 integrator

**Files:**
- Create: `sim/dynamics.py`
- Test: `tests/test_dynamics.py`

**Interfaces:**
- Consumes: `WaveField` from `sim.waves`; `Route` from `sim.route`.
- Produces:
  - `@dataclass(frozen=True) VesselState` with `t, x, y, heading_deg, heave, heave_rate, pitch, pitch_rate, roll, roll_rate` (heave [m], pitch/roll [rad] and their rates).
  - `@dataclass SeakeepingParams` with natural frequencies + damping ratios: `wn_heave, zeta_heave, wn_pitch, zeta_pitch, wn_roll, zeta_roll` (roll defaults to a long natural period).
  - `class SeakeepingModel(route, wave_field, params)`:
    - `derivatives(state_vec, t) -> np.ndarray` — the ODE RHS for the 3 driven DOF.
    - `step(state: VesselState, dt: float) -> VesselState` — advance one RK4 step; fills x/y/heading from the route.
    - `initial_state() -> VesselState`.

  The seakeeping model: each driven DOF is a damped 2nd-order system pulled toward the local wave geometry. Heave tracks surface elevation η; pitch tracks along-ship slope; roll tracks athwart-ship slope:
  `heave'' = -2 ζ_h ω_h heave' - ω_h² (heave - η)`
  `pitch'' = -2 ζ_p ω_p pitch' - ω_p² (pitch - slope_along)`
  `roll''  = -2 ζ_r ω_r roll'  - ω_r² (roll  - slope_athwart)`
  where slope_along/athwart are the wave slope rotated into the ship frame by heading.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_dynamics.py
import math
import numpy as np
import pytest
from sim.route import Route
from sim.waves import WaveField, WaveComponent
from sim.dynamics import SeakeepingModel, SeakeepingParams, VesselState


def _still_model():
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    calm = WaveField([])  # no components -> flat sea
    return SeakeepingModel(route, calm, SeakeepingParams())


def test_calm_sea_stays_at_rest():
    model = _still_model()
    state = model.initial_state()
    for _ in range(500):
        state = model.step(state, dt=0.02)
    assert state.heave == pytest.approx(0.0, abs=1e-9)
    assert state.pitch == pytest.approx(0.0, abs=1e-9)
    assert state.roll == pytest.approx(0.0, abs=1e-9)


def test_motion_stays_bounded_in_rough_sea():
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    # Strong single wave component
    field = WaveField([WaveComponent(amp=2.0, omega=1.0, kx=0.1, ky=0.05, phase=0.0)])
    model = SeakeepingModel(route, field, SeakeepingParams())
    state = model.initial_state()
    max_heave = 0.0
    for _ in range(5000):
        state = model.step(state, dt=0.02)
        max_heave = max(max_heave, abs(state.heave))
    assert math.isfinite(max_heave)
    assert max_heave < 20.0  # bounded -> integrator stable, no blow-up


def test_step_advances_time_and_position():
    model = _still_model()
    s0 = model.initial_state()
    s1 = model.step(s0, dt=0.5)
    assert s1.t == pytest.approx(0.5)
    assert (s1.x, s1.y) != (s0.x, s0.y)  # moved along route


def test_static_slope_produces_offset_pitch():
    # A frozen (omega=0) wave with a pi/2 phase presents a CONSTANT non-zero slope
    # at the vessel's near-origin position: eta = cos(kx*x + pi/2), so
    # d(eta)/dx = -kx*sin(kx*x + pi/2) = -kx*cos(kx*x) ~ -kx at x~0. (A plain
    # cosine, phase=0, has zero slope at the origin, so pitch would settle at ~0
    # and this assertion would spuriously fail.) Pitch should settle toward the
    # heading-projected static slope -> a non-zero offset.
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=0.0001)
    field = WaveField([WaveComponent(amp=1.0, omega=0.0, kx=0.02, ky=0.0, phase=math.pi / 2)])
    model = SeakeepingModel(route, field, SeakeepingParams())
    state = model.initial_state()
    for _ in range(20000):
        state = model.step(state, dt=0.02)
    # settled pitch should be finite and non-zero (tracking the static slope)
    assert math.isfinite(state.pitch)
    assert abs(state.pitch) > 1e-4
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_dynamics.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim.dynamics'`.

- [ ] **Step 3: Write minimal implementation**

```python
# sim/dynamics.py
"""Simplified 6-DOF seakeeping model.

Heave, pitch, and roll are modelled as damped second-order systems forced by the
local wave geometry: heave follows surface elevation, pitch follows the wave
slope along the hull, roll follows the slope across the hull. Surge/sway/yaw are
kinematic -- taken directly from the route (position + heading). This is a
deliberately reduced model (spec: Gerstner + coupled ODE, not full nonlinear
hydrodynamics) but captures the qualitative seakeeping response and is what the
sensor layer measures.

Integrated with classic RK4 at a fixed step.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from sim.route import Route
from sim.waves import WaveField


@dataclass(frozen=True)
class VesselState:
    t: float
    x: float
    y: float
    heading_deg: float
    heave: float
    heave_rate: float
    pitch: float
    pitch_rate: float
    roll: float
    roll_rate: float


@dataclass
class SeakeepingParams:
    wn_heave: float = 2.0 * math.pi / 5.0    # ~5 s natural period
    zeta_heave: float = 0.20
    wn_pitch: float = 2.0 * math.pi / 6.0    # ~6 s
    zeta_pitch: float = 0.25
    wn_roll: float = 2.0 * math.pi / 10.0    # ~10 s (rolls are slow)
    zeta_roll: float = 0.08                  # lightly damped -> resonant


class SeakeepingModel:
    def __init__(self, route: Route, wave_field: WaveField, params: SeakeepingParams) -> None:
        self.route = route
        self.wave_field = wave_field
        self.params = params

    def initial_state(self) -> VesselState:
        x, y = self.route.local_xy(0.0)
        return VesselState(
            t=0.0, x=x, y=y, heading_deg=self.route.heading_deg(0.0),
            heave=0.0, heave_rate=0.0, pitch=0.0, pitch_rate=0.0, roll=0.0, roll_rate=0.0,
        )

    def _forcing(self, t: float) -> tuple[float, float, float]:
        """Return (elevation, slope_along, slope_athwart) at the vessel at time t."""
        x, y = self.route.local_xy(t)
        eta = self.wave_field.elevation(x, y, t)
        sx, sy = self.wave_field.slope(x, y, t)
        hdg = math.radians(self.route.heading_deg(t))
        # Rotate world slope (East=x, North=y) into ship frame.
        # along = component in heading direction; athwart = perpendicular.
        along = sx * math.sin(hdg) + sy * math.cos(hdg)
        athwart = sx * math.cos(hdg) - sy * math.sin(hdg)
        return eta, along, athwart

    def derivatives(self, s: np.ndarray, t: float) -> np.ndarray:
        """s = [heave, heave_rate, pitch, pitch_rate, roll, roll_rate]."""
        p = self.params
        eta, along, athwart = self._forcing(t)
        heave, heave_rate, pitch, pitch_rate, roll, roll_rate = s
        heave_acc = -2 * p.zeta_heave * p.wn_heave * heave_rate - p.wn_heave ** 2 * (heave - eta)
        pitch_acc = -2 * p.zeta_pitch * p.wn_pitch * pitch_rate - p.wn_pitch ** 2 * (pitch - along)
        roll_acc = -2 * p.zeta_roll * p.wn_roll * roll_rate - p.wn_roll ** 2 * (roll - athwart)
        return np.array([heave_rate, heave_acc, pitch_rate, pitch_acc, roll_rate, roll_acc])

    def step(self, state: VesselState, dt: float) -> VesselState:
        s = np.array([
            state.heave, state.heave_rate, state.pitch,
            state.pitch_rate, state.roll, state.roll_rate,
        ])
        t = state.t
        k1 = self.derivatives(s, t)
        k2 = self.derivatives(s + 0.5 * dt * k1, t + 0.5 * dt)
        k3 = self.derivatives(s + 0.5 * dt * k2, t + 0.5 * dt)
        k4 = self.derivatives(s + dt * k3, t + dt)
        s_next = s + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        t_next = t + dt
        x, y = self.route.local_xy(t_next)
        return VesselState(
            t=t_next, x=x, y=y, heading_deg=self.route.heading_deg(t_next),
            heave=float(s_next[0]), heave_rate=float(s_next[1]),
            pitch=float(s_next[2]), pitch_rate=float(s_next[3]),
            roll=float(s_next[4]), roll_rate=float(s_next[5]),
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_dynamics.py -q`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add sim/dynamics.py tests/test_dynamics.py
git commit -m "feat(sim): add 6-DOF seakeeping model with RK4 integrator"
```

---

### Task 1.5: Sensors — IMU/GPS/wave-radar emulation with noise

**Files:**
- Create: `sim/sensors.py`
- Test: `tests/test_sensors.py`

**Interfaces:**
- Consumes: `VesselState` from `sim.dynamics`; `Route` from `sim.route`; `SeaState` from `sim.seastate`.
- Produces:
  - `@dataclass ImuReading`: `t, ax, ay, az, gx, gy, gz` (accel m/s², body-frame; gyro rad/s).
  - `@dataclass GpsReading`: `t, lat, lon, sog` (speed over ground m/s).
  - `@dataclass WaveRadarReading`: `t, hs_est`.
  - `@dataclass SensorConfig`: noise sigmas + biases with defaults (`accel_sigma=0.05`, `gyro_sigma=0.005`, `gps_sigma_deg=1e-5`, `hs_sigma=0.1`, plus `accel_bias`, `gyro_bias`).
  - `class SensorSuite(route, config, rng)`:
    - `imu(state, prev_state, dt) -> ImuReading` — vertical accel from heave (finite-diff of heave_rate), gravity projected by pitch/roll, angular rates from pitch_rate/roll_rate; adds bias + Gaussian noise.
    - `gps(state) -> GpsReading` — lat/lon from route + noise; sog from route speed.
    - `wave_radar(state, sea) -> WaveRadarReading` — `sea.hs` + noise.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_sensors.py
import numpy as np
import pytest
from sim.route import Route
from sim.seastate import SeaState
from sim.dynamics import VesselState
from sim.sensors import SensorSuite, SensorConfig


def _route():
    return Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)


def _state(t=0.0, heave_rate=0.0, pitch_rate=0.0, roll_rate=0.0):
    return VesselState(
        t=t, x=0.0, y=0.0, heading_deg=170.0,
        heave=0.0, heave_rate=heave_rate, pitch=0.0, pitch_rate=pitch_rate,
        roll=0.0, roll_rate=roll_rate,
    )


def test_imu_gravity_shows_on_z_at_rest():
    suite = SensorSuite(_route(), SensorConfig(accel_sigma=0.0, accel_bias=0.0), np.random.default_rng(0))
    r = suite.imu(_state(), _state(), dt=0.02)
    assert r.az == pytest.approx(9.80665, abs=1e-6)  # ~1g upward reaction, no motion


def test_imu_gyro_tracks_angular_rates():
    suite = SensorSuite(_route(), SensorConfig(gyro_sigma=0.0, gyro_bias=0.0), np.random.default_rng(0))
    r = suite.imu(_state(pitch_rate=0.1, roll_rate=-0.2), _state(), dt=0.02)
    assert r.gy == pytest.approx(0.1, abs=1e-9)
    assert r.gx == pytest.approx(-0.2, abs=1e-9)


def test_imu_noise_has_expected_std():
    suite = SensorSuite(_route(), SensorConfig(accel_sigma=0.05, accel_bias=0.0), np.random.default_rng(123))
    zs = [suite.imu(_state(), _state(), dt=0.02).az for _ in range(5000)]
    assert np.mean(zs) == pytest.approx(9.80665, abs=0.01)
    assert np.std(zs) == pytest.approx(0.05, rel=0.1)


def test_gps_returns_route_position_with_small_noise():
    suite = SensorSuite(_route(), SensorConfig(gps_sigma_deg=0.0), np.random.default_rng(0))
    g = suite.gps(_state(t=0.0))
    assert g.lat == pytest.approx(54.56, abs=1e-6)
    assert g.lon == pytest.approx(11.93, abs=1e-6)
    assert g.sog == pytest.approx(5.0, abs=1e-9)


def test_wave_radar_estimates_hs():
    suite = SensorSuite(_route(), SensorConfig(hs_sigma=0.0), np.random.default_rng(0))
    sea = SeaState(hs=2.3, tp=6.0, mean_dir_deg=0.0, spread_deg=10.0)
    assert suite.wave_radar(_state(), sea).hs_est == pytest.approx(2.3, abs=1e-9)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_sensors.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'sim.sensors'`.

- [ ] **Step 3: Write minimal implementation**

```python
# sim/sensors.py
"""Sensor emulation: turn the true vessel state into noisy, biased sensor readings.

Real autonomy stacks never see ground truth -- they see imperfect sensors. This
layer produces IMU (accelerometer + gyro), GPS, and a wave-radar Hs estimate,
each with configurable Gaussian noise and constant bias, from a seeded RNG so
runs are reproducible. Downstream stream processing (Phase 4+) then has to
recover useful signal from this noise -- which is the point.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from sim.dynamics import VesselState
from sim.route import Route
from sim.seastate import GRAVITY, SeaState


@dataclass
class ImuReading:
    t: float
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float


@dataclass
class GpsReading:
    t: float
    lat: float
    lon: float
    sog: float


@dataclass
class WaveRadarReading:
    t: float
    hs_est: float


@dataclass
class SensorConfig:
    accel_sigma: float = 0.05
    gyro_sigma: float = 0.005
    gps_sigma_deg: float = 1.0e-5
    hs_sigma: float = 0.1
    accel_bias: float = 0.02
    gyro_bias: float = 0.001


class SensorSuite:
    def __init__(self, route: Route, config: SensorConfig, rng: np.random.Generator) -> None:
        self.route = route
        self.config = config
        self.rng = rng

    def imu(self, state: VesselState, prev_state: VesselState, dt: float) -> ImuReading:
        c = self.config
        # Vertical acceleration from change in heave rate + gravity reaction.
        heave_acc = (state.heave_rate - prev_state.heave_rate) / dt if dt > 0 else 0.0
        # Body-frame specific force: gravity projected by tilt, plus heave accel on z.
        az = GRAVITY * math.cos(state.pitch) * math.cos(state.roll) + heave_acc
        ax = -GRAVITY * math.sin(state.pitch)
        ay = GRAVITY * math.sin(state.roll)
        gy = state.pitch_rate
        gx = state.roll_rate
        gz = 0.0
        return ImuReading(
            t=state.t,
            ax=ax + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            ay=ay + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            az=az + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            gx=gx + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
            gy=gy + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
            gz=gz + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
        )

    def gps(self, state: VesselState) -> GpsReading:
        c = self.config
        lat, lon = self.route.position(state.t)
        return GpsReading(
            t=state.t,
            lat=lat + self.rng.normal(0.0, c.gps_sigma_deg),
            lon=lon + self.rng.normal(0.0, c.gps_sigma_deg),
            sog=self.route.speed_mps,
        )

    def wave_radar(self, state: VesselState, sea: SeaState) -> WaveRadarReading:
        c = self.config
        return WaveRadarReading(t=state.t, hs_est=sea.hs + self.rng.normal(0.0, c.hs_sigma))
```

Note on `test_imu_gravity_shows_on_z_at_rest`: with `accel_bias=0.0` and `accel_sigma=0.0` passed in the test, `az = GRAVITY*cos(0)*cos(0) + 0 = 9.80665`. The default config has a bias; tests that check exact values disable it explicitly.

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_sensors.py -q`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add sim/sensors.py tests/test_sensors.py
git commit -m "feat(sim): add IMU/GPS/wave-radar sensor emulation with noise and bias"
```

---

### Task 1.6: Runner CLI + plots + learning doc 01

**Files:**
- Create: `sim/runner.py`, `docs/learning/01-ocean-waves-and-seakeeping.md`
- Modify: `README.md` (tick Phase 1 checkbox)

**Interfaces:**
- Consumes: everything above.
- Produces: `main()` entrypoint runnable via `python -m sim.runner`; writes `out/motion.png` and `out/sea_surface.png`; prints a summary (max roll/pitch/heave, RMS vertical accel). This is the **observable deliverable** for Phase 1.

- [ ] **Step 1: Write the runner**

```python
# sim/runner.py
"""Run the simulation end-to-end and produce plots. No Kafka yet.

    uv run python -m sim.runner --duration 300 --seed 7

Writes out/motion.png (heave/pitch/roll vs time) and out/sea_surface.png (a
snapshot of the wave field), and prints motion summary statistics.
"""
from __future__ import annotations

import argparse
import os

import matplotlib

matplotlib.use("Agg")  # headless
import matplotlib.pyplot as plt
import numpy as np

from sim.dynamics import SeakeepingModel, SeakeepingParams
from sim.route import WAYPOINTS_GEDSER_ROSTOCK, Route
from sim.seastate import ConstantEnvironmentSource, SeaState
from sim.sensors import SensorConfig, SensorSuite
from sim.waves import WaveField, components_from_sea_state


def run(duration: float, dt: float, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    sea = SeaState(hs=2.0, tp=6.0, mean_dir_deg=200.0, spread_deg=20.0)
    env = ConstantEnvironmentSource(sea)  # noqa: F841  (used conceptually; Phase 2 swaps this)
    field = WaveField(components_from_sea_state(sea, n=64, rng=rng))
    route = Route(waypoints=WAYPOINTS_GEDSER_ROSTOCK, speed_mps=8.0)
    model = SeakeepingModel(route, field, SeakeepingParams())
    sensors = SensorSuite(route, SensorConfig(), rng)

    n = int(duration / dt)
    ts, heave, pitch, roll, az = [], [], [], [], []
    state = model.initial_state()
    prev = state
    for _ in range(n):
        prev, state = state, model.step(state, dt)
        imu = sensors.imu(state, prev, dt)
        ts.append(state.t)
        heave.append(state.heave)
        pitch.append(np.degrees(state.pitch))
        roll.append(np.degrees(state.roll))
        az.append(imu.az)

    os.makedirs("out", exist_ok=True)

    fig, axs = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    axs[0].plot(ts, heave); axs[0].set_ylabel("heave [m]")
    axs[1].plot(ts, pitch); axs[1].set_ylabel("pitch [deg]")
    axs[2].plot(ts, roll); axs[2].set_ylabel("roll [deg]"); axs[2].set_xlabel("t [s]")
    fig.suptitle("Vessel motion — Gedser→Rostock (Hs=2.0 m, Tp=6 s)")
    fig.savefig("out/motion.png", dpi=120); plt.close(fig)

    gx, gy = np.meshgrid(np.linspace(0, 300, 120), np.linspace(0, 300, 120))
    surf = np.vectorize(lambda x, y: field.elevation(x, y, 0.0))(gx, gy)
    fig2, ax2 = plt.subplots(figsize=(7, 6))
    im = ax2.pcolormesh(gx, gy, surf, shading="auto")
    ax2.set_title("Sea surface elevation snapshot [m]"); ax2.set_xlabel("East [m]"); ax2.set_ylabel("North [m]")
    fig2.colorbar(im, ax=ax2); fig2.savefig("out/sea_surface.png", dpi=120); plt.close(fig2)

    az_arr = np.array(az)
    return {
        "samples": n,
        "max_heave_m": float(np.max(np.abs(heave))),
        "max_pitch_deg": float(np.max(np.abs(pitch))),
        "max_roll_deg": float(np.max(np.abs(roll))),
        "rms_vert_accel": float(np.sqrt(np.mean((az_arr - np.mean(az_arr)) ** 2))),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Vessel seakeeping simulation")
    ap.add_argument("--duration", type=float, default=300.0)
    ap.add_argument("--dt", type=float, default=0.02)  # 50 Hz
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    summary = run(args.duration, args.dt, args.seed)
    print("Simulation complete:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print("Plots written to out/motion.png and out/sea_surface.png")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Add a smoke test for the runner**

```python
# append to tests/test_sensors.py OR create tests/test_runner.py
from sim.runner import run


def test_runner_smoke_produces_finite_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    summary = run(duration=5.0, dt=0.02, seed=1)
    assert summary["samples"] == 250
    assert summary["max_heave_m"] >= 0.0
    assert (tmp_path / "out" / "motion.png").exists()
    assert (tmp_path / "out" / "sea_surface.png").exists()
```

- [ ] **Step 3: Run the smoke test**

Run: `uv run pytest tests/test_runner.py -q`
Expected: PASS (1 passed).

- [ ] **Step 4: Run the simulation for real and observe output**

Run: `uv run python -m sim.runner --duration 300 --seed 7`
Expected: prints a summary with finite, plausible numbers (e.g. max_heave_m of order 1–3 m, max_roll_deg of order a few–20°); creates `out/motion.png` and `out/sea_surface.png`. Open the PNGs to confirm wavy, bounded motion traces and a wave-like surface.

- [ ] **Step 5: Write `docs/learning/01-ocean-waves-and-seakeeping.md`**

```markdown
# 01 — Ocean waves & seakeeping (the physics core)

## The big idea
We do NOT fetch the wave field. We fetch a handful of bulk parameters (Hs, Tp,
direction) and SYNTHESIZE the field. That is why the open-meteo spatial
granularity limitation no longer matters — the resolution now comes from math,
not from the API.

## Waves as a sum of sinusoids
The sea surface is modelled as a superposition of many sinusoidal components:

    eta(x, y, t) = sum_i a_i * cos(k_i . x - omega_i * t + phase_i)

- **Dispersion (deep water):** omega^2 = g * k. Longer waves travel faster.
- **Spectrum:** component amplitudes come from the Pierson-Moskowitz spectrum
  S(omega), scaled so that Hs = 4 * sqrt(m0) (m0 = area under the spectrum).
  a_i = sqrt(2 * S(omega_i) * d_omega).
- **Direction & phase:** directions spread around the mean; phases are random.
  Random phase is what makes it look like a real, irregular sea rather than a
  single clean swell.

## From waves to vessel motion (seakeeping)
Each of heave/pitch/roll is a damped second-order system driven by the local
wave geometry:

    x'' = -2*zeta*wn*x' - wn^2 * (x - forcing)

- heave follows surface elevation
- pitch follows the wave slope along the hull
- roll follows the slope across the hull (and rolls slowly + lightly damped, so
  it can resonate — the classic seasickness culprit)

This is a reduced model (real naval architecture uses Response Amplitude
Operators / strip theory), but it captures resonance, phase lag, and bounded
oscillation correctly.

## Why RK4
The ODE is integrated with 4th-order Runge-Kutta at 50 Hz. RK4 is the standard
general-purpose fixed-step integrator: far more accurate than Euler for the same
step, and stable for these lightly-damped oscillators.

## What to look at
- `out/motion.png` — heave/pitch/roll traces. Note roll's slow, large swings.
- `out/sea_surface.png` — a snapshot of the synthesized irregular sea.

## Reading
- Pierson-Moskowitz & JONSWAP spectra (ocean wave spectra)
- Linear wave theory / Airy waves; Gerstner (trochoidal) waves
- Seakeeping: RAOs, roll resonance, ISO 2631 (comfort) — used in Phase 4
```

- [ ] **Step 6: Tick the Phase 1 box in `README.md`**

Change `- [ ] Phase 1 — simulation core ...` to `- [x] Phase 1 — simulation core ...`.

- [ ] **Step 7: Commit**

```bash
git add sim/runner.py tests/test_runner.py docs/learning/01-ocean-waves-and-seakeeping.md README.md
git commit -m "feat(sim): add simulation runner with plots and physics learning notes"
```

---

## Self-Review

**1. Spec coverage (Phase 0 + Phase 1 scope):**
- Repo hygiene / purge venv / .gitignore → Task 0.1 ✓
- Retire Java GUI → Task 0.2 + ADR 0001 ✓
- uv / requirements / Makefile → Task 0.3 ✓
- CI (lint + tests) → Task 0.4 ✓
- README rewrite → Task 0.4 ✓
- `sim/route.py` → Task 1.2 ✓
- `sim/environment.py` interface: the *interface* (`EnvironmentSource` + `SeaState` + `ConstantEnvironmentSource`) lands in `sim/seastate.py` (Task 1.1); the network adapters are explicitly Phase 2. Naming note: spec said `environment.py`; the protocol lives in `seastate.py` and Phase 2 adds `environment.py` with the adapters. ✓ (documented)
- `sim/waves.py` (Gerstner/spectrum) → Task 1.3 ✓
- `sim/dynamics.py` (6-DOF ODE) → Task 1.4 ✓
- `sim/sensors.py` → Task 1.5 ✓
- Physics unit tests (determinism, ODE stability, sensor-noise stats) → Tasks 1.3–1.5 ✓
- Learning docs + ADRs → Tasks 0.2, 0.4, 1.6 ✓
- Runnable/observable at phase end → Task 1.6 ✓
- Producer / Kafka / Flink / Timescale / Grafana → OUT OF SCOPE for this plan (Phases 2–7, separate plans). ✓

**2. Placeholder scan:** No TBD/TODO/"add error handling"/"similar to Task N". All code steps contain complete code. ✓

**3. Type consistency:** `SeaState(hs, tp, mean_dir_deg, spread_deg, depth)` used consistently across seastate/waves/sensors/runner. `WaveComponent(amp, omega, kx, ky, phase)` consistent across waves/dynamics tests. `VesselState` field names consistent across dynamics/sensors/runner. `SensorConfig` field names (`accel_sigma`, `accel_bias`, `gyro_sigma`, `gyro_bias`, `gps_sigma_deg`, `hs_sigma`) consistent across sensors.py and test. `Route.speed_mps`, `Route.position`, `Route.local_xy`, `Route.heading_deg` consistent. ✓

## Deliverable at end of this plan

A clean, CI-backed repo where `make sim` runs a physically-plausible Gedser→Rostock seakeeping simulation offline, writes motion + sea-surface plots, and is covered by deterministic physics tests — plus two learning docs and one ADR. This is the foundation the streaming stack (Phase 2+) builds on.
