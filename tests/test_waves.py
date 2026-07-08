import math

import numpy as np
import pytest

from sim.seastate import GRAVITY, SeaState
from sim.waves import (
    WaveComponent,
    WaveField,
    components_from_sea_state,
    pierson_moskowitz,
)


def test_single_component_elevation_is_cosine():
    # One unit wave travelling +x: eta = amp*cos(kx*x - omega*t + phase)
    c = WaveComponent(amp=1.0, omega=1.0, kx=0.5, ky=0.0, phase=0.0)
    field = WaveField([c])
    assert field.elevation(0.0, 0.0, 0.0) == pytest.approx(1.0)          # cos(0)
    assert field.elevation(math.pi / 0.5, 0.0, 0.0) == pytest.approx(-1.0)  # cos(pi)
    assert field.elevation(0.0, 0.0, math.pi) == pytest.approx(-1.0)     # cos(-omega*t) = cos(pi)


def test_slope_matches_finite_difference():
    rng = np.random.default_rng(42)
    comps = components_from_sea_state(SeaState(2.0, 6.0, 30.0, 20.0), n=8, rng=rng)
    field = WaveField(comps)
    x, y, t = 12.0, -7.0, 3.0
    h = 1e-4
    dfx = (field.elevation(x + h, y, t) - field.elevation(x - h, y, t)) / (2 * h)
    dfy = (field.elevation(x, y + h, t) - field.elevation(x, y - h, t)) / (2 * h)
    sx, sy = field.slope(x, y, t)
    assert sx == pytest.approx(dfx, abs=1e-6)
    assert sy == pytest.approx(dfy, abs=1e-6)


def test_components_are_deterministic_given_seed():
    s = SeaState(2.5, 7.0, 90.0, 25.0)
    a = components_from_sea_state(s, n=16, rng=np.random.default_rng(7))
    b = components_from_sea_state(s, n=16, rng=np.random.default_rng(7))
    assert [c.amp for c in a] == [c.amp for c in b]
    assert [c.phase for c in a] == [c.phase for c in b]


def test_deep_water_dispersion_holds():
    comps = components_from_sea_state(
        SeaState(2.0, 6.0, 0.0, 10.0), n=12, rng=np.random.default_rng(1)
    )
    for c in comps:
        k = math.hypot(c.kx, c.ky)
        assert c.omega ** 2 == pytest.approx(GRAVITY * k, rel=1e-9)


def test_significant_height_is_approximately_recovered():
    # Hs ~ 4 * std(eta). Sample eta over space/time, check within tolerance.
    s = SeaState(hs=2.0, tp=6.0, mean_dir_deg=0.0, spread_deg=10.0)
    field = WaveField(components_from_sea_state(s, n=64, rng=np.random.default_rng(3)))
    rng = np.random.default_rng(99)
    samples = [
        field.elevation(rng.uniform(0, 500), rng.uniform(0, 500), rng.uniform(0, 300))
        for _ in range(4000)
    ]
    hs_est = 4.0 * float(np.std(samples))
    assert hs_est == pytest.approx(2.0, rel=0.15)


def test_pierson_moskowitz_peaks_near_omega_p():
    op = 2 * math.pi / 6.0
    s_peak = pierson_moskowitz(op, op, hs=2.0)
    s_low = pierson_moskowitz(op * 0.5, op, hs=2.0)
    s_high = pierson_moskowitz(op * 2.0, op, hs=2.0)
    assert s_peak > s_low
    assert s_peak > s_high


def test_pm_zeroth_moment_recovers_hs_analytically():
    # Deterministic guard on the spectral normalization: m0 = integral of S(w) dw
    # should equal (Hs/4)^2 exactly, so 4*sqrt(m0) == Hs. No sampling noise here,
    # so this catches an ~11% normalization bias that the Monte-Carlo test cannot.
    hs, tp = 2.5, 7.0
    omega_p = 2.0 * math.pi / tp
    ws = np.linspace(1e-3, 8.0 * omega_p, 200_000)
    s_vals = np.array([pierson_moskowitz(float(w), omega_p, hs) for w in ws])
    m0 = float(np.trapezoid(s_vals, ws))
    assert 4.0 * math.sqrt(m0) == pytest.approx(hs, rel=0.01)
