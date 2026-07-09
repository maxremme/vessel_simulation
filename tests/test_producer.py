import json

import pytest

from sim.producer import TelemetryProducer, run
from sim.telemetry import TelemetryRecord


class FakeKafkaProducer:
    """Captures produce() calls; mimics the confluent_kafka.Producer surface used."""
    def __init__(self):
        self.produced = []
        self.flushed = False

    def produce(self, topic, key=None, value=None, timestamp=None, **kwargs):
        self.produced.append({"topic": topic, "key": key, "value": value, "timestamp": timestamp})

    def poll(self, timeout):
        return 0

    def flush(self, timeout=None):
        self.flushed = True
        return 0


def _record(vid="ferry-1", t_ms=1000):
    return TelemetryRecord(
        vessel_id=vid, event_time_ms=t_ms, sim_time_s=1.0, lat=54.4, lon=11.9,
        heading_deg=170.0, heave_m=0.5, pitch_deg=1.0, roll_deg=-2.0,
        accel_z=9.8, roll_rate_dps=0.1, pitch_rate_dps=0.2,
    )


def test_publish_produces_keyed_serialized_record():
    fake = FakeKafkaProducer()
    tp = TelemetryProducer(producer=fake, topic="vessel.telemetry")
    tp.publish(_record())
    assert len(fake.produced) == 1
    msg = fake.produced[0]
    assert msg["topic"] == "vessel.telemetry"
    assert msg["key"] == b"ferry-1"                 # keyed by vessel_id
    assert msg["timestamp"] == 1000                 # event-time carried to Kafka
    assert json.loads(msg["value"].decode())["vessel_id"] == "ferry-1"


def test_run_publishes_one_record_per_step_offline():
    fake = FakeKafkaProducer()
    # speed<=0 => no sleeping (as fast as possible); constant source => offline
    n = run(duration=1.0, dt=0.1, seed=1, source="constant", speed=0.0,
            vessel_id="ferry-1", producer=fake)
    assert n == 10                                   # 1.0s / 0.1 = 10 steps
    assert len(fake.produced) == 10
    assert all(m["key"] == b"ferry-1" for m in fake.produced)
    # event-time is monotonic non-decreasing
    ts = [m["timestamp"] for m in fake.produced]
    assert ts == sorted(ts)


def test_run_stops_early_and_flushes_when_should_stop_trips():
    fake = FakeKafkaProducer()
    calls = {"i": 0}

    def should_stop():
        calls["i"] += 1
        return calls["i"] > 3  # allow 3 iterations, then request stop

    n = run(duration=10.0, dt=0.1, seed=1, source="constant", speed=0.0,
            vessel_id="ferry-1", producer=fake, should_stop=should_stop)
    assert n == 3                    # stopped well before the 100 steps of duration/dt
    assert len(fake.produced) == 3
    assert fake.flushed is True      # flush() ran on graceful shutdown


@pytest.mark.integration
def test_producer_live_roundtrip():
    # requires `make kafka-up`
    n = run(duration=0.5, dt=0.1, seed=1, source="constant", speed=0.0,
            vessel_id="itest")
    assert n == 5
