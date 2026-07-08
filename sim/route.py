"""The vessel's path: Gedser -> Rostock, and how to place the ship in space/time.

Provides both geographic position (lat/lon) for realism/GPS and a local
East-North tangent-plane position in metres, which is the coordinate frame the
wave field and dynamics operate in.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# Interpolated Gedser (start) -> Rostock (end) ferry route, from the original
# producer's comments. (lat, lon).
WAYPOINTS_GEDSER_ROSTOCK: list[tuple[float, float]] = [
    (54.56, 11.93),
    (54.53, 11.94),
    (54.51, 11.95),
    (54.48, 11.95),
    (54.46, 11.96),
    (54.43, 11.97),
    (54.41, 11.97),
    (54.38, 11.99),
    (54.35, 12.00),
    (54.32, 12.01),
    (54.30, 12.02),
    (54.29, 12.02),
    (54.26, 12.03),
    (54.23, 12.04),
    (54.20, 12.05),
    (54.19, 12.09),
]

_EARTH_R = 6_371_008.8  # mean Earth radius [m]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * _EARTH_R * math.asin(math.sqrt(a))


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


@dataclass
class Route:
    waypoints: list[tuple[float, float]]
    speed_mps: float
    _cum: list[float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        cum = [0.0]
        for (a_lat, a_lon), (b_lat, b_lon) in zip(
            self.waypoints, self.waypoints[1:], strict=False
        ):
            cum.append(cum[-1] + haversine_m(a_lat, a_lon, b_lat, b_lon))
        self._cum = cum

    @property
    def total_distance_m(self) -> float:
        return self._cum[-1]

    @property
    def duration_s(self) -> float:
        return self.total_distance_m / self.speed_mps

    def _segment_at(self, dist: float) -> tuple[int, float]:
        """Return (segment index i, fraction f in [0,1]) for a distance along the path."""
        dist = max(0.0, min(dist, self._cum[-1]))
        for i in range(len(self._cum) - 1):
            if dist <= self._cum[i + 1]:
                seg_len = self._cum[i + 1] - self._cum[i]
                f = 0.0 if seg_len == 0 else (dist - self._cum[i]) / seg_len
                return i, f
        return len(self.waypoints) - 2, 1.0

    def position(self, t: float) -> tuple[float, float]:
        i, f = self._segment_at(t * self.speed_mps)
        (a_lat, a_lon), (b_lat, b_lon) = self.waypoints[i], self.waypoints[i + 1]
        return (a_lat + f * (b_lat - a_lat), a_lon + f * (b_lon - a_lon))

    def heading_deg(self, t: float) -> float:
        i, _ = self._segment_at(t * self.speed_mps)
        (a_lat, a_lon), (b_lat, b_lon) = self.waypoints[i], self.waypoints[i + 1]
        return _bearing_deg(a_lat, a_lon, b_lat, b_lon)

    def local_xy(self, t: float) -> tuple[float, float]:
        """East-North metres relative to the first waypoint (equirectangular approx)."""
        lat, lon = self.position(t)
        lat0, lon0 = self.waypoints[0]
        east = math.radians(lon - lon0) * _EARTH_R * math.cos(math.radians(lat0))
        north = math.radians(lat - lat0) * _EARTH_R
        return east, north
