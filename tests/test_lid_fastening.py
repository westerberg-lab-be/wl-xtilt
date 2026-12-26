"""The lid's screws, the board's spring plungers and the ON mark, read back from the produced solids."""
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
    # A long 1.5 mm hex key, 4 mm of clear column. A fat handle meets the battery wing.
    column = Pos(*xy, TOP + e.LID_TAB_T_MM + 0.01) * Cylinder(2.0, 100.0, align=UP)
    for other in (base, lid, e.npf_keepout()):
        assert _vol(column & other) < 1e-6


def test_the_insert_keeps_the_wall_its_maker_asks_for():
    wall = min(e.LID_TAB_REACH_MM / 2, e.LID_TAB_W_MM / 2) - e.BUSHING_D_MM / 2
    assert wall >= 1.35


def _board_parts():
    """(ref, courtyard box in board mm, height, bottom face) of every placed part but the holes."""
    import re

    from hardware.gen.gen_tilt_pcb import local_courtyard
    from hardware.gen.kicad_pcb import _find_balanced
    text = e.BOARD_PATH.read_text()
    out = []
    for m in re.finditer(r'\(footprint "([^"]+)"', text):
        fid, block = m.group(1), _find_balanced(text, m.start())
        if fid.startswith("MountingHole:"):
            continue
        fx, fy, rot = (float(v or 0) for v in re.search(
            r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", block).groups())
        x0, y0, x1, y1 = local_courtyard(*fid.split(":", 1))
        if fid == "wl-xtilt:ADXL354_LCC14":      # the package itself; its courtyard is wider
            x0 = y0 = -e.U5_BODY_HALFWIDTH_MM
            x1 = y1 = e.U5_BODY_HALFWIDTH_MM
        pts = [e._place_point(fx, fy, rot, a, b) for a in (x0, x1) for b in (y0, y1)]
        xs, ys = zip(*pts)
        ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
        out.append((ref, (min(xs), min(ys), max(xs), max(ys)), e.PART_HEIGHTS_MM[fid][0],
                    '(layer "B.Cu")' in block[:200]))
    return out


def _gap(box, x, y):
    return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))


@pytest.mark.committed_board
@pytest.mark.parametrize("i", range(4))
def test_each_plunger_clears_every_part(i):
    """Pin, steel body and printed socket, each against the parts tall enough to meet it."""
    x, y = e.clamp_centres()[i]
    stages = ((e.PLUNGER_PIN_D_MM / 2, 0.0), (e.PLUNGER_BODY_D_MM / 2, e.PLUNGER_NOSE_H_MM),
              (e.PLUNGER_SOCKET_D_MM / 2, e.PLUNGER_SOCKET_ABOVE_BOARD_MM[i]))
    parts = _board_parts()
    assert len(parts) > 100 and not any(p[3] for p in parts)
    for ref, box, height, _bottom in parts:
        for r, z in stages:
            assert (_gap(box, x, y) >= r + e.CLAMP_CLEARANCE_MM
                    or height + e.CLAMP_CLEARANCE_MM <= z + 1e-9), (ref, r, z)


def test_the_sensor_plunger_cannot_reach_the_sensor():
    """Every error added straight, millimetres (README.md, "Room beside the sensor")."""
    room = e.SENSOR_CLAMP_R_MM - e.U5_BODY_HALFWIDTH_MM - e.PLUNGER_BODY_D_MM / 2
    errors = {
        "lid on its screws": (e.LID_SCREW_CLEARANCE_D_MM - 2.0) / 2,
        "board on the chair screws": (2.2 - 2.0) / 2,
        "body in its socket": (e.PLUNGER_BORE_D_MM - e.PLUNGER_BODY_D_MM) / 2,
        "two prints": 2 * e.FORM4B_PRINT_TOLERANCE_MM,
        "U5's placement (assumed)": 0.1,
        "tilt of the bent lid (calculated)": 0.06,
        "one side of the lid down first (calculated)": 0.17}
    assert room - sum(errors.values()) >= 0.15, (room, errors)


def test_every_pin_has_solid_resin_under_the_board(base):
    for x, y in (e.board_to_part(*c) for c in e.clamp_centres()):
        disc = Pos(x, y, e.WALL_MM + 0.01) * Cylinder(
            e.PLUNGER_PIN_D_MM / 2, e.BOSS_H_MM - 0.02, align=UP)
        assert _vol(disc & base) == pytest.approx(_vol(disc), rel=1e-6)


@pytest.mark.committed_board
def test_the_supports_meet_no_lead_and_no_bottom_part():
    x, y = e.sensor_clamp_centre()
    for px, py, r in e.through_hole_pads():
        assert math.dist((px, py), (x, y)) >= r + e.CLAMP_PAD_R_MM + e.BOSS_RELIEF_CLEARANCE_MM


def test_the_plungers_seat_at_mid_travel_in_closed_sockets(base, lid):
    """Read from the solids: no plunger meets the lid or the base, each touches its closed end,
    and a cap closes the shield above it."""
    for (x, y), p in zip((e.board_to_part(*c) for c in e.clamp_centres()), e.plungers()):
        seated = Pos(0, 0, TOP) * p
        assert _vol(seated & lid) + _vol(seated & base) < 1e-6
        top = seated.bounding_box().max.Z
        cap = Pos(x, y, top) * Cylinder(e.PLUNGER_BODY_D_MM / 2, e.PLUNGER_CAP_MM, align=UP)
        assert _vol(cap & lid) == pytest.approx(_vol(cap), rel=1e-6)
        assert seated.bounding_box().min.Z == pytest.approx(
            e.WALL_MM + e.BOSS_H_MM + e.BOARD_THICKNESS_MM, abs=1e-6)
    assert e.PLUNGER_NOSE_H_MM == pytest.approx(e.PLUNGER_TRAVEL_MM / 2)


def test_the_sockets_are_long_thick_and_loose_enough(lid):
    """Read from the solid: a 1.4 mm wall round each bond, at least 13 mm of it, a cap that
    closes the shield, and room for the glue."""
    board = -(e.INNER_H_MM - e.BOSS_H_MM - e.BOARD_THICKNESS_MM)
    assert e.PLUNGER_CAP_MM >= 1.5
    assert (e.PLUNGER_BORE_D_MM - e.PLUNGER_BODY_D_MM) / 2 >= 0.1 - 1e-9
    for (x, y), above in zip((e.board_to_part(*c) for c in e.clamp_centres()),
                             e.PLUNGER_SOCKET_ABOVE_BOARD_MM):
        seat = board + e.PLUNGER_NOSE_H_MM + e.PLUNGER_L_MM
        length = seat - (board + above)
        assert length >= 13.0
        wall = Pos(x, y, board + above) * (Cylinder(e.PLUNGER_BORE_D_MM / 2 + 1.39, 13.0, align=UP)
                                           - Cylinder(e.PLUNGER_BORE_D_MM / 2 + 0.01, 13.0, align=UP))
        assert _vol((Pos(0, 0, TOP) * wall) & lid) == pytest.approx(_vol(wall), rel=1e-6)


def test_the_six_screws_stand_where_the_owner_approved():
    assert sorted(e.LID_SCREWS) == sorted(
        [(-44.0, 40.0), (-6.0, 40.0), (44.0, 40.0), (-44.0, -40.0), (8.0, -40.0), (44.0, -40.0)])


def test_the_strong_plungers_socket_is_marked(lid):
    """Two grooves in the underside, nearest to the sensor's socket and to no other."""
    marks = e.socket_marks()
    assert len(marks) == 2
    centres = [e.board_to_part(*c) for c in e.clamp_centres()]
    for m in marks:
        assert _vol((Pos(0, 0, TOP) * m) & lid) < 1e-6
        c = m.bounding_box().center()
        assert min(centres, key=lambda q: math.dist(q, (c.X, c.Y))) == centres[0]
        assert math.dist(centres[0], (c.X, c.Y)) < 10.0
        above = Pos(c.X, c.Y, TOP + e.SOCKET_MARK_DEPTH_MM + 0.01) * Cylinder(0.3, 2.0, align=UP)
        assert _vol(above & lid) == pytest.approx(_vol(above), rel=1e-6)


def test_the_locating_screws_reach_the_board_and_not_the_sensor():
    """docs/building.md closes the lid with M2 x 10 screws in the chair inserts, from below."""
    top = e.WALL_MM + e.BOSS_H_MM
    assert top + 0.5 <= e.LID_SCREW_L_MM <= top + e.BOARD_THICKNESS_MM - 0.5


def test_the_pins_stay_inside_their_travel_and_always_hold():
    """All errors added straight, millimetres: two prints, the board's 10 %, the plunger body's
    0.2 either way, 0.1 of glue behind it, two foil layers of an assumed 0.07 left on the rim,
    and the calculated lift of the bent lid. The whole assembled board, taken as 50 g, at 50 g
    of shock is 25 N."""
    either_way = 2 * e.FORM4B_PRINT_TOLERANCE_MM + 0.1 * e.BOARD_THICKNESS_MM + 0.2
    low = e.PLUNGER_NOSE_H_MM - either_way - 2 * 0.07 - 0.09
    high = e.PLUNGER_NOSE_H_MM + either_way + 0.1
    assert 0.0 < low and high < e.PLUNGER_TRAVEL_MM

    def force(ends, x):
        return ends[0] + (ends[1] - ends[0]) * x / e.PLUNGER_TRAVEL_MM
    sensor, corner = force(e.PLUNGER_KSN_N, low), force(e.PLUNGER_KN_N, low)
    assert sensor > 19.0 and sensor + 3 * corner > 1.5 * 25.0


def test_the_tabs_leave_the_bnc_its_finger_room(lid):
    for opening, (bx, by, _a) in e.lid_opening_features():
        if opening.dish_d:
            px, py = e.board_to_part(bx, by)
            room = Pos(px, py, TOP + e.WALL_MM + 0.01) * Cylinder(opening.dish_d / 2, 10.0, align=UP)
            assert _vol(room & lid) < 1e-6, opening.purpose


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

