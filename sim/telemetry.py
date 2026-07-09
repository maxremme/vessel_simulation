"""Telemetry record: the unit of data that flows through Kafka.

A flat, JSON-friendly snapshot of the vessel at one instant, assembled from the
true state plus sensor readings. `event_time_ms` is the record's event time
(when the reading happened) — carried in the payload so Phase 4's stream
processing can window by event-time regardless of when messages arrive.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass

from sim.dynamics import VesselState
from sim.sensors import GpsReading, ImuReading


@dataclass(frozen=True)
class TelemetryRecord:
    vessel_id: str
    event_time_ms: int
    sim_time_s: float
    lat: float
    lon: float
    heading_deg: float
    heave_m: float
    pitch_deg: float
    roll_deg: float
    accel_z: float
    roll_rate_dps: float
    pitch_rate_dps: float

    def to_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True)


def build_record(vessel_id: str, base_epoch_ms: int, state: VesselState,
                 imu: ImuReading, gps: GpsReading) -> TelemetryRecord:
    return TelemetryRecord(
        vessel_id=vessel_id,
        event_time_ms=base_epoch_ms + int(state.t * 1000),
        sim_time_s=state.t,
        lat=gps.lat,
        lon=gps.lon,
        heading_deg=state.heading_deg,
        heave_m=state.heave,
        pitch_deg=math.degrees(state.pitch),
        roll_deg=math.degrees(state.roll),
        accel_z=imu.az,
        roll_rate_dps=math.degrees(state.roll_rate),
        pitch_rate_dps=math.degrees(state.pitch_rate),
    )
