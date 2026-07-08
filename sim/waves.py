"""Synthetic ocean wave field.

The sea surface is modelled as a sum of many sinusoidal components (the standard
random-phase / linear-superposition model of ocean waves). Component amplitudes
are drawn from a Pierson-Moskowitz spectrum seeded by the SeaState, directions
are spread around the mean wave direction, and phases are random. Because the
field is analytic, we can evaluate elevation and slope at ANY (x, y, t) at any
resolution -- which is exactly why the coarse API granularity stops mattering.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from sim.seastate import GRAVITY, SeaState


@dataclass(frozen=True)
class WaveComponent:
    amp: float      # amplitude [m]
    omega: float    # angular frequency [rad/s]
    kx: float       # wavenumber x-component [rad/m]
    ky: float       # wavenumber y-component [rad/m]
    phase: float    # phase offset [rad]


def pierson_moskowitz(omega: float, omega_p: float, hs: float) -> float:
    """Pierson-Moskowitz spectral density S(omega) [m^2 s], scaled to Hs.

    Shape: S(w) = (alpha / w^5) * exp(-B * (w_p / w)^4), with B = 1.25 and alpha
    chosen so that the zeroth moment m0 = (Hs/4)^2. For the PM shape
    m0 = alpha / (4 * B * w_p^4) = alpha / (5 * w_p^4), hence
    alpha = 5 * w_p^4 * (Hs/4)^2.
    """
    if omega <= 0.0:
        return 0.0
    alpha = 5.0 * omega_p ** 4 * (hs / 4.0) ** 2
    return (alpha / omega ** 5) * math.exp(-1.25 * (omega_p / omega) ** 4)


def components_from_sea_state(
    sea: SeaState, n: int, rng: np.random.Generator
) -> list[WaveComponent]:
    """Discretise the PM spectrum into n wave components with spread directions."""
    omega_p = 2.0 * math.pi / sea.tp
    # Sample frequency band around the peak: [0.4, 3.0] * omega_p is plenty.
    omega_lo, omega_hi = 0.4 * omega_p, 3.0 * omega_p
    edges = np.linspace(omega_lo, omega_hi, n + 1)
    d_omega = edges[1] - edges[0]
    centers = 0.5 * (edges[:-1] + edges[1:])

    mean_dir = math.radians(sea.mean_dir_deg)
    spread = math.radians(sea.spread_deg)

    comps: list[WaveComponent] = []
    for w in centers:
        s_val = pierson_moskowitz(float(w), omega_p, sea.hs)
        amp = math.sqrt(max(0.0, 2.0 * s_val * d_omega))
        k = w * w / GRAVITY  # deep-water dispersion
        theta = mean_dir + rng.normal(0.0, spread) if spread > 0 else mean_dir
        kx = k * math.cos(theta)
        ky = k * math.sin(theta)
        phase = float(rng.uniform(0.0, 2.0 * math.pi))
        comps.append(WaveComponent(amp=amp, omega=float(w), kx=kx, ky=ky, phase=phase))
    return comps


class WaveField:
    def __init__(self, components: list[WaveComponent]) -> None:
        self.components = components

    def elevation(self, x: float, y: float, t: float) -> float:
        total = 0.0
        for c in self.components:
            total += c.amp * math.cos(c.kx * x + c.ky * y - c.omega * t + c.phase)
        return total

    def slope(self, x: float, y: float, t: float) -> tuple[float, float]:
        """Analytic (d_eta/dx, d_eta/dy). Small-angle: slope ~ tan(angle) ~ angle."""
        sx = 0.0
        sy = 0.0
        for c in self.components:
            s = math.sin(c.kx * x + c.ky * y - c.omega * t + c.phase)
            sx += -c.amp * c.kx * s
            sy += -c.amp * c.ky * s
        return sx, sy
