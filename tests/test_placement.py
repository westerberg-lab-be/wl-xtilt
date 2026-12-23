"""Physical placement checks that read the real board, not the floorplan's description of it.

WHY THIS FILE EXISTS

`gen_shook_pcb.py` has a `self_check()` that looks for placement collisions, and it passes.
It compares **courtyards**. That is the right check for almost every footprint, and it is
worthless for a footprint whose courtyard does not contain its own pads -- because then the
courtyard is not a description of the part's physical extent, and comparing courtyards
compares the wrong rectangles.

Exactly one footprint on this board is like that, and it cost the board:
`Connector_Coaxial:BNC_PanelMountable_Vertical` draws its courtyard at
(-4.75, -4.5)-(4.5, 4.5) but puts pad 2 -- a **15.24 mm annular ring around a 9.65 mm
drill**, the hole the panel-mount BNC's body passes through -- at local (-12.7, 0),
completely outside it. Placed at `(73.95, 7.5)`, that hole lands at `(61.25, 7.5)`, which is
on top of `U10` and `U11`, the two MCP6004 quad op-amps that make up the entire detector
output stage. Seven of their pins sit **inside the drill diameter**.

Nothing in this project could see it. ERC does not read placement. DRC had never been run
because the board was unrouted. The 57 other tests read nets and values, not pad geometry.
The renders were known to be wrong for an unrelated reason (`U5` had no 3D body), so a hole
through two ICs did not stand out. And `floorplan.md` records `J3` in the Output-edge region
at `(73.95, 7.5)`, which is correct and looks entirely reasonable -- the damage is 12.7 mm
away, in the Detector region, attached to a part the floorplan lists somewhere else.

It was found by trying to route the board: the router could not connect `U11` pin 8 to pin 9,
two adjacent pins on the same package.

The two tests below are the general form of that defect, not the specific instance -- one
catches any pad-to-pad overlap between components, the other catches any footprint whose
courtyard understates its own extent, which is the root cause and the thing that makes the
first one possible.
"""
import math
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen.kicad_pcb import (  # noqa: E402
    _find_balanced,
    footprint_courtyard,
    footprint_pads,
    place_point,
)
from hardware.gen.gen_shook_pcb import board_edge_local_y  # noqa: E402
from hardware.gen.shook_router import read_pads  # noqa: E402

BOARD = REPO_ROOT / "hardware/shook/shook.kicad_pcb"

#: A stock footprint known to draw a board-edge marker (`Dwgs.User`, local Y +3.4): the
#: horizontal USB-C receptacle this board carried until NP-F power. The positive control for
#: the edge-connector test, now that no placed part draws one.
_EDGE_MARKER_CONTROL = ("Connector_USB", "USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal")

#: How far a declared board-edge marker may sit from the real outline before the connector
#: it belongs to stops being an edge connector. A mating face is either on the edge or it is
#: not; this is a tolerance for representation, not a design allowance.
EDGE_TOL_MM = 0.5


def _pads():
    return read_pads(BOARD.read_text())


def _board_outline() -> tuple[float, float, float, float]:
    """The `Edge.Cuts` rectangle as `(x0, y0, x1, y1)`."""
    text = BOARD.read_text()
    m = re.search(
        r'\(gr_rect\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)'
        r'(?:(?!\(gr_rect).)*?\(layer "Edge\.Cuts"\)',
        text, re.S,
    )
    assert m, (
        "parsed no Edge.Cuts rectangle out of a board file containing "
        f"{text.count('Edge.Cuts')} Edge.Cuts mentions -- this is a PARSER failure, not an "
        "empty board. Every check below would otherwise pass by measuring against nothing."
    )
    x0, y0, x1, y1 = (float(m.group(i)) for i in (1, 2, 3, 4))
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def _placed_footprints(text: str) -> list[tuple[str, str, float, float, float, str]]:
    """`(reference, "lib:mod", x, y, rot, value)` for every footprint written into the board.

    `value` is the footprint's own `(property "Value" ...)` text (e.g. "10uF", "1.00k"),
    added because a bare reference designator is not a stable identity on this board across
    regenerations: Phase 2 inserted thirteen new parts across four sheets, and
    `next_ref()`/`find_max_refs()` assign references in generation order, so inserting a part
    anywhere upstream shifts every same-prefix reference placed after it -- floorplan.md's own
    note ("Every designator in the table above was re-verified against the regenerated
    shook.net/shook-bom.csv...") documents this in detail; `D1` no longer means the doubler's
    rectifier diode, for instance. A caller that needs to identify a specific component's role
    should resolve it by `value` (or the BOM), not by assuming what a designator means.
    """
    out = []
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        libmod = re.match(r'\(footprint "([^"]+)"', block)
        ref = re.search(r'\(property "Reference" "([^"]*)"', block)
        value = re.search(r'\(property "Value" "([^"]*)"', block)
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", block)
        if not (libmod and ref and value and at):
            continue
        out.append((ref.group(1), libmod.group(1), float(at.group(1)),
                    float(at.group(2)), float(at.group(3) or 0.0), value.group(1)))
    return out


@pytest.mark.committed_board
def test_a_connector_that_declares_a_board_edge_is_placed_on_one():
    """A horizontal connector's mouth must sit on the board outline, not inside it.

    `J3`'s panel-mount BNC (the defect this file was written for) failed because a pad lay
    outside its courtyard. This is the same class one layer out: a footprint carrying
    information about where the BOARD must end, placed as though it did not.

    It matters only for connectors whose mating axis is PARALLEL to the board -- a vertical
    connector mates upward and a lid hole reaches it at any setback, which is exactly why
    `gen_shook_pcb.py`'s own placement comment ("Task 12's enclosure is what aligns a panel
    cutout to them, not this generator hanging them off the bare board edge") is true for
    `J3` and false for `J2`. A horizontal receptacle recessed behind the outline cannot be
    reached by a plug at all: engagement is a few mm, and the shortfall here is measured in
    centimetres. No cutout geometry recovers it.

    Nothing else in this project can see this. ERC and DRC do not model an enclosure, and the
    enclosure generator had not yet cut the panel openings -- so the two halves that together
    describe the failure never met.
    """
    text = BOARD.read_text()
    bx0, by0, bx1, by1 = _board_outline()

    checked = 0
    offenders = []
    for ref, libmod, x, y, rot, _value in _placed_footprints(text):
        lib, mod = libmod.split(":", 1)
        edge_y = board_edge_local_y(lib, mod)
        if edge_y is None:
            continue
        checked += 1
        mx, my = place_point(x, y, rot, 0.0, edge_y)
        gap = min(abs(mx - bx0), abs(bx1 - mx), abs(my - by0), abs(by1 - my))
        if gap > EDGE_TOL_MM:
            offenders.append(
                f"{ref} ({libmod}) placed at ({x}, {y}) puts its own board-edge marker "
                f"at ({mx:.2f}, {my:.2f}), {gap:.2f}mm inside the outline "
                f"({bx0}, {by0})-({bx1}, {by1}). Its footprint declares the board must "
                f"end at its mating face; here {gap:.2f}mm of PCB stands in front of it."
            )

    # NP-F power (2026-12-06) removed the board's one horizontal connector, the USB-C
    # receptacle `J2`, so `checked` is legitimately 0 today. The guard this assertion used to
    # be -- "zero is a PARSER failure, not a clean board" -- is kept as a positive control
    # instead: the same parser must still see the marker on that receptacle's own stock
    # footprint, so a zero here means "no edge connector", never "the parser went blind".
    assert board_edge_local_y(*_EDGE_MARKER_CONTROL) is not None, (
        f"board_edge_local_y() finds no board-edge marker on {':'.join(_EDGE_MARKER_CONTROL)}, "
        f"whose stock footprint draws one at local Y +3.4 -- the PARSER is broken, and the "
        f"{checked} edge connector(s) found on this board prove nothing"
    )
    assert not offenders, (
        "connectors whose footprint declares a board edge, placed away from one:\n  "
        + "\n  ".join(offenders)
    )


@pytest.mark.committed_board
def test_no_two_components_have_overlapping_pads():
    """No pad of one component may overlap a pad of another.

    This is a lower bar than DRC -- it ignores clearance entirely and asks only whether the
    copper (or, for a plated hole, the drill) of two different parts occupies the same board
    area. Anything failing here is not a rule violation to be tuned, it is two parts trying
    to be in the same place.
    """
    pads = _pads()
    by_ref: dict[str, list] = {}
    for p in pads:
        by_ref.setdefault(p.ref, []).append(p)

    overlaps = []
    refs = sorted(by_ref)
    for i, ra in enumerate(refs):
        for rb in refs[i + 1:]:
            for a in by_ref[ra]:
                for b in by_ref[rb]:
                    if (abs(a.x - b.x) < (a.w + b.w) / 2
                            and abs(a.y - b.y) < (a.h + b.h) / 2):
                        overlaps.append(
                            f"{a.ref}.{a.num} ({a.w}x{a.h}mm at {a.x},{a.y}) overlaps "
                            f"{b.ref}.{b.num} ({b.w}x{b.h}mm at {b.x},{b.y})"
                        )
    assert not overlaps, (
        "components overlap on the board:\n  " + "\n  ".join(sorted(set(overlaps)))
    )


@pytest.mark.committed_board
def test_every_footprints_courtyard_encloses_its_own_pads():
    """The precondition `gen_shook_pcb.py`'s collision self-check silently depends on.

    A courtyard is supposed to bound the area a part needs. When one does not enclose its own
    pads, every courtyard-based check downstream of it is comparing a rectangle that is not
    the part. This test does not fix such a footprint -- it refuses to let one be placed
    without someone noticing, which is the whole difference between the defect above being
    found in a test run and being found in an assembled board.

    If this fails for a stock KiCad footprint, the footprint is not necessarily wrong for its
    own purposes (a panel-mount connector's body hole is arguably not "courtyard"), but it IS
    wrong as an input to a courtyard-based collision check, and the placement code must then
    account for the pad explicitly.
    """
    # The courtyard is read through gen_shook_pcb.local_courtyard(), which turns a CIRCULAR
    # courtyard -- returned by footprint_courtyard() as a degenerate centre-to-edge box -- into
    # its true circle's box. The raw box passed for TP2 and the mounting holes only because
    # their circles are centred on pad 1; NP-F power's D8 bank cells
    # (Capacitor_THT:CP_Radial_D8.0mm_P3.50mm) centre theirs between the pads, and the raw box
    # (1.75, 0)-(6.0, 0) then "excluded" pad 1 from a courtyard that in fact encloses it.
    from hardware.gen.gen_shook_pcb import local_courtyard
    text = BOARD.read_text()
    bad = []
    for libmod in sorted({m.group(1) for m in re.finditer(r'\(footprint "([^"]+)"', text)}):
        lib, mod = libmod.split(":", 1)
        courtyard = local_courtyard(lib, mod)
        if not courtyard:
            continue
        x0, y0, x1, y1 = courtyard
        for num, instances in footprint_pads(lib, mod).items():
            for (px, py, _rot) in instances:
                if not (x0 - 1e-6 <= px <= x1 + 1e-6 and y0 - 1e-6 <= py <= y1 + 1e-6):
                    bad.append(
                        f"{libmod}: pad {num} at ({px}, {py}) lies outside its own "
                        f"courtyard {courtyard}"
                    )
    assert not bad, (
        "footprints whose courtyard understates their real extent -- every courtyard-based "
        "collision check is blind to the difference:\n  " + "\n  ".join(sorted(set(bad)))
    )


@pytest.mark.committed_board
def test_nothing_is_placed_inside_a_mounting_or_body_hole():
    """Any plated hole big enough to be a body/mounting hole must have nothing else in it.

    Separate from the overlap test above because it is the failure that actually destroys
    boards: a 9.65 mm drill does not merely short a pad against something, it removes the
    fibreglass the part was sitting on. Stated as its own assertion so a failure reads as what it is.
    """
    pads = _pads()
    big = [p for p in pads if min(p.w, p.h) >= 5.0]
    victims = []
    for hole in big:
        r = min(hole.w, hole.h) / 2
        for p in pads:
            if p.ref == hole.ref:
                continue
            if ((p.x - hole.x) ** 2 + (p.y - hole.y) ** 2) ** 0.5 < r:
                victims.append(f"{p.ref}.{p.num} ({p.net}) is inside {hole.ref}.{hole.num}'s "
                               f"{min(hole.w, hole.h)}mm hole at ({hole.x}, {hole.y})")
    assert not victims, "parts placed inside another part's hole:\n  " + "\n  ".join(victims)


@pytest.mark.committed_board
def test_every_netlist_component_is_placed_on_the_board():
    """The board must contain every component the schematic declares.

    Phase 2 added thirteen parts that gen_shook_pcb.py's own role_refs lists did not
    know about. A part missing from a placement list is never passed to lay(), so it
    is silently absent from the board while present in the netlist -- and no DRC,
    ERC or routing check can see the absence, because every net that part sits on is
    still routed through its other pads.

    MARKER REMOVED AT PHASE 3 TASK 9, which regenerated the board. This was
    `xfail(strict=True)` while the committed hardware/shook/shook.kicad_pcb predated
    Phase 2 entirely: the fix (role_refs) landed in an earlier task, the artifact it
    corrects could not follow until the one task that routes the board. It is a real
    pass now -- 142 components declared, 142 placed (plus four mechanical mounting
    holes the schematic does not declare).
    """
    from hardware.gen.check_shook_netlist import DEFAULT_NET_PATH, parse_netlist
    placed = {ref for ref, *_ in _placed_footprints(BOARD.read_text())}
    declared = set(parse_netlist(DEFAULT_NET_PATH).keys())
    missing = sorted(declared - placed)
    assert not missing, f"in the netlist but not on the board: {missing}"


@pytest.mark.committed_board
def test_the_gauge_leds_are_contiguous():
    """floorplan.md's own "one panel cutout, one purpose" reasoning. Resolved by
    VALUE, not designator: Phase 2's insertions renumbered the D-prefix and the
    board and schematic disagree about which number these are.

    Was `test_the_four_gauge_leds_are_contiguous`. NP-F power (2026-12-06) removed the fourth
    APT3216SGC, the charge-status LED, with the charger; the count is now read from the netlist
    rather than typed, so the next change to the bar cannot leave a stale literal behind.

    MARKER REMOVED AT PHASE 3 TASK 9. This was `xfail(strict=True)` for two reasons at
    once, and the regeneration cleared both: the frozen board predated the contiguity
    fix, AND it predated Phase 2's BOM-closure value-string correction, so its four
    LEDs still carried the stale Value "APTL3216SGC" and this test failed on
    `len(leds) == 4` with zero found rather than on the span check
    (docs/CHECKPOINT.md and gen_shook_indicators.py's own module docstring,
    "BOM-CLOSURE FIX", carry that history). The regenerated board spells them
    "APT3216SGC" and places them as one bar, so both halves of the assertion now mean
    what they say.

    Note what this test does NOT resolve by, and why the enclosure does it differently:
    `enclosure/gen_enclosure.py`'s `LID_OPENINGS` keys on the FOOTPRINT library id, not
    on this value, because the value is precisely what moved across this regeneration.
    Resolving by value is right here -- a test may go red for one task -- and was wrong
    there, where production geometry twenty other tests call cannot."""
    from hardware.gen.check_shook_netlist import DEFAULT_NET_PATH, parse_component_values
    leds = [(ref, x, y) for ref, _libmod, x, y, _rot, value in _placed_footprints(BOARD.read_text())
            if value == "APT3216SGC"]
    # The count is the netlist's, not a literal: four until NP-F power (2026-12-06), when the
    # fourth -- the charge-status LED -- left with the charger. Three today.
    declared = sorted(r for r, v in parse_component_values(DEFAULT_NET_PATH).items()
                      if v == "APT3216SGC")
    assert len(declared) >= 3, f"the netlist declares only {declared} gauge LEDs"
    assert sorted(r for r, _, _ in leds) == declared, (
        f"gauge LEDs on the board {[r for r, _, _ in leds]} are not the netlist's {declared}")
    # A COMMON ROW, checked before the span. Added 2026-09-13 (Phase 3 Task 3b review): the
    # span check alone does not test contiguity, and saying so is the point -- four LEDs at
    # (5,10), (10,20), (15,30), (20,40) span 15mm in x and pass it, while being a diagonal
    # scatter across 30mm of Y that no single cutout could ever expose. "One bar behind one
    # cutout" is a statement about both axes; only this assertion carries the second one.
    # gen_shook_pcb.py asserts the same pair at generation time, deliberately duplicated:
    # that one fails the build early and with the packer's own numbers to hand, this one is
    # the durable guard that survives someone editing the generator.
    ys = {round(y, 6) for _ref, _x, y in leds}
    assert len(ys) == 1, (
        f"the four gauge LEDs sit on {len(ys)} different rows (y={sorted(ys)}) -- they are "
        f"meant to read as one bar behind one cutout, so they share a row; a set of "
        f"indicators scattered in Y can still pass the x-span check below"
    )
    xs = sorted(x for _, x, _ in leds)
    span = xs[-1] - xs[0]
    assert span < 25.0, (
        f"gauge LEDs span {span:.2f}mm in x -- they are meant to read as one bar "
        f"behind one cutout, not as separate indicators"
    )


def _placed_courtyard(libmod: str, x: float, y: float, rot: float):
    """A placed footprint's courtyard as an absolute `(x0, y0, x1, y1)` box, through the same
    `place_point()` transform the board uses -- or None if the footprint draws none. A
    circular courtyard (which `footprint_courtyard()` returns as a degenerate centre-to-edge
    box, gen_shook_pcb.py's "CIRCULAR-COURTYARD GOTCHA") becomes its true circle's box, about
    its own centre: the D8 bank cells' circle is centred between their pads, not on pad 1."""
    from hardware.gen.gen_shook_pcb import _circular_radius_if_degenerate
    lib, mod = libmod.split(":", 1)
    c = footprint_courtyard(lib, mod)
    if c is None:
        return None
    r = _circular_radius_if_degenerate(c)
    if r is not None:
        cx, cy = place_point(x, y, rot, c[0], c[1])
        return (cx - r, cy - r, cx + r, cy + r)
    pts = [place_point(x, y, rot, px, py) for px in (c[0], c[2]) for py in (c[1], c[3])]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


#: The pack entry and holdover chain (NP-F power, 2026-12-06): the pack lead, the node behind
#: the entry ferrite, and the bank's top. Every part the netlist puts on any of them.
_ENTRY_CHAIN_NETS = ("PACK_RAW", "PACK_F", "VHOLD")


@pytest.mark.committed_board
def test_holdover_bank_and_entry_chain_are_on_the_committed_board():
    """Every part on `PACK_RAW`, `PACK_F` or `VHOLD` -- read from the netlist, never named --
    is on the committed board, with a courtyard that lies on the board, encloses its own
    pads, and overlaps no other part's courtyard.

    The generator-side tests prove where gen_shook_pcb.py WOULD put these parts; this one
    reads the artifact that goes to fab. It matters most for the bank: four D8 cells with
    circular courtyards centred off their origin, which this project's courtyard helpers got
    wrong once already (gen_shook_pcb.py's real_bbox(), NP-F Task 2)."""
    from hardware.gen.check_shook_netlist import DEFAULT_NET_PATH, parse_netlist
    nets = parse_netlist(DEFAULT_NET_PATH)
    chain = sorted(ref for ref, pads in nets.items()
                   if set(pads.values()) & set(_ENTRY_CHAIN_NETS))
    on_net = {n: sorted(r for r, pads in nets.items() if n in pads.values())
              for n in _ENTRY_CHAIN_NETS}
    assert all(len(v) >= 2 for v in on_net.values()), f"a chain net has under two parts: {on_net}"

    placed = {ref: (libmod, x, y, rot) for ref, libmod, x, y, rot, _v
              in _placed_footprints(BOARD.read_text())}
    missing = [r for r in chain if r not in placed]
    assert not missing, f"entry/holdover parts in the netlist but not on the board: {missing}"

    bx0, by0, bx1, by1 = _board_outline()
    boxes = {r: _placed_courtyard(*placed[r]) for r in placed}
    pads_by_ref: dict[str, list] = {}
    for p in _pads():
        pads_by_ref.setdefault(p.ref, []).append(p)

    problems = []
    for ref in chain:
        box = boxes[ref]
        if box is None:
            problems.append(f"{ref} ({placed[ref][0]}) draws no courtyard")
            continue
        x0, y0, x1, y1 = box
        if not (bx0 <= x0 and x1 <= bx1 and by0 <= y0 and y1 <= by1):
            problems.append(f"{ref} courtyard {box} leaves the board outline")
        for p in pads_by_ref.get(ref, []):
            if not (x0 - 1e-6 <= p.x <= x1 + 1e-6 and y0 - 1e-6 <= p.y <= y1 + 1e-6):
                problems.append(f"{ref}.{p.num} at ({p.x}, {p.y}) lies outside {ref}'s courtyard {box}")
        for other, ob in boxes.items():
            if other == ref or ob is None:
                continue
            if x0 < ob[2] and ob[0] < x1 and y0 < ob[3] and ob[1] < y1:
                problems.append(f"{ref} courtyard {box} overlaps {other}'s {ob}")
    assert not problems, "entry/holdover chain placement:\n  " + "\n  ".join(problems)



#: Pad-to-pad distance, mm, within which each LTC1966 support cap must sit from the pin it
#: serves. An 0603 butted against an MSOP-8's courtyard lands ~2 mm from the nearest pin; 4 mm
#: allows one courtyard gap's worth of slack and nothing more. The Phase 3 shelf packing put
#: these 9-31 mm away -- "local" decoupling that does not decouple.
LTC1966_SUPPORT_CAP_MAX_MM = 4.0


@pytest.mark.committed_board
def test_each_rms_converters_support_caps_sit_at_their_own_pins():
    """Every LTC1966 has three caps that belong AT its pins, not merely in its region:

    - the input coupling cap, on `RMSIN_<axis>` -- the node between it and IN1 (pin 2), a
      high-impedance analog input that wants the shortest copper on the board;
    - the bias bypass, on `BIAS_<axis>` -- IN2 (pin 3)'s 100k/100k mid-supply divider node;
    - a VDD bypass on `+5V5` -- the datasheet's 0.01 uF VDD-to-GND cap, at pin 7.

    The shelf packer has no adjacency term. Packed as one row of nine 0603s under three
    converters, they landed 9-31 mm from their pins, and the Y input did not route at all
    (the unconnected item the Phase 3 Task 9 review held fab on). A reorder fixed the input
    caps by pushing the others further out; the second review caught that trade.
    `gen_shook_pcb.py` now places each converter with its three caps as one cluster.

    Resolved by NET and pin number, never by designator: the converter is whichever IC (`U`)
    carries `RMSIN_<axis>` on pad 2, and each cap is the capacitor pad on the right net
    nearest that converter's pin. Distance is 2-D (pad centre to pad centre): an x-only
    check passed a cap that wrapped to a different row directly below its pin."""
    import math
    pads = _pads()
    by_ref: dict[str, dict[str, object]] = {}
    for p in pads:
        by_ref.setdefault(p.ref, {})[p.num] = p
    caps = [p for p in pads if p.ref.startswith("C")]
    found = {}
    for axis in ("X", "Y", "Z"):
        conv = [r for r, ps in by_ref.items()
                if r.startswith("U") and getattr(ps.get("2"), "net", None) == f"RMSIN_{axis}"]
        assert len(conv) == 1, f"expected one converter with RMSIN_{axis} on pad 2, got {conv}"
        u = by_ref[conv[0]]
        for label, pin, net in (("input cap", "2", f"RMSIN_{axis}"),
                                ("bias cap", "3", f"BIAS_{axis}"),
                                ("VDD bypass", "7", "+5V5")):
            assert u[pin].net == net, f"{conv[0]} pin {pin} is {u[pin].net}, expected {net}"
            cands = [c for c in caps if c.net == net]
            assert cands, f"no capacitor on {net}"
            d, ref = min((math.dist((c.x, c.y), (u[pin].x, u[pin].y)), c.ref) for c in cands)
            found[f"{conv[0]}.{pin} {label}"] = (ref, round(d, 2))
    far = {k: v for k, v in found.items() if v[1] > LTC1966_SUPPORT_CAP_MAX_MM}
    assert not far, (f"support cap more than {LTC1966_SUPPORT_CAP_MAX_MM} mm from its pin: "
                     f"{far}\n(all: {found})")


#: The BNC plug's coupling-nut keep-out, restated here from its sources rather than imported,
#: so a change to the generator's constants cannot quietly move what this test enforces:
#: - nut OD 14.50 mm: MilesTek MTCN0001 Rev 1 (2018) straight 50-ohm BNC crimp plug, "Width/
#:   Dia. 0.571 in [14.50 mm]" -- the widest of three plug drawings (MTCN0004 14.48 mm; L-com
#:   BAC836A-58 Rev G coupling nut 13.7 mm);
#: - how far the nut may come down the jack: MIL-STD-348B Fig. 301-2 (series BNC, socket
#:   contact -- the jack), dim S >= .414 in (10.52 mm) behind the jack's front face, Note 2
#:   "Clearance for mating connector coupling nut";
#: - the jack's front face above the board: PART_HEIGHTS_MM's own entry for the BNC footprint
#:   (TE C-1478204 Rev C, 13.70 mm), read from enclosure/gen_enclosure.py, not restated;
#: - 1.0 mm margin round the nut: controller ruling, Task 6 fix round 2.
_BNC_FOOTPRINT = "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
_BNC_NUT_OD_MM = 14.50
_BNC_NUT_S_MIN_MM = 10.52
_BNC_NUT_MARGIN_MM = 1.0


@pytest.mark.committed_board
def test_no_tall_part_stands_under_the_bnc_plugs_coupling_nut():
    """No part taller than the mated BNC plug nut's lowest edge has its courtyard inside a
    circle of (nut OD / 2 + 1.0 mm) round the BNC's axis. By height and distance only: the BNC
    is found by its footprint, every other part is judged by its PART_HEIGHTS_MM height and its
    placed courtyard, and no designator appears here.

    The vertical BNC's mating plug arrives from above and its knurled coupling nut slides down
    over the jack's barrel; Task 7 found 13 mm averaging film caps 6.7 and 7.1 mm from the axis
    -- under the nut. A part shorter than the nut's lowest edge may sit under it."""
    from hardware.gen.gen_shook_pcb import (BNC_FOOTPRINT, BNC_NUT_CLEARANCE_S_MIN_MM,
                                            BNC_NUT_KEEPOUT_MARGIN_MM, BNC_PLUG_NUT_OD_MM,
                                            part_heights_mm)
    # the generator enforces the same rule from the same sources
    assert (BNC_FOOTPRINT, BNC_PLUG_NUT_OD_MM, BNC_NUT_CLEARANCE_S_MIN_MM,
            BNC_NUT_KEEPOUT_MARGIN_MM) == (_BNC_FOOTPRINT, _BNC_NUT_OD_MM, _BNC_NUT_S_MIN_MM,
                                          _BNC_NUT_MARGIN_MM)
    heights = part_heights_mm()
    placed = _placed_footprints(BOARD.read_text())
    bncs = [(x, y) for _ref, libmod, x, y, _rot, _v in placed if libmod == _BNC_FOOTPRINT]
    assert len(bncs) == 1, f"expected one vertical BNC on the board, found {len(bncs)}"
    # the axis is pad 1 (the centre pin), which is the footprint's own origin
    assert footprint_pads(*_BNC_FOOTPRINT.split(":", 1))["1"] == [(0.0, 0.0, 0.0)]
    ax, ay = bncs[0]
    nut_low = heights[_BNC_FOOTPRINT][0] - _BNC_NUT_S_MIN_MM
    radius = _BNC_NUT_OD_MM / 2 + _BNC_NUT_MARGIN_MM
    assert 0.0 < nut_low < heights[_BNC_FOOTPRINT][0]

    under, judged = [], 0
    for ref, libmod, x, y, rot, _v in placed:
        if libmod == _BNC_FOOTPRINT:
            continue
        assert libmod in heights, f"{ref} ({libmod}) has no PART_HEIGHTS_MM entry"
        h = heights[libmod][0]
        box = _placed_courtyard(libmod, x, y, rot)
        if box is None or h <= nut_low:
            continue
        judged += 1
        gap = math.hypot(max(box[0] - ax, 0.0, ax - box[2]), max(box[1] - ay, 0.0, ay - box[3]))
        if gap < radius:
            under.append((ref, libmod, h, round(gap, 2)))
    assert judged >= 10, f"only {judged} parts are taller than {nut_low:.2f} mm -- parser failure?"
    assert not under, (
        f"parts taller than the BNC plug nut's lowest mated edge ({nut_low:.2f} mm above the "
        f"board) with a courtyard within {radius:.2f} mm of the BNC axis ({ax}, {ay}): {under}")


def test_the_bnc_nut_keepout_sees_a_tall_part_under_the_nut():
    """Positive control: the board-free measure the test above uses flags a 13 mm film cap
    whose courtyard comes within 6.7 mm of the axis (C28 on the board Task 7 reviewed), and
    passes one whose courtyard is 8.85 mm away, outside the 8.25 mm circle."""
    from hardware.gen.gen_shook_pcb import bnc_nut_keepout, rect_circle_gap
    kx, ky, kr, kh = bnc_nut_keepout((0.0, 0.0))
    assert (round(kr, 2), round(kh, 2)) == (8.25, 3.18)
    film = "wl-xshook:C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529"  # fab-prep Task 5b
    near = _placed_courtyard(film, 0.0, 6.7 + 4.15, 0.0)  # courtyard top edge local -4.15
    far = _placed_courtyard(film, 0.0, 13.0, 0.0)
    assert rect_circle_gap(near, kx, ky) < kr
    assert rect_circle_gap(far, kx, ky) >= kr


# ---------------------------------------------------------------------------
# DRC at zero violations -- Phase 3's done criterion (fab-prep Task 3, 2026-12-06)
# ---------------------------------------------------------------------------
from hardware.gen import dfm_check  # noqa: E402

_SENSOR_FP = "wl-xshook:ADXL354_LCC14"
_BOLT_HOLE_FP = "MountingHole:MountingHole_2.2mm_M2"

#: The ONLY violations either DRC run may report, each keyed by its type and the library
#: footprints of the parts involved -- never by designator. One pair, two findings: the
#: sensor's courtyard and the first captive-bolt hole are centred on the same point, so the
#: courtyards overlap and the hole is inside the sensor's courtyard.
#:
#: Why it is deliberate, in the documents that rule it:
#: - hardware/shook/floorplan.md, "Why the bolt sits where the sensor is": the resin shell is
#:   acceptable only if the load path chair -> bolt -> bushing -> boss -> PCB -> sensor is
#:   short and stiff, which "only holds if the boss is *directly* under the accelerometer, not
#:   merely nearby" (wl_xshook/geometry.py: BOLT_XY_MM[0] == ACC_XY_MM, asserted by
#:   tests/test_geometry.py::test_a_bolt_lands_directly_under_the_accelerometer). The hole is
#:   drilled into the bare board before the LCC is reflowed over it, and the land pattern has
#:   no copper at its centre (clear by 0.8 mm radially).
#: - enclosure/README.md, "The sensor-boss clamp pillar (Task 12b)": the lid's pillar presses
#:   the PCB onto that boss's shoulder, landing just outside the sensor's courtyard; the
#:   sensor-to-bolt geometry is what it is built round.
#: gen_shook_pcb.py's self_check() asserts the same pair present, by name, for the same reason.
DRC_EXCEPTIONS = frozenset({
    ("courtyards_overlap", frozenset({_SENSOR_FP, _BOLT_HOLE_FP})),
    ("npth_inside_courtyard", frozenset({_SENSOR_FP, _BOLT_HOLE_FP})),
})

_needs_kicad_cli = pytest.mark.skipif(
    dfm_check.kicad_cli() is None,
    reason="kicad-cli is not on PATH: DRC is KiCad's own checker and has no stand-in here")


def _uuid_to_footprint(text: str) -> dict[str, str]:
    """Every uuid inside a placed footprint (the footprint's own, its pads', its graphics')
    -> that footprint's library id. DRC names items by designator; this names them by what
    they are."""
    out = {}
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        lib = re.match(r'\(footprint "([^"]+)"', block).group(1)
        for u in re.findall(r'\(uuid "([^"]+)"\)', block):
            out[u] = lib
    return out


def _unexpected(report: dict) -> list[str]:
    owners = _uuid_to_footprint(BOARD.read_text())
    bad, seen = [], {}
    for v in report["violations"]:
        key = (v["type"], frozenset(owners.get(it.get("uuid"), "?") for it in v["items"]))
        if key in DRC_EXCEPTIONS:
            seen[key] = seen.get(key, 0) + 1
            continue
        bad.append(f'{v["type"]}: {v["description"]} | '
                   + "; ".join(it["description"] for it in v["items"]))
    # Each listed exception must occur EXACTLY once: more would mean the exception covers a
    # class of findings, not the one pair; none would mean the pair moved or the check
    # stopped seeing it, and the list is stale.
    bad += [f"{k[0]} between {sorted(k[1])} reported {seen.get(k, 0)} times, expected once"
            for k in sorted(DRC_EXCEPTIONS, key=lambda k: (k[0], sorted(k[1])))
            if seen.get(k, 0) != 1]
    bad += [f'unconnected: {u.get("description", u)}' for u in report["unconnected_items"]]
    return bad


@pytest.mark.committed_board
@_needs_kicad_cli
def test_the_committed_board_passes_its_own_drc():
    """`kicad-cli pcb drc --severity-all` with the board's own rules (shook.kicad_pro): no
    violation outside DRC_EXCEPTIONS and nothing unconnected. Run on a scratch copy
    (dfm_check.run_board_drc()), so no report lands in-tree."""
    bad = _unexpected(dfm_check.run_board_drc())
    assert not bad, f"{len(bad)} DRC finding(s) outside the exception list:\n" + "\n".join(bad)


@pytest.mark.committed_board
@_needs_kicad_cli
def test_the_committed_board_passes_the_dfm_check():
    """The same, with the fab's published figures added (hardware/shook/fab/fab-dfm.kicad_dru,
    appended on a scratch copy with black mask's bridge set -- dfm_check.run_dfm(), the
    procedure that file's header gives): silk-to-pad, text height and stroke, hole and edge
    clearances, mask bridge."""
    bad = _unexpected(dfm_check.run_dfm())
    assert not bad, f"{len(bad)} DFM finding(s) outside the exception list:\n" + "\n".join(bad)


@pytest.mark.committed_board
def test_every_silkscreen_reference_meets_the_fabs_minimums():
    """Read from the board, not from DRC: every visible Reference is at least PCBWay's 0.8 mm
    high ("Minimum Character Height (Legend) 0.8mm", pcbway.com/capabilities.html, read
    2026-12-06) with at least a 0.15 mm stroke (both fabs' least line), all the same height,
    and every footprint silkscreen line is at least 0.15 mm, bar a stroke the generator keeps
    at the library's width because widening it would cross the board edge (none today)."""
    text = BOARD.read_text()
    refs = re.findall(r'\(property "Reference" "([^"]+)"\s*\(at [^)]*\)\s*\(layer "F\.SilkS"\)'
                      r'(\s*\(hide yes\))?\s*\(uuid "[^"]+"\)\s*\(effects\s*\(font\s*'
                      r'\(size ([\d.]+) ([\d.]+)\)\s*\(thickness ([\d.]+)\)', text)
    assert len(refs) == len(_placed_footprints(text)), "parsed fewer references than footprints"
    shown = [(r, float(h), float(w), float(t)) for r, hide, h, w, t in refs if not hide]
    assert len(shown) > 0.8 * len(refs), f"only {len(shown)} of {len(refs)} references shown"
    assert {(h, w) for _r, h, w, _t in shown} == {(0.8, 0.8)}, "reference heights differ"
    thin = [r for r, _h, _w, t in shown if t < 0.15]
    assert not thin, f"references with a stroke under 0.15 mm: {thin}"
    widths = []
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        for m in re.finditer(r"\(fp_(?:line|rect|circle|arc|poly)\b", block):
            g = _find_balanced(block, m.start())
            if '(layer "F.SilkS")' in g:
                widths.append(float(re.search(r"\(width ([\d.]+)\)", g).group(1)))
    assert len(widths) > 1000, f"parsed only {len(widths)} silkscreen strokes"
    assert min(widths) >= 0.15, f"a footprint silkscreen stroke is {min(widths)} mm"


#: The references the silkscreen pass hides for want of a clear place (fab-prep Task 3,
#: 2026-12-06), each by what it IS -- (library id, value, the nets on its pads) -- never by
#: designator. hardware/shook/floorplan.md, "Hidden silkscreen references", names them for
#: Task 7's fab-look. Pinned exactly, so a regression cannot hide more without this failing
#: (and an improvement that shows one more updates this list and that section together).
_R = "Resistor_SMD:R_0603_1608Metric"
_C = "Capacitor_SMD:C_0603_1608Metric"
HIDDEN_REFERENCES = sorted([
    (_C, "0.1uF", ("+5V5", "AGND")),               # marker SPDT bypass, output-buffer column
    (_C, "0.1uF", ("AGND", "TEST_BTN")),           # TEST button cap
    (_BOLT_HOLE_FP, "M2 captive-bolt clearance", ()),             # under the sensor
    (_R, "158k", ("LPF_A", "OUT_SUM")),            # output low-pass, first R
    (_R, "237k", ("+3V0REF", "PACK_REF")),         # hold-timer PACK_REF divider, top
    (_R, "23.2k", ("+3V0REF", "MARK_V")),          # MARK_V divider, top
    (_R, "69.8k", ("VBAT", "VBAT_SENSE")),         # gauge VBAT_SENSE divider, top (Task 9b: was 698k)
    (_R, "10.0k", ("AGND", "VBAT_SENSE")),         # gauge VBAT_SENSE divider, bottom (was 100k)
    (_R, "243k", ("+3V0REF", "GAUGE1_REF")),       # gauge threshold ladder
    (_R, "226k", ("+3V0REF", "GAUGE2_REF")),
    (_R, "210k", ("+3V0REF", "GAUGE3_REF")),
    # The 2026-12-08 reroute (design-review.md row 28): the Y converter's bias divider, top,
    # now packed in its converter's cluster beside the 22 nF; and the SUMV->COMB_AVG
    # resistor, which the reshuffled detector rows put between two parts with no clear side.
    # The max network's Y diode, hidden until then, is shown again. 13 -> 14.
    (_R, "100k", ("+5V5", "BIAS_Y")),
    (_R, "140k", ("COMB_AVG", "SUMV")),
    # Round 2 of the 2026-12-08 review: U6's own 0.1 uF left the sensor shelf's loose rows
    # for U6's side (opamp_bypass_cluster()), the rows below repacked, and the Y-axis
    # high-pass filter's 300 pF, hidden until then, is shown again. 14 -> 13.
])


@pytest.mark.committed_board
def test_the_hidden_references_are_exactly_the_known_thirteen():
    text = BOARD.read_text()
    hidden = []
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        ref_prop = _find_balanced(block, block.index('(property "Reference"'))
        if "(hide yes)" not in ref_prop:
            continue
        lib = re.match(r'\(footprint "([^"]+)"', block).group(1)
        value = re.search(r'\(property "Value" "([^"]*)"', block).group(1)
        nets = tuple(sorted(set(re.findall(r'\(pad "[^"]*"(?:(?!\(pad ).)*?\(net (?:\d+ )?"([^"]+)"\)',
                                           block, re.S))))
        hidden.append((lib, value, nets))
    assert sorted(hidden) == HIDDEN_REFERENCES, (
        f"{len(hidden)} hidden references, expected {len(HIDDEN_REFERENCES)}:\n"
        f"  newly hidden: {sorted(set(hidden) - set(HIDDEN_REFERENCES))}\n"
        f"  now shown:    {sorted(set(HIDDEN_REFERENCES) - set(hidden))}")


# ---------------------------------------------------------------------------
# The sensor's own capacitors beside it, and what may stand under the lid's clamp pillar
# (fab-prep Task 8b, 2026-12-07; owner decision "Move them close")
# ---------------------------------------------------------------------------
from hardware.gen.gen_shook_pcb import (  # noqa: E402
    enclosure_sensor_geometry,
    part_heights_mm,
    sensor_band_conflicts,
)


def _sensor_pins_by_name() -> tuple[str, dict[str, str]]:
    """(the sensor's reference, {datasheet pin name: pad number}). The sensor is the part on
    the board with the ADXL354's own footprint; its pin names are the schematic's, read from
    the exported netlist's `(pinfunction ...)`, never typed here as numbers."""
    from hardware.gen.check_shook_netlist import _NODE_RE
    from tests.test_netlist import NETLIST, _ensure_netlist
    _ensure_netlist()
    (sensor,) = [r for r, lib, *_rest in _placed_footprints(BOARD.read_text())
                 if lib == _SENSOR_FP]
    names = {fn.rsplit("_", 1)[0]: pin for ref, pin, fn, _t in _NODE_RE.findall(NETLIST.read_text())
             if ref == sensor}
    assert len(names) == 14, f"read {len(names)} named pins for {sensor}, the ADXL354 has 14"
    return sensor, names


def _figure_58_found(text: str) -> dict[tuple[str, str], tuple[str, float] | None]:
    """{(supply pin name, capacitor value): (capacitor reference, distance mm) or None} on the
    board `text`: for each of the sensor's four supply pins and each value Figure 58 draws
    there, the nearest capacitor of that value between the pin's net and AGND, pad centre to
    pad centre (derived from the board's own geometry). Resolved by pin NAME, net and value,
    never by designator."""
    from hardware.gen import gen_shook_pcb as G
    sensor, names = _sensor_pins_by_name()
    pads = read_pads(text)
    values = {r: v for r, lib, _x, _y, _rot, v in _placed_footprints(text)
              if lib.startswith("Capacitor_")}
    nets: dict[str, set] = {}
    for p in pads:
        if p.ref in values:
            nets.setdefault(p.ref, set()).add(p.net)
    found = {}
    for pin_name in G.SENSOR_SUPPLY_PINS:
        (pin,) = [p for p in pads if p.ref == sensor and p.num == names[pin_name]]
        for value in G.FIGURE_58_PAIR:
            hits = [(math.dist((p.x, p.y), (pin.x, pin.y)), p.ref) for p in pads
                    if values.get(p.ref) == value and p.net == pin.net
                    and nets[p.ref] == {pin.net, "AGND"}]
            found[(pin_name, value)] = (min(hits)[1], min(hits)[0]) if hits else None
    return found


def _figure_58_problems(text: str) -> list[str]:
    """Everything on the board `text` that falls short of ADXL354 Rev. B Figure 58 (p. 22) as
    placed here: each supply pin's 0.1 uF and 1 uF present, each within its limit
    (`SENSOR_CAP_MAX_MM`), the 0.1 uF the nearer of the two, and no capacitor serving two
    pins -- VSUPPLY and VDDIO are the same net, so the nearest-by-net search could otherwise
    count one pair twice."""
    from hardware.gen import gen_shook_pcb as G
    found = _figure_58_found(text)
    out = []
    for (pin_name, value), hit in sorted(found.items()):
        limit = G.SENSOR_CAP_MAX_MM[(pin_name, value)]
        if hit is None:
            out.append(f"{pin_name}: no {value} capacitor to AGND on its net")
        elif hit[1] > limit + 1e-9:
            out.append(f"{pin_name}: its {value} ({hit[0]}) is {hit[1]:.2f} mm away, "
                       f"limit {limit} mm")
    for pin_name in G.SENSOR_SUPPLY_PINS:
        near, far = (found[(pin_name, v)] for v in G.FIGURE_58_PAIR)
        if near and far and near[1] >= far[1]:
            out.append(f"{pin_name}: its {G.FIGURE_58_PAIR[0]} ({near[0]}, {near[1]:.2f} mm) is "
                       f"not nearer than its {G.FIGURE_58_PAIR[1]} ({far[0]}, {far[1]:.2f} mm)")
    refs = [hit[0] for hit in found.values() if hit]
    shared = sorted({r for r in refs if refs.count(r) > 1})
    if shared:
        out.append(f"capacitors counted for two pins: {shared}")
    return out


def _with_footprint_moved(text: str, ref: str, x: float, y: float) -> str:
    """The board `text` with `ref`'s footprint origin moved to (x, y) -- its pads move with
    it, since read_pads() places them from the footprint's own `(at ...)`."""
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        if re.search(r'\(property "Reference" "%s"' % re.escape(ref), block):
            at = re.search(r"\(at [-\d.]+ [-\d.]+", block)
            moved = block[:at.start()] + f"(at {x} {y}" + block[at.end():]
            return text[:i + 1] + moved + text[i + 1 + len(block):]
        i += 1
    raise AssertionError(f"no footprint {ref} on the board")


@pytest.mark.committed_board
def test_each_sensor_supply_pin_has_figure_58s_pair_beside_it():
    """ADXL354 data sheet Rev. B, p. 22, Figure 58 (read 2026-12-06 from a local copy not kept
    in the repo): 0.1 uF in parallel with 1 uF from each of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO
    to ground. Owner decision 2026-12-07 (fab-prep Task 8c): match it exactly. Until then the
    board carried one 0.1 uF per supply net and none at VDDIO (kicad-happy DC-001; Task 8b's
    "one at each supply pin" misread the figure). Each capacitor beside its own pin, the
    0.1 uF nearest (`_figure_58_problems()`)."""
    problems = _figure_58_problems(BOARD.read_text())
    assert not problems, "short of Figure 58:\n  " + "\n  ".join(problems)


@pytest.mark.committed_board
def test_the_figure_58_check_sees_a_capacitor_moved_away_or_missing():
    """Controls for the check above, on the committed board with one thing broken each: a
    capacitor the check found is moved 30 mm away, or its value is changed. Each must be
    reported, by pin -- a check that passes these would pass a board with no decoupling."""
    from hardware.gen import gen_shook_pcb as G
    text = BOARD.read_text()
    found = _figure_58_found(text)
    for pin_name in G.SENSOR_SUPPLY_PINS:
        for value in G.FIGURE_58_PAIR:
            ref, _d = found[(pin_name, value)]
            problems = _figure_58_problems(_with_footprint_moved(text, ref, 60.0, 30.0))
            assert any(p.startswith(f"{pin_name}:") or "two pins" in p for p in problems), (
                f"moving {pin_name}'s {value} ({ref}) 30 mm away was not reported: {problems}")
    ref, _d = found[("V1P8ANA", "1uF")]
    renamed = re.sub(r'(\(property "Reference" "%s"(?:(?!\(footprint ).)*?\(property "Value" ")1uF"'
                     % re.escape(ref), r'\g<1>0.1uF"', text, count=1, flags=re.S)
    assert renamed != text, "the value-change control changed nothing"
    assert "V1P8ANA: no 1uF capacitor to AGND on its net" in _figure_58_problems(renamed)


def test_the_sensor_capacitor_limits_are_the_rule_bar_two_named_allowances():
    """Every Figure 58 capacitor is held to SENSOR_DECOUPLING_MAX_MM except the two at the ends
    of the column right of the sensor (SENSOR_COLUMN_END_MAX_MM, derived in its comment). The
    VDDIO allowance of Task 8b (9.25 mm, to VSUPPLY's capacitor across the package) is retired:
    VDDIO now has its own pair."""
    from hardware.gen import gen_shook_pcb as G
    allowances = {k: v for k, v in G.SENSOR_CAP_MAX_MM.items() if v != G.SENSOR_DECOUPLING_MAX_MM}
    assert allowances == {("VSUPPLY", "1uF"): G.SENSOR_COLUMN_END_MAX_MM,
                          ("V1P8DIG", "1uF"): G.SENSOR_COLUMN_END_MAX_MM}
    assert set(G.SENSOR_CAP_MAX_MM) == {(p, v) for p in G.SENSOR_SUPPLY_PINS
                                        for v in G.FIGURE_58_PAIR}
    assert G.SENSOR_DECOUPLING_MAX_MM < G.SENSOR_COLUMN_END_MAX_MM < 3.5
    for retired in ("SENSOR_VDDIO_MAX_MM", "SENSOR_PIN_DECOUPLING_MAX_MM"):
        assert not hasattr(G, retired), f"{retired} is retired with Task 8c"


@pytest.mark.committed_board
def test_no_via_reaches_into_the_sensors_pads():
    """The sensor's LCC joints are the ones least able to take a starved fillet, so none of
    its 14 pads may have a via reaching into it (kicad-happy VP-001; the measure is
    `tests/test_routing.py::vias_reaching_into_smd_pads`, with its own controls)."""
    from tests.test_routing import vias_reaching_into_smd_pads
    text = BOARD.read_text()
    (sensor,) = [r for r, lib, *_rest in _placed_footprints(text) if lib == _SENSOR_FP]
    hits = [h for h in vias_reaching_into_smd_pads(text)
            if re.search(r": ([^.\s]+)\.", h).group(1) == sensor]
    assert not hits, "vias in the sensor's pads:\n  " + "\n  ".join(hits)


def test_the_sensor_band_model_reads_the_enclosures_own_geometry():
    """gen_shook_pcb.py reads the pillar and boss out of enclosure/gen_enclosure.py's source
    (the board generator must not need the CAD stack); this checks what it read against the
    enclosure module itself, imported."""
    ge = pytest.importorskip("enclosure.gen_enclosure")
    band = enclosure_sensor_geometry()
    assert band.pillar_xy == ge.sensor_clamp_centre()
    assert band.neck_r == ge.PILLAR_NECK_D_MM / 2
    assert band.fat_r == ge.PILLAR_FAT_D_MM / 2
    assert band.step_h == ge.PILLAR_NECK_H_MM
    assert band.clearance == ge.PILLAR_CLEARANCE_MM
    assert band.boss_xy == ge.boss_centres()[0]
    assert band.boss_r == ge.BOSS_D_MM / 2


def _band_part(name, lib_mod, x, y, rot=0.0):
    """A synthetic placed part for the model's controls: (name, courtyard box, height, THT)."""
    from hardware.gen.gen_shook_pcb import has_through_hole_leads
    return (name, _placed_courtyard(lib_mod, x, y, rot), part_heights_mm()[lib_mod][0],
            has_through_hole_leads(*lib_mod.split(":", 1)))


def test_the_sensor_band_model_flags_what_it_is_for():
    """Positive and negative controls, board-free. The pillar's neck reaches the board, so
    nothing may stand under it; its fat stage steps out `step_h` above the board, so only a
    part that short (with the pillar's own clearance) may stand under that; the boss is under
    the board, so it meets only leads that come through it."""
    band = enclosure_sensor_geometry()
    px, py = band.pillar_xy
    bx, by = band.boss_xy
    c0603, film, header = (_C, "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
                           "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical")

    def flags(*part):
        return " | ".join(sensor_band_conflicts([_band_part(*part)], band))

    # an 0603 centred on the neck
    assert "neck" in flags("on the neck", c0603, px, py)
    # the same 0603 under the fat stage but clear of the neck: 0.8 mm under a 2.5 mm step
    assert flags("short, under the fat", c0603, px + band.neck_r + band.clearance + 1.6, py) == ""
    # a 9 mm film cap under the fat stage on the side away from the boss (its courtyard's
    # bottom edge 3 mm short of the pillar's axis, so clear of the neck and of the boss)
    assert "fat stage" in flags("tall, under the fat", film, px - 2.0, py - 3.0 - 2.5)
    assert "boss" not in flags("tall, under the fat", film, px - 2.0, py - 3.0 - 2.5)
    # an 0603 over the boss but clear of the pillar: the boss is under the board
    assert flags("SMD over the boss", c0603, bx + band.boss_r - 1.0, by + 1.0) == ""
    # a through-hole header there: its leads come through onto the boss
    assert "boss" in flags("THT over the boss", header, bx + band.boss_r - 1.0, by + 1.0)
    # and well clear of both, nothing
    assert flags("far", film, bx + 20.0, by + 20.0) == ""
    # ON THE BOTTOM FACE (fab-prep Task 8c, review minor 6): the boss meets any part there, the
    # pillar none. An 0603 over the boss, flagged although it has no leads ...
    def flags_bottom(*part):
        return " | ".join(sensor_band_conflicts([(*_band_part(*part), True)], band))

    assert "bottom face" in flags_bottom("SMD under the board", c0603, bx + band.boss_r - 1.0,
                                         by + 1.0)
    # ... and the tall film cap that the fat stage flags on top (its courtyard clear of the boss,
    # asserted above): on the bottom face the pillar cannot reach it.
    assert flags_bottom("tall, under the board", film, px - 2.0, py - 3.0 - 2.5) == ""


def _bottom_face_refs(text: str) -> set[str]:
    """References of every footprint placed on the bottom face (`(layer "B.Cu")` as the
    footprint's own layer, its first child). This board has none; the band check reads it
    rather than assuming it."""
    out = set()
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        if re.match(r'\(footprint "[^"]+"\s*\(layer "B\.Cu"\)', block):
            out.add(re.search(r'\(property "Reference" "([^"]+)"', block).group(1))
    return out


def test_the_bottom_face_reader_sees_a_bottom_face_part():
    """Control for _bottom_face_refs(): the committed board's first footprint, moved to B.Cu
    in a copy, is seen; the committed board itself has none."""
    text = BOARD.read_text()
    assert _bottom_face_refs(text) == set()
    i = text.index("\t(footprint ")
    block = _find_balanced(text, i + 1)
    ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
    flipped = text[:i + 1] + block.replace('(layer "F.Cu")', '(layer "B.Cu")', 1) \
        + text[i + 1 + len(block):]
    assert _bottom_face_refs(flipped) == {ref}


@pytest.mark.committed_board
def test_every_part_clears_the_clamp_pillar_and_the_sensor_boss():
    """The rule that replaces "the sensor band is for the sensor alone" (floorplan.md, "What
    did not change", until fab-prep Task 8b): any part may stand near the sensor if it clears
    the lid's clamp pillar (by the pillar's own neck, step height and clearance) and puts no
    lead through the board onto the captive-bolt boss. Heights are PART_HEIGHTS_MM's; the
    pillar and boss are the enclosure generator's. The sensor and the bolt hole under it are
    what the two are built round, and are left out."""
    band = enclosure_sensor_geometry()
    heights = part_heights_mm()
    th = {p.ref for p in _pads() if p.is_th and not p.npth}
    text = BOARD.read_text()
    bottom = _bottom_face_refs(text)
    parts = []
    for ref, libmod, x, y, rot, _v in _placed_footprints(text):
        if libmod == _SENSOR_FP or (libmod == _BOLT_HOLE_FP and (x, y) == band.boss_xy):
            continue
        parts.append((ref, _placed_courtyard(libmod, x, y, rot), heights[libmod][0], ref in th,
                      ref in bottom))
    near = [p for p in parts if p[1] is not None
            and math.dist(((p[1][0] + p[1][2]) / 2, (p[1][1] + p[1][3]) / 2), band.boss_xy)
            < band.boss_r + 3.0]
    assert len(near) >= 3, f"only {len(near)} parts near the sensor -- the check sees nothing"
    bad = sensor_band_conflicts(parts, band)
    assert not bad, "parts the clamp pillar or the sensor boss would meet:\n  " + "\n  ".join(bad)


def test_the_sensor_capacitors_grid_is_the_routers():
    """`SENSOR_CAP_GRID_MM` is stated in the generator, which does not import the router; this
    is what keeps it the router's `GRID` (fab-prep Task 8b)."""
    import gen_shook_pcb as G  # noqa: PLC0415
    import shook_router as R  # noqa: PLC0415
    assert G.SENSOR_CAP_GRID_MM == R.GRID


@pytest.mark.committed_board
def test_each_paired_bias_divider_sits_as_one_pair():
    """fab-prep Task 8b (`PAIRED_BIAS_DIVIDER_NETS`): a named LTC1966 bias divider's two
    resistors stand side by side, one row_cluster pitch apart -- not split across the Detector
    shelf's rows, as `BIAS_Z`'s was (34 mm, a ~70 mm route). Found by net, never designator."""
    from hardware.gen.gen_shook_pcb import CLUSTER_GAP, PAIRED_BIAS_DIVIDER_NETS
    text = BOARD.read_text()
    placed = {r: (lib, x, y, rot) for r, lib, x, y, rot, _v in _placed_footprints(text)}
    pads = read_pads(text)
    assert PAIRED_BIAS_DIVIDER_NETS, "nothing to check"
    for net in PAIRED_BIAS_DIVIDER_NETS:
        res = sorted({p.ref for p in pads if p.net == net
                      and placed[p.ref][0].startswith("Resistor_")})
        assert len(res) == 2, f"expected a two-resistor divider on {net}, found {res}"
        (la, xa, ya, _ra), (lb, xb, yb, _rb) = placed[res[0]], placed[res[1]]
        box = _placed_courtyard(la, 0.0, 0.0, 0.0)
        pitch = (box[2] - box[0]) + CLUSTER_GAP
        assert ya == yb and abs(abs(xa - xb) - pitch) < 0.01, (
            f"{net} divider {res}: at ({xa}, {ya}) and ({xb}, {yb}), not one pair "
            f"{pitch:.2f} mm apart")


# ---------------------------------------------------------------------------
# The 2026-12-08 reroute (owner-approved layout-review fixes; design-review.md row 28)
# ---------------------------------------------------------------------------
#: R1. LTC1966 data sheet 1966fb, "Capacitor Type Selection" (CITED): "If the self resonant
#: frequency of the averaging capacitor is 1MHz or less, a second smaller capacitor should be
#: added in parallel ... A capacitor 100 times smaller than the averaging capacitor". 2.2 uF
#: / 100 = 22 nF, C0G (owner). "Within 2 mm of pin 5" is the owner's figure, pad centre to pad
#: centre, as every distance in this file is measured.
RMS_HF_CAP = "22nF"
RMS_HF_CAP_DIELECTRIC = "C0G"
RMS_HF_CAP_MAX_MM = 2.0
#: N9. The output clamp's own +5V5 capacitor: 0.1 uF within 2 mm of its +5V5 pin (owner's
#: figure). Until the reroute the nearest was 21.3 mm of track away (the layout review's
#: decap measurement, derived).
CLAMP_BYPASS_CAP = "0.1uF"
CLAMP_BYPASS_MAX_MM = 2.0


def _caps_between(text: str, value: str, net: str, other: str = "AGND"):
    """[(reference, the pad on `net`)] for every capacitor of `value` between `net` and
    `other` on the board `text` -- by footprint class, value and nets, never by designator."""
    caps = {r for r, lib, _x, _y, _rot, v in _placed_footprints(text)
            if lib.startswith("Capacitor_") and v == value}
    pads = [p for p in read_pads(text) if p.ref in caps]
    nets: dict[str, set] = {}
    for p in pads:
        nets.setdefault(p.ref, set()).add(p.net)
    return [(p.ref, p) for p in pads if p.net == net and nets[p.ref] == {net, other}]


def _rms_hf_cap_problems(text: str, bom: dict | None = None) -> list[str]:
    """Where an LTC1966's OUT (pin 5) lacks its 22 nF C0G to AGND within RMS_HF_CAP_MAX_MM on
    the board `text`. The converter is the IC with `RMSIN_<axis>` on pad 2; its OUT net is
    read from pad 5, not assumed; the dielectric from `bom`, by default the committed BOM a
    purchaser reads."""
    from tests.test_bom import _bom_rows
    bom = _bom_rows() if bom is None else bom
    pads = read_pads(text)
    out = []
    for axis in ("X", "Y", "Z"):
        conv = {p.ref for p in pads if p.num == "2" and p.net == f"RMSIN_{axis}"
                and p.ref.startswith("U")}
        if len(conv) != 1:
            out.append(f"{axis}: expected one converter with RMSIN_{axis} on pad 2, got {conv}")
            continue
        (pin5,) = [p for p in pads if p.ref in conv and p.num == "5"]
        hits = sorted((math.dist((c.x, c.y), (pin5.x, pin5.y)), r)
                      for r, c in _caps_between(text, RMS_HF_CAP, pin5.net))
        if not hits:
            out.append(f"{axis}: no {RMS_HF_CAP} capacitor from {pin5.net} to AGND")
            continue
        d, ref = hits[0]
        if d > RMS_HF_CAP_MAX_MM + 1e-9:
            out.append(f"{axis}: its {RMS_HF_CAP} ({ref}) is {d:.2f} mm from OUT, "
                       f"limit {RMS_HF_CAP_MAX_MM} mm")
        if bom[ref]["Dielectric"] != RMS_HF_CAP_DIELECTRIC:
            out.append(f"{axis}: its {RMS_HF_CAP} ({ref}) is {bom[ref]['Dielectric']!r} "
                       f"in the BOM, not {RMS_HF_CAP_DIELECTRIC}")
    return out


@pytest.mark.committed_board
def test_each_rms_converters_out_has_its_22nf_c0g_beside_it():
    """R1 of the 2026-12-08 layout review: each RMS_* net carries a 22 nF C0G to AGND within
    2 mm of its converter's OUT pin (see RMS_HF_CAP_MAX_MM for the datasheet passage)."""
    problems = _rms_hf_cap_problems(BOARD.read_text())
    assert not problems, "\n  ".join([""] + problems)


@pytest.mark.committed_board
def test_the_22nf_check_sees_a_capacitor_moved_away_or_missing():
    """Controls: each converter's 22 nF moved 30 mm off, its value changed, or its dielectric
    in the BOM changed to X7R, is reported for that axis -- a check that passes these would
    pass a board without R1."""
    from tests.test_bom import _bom_rows
    text = BOARD.read_text()
    pads = read_pads(text)
    bom = _bom_rows()
    for axis in ("X", "Y", "Z"):
        (conv,) = {p.ref for p in pads if p.num == "2" and p.net == f"RMSIN_{axis}"
                   and p.ref.startswith("U")}
        (pin5,) = [p for p in pads if p.ref == conv and p.num == "5"]
        ((ref, _p),) = [(r, c) for r, c in _caps_between(text, RMS_HF_CAP, pin5.net)]
        moved = _rms_hf_cap_problems(_with_footprint_moved(text, ref, 60.0, 60.0))
        assert any(p.startswith(f"{axis}:") and "mm from OUT" in p for p in moved), moved
        renamed = re.sub(r'(\(property "Reference" "%s"(?:(?!\(footprint ).)*?'
                         r'\(property "Value" ")22nF"' % re.escape(ref), r'\g<1>22pF"', text,
                         count=1, flags=re.S)
        assert renamed != text, "the value-change control changed nothing"
        assert f"{axis}: no 22nF capacitor from {pin5.net} to AGND" in _rms_hf_cap_problems(renamed)
        assert bom[ref]["Dielectric"] == RMS_HF_CAP_DIELECTRIC, (ref, bom[ref]["Dielectric"])
        x7r = {**bom, ref: {**bom[ref], "Dielectric": "X7R"}}
        assert _rms_hf_cap_problems(text, x7r) == [
            f"{axis}: its {RMS_HF_CAP} ({ref}) is 'X7R' in the BOM, not {RMS_HF_CAP_DIELECTRIC}"]


def _clamp_bypass_problems(text: str) -> list[str]:
    """Where the output clamp's +5V5 pin lacks a 0.1 uF to AGND within CLAMP_BYPASS_MAX_MM on
    the board `text`. The clamp is the three-pad part joining AGND, +5V5 and SHOOK_OUT (the
    BAT54S at the BNC), found by its nets."""
    pads = read_pads(text)
    by_ref: dict[str, list] = {}
    for p in pads:
        by_ref.setdefault(p.ref, []).append(p)
    clamps = [r for r, ps in by_ref.items()
              if len(ps) == 3 and {p.net for p in ps} == {"AGND", "+5V5", "SHOOK_OUT"}]
    if len(clamps) != 1:
        return [f"expected one output clamp on AGND/+5V5/SHOOK_OUT, found {clamps}"]
    (pin,) = [p for p in by_ref[clamps[0]] if p.net == "+5V5"]
    hits = sorted((math.dist((c.x, c.y), (pin.x, pin.y)), r)
                  for r, c in _caps_between(text, CLAMP_BYPASS_CAP, "+5V5"))
    if not hits or hits[0][0] > CLAMP_BYPASS_MAX_MM + 1e-9:
        near = f"nearest {hits[0][1]} at {hits[0][0]:.2f} mm" if hits else "none on the board"
        return [f"clamp {clamps[0]}: no {CLAMP_BYPASS_CAP} within {CLAMP_BYPASS_MAX_MM} mm of "
                f"its +5V5 pin ({near})"]
    return []


@pytest.mark.committed_board
def test_the_output_clamp_has_its_own_5v5_capacitor():
    """N9 of the 2026-12-08 layout review: the BNC clamp's +5V5 pin has a 0.1 uF to AGND
    within 2 mm, so a clamped transient on SHOOK_OUT returns locally rather than through
    21 mm of +5V5 track to the nearest bypass."""
    problems = _clamp_bypass_problems(BOARD.read_text())
    assert not problems, problems


@pytest.mark.committed_board
def test_the_clamp_check_sees_its_capacitor_moved_away():
    """Control: the capacitor the check finds, moved 30 mm off, is reported."""
    text = BOARD.read_text()
    pads = read_pads(text)
    (clamp,) = {p.ref for p in pads if p.net == "SHOOK_OUT" and p.ref.startswith("D")}
    (pin,) = [p for p in pads if p.ref == clamp and p.net == "+5V5"]
    _d, ref = min((math.dist((c.x, c.y), (pin.x, pin.y)), r)
                  for r, c in _caps_between(text, CLAMP_BYPASS_CAP, "+5V5"))
    problems = _clamp_bypass_problems(_with_footprint_moved(text, ref, 60.0, 60.0))
    assert problems and "no 0.1uF within" in problems[0], problems


#: R2. No copper of any net within this radius of a chair-bonded mounting hole's centre, on
#: F.Cu or B.Cu, mm -- the owner's figure (2026-12-08), restated here rather than imported so a
#: change to the router cannot move what this test enforces. Derived in
#: shook_router.HOLE_COPPER_KEEPOUT_R from enclosure/README.md: the DIN 125 M2 washer that may
#: sit on the top face at H2-H4 ("5mm OD/2.5mm radius"); the bushing on the bottom face is
#: inside it.
HOLE_KEEPOUT_R_MM = 2.5
#: The sensor's own pads round H1 are exempt from HOLE_KEEPOUT_R_MM (see the test), but not
#: without a floor: the nearest of them is 1.90 mm from the hole's centre on the board today
#: (pad rectangle to centre, derived), and a footprint change that brought one nearer than
#: this is a new geometry to reason about, not the one the exemption was written for (round 2
#: of the 2026-12-08 layout review, D2).
SENSOR_PAD_HOLE_FLOOR_MM = 1.85
_VIA_AT_RE = re.compile(r'\(via\s+\(at ([-\d.]+) ([-\d.]+)\)\s+\(size ([-\d.]+)\)')


def _hole_keepout_intrusions(text: str) -> list[str]:
    """Copper on F.Cu or B.Cu within HOLE_KEEPOUT_R_MM of an unplated hole's centre on the
    board `text`: track edges, via pads, pads (their rectangle -- conservative for round
    ones) and any copper zone on an outer layer. The ONE exception is by footprint and place:
    the sensor's own pads round the hole it is centred on (see the test's docstring), which
    may come no nearer than SENSOR_PAD_HOLE_FLOOR_MM."""
    from hardware.gen.shook_router import parse_segments
    pads = read_pads(text)
    lib_of = {r: lib for r, lib, *_rest in _placed_footprints(text)}
    sensor_at = {(x, y) for _r, lib, x, y, _rot, _v in _placed_footprints(text)
                 if lib == _SENSOR_FP}
    holes = [(p.x, p.y) for p in pads if p.npth]
    out = []
    if not holes:
        return ["no unplated hole on the board: the check looked at nothing"]
    for hx, hy in holes:
        for x1, y1, x2, y2, w, layer, net in parse_segments(text):
            dx, dy = x2 - x1, y2 - y1
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((hx - x1) * dx + (hy - y1) * dy) / L2))
            d = math.hypot(x1 + t * dx - hx, y1 + t * dy - hy) - w / 2
            if d < HOLE_KEEPOUT_R_MM:
                out.append(f"({hx}, {hy}): {layer} track of {net} at {d:.3f} mm")
        for m in _VIA_AT_RE.finditer(text):
            x, y, size = (float(v) for v in m.groups())
            d = math.hypot(x - hx, y - hy) - size / 2
            if d < HOLE_KEEPOUT_R_MM:
                out.append(f"({hx}, {hy}): via at ({x}, {y}), {d:.3f} mm")
        for p in pads:
            if p.npth or not ('"F.Cu"' in p.layers or '"B.Cu"' in p.layers or p.is_th
                              or "*.Cu" in p.layers):
                continue
            gx = max(abs(hx - p.x) - p.w / 2, 0.0)
            gy = max(abs(hy - p.y) - p.h / 2, 0.0)
            d = math.hypot(gx, gy)
            if lib_of.get(p.ref) == _SENSOR_FP and (hx, hy) in sensor_at:
                if d < SENSOR_PAD_HOLE_FLOOR_MM:
                    out.append(f"({hx}, {hy}): sensor pad {p.ref}.{p.num} at {d:.3f} mm, "
                               f"under the exemption's {SENSOR_PAD_HOLE_FLOOR_MM} mm floor")
                continue
            if d < HOLE_KEEPOUT_R_MM:
                out.append(f"({hx}, {hy}): pad {p.ref}.{p.num} ({p.net}) at {d:.3f} mm")
    i = 0
    while (i := text.find("\t(zone", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        if "(keepout" not in block and re.search(r'\(layers? [^)]*"[FB]\.Cu"', block):
            out.append("a copper zone on an outer layer: " + block.splitlines()[0][:60])
    return out


@pytest.mark.committed_board
def test_no_copper_within_the_keepout_of_a_chair_bonded_hole():
    """R2 of the 2026-12-08 layout review. Each of the four captive-bolt holes is bonded to
    the primate chair (the bushing in its boss is bolted to it: enclosure/gen_enclosure.py,
    the comment above LINER_KEEPOUT_R_MM), and on 067a328 a signal ran 1.40 mm from two of
    them with only solder mask between it and chair potential (derived from the routed board).

    The one exception is the sensor's own pads round H1, where it sits over the captive bolt
    by design (floorplan.md, "Why the bolt sits where the sensor is"): placement's, not the
    router's, and nothing metal reaches them -- at that hole no fastener may bear on the top
    face (enclosure/README.md: it "must never be torqued down against the PCB's top surface"),
    so the only metal there is the M2 shank inside the 2.2 mm hole, and the lid's clamp pillar
    is resin. Tracks and vias are kept out there too."""
    problems = _hole_keepout_intrusions(BOARD.read_text())
    assert not problems, "\n  ".join([""] + problems)


def test_the_hole_keepout_check_sees_a_track_a_via_and_a_pad():
    """Controls on a minimal board: one hole, with a track, a via and a pad each 2.4 mm from
    its centre (inside 2.5) -- each reported -- and the same three at 2.6 mm, none reported."""
    def board(gap):
        hole = ('\t(footprint "MountingHole:MountingHole_2.2mm_M2"\n\t\t(layer "F.Cu")\n'
                '\t\t(at 10 10)\n\t\t(property "Reference" "H9"\n\t\t)\n'
                '\t\t(property "Value" "hole"\n\t\t)\n'
                '\t\t(pad "" np_thru_hole circle\n\t\t\t(at 0 0)\n\t\t\t(size 2.2 2.2)\n'
                '\t\t\t(drill 2.2)\n\t\t\t(layers "*.Cu" "*.Mask")\n\t\t)\n\t)\n')
        part = ('\t(footprint "Resistor_SMD:R_0603_1608Metric"\n\t\t(layer "F.Cu")\n'
                f'\t\t(at 10 {10 - gap - 0.475})\n\t\t(property "Reference" "R9"\n\t\t)\n'
                '\t\t(property "Value" "1k"\n\t\t)\n'
                '\t\t(pad "1" smd roundrect\n\t\t\t(at 0 0)\n\t\t\t(size 0.8 0.95)\n'
                '\t\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n\t\t\t(net 1 "SIG")\n\t\t)\n\t)\n')
        seg = (f'\t(segment\n\t\t(start {10 + gap + 0.1} 5)\n\t\t(end {10 + gap + 0.1} 15)\n'
               '\t\t(width 0.2)\n\t\t(layer "B.Cu")\n\t\t(net 1)\n\t)\n')
        via = (f'\t(via\n\t\t(at {10 - gap - 0.3} 10)\n\t\t(size 0.6)\n\t\t(drill 0.3)\n'
               '\t\t(layers "F.Cu" "B.Cu")\n\t\t(net 1)\n\t)\n')
        return "(kicad_pcb\n\t(net 0 \"\")\n\t(net 1 \"SIG\")\n" + hole + part + seg + via + ")\n"
    near = _hole_keepout_intrusions(board(2.4))
    assert len(near) == 3 and any("track" in p for p in near) and any("via" in p for p in near) \
        and any("pad R9.1" in p for p in near), near
    assert _hole_keepout_intrusions(board(2.6)) == []


def test_the_sensor_pad_exemption_has_a_floor():
    """Control for D2: the sensor's footprint centred on a hole, with one pad 1.90 mm from the
    hole's centre (as on the board) -- exempt, not reported -- and the same pad at 1.80 mm,
    under SENSOR_PAD_HOLE_FLOOR_MM, reported. An exemption without a floor would pass both."""
    def board(gap):
        hole = ('\t(footprint "MountingHole:MountingHole_2.2mm_M2"\n\t\t(layer "F.Cu")\n'
                '\t\t(at 10 10)\n\t\t(property "Reference" "H9"\n\t\t)\n'
                '\t\t(property "Value" "hole"\n\t\t)\n'
                '\t\t(pad "" np_thru_hole circle\n\t\t\t(at 0 0)\n\t\t\t(size 2.2 2.2)\n'
                '\t\t\t(drill 2.2)\n\t\t\t(layers "*.Cu" "*.Mask")\n\t\t)\n\t)\n')
        sensor = (f'\t(footprint "{_SENSOR_FP}"\n\t\t(layer "F.Cu")\n'
                  '\t\t(at 10 10)\n\t\t(property "Reference" "U9"\n\t\t)\n'
                  '\t\t(property "Value" "ADXL354"\n\t\t)\n'
                  f'\t\t(pad "1" smd rect\n\t\t\t(at 0 {-(gap + 0.4)})\n\t\t\t(size 0.6 0.8)\n'
                  '\t\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n\t\t\t(net 1 "SIG")\n\t\t)\n\t)\n')
        return "(kicad_pcb\n\t(net 0 \"\")\n\t(net 1 \"SIG\")\n" + hole + sensor + ")\n"
    assert _hole_keepout_intrusions(board(1.9)) == []
    near = _hole_keepout_intrusions(board(1.8))
    assert len(near) == 1 and "sensor pad U9.1" in near[0] and "floor" in near[0], near


@pytest.mark.committed_board
def test_each_chair_bonded_hole_carries_a_keepout_rule_area():
    """DRC enforces R2 as well as the router: one rule area per unplated hole, on F.Cu and
    B.Cu, forbidding tracks, vias and copper pour, whose polygon clears HOLE_KEEPOUT_R_MM all
    round the hole's centre (shook_router.render_hole_keepouts()). Found by position."""
    text = BOARD.read_text()
    areas = []
    i = 0
    while (i := text.find("\t(zone", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        if "(keepout" in block:
            areas.append(block)
    holes = [(p.x, p.y) for p in read_pads(text) if p.npth]
    assert len(holes) == 4 and len(areas) == len(holes), (holes, len(areas))
    for hx, hy in holes:
        mine = []
        for a in areas:
            pts = [(float(x), float(y)) for x, y in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", a)]
            if pts and all(math.dist(p, (hx, hy)) < HOLE_KEEPOUT_R_MM + 0.5 for p in pts):
                mine.append((a, pts))
        assert len(mine) == 1, f"({hx}, {hy}): {len(mine)} rule areas round it"
        a, pts = mine[0]
        # The polygon's inscribed radius: the least distance from the centre to an edge.
        inner = min(_point_to_segment(hx, hy, pts[k], pts[(k + 1) % len(pts)])
                    for k in range(len(pts)))
        assert inner >= HOLE_KEEPOUT_R_MM - 1e-6, f"({hx}, {hy}): inscribed {inner:.4f} mm"
        assert re.search(r'\(layers "F\.Cu" "B\.Cu"\)', a), f"({hx}, {hy}): layers"
        for rule in ("tracks", "vias", "copperpour"):
            assert re.search(rf"\({rule} not_allowed\)", a), f"({hx}, {hy}): {rule} allowed"


def _point_to_segment(px, py, a, b):
    (x1, y1), (x2, y2) = a, b
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(x1 + t * dx - px, y1 + t * dy - py)
