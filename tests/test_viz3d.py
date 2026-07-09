from sim.viz3d import motion_transform


def test_motion_transform_maps_heave_to_z():
    pos, orient = motion_transform(heave_m=1.5, pitch_deg=0.0, roll_deg=0.0)
    assert pos == (0.0, 0.0, 1.5)
    assert orient == (0.0, 0.0, 0.0)


def test_motion_transform_maps_roll_to_x_and_pitch_to_y():
    pos, orient = motion_transform(heave_m=0.0, pitch_deg=3.0, roll_deg=-5.0)
    assert pos == (0.0, 0.0, 0.0)
    # orientation = (roll about X, pitch about Y, yaw about Z=0)
    assert orient == (-5.0, 3.0, 0.0)


def test_motion_transform_combined():
    pos, orient = motion_transform(heave_m=-2.0, pitch_deg=7.0, roll_deg=4.0)
    assert pos == (0.0, 0.0, -2.0)
    assert orient == (4.0, 7.0, 0.0)
