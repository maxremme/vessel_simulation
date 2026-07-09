import pytest

from sim.environment import wave_dir_to_math_toward


def test_from_north_goes_toward_south():
    assert wave_dir_to_math_toward(0.0) == pytest.approx(270.0)


def test_from_east_goes_toward_west():
    assert wave_dir_to_math_toward(90.0) == pytest.approx(180.0)


def test_from_south_goes_toward_north():
    assert wave_dir_to_math_toward(180.0) == pytest.approx(90.0)


def test_result_wrapped_into_0_360():
    for compass_from in (0.0, 45.0, 123.0, 270.0, 359.9):
        result = wave_dir_to_math_toward(compass_from)
        assert 0.0 <= result < 360.0
