"""Kafka consumer: read telemetry back off the topic (verification / demo).

Consumer is dependency-injected for testing. In production it is built lazily
from confluent_kafka with an explicit group.id and earliest offset reset so a
fresh group replays the log from the start.
"""
from __future__ import annotations

import argparse
import json

DEFAULT_TOPIC = "vessel.telemetry"
DEFAULT_BOOTSTRAP = "localhost:9092"
DEFAULT_GROUP = "vessel-telemetry-reader"


def _make_consumer(bootstrap: str, group_id: str):
    from confluent_kafka import Consumer  # lazy: only for live use
    return Consumer({
        "bootstrap.servers": bootstrap,
        "group.id": group_id,
        "auto.offset.reset": "earliest",
    })


def consume(bootstrap: str = DEFAULT_BOOTSTRAP, topic: str = DEFAULT_TOPIC,
            group_id: str = DEFAULT_GROUP, max_messages: int | None = None,
            consumer=None) -> list[dict]:
    """Bounded verification read: collect records into a list, then return.

    Polls and collects records until it has `max_messages` (if set) OR the
    stream goes idle (a poll returns no message). Returns the collected
    records. For indefinite streaming, use the CLI (`python -m sim.consumer`),
    which streams via `_stream()` instead of accumulating an unbounded list.
    """
    if consumer is None:
        consumer = _make_consumer(bootstrap, group_id)
    consumer.subscribe([topic])
    records: list[dict] = []
    try:
        while max_messages is None or len(records) < max_messages:
            msg = consumer.poll(1.0)
            if msg is None:
                if max_messages is not None:
                    continue
                break
            if msg.error() is not None:
                raise RuntimeError(str(msg.error()))
            records.append(json.loads(msg.value().decode()))
    finally:
        consumer.close()
    return records


def main() -> None:
    """CLI entry point: stream and print telemetry records indefinitely."""
    ap = argparse.ArgumentParser(description="Consume vessel telemetry from Kafka")
    ap.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    ap.add_argument("--topic", default=DEFAULT_TOPIC)
    ap.add_argument("--group", default=DEFAULT_GROUP)
    args = ap.parse_args()
    print(f"Consuming from '{args.topic}' at {args.bootstrap} (Ctrl-C to stop)...")
    for rec in _stream(args.bootstrap, args.topic, args.group):
        print(f"{rec['event_time_ms']}  {rec['vessel_id']}  "
              f"heave={rec['heave_m']:.2f}m roll={rec['roll_deg']:.1f} deg")


def _stream(bootstrap: str, topic: str, group_id: str):
    """Yield decoded records indefinitely (until interrupted); never returns a list."""
    consumer = _make_consumer(bootstrap, group_id)
    consumer.subscribe([topic])
    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error() is not None:
                raise RuntimeError(str(msg.error()))
            yield json.loads(msg.value().decode())
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
