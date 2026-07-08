"""Shared pytest fixtures for environment-source tests.

These let unit tests run fully offline: `openmeteo_current` is a canned HTTP
payload, and `make_cmems_dataset` builds a synthetic xarray Dataset in memory so
CMEMS parsing can be tested without the network or credentials.
"""
import numpy as np
import pytest
import xarray as xr


@pytest.fixture
def openmeteo_current():
    """A representative open-meteo marine `current` block."""
    return {
        "wave_height": 1.4,
        "wave_period": 5.2,
        "wave_direction": 0.0,  # coming FROM north (compass)
        "wind_wave_height": 0.9,
        "wind_wave_period": 4.1,
        "swell_wave_height": 1.1,
        "swell_wave_period": 7.0,
        "ocean_current_velocity": 0.3,
        "ocean_current_direction": 210.0,
    }


@pytest.fixture
def make_cmems_dataset():
    """Factory: build a synthetic CMEMS-style wave Dataset around the ferry route.

    Returns a function (hs, tp, vmdr) -> xarray.Dataset with a small lat/lon grid
    and a single time step, mirroring the variables a real CMEMS wave product
    exposes: VHM0 (Hs), VTPK (peak period), VMDR (mean direction, compass 'from').
    """
    def _build(hs=1.8, tp=6.5, vmdr=0.0):
        lats = np.array([54.2, 54.4, 54.6])
        lons = np.array([11.9, 12.0, 12.1])
        times = np.array(["2026-07-08T00:00:00"], dtype="datetime64[ns]")
        shape = (len(times), len(lats), len(lons))
        coords = {"time": times, "latitude": lats, "longitude": lons}
        dims = ("time", "latitude", "longitude")
        return xr.Dataset(
            {
                "VHM0": (dims, np.full(shape, hs)),
                "VTPK": (dims, np.full(shape, tp)),
                "VMDR": (dims, np.full(shape, vmdr)),
            },
            coords=coords,
        )
    return _build
