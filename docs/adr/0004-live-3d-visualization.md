# ADR 0004: Live 3D vessel visualization

## Status
Accepted — 2026-07-09

## Context
A 3D view of the vessel's motion communicates the digital twin far better than
numeric dashboards for demonstration purposes.

## Decision
- Use **PyVista** (VTK) for a real-time desktop 3D view, driven by the existing
  `vessel.telemetry` Kafka stream — the visualization is just another consumer.
- The boat is a **procedural mesh** (no external model asset committed to the
  public repo); it can be swapped for a detailed model later without changing the
  motion-mapping logic.
- Map heave → vertical position, roll → rotation about the fore-aft axis, pitch →
  rotation about the beam axis (`motion_transform`, unit-tested).
- Rendering needs a display + live broker, so `run()` is verified manually
  (`make viz3d`); only the pure transform mapping is unit-tested (CI-safe).

## Consequences
- Compelling live demo with no new backend infrastructure.
- Not exercised in CI (no display); relies on manual verification.
- Desktop-only; a browser (Three.js + WebSocket) version is a possible future add.
