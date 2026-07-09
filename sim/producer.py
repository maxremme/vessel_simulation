"""Kafka producer: drive the simulation and stream telemetry records.

The Kafka Producer is dependency-injected so unit tests run offline against a
fake; in production it is lazily constructed from confluent_kafka. Records are
keyed by vessel_id (so a vessel's records land on one partition, preserving
per-vessel order) and carry event-time as the Kafka message timestamp.
"""
from __future__ import annotations

import argparse
import signal
import time
from collections.abc import Callable

import numpy as np

from sim.dynamics import SeakeepingModel, SeakeepingParams
from sim.environment import make_environment_source
from sim.route import WAYPOINTS_GEDSER_ROSTOCK, Route
from sim.seastate import SeaState
from sim.sensors import SensorConfig, SensorSuite
from sim.telemetry import TelemetryRecord, build_record
from sim.waves import WaveField, components_from_sea_state

DEFAULT_TOPIC = "vessel.telemetry"
DEFAULT_BOOTSTRAP = "localhost:9092"


class TelemetryProducer:
    def __init__(self, producer=None, topic: str = DEFAULT_TOPIC,
                 bootstrap: str = DEFAULT_BOOTSTRAP) -> None:
        if producer is None:
            from confluent_kafka import Producer  # lazy: only for live use
            producer = Producer({"bootstrap.servers": bootstrap})
        self._producer = producer
        self._topic = topic

    def publish(self, record: TelemetryRecord) -> None:
        self._producer.produce(
            self._topic,
            key=record.vessel_id.encode(),
            value=record.to_json().encode(),
            timestamp=record.event_time_ms,
        )
        self._producer.poll(0)  # serve delivery callbacks

    def flush(self, timeout: float = 10.0) -> None:
        self._producer.flush(timeout)


def run(duration: float, dt: float, seed: int, source: str, speed: float,
        vessel_id: str, producer=None, topic: str = DEFAULT_TOPIC,
        bootstrap: str = DEFAULT_BOOTSTRAP,
        should_stop: Callable[[], bool] | None = None) -> int:
    rng = np.random.default_rng(seed)
    lat0, lon0 = WAYPOINTS_GEDSER_ROSTOCK[0]
    if source == "constant":
        env = make_environment_source(
            "constant",
            sea_state=SeaState(hs=2.0, tp=6.0, mean_dir_deg=200.0, spread_deg=20.0))
    else:
        env = make_environment_source(source)
    sea = env.sea_state(lat0, lon0, 0.0)
    field = WaveField(components_from_sea_state(sea, n=64, rng=rng))
    route = Route(waypoints=WAYPOINTS_GEDSER_ROSTOCK, speed_mps=8.0)
    model = SeakeepingModel(route, field, SeakeepingParams())
    sensors = SensorSuite(route, SensorConfig(), rng)

    tp = TelemetryProducer(producer=producer, topic=topic, bootstrap=bootstrap)
    base_epoch_ms = int(time.time() * 1000)
    n = int(duration / dt)
    state = model.initial_state()
    prev = state
    published = 0
    # flush() in `finally` is the safety net: it runs whether the loop finishes
    # normally, is stopped by a signal via should_stop, or raises — so no
    # produced-but-undelivered record is stranded on shutdown.
    try:
        for _ in range(n):
            if should_stop is not None and should_stop():
                break
            prev, state = state, model.step(state, dt)
            imu = sensors.imu(state, prev, dt)
            gps = sensors.gps(state)
            tp.publish(build_record(vessel_id, base_epoch_ms, state, imu, gps))
            published += 1
            if speed > 0:
                time.sleep(dt / speed)
    finally:
        tp.flush()
    return published


def main() -> None:
    ap = argparse.ArgumentParser(description="Stream vessel telemetry to Kafka")
    ap.add_argument("--duration", type=float, default=300.0)
    ap.add_argument("--dt", type=float, default=0.02)   # 50 Hz
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--source", choices=["constant", "openmeteo", "cmems"],
                    default="constant")
    ap.add_argument("--speed", type=float, default=1.0,
                    help="wall-clock pacing multiplier; <=0 = as fast as possible")
    ap.add_argument("--vessel-id", default="gedser-rostock-ferry")
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    ap.add_argument("--topic", default=DEFAULT_TOPIC)
    args = ap.parse_args()

    # Graceful shutdown: a tiny signal handler flips a flag for BOTH Ctrl-C
    # (SIGINT) and `docker stop`/`kill` (SIGTERM). The run loop checks the flag
    # and exits cleanly, then flushes — no traceback, no lost records.
    stopping = {"flag": False}

    def _request_stop(signum, _frame):
        stopping["flag"] = True

    signal.signal(signal.SIGINT, _request_stop)
    signal.signal(signal.SIGTERM, _request_stop)

    print(f"Producing to topic '{args.topic}' at {args.bootstrap} "
          f"(source={args.source}, speed={args.speed}) — Ctrl-C to stop")
    n = run(args.duration, args.dt, args.seed, args.source, args.speed,
            args.vessel_id, topic=args.topic, bootstrap=args.bootstrap,
            should_stop=lambda: stopping["flag"])
    print(f"Published {n} telemetry records.")


if __name__ == "__main__":
    main()
