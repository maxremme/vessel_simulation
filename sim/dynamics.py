"""Simplified 6-DOF seakeeping model.

Heave, pitch, and roll are modelled as damped second-order systems forced by the
local wave geometry: heave follows surface elevation, pitch follows the wave
slope along the hull, roll follows the slope across the hull. Surge/sway/yaw are
kinematic -- taken directly from the route (position + heading). This is a
deliberately reduced model (spec: Gerstner + coupled ODE, not full nonlinear
hydrodynamics) but captures the qualitative seakeeping response and is what the
sensor layer measures.

Integrated with classic RK4 at a fixed step.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from sim.route import Route
from sim.waves import WaveField


@dataclass(frozen=True)
class VesselState:
    t: float
    x: float
    y: float
    heading_deg: float
    heave: float
    heave_rate: float
    pitch: float
    pitch_rate: float
    roll: float
    roll_rate: float


@dataclass
class SeakeepingParams:
    wn_heave: float = 2.0 * math.pi / 5.0    # ~5 s natural period
    zeta_heave: float = 0.20
    wn_pitch: float = 2.0 * math.pi / 6.0    # ~6 s
    zeta_pitch: float = 0.25
    wn_roll: float = 2.0 * math.pi / 10.0    # ~10 s (rolls are slow)
    zeta_roll: float = 0.08                  # lightly damped -> resonant


class SeakeepingModel:
    def __init__(self, route: Route, wave_field: WaveField, params: SeakeepingParams) -> None:
        self.route = route
        self.wave_field = wave_field
        self.params = params

    def initial_state(self) -> VesselState:
        x, y = self.route.local_xy(0.0)
        return VesselState(
            t=0.0, x=x, y=y, heading_deg=self.route.heading_deg(0.0),
            heave=0.0, heave_rate=0.0, pitch=0.0, pitch_rate=0.0, roll=0.0, roll_rate=0.0,
        )

    def _forcing(self, t: float) -> tuple[float, float, float]:
        """Return (elevation, slope_along, slope_athwart) at the vessel at time t."""
        x, y = self.route.local_xy(t)
        eta = self.wave_field.elevation(x, y, t)
        sx, sy = self.wave_field.slope(x, y, t)
        hdg = math.radians(self.route.heading_deg(t))
        # Rotate world slope (East=x, North=y) into ship frame.
        # along = component in heading direction; athwart = perpendicular.
        along = sx * math.sin(hdg) + sy * math.cos(hdg)
        athwart = sx * math.cos(hdg) - sy * math.sin(hdg)
        return eta, along, athwart

    def derivatives(self, s: np.ndarray, t: float) -> np.ndarray:
        """s = [heave, heave_rate, pitch, pitch_rate, roll, roll_rate]."""
        p = self.params
        eta, along, athwart = self._forcing(t)
        heave, heave_rate, pitch, pitch_rate, roll, roll_rate = s
        heave_acc = -2 * p.zeta_heave * p.wn_heave * heave_rate - p.wn_heave ** 2 * (heave - eta)
        pitch_acc = -2 * p.zeta_pitch * p.wn_pitch * pitch_rate - p.wn_pitch ** 2 * (pitch - along)
        roll_acc = -2 * p.zeta_roll * p.wn_roll * roll_rate - p.wn_roll ** 2 * (roll - athwart)
        return np.array([heave_rate, heave_acc, pitch_rate, pitch_acc, roll_rate, roll_acc])

    def step(self, state: VesselState, dt: float) -> VesselState:
        s = np.array([
            state.heave, state.heave_rate, state.pitch,
            state.pitch_rate, state.roll, state.roll_rate,
        ])
        t = state.t
        k1 = self.derivatives(s, t)
        k2 = self.derivatives(s + 0.5 * dt * k1, t + 0.5 * dt)
        k3 = self.derivatives(s + 0.5 * dt * k2, t + 0.5 * dt)
        k4 = self.derivatives(s + dt * k3, t + dt)
        s_next = s + (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        t_next = t + dt
        x, y = self.route.local_xy(t_next)
        return VesselState(
            t=t_next, x=x, y=y, heading_deg=self.route.heading_deg(t_next),
            heave=float(s_next[0]), heave_rate=float(s_next[1]),
            pitch=float(s_next[2]), pitch_rate=float(s_next[3]),
            roll=float(s_next[4]), roll_rate=float(s_next[5]),
        )
