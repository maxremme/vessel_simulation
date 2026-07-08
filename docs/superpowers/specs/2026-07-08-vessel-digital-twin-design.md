# Vessel Digital Twin — Streaming Seakeeping Platform

**Status:** Approved design
**Date:** 2026-07-08
**Author:** max (with Claude)

## 1. Purpose

Two goals, equal weight:

1. **Demo.** A portfolio-grade project supporting an application for an autonomous-vessels role at the German Aerospace Center (DLR). It must read as real marine-engineering + data-engineering work, not a toy.
2. **Learning vehicle.** The author is building competence in these technologies (Kafka, stream processing, ocean physics, observability, containerized data platforms). The build process must *teach* — industry best practices, the "why" behind each decision, and code the author can understand and reuse afterward.

Both goals bind the plan. "Correct but opaque" is a failure here; every phase must leave the author able to explain and reproduce what was built.

## 2. Background & problem with the original repo

The original repo ("Maritime Data Stream Project") streams a **single** open-meteo marine API point (one lat/long, hourly) into Kafka and renders it as **text labels** in a Java Swing GUI. The "wave simulation" is a label update; no wave, no vessel, no physics.

Known limitation (author-identified): the open-meteo marine API has **too coarse spatial granularity** to represent wave-height differences along the ~50 km Gedser–Rostock ferry route.

### 2.1 Resolution of the granularity concern

The limitation is fatal *only under the original design*, where the fetched API value **is** the displayed wave. In the new design the API is demoted to a **boundary condition**: it supplies a handful of bulk sea-state scalars (significant wave height `Hs`, peak/mean period `Tp`, mean wave direction, wind-sea/swell partitions, surface current). The spatially- and temporally-resolved wave field is **synthesized** by a physics model, not fetched. Two reasons this is sound:

1. Real sea state varies little across ~50 km of open Baltic at a single instant, so one regional point is an adequate descriptor.
2. The interesting variation (wave-to-wave, position-to-position, high temporal rate) is exactly what the physics generates — deterministically, at arbitrary resolution, faster than real time.

Therefore the API granularity constraint **does not affect the new architecture**. What *does* matter is pulling the right fields (the original code ignored `wave_period` and the wind/swell partitions).

## 3. High-level architecture

```
open-meteo / CMEMS  ──(boundary cond: Hs, Tp, wave dir, partitions, current)──┐
                                                                              ▼
                        ┌──────────────── Simulation Engine (Python) ─────────────────┐
                        │ route waypoints → Gerstner wave field →                       │
                        │ 6-DOF coupled-ODE vessel motion @50 Hz →                      │
                        │ sensor emulation (IMU / GPS / wave-radar + noise + bias)      │
                        └───────────────────────────┬──────────────────────────────────┘
                                                     │ produce (event-time, keyed by vessel_id)
                                        Kafka (KRaft mode, no ZooKeeper)
                              topics: vessel.imu · vessel.gps · vessel.env
                                                     │
                        ┌──────────────── PyFlink jobs (event-time, windowed) ─────────┐
                        │ A) motion analytics: RMS roll/pitch/heave-accel,             │
                        │    ISO-2631 motion-sickness index (MSI), significant motion  │
                        │ B) safety/anomaly: stateful sustained-roll / limit exceedance │
                        │    → vessel.alerts                                            │
                        └───────────────────────────┬──────────────────────────────────┘
                                              JDBC / sink
                                        TimescaleDB (hypertables)
                                                     │
                                                  Grafana
                       live 6-DOF · MSI gauge · route map · alert annotations
```

One `docker compose up` brings up: Kafka (KRaft), Flink JobManager + TaskManager, TimescaleDB, Grafana, and the simulation producer.

## 4. Components

### 4.1 Simulation engine (`sim/`, Python)

| Module | Responsibility | Depends on |
|---|---|---|
| `route.py` | Gedser–Rostock waypoints (reuse existing interpolated coords); vessel position + heading vs. time. | — |
| `environment.py` | `EnvironmentSource` interface + adapters. Fetches/caches bulk sea-state params → JONSWAP-style spectrum inputs + wind/swell partitions. **API = boundary condition only.** | source adapters |
| `waves.py` | Gerstner trochoidal wave superposition (N components seeded from spectrum) → local surface elevation + slope at `(x, y, t)`. | `environment` |
| `dynamics.py` | Coupled ODE for heave / pitch / roll (+ simplified surge / sway / yaw) forced by wave elevation & slope and current; fixed-step integrator @50 Hz. | `waves` |
| `sensors.py` | Emulate IMU (3-axis accel + 3-axis gyro @50 Hz), GPS (@2 Hz), wave-radar `Hs`, compass heading; add Gaussian noise + bias + dropout. | `dynamics` |
| `producer.py` | Emit to Kafka; key = `vessel_id`; embedded event-time timestamp; serialization contract (JSON first; note Avro/Schema-Registry as an industry upgrade). | `sensors` |

**`EnvironmentSource` adapters:**
- `OpenMeteoSource` — default, zero-friction. Pulls the **full** field set: `wave_height`, `wave_period`, `wave_direction`, `wind_wave_*`, `swell_wave_*`, `ocean_current_*`.
- `CMEMSSource` — Copernicus Marine (WAM/WW3 operational forecast). Real spectral/partitioned wave params on a grid; teaches NetCDF/xarray + geospatial + forecast-vs-reanalysis. Registration required.

Selection via config; physics code never changes when swapping.

### 4.2 Kafka (KRaft mode)

- KRaft (no ZooKeeper) — modern default; teaches the current Kafka control-plane model.
- Topics: `vessel.imu` (~50 Hz), `vessel.gps`, `vessel.env`, `vessel.alerts`. Partitioned by `vessel_id` (single vessel now; fleet-ready later).
- Event-time timestamps embedded in payload for correct windowing downstream.

### 4.3 PyFlink jobs (`flink/`)

- **Job A — motion analytics:** event-time sliding/tumbling windows + watermarks → RMS roll/pitch, RMS vertical (heave) acceleration, ISO-2631 motion-sickness dose / MSI, significant motion amplitudes.
- **Job B — safety/anomaly:** stateful detection of sustained excessive roll and limit exceedances (thresholds) → `vessel.alerts`.
- JDBC sink to TimescaleDB.
- Teaches: event-time vs processing-time, watermarks, windowing, keyed state, exactly-once/at-least-once tradeoffs.

### 4.4 TimescaleDB

- Hypertables: `telemetry` (downsampled raw), `motion_metrics`, `alerts`.
- Teaches: time-series modeling, hypertables/chunks, continuous aggregates, retention.

### 4.5 Grafana

- Datasource + dashboards provisioned **as code** (`grafana/`).
- Panels: live 6-DOF motion, MSI gauge, route map with vessel position, alert annotations.

### 4.6 Infrastructure & repo hygiene

- Single `docker-compose.yml` orchestrating all services; one-command up.
- **Remove the committed `kafka_env` venv (7110 tracked files)** from the tree; fix `.gitignore`.
- Dependency management via `uv` (or `requirements.txt`); `Makefile` for common tasks.
- GitHub Actions CI: lint + unit tests on push.
- Rewritten `README.md` + architecture diagram.

### 4.7 Retired: Java Swing GUI

Superseded by Grafana. Deleted from the tree (kept in git history). Rationale recorded in an ADR.

## 5. Testing strategy

- **Physics unit tests (pytest):** wave-superposition determinism; ODE stability / energy sanity; sensor-noise statistics; MSI formula vs. a reference value.
- **Flink job tests:** bounded input streams with known output windows.
- **CI:** lint + tests on push.

## 6. Learning / pedagogy process (binding on execution)

This is a learning project. Every phase MUST:

1. Ship `docs/learning/NN-topic.md` — a plain-language explainer: what was built, the theory (Gerstner math, JONSWAP spectrum, event-time & watermarks, hypertables, KRaft, ISO-2631), the tradeoffs, and "what industry does here."
2. Record real decisions as ADRs in `docs/adr/`.
3. Leave code heavily annotated, with a short reading list.
4. Be **runnable and observable at the end of the phase** — the author runs it, sees it work, and can explain it before the next layer starts.
5. Be preceded by a short explanation from the assistant — no black boxes handed over.

## 7. Scope guardrails (YAGNI)

- One vessel (partitioning is fleet-ready; fleet not built).
- No closed-loop control; **anomaly/safety detection only** as the autonomy signal.
- No bespoke 3D/web UI — Grafana only.
- No full nonlinear hydrodynamics — Gerstner + coupled ODE.
- JSON serialization first; Avro/Schema Registry noted as a future upgrade, not built now.

## 8. Phasing (high level; detailed plan follows separately)

0. **Repo reset & hygiene** — purge venv, restructure, `.gitignore`, tooling, CI skeleton, README stub. *Learning: repo/tooling best practices.*
1. **Simulation core** — route → Gerstner waves → 6-DOF ODE → sensors, as a runnable local script with plots (no Kafka yet). *Learning: ocean-wave & seakeeping physics.*
2. **Environment sources** — `EnvironmentSource` interface + open-meteo adapter (full fields); CMEMS adapter. *Learning: marine data, NetCDF/xarray.*
3. **Streaming backbone** — Kafka (KRaft) + producer; topics; event-time contract; consume/verify. *Learning: Kafka fundamentals, KRaft, partitioning.*
4. **Stream processing** — PyFlink motion-analytics job (windows, watermarks). *Learning: real stream processing.*
5. **Safety/anomaly job** — stateful detection → alerts. *Learning: keyed state, CEP-style patterns.*
6. **Storage + viz** — TimescaleDB sink + Grafana dashboards as code. *Learning: time-series DB + observability.*
7. **Polish** — full compose, README, diagram, CI green, tests. *Learning: reproducible data platforms.*

Each phase is independently runnable and demonstrable.

## 9. Success criteria

- `docker compose up` yields a live, physically-plausible vessel motion stream visualized in Grafana with working safety alerts.
- Author can explain every layer (physics, Kafka/KRaft, Flink windowing, Timescale, Grafana) and reproduce each from the learning docs.
- Data source is swappable (open-meteo ↔ CMEMS) without touching physics.
- Repo is clean (no committed venv), tested, CI-green, documented.
