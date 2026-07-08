"""Sensor emulation: turn the true vessel state into noisy, biased sensor readings.

Real autonomy stacks never see ground truth -- they see imperfect sensors. This
layer produces IMU (accelerometer + gyro), GPS, and a wave-radar Hs estimate,
each with configurable Gaussian noise and constant bias, from a seeded RNG so
runs are reproducible. Downstream stream processing (Phase 4+) then has to
recover useful signal from this noise -- which is the point.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from sim.dynamics import VesselState
from sim.route import Route
from sim.seastate import GRAVITY, SeaState


@dataclass
class ImuReading:
    t: float
    ax: float
    ay: float
    az: float
    gx: float
    gy: float
    gz: float


@dataclass
class GpsReading:
    t: float
    lat: float
    lon: float
    sog: float


@dataclass
class WaveRadarReading:
    t: float
    hs_est: float


@dataclass
class SensorConfig:
    accel_sigma: float = 0.05
    gyro_sigma: float = 0.005
    gps_sigma_deg: float = 1.0e-5
    hs_sigma: float = 0.1
    accel_bias: float = 0.02
    gyro_bias: float = 0.001


class SensorSuite:
    def __init__(self, route: Route, config: SensorConfig, rng: np.random.Generator) -> None:
        self.route = route
        self.config = config
        self.rng = rng

    def imu(self, state: VesselState, prev_state: VesselState, dt: float) -> ImuReading:
        c = self.config
        # Vertical acceleration from change in heave rate + gravity reaction.
        heave_acc = (state.heave_rate - prev_state.heave_rate) / dt if dt > 0 else 0.0
        # Body-frame specific force: gravity projected by tilt, plus heave accel on z.
        az = GRAVITY * math.cos(state.pitch) * math.cos(state.roll) + heave_acc
        ax = -GRAVITY * math.sin(state.pitch)
        ay = GRAVITY * math.sin(state.roll)
        gy = state.pitch_rate
        gx = state.roll_rate
        gz = 0.0
        return ImuReading(
            t=state.t,
            ax=ax + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            ay=ay + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            az=az + c.accel_bias + self.rng.normal(0.0, c.accel_sigma),
            gx=gx + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
            gy=gy + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
            gz=gz + c.gyro_bias + self.rng.normal(0.0, c.gyro_sigma),
        )

    def gps(self, state: VesselState) -> GpsReading:
        c = self.config
        lat, lon = self.route.position(state.t)
        return GpsReading(
            t=state.t,
            lat=lat + self.rng.normal(0.0, c.gps_sigma_deg),
            lon=lon + self.rng.normal(0.0, c.gps_sigma_deg),
            sog=self.route.speed_mps,
        )

    def wave_radar(self, state: VesselState, sea: SeaState) -> WaveRadarReading:
        c = self.config
        return WaveRadarReading(t=state.t, hs_est=sea.hs + self.rng.normal(0.0, c.hs_sigma))
