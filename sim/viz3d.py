"""Live 3D visualization of vessel motion, driven by the Kafka telemetry stream.

A consumer reads vessel.telemetry and, per record, moves a procedural boat mesh:
heave -> vertical position; roll -> rotation about the fore-aft (X) axis;
pitch -> rotation about the beam (Y) axis. Rendering needs a display and a live
broker/producer, so `run()` is verified manually (`make viz3d`); the pure
`motion_transform` mapping is unit-tested and CI-safe. The heavy PyVista import
is deferred into the functions that render so importing this module (and running
the unit tests) needs neither VTK-at-import nor a display.
"""
from __future__ import annotations


def motion_transform(heave_m: float, pitch_deg: float, roll_deg: float
                     ) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Map vessel motion to a VTK actor (position, orientation_deg).

    position = (0, 0, heave); orientation = (roll about X [fore-aft],
    pitch about Y [beam], 0 yaw about Z).
    """
    position = (0.0, 0.0, float(heave_m))
    orientation = (float(roll_deg), float(pitch_deg), 0.0)
    return position, orientation


def build_vessel():
    """A simple procedural hull + cabin (no external model file)."""
    import pyvista as pv
    hull = pv.Box(bounds=(-10.0, 10.0, -3.0, 3.0, -1.0, 1.0))       # long in X
    cabin = pv.Box(bounds=(-3.0, 3.0, -2.0, 2.0, 1.0, 3.0))
    return hull.merge(cabin)


def build_water(size: float = 200.0):
    """A flat translucent water plane at z=0."""
    import pyvista as pv
    return pv.Plane(center=(0.0, 0.0, 0.0), direction=(0.0, 0.0, 1.0),
                    i_size=size, j_size=size)


def run(bootstrap: str = "localhost:9092", topic: str = "vessel.telemetry",
        group: str = "vessel-viz3d", source_stream=None) -> None:
    import pyvista as pv
    if source_stream is None:
        from sim.consumer import _stream
        source_stream = _stream(bootstrap, topic, group)

    plotter = pv.Plotter()
    plotter.add_mesh(build_water(), color="steelblue", opacity=0.4)
    vessel_actor = plotter.add_mesh(build_vessel(), color="tomato")
    plotter.camera_position = "iso"
    plotter.add_axes()
    plotter.show(interactive_update=True, auto_close=False)

    for rec in source_stream:
        pos, orient = motion_transform(rec["heave_m"], rec["pitch_deg"], rec["roll_deg"])
        vessel_actor.SetPosition(*pos)
        vessel_actor.SetOrientation(*orient)
        plotter.update()


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Live 3D view of vessel telemetry")
    ap.add_argument("--bootstrap", default="localhost:9092")
    ap.add_argument("--topic", default="vessel.telemetry")
    ap.add_argument("--group", default="vessel-viz3d")
    args = ap.parse_args()
    run(bootstrap=args.bootstrap, topic=args.topic, group=args.group)


if __name__ == "__main__":
    main()
