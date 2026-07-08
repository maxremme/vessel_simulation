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
