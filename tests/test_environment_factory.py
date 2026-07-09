import pytest

from sim.environment import CMEMSSource, OpenMeteoSource, make_environment_source
from sim.seastate import ConstantEnvironmentSource, SeaState


def test_factory_builds_openmeteo():
    assert isinstance(make_environment_source("openmeteo"), OpenMeteoSource)


def test_factory_builds_cmems():
    # inject a fake so no copernicusmarine import / creds are needed
    src = make_environment_source("cmems", open_dataset_fn=lambda **kw: None)
    assert isinstance(src, CMEMSSource)


def test_factory_builds_constant():
    sea = SeaState(hs=1.0, tp=5.0, mean_dir_deg=0.0, spread_deg=10.0)
    src = make_environment_source("constant", sea_state=sea)
    assert isinstance(src, ConstantEnvironmentSource)
    assert src.sea_state(0.0, 0.0, 0.0) is sea


def test_factory_unknown_name_raises():
    with pytest.raises(ValueError):
        make_environment_source("nope")
