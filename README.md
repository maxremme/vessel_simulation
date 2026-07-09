# Vessel Digital Twin — Streaming Seakeeping Platform

A physics-driven digital twin of the Gedser–Rostock Baltic ferry. It synthesizes a
high-resolution ocean wave field and the vessel's 6-DOF motion response, streams high-rate
sensor telemetry through Kafka, processes it with Apache Flink, persists it to TimescaleDB,
and visualizes it in Grafana.

## Why synthesize the wave field?

Public marine forecast APIs provide sea-state parameters on a coarse spatial grid — far too
coarse to resolve how conditions vary along a single ferry crossing. Rather than treat the
API value as the wave field, this project treats it as a **boundary condition**: it pulls a
handful of bulk parameters (significant wave height, peak period, mean direction) and
**synthesizes** the spatially- and temporally-resolved sea surface from ocean-wave physics
(Pierson–Moskowitz spectrum → Gerstner wave superposition). The vessel's heave, pitch, and
roll response is then integrated as a 6-DOF seakeeping model. Resolution comes from physics,
not from the API.

## Architecture

```
Marine data source ──(bulk sea-state: Hs, Tp, direction)──┐
   (open-meteo / Copernicus Marine)                       ▼
                                     Simulation engine (Python)
                                     route → wave field → 6-DOF seakeeping → sensors
                                                          │  high-rate telemetry
                                                    Kafka (KRaft)
                                                          │
                                     Apache Flink — motion analytics + safety detection
                                                          │
                                                    TimescaleDB
                                                          │
                                                       Grafana
```

## Components

| Module | Responsibility |
|---|---|
| `sim/seastate.py` | `SeaState` value object and the `EnvironmentSource` interface |
| `sim/environment.py` | Marine data adapters (open-meteo, Copernicus Marine) |
| `sim/route.py` | Gedser–Rostock route: position, heading, local tangent-plane coordinates |
| `sim/waves.py` | Pierson–Moskowitz spectrum → Gerstner wave field (elevation, slope) |
| `sim/dynamics.py` | 6-DOF seakeeping model (heave/pitch/roll) with an RK4 integrator |
| `sim/sensors.py` | IMU / GPS / wave-radar emulation with realistic noise and bias |
| `sim/runner.py` | Runs the simulation and renders motion + sea-surface plots |

## Tech stack

Python 3.12 · NumPy / SciPy · xarray + Copernicus Marine toolbox · Apache Kafka · Apache
Flink · TimescaleDB · Grafana · Docker Compose.

## Quickstart

```bash
uv sync           # install dependencies
make test         # run the test suite
make sim          # run the simulation; writes plots to out/
```

Seed the simulation from live marine data:

```bash
uv run python -m sim.runner --source openmeteo      # free marine API
uv run python -m sim.runner --source cmems          # Copernicus Marine (requires login)
```

### Live 3D view

With Kafka broker and producer running, render the vessel's motion in real-time 3D:

```bash
make kafka-up     # start Kafka broker
make produce      # start telemetry producer
make viz3d        # open interactive 3D visualization
```

The 3D window shows the vessel heaving, pitching, and rolling in sync with streamed telemetry.

## Roadmap

- [x] Simulation core — route, wave field, 6-DOF seakeeping, sensor emulation
- [x] Marine data sources — open-meteo and Copernicus Marine adapters
- [x] Kafka streaming backbone (KRaft)
- [ ] Flink motion analytics
- [ ] Safety / anomaly detection
- [ ] TimescaleDB + Grafana observability
- [ ] Full-stack Docker Compose
