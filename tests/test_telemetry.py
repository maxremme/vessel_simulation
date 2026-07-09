import json
import math

from sim.dynamics import VesselState
from sim.sensors import GpsReading, ImuReading
from sim.telemetry import build_record


def _state(t=2.0):
    return VesselState(
        t=t, x=0.0, y=0.0, heading_deg=170.0,
        heave=1.5, heave_rate=0.0,
        pitch=math.radians(3.0), pitch_rate=math.radians(1.0),
        roll=math.radians(-5.0), roll_rate=math.radians(-2.0),
    )


def _imu():
    return ImuReading(t=2.0, ax=0.1, ay=0.2, az=9.9, gx=0.0, gy=0.0, gz=0.0)


def _gps():
    return GpsReading(t=2.0, lat=54.4, lon=11.9, sog=8.0)


def test_build_record_maps_and_converts():
    rec = build_record("ferry-1", base_epoch_ms=1_000_000, state=_state(t=2.0),
                        imu=_imu(), gps=_gps())
    assert rec.vessel_id == "ferry-1"
    assert rec.event_time_ms == 1_000_000 + 2000     # base + t*1000
    assert rec.sim_time_s == 2.0
    assert rec.lat == 54.4 and rec.lon == 11.9
    assert rec.heave_m == 1.5
    assert rec.pitch_deg == pytest_approx(3.0)
    assert rec.roll_deg == pytest_approx(-5.0)
    assert rec.roll_rate_dps == pytest_approx(-2.0)
    assert rec.accel_z == 9.9


def test_to_json_roundtrips_and_is_sorted():
    rec = build_record("ferry-1", 0, _state(t=1.0), _imu(), _gps())
    payload = rec.to_json()
    data = json.loads(payload)
    assert data["vessel_id"] == "ferry-1"
    assert set(data) == {
        "vessel_id", "event_time_ms", "sim_time_s", "lat", "lon", "heading_deg",
        "heave_m", "pitch_deg", "roll_deg", "accel_z", "roll_rate_dps", "pitch_rate_dps",
    }
    # sorted keys -> deterministic serialization
    assert payload == json.dumps(data, sort_keys=True)


def pytest_approx(v):
    import pytest
    return pytest.approx(v, abs=1e-9)
