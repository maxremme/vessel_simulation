import pytest

from sim.environment import EnvironmentSourceError, OpenMeteoSource


class _FakeResponse:
    def __init__(self, payload, status_ok=True):
        self._payload = payload
        self._ok = status_ok

    def raise_for_status(self):
        if not self._ok:
            raise RuntimeError("HTTP 500")

    def json(self):
        return self._payload


def test_maps_fields_and_converts_direction(openmeteo_current):
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse({"current": openmeteo_current})

    src = OpenMeteoSource(get_fn=fake_get, default_spread_deg=25.0)
    sea = src.sea_state(54.4, 11.9, 0.0)

    assert sea.hs == pytest.approx(1.4)
    assert sea.tp == pytest.approx(5.2)
    # wave_direction 0.0 (from north) -> toward south -> math 270
    assert sea.mean_dir_deg == pytest.approx(270.0)
    assert sea.spread_deg == pytest.approx(25.0)


def test_sends_expected_query_params():
    captured = {}

    def fake_get(url, params=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        return _FakeResponse({"current": {"wave_height": 1.0, "wave_period": 4.0,
                                          "wave_direction": 0.0}})

    OpenMeteoSource(get_fn=fake_get).sea_state(54.4, 11.9, 0.0)
    assert captured["params"]["latitude"] == 54.4
    assert captured["params"]["longitude"] == 11.9
    assert "wave_height" in captured["params"]["current"]
    assert "wave_period" in captured["params"]["current"]


def test_http_error_raises_environment_source_error():
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse({}, status_ok=False)

    with pytest.raises(EnvironmentSourceError):
        OpenMeteoSource(get_fn=fake_get).sea_state(54.4, 11.9, 0.0)


def test_missing_field_raises_environment_source_error():
    def fake_get(url, params=None, timeout=None):
        return _FakeResponse({"current": {"wave_height": 1.4}})  # no period/direction

    with pytest.raises(EnvironmentSourceError):
        OpenMeteoSource(get_fn=fake_get).sea_state(54.4, 11.9, 0.0)


@pytest.mark.integration
def test_openmeteo_live_returns_plausible_sea_state():
    sea = OpenMeteoSource().sea_state(54.41, 11.97, 0.0)
    assert sea.hs >= 0.0
    assert sea.tp > 0.0
    assert 0.0 <= sea.mean_dir_deg < 360.0
