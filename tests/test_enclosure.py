import math
import shutil
import re
from pathlib import Path

import pytest

build123d = pytest.importorskip("build123d")

from enclosure.gen_enclosure import (  # noqa: E402
    BOSS_D_MM,
    BOSS_H_MM,
    CAVITY_MM,
    FORM4B_PRINT_TOLERANCE_MM,
    INNER_H_MM,
    LID_OPENINGS,
    board_xy,
    board_xy_all,
    build_base,
    build_lid,
    boss_centres,
)
from wl_xtilt.geometry import (  # noqa: E402
    ACC_XY_MM,
    BOARD_OUTLINE_MM,
    BOARD_THICKNESS_MM,
    BOLT_XY_MM,
    WALL_MM,
)

REPO_ROOT = Path(__file__).parents[1]


def shape_volume(shape) -> float:
    """Volume of a Boolean result, in mm^3.

    build123d's `Shape.intersect()` returns a ShapeList (possibly several solids) or None
    for no overlap at all -- not a single Part with its own `.volume`. Module-level so the
    produced-solid checks in this file share one definition of "how much material is
    there"; `test_fat_neck_step_clears_u5s_real_package_height` keeps its own identical
    nested copy from Task 12c, which shadows this harmlessly.
    """
    return 0.0 if shape is None else sum(s.volume for s in shape)


def test_boss_centres_track_the_board_bolts():
    # The enclosure must not hold its own copy of these coordinates.
    assert boss_centres() == list(BOLT_XY_MM)


def test_a_boss_sits_under_the_accelerometer():
    assert ACC_XY_MM in boss_centres()


def test_bosses_do_not_overlap_each_other():
    centres = boss_centres()
    for i, (ax, ay) in enumerate(centres):
        for bx, by in centres[i + 1 :]:
            d = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
            assert d > BOSS_D_MM, f"bosses at ({ax},{ay}) and ({bx},{by}) overlap"


# ---------------------------------------------------------------------------------------
# NP-F power, plan Task 7 (2026-12-06): the 18650 bay, its hatch and the USB-C port are
# gone, and an external NP-F plate is mounted on a wing of the base. These tests replace the
# six that were `xfail(strict=True, reason="Task 7: enclosure rework")` -- see
# enclosure/README.md, "NP-F power", for which were retired and which re-pointed.
# ---------------------------------------------------------------------------------------


def _slab(x0, x1, y0, y1, z0, z1):
    """An axis-aligned box from explicit extents, as a solid."""
    with build123d.BuildPart() as part:
        with build123d.Locations(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)):
            build123d.Box(x1 - x0, y1 - y0, z1 - z0)
    return part.part


def test_the_18650_bay_hatch_and_usb_port_are_gone():
    """Spec Sec.7: removed, not merely unused. A constant left behind is how a later task
    re-grows a feature nobody asked for, so the names themselves must be gone."""
    import enclosure.gen_enclosure as g

    leftovers = sorted(
        n for n in dir(g)
        if n.startswith(("BAY_", "CELL_", "HATCH_", "USB_"))
        or n in ("build_battery_hatch", "usb_port_board_x")
    )
    assert not leftovers, f"removed features still defined: {leftovers}"
    fps = {o.footprint_id for o in LID_OPENINGS}
    assert "LED_THT:LED_D5.0mm" not in fps, "the USB-CONNECTED indicator's opening is still cut"


@pytest.mark.committed_board
def test_shell_returns_to_the_board_footprint_in_y():
    """No bay: the shell body is the cavity plus one wall each side in Y, exactly.

    The cavity is the board plus BOARD_SIDE_GAP_MM each side (CAVITY_MM; the board is located
    by its four bolts, not by the walls -- the gap was zero until 2026-12-12), so "board +
    2 x (wall + clearance)" is `h + 2 * WALL_MM` here. Checked on the FLOOR slab (z 0..WALL_MM) so the two features
    that are allowed outside the envelope cannot hide a third: the plate wing on +X, and the
    pack-lead saddle on the wall in front of `J1`. Each of those is then pinned, separately,
    to the face it belongs on -- the same discipline the test this replaces held for the
    USB surround and the bay.
    """
    from enclosure.gen_enclosure import (
        BUSHING_D_MM, LID_SCREWS, LID_TAB_REACH_MM, LID_TAB_W_MM, PACK_SADDLE_L_MM,
        PLATE_WING_T_MM, board_to_part, pack_entry_board_xy,
    )

    base = build_base()
    w, h = CAVITY_MM
    ow, oh = w + 2 * WALL_MM, h + 2 * WALL_MM

    floor = shape_volume(base.intersect(_slab(-ow / 2, ow / 2, -200, 200, 0.0, WALL_MM)))
    assert floor == pytest.approx(ow * oh * WALL_MM - 4 * math.pi * (BUSHING_D_MM / 2) ** 2 * WALL_MM,
                                  rel=1e-6), (
        "the floor is not exactly the cavity plus one wall all round (less the four bushing "
        "bores) -- the shell has grown in X or Y beyond the cavity"
    )
    shell = base.intersect(_slab(-ow / 2, ow / 2, -200, 200, 0.0, 400))
    shell = build123d.Compound(list(shell))
    # The lid's screw lugs stand outside both long walls: check their reach, then leave them out.
    assert shell.bounding_box().min.Y == pytest.approx(-oh / 2 - LID_TAB_REACH_MM, abs=0.01)
    assert shell.bounding_box().max.Y == pytest.approx(oh / 2 + LID_TAB_REACH_MM, abs=0.01)
    for lx, ly in LID_SCREWS:
        y0, y1 = sorted((math.copysign(oh / 2, ly), math.copysign(200, ly)))
        half = LID_TAB_W_MM / 2 + 0.01
        shell = shell - _slab(lx - half, lx + half, y0, y1, 0.0, 400)
    bb = shell.bounding_box()
    # The saddle sits on the wall the pack lead enters, i.e. the board edge J1 faces.
    _x, y_entry = board_to_part(*pack_entry_board_xy())
    if y_entry > 0:
        assert bb.max.Y == pytest.approx(oh / 2 + PACK_SADDLE_L_MM, abs=0.01)
        assert bb.min.Y == pytest.approx(-oh / 2, abs=0.01), "the -Y face grew: a bay is back"
    else:
        assert bb.min.Y == pytest.approx(-oh / 2 - PACK_SADDLE_L_MM, abs=0.01)
        assert bb.max.Y == pytest.approx(oh / 2, abs=0.01), "the +Y face grew: a bay is back"
    full = base.bounding_box()
    assert full.min.X == pytest.approx(-ow / 2, abs=0.01), "the -X face grew"
    assert full.max.X == pytest.approx(ow / 2 + PLATE_WING_T_MM, abs=0.01), (
        "the +X face is not the wall plus the plate wing"
    )


def test_part_heights_cover_every_footprint_on_the_board():
    """INNER_H_MM is only as good as the survey behind it. Every footprint on the committed
    board must have a height with a stated source, or a new tall part could arrive and the
    cavity would not know."""
    from enclosure.gen_enclosure import BOARD_PATH, PART_HEIGHTS_MM

    on_board = set(re.findall(r'\(footprint "([^"]+)"', BOARD_PATH.read_text()))
    missing = sorted(on_board - set(PART_HEIGHTS_MM))
    assert not missing, f"no sourced height for: {missing}"
    for fp, (height, source) in PART_HEIGHTS_MM.items():
        assert height >= 0.0 and source.strip(), f"{fp}: height without a source"


def test_inner_height_is_set_by_the_tallest_remaining_part():
    """INNER_H_MM == board top + the tallest part the flat lid has to clear + the clearance
    Task 12d gave the binding part (LID_CLEARANCE_MM, 0.20 mm).

    The bank cells are the tallest part on the board (15.5 mm, CDE DGH L1 = L + alpha) but
    they sit under a relief pocket in the lid rather than setting the cavity: raising the
    whole cavity for them would sink the BNC's barrel 1.8 mm further below the lid, and the
    BNC is already the marginal mating problem on this box (README.md, "What the BNC still
    needs"). So the flat-lid bound is the tallest part NOT under a relief -- the BNC -- and
    the relieved parts are checked against the pocket ceiling instead (both here, and in
    the produced solid by test_every_part_clears_the_seated_lid).
    """
    from enclosure.gen_enclosure import (
        BANK_CELL_FOOTPRINT, BANK_CELL_H_MM, BANK_RELIEF_DEPTH_MM, LID_CLEARANCE_MM,
        LID_DISH_FLOOR_MM, PART_HEIGHTS_MM,
    )

    board_top = BOSS_H_MM + BOARD_THICKNESS_MM
    flat = {fp: hgt for fp, (hgt, _s) in PART_HEIGHTS_MM.items() if fp != BANK_CELL_FOOTPRINT}
    binding = max(flat, key=flat.get)
    assert binding == "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
    assert INNER_H_MM == pytest.approx(board_top + flat[binding] + LID_CLEARANCE_MM, abs=1e-9)
    # The relieved part clears its pocket by the same rule, and the pocket leaves at least
    # the dish floor's own 1.0 mm of lid.
    assert PART_HEIGHTS_MM[BANK_CELL_FOOTPRINT][0] == BANK_CELL_H_MM
    assert INNER_H_MM + BANK_RELIEF_DEPTH_MM == pytest.approx(
        board_top + BANK_CELL_H_MM + LID_CLEARANCE_MM, abs=1e-9)
    assert WALL_MM - BANK_RELIEF_DEPTH_MM >= LID_DISH_FLOOR_MM - 1e-9


@pytest.mark.committed_board
def test_every_part_clears_the_seated_lid():
    """The produced solid, not the arithmetic: every placed part, as a block of its own
    courtyard (a cylinder for the round bank cells) standing its surveyed height plus
    LID_CLEARANCE_MM above the board, must find no lid material above the lid's underside.
    The plungers' sockets hang below the underside by design and have their own tests;
    this one is about the lid plate, its relief pocket and its openings."""
    from hardware.gen.kicad_pcb import (
        _child_at, _find_balanced, _REF_PROP_RE, _split_children, place_point,
    )
    from hardware.gen.gen_tilt_pcb import local_courtyard
    from enclosure.gen_enclosure import (
        BANK_CELL_CENTRE_LOCAL_MM, BANK_CELL_D_MAX_MM, BANK_CELL_FOOTPRINT, BOARD_PATH,
        LID_CLEARANCE_MM, PART_HEIGHTS_MM, board_to_part,
    )

    # Lid frame: z = 0 is its underside; the board's top face is this far below it.
    board_top = -(INNER_H_MM - BOSS_H_MM - BOARD_THICKNESS_MM)
    lid = build_lid()

    text = BOARD_PATH.read_text()
    fouled = []
    for m in re.finditer(r'\(footprint "([^"]+)"', text):
        fp = m.group(1)
        block = _find_balanced(text, m.start())
        children = _split_children(block)
        ref = next(_REF_PROP_RE.match(c).group(1) for c in children if _REF_PROP_RE.match(c))
        fx, fy, rot = _child_at(next(c for c in children if c.startswith("(at ")))
        top = board_top + PART_HEIGHTS_MM[fp][0] + LID_CLEARANCE_MM
        if top <= 0.0:
            continue  # cannot reach the underside at all
        if fp == BANK_CELL_FOOTPRINT:
            cx, cy = board_to_part(*place_point(fx, fy, rot, *BANK_CELL_CENTRE_LOCAL_MM))
            with build123d.BuildPart() as env:
                with build123d.Locations((cx, cy, 0.0)):
                    build123d.Cylinder(BANK_CELL_D_MAX_MM / 2, top,
                                       align=(build123d.Align.CENTER, build123d.Align.CENTER,
                                              build123d.Align.MIN))
            env = env.part
        else:
            lib, mod = fp.split(":", 1)
            x0, y0, x1, y1 = local_courtyard(lib, mod)
            pts = [board_to_part(*place_point(fx, fy, rot, a, b))
                   for a in (x0, x1) for b in (y0, y1)]
            env = _slab(min(p[0] for p in pts), max(p[0] for p in pts),
                        min(p[1] for p in pts), max(p[1] for p in pts), 0.0, top)
        # Only the part's envelope ABOVE the lid's underside (z >= 0): below it hang
        # the plungers' sockets (tests/test_lid_fastening.py).
        v = shape_volume(lid.intersect(env))
        if v > 1e-6:
            fouled.append(f"{ref} ({fp}): {v:.3f} mm^3 of lid within {LID_CLEARANCE_MM} mm")
    assert not fouled, "parts that do not clear the seated lid:\n  " + "\n  ".join(fouled)


# ---------------------------------------------------------------------------------------
# The board going IN (fit check against the final board, 2026-12-12). The tests above look at
# the lid; until these two, nothing checked that the board drops into the base, or looked
# underneath it.
# ---------------------------------------------------------------------------------------


def test_the_board_drops_into_the_base_with_side_clearance():
    """The produced solid: a board BOARD_SIDE_GAP_MM oversize on every side must pass from the
    open top down to its seat on the bosses. The cavity used to be the board's own 96 x 66 mm,
    so any positive tolerance, or a stub left by the break-away rails, jammed it."""
    from enclosure.gen_enclosure import BOARD_SIDE_GAP_MM

    # Half a millimetre: PCBWay's routed outline +-0.2, Form 4B +-0.1, rail stubs ~0.2.
    assert BOARD_SIDE_GAP_MM >= 0.5
    w, h = BOARD_OUTLINE_MM
    g = BOARD_SIDE_GAP_MM - 0.01
    seat = WALL_MM + BOSS_H_MM
    base = build_base()
    column = _slab(-w / 2 - g, w / 2 + g, -h / 2 - g, h / 2 + g, seat + 0.01, WALL_MM + INNER_H_MM)
    assert shape_volume(base.intersect(column)) == pytest.approx(0.0, abs=1e-6)
    # Control: the check sees the wall just past the gap.
    past = _slab(-w / 2 - g - 0.1, w / 2 + g + 0.1, -10, 10, seat + 0.01, seat + 1.0)
    assert shape_volume(base.intersect(past)) > 0.1


@pytest.mark.committed_board
def test_no_lead_or_solder_joint_lands_on_the_base():
    """Every plated through-hole pad on the committed board, read with kicad_pcb.py's own
    parser (not the generator's), as a cylinder of the pad's size plus a print tolerance reaching LEAD_MAX_MM
    below the board, must miss the produced base: SW2 and an averaging film capacitor used to
    have a lead over a boss, which holds the board off it. LEAD_MAX_MM is the longest lead on
    the board, the BNC's 4.50 mm (Amphenol 112404 drawing, see PART_HEIGHTS_MM)."""
    from enclosure.gen_enclosure import BOARD_PATH, board_to_part
    from hardware.gen.kicad_pcb import _child_at, _find_balanced, _split_children, place_point

    LEAD_MAX_MM = 4.5
    text = BOARD_PATH.read_text()
    base = build_base()
    seat = WALL_MM + BOSS_H_MM
    seen, fouled = 0, []
    for m in re.finditer(r'\(footprint "([^"]+)"', text):
        children = _split_children(_find_balanced(text, m.start()))
        fx, fy, rot = _child_at(next(c for c in children if c.startswith("(at ")))
        for c in children:
            if not re.match(r'\(pad "[^"]*" thru_hole', c):
                continue
            seen += 1
            lx, ly = map(float, re.search(r"\(at ([-\d.]+) ([-\d.]+)", c).groups())
            size = max(map(float, re.search(r"\(size ([\d.]+) ([\d.]+)\)", c).groups()))
            x, y = board_to_part(*place_point(fx, fy, rot, lx, ly))
            with build123d.BuildPart() as lead:
                with build123d.Locations((x, y, seat - LEAD_MAX_MM)):
                    build123d.Cylinder(size / 2 + FORM4B_PRINT_TOLERANCE_MM, LEAD_MAX_MM,
                                       align=(build123d.Align.CENTER, build123d.Align.CENTER,
                                              build123d.Align.MIN))
            v = shape_volume(base.intersect(lead.part))
            if v > 1e-6:
                fouled.append(f"{m.group(1)} pad at board ({x + 48:.2f}, {33 - y:.2f}): {v:.2f} mm^3")
    assert seen >= 40, f"only {seen} through-hole pads found -- a parser failure"
    assert not fouled, "leads that land on the base:\n  " + "\n  ".join(fouled)


@pytest.mark.committed_board
def test_boss_reliefs_leave_the_insert_its_wall_and_the_sensor_boss_whole():
    """A relief may not eat the resin round the brass insert (Tappex 002M2: 1.35 mm minimum
    wall), and the boss under the accelerometer, the one in the clamp load path, has none."""
    from enclosure.gen_enclosure import BUSHING_D_MM, boss_reliefs

    reliefs = boss_reliefs()
    assert reliefs, "the committed board has leads over bosses; no relief was cut"
    for x, y, r in reliefs:
        for bx, by in BOLT_XY_MM:
            wall = math.dist((x, y), (bx, by)) - r - BUSHING_D_MM / 2
            assert wall >= 1.35, f"relief at ({x:.2f}, {y:.2f}) leaves {wall:.2f} mm round an insert"
        assert math.dist((x, y), ACC_XY_MM) > r + BOSS_D_MM / 2, "a relief cuts the sensor boss"


# ---------------------------------------------------------------------------------------
# The NP-F plate (spec Sec.7). Adafruit 2089 on a wing of the base's +X wall; see
# PLATE_FACE's own comment for why that face and not the lid top.
# ---------------------------------------------------------------------------------------


def _lid_top_z() -> float:
    return WALL_MM + INNER_H_MM + WALL_MM


@pytest.mark.committed_board
def test_npf_plate_mount_does_not_cover_any_lid_opening():
    """Spec Sec.7: the plate must not cover or block J3 (now J2, the BNC), SW1, SW2, RV1 or
    any indicator. Every lid opening's access column -- its dish (or its bore, where it has
    no dish), from the lid's top face straight up past the top of everything -- must miss
    the wing, the plate and the largest pack's keep-clear volume, all three as produced
    solids."""
    from enclosure.gen_enclosure import (
        board_to_part, build_npf_plate_mount, lid_opening_features, npf_keepout,
    )

    obstacles = [("wing", build_npf_plate_mount()), ("plate + NP-F970", npf_keepout())]
    z0 = _lid_top_z()
    z1 = max(o.bounding_box().max.Z for _n, o in obstacles) + 10.0
    hits = []
    for opening, (bx, by, _ang) in lid_opening_features():
        px, py = board_to_part(bx, by)
        reach = max(opening.dish_d, opening.bore_l, opening.bore_w) / 2
        with build123d.BuildPart() as col:
            with build123d.Locations((px, py, z0)):
                build123d.Cylinder(reach, z1 - z0, align=(build123d.Align.CENTER,
                                   build123d.Align.CENTER, build123d.Align.MIN))
        for name, solid in obstacles:
            v = shape_volume(solid.intersect(col.part))
            if v > 1e-6:
                hits.append(f"{opening.purpose}: {v:.2f} mm^3 of {name} over it")
    assert not hits, "the plate mount covers lid openings:\n  " + "\n  ".join(hits)


def test_npf_plate_is_not_on_the_chair_mounting_face():
    """The base's underside (z = 0) bolts to the chair bracket, whose extent the repository
    does not know (spec Sec.7.3 leaves the bracket to the owner; README.md, "The bolted
    joint, resolved"). So the only thing the repository can promise is that no part of the
    plate, its wing or the largest pack reaches the chair face's plane -- and that the
    plate is on a side face, not the underside."""
    from enclosure.gen_enclosure import PLATE_FACE, build_npf_plate_mount, npf_keepout

    assert PLATE_FACE in ("+X", "-X", "+Y", "-Y", "+Z"), PLATE_FACE
    assert PLATE_FACE != "-Z"
    assert build_npf_plate_mount().bounding_box().min.Z >= -1e-9, (
        "the plate wing reaches below the chair-mounting face"
    )
    keep = npf_keepout().bounding_box()
    assert keep.min.Z > 0.0, (
        f"the plate/pack keep-clear volume reaches z={keep.min.Z:.2f}, at or below the chair "
        f"face -- the largest pack would meet the bracket"
    )


def test_the_pack_envelope_is_the_largest_published_np_f970():
    """PACK_ENVELOPE_MAX_MM is the max across the sources read, per axis -- not one vendor's
    nominal -- and the keep-clear volume holds it standing off the plate."""
    from enclosure.gen_enclosure import (
        PACK_ENVELOPE_MAX_MM, PLATE_ENVELOPE_MM, PLATE_L_MM, PLATE_T_MM, PLATE_W_MM,
        npf_keepout,
    )

    length, width, height = PACK_ENVELOPE_MAX_MM
    assert (length, width, height) == (70.8, 39.3, 60.0)
    assert PLATE_ENVELOPE_MM == max(PLATE_W_MM, PLATE_L_MM)
    assert max(length, width) <= PLATE_ENVELOPE_MM
    bb = npf_keepout().bounding_box()
    assert bb.size.X == pytest.approx(PLATE_T_MM + height, abs=1e-6)
    assert bb.size.Y == pytest.approx(PLATE_ENVELOPE_MM, abs=1e-6)
    assert bb.size.Z == pytest.approx(PLATE_ENVELOPE_MM, abs=1e-6)


def test_the_plate_holes_are_on_the_published_pattern_and_blind():
    """Four holes on the 66 x 69 mm pattern Adafruit publishes. Each is OPEN from the wing's
    outer face to the end of its tail bore -- so the longest screw the length rule allows
    fits -- and CLOSED behind that by a resin floor, so no screw, however long, can come out
    of the wing's inner face. Each nut slot is open from its hole to the wing's own edge, so
    a nut can be slid in with the base finished."""
    from enclosure.gen_enclosure import (
        NUT_M3_E_MM, PLATE_ENVELOPE_MM, PLATE_HOLE_PITCH_MM, PLATE_HOLES,
        PLATE_INNER_FLOOR_MM, PLATE_NUT_SLOT_DEPTH_MM, PLATE_NUT_SLOT_W_MM,
        PLATE_OUTER_WEB_MM, PLATE_SCREW_CLEARANCE_D_MM, PLATE_SCREW_GRIP_MAX_MM,
        PLATE_WING_T_MM, build_npf_plate_mount,
    )

    ys = sorted({round(y, 6) for y, _z in PLATE_HOLES})
    zs = sorted({round(z, 6) for _y, z in PLATE_HOLES})
    assert len(PLATE_HOLES) == 4 and len(ys) == 2 and len(zs) == 2
    assert sorted([ys[1] - ys[0], zs[1] - zs[0]]) == sorted(PLATE_HOLE_PITCH_MM)
    wing = build_npf_plate_mount()
    xb = CAVITY_MM[0] / 2 + WALL_MM + PLATE_WING_T_MM

    def rod(x0, x1, y, z, r):
        with build123d.BuildPart() as p:
            with build123d.Locations(build123d.Location(((x0 + x1) / 2, y, z), (0, 90, 0))):
                build123d.Cylinder(r, x1 - x0)
        return p.part

    for y, z in PLATE_HOLES:
        bore = rod(xb - PLATE_SCREW_GRIP_MAX_MM + 0.01, xb + 1.0, y, z,
                   PLATE_SCREW_CLEARANCE_D_MM / 2 - 0.05)
        assert shape_volume(wing.intersect(bore)) == pytest.approx(0.0, abs=1e-6), (
            f"hole at (y={y}, z={z}) is not open to the end of its tail bore"
        )
        floor = rod(xb - PLATE_SCREW_GRIP_MAX_MM - PLATE_INNER_FLOOR_MM + 0.05,
                    xb - PLATE_SCREW_GRIP_MAX_MM - 0.05, y, z, 1.0)
        assert shape_volume(wing.intersect(floor)) == pytest.approx(floor.volume, rel=1e-6), (
            f"hole at (y={y}, z={z}) has no resin floor -- a long screw comes out inside"
        )
        s = 1.0 if y > 0 else -1.0
        x_in = xb - PLATE_OUTER_WEB_MM
        lane = _slab(x_in - PLATE_NUT_SLOT_DEPTH_MM + 0.05, x_in - 0.05,
                     min(y - s * NUT_M3_E_MM / 2, s * (PLATE_ENVELOPE_MM / 2 + 1.0)),
                     max(y - s * NUT_M3_E_MM / 2, s * (PLATE_ENVELOPE_MM / 2 + 1.0)),
                     z - PLATE_NUT_SLOT_W_MM / 2 + 0.05, z + PLATE_NUT_SLOT_W_MM / 2 - 0.05)
        assert shape_volume(wing.intersect(lane)) == pytest.approx(0.0, abs=1e-6), (
            f"the nut slot at (y={y}, z={z}) is not open from the hole to the wing's edge"
        )


@pytest.mark.committed_board
def test_the_lid_lifts_off_with_the_plate_bolted_on():
    """Fix round 1. The first version's nuts and screw tails stood on the wing's inner face,
    over the lid's +X rim: the lid could not come off until the plate's lower screws did.
    The seated lid's whole plan footprint, swept straight up from where it sits, must miss
    every piece of fastener hardware -- the nuts, and every screw at the LONGEST length the
    length rule allows -- and that hardware must fit the wing it is in."""
    from enclosure.gen_enclosure import build_npf_plate_mount, plate_fastener_hardware

    w, h = CAVITY_MM
    ow, oh = w + 2 * WALL_MM, h + 2 * WALL_MM
    column = _slab(-ow / 2, ow / 2, -oh / 2, oh / 2, WALL_MM + INNER_H_MM, 1000.0)
    wing = build_npf_plate_mount()
    hardware = plate_fastener_hardware()
    assert len(hardware) == 8
    for part in hardware:
        bb = part.bounding_box()
        assert shape_volume(column.intersect(part)) == pytest.approx(0.0, abs=1e-9), (
            f"fastener hardware at x {bb.min.X:.2f}..{bb.max.X:.2f} stands in the lid's "
            f"lift-off column (x <= {ow / 2})"
        )
        assert shape_volume(wing.intersect(part)) == pytest.approx(0.0, abs=1e-6), (
            f"fastener hardware at x {bb.min.X:.2f}..{bb.max.X:.2f} does not fit the wing"
        )


@pytest.mark.committed_board
def test_pack_insertion_loads_the_base_not_the_lid():
    """Spec Sec.7: pack insertion must not disturb the lid's clamping force. The plate
    is fastened to the BASE, and the seated lid must not touch the wing anywhere -- so a
    pack pushed onto the plate has no load path into the lid at all."""
    from enclosure.gen_enclosure import build_npf_plate_mount

    seated_lid = build_lid().moved(build123d.Location((0, 0, WALL_MM + INNER_H_MM)))
    wing = build_npf_plate_mount()
    assert shape_volume(seated_lid.intersect(wing)) == pytest.approx(0.0, abs=1e-9)
    # ...and not even face-to-face: the wing stands off the lid's edge by a printed gap.
    lid_bb = seated_lid.bounding_box()
    wing_above = wing.intersect(_slab(-500, 500, -500, 500, WALL_MM + INNER_H_MM + 0.01, 500))
    gap = build123d.Compound(list(wing_above)).bounding_box().min.X - lid_bb.max.X
    assert gap >= 2 * FORM4B_PRINT_TOLERANCE_MM - 1e-9, (
        f"the wing is {gap:.3f} mm from the lid's edge -- a print-tolerance rub would let a "
        f"pack push on the lid"
    )


# ---------------------------------------------------------------------------------------
# The pack lead's entry. J1 (the JST-PH side-entry header) faces the board edge, and its
# mated PHR-2 housing reaches past that edge into the wall (JST ePH catalogue, "(9.6)" from
# the pad row), so the lead enters in front of J1 -- not anywhere the generator likes.
# ---------------------------------------------------------------------------------------


@pytest.mark.committed_board
def test_cable_entry_has_strain_relief():
    """The plate lead is the box's only external conductor besides the BNC. It enters through
    an aperture the PHR-2 housing passes, and outside the wall it lies on a SADDLE with a
    cable-tie tunnel under it -- not a bare hole -- so a tug on the lead loads the saddle,
    not J1's solder joints."""
    from enclosure.gen_enclosure import (
        CABLE_ENTRY_D_MM, PACK_APERTURE_H_MM, PACK_SADDLE_L_MM, PHR2_H_MM, PHR2_W_MM,
        TIE_T_MM, TIE_W_MM, board_to_part, pack_entry_board_xy, pack_saddle_frame,
    )

    base = build_base()
    w, h = CAVITY_MM
    oh = h + 2 * WALL_MM
    floor_z = WALL_MM + BOSS_H_MM + BOARD_THICKNESS_MM
    ex, ey = board_to_part(*pack_entry_board_xy())
    s = 1.0 if ey > 0 else -1.0
    inner, outer = s * h / 2, s * oh / 2

    def solid_in(x0, x1, ya, yb, z0, z1):
        return shape_volume(base.intersect(_slab(x0, x1, min(ya, yb), max(ya, yb), z0, z1)))

    # 1. The housing passes the wall: a PHR-2 section, through the full wall, is open.
    assert solid_in(ex - PHR2_W_MM / 2, ex + PHR2_W_MM / 2, inner - 0.5, outer + 0.01,
                    floor_z + 0.01, floor_z + PHR2_H_MM) == pytest.approx(0.0, abs=1e-6)
    # ...and the aperture is no bigger than the entry it is: wall stands just above it.
    assert solid_in(ex - 1, ex + 1, inner + 0.1 * s, outer - 0.1 * s,
                    floor_z + PACK_APERTURE_H_MM + 0.2, floor_z + PACK_APERTURE_H_MM + 1.0) > 0
    assert CABLE_ENTRY_D_MM >= PHR2_W_MM
    # 2. A saddle stands outside the wall under the lead: material below the channel floor.
    y_out = outer + s * PACK_SADDLE_L_MM
    assert solid_in(ex - 1, ex + 1, outer + 0.1 * s, y_out - 0.1 * s,
                    floor_z - 1.0, floor_z - 0.1) > 0, "no saddle under the lead: a bare hole"
    # 3. A cable-tie tunnel runs right through it, across the lead, under a skin.
    t = pack_saddle_frame()
    assert solid_in(t["x0"] - 1, t["x1"] + 1, t["tunnel_y0"] + 0.05 * s,
                    t["tunnel_y1"] - 0.05 * s, t["tunnel_z0"] + 0.05,
                    t["tunnel_z1"] - 0.05) == pytest.approx(0.0, abs=1e-6), (
        "the tie tunnel is blocked"
    )
    assert abs(t["tunnel_y1"] - t["tunnel_y0"]) >= TIE_W_MM
    assert t["tunnel_z1"] - t["tunnel_z0"] >= TIE_T_MM
    assert solid_in(ex - 1, ex + 1, t["tunnel_y0"], t["tunnel_y1"],
                    t["tunnel_z1"] + 0.05, floor_z - 0.05) > 0, (
        "no skin between the tie tunnel and the lead: the tie would cut into nothing"
    )


@pytest.mark.committed_board
def test_the_plate_lead_reaches_the_cable_entry():
    """215 mm of lead (Adafruit 2089) must get from the plate to J1. The lead's exit point
    on the plate is not published, but the plate fits its 66 x 69 pattern in four
    rotations, so at assembly its exit can always be put in the quadrant of the plate
    nearest the entry. Worst point of that quadrant, routed square (Manhattan) around the
    wing's edge, plus the length inside the wall to J1's contacts, must fit -- a necessary
    check, not a sufficient one; README.md records it as a first-article fit."""
    from enclosure.gen_enclosure import (
        PACK_SADDLE_L_MM, PHR2_L_MM, PLATE_ENVELOPE_MM, PLATE_LEAD_L_MM, PLATE_T_MM,
        PLATE_WING_T_MM, board_to_part, npf_keepout, pack_entry_board_xy,
    )

    w, h = CAVITY_MM
    ow, oh = w + 2 * WALL_MM, h + 2 * WALL_MM
    ex, ey = board_to_part(*pack_entry_board_xy())
    s = 1.0 if ey > 0 else -1.0
    entry = (ex, s * (oh / 2 + PACK_SADDLE_L_MM), WALL_MM + BOSS_H_MM + BOARD_THICKNESS_MM)
    keep = npf_keepout().bounding_box()
    zc = (keep.min.Z + keep.max.Z) / 2
    x_face = ow / 2 + PLATE_WING_T_MM + PLATE_T_MM
    # Nearest quadrant: the half of the plate on the entry's side, the lower half.
    far = (x_face, 0.0, zc)
    edge = s * PLATE_ENVELOPE_MM / 2          # round the wing's edge
    route = (abs(edge - entry[1]) + abs(far[0] - entry[0]) + abs(far[1] - edge)
             + abs(far[2] - entry[2]))
    inside = PACK_SADDLE_L_MM + WALL_MM + PHR2_L_MM
    assert route + inside <= PLATE_LEAD_L_MM, (
        f"{route:.1f} mm outside + {inside:.1f} mm inside > {PLATE_LEAD_L_MM} mm of lead"
    )


@pytest.mark.committed_board
def test_board_thickness_matches_the_real_pcb():
    # BOARD_THICKNESS_MM sets how deep the plungers' sockets are (a silent drift here would
    # move their pins off the middle of their travel) -- read back against
    # the committed hardware/tilt/tilt.kicad_pcb rather than trusted as a bare literal,
    # the same "verify the artifact" discipline the rest of this project runs on. Anchored
    # specifically on the `(general (thickness ...))` block: the file has 670+ other
    # `(thickness ...)` occurrences (per-layer copper/mask thickness, text stroke width),
    # so a looser regex would risk matching the wrong one.
    pcb_text = (REPO_ROOT / "hardware/tilt/tilt.kicad_pcb").read_text()
    m = re.search(r"\(general\s*\(thickness\s+([\d.]+)\)", pcb_text)
    assert m, "no (general (thickness ...)) field found in the committed board file"
    assert float(m.group(1)) == BOARD_THICKNESS_MM


# ---------------------------------------------------------------------------------------
# Task 12c fix round 1: BOSS_D_MM (this module) and hardware/gen/gen_tilt_pcb.py's own
# SENSOR_SHELF_Y0_MM are two independent constants, in two different subsystems, that
# happen to describe the same physical boundary -- how far the captive-bolt boss under the
# sensor reaches toward the sensor-sheet parts that generator starts packing at
# SENSOR_SHELF_Y0_MM. Their margin narrowed from 2.0mm (Task 12b, BOSS_D_MM=10.0) to 1.25mm
# this round (BOSS_D_MM=11.5) with nothing but a prose comment in each file keeping them
# apart -- and one of those comments had already gone stale once before (see
# enclosure/README.md's "Also fixed: the stale footnote"). BOSS_D_MM stays here rather than
# moving to wl_xtilt.geometry (see its own comment, and wl_xtilt/geometry.py's, for why) --
# this is a coupling CHECK between two already-existing constants, not a relocation of
# either one.
# ---------------------------------------------------------------------------------------


def test_sensor_shelf_start_still_clears_the_grown_boss():
    """hardware/gen/gen_tilt_pcb.py's SENSOR_SHELF_Y0_MM and this module's BOSS_D_MM are
    set independently but describe the same physical boundary in board Y: how far the
    captive-bolt boss (centred at ACC_XY_MM, this generator's own feature) reaches toward
    the sensor-sheet parts the other generator starts packing at SENSOR_SHELF_Y0_MM. Fails
    the moment BOSS_D_MM grows enough -- alone, or together with some future change to
    SENSOR_SHELF_Y0_MM -- to erase that margin, rather than relying on a human noticing a
    comment has gone stale (this project's own recurring failure mode: the "2.8mm" footnote
    this same margin already had, fixed once, see enclosure/README.md).
    """
    from hardware.gen.gen_tilt_pcb import SENSOR_SHELF_Y0_MM

    boss_reach_y = ACC_XY_MM[1] + BOSS_D_MM / 2
    assert SENSOR_SHELF_Y0_MM > boss_reach_y, (
        f"the sensor shelf starts packing components at y={SENSOR_SHELF_Y0_MM}mm, which no "
        f"longer clears the boss's own reach to y={boss_reach_y}mm -- BOSS_D_MM and "
        f"SENSOR_SHELF_Y0_MM have drifted into each other"
    )


@pytest.mark.committed_board
def test_every_lid_opening_is_cut_through_at_its_own_part():
    """Each panel penetration must be OPEN, and open above the part FEATURE it serves.

    Reads the produced lid and the live board independently: the probe is positioned from
    the committed `.kicad_pcb` placement plus the footprint's own feature offset (see
    test_lid_openings_sit_over_the_part_feature_they_serve), so a lid drawn from stale
    coordinates fails here rather than being discovered against a printed part.

    Probes EVERY instance of a multi-instance footprint (all three light-pipe bores), and for
    the slide switch's slot, both ends of the actuator's 2.5 mm travel -- a slot that opens
    over one switch position and not the other is a switch that can be turned on and not
    off.
    """
    from enclosure.gen_enclosure import board_to_part, lid_opening_features

    lid = build_lid()
    blocked = []
    for opening, (bx, by, ang) in lid_opening_features():
        # Board-frame ends of the slot's centre segment (a point for a round bore), each
        # mapped to the part frame on its own -- no angle convention to get wrong.
        half = (opening.bore_l - opening.bore_w) / 2
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for k in (-1.0, 0.0, 1.0) if half > 0 else (0.0,):
            cx, cy = board_to_part(bx + k * half * ux, by + k * half * uy)
            with build123d.BuildPart() as rod:
                with build123d.Locations((cx, cy, -1.0)):
                    build123d.Cylinder(
                        opening.bore_w / 2 - 0.01, WALL_MM + 2.0,
                        align=(build123d.Align.CENTER, build123d.Align.CENTER,
                               build123d.Align.MIN),
                    )
            left = shape_volume(lid.intersect(rod.part))
            if left > 1e-6:
                blocked.append(f"{opening.purpose} at ({cx:.2f}, {cy:.2f}): {left:.3f} mm^3")
    assert not blocked, "lid openings not cut through:\n  " + "\n  ".join(blocked)


def test_lid_openings_sit_over_the_part_feature_they_serve():
    """An opening is centred on what a finger, tool or eye actually meets -- the button's
    plunger, the trimmer's screw, the slide switch's actuator -- not on the footprint's
    origin, which for three of these parts is pad 1.

    Found at NP-F Task 7: every opening had been cut at the footprint ORIGIN. For the 6 mm
    tactile switch that is 3.94 mm from its plunger (Ø10 bore, so the plunger was half
    under the lid); for the 3296W, 1.49 mm from its screw; for the EG1218, 2.50 mm from its
    actuator. Each offset here is checked against the footprint file's own fabrication
    drawing: its F.Fab circle where it draws one (BNC body, plunger, trimmer screw),
    otherwise the centre of its F.Fab outline (the LED body; the EG1218 body, whose
    actuator is centred on it at mid-travel -- E-Switch P040040 Rev C).
    """
    from hardware.gen.kicad_pcb import _COORD_RE, _child_tag, _split_children, extract_footprint

    for opening in LID_OPENINGS:
        lib, mod = opening.footprint_id.split(":", 1)
        fab_circles, xs, ys = [], [], []
        for child in _split_children(extract_footprint(lib, mod)):
            if '"F.Fab"' not in child:
                continue
            tag = _child_tag(child)
            if tag == "fp_circle":
                c = re.search(r"\(center ([-\d.]+) ([-\d.]+)\)", child)
                fab_circles.append((float(c.group(1)), float(c.group(2))))
            if tag in ("fp_line", "fp_rect", "fp_poly", "fp_arc"):
                for m in _COORD_RE.finditer(child):
                    xs.append(float(m.group(1)))
                    ys.append(float(m.group(2)))
        if fab_circles:
            assert len(fab_circles) == 1, f"{mod}: more than one F.Fab circle"
            want = fab_circles[0]
        else:
            want = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        assert opening.feature_xy == pytest.approx(want, abs=0.01), (
            f"{opening.purpose}: opening centred at {opening.feature_xy} in the footprint's "
            f"frame, but its own drawing puts the feature at {want}"
        )


def test_board_to_part_handles_footprint_rotation_like_kicad():
    """The opening's feature offset is rotated with the part exactly as KiCad rotates pads
    (hardware/gen/kicad_pcb.place_point(), itself verified against kicad-cli). All parts with
    openings are unrotated on today's board, so nothing else would catch a wrong sign."""
    from hardware.gen.kicad_pcb import place_point
    from enclosure.gen_enclosure import _place_point

    for rot in (0.0, 90.0, 180.0, 270.0, 30.0):
        assert _place_point(10.0, 20.0, rot, 3.25, 2.25) == pytest.approx(
            place_point(10.0, 20.0, rot, 3.25, 2.25), abs=1e-9)


def test_board_to_part_keeps_the_board_right_way_up():
    """KiCad's board frame is y-DOWN (hardware/gen/kicad_pcb.place_point()'s docstring), and
    this enclosure's frame is z-up, right-handed: seen from above, a board point with a
    LARGER KiCad y is further toward -Y. So the map must be (x - w/2, h/2 - y), the same as
    KiCad's own 3-D export, (x, -y), up to the board-centre shift.

    Until the fix that added this test the map was (x - w/2, y - h/2) -- the enclosure was
    the board's MIRROR IMAGE in Y, from Task 12 on. Every self-consistency test passed,
    because each read the board through the same mirrored map. The bolt pattern (y 18 and
    52 on a 66 mm board) is not symmetric about the centre line, so the printed bosses would
    have missed the board's holes (H1's mirror is 4 mm from H2), and the boss and clamp
    meant for U5 would have met the board 30 mm away from it.
    """
    from enclosure.gen_enclosure import board_to_part

    w, h = BOARD_OUTLINE_MM
    ox, oy = board_to_part(0.0, 0.0)
    for x, y in [(24.0, 18.0), (78.0, 52.0), (96.0, 66.0), (5.28, 64.37)]:
        px, py = board_to_part(x, y)
        assert (px - ox, py - oy) == pytest.approx((x, -y), abs=1e-12)
    assert board_to_part(w / 2, h / 2) == pytest.approx((0.0, 0.0), abs=1e-12)


@pytest.mark.committed_board
@pytest.mark.skipif(shutil.which("kicad-cli") is None, reason="kicad-cli not installed")
def test_bosses_land_on_the_holes_in_kicads_own_3d_board(tmp_path):
    """The independent check: export the committed board's own 3-D body with kicad-cli
    (board only, no parts), and require that every boss centre, carried into KiCad's 3-D
    frame, sits in an open drilled hole -- and that its mirror image in Y does NOT. Nothing
    in this repository's own parsing is in that loop."""
    import subprocess

    from enclosure.gen_enclosure import BOARD_PATH, board_to_part

    out = tmp_path / "board.step"
    subprocess.run(
        ["kicad-cli", "pcb", "export", "step", "--no-components", "--board-only",
         "--force", "-o", str(out), str(BOARD_PATH)],
        check=True, capture_output=True,
    )
    board = build123d.import_step(str(out))
    bb = board.bounding_box()
    w, h = BOARD_OUTLINE_MM
    assert (bb.size.X, bb.size.Y) == pytest.approx((w, h), abs=0.01)
    # KiCad's own frame, re-centred: part (px, py) <-> 3-D (px + cx, py + cy).
    cx, cy = (bb.min.X + bb.max.X) / 2, (bb.min.Y + bb.max.Y) / 2
    zc = (bb.min.Z + bb.max.Z) / 2

    def material_at(px, py):
        with build123d.BuildPart() as probe:
            with build123d.Locations((px + cx, py + cy, zc)):
                build123d.Cylinder(0.5, 0.2)
        return shape_volume(board.intersect(probe.part))

    for x, y in boss_centres():
        px, py = board_to_part(x, y)
        assert material_at(px, py) == pytest.approx(0.0, abs=1e-9), (
            f"boss for board ({x}, {y}) lands on solid board in KiCad's own 3-D export"
        )
        assert material_at(px, -py) > 0.0, (
            f"the Y-mirror of the boss for ({x}, {y}) is also a hole -- the check cannot "
            f"tell the two frames apart"
        )


@pytest.mark.committed_board
def test_lid_openings_clear_the_tall_parts_next_to_them():
    """Re-pointed at NP-F Task 7 from the old pairs (BNC/trimmer, power switch/USB-CONNECTED
    LED), which the regenerated board no longer has. The property is the same one: an
    opening is for ONE part.

    1. No two bores merge: at least LID_DISH_FLOOR_MM (1.0 mm, the thinnest lid web this
       design already prints) of lid between any two -- a light pipe's press fit needs a
       whole hole, and the power switch's slot sits 5.33 mm from the gauge LEDs.
    2. No bore lies over the courtyard of ANOTHER opening's part (one hole over two served
       parts is the original failure this test exists for).
    3. No dish reaches another opening's bore -- a dish thins the lid round a light pipe and
       shortens its press fit.
    Positions are the committed board's, resolved by footprint, with each feature offset.
    """
    from hardware.gen.gen_tilt_pcb import local_courtyard
    from enclosure.gen_enclosure import (
        LID_DISH_FLOOR_MM, _place_point, board_placements, lid_opening_features,
    )

    def segment(op, bx, by, ang):
        half = (op.bore_l - op.bore_w) / 2
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        return (bx - half * ux, by - half * uy), (bx + half * ux, by + half * uy)

    def seg_dist(a, b, c, d):
        """Shortest distance between segments ab and cd (2-D)."""
        def pt_seg(p, s0, s1):
            vx, vy = s1[0] - s0[0], s1[1] - s0[1]
            L2 = vx * vx + vy * vy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - s0[0]) * vx + (p[1] - s0[1]) * vy) / L2))
            return math.hypot(p[0] - s0[0] - t * vx, p[1] - s0[1] - t * vy)
        return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))

    feats = [(op, (bx, by, ang)) for op, (bx, by, ang) in lid_opening_features()]
    problems = []
    for i, (op_a, fa) in enumerate(feats):
        sa = segment(op_a, *fa)
        for op_b, fb in feats[i + 1:]:
            sb = segment(op_b, *fb)
            web = seg_dist(*sa, *sb) - op_a.bore_w / 2 - op_b.bore_w / 2
            if web < LID_DISH_FLOOR_MM:
                problems.append(f"{op_a.purpose} / {op_b.purpose}: {web:.2f} mm web")
        for op_b, fb in feats:
            if op_b is op_a:
                continue
            if op_a.dish_d > 0:
                d = seg_dist((fa[0], fa[1]), (fa[0], fa[1]), *segment(op_b, *fb))
                if d < op_a.dish_d / 2 + op_b.bore_w / 2:
                    problems.append(f"{op_a.purpose}'s dish reaches {op_b.purpose}'s bore")
    for op_a, fa in feats:
        sa = segment(op_a, *fa)
        for op_b in LID_OPENINGS:
            if op_b.footprint_id == op_a.footprint_id:
                continue
            lib, mod = op_b.footprint_id.split(":", 1)
            x0, y0, x1, y1 = local_courtyard(lib, mod)
            for (px, py, rot) in board_placements(op_b.footprint_id, op_b.count):
                pts = [_place_point(px, py, rot, a, b) for a in (x0, x1) for b in (y0, y1)]
                bx0, bx1 = min(p[0] for p in pts), max(p[0] for p in pts)
                by0, by1 = min(p[1] for p in pts), max(p[1] for p in pts)
                # sample the bore's centre segment against the courtyard box
                for k in range(21):
                    t = k / 20
                    qx = sa[0][0] + t * (sa[1][0] - sa[0][0])
                    qy = sa[0][1] + t * (sa[1][1] - sa[0][1])
                    dx = max(bx0 - qx, 0.0, qx - bx1)
                    dy = max(by0 - qy, 0.0, qy - by1)
                    if math.hypot(dx, dy) < op_a.bore_w / 2:
                        problems.append(f"{op_a.purpose}'s bore lies over {mod}")
                        break
    assert not problems, "lid openings that serve more than one part:\n  " + "\n  ".join(
        sorted(set(problems)))


@pytest.mark.committed_board
def test_board_xy_agrees_with_board_xy_all():
    """The cross-check that keeps `board_xy()` worth keeping, now that Task 8b left it with
    zero callers of its own (`ruff` does not flag an unused top-level function and this repo
    has no dead-code linter, so a zero-caller parser had no CI signal at all -- it could stop
    matching this project's own `.kicad_pcb` format and nothing would notice until someone
    reached for it in exactly the ad hoc diagnostic session its docstring imagines).

    This is not a formality to keep a linter quiet -- `board_xy()` and `board_xy_all()` read
    the SAME committed file by two genuinely different routes, so their agreement is a real
    invariant, not a tautology. `board_xy()` locates its block by searching for the quoted
    REFERENCE DESIGNATOR (`f'"{ref}"'`), walks backward to the nearest preceding `(footprint`
    marker, and takes the first `(at ...)` in everything from there to the end of the file.
    `board_xy_all()` locates its block by searching for the quoted FOOTPRINT LIBRARY ID instead
    (`f'(footprint "{footprint_id}"'`), and bounds the block at BOTH ends -- start and the next
    `(footprint` marker -- before taking its own first `(at ...)`. Different key, different
    block-slicing: if the two ever disagree, one of them has drifted from what KiCad actually
    writes, not merely from each other.

    `J3` (the BNC) is the obvious part to check it against: a single-instance footprint
    (confirmed by `board_xy_all(..., 1)` elsewhere in this file), so there is exactly one
    designator and exactly one footprint block for the two routes to agree or disagree about.
    """
    bnc = "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
    # The BNC's designator is read from the current netlist, never typed: it was `J3` until
    # NP-F power (2026-12-06) removed the USB-C receptacle `J2`, and the BNC became `J2`.
    (bnc_ref,) = _netlist_footprint_designators(bnc)
    assert board_xy(bnc_ref) == board_xy_all(bnc, 1)[0]


_NETLIST_PATH = REPO_ROOT / "hardware/tilt/tilt.net"
#: `(ref ...)(value ...)(footprint ...)`, `\s+`-tolerant between tokens for the same reason
#: `hardware/gen/check_tilt_netlist.py`'s own `_COMP_REF_VALUE_RE` is (KiCad 10.0.5
#: pretty-prints a netlist's `(comp ...)` blocks across many lines) -- confirmed against
#: THIS file, not assumed: matches all 142 `(comp ...)` blocks in `hardware/tilt/tilt.net`
#: with none left over. Not imported from that module or from `tests/test_placement.py`
#: because neither already returns a footprint per reference: `check_tilt_netlist.py`'s
#: `parse_netlist()` is net-keyed pad connectivity and `parse_component_values()` stops at
#: `(value ...)`; `test_placement.py`'s own `_placed_footprints()` parses the same shape out
#: of the BOARD, not the netlist. This is one field further than the nearest existing parser,
#: not a second copy of one that already does this job.
_NETLIST_COMP_RE = re.compile(
    r'\(comp\s*\(ref\s+"([^"]+)"\)\s*\(value\s+"[^"]*"\)\s*\(footprint\s+"([^"]+)"\)'
)


def _netlist_footprint_designators(footprint_id: str) -> list[str]:
    """Every designator in the CURRENT `hardware/tilt/tilt.net` whose own `(footprint
    ...)` is `footprint_id` -- the board Task 9 is about to build, not the frozen one
    committed today.
    """
    text = _NETLIST_PATH.read_text()
    return [ref for ref, fp in _NETLIST_COMP_RE.findall(text) if fp == footprint_id]


def test_lid_openings_resolve_correctly_against_the_current_netlist():
    """The actual guard this task exists to install.

    Every other check in this file probes the FROZEN, deliberately stale committed board --
    which is exactly what let `D6`-`D10` look fine right up until someone diffed them against
    a regeneration (`hardware/tilt/floorplan.md`'s "same warning one level worse" note).
    `LID_OPENINGS` must also resolve correctly against `hardware/tilt/tilt.net`, the
    netlist Task 9 will actually build the next board from -- that is the property that
    makes this table's footprint choice correct for the board about to exist, not only for
    the one sitting in git today, and it is exactly what a designator-keyed table could not
    promise (`D6`, `D10` both "exist" in both files and resolve to the wrong part in one of
    them).
    """
    bad = []
    for opening in LID_OPENINGS:
        footprint_id, count, purpose = opening.footprint_id, opening.count, opening.purpose
        refs = _netlist_footprint_designators(footprint_id)
        if len(refs) != count:
            bad.append(
                f"{footprint_id} ({purpose}): expected {count} in the current netlist, "
                f"found {len(refs)} ({', '.join(refs) or 'none'})"
            )
    assert not bad, (
        "LID_OPENINGS entries that do not resolve correctly against the CURRENT netlist "
        "(hardware/tilt/tilt.net), i.e. the board Task 9 is about to produce:\n  "
        + "\n  ".join(bad)
    )


def test_liner_keepout_clears_the_bolt_boss():
    # The copper-foil liner is tied to AGND (spec Sec.4.1). Each bolt boss carries a
    # brass bushing that is bolted to the chair (spec Sec.7.2's load path). Foil
    # touching a bushing bonds AGND to the chair and destroys the float -- the exact
    # ground path gen_tilt_pcb.py:134-139 leaves the mounting holes unnetted to avoid.
    # That comment's premise ("nothing conductive for a grounded hole to bond to")
    # holds only while the shell is bare. This keep-out is what keeps it true.
    from enclosure.gen_enclosure import BOSS_D_MM, LINER_KEEPOUT_R_MM
    assert LINER_KEEPOUT_R_MM > BOSS_D_MM / 2, (
        "the liner keep-out must be larger than the boss it clears, or the foil "
        "can still reach the bushing"
    )
