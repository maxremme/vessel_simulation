import math
import pytest
from sim.route import Route, WAYPOINTS_GEDSER_ROSTOCK, haversine_m


def test_waypoints_span_gedser_to_rostock():
    assert WAYPOINTS_GEDSER_ROSTOCK[0] == pytest.approx((54.56, 11.93), abs=1e-6)
    assert WAYPOINTS_GEDSER_ROSTOCK[-1] == pytest.approx((54.19, 12.09), abs=1e-6)
    assert len(WAYPOINTS_GEDSER_ROSTOCK) >= 10


def test_haversine_known_distance():
    # 1 degree of latitude ~ 111 km
    d = haversine_m(54.0, 12.0, 55.0, 12.0)
    assert d == pytest.approx(111_195, rel=0.01)


def test_position_endpoints_and_midpoint():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    assert r.position(0.0) == pytest.approx((54.56, 11.93), abs=1e-9)
    assert r.position(r.duration_s) == pytest.approx((54.19, 12.09), abs=1e-6)
    mid = r.position(r.duration_s / 2)
    assert mid[0] == pytest.approx((54.56 + 54.19) / 2, abs=1e-3)


def test_position_clamps_past_end():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    assert r.position(r.duration_s + 1000) == pytest.approx((54.19, 12.09), abs=1e-6)


def test_heading_is_southward_ish():
    # Route goes south and slightly east -> bearing between 90 and 180 deg
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    h = r.heading_deg(10.0)
    assert 135.0 <= h <= 180.0


def test_local_xy_origin_at_start():
    r = Route(waypoints=[(54.56, 11.93), (54.19, 12.09)], speed_mps=5.0)
    x, y = r.local_xy(0.0)
    assert (x, y) == pytest.approx((0.0, 0.0), abs=1e-6)
