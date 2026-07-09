"""Environment-source adapters: turn real marine data into a SeaState.

The physics never changes when the data source changes — every source satisfies
the EnvironmentSource protocol from sim.seastate. External I/O is injected
(get_fn for open-meteo; open_dataset_fn for CMEMS) so unit tests run offline;
live calls are exercised only by @pytest.mark.integration tests.
"""
from __future__ import annotations

import requests

from sim.seastate import ConstantEnvironmentSource, EnvironmentSource, SeaState

OPEN_METEO_URL = "https://marine-api.open-meteo.com/v1/marine"
_OPEN_METEO_CURRENT_FIELDS = (
    "wave_height,wave_period,wave_direction,"
    "wind_wave_height,wind_wave_period,"
    "swell_wave_height,swell_wave_period,"
    "ocean_current_velocity,ocean_current_direction"
)


class EnvironmentSourceError(RuntimeError):
    """Raised when a source cannot produce a SeaState (network, parsing, etc.)."""


def wave_dir_to_math_toward(compass_from_deg: float) -> float:
    """Meteorological 'from'/compass -> physics 'toward'/math, wrapped to [0, 360).

    1) 'from' -> 'toward': add 180 degrees.
    2) compass (0=N, CW) -> math (0=E, CCW): math = 90 - compass.
    """
    toward_compass = (compass_from_deg + 180.0) % 360.0
    return (90.0 - toward_compass) % 360.0


class OpenMeteoSource:
    """EnvironmentSource backed by the open-meteo marine API (free, no auth)."""

    def __init__(self, get_fn=requests.get, timeout: float = 10.0,
                 default_spread_deg: float = 25.0) -> None:
        self._get = get_fn
        self._timeout = timeout
        self._default_spread_deg = default_spread_deg

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState:
        # open-meteo's "current" block is "now"; t_epoch is unused here.
        try:
            resp = self._get(
                OPEN_METEO_URL,
                params={"latitude": lat, "longitude": lon,
                        "current": _OPEN_METEO_CURRENT_FIELDS},
                timeout=self._timeout,
            )
            resp.raise_for_status()
            current = resp.json()["current"]
        except Exception as exc:  # noqa: BLE001 - re-wrapped into a domain error
            raise EnvironmentSourceError(f"open-meteo fetch failed: {exc}") from exc

        try:
            hs = float(current["wave_height"])
            tp = float(current["wave_period"])
            wave_dir = float(current["wave_direction"])
        except (KeyError, TypeError, ValueError) as exc:
            raise EnvironmentSourceError(
                f"open-meteo response missing/invalid fields: {exc}"
            ) from exc

        return SeaState(
            hs=hs,
            tp=tp,
            mean_dir_deg=wave_dir_to_math_toward(wave_dir),
            spread_deg=self._default_spread_deg,
        )


DEFAULT_CMEMS_WAVE_DATASET = "cmems_mod_glo_wav_anfc_0.083deg_PT3H-i"
_CMEMS_WAVE_VARS = ["VHM0", "VTPK", "VMDR"]


class CMEMSSource:
    """EnvironmentSource backed by Copernicus Marine wave model output (xarray).

    open_dataset_fn is injected for testing; in production it defaults to
    copernicusmarine.open_dataset (imported lazily so offline unit tests that
    supply a fake need neither the package nor credentials).
    """

    def __init__(self, open_dataset_fn=None,
                 dataset_id: str = DEFAULT_CMEMS_WAVE_DATASET,
                 default_spread_deg: float = 25.0) -> None:
        if open_dataset_fn is None:
            import copernicusmarine  # lazy: only needed for live use
            open_dataset_fn = copernicusmarine.open_dataset
        self._open_dataset = open_dataset_fn
        self._dataset_id = dataset_id
        self._default_spread_deg = default_spread_deg

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState:
        try:
            ds = self._open_dataset(
                dataset_id=self._dataset_id,
                variables=_CMEMS_WAVE_VARS,
                minimum_longitude=lon - 0.2, maximum_longitude=lon + 0.2,
                minimum_latitude=lat - 0.2, maximum_latitude=lat + 0.2,
            )
            point = ds.sel(latitude=lat, longitude=lon, method="nearest").isel(time=-1)
            hs = float(point["VHM0"].values)
            tp = float(point["VTPK"].values)
            vmdr = float(point["VMDR"].values)
        except EnvironmentSourceError:
            raise
        except Exception as exc:  # noqa: BLE001 - re-wrapped into a domain error
            raise EnvironmentSourceError(f"CMEMS fetch failed: {exc}") from exc

        return SeaState(
            hs=hs,
            tp=tp,
            mean_dir_deg=wave_dir_to_math_toward(vmdr),
            spread_deg=self._default_spread_deg,
        )


def make_environment_source(name: str, **kwargs) -> EnvironmentSource:
    """Build an EnvironmentSource by name: 'constant' | 'openmeteo' | 'cmems'."""
    key = name.lower()
    if key == "openmeteo":
        return OpenMeteoSource(**kwargs)
    if key == "cmems":
        return CMEMSSource(**kwargs)
    if key == "constant":
        return ConstantEnvironmentSource(kwargs["sea_state"])
    raise ValueError(f"unknown environment source: {name!r}")
