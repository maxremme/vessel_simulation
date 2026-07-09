import numpy as np
import pytest
import xarray as xr

from sim.environment import CMEMSSource, EnvironmentSourceError


def test_maps_cmems_variables_and_converts_direction(make_cmems_dataset):
    ds = make_cmems_dataset(hs=2.1, tp=7.3, vmdr=90.0)  # from east

    def fake_open_dataset(**kwargs):
        return ds

    src = CMEMSSource(open_dataset_fn=fake_open_dataset, default_spread_deg=20.0)
    sea = src.sea_state(54.4, 12.0, 0.0)

    assert sea.hs == pytest.approx(2.1)
    assert sea.tp == pytest.approx(7.3)
    # VMDR 90 (from east) -> toward west -> math 180
    assert sea.mean_dir_deg == pytest.approx(180.0)
    assert sea.spread_deg == pytest.approx(20.0)


def test_selects_nearest_grid_point():
    # Distinct VHM0 per latitude row so "nearest" selection is actually
    # distinguishable from picking any other grid cell.
    lats = np.array([54.2, 54.4, 54.6])
    lons = np.array([11.9, 12.0, 12.1])
    times = np.array(["2026-07-08T00:00:00"], dtype="datetime64[ns]")
    shape = (len(times), len(lats), len(lons))
    hs_by_lat = np.array([1.0, 2.0, 3.0]).reshape(1, 3, 1) * np.ones(shape)
    ds = xr.Dataset(
        {
            "VHM0": (("time", "latitude", "longitude"), hs_by_lat),
            "VTPK": (("time", "latitude", "longitude"), np.full(shape, 5.0)),
            "VMDR": (("time", "latitude", "longitude"), np.full(shape, 0.0)),
        },
        coords={"time": times, "latitude": lats, "longitude": lons},
    )
    captured = {}

    def fake_open_dataset(**kwargs):
        captured.update(kwargs)
        return ds

    # request a point slightly off-grid but closest to latitude=54.4 (hs=2.0)
    src = CMEMSSource(open_dataset_fn=fake_open_dataset)
    sea = src.sea_state(54.37, 12.02, 0.0)
    assert sea.hs == pytest.approx(2.0)
    assert captured["dataset_id"]  # the adapter passed a dataset id through


def test_open_failure_raises_environment_source_error():
    def fake_open_dataset(**kwargs):
        raise RuntimeError("catalog unavailable")

    with pytest.raises(EnvironmentSourceError):
        CMEMSSource(open_dataset_fn=fake_open_dataset).sea_state(54.4, 12.0, 0.0)


@pytest.mark.integration
def test_cmems_live_returns_plausible_sea_state():
    # Requires `copernicusmarine login` to have been run (credentials on disk).
    sea = CMEMSSource().sea_state(54.41, 11.97, 0.0)
    assert sea.hs >= 0.0
    assert sea.tp > 0.0
    assert 0.0 <= sea.mean_dir_deg < 360.0
