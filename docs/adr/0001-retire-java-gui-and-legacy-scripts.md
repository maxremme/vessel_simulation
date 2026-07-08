# ADR 0001: Retire the Java Swing GUI and legacy producer/reader scripts

## Status
Accepted — 2026-07-08

## Context
The original prototype displayed a single open-meteo data point as text in a
Java Swing GUI, fed by a Python producer/reader pair. The project has been
redesigned around a synthesized physics wave field with a streaming pipeline and
Grafana-based visualization. The Swing GUI and the old scripts are superseded
and would only add maintenance surface.

## Decision
Remove `java_gui/`, `python_backend/maritime_data.py`, and
`python_backend/kafka_reader.py` from the tree. They remain in git history for
reference.

## Consequences
- Clean Python-only tree going forward.
- The route waypoints from the old producer are preserved by re-encoding them
  in `sim/route.py`.
- Grafana replaces the GUI as the visualization surface.
