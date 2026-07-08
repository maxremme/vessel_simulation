# CLAUDE.md — Vessel Digital Twin

Project guide for AI assistants and contributors. Keep this current as the project evolves.

## What this is

A physics-driven digital twin of the Gedser–Rostock Baltic ferry. It synthesizes a
high-resolution ocean wave field + 6-DOF vessel motion, streams high-rate sensor
telemetry through Kafka, processes it with PyFlink, stores it in TimescaleDB, and
visualizes it in Grafana. It replaces an earlier toy that streamed a single API point
into a Java Swing text display.

Dual purpose: (1) a portfolio piece for an autonomous-vessels role at DLR, and
(2) a **learning project** — every phase must teach the underlying tech, not just work.

## Design source of truth

`docs/superpowers/specs/2026-07-08-vessel-digital-twin-design.md` — read it before making
architectural changes. Decisions are recorded as ADRs in `docs/adr/`. Per-phase learning
explainers live in `docs/learning/`.

## Architecture (one line)

env source (open-meteo / CMEMS, boundary condition only) → sim engine (Gerstner waves +
coupled-ODE seakeeping + sensor emulation) → Kafka (KRaft) → PyFlink (motion analytics +
safety anomaly) → TimescaleDB → Grafana.

Key idea: the API supplies only bulk sea-state scalars; the spatial/temporal wave field is
**synthesized**, so API spatial granularity is irrelevant.

## Working agreements

- **Commits:** logical, human-style, Conventional Commits. **No `Co-Authored-By` / "Generated with" trailers.**
- **Learning-first:** each phase ships a `docs/learning/NN-topic.md`, keeps code annotated,
  and must be runnable + observable before moving on. No black boxes.
- **Scope guardrails (YAGNI):** one vessel; anomaly/safety only (no closed-loop control);
  Grafana only (no bespoke UI); Gerstner + ODE (no full nonlinear hydro); JSON serialization first.
- Use the superpowers skills (TDD, systematic-debugging, verification-before-completion, etc.).

## Layout (target)

```
sim/        Python simulation engine (route, environment, waves, dynamics, sensors, producer)
flink/      PyFlink jobs (motion analytics, safety/anomaly)
grafana/    provisioned datasources + dashboards as code
docs/       specs, adr, learning
docker-compose.yml   full stack, one-command up
```

## Status

Design approved. Implementation not yet started. Phase plan in the spec §8.
Update this file's Status and Layout sections as phases land.
