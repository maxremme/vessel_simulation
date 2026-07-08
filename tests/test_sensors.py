import numpy as np
import pytest

from sim.dynamics import VesselState
from sim.route import Route
from sim.seastate import SeaState
from sim.sensors import SensorConfig, SensorSuite


def _route():
    return Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)


def _state(t=0.0, heave_rate=0.0, pitch_rate=0.0, roll_rate=0.0):
    return VesselState(
        t=t, x=0.0, y=0.0, heading_deg=170.0,
        heave=0.0, heave_rate=heave_rate, pitch=0.0, pitch_rate=pitch_rate,
        roll=0.0, roll_rate=roll_rate,
    )


def test_imu_gravity_shows_on_z_at_rest():
    suite = SensorSuite(
        _route(), SensorConfig(accel_sigma=0.0, accel_bias=0.0), np.random.default_rng(0)
    )
    r = suite.imu(_state(), _state(), dt=0.02)
    assert r.az == pytest.approx(9.80665, abs=1e-6)  # ~1g upward reaction, no motion


def test_imu_gyro_tracks_angular_rates():
    suite = SensorSuite(
        _route(), SensorConfig(gyro_sigma=0.0, gyro_bias=0.0), np.random.default_rng(0)
    )
    r = suite.imu(_state(pitch_rate=0.1, roll_rate=-0.2), _state(), dt=0.02)
    assert r.gy == pytest.approx(0.1, abs=1e-9)
    assert r.gx == pytest.approx(-0.2, abs=1e-9)


def test_imu_noise_has_expected_std():
    suite = SensorSuite(
        _route(), SensorConfig(accel_sigma=0.05, accel_bias=0.0), np.random.default_rng(123)
    )
    zs = [suite.imu(_state(), _state(), dt=0.02).az for _ in range(5000)]
    assert np.mean(zs) == pytest.approx(9.80665, abs=0.01)
    assert np.std(zs) == pytest.approx(0.05, rel=0.1)


def test_gps_returns_route_position_with_small_noise():
    suite = SensorSuite(_route(), SensorConfig(gps_sigma_deg=0.0), np.random.default_rng(0))
    g = suite.gps(_state(t=0.0))
    assert g.lat == pytest.approx(54.56, abs=1e-6)
    assert g.lon == pytest.approx(11.93, abs=1e-6)
    assert g.sog == pytest.approx(5.0, abs=1e-9)


def test_wave_radar_estimates_hs():
    suite = SensorSuite(_route(), SensorConfig(hs_sigma=0.0), np.random.default_rng(0))
    sea = SeaState(hs=2.3, tp=6.0, mean_dir_deg=0.0, spread_deg=10.0)
    assert suite.wave_radar(_state(), sea).hs_est == pytest.approx(2.3, abs=1e-9)
