# 01 — Ocean waves & seakeeping (the physics core)

## The big idea
We do NOT fetch the wave field. We fetch a handful of bulk parameters (Hs, Tp,
direction) and SYNTHESIZE the field. That is why the open-meteo spatial
granularity limitation no longer matters — the resolution now comes from math,
not from the API.

## Waves as a sum of sinusoids
The sea surface is modelled as a superposition of many sinusoidal components:

    eta(x, y, t) = sum_i a_i * cos(k_i . x - omega_i * t + phase_i)

- **Dispersion (deep water):** omega^2 = g * k. Longer waves travel faster.
- **Spectrum:** component amplitudes come from the Pierson-Moskowitz spectrum
  S(omega), scaled so that Hs = 4 * sqrt(m0) (m0 = area under the spectrum).
  a_i = sqrt(2 * S(omega_i) * d_omega).
- **Direction & phase:** directions spread around the mean; phases are random.
  Random phase is what makes it look like a real, irregular sea rather than a
  single clean swell.

## From waves to vessel motion (seakeeping)
Each of heave/pitch/roll is a damped second-order system driven by the local
wave geometry:

    x'' = -2*zeta*wn*x' - wn^2 * (x - forcing)

- heave follows surface elevation
- pitch follows the wave slope along the hull
- roll follows the slope across the hull (and rolls slowly + lightly damped, so
  it can resonate — the classic seasickness culprit)

This is a reduced model (real naval architecture uses Response Amplitude
Operators / strip theory), but it captures resonance, phase lag, and bounded
oscillation correctly.

## Why RK4
The ODE is integrated with 4th-order Runge-Kutta at 50 Hz. RK4 is the standard
general-purpose fixed-step integrator: far more accurate than Euler for the same
step, and stable for these lightly-damped oscillators.

## What to look at
- `out/motion.png` — heave/pitch/roll traces. Note roll's slow, large swings.
- `out/sea_surface.png` — a snapshot of the synthesized irregular sea.

## Reading
- Pierson-Moskowitz & JONSWAP spectra (ocean wave spectra)
- Linear wave theory / Airy waves; Gerstner (trochoidal) waves
- Seakeeping: RAOs, roll resonance, ISO 2631 (comfort) — used in Phase 4
