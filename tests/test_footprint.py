"""The ADXL354 footprint's handedness, asserted against ADI's own published board layouts.

WHY THIS FILE EXISTS SEPARATELY FROM EVERY OTHER TEST HERE

Every other check in this project is blind to a mirrored ADXL354 footprint, and not by
oversight -- structurally. The E-14-1 land pattern is 4 pads on the left, 3 on the bottom,
4 on the right, 3 on the top, which is symmetric under x-negation. Mirror it and:

  * `gen_wl_xshook_footprints.self_check()` still passes -- it compares the emitted
    .kicad_mod against PIN_POSITIONS, and PIN_POSITIONS is what got mirrored.
  * `kicad-cli sch erc` still passes -- ERC never sees a footprint.
  * `kicad-cli pcb drc` still passes -- the copper is legal either way.
  * All 38 netlist/conversion/geometry/enclosure tests still pass -- they assert net
    TOPOLOGY, and topology is unchanged; the nets simply arrive at the wrong terminals.

The board is internally consistent in both handednesses. The only difference is that in one
of them the accelerometer's supply lands on its outputs. That surfaces exactly once, on an
assembled board, at a cost this project's own design review opens by naming: a 4-6 week
respin. So this is the one place where "it passes" has to mean "it was compared against
something outside this repository."

WHAT IT IS COMPARED AGAINST

`ADI_EVAL_PIN_XY_MILS` in the generator: the U1 pin coordinates from `301-735.ipc`, the
IPC-D-356A netlist ADI ships inside the EVAL-ADXL354Z Gerber package -- machine-readable
XY, exported from ADI's own Allegro board database, not a figure anyone has to interpret.
The independently-checked EVAL-ADXL355Z (301-736) agrees with it to the last digit.

See `gen_wl_xshook_footprints`'s module docstring for the full four-artifact evidence table
and for why datasheet Figure 76/80's dissenting pin-1 triangle is a drafting error with an
identified mechanism (it is the package outline's BOTTOM-view marker, pasted into a
top-view land pattern without being mirrored back) rather than a live disagreement.
"""
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen.gen_wl_xshook_footprints import (  # noqa: E402
    ADI_EVAL_PIN_XY_MILS,
    MIL_MM,
    PIN_POSITIONS,
    SUBPITCH,
    build_adxl354_lcc14,
    check_against_adi_eval_boards,
)

import hardware.gen.gen_wl_xshook_footprints as fpgen  # noqa: E402


def test_footprint_handedness_matches_adis_own_eval_boards():
    """The load-bearing assertion: pin 1 is where ADI puts pin 1."""
    check_against_adi_eval_boards()


def test_adi_reference_data_is_complete_and_well_formed():
    """Guards the reference table itself. A check is only as good as the data behind it,
    and this data was transcribed from a fixed-width IPC-D-356A file by hand."""
    assert set(ADI_EVAL_PIN_XY_MILS) == set(PIN_POSITIONS) == {str(n) for n in range(1, 15)}
    # 4 pads per column, 3 per row, at +-116.1 mils outward -- the 4/3/4/3 signature.
    outward = [max(abs(x), abs(y)) for x, y in ADI_EVAL_PIN_XY_MILS.values()]
    assert all(abs(o - 116.1) < 1e-9 for o in outward), outward
    # Pitch: 50.0 mils == 1.27 mm == this project's SUBPITCH, derived independently in the
    # generator from Figure 76's 3.22mm envelope. Two unrelated routes to the same number.
    assert abs(50.0 * MIL_MM - SUBPITCH) < 1e-9


@pytest.mark.parametrize(
    "name,mutate",
    [
        # The exact edit hardware/README.md, design-review.md row 11 and docs/CHECKPOINT.md
        # all told a future reader to make if the resolution had gone the other way.
        ("full mirror, all 14 pins",
         lambda P: {k: (-x, y, s) for k, (x, y, s) in P.items()}),
        # The specific WRONG version of that edit those same three documents warn about --
        # negating x on only the 8 pads tagged "col", which strands the 6 "row" pads and
        # blows corner adjacency out to 4.167 mm.
        ("partial mirror, 'col' pads only",
         lambda P: {k: ((-x, y, s) if s == "col" else (x, y, s)) for k, (x, y, s) in P.items()}),
        ("vertical flip, all 14 pins",
         lambda P: {k: (x, -y, s) for k, (x, y, s) in P.items()}),
        ("two adjacent pins transposed",
         lambda P: {**P, "2": P["3"], "3": P["2"]}),
        ("numbering rotated one step around the package",
         lambda P: {str(n): P[str(n % 14 + 1)] for n in range(1, 15)}),
    ],
)
def test_a_mirrored_or_misordered_footprint_is_actually_caught(name, mutate, monkeypatch):
    """Negative control, committed rather than taken on faith -- the discipline this
    project arrived at the hard way and recorded in docs/CHECKPOINT.md: seven times here a
    check reported success while checking nothing, and two of those were caught only by
    deliberately breaking the code to confirm the test could fail at all.

    Each case below is a real, plausible way this footprint could go wrong. All five must
    raise. `monkeypatch` restores PIN_POSITIONS afterwards, so a failure here cannot leak a
    mutated table into any other test in the session.
    """
    monkeypatch.setattr(fpgen, "PIN_POSITIONS", mutate(dict(PIN_POSITIONS)))
    with pytest.raises(AssertionError):
        fpgen.check_against_adi_eval_boards()


def test_the_generated_footprint_marks_pin_1_on_the_left_column():
    """Belt and braces, at the other end of the pipeline: the check above constrains
    PIN_POSITIONS, this one constrains what actually reaches the .kicad_mod file. Pin 1's
    pad is the one drawn `rect` (this footprint's pin-1 cue); it must be a left-column pad,
    at negative x in KiCad's board frame, and the silkscreen chamfer must be at that same
    corner. A mirror that somehow bypassed PIN_POSITIONS would still be caught here.
    """
    text = build_adxl354_lcc14()

    pad1 = re.search(
        r'\(pad "1" smd (\w+)\s*\n\s*\(at (-?[\d.]+) (-?[\d.]+)\)', text
    )
    assert pad1, "no pin-1 pad found in the generated footprint"
    shape, x, y = pad1.group(1), float(pad1.group(2)), float(pad1.group(3))
    assert shape == "rect", f"pin 1's pad is `{shape}`, losing this footprint's pin-1 cue"
    assert x < 0, f"pin 1 pad is at x={x}, i.e. the RIGHT column -- footprint is mirrored"
    assert y < 0, f"pin 1 pad is at y={y}; in KiCad's +Y-down frame the top of the left "
    # column is negative y, so a positive y here means the column is upside down.

    # The silkscreen chamfer must mark that SAME corner, or the board's two pin-1 cues
    # (pad shape and silkscreen) point at different corners and an assembler can follow
    # whichever they happen to look at. In KiCad's +Y-down board frame the chamfer is the
    # 0.6mm diagonal across the top-left corner of the silk square, which since fab-prep Task 3
    # stands SILK_PAD_GAP outside the pads (was the body edge, -3.00, which crossed them).
    chamfers = [
        (float(a), float(b), float(c), float(d))
        for a, b, c, d in re.findall(
            r"\(fp_line\s*\n\s*\(start (-?[\d.]+) (-?[\d.]+)\)\s*\n\s*"
            r"\(end (-?[\d.]+) (-?[\d.]+)\)",
            text,
        )
    ]
    assert len(chamfers) == 1, f"expected exactly one silkscreen chamfer, got {chamfers}"
    x1, y1, x2, y2 = chamfers[0]
    assert max(x1, x2) < 0 and max(y1, y2) < 0, (
        f"pin-1 silkscreen chamfer spans ({x1},{y1})->({x2},{y2}), which is not the "
        f"top-left corner pin 1 sits in -- the two pin-1 cues disagree"
    )
    sq = fpgen._OUTER + fpgen.SILK_PAD_GAP + fpgen.SILK_W / 2
    assert (x1, y1, x2, y2) == pytest.approx((-sq, -(sq - 0.6), -(sq - 0.6), -sq)), chamfers[0]


# ---------------------------------------------------------------------------
# The 3D body (Task 11 Step 3b)
# ---------------------------------------------------------------------------

BOARD = REPO_ROOT / "hardware/shook/shook.kicad_pcb"
KICAD_PROJECT_DIR = REPO_ROOT / "hardware/shook"


def _placed_footprints(text: str):
    """(ref, [child s-expressions]) for every footprint placed on the board."""
    from hardware.gen.kicad_pcb import _find_balanced, _split_children  # noqa: PLC0415

    ref_re = re.compile(r'\(property "Reference" "([^"]+)"')
    for m in re.finditer(r'\(footprint "', text):
        children = _split_children(_find_balanced(text, m.start()))
        ref = next((ref_re.match(c).group(1) for c in children if ref_re.match(c)), None)
        if ref:
            yield ref, children


@pytest.mark.committed_board
def test_the_accelerometer_has_a_3d_body_and_its_path_resolves():
    """`U5` rendered as empty space until 2026-08-15 -- the accelerometer was invisible in
    every board render, which is what Task 11 Step 3b exists to fix.

    Both halves are asserted, because either alone passes vacuously: a `(model ...)` record
    that points at a file which is not there renders as *nothing*, which is indistinguishable
    from having no record at all. That is the failure this test is really guarding, and it is
    the kind that only ever shows up as "the render still looks wrong."
    """
    text = BOARD.read_text()
    u5 = next((ch for ref, ch in _placed_footprints(text) if ref == "U5"), None)
    assert u5 is not None, "U5 is not placed on the board"
    model = next((c for c in u5 if c.startswith("(model ")), None)
    assert model, "U5 carries no (model ...) record -- it will render as empty space"

    path = re.match(r'\(model "([^"]+)"', model).group(1)
    assert path.startswith("${KIPRJMOD}/"), (
        f"model path {path!r} is not project-relative; ${{KICAD10_3DMODEL_DIR}} would point "
        f"into KiCad's own installed libraries, not this repository"
    )
    resolved = (KICAD_PROJECT_DIR / path.replace("${KIPRJMOD}/", "")).resolve()
    assert resolved.exists(), f"U5's model path does not resolve: {resolved}"
    assert resolved.stat().st_size > 0, f"U5's model file is empty: {resolved}"


@pytest.mark.committed_board
def test_the_only_footprints_without_a_3d_body_are_ones_that_have_no_body():
    """Guards the whole board, not just U5. Naming the legitimate exceptions explicitly means
    ONE MORE appearing later -- a real part placed without a body -- fails here instead of
    being absorbed into a count nobody re-checks.

    `TP2` JOINED THIS SET AT PHASE 3 TASK 9, and the mechanism is worth recording because it
    is exactly what this test is for. `TP2` (`SHIELD tie (foil liner)`,
    `TestPoint:TestPoint_Pad_D2.5mm`) is one of the thirteen components Phase 2 added to the
    schematic. Phase 2 is schematic-only by design, so the frozen board never contained it and
    this assertion's five-name set stayed true for as long as the board stayed frozen. Task 9's
    regeneration placed it, and this test went red on the same run -- the guard firing on its
    first real opportunity, not a test that had quietly stopped meaning anything.

    It is added to the exempt set rather than given a model because it genuinely has no body:
    a `TestPoint_Pad_D2.5mm` is one bare 2.5 mm SMD land that a foil tab is soldered to (spec
    Sec.7.4's liner, promoted to a designed-in bond pad by the 4-layer/EMC spec Sec.4.1). There
    is no component sitting on it to render or to clear in CAD -- the same reason `TP1` (a bare
    through-hole test pad) and `H1`-`H4` (drilled holes) are here. Verified by reading the
    regenerated board directly: these six are the complete set of the 146 placed footprints
    with no `(model ...)` record.
    """
    missing = {
        ref for ref, children in _placed_footprints(BOARD.read_text())
        if not any(c.startswith("(model ") for c in children)
    }
    # H1-H4 are mounting holes (a drilled hole has no body); TP1 is a bare through-hole test
    # pad and TP2 a bare SMD shield-bond land. None of the six is a component.
    assert missing == {"H1", "H2", "H3", "H4", "TP1", "TP2"}, (
        f"footprints without a 3D body are {sorted(missing)}, expected exactly the four "
        f"mounting holes and the two bare test pads. A real component in this set will be "
        f"invisible in every render and absent from any mechanical clearance check done in CAD."
    )


def test_the_generated_3d_body_matches_the_package_drawing():
    """The solid itself, not just the reference to it.

    `build123d` is an optional dependency here for the same reason `tests/test_enclosure.py`
    treats it as one -- the CAD stack is heavy and the rest of this suite does not need it.
    """
    pytest.importorskip("build123d")
    from hardware.gen import gen_wl_xshook_3dmodels as m3  # noqa: PLC0415

    part = m3.build_adxl354_lcc14()
    m3.self_check(part)  # raises on wrong size, wrong height, floating, or un-cut notches

    bb = part.bounding_box()
    # 6.00mm SQ Typ body, sitting on the board plane, 2.05mm Typ tall -- ADI's E-14-1 drawing.
    assert (bb.max.X - bb.min.X) == pytest.approx(6.00, abs=1e-6)
    assert (bb.max.Y - bb.min.Y) == pytest.approx(6.00, abs=1e-6)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)
    assert bb.max.Z == pytest.approx(2.05, abs=1e-6)
    # Deliberately NOT the enclosure's figure: that uses the drawing's Max height (2.25) for
    # clearance, this uses Typ (2.05) for appearance. Asserted so a future "tidy-up" that
    # unifies them fails here and has to read why they differ.
    from enclosure.gen_enclosure import U5_BODY_MAX_HEIGHT_MM  # noqa: PLC0415

    assert bb.max.Z < U5_BODY_MAX_HEIGHT_MM, (
        "the render body must be the Typ height and the enclosure clearance the Max height; "
        "they answer different questions and must not be unified"
    )


def test_the_3d_body_takes_its_pin_1_corner_from_the_footprint():
    """The model must not hold an independent opinion about handedness.

    It derives terminal positions from `PIN_POSITIONS`, so it cannot disagree -- which also
    means it can corroborate the pin-1 resolution but never independently confirm it. Task 11
    Step 3b originally billed this model as "a second, independent check on pin-1 handedness";
    it is not one, and this test exists partly to keep that honest.
    """
    pytest.importorskip("build123d")
    from hardware.gen import gen_wl_xshook_3dmodels as m3  # noqa: PLC0415

    terms = m3._terminal_positions()
    assert len(terms) == 14
    # Every castellation sits on a body wall, i.e. at +-3.00 in exactly one axis.
    for x, y, _side in terms:
        on_wall = [abs(abs(v) - 3.0) < 1e-9 for v in (x, y)]
        assert sum(on_wall) == 1, f"terminal at ({x}, {y}) is not on exactly one body wall"
    # Pin 1 is the first entry (PIN_POSITIONS is insertion-ordered "1".."14") and must sit on
    # the LEFT wall, in the upper half -- the same corner ADI's own eval boards put it.
    p1x, p1y, _ = terms[0]
    assert p1x == pytest.approx(-3.0) and p1y > 0, (
        f"the 3D body puts pin 1 at ({p1x}, {p1y}); ADI's own EVAL-ADXL354Z puts it on the "
        f"left wall, upper half"
    )


def test_the_power_switch_body_matches_its_drawing():
    """SW1's generated body (NP-F power Task 6), checked like U5's: the solid, not just the
    reference to it. 11.60 x 4.00 x 5.40 mm plus a 2.00 mm actuator, centred on terminal 2,
    on the board plane -- E-Switch drawing P040040 Rev C, through the footprint's own
    constants so body and land pattern cannot disagree."""
    pytest.importorskip("build123d")
    from hardware.gen import gen_wl_xshook_3dmodels as m3  # noqa: PLC0415

    part = m3.build_eg1218()
    m3.self_check_eg1218(part)
    bb = part.bounding_box()
    assert (bb.max.X - bb.min.X, bb.max.Y - bb.min.Y) == pytest.approx((11.60, 4.00), abs=1e-6)
    assert (bb.min.Z, bb.max.Z) == pytest.approx((0.0, 7.40), abs=1e-6)
    assert (bb.min.X + bb.max.X) / 2 == pytest.approx(2.50, abs=1e-6), "not centred on pad 2"


def test_the_silk_check_catches_silk_over_a_pad_and_a_thin_line():
    """Positive controls for check_silk_clears_pads() (fab-prep Task 3): the LCC's old
    body-edge square, which crossed all 14 pads, and a 0.12 mm line, under the fabs' 0.15."""
    good = build_adxl354_lcc14()
    fpgen.check_silk_clears_pads("ADXL354_LCC14", good)
    sq = fpgen._OUTER + fpgen.SILK_PAD_GAP + fpgen.SILK_W / 2
    body = good.replace(f"(start {-sq:g} {-sq:g})\n\t\t(end {sq:g} {sq:g})",
                        "(start -3 -3)\n\t\t(end 3 3)")
    assert body != good
    with pytest.raises(AssertionError, match="silk-to-pad"):
        fpgen.check_silk_clears_pads("ADXL354_LCC14", body)
    with pytest.raises(AssertionError, match="under 0.15"):
        fpgen.check_silk_clears_pads("ADXL354_LCC14", good.replace("(width 0.15)", "(width 0.12)"))


def test_the_film_capacitor_body_matches_tdks_maxima():
    """The 2.2 uF film's generated body (fab-prep Task 5b): TDK B32529, max. w x h x l
    7.8 x 13.0 x 7.8 mm (TDK B3252* data sheet, June 2026, p.6), centred between the 5 mm pads,
    on the board plane, through the footprint's own constants. The courtyard is the body plus
    KiCad's 0.25 mm THT margin, so the land pattern covers the part at its maxima."""
    pytest.importorskip("build123d")
    from hardware.gen import gen_wl_xshook_3dmodels as m3  # noqa: PLC0415

    part = m3.build_b32529()
    m3.self_check_b32529(part)
    bb = part.bounding_box()
    assert (bb.max.X - bb.min.X, bb.max.Y - bb.min.Y) == pytest.approx((7.8, 7.8), abs=1e-6)
    assert (bb.min.Z, bb.max.Z) == pytest.approx((0.0, 13.0), abs=1e-6)
    assert (bb.min.X + bb.max.X) / 2 == pytest.approx(2.50, abs=1e-6), "not centred between pads"
    text = fpgen.build_b32529()
    fpgen.check_tht(fpgen.B32529_NAME, text, {"1": (0.0, 0.0), "2": (5.0, 0.0)})
    assert "(start -1.65 -4.15)\n\t\t(end 6.65 4.15)" in text, "courtyard is not body + 0.25 mm"
