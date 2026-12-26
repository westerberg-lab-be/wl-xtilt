"""The lid's five screws and the switch's ON mark, read back from the produced solids."""
import math

import pytest

build123d = pytest.importorskip("build123d")
from build123d import Align, Cylinder, Pos  # noqa: E402

from enclosure import gen_enclosure as e  # noqa: E402

UP = (Align.CENTER, Align.CENTER, Align.MIN)
TOP = e._BASE_TOP_Z_MM


def _vol(shape):
    if shape is None:
        return 0.0
    return shape.volume if hasattr(shape, "volume") else sum(s.volume for s in shape)


@pytest.fixture(scope="module")
def base():
    return e.build_base()


@pytest.fixture(scope="module")
def lid():
    return Pos(0, 0, TOP) * e.build_lid()


def test_both_parts_are_one_valid_solid_and_the_lid_seats(base, lid):
    for part in (base, lid):
        assert part.is_valid and len(part.solids()) == 1
    assert _vol(base & lid) < 1e-6


@pytest.mark.parametrize("xy", e.LID_SCREWS)
def test_each_screw_passes_the_lid_and_ends_in_its_insert(base, lid, xy):
    screw = Pos(*xy, TOP + e.LID_TAB_T_MM - e.LID_SCREW_L_MM) * Cylinder(
        1.0, e.LID_SCREW_L_MM, align=UP)
    assert _vol(screw & base) + _vol(screw & lid) < 1e-6
    # Insert below its shoulder: room for it, reachable from below, and resin above it.
    insert_l = 3.10
    insert_top = TOP - e.LID_LUG_SHOULDER_MM
    insert = Pos(*xy, 0.0) * Cylinder(e.BUSHING_D_MM / 2 - 0.01, insert_top - 0.01, align=UP)
    assert _vol(insert & base) < 1e-6
    ring_area = math.pi * ((e.BUSHING_D_MM / 2) ** 2 - (e.LID_SCREW_CLEARANCE_D_MM / 2) ** 2)
    shoulder = Pos(*xy, insert_top) * Cylinder(e.BUSHING_D_MM / 2, e.LID_LUG_SHOULDER_MM, align=UP)
    assert _vol(shoulder & base) == pytest.approx(ring_area * e.LID_LUG_SHOULDER_MM, rel=1e-3)
    engaged = e.LID_SCREW_L_MM - e.LID_TAB_T_MM - e.LID_LUG_SHOULDER_MM
    assert 2.5 <= engaged <= insert_l


@pytest.mark.parametrize("xy", e.LID_SCREWS)
def test_a_driver_reaches_every_screw_with_a_battery_fitted(base, lid, xy):
    column = Pos(*xy, TOP + e.LID_TAB_T_MM + 0.01) * Cylinder(2.0, 100.0, align=UP)
    for other in (base, lid, e.npf_keepout()):
        assert _vol(column & other) < 1e-6


def test_the_insert_keeps_the_wall_its_maker_asks_for():
    wall = min(e.LID_TAB_REACH_MM / 2, e.LID_TAB_W_MM / 2) - e.BUSHING_D_MM / 2
    assert wall >= 1.35


def test_two_screws_flank_the_clamp_pillar_on_its_nearest_wall():
    cx, cy = e.board_to_part(*e.sensor_clamp_centre())
    near = [x for x, y in e.LID_SCREWS if y * cy > 0]
    assert min(near) < cx < sorted(near)[1]
    assert max(cx - min(near), sorted(near)[1] - cx) <= 20.5


def test_the_tabs_leave_the_bnc_its_finger_room(lid):
    for opening, (bx, by, _a) in e.lid_opening_features():
        if opening.dish_d:
            px, py = e.board_to_part(bx, by)
            room = Pos(px, py, TOP + e.WALL_MM + 0.01) * Cylinder(opening.dish_d / 2, 10.0, align=UP)
            assert _vol(room & lid) < 1e-6, opening.purpose


def test_the_interference_band_always_clamps():
    """+-0.2 mm is the pillar's and the wall's +-0.1 mm print tolerance added straight, with the
    board's own thickness measured (README.md, "The lid's screws")."""
    assert e.PILLAR_INTERFERENCE_MM - 2 * e.FORM4B_PRINT_TOLERANCE_MM >= 0.099


def test_the_on_mark_is_engraved_at_the_terminal_that_feeds_the_board(lid):
    """ON is wherever SW1's pin 1 is: the maker's drawing closes 1-2 with the knob over 1, pin 2
    is the common, and pin 3 is open. Read from the netlist and the board, not typed."""
    from hardware.gen.check_tilt_netlist import parse_netlist
    from tests.test_netlist import NETLIST, _ensure_netlist
    _ensure_netlist()
    pins = parse_netlist(NETLIST)["SW1"]
    assert pins["1"].endswith("VBAT") and "unconnected" in pins["3"]

    fid = "wl-xtilt:SW_Slide_SPDT_E-Switch_EG1218"
    ((x, y, rot),) = e.board_placements(fid, 1)
    pin1 = e.board_to_part(x, y)
    pin3 = e.board_to_part(*e._place_point(x, y, rot, 2 * e.EG1218_BODY_CENTRE_X_MM, 0.0))
    box = e.on_mark().bounding_box()
    centre = ((box.min.X + box.max.X) / 2, (box.min.Y + box.max.Y) / 2)
    assert math.dist(centre, pin1) < math.dist(centre, pin3)
    assert box.min.X > -(e.CAVITY_MM[0] / 2 + e.WALL_MM) + 0.5
    assert _vol((Pos(0, 0, TOP) * e.on_mark()) & lid) < 1e-6

