"""Placement checks that run `gen_shook_pcb.py` and read WHAT IT PRODUCES.

WHY THIS FILE EXISTS, AND WHY IT IS NOT PART OF test_placement.py

`tests/test_placement.py` reads `hardware/shook/shook.kicad_pcb` -- the committed board.
That is the right thing for it to do: it exists to catch defects in the artifact that gets
fabricated. But it meant every assertion in it was about a file that Phase 3 regenerates
exactly once, in Task 9, and which for the whole of Phase 2 and most of Phase 3 still
predated Phase 2 entirely. Two of its tests carried `xfail(strict=True)` for precisely that
reason; Task 9 regenerated the board and removed both markers.

The consequence, found at Phase 3 Task 3b's review: **nothing in this repository exercised
the placement generator at all.** Task 3b re-balanced the floorplan regions, verified the
result by regenerating locally, and then -- correctly, because Phase 3 commits a regenerated
board exactly once -- reverted the board. Everything that verification established (142
components placed, zero unexpected collisions, `J2` on the board edge, the gauge LEDs in one
bar) was true, was checked, and left **nothing behind that could fail later**. Anyone editing
`gen_shook_pcb.py` before Task 9 would break it silently; only another manual regeneration
would notice.

That is this repository's own documented failure shape -- verification that happened once and
did not become a guard -- so this file closes it. Every test here runs the real
`gen_shook_pcb.main()` into a **temporary directory** and asserts against the board it writes.
None of them reads or writes `hardware/shook/shook.kicad_pcb`, so they say nothing about the
committed board and cannot be satisfied by it; equally, they did not go stale when Task 9
replaced it -- which is the property this file was built for, and it held: Task 9's
regeneration changed the committed artifact and not one assertion here.

HOW THE REDIRECTION WORKS, AND WHY THE GENERATOR DID NOT NEED CHANGING

`gen_shook_pcb.py` writes through exactly two module-level names -- `OUT` (the directory it
mkdirs) and `PCB_PATH` (the file it writes, stats and reads back) -- and `main()` looks both
up as globals at call time. Monkeypatching the pair redirects every write, including the
read-back `main()` does of its own output. No argument threading, no refactor, and nothing
about the generator's structure bent to suit a test. Verified by asserting below that the
committed board's bytes are untouched across the run, rather than assuming the redirection
was complete.
"""
import math
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen import gen_shook_pcb as gen  # noqa: E402
from hardware.gen.check_shook_netlist import DEFAULT_NET_PATH, parse_netlist  # noqa: E402
from wl_xshook.geometry import ACC_XY_MM, BOARD_OUTLINE_MM, BOLT_XY_MM  # noqa: E402

# test_netlist.py owns the ONE mechanism in this repo for "make hardware/shook/shook.net
# reflect the current schematic, or skip loudly if kicad-cli is absent" -- see its
# `_ensure_netlist()` docstring and the two fix rounds behind it. `main()` cannot run without
# that netlist, so this file reuses that function rather than growing a third copy of a thing
# that has already had to be corrected twice (test_bom.py reuses it for the same reason).
from test_netlist import _ensure_netlist  # noqa: E402

from test_placement import _placed_footprints  # noqa: E402

COMMITTED_BOARD = REPO_ROOT / "hardware/shook/shook.kicad_pcb"

#: Tolerance for "is this courtyard inside this region", in mm. Not a design allowance: a
#: part packed against its region's own edge has its courtyard corner re-derived as
#: `placed_x + local_courtyard_x0`, and that reproduces the edge to within one ulp rather
#: than exactly -- `C21` lands at x0 = 2.9999999999999996 against a region x0 of 3.0, and
#: `JP2` likewise in Y. Both are 4.4e-16mm out, which is 4.4e-13 NANOmetres. This is set far
#: above that and far below anything real: `lay()` rounds every placement to 3 decimals, so
#: the smallest genuine excursion this check can be asked to judge is 0.001mm, a thousand
#: times larger. A part actually escaping its region still fails.
EDGE_EPS_MM = 1e-6

#: Which region each sheet's parts belong to -- floorplan.md's own region table, stated once.
#: Keyed by SHEET rather than by designator on purpose: `sch.footprints` from each sheet's
#: `build()` enumerates that sheet's references itself, so this mapping never has to list a
#: designator and therefore cannot be invalidated by the renumbering Phase 2 did (floorplan.md:
#: "Do not trust a designator in this document without checking it against shook-bom.csv").
SHEET_REGION = {
    "frontend": "REGION_SENSOR",
    "detector": "REGION_DETECTOR",
    "indicators": "REGION_EXPFACE",
    "power": "REGION_POWER",
}


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    """Run the REAL `gen_shook_pcb.main()` into a temp dir; return everything it wrote.

    Module-scoped so the four sheet generators, the 229KB netlist parse and the 131-part
    pack are paid once for the whole file rather than once per test.

    `main()` returning 0 is itself a substantial assertion: it runs `self_check()` (every
    pairwise courtyard overlap, every off-board placement, and the two-sided check that the
    by-design `U5`/`H1` overlap is still present), the four per-region `y <= ceiling`
    asserts, `shelf_fill()`'s own `bottom <= 66.0` on every call, and the reservation-bounds
    asserts for the gauge-LED bar. The tests below then re-derive the invariants
    that matter from the written file, independently of whatever `main()` believed.
    """
    _ensure_netlist()
    before = COMMITTED_BOARD.read_bytes()

    out_dir = tmp_path_factory.mktemp("shook_pcb")
    pcb = out_dir / "shook.kicad_pcb"

    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(gen, "OUT", out_dir)
        mp.setattr(gen, "PCB_PATH", pcb)
        # PREVENT, before running, rather than only detecting afterwards. The byte-compare
        # below catches a second write path that bypasses PCB_PATH, but it can only report
        # the damage once done; this catches the ordinary mistake -- a rename that makes
        # `setattr` above miss its target -- while the committed board is still intact.
        assert gen.PCB_PATH.resolve() != COMMITTED_BOARD.resolve(), (
            "the generator is still pointed at the committed board after redirection; "
            "refusing to run it"
        )
        rc = gen.main()
    finally:
        mp.undo()

    assert rc == 0, f"gen_shook_pcb.main() returned {rc}, not 0"
    assert pcb.exists(), f"main() returned 0 but wrote no board at {pcb}"

    # The redirection is COMPLETE, not merely intended. If a future edit adds a second write
    # path that bypasses PCB_PATH, this is what says so -- before any test below has drawn a
    # conclusion from a run that quietly clobbered the committed artifact.
    assert COMMITTED_BOARD.read_bytes() == before, (
        "running the placement generator modified hardware/shook/shook.kicad_pcb. It is "
        "supposed to write only through OUT/PCB_PATH, which this fixture redirects; a "
        "second write path has been added. Phase 3 regenerates the committed board exactly "
        "once, in Task 9 -- see gen_shook_pcb.py's own module docstring."
    )

    text = pcb.read_text()
    return {
        "text": text,
        "placed": _placed_footprints(text),
        "by_ref": {f[0]: f for f in _placed_footprints(text)},
    }


@pytest.fixture(scope="module")
def sheet_of():
    """`{reference: sheet name}` for all 131 components (142 before NP-F power), from the sheet generators."""
    out = {}
    for name, mod in (
        ("power", gen._power), ("frontend", gen._frontend),
        ("detector", gen._detector), ("indicators", gen._indicators),
    ):
        sch, _refs = mod.build()
        for ref in sch.footprints:
            out[ref] = name
    return out


def test_the_generator_places_every_netlist_component(generated):
    """The defect this whole re-balance was blocking. `role_refs` not knowing a part exists
    makes `lay()` never get called on it, and the part is then silently absent from the board
    while still present in the netlist -- invisible to a count check against `footprints`."""
    declared = set(parse_netlist(DEFAULT_NET_PATH))
    placed = {ref for ref, *_ in generated["placed"]}
    missing = sorted(declared - placed)
    assert not missing, f"in the netlist but not placed by the generator: {missing}"

    holes = {f"H{i + 1}" for i in range(len(BOLT_XY_MM))}
    unexpected = sorted(placed - declared - holes)
    assert not unexpected, f"placed but in neither the netlist nor the mounting holes: {unexpected}"
    assert len(placed) == len(declared) + len(holes), (
        f"{len(placed)} references on the board against {len(declared)} netlist components "
        f"plus {len(holes)} mounting holes"
    )


def test_the_three_gauge_leds_are_one_bar(generated):
    """floorplan.md's "one panel cutout, one purpose." Resolved by VALUE, never by designator
    -- Phase 2's insertions renumbered the D-prefix, and this same group has been called
    `D6`-`D9` and `D7`-`D10` at different points in this project's history.

    THREE since the NP-F power change (2026-12-06): the fourth APT3216SGC on this bar was the
    charge-status LED, removed with the charger. The bar is now the gauge's three segments.

    BOTH axes, deliberately. A span check alone does not test contiguity: LEDs at
    (5,10), (10,20), (15,30) span 10mm in x and would pass it while being a diagonal
    scatter across 20mm of Y that no single cutout could expose."""
    leds = [(ref, x, y) for ref, _lm, x, y, _rot, value in generated["placed"]
            if value == "APT3216SGC"]
    assert len(leds) == 3, f"expected three gauge LEDs by value, found {[r for r, _, _ in leds]}"

    ys = {round(y, 6) for _r, _x, y in leds}
    assert len(ys) == 1, (
        f"the gauge LEDs sit on {len(ys)} rows (y={sorted(ys)}) -- one bar, one row"
    )
    xs = sorted(x for _r, x, _y in leds)
    span = xs[-1] - xs[0]
    assert span < 25.0, f"gauge LEDs span {span:.2f}mm in x -- not one bar behind one cutout"

    # Evenly spaced, in ascending designator order: what actually makes a "bar" read as a
    # gauge rather than as three indicators that happen to share a row. gen_shook_indicators
    # allocates the three gauge segments in threshold order, so sorting by x must reproduce
    # sorting by reference number.
    order = [r for r, _x, _y in sorted(leds, key=lambda t: t[1])]
    assert order == sorted(order, key=lambda r: int(r[1:])), (
        f"the gauge bar reads {order} left to right, not in ascending designator order"
    )
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    assert max(gaps) - min(gaps) < 1e-6, f"the bar's LEDs are unevenly spaced: gaps {gaps}"


def test_u5_and_h1_are_concentric_on_the_accelerometer(generated):
    """spec Sec.7.2's entire load path: chair -> bolt -> bushing -> resin in compression under
    the boss -> PCB -> sensor. That only holds if the boss is DIRECTLY under the
    accelerometer, not merely nearby, which is why `wl_xshook/geometry.py` makes `ACC_XY_MM`
    and `BOLT_XY_MM[0]` one tuple. This is the board-side half of that coincidence;
    `tests/test_geometry.py` checks the geometry-module side independently."""
    _r, _lm, ux, uy, _rot, _v = generated["by_ref"]["U5"]
    _r2, _lm2, hx, hy, _rot2, _v2 = generated["by_ref"]["H1"]
    assert (ux, uy) == tuple(ACC_XY_MM), f"U5 placed at ({ux}, {uy}), not ACC_XY_MM {ACC_XY_MM}"
    assert (hx, hy) == tuple(BOLT_XY_MM[0]), f"H1 at ({hx}, {hy}), not BOLT_XY_MM[0]"
    d = math.dist((ux, uy), (hx, hy))
    assert d < 1e-9, f"U5 and H1 are {d:.6f}mm apart; the boss is no longer under the sensor"


def test_every_part_stays_inside_its_own_floorplan_region(generated, sheet_of):
    """The invariant the region constants exist to express, and the one a re-balance can
    break without breaking anything else: a part that drifts out of its region but lands in
    an empty gap collides with nothing, so `self_check()` passes, DRC passes, and the first
    symptom is a routing or enclosure problem much later.

    Region membership comes from which SHEET a part is on (floorplan.md's own region table),
    with the one part that sheet-membership gets wrong named through `role_refs` rather than
    by designator: `SW1`, the main power switch, is a power-sheet part that floorplan.md
    places on the Experimenter face. (Until the NP-F power change of 2026-12-06 the USB-C
    receptacle, its CC pull-downs, its entry bypass and the CM choke/TVS were there too;
    they left with USB charging.)"""
    _pw_sch, pw = gen._power.build()
    on_the_face = {pw["switch"][0]}
    # The swap marker's hold timer (plan Task 4) is a detector-sheet block that does not fit
    # REGION_DETECTOR; gen_shook_pcb.py's REGION_MARKER says why and where. Its SPDT group
    # stays with the output buffer, in REGION_DETECTOR.
    _dt_sch, dt = gen._detector.build()
    in_marker = {dt["u_mark_cmp"], dt["hold_d"], *dt["mark_sense_r"], *dt["hold_rc"],
                 *dt["hold_th_r"], dt["mark_byp_c"][0],
                 # the rail-failure override (Task 5 ruling C1), packed beside the hold timer
                 dt["u_rail_fail"], *dt["rail_fail_r"], dt["rail_fail_c"]}
    # The averaging bank (each LTC1966's `c_ave`, the third of its four caps) overhangs
    # REGION_DETECTOR's left edge into the 3 mm gap beside the marker region and the sensor
    # shelf since fab-prep Task 5b (gen_shook_pcb.py, at `film_bank`): TDK B32529's 8.3 mm
    # courtyard no longer fits three abreast left of H3. Its left limit is that gap's far side,
    # the same bound gen_shook_pcb.py asserts; every other edge is the region's.
    bank = set(dt["axis_c"][2::4])
    bank_x0 = max(gen.REGION_MARKER[2], gen.REGION_SENSOR[2])
    _w, board_h = BOARD_OUTLINE_MM

    outside = []
    for ref, libmod, x, y, rot, _value in generated["placed"]:
        if ref not in sheet_of:
            continue  # mounting holes: placed at BOLT_XY_MM, not owned by a region
        region_name = ("REGION_EXPFACE" if ref in on_the_face else
                       "REGION_MARKER" if ref in in_marker else SHEET_REGION[sheet_of[ref]])
        rx0, ry0, rx1, ry1 = getattr(gen, region_name)
        if ref in bank:
            rx0 = bank_x0
        lib, mod = libmod.split(":", 1)
        cx0, cy0, cx1, cy1 = gen.local_courtyard(lib, mod)
        # Turned as kicad_pcb.place_point() turns it (+Y down, positive rotation
        # counter-clockwise). Until round 2 of the 2026-12-08 review this check read every
        # courtyard unturned. On the final board no part's in-or-out result changes with the
        # turn (checked by the round-2 layout review), so this is a correctness fix that
        # guards later placements, not a change to what this board passes.
        turn = round(float(rot or 0)) % 360
        assert turn in (0, 90, 180, 270), (ref, rot)
        if turn == 90:
            cx0, cy0, cx1, cy1 = cy0, -cx1, cy1, -cx0
        elif turn == 180:
            cx0, cy0, cx1, cy1 = -cx1, -cy1, -cx0, -cy0
        elif turn == 270:
            cx0, cy0, cx1, cy1 = -cy1, cx0, -cy0, cx1
        bx0, by0, bx1, by1 = x + cx0, y + cy0, x + cx1, y + cy1

        # An edge-mounted connector's courtyard is SUPPOSED to hang past the outline, and so
        # past its region's ceiling: judge it on the material meant to be on the board, its
        # courtyard clipped at its own declared edge. Same narrowing self_check() applies,
        # and for the same reason -- only past the marker, only for footprints that draw one.
        edge_y = gen.board_edge_local_y(lib, mod)
        if edge_y is not None:
            by1 = min(by1, y + edge_y)

        if not (rx0 - EDGE_EPS_MM <= bx0 and bx0 <= bx1 <= rx1 + EDGE_EPS_MM
                and ry0 - EDGE_EPS_MM <= by0 and by1 <= ry1 + EDGE_EPS_MM):
            outside.append(
                f"{ref} ({libmod}) courtyard ({bx0:.2f}, {by0:.2f})-({bx1:.2f}, {by1:.2f}) "
                f"is outside {region_name} {(rx0, ry0, rx1, ry1)}"
            )
    assert not outside, "parts placed outside their own region:\n  " + "\n  ".join(outside)
    assert board_h == 66.0, "board height changed; the region ceilings are relative to it"


def test_the_regions_that_share_a_y_band_do_not_share_an_x_range(generated):
    """floorplan.md: three of the four region boxes overlap on paper, and what actually keeps
    them apart is that each pair sharing a Y-band is given a non-overlapping X range at
    generation time -- "not because rectangles alone rule it out". That is a property of the
    constants, so it is checkable without placing anything, and it is the thing a future
    re-balance is most likely to get wrong."""
    sx0, _sy0, sx1, _sy1 = gen.REGION_SENSOR
    dx0, _dy0, dx1, _dy1 = gen.REGION_DETECTOR
    ex0, _ey0, ex1, _ey1 = gen.REGION_EXPFACE
    px0, _py0, px1, _py1 = gen.REGION_POWER

    assert sx1 < dx0, (
        f"REGION_SENSOR reaches x={sx1} and REGION_DETECTOR starts at x={dx0}; they share the "
        f"Y-band y=25..41, so their X ranges must not overlap"
    )
    assert ex1 < px0, (
        f"REGION_EXPFACE reaches x={ex1} and REGION_POWER starts at x={px0}; they share the "
        f"Y-band y=43..66, so their X ranges must not overlap"
    )
    assert sx0 >= 3.0 and ex0 >= 3.0, "left-hand regions breach the WALL_MM=3.0 margin"
    assert dx1 <= 93.0 and px1 <= 93.0, "right-hand regions breach the WALL_MM=3.0 margin"


# ---------------------------------------------------------------------------
# Phase 3 Task 4 -- the three spec Sec.4 placement constraints (floorplan.md's own "Phase 3
# placement constraints" table). These live in PLACEMENT, not connectivity -- Phase 2 could
# not implement them because it never regenerates the board -- and they cannot be delegated
# to the router: shook_router.py minimizes a cost function over its own grid with no term
# for radiated emission, so a route that is cheap by VIA_COST can still enclose a large
# loop, and a clean DRC will not report it. Real assertions against `generated`, not
# xfail(strict=True) markers: Task 3b's fix to this same file (the `generated` fixture,
# running the real generator into a temp dir) made that possible before Task 9 regenerates
# the committed board, so these are enforced now rather than merely recorded.
#
# Two of the three were measurably UNMET on the placement this file's other tests already
# cover (floorplan.md's own numbers, reproduced independently while building these tests):
# the shield pad 31.6mm from J3, and the Sec.4.2 capacitor 22.1mm from the LDO. Both are
# fixed in gen_shook_pcb.py (the shield pad's own reserved slot beside J3; the LDO's own
# reserved slot beside the doubler cluster) -- see that file's own comments at each site for
# the measurements and the alternatives that did not work. The pump-capacitor constraint
# needed no fix: measured already inside its own radius before this task touched anything.
#
# NP-F power (2026-12-06, plan Task 2) removed the doubler, so the two doubler constraints
# (pump-capacitor loop, LC between doubler and LDO) and their tests went with it. Only the
# shield-pad constraint remains here.
# ---------------------------------------------------------------------------

def _pos_of_value(placed, value):
    """The (x, y) of the ONE placed footprint carrying this Value string. Resolves by
    VALUE, never designator: floorplan.md says outright not to trust a designator in prose
    without checking it against the BOM, because Phase 2's insertions renumbered the D and R
    prefixes -- `D1` no longer names the doubler's own rectifier. Asserts uniqueness rather
    than returning the first match, so a caller relying on there being exactly one part with
    this value is not silently handed the wrong one of two that happen to share it."""
    matches = [(x, y) for _ref, _lm, x, y, _rot, v in placed if v == value]
    assert len(matches) == 1, (
        f"expected exactly one placed footprint with value {value!r}, found {len(matches)}: "
        f"{matches}"
    )
    return matches[0]


def test_the_shield_tie_pad_is_co_located_with_j3s_shell_bond(generated):
    """spec Sec.4.1: the copper-foil liner gets ONE tie point, and it shares the BNC's own
    single-point bond -- "any second tie point silently recreates the loop." A pad merely
    somewhere in the same region as J3, rather than beside it, is a second ground reference
    in all but name: the loop this design exists to avoid. Measured at 31.6mm before this
    task's fix (shelf_fill()'s tallest-first sort has no adjacency term at all); this test
    is the durable guard, not that one measurement."""
    tp = _pos_of_value(generated["placed"], "SHIELD tie (foil liner)")
    j3 = _pos_of_value(generated["placed"], "SHOOK_OUT (BNC)")
    d = math.dist(tp, j3)
    assert d < 15.0, (
        f"the shield-bond pad is {d:.2f}mm from J3's shell bond -- spec Sec.4.1 wants one "
        f"co-located tie point, not a second ground reference at the far end of a trace"
    )


# ---------------------------------------------------------------------------
# Phase 3 Task 5 -- the 4-layer stackup (spec Sec.2.3: Sig / GND / GND / Sig). Real pass,
# not xfail: the plan originally scoped this xfail-until-Task-9, on the assumption that
# nothing could exercise the board header before the board was regenerated. That assumption
# stopped being true once Task 3b's fix made this file's `generated` fixture run the real
# generator -- the header is emitted by Board.render() during that same main() call, so this
# test sees the 4-layer stack immediately, the same reasoning already applied to Task 4's
# placement constraints above.
# ---------------------------------------------------------------------------

def test_the_board_declares_four_copper_layers(generated):
    """Spec Sec.2.3: F.Cu / In1.Cu / In2.Cu / B.Cu -- two ground planes, no power plane.
    Rejected on technical grounds, not cost: with five-plus low-current rails a power plane
    would have to be split into islands, and a split plane under a high-impedance analog
    front end reintroduces exactly the reference-gap pathology GP-001 exists to flag.

    Checks the ORDINALS, not just that the four names appear in order. The 2-layer template
    this replaced emitted `(0 "F.Cu" signal)` / `(2 "B.Cu" signal)`, and KiCad's numbering for
    the two NEW inner layers is not derivable from that pair -- confirmed by inspection, no
    4-layer example ships with KiCad 10.0.5 (every board and template under
    /Applications/KiCad/KiCad.app/Contents/SharedSupport/template/ is 2-layer). The ordinals
    asserted below were read from a real KiCad-10.0.5-saved board, not guessed: a throwaway
    board built with pcbnew's own Python API (`CreateEmptyBoard()` + `SetCopperLayerCount(4)`)
    and written with `pcbnew.SaveBoard()` -- the same board-serialization code the GUI's own
    Save uses -- emits `(0 "F.Cu")(4 "In1.Cu")(6 "In2.Cu")(2 "B.Cu")`. See task-5-report.md for
    the full transcript. A wrong ordinal here is the QUIET failure this test exists to catch:
    KiCad loads a mis-numbered board without complaint and silently assigns copper to a layer
    nobody intended -- unlike a rules block in the wrong file, which `write_design_rules()`'s
    own docstring records KiCad refusing to load at all."""
    copper = re.findall(r'\((\d+) "((?:F|In\d+|B)\.Cu)" (\w+)\)', generated["text"])
    kinds = [(name, kind) for _ordinal, name, kind in copper]
    assert kinds == [
        ("F.Cu", "signal"), ("In1.Cu", "signal"), ("In2.Cu", "signal"), ("B.Cu", "signal"),
    ], f"expected Sig/GND/GND/Sig in that order, found {kinds}"

    ordinals = {name: int(ordinal) for ordinal, name, _kind in copper}
    assert ordinals == {"F.Cu": 0, "In1.Cu": 4, "In2.Cu": 6, "B.Cu": 2}, (
        f"copper layer ordinals {ordinals} do not match KiCad 10.0.5's own numbering "
        f"-- see this test's docstring for how that numbering was established"
    )


def test_placement_is_byte_reproducible(generated, tmp_path):
    """Two runs of the placement generator write the SAME FILE, not merely the same geometry.

    The plan's "Done when" asks that a regeneration diff be nothing but UUIDs; the Task 9
    review found ~70k non-UUID lines instead. Cause: every run minted fresh random UUIDs,
    and pcbnew (`fill_zones.py`'s re-save) writes footprints in UUID order and tracks by
    net then UUID -- so random UUIDs shuffled the whole file on every regeneration and no
    board change could be reviewed with `git diff`. `kicad_pcb.uid(key)` now derives each
    UUID from a stable content key, which fixes both the UUIDs and the order they sort in.
    """
    mp = pytest.MonkeyPatch()
    pcb = tmp_path / "shook.kicad_pcb"
    try:
        mp.setattr(gen, "OUT", tmp_path)
        mp.setattr(gen, "PCB_PATH", pcb)
        assert gen.PCB_PATH.resolve() != COMMITTED_BOARD.resolve()
        assert gen.main() == 0
    finally:
        mp.undo()
    second = pcb.read_text()
    assert second == generated["text"], "two placement runs wrote different files"


# ---------------------------------------------------------------------------
# NP-F power (spec 2026-12-06, plan Task 2).
# ---------------------------------------------------------------------------

def test_the_holdover_bank_and_ideal_diode_sit_inside_the_power_region(generated):
    """The bank cells are the tallest parts on the board (15.5 mm seated) and, with the
    ideal diode, the new bulk of the power corner. Each one's courtyard must lie inside
    REGION_POWER -- not spill onto the experimenter face, where nothing would collide with
    it and so nothing else would say so. Resolved through role_refs, never by designator."""
    _pw_sch, pw = gen._power.build()
    refs = [*pw["bank_c"], *pw["ideal_diode"]]
    assert len(pw["bank_c"]) == 4 and refs, f"role_refs gives bank {pw['bank_c']}, diode {pw['ideal_diode']}"
    rx0, ry0, rx1, ry1 = gen.REGION_POWER
    outside = []
    for ref in refs:
        _r, libmod, x, y, _rot, _v = generated["by_ref"][ref]
        lib, mod = libmod.split(":", 1)
        cx0, cy0, cx1, cy1 = gen.local_courtyard(lib, mod)
        if not (rx0 - EDGE_EPS_MM <= x + cx0 and x + cx1 <= rx1 + EDGE_EPS_MM
                and ry0 - EDGE_EPS_MM <= y + cy0 and y + cy1 <= ry1 + EDGE_EPS_MM):
            outside.append(f"{ref} ({libmod}) at ({x}, {y})")
    assert not outside, f"outside REGION_POWER {gen.REGION_POWER}: {outside}"


def test_the_marker_switch_sits_next_to_the_output_buffer(generated):
    """Swap marker (spec 2026-12-06 §6, plan Task 4). The SPDT's common is the output
    buffer's +in: BUF_IN is a high-impedance op-amp input, and the switch throws between two
    low-impedance sources (OUT_FILT, an op-amp output, and the MARK_V divider). The short,
    unguarded trace is BUF_IN, so the switch belongs at the MCP6004 that drives BUF_OUT --
    centre within 8 mm. Both resolved through role_refs and MPN, never by designator."""
    _dt_sch, dt = gen._detector.build()
    sw = generated["by_ref"][dt["u_mark_sw"]]
    buf = generated["by_ref"][dt["u_sum"]]
    assert sw[5] == "TS12A12511", f"{dt['u_mark_sw']} is {sw[5]!r}, not the marker switch"
    assert "BUF_OUT" in {net for net in parse_netlist(DEFAULT_NET_PATH)[dt["u_sum"]].values()}
    d = math.dist(sw[2:4], buf[2:4])
    assert d <= 8.0, (
        f"the marker switch {dt['u_mark_sw']} is {d:.2f} mm from the output buffer "
        f"{dt['u_sum']} -- BUF_IN is the high-impedance node and must stay short")


def test_the_marker_region_stays_clear_of_the_sensor_clamp():
    """REGION_MARKER (plan Task 4) takes board area from the Sensor corner's top band, which
    floorplan.md left empty because the lid's clamp pillar descends into it. The box is only
    safe because it is DISJOINT in XY from everything that band is reserved for -- so no part
    height under the lid can matter. Asserted against the enclosure's own constants, not a
    restatement of them: the pillar's fat stage, the captive-bolt boss, U5's courtyard, and
    the sensor shelf below; and it must not reach the Detector region."""
    from enclosure.gen_enclosure import BOSS_D_MM, PILLAR_FAT_D_MM, sensor_clamp_centre

    mx0, my0, mx1, my1 = gen.REGION_MARKER
    px, py = sensor_clamp_centre()
    assert mx0 > px + PILLAR_FAT_D_MM / 2, "REGION_MARKER reaches under the clamp pillar"
    bx, by = ACC_XY_MM
    assert mx0 > bx + BOSS_D_MM / 2, "REGION_MARKER reaches over the captive-bolt boss"
    _ux0, _uy0, ux1, _uy1 = gen.local_courtyard(*gen._frontend.FOOTPRINT_ADXL354.split(":", 1))
    assert mx0 > bx + ux1, "REGION_MARKER overlaps U5's courtyard"
    assert my1 < gen.SENSOR_SHELF_Y0_MM, "REGION_MARKER runs into the sensor shelf"
    assert mx1 < gen.REGION_DETECTOR[0], "REGION_MARKER runs into the Detector region"
    assert mx0 >= 3.0 and my0 >= 3.0, "REGION_MARKER breaches the WALL_MM=3.0 margin"


def test_a_label_goes_round_a_pad_and_is_hidden_when_boxed_in():
    """silk_labels.place_labels() (fab-prep Task 3) on synthetic geometry: a part whose space
    above is taken by another part's pad gets its label elsewhere, clear of that pad by
    LABEL_CLEARANCE; a part walled in on all four sides by other parts' pads gets None."""
    import sys
    sys.path.insert(0, str(Path(__file__).parents[1] / "hardware" / "gen"))
    import silk_labels as sl

    def part(ref, box):
        return sl.Part(ref, "X:Y", box)
    a = part("R1", (10.0, 10.0, 12.0, 11.0))
    blocker = (10.0, 8.6, 12.0, 9.6, "R2")
    geo = sl.Geometry({"R1": a, "R2": part("R2", (10.0, 8.5, 12.0, 9.7))}, [blocker],
                      [], [], [], (0.0, 0.0, 30.0, 30.0))
    at = sl.place_labels(geo, 0.8, 0.15, order=["R1"])["R1"]
    assert at is not None
    hw, hh = sl.label_half("R1", 0.8, 0.15)
    if at[2] == 90:
        hw, hh = hh, hw
    box = (at[0] - hw, at[1] - hh, at[0] + hw, at[1] + hh)
    assert sl._box_gap(box, blocker[:4]) >= sl.LABEL_CLEARANCE

    walls = [(6.0, 6.0, 16.0, 9.6, "W"), (6.0, 11.4, 16.0, 15.0, "W"),
             (6.0, 6.0, 9.6, 15.0, "W"), (12.4, 6.0, 16.0, 15.0, "W")]
    geo = sl.Geometry({"R1": a, "W": part("W", (6.0, 6.0, 16.0, 15.0))}, walls, [], [], [],
                      (0.0, 0.0, 30.0, 30.0))
    assert sl.place_labels(geo, 0.8, 0.15, order=["R1"])["R1"] is None


def test_fab_references_are_fit_for_the_assembly_drawing():
    """fab-prep Task 6 fix rounds 2 and 3, gen_shook_pcb.fab_references(): every `${REFERENCE}`
    on a Fab layer smaller than FAB_REF_MIN_MM is raised to it, stroke in proportion; larger
    ones, silk and other text are left alone; a footprint excluded from the BOM loses its Fab
    reference, its silk one kept; one named in the moves is placed there, angle kept; a second
    pass changes nothing; pcbnew's layout and the generator's own are both read. Then the
    committed board: no Fab reference below the minimum, none on a part outside the BOM, and
    the Y axis's max-select diode (resolved by its net, MAXD_Y; MAXD_X until the 2026-12-08
    reroute) at its FAB_REF_AT_BY_NET place."""
    def ref(layer, size, thickness, value="${REFERENCE}"):
        return (f'\t\t(fp_text user "{value}"\n\t\t\t(at 0 -2 90)\n\t\t\t(layer "{layer}")\n'
                f'\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size {size} {size})\n'
                f'\t\t\t\t\t(thickness {thickness})\n\t\t\t\t)\n\t\t\t)\n\t\t)\n')
    def fp(name, body, attr="smd"):
        return (f'\t(footprint "L:{name}"\n\t\t(layer "F.Cu")\n'
                f'\t\t(property "Reference" "{name}"\n\t\t\t(at 0 0 0)\n\t\t\t(layer "F.SilkS")\n\t\t)\n'
                f'\t\t(attr {attr})\n' + body + "\t)\n")
    body = (ref("F.Fab", 0.4, 0.06) + ref("F.Fab", 1, 0.15) + ref("F.SilkS", 0.4, 0.06)
            + ref("F.Fab", 0.4, 0.06, "${VALUE}"))
    text = fp("R1", body) + fp("H1", ref("F.Fab", 1, 0.15) + ref("F.SilkS", 1, 0.15),
                                "exclude_from_pos_files exclude_from_bom") + fp("D3", ref("F.Fab", 1, 0.15))
    got = gen.fab_references(text, gen.FAB_REF_MIN_MM, {"D3": (0.0, 2.0)})
    assert gen.FAB_REF_MIN_MM == 0.5
    want = (fp("R1", body.replace("(size 0.4 0.4)\n\t\t\t\t\t(thickness 0.06)",
                                  "(size 0.5 0.5)\n\t\t\t\t\t(thickness 0.075)", 1))
            + fp("H1", ref("F.SilkS", 1, 0.15), "exclude_from_pos_files exclude_from_bom")
            + fp("D3", ref("F.Fab", 1, 0.15).replace("(at 0 -2 90)", "(at 0 2 90)")))
    assert got == want
    assert gen.fab_references(got, gen.FAB_REF_MIN_MM, {"D3": (0.0, 2.0)}) == got
    # the generator's own layout, before pcbnew re-saves the board: read the same way
    flat = ('(footprint "L:R" (layer "F.Cu") (property "Reference" "R1") (attr smd) '
            '(fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") '
            '(effects (font (size 0.4 0.4) (thickness 0.06)))))\n'
            '(footprint "L:H" (layer "F.Cu") (property "Reference" "H1") '
            '(attr exclude_from_bom)\n(fp_text user "${REFERENCE}" (at 0 0) (layer "F.Fab")))\n')
    assert gen.fab_references(flat, gen.FAB_REF_MIN_MM, {}) == flat.replace(
        "(size 0.4 0.4) (thickness 0.06)", "(size 0.5 0.5) (thickness 0.075)").replace(
        '\n(fp_text user "${REFERENCE}" (at 0 0) (layer "F.Fab"))', "")
    board = (REPO_ROOT / "hardware" / "shook" / "shook.kicad_pcb").read_text()
    starts = [m.start() for m in re.finditer(r"^\t\(footprint ", board, re.M)]
    fab = {}
    for a, b in zip(starts, starts[1:] + [len(board)]):
        blk = board[a:b]
        name = re.search(r'\(property "Reference" "([^"]*)"', blk).group(1)
        fab[name] = (re.search(r"\(attr [^)]*exclude_from_bom", blk) is not None, re.findall(
            r'\(fp_text user "\$\{REFERENCE\}"\n\t+\(at ([^)]*)\)\n\t+\(layer "F\.Fab"\)\n'
            r'(?:\t+[^\n]*\n){1,3}?\t+\(size (\S+) ', blk))
    assert {n for n, (excluded, _) in fab.items() if excluded} == {
        "H1", "H2", "H3", "H4", "TP1", "TP2"}
    assert all(not texts for excluded, texts in fab.values() if excluded)
    sizes = [float(s) for excluded, texts in fab.values() if not excluded for _, s in texts]
    assert sizes and min(sizes) >= gen.FAB_REF_MIN_MM
    nets = parse_netlist(DEFAULT_NET_PATH)
    # the max-select diodes: the two-pad parts from each MAXD_ node onto MAXV
    maxd = [r for r, pads in nets.items() if len(pads) == 2 and "MAXV" in pads.values()]
    moves = gen.fab_ref_moves(maxd, nets)
    assert len(moves) == 1 and list(moves.values()) == [gen.FAB_REF_AT_BY_NET["MAXD_Y"]]
    (moved,) = moves
    assert "MAXD_Y" in nets[moved].values()
    assert fab[moved][1][0][0] == "0 0 0"
