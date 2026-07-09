# ADR 0002: Environment-source adapters (open-meteo + CMEMS)

## Status
Accepted — 2026-07-08

## Context
The simulation needs real sea-state parameters to seed the synthesized wave field.
Phase 1 defined the `EnvironmentSource` protocol + `SeaState`. We need concrete sources.

## Decision
- Implement two adapters: `OpenMeteoSource` (default; free, no auth) and `CMEMSSource`
  (Copernicus Marine wave model via the `copernicusmarine` toolbox + xarray).
- Inject external I/O (`get_fn`, `open_dataset_fn`) so unit tests run offline; live calls
  are `@pytest.mark.integration`, excluded from CI.
- Map to `SeaState`: Hs, Tp, mean direction (converted from meteorological "from"/compass to
  physics "toward"/math via `wave_dir_to_math_toward`). Directional spread is not reported by
  either source, so a fixed `default_spread_deg` is used (documented simplification).
- CMEMS dataset id/variables are configurable constants. The default global wave product id
  and the VHM0/VTPK/VMDR variable names must be verified against the live Copernicus catalog;
  adjust if the catalog differs.

## Consequences
- Physics is untouched; sources are swappable via `make_environment_source` and the runner's
  `--source` flag (default `constant`, keeping `make sim`/CI offline).
- CMEMS pulls heavier deps (xarray/netcdf/dask) and requires credentials for live use.
- Directional spread and swell/wind-sea partitions are available in the raw data but not yet
  mapped — a future enhancement.
