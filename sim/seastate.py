"""Sea-state value object and the environment-source abstraction.

The `EnvironmentSource` protocol is the seam between "where sea-state data comes
from" and "the physics that consumes it". Phase 1 ships only a constant source
so the simulation runs offline; Phase 2 adds open-meteo and CMEMS adapters that
implement the same protocol without touching the physics.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

GRAVITY = 9.80665  # m/s^2


@dataclass(frozen=True)
class SeaState:
    """Bulk sea-state parameters describing the wave environment at a location.

    hs:           significant wave height [m]
    tp:           peak wave period [s]
    mean_dir_deg: direction waves travel toward [deg], 0 = +x (East), CCW
    spread_deg:   directional spreading [deg]
    depth:        water depth [m]; the default is effectively deep water
    """

    hs: float
    tp: float
    mean_dir_deg: float
    spread_deg: float
    depth: float = 1.0e4


class EnvironmentSource(Protocol):
    """Anything that can supply a SeaState for a location and time."""

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState: ...


class ConstantEnvironmentSource:
    """Returns a fixed SeaState regardless of location/time. Offline default."""

    def __init__(self, sea_state: SeaState) -> None:
        self._sea_state = sea_state

    def sea_state(self, lat: float, lon: float, t_epoch: float) -> SeaState:
        return self._sea_state
