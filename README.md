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
