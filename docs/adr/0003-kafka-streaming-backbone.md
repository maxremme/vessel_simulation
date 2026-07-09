# ADR 0003: Kafka streaming backbone (KRaft, single topic, JSON, event-time)

## Status
Accepted — 2026-07-09

## Context
The simulation produced a one-shot result. To build a streaming analytics
pipeline, telemetry must flow continuously through a durable log that multiple
independent consumers can read and replay.

## Decision
- Use **Apache Kafka in KRaft mode** (no ZooKeeper), a single broker via Docker
  Compose for local development.
- One topic `vessel.telemetry`; records **keyed by `vessel_id`** so a vessel's
  records keep per-key order on one partition and the design scales to many
  vessels later.
- **JSON** record values (human-readable, zero schema tooling); Avro + Schema
  Registry noted as a future upgrade.
- Carry **event-time** as the Kafka message timestamp and in the payload, so
  downstream stream processing can window by event-time.
- The producer is **real-time paced** (wall-clock, `--speed` multiplier) to make
  the stream and later dashboards behave like live telemetry.

## Consequences
- Local, reproducible streaming with one `docker compose up`.
- Single broker / replication-factor 1 is not fault-tolerant — fine for a dev
  demo, not production.
- Clients depend on `confluent-kafka` (librdkafka). Unit tests inject fakes and
  need no broker; live behavior is covered by integration tests.
