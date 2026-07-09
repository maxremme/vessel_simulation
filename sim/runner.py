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
from sim.environment import make_environment_source
from sim.route import WAYPOINTS_GEDSER_ROSTOCK, Route
from sim.seastate import SeaState
from sim.sensors import SensorConfig, SensorSuite
from sim.waves import WaveField, components_from_sea_state


def run(duration: float, dt: float, seed: int, source: str = "constant") -> dict:
    rng = np.random.default_rng(seed)
    lat0, lon0 = WAYPOINTS_GEDSER_ROSTOCK[0]
    if source == "constant":
        env = make_environment_source(
            "constant",
            sea_state=SeaState(hs=2.0, tp=6.0, mean_dir_deg=200.0, spread_deg=20.0),
        )
    else:
        env = make_environment_source(source)
    sea = env.sea_state(lat0, lon0, 0.0)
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
    axs[0].plot(ts, heave)
    axs[0].set_ylabel("heave [m]")
    axs[1].plot(ts, pitch)
    axs[1].set_ylabel("pitch [deg]")
    axs[2].plot(ts, roll)
    axs[2].set_ylabel("roll [deg]")
    axs[2].set_xlabel("t [s]")
    fig.suptitle(f"Vessel motion — Gedser→Rostock (Hs={sea.hs:.1f} m, Tp={sea.tp:.0f} s)")
    fig.savefig("out/motion.png", dpi=120)
    plt.close(fig)

    gx, gy = np.meshgrid(np.linspace(0, 300, 120), np.linspace(0, 300, 120))
    surf = np.vectorize(lambda x, y: field.elevation(x, y, 0.0))(gx, gy)
    fig2, ax2 = plt.subplots(figsize=(7, 6))
    im = ax2.pcolormesh(gx, gy, surf, shading="auto")
    ax2.set_title("Sea surface elevation snapshot [m]")
    ax2.set_xlabel("East [m]")
    ax2.set_ylabel("North [m]")
    fig2.colorbar(im, ax=ax2)
    fig2.savefig("out/sea_surface.png", dpi=120)
    plt.close(fig2)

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
    ap.add_argument("--source", choices=["constant", "openmeteo", "cmems"],
                    default="constant", help="environment data source")
    args = ap.parse_args()
    summary = run(args.duration, args.dt, args.seed, source=args.source)
    print("Simulation complete:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print("Plots written to out/motion.png and out/sea_surface.png")


if __name__ == "__main__":
    main()
