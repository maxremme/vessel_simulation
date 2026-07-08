import math
import numpy as np
import pytest
from sim.route import Route
from sim.waves import WaveField, WaveComponent
from sim.dynamics import SeakeepingModel, SeakeepingParams, VesselState


def _still_model():
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    calm = WaveField([])  # no components -> flat sea
    return SeakeepingModel(route, calm, SeakeepingParams())


def test_calm_sea_stays_at_rest():
    model = _still_model()
    state = model.initial_state()
    for _ in range(500):
        state = model.step(state, dt=0.02)
    assert state.heave == pytest.approx(0.0, abs=1e-9)
    assert state.pitch == pytest.approx(0.0, abs=1e-9)
    assert state.roll == pytest.approx(0.0, abs=1e-9)


def test_motion_stays_bounded_in_rough_sea():
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    # Strong single wave component
    field = WaveField([WaveComponent(amp=2.0, omega=1.0, kx=0.1, ky=0.05, phase=0.0)])
    model = SeakeepingModel(route, field, SeakeepingParams())
    state = model.initial_state()
    max_heave = 0.0
    for _ in range(5000):
        state = model.step(state, dt=0.02)
        max_heave = max(max_heave, abs(state.heave))
    assert math.isfinite(max_heave)
    assert max_heave < 20.0  # bounded -> integrator stable, no blow-up


def test_step_advances_time_and_position():
    model = _still_model()
    s0 = model.initial_state()
    s1 = model.step(s0, dt=0.5)
    assert s1.t == pytest.approx(0.5)
    assert (s1.x, s1.y) != (s0.x, s0.y)  # moved along route


def test_static_slope_produces_offset_pitch():
    # A frozen (omega=0) wave with a pi/2 phase presents a CONSTANT non-zero slope
    # at the vessel's near-origin position: eta = cos(kx*x + pi/2), so
    # d(eta)/dx = -kx*sin(kx*x + pi/2) = -kx*cos(kx*x) ~ -kx at x~0. Pitch should
    # settle toward the (heading-projected) static slope -> a non-zero offset.
    route = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=0.0001)
    field = WaveField([WaveComponent(amp=1.0, omega=0.0, kx=0.02, ky=0.0, phase=math.pi / 2)])
    model = SeakeepingModel(route, field, SeakeepingParams())
    state = model.initial_state()
    for _ in range(20000):
        state = model.step(state, dt=0.02)
    assert math.isfinite(state.pitch)
    assert abs(state.pitch) > 1e-4
