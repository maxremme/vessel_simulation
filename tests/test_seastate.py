import dataclasses

import pytest

from sim.seastate import GRAVITY, ConstantEnvironmentSource, SeaState


def test_seastate_is_frozen():
    s = SeaState(hs=2.0, tp=6.0, mean_dir_deg=270.0, spread_deg=20.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.hs = 3.0  # frozen dataclass -> FrozenInstanceError


def test_constant_source_returns_same_seastate():
    s = SeaState(hs=1.5, tp=5.0, mean_dir_deg=180.0, spread_deg=15.0)
    src = ConstantEnvironmentSource(s)
    assert src.sea_state(54.4, 11.9, 0.0) is s
    assert src.sea_state(0.0, 0.0, 9999.0) is s


def test_gravity_constant():
    assert GRAVITY == pytest.approx(9.80665)
