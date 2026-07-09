"""Environment-source adapters: turn real marine data into a SeaState.

The physics never changes when the data source changes — every source satisfies
the EnvironmentSource protocol from sim.seastate. External I/O is injected
(get_fn for open-meteo; open_dataset_fn for CMEMS) so unit tests run offline;
live calls are exercised only by @pytest.mark.integration tests.
"""
from __future__ import annotations

import requests

from sim.seastate import SeaState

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
