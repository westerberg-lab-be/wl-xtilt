"""Generator for hardware/lib/wl-xshook.3dshapes/ADXL354_LCC14.step -- the 3D body for the
one custom footprint on this board (Task 11 Step 3b) -- and, since NP-F power Task 6, for
SW_Slide_SPDT_E-Switch_EG1218.step (see build_eg1218() at the end).

WHY THIS IS GENERATED RATHER THAN DOWNLOADED

The plan's Step 3b says "download ADI's STEP model for the E-14-1 package." That turned out
not to be available on the terms the rest of this project works on:

  * `analog.com` blocks unauthenticated fetches outright (the same behaviour
    `hardware/part-selection.md`'s own sourcing note describes, and the reason the datasheet
    figures had to be read through a real browser session).
  * The vendor-verified library mirrors that do carry an E-14-1 solid -- SnapEDA/SnapMagic,
    Ultra Librarian -- are login-gated, and SnapEDA specifically prices the 3D STEP for this
    part as a paid request rather than a free download.

So the choice was a hand-placed binary blob of unclear provenance and licence, or a solid
built from the vendor's own published dimensions. This project's whole discipline is the
second: every artifact is generated from a sourced number, in a file that shows its working.
A downloaded STEP would be the only object in this repository nobody could check.

WHAT IT IS FOR, AND WHAT IT IS NOT FOR

`U5` renders as empty space without it -- the accelerometer is invisible in every board
render, which is what Task 11 Step 3b exists to fix. It is a VISUALISATION and
mechanical-clearance aid.

**It is not a substitute for the datasheet, and nothing electrical depends on it.** In
particular it plays no part in the pin-1 question: that was settled from ADI's own eval-board
IPC-D-356A exports (see `gen_wl_xshook_footprints.py`), which state pin NUMBERS at
coordinates. A solid model only states shape. This model is built to AGREE with that
resolution, so it can corroborate but can never independently confirm it -- said plainly here
because Step 3b was originally billed as "a second, independent check on pin-1 handedness,"
and once this file derives its terminal positions from `PIN_POSITIONS` that is no longer
true.

SOURCING -- every dimension below is from ADI's own E-14-1 package drawing (ADXL354/ADXL355
Data Sheet Rev.A Figure 77 / Rev.D Figure 79, "14-Terminal Ceramic Leadless Chip Carrier
[LCC] (E-14-1), Dimensions shown in millimetres") or from this project's own already-sourced
constants. Marked VERBATIM (printed on the drawing), DERIVED (computed, with the derivation
shown), or APPROXIMATED (chosen for the render because the drawing does not constrain it --
these are the ones not to trust for anything mechanical).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_wl_xshook_footprints import PIN_POSITIONS, SUBPITCH  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "lib" / "wl-xshook.3dshapes"
STEP_NAME = "ADXL354_LCC14.step"

# -- body ---------------------------------------------------------------------------
BODY_SQ = 6.00          # VERBATIM  "6.00 SQ" (Typ; drawing also gives 6.25 Max / 5.85 Min)
BODY_H = 2.05           # VERBATIM  Typ height (Max 2.25, Min 1.85). Typ is right for a
#                       #           RENDER; the enclosure's own clearance maths deliberately
#                       #           uses Max instead -- see enclosure/gen_enclosure.py's
#                       #           U5_BODY_MAX_HEIGHT_MM, which is 2.25 and must stay that
#                       #           way. Do not "unify" these two numbers: they answer
#                       #           different questions (what it looks like vs what it might
#                       #           be at worst).
BODY_CORNER_R = 0.25    # VERBATIM  "R 0.25 (4 PLCS)"
PIN1_INDEX_SQ = 0.30    # VERBATIM  "0.30 SQ (PIN 1 INDEX)"

# -- terminals ----------------------------------------------------------------------
TERM_R = 0.914 / 2      # DERIVED   "0.914 BSC" read as the castellation's full width across
#                       #           the notch, so the semicircular notch radius is half it.
TERM_METAL_T = 0.06     # APPROXIMATED. The drawing does not dimension the plating
#                       #           thickness. Cosmetic only -- it exists so the terminals
#                       #           read as metal against ceramic in a render.
PIN1_DOT_R = 0.25       # APPROXIMATED. Figure 78 ("Branding Information") states a "PIN ONE
#                       #           LOCATOR" is marked on the package top but gives it no
#                       #           dimension. Size chosen to be legible at render scale.
PIN1_DOT_DEPTH = 0.05   # APPROXIMATED, ditto.

BODY_HALF = BODY_SQ / 2


def _terminal_positions() -> list[tuple[float, float, str]]:
    """The 14 castellation centres, on the body edge, in the footprint's own +Y-up frame.

    Derived from `PIN_POSITIONS` rather than restated, so this model cannot disagree with the
    footprint about where pin 1 is. `PIN_POSITIONS` holds PAD centres, which sit outboard of
    the body; a castellation is the notch in the body wall those pads run up to, so only the
    along-edge coordinate carries over and the outward one is replaced by the body edge.
    """
    out = []
    for num, (x, y, side) in PIN_POSITIONS.items():
        if side == "col":                      # left/right walls: y is along-edge
            out.append((BODY_HALF if x > 0 else -BODY_HALF, y, "col"))
        else:                                  # top/bottom walls: x is along-edge
            out.append((x, BODY_HALF if y > 0 else -BODY_HALF, "row"))
    assert len(out) == 14
    return out


def build_adxl354_lcc14():
    """The E-14-1 solid, origin at the package centre on the board plane, +Z up.

    KiCad's own 3D-model convention: the model's origin coincides with the footprint's
    origin, and the part sits on the z=0 board surface.
    """
    from build123d import (  # imported lazily so this module can be imported without CAD
        Align, Axis, Box, Cylinder, Location, Mode, Part, Plane, Pos, Rectangle,
        RectangleRounded, extrude,
    )

    # Ceramic body, rounded at the four corners per "R 0.25 (4 PLCS)".
    body = extrude(
        RectangleRounded(BODY_SQ, BODY_SQ, BODY_CORNER_R), amount=BODY_H
    )

    # Castellations: a through-height half-cylinder notch cut into the wall at each terminal,
    # plus a thin metal shell lining it. The notch is what makes this package hand-solderable
    # and inspectable -- the property the whole part choice rests on (spec decision 6) -- so a
    # render that omitted it would misrepresent the one thing this package is here for.
    notches = Part()
    metal = Part()
    for x, y, _side in _terminal_positions():
        cut = Cylinder(TERM_R, BODY_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        shell = Cylinder(TERM_R, BODY_H, align=(Align.CENTER, Align.CENTER, Align.MIN)) - \
            Cylinder(TERM_R - TERM_METAL_T, BODY_H, align=(Align.CENTER, Align.CENTER, Align.MIN))
        notches += Pos(x, y, 0) * cut
        metal += Pos(x, y, 0) * shell
    body -= notches
    # keep only the half of each metal shell that is actually inside the body footprint
    metal = metal & extrude(RectangleRounded(BODY_SQ, BODY_SQ, BODY_CORNER_R), amount=BODY_H)

    # Pin-1 index, 0.30 SQ, on the BOTTOM face -- which is where ADI's own outline drawing
    # puts it, and the single most important detail in this file. That bottom-view placement
    # is the mechanism behind the Figure 6 / Figure 80 disagreement that cost this project a
    # blocking review row: the same triangle, drawn on a bottom view, was pasted into a
    # top-view land pattern without being mirrored. Modelling it on the correct face keeps
    # that fact visible in the geometry instead of only in prose.
    p1x, p1y, _ = _terminal_positions()[0]
    ix = -(BODY_HALF - 0.75) if p1x < 0 else (BODY_HALF - 0.75)
    iy = (BODY_HALF - 0.75) if p1y > 0 else -(BODY_HALF - 0.75)
    body -= Pos(ix, iy, 0) * Box(
        PIN1_INDEX_SQ, PIN1_INDEX_SQ, 0.10, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    # ...and the top-side "PIN ONE LOCATOR" from Figure 78's branding diagram, so the part is
    # identifiable in a render, where the underside is never visible.
    body -= Pos(ix, iy, BODY_H - PIN1_DOT_DEPTH) * Cylinder(
        PIN1_DOT_R, PIN1_DOT_DEPTH, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )

    return body + metal


def self_check(part) -> None:
    """Verify the solid before it is written, in the same spirit as the footprint
    generator's own `self_check()`: confirm the produced geometry, not the intent.

    A CAD script that silently produces an empty or wrongly-sized compound is exactly the
    "reported success while checking nothing" failure docs/CHECKPOINT.md closes on -- and a
    Boolean that quietly returns nothing is specifically named there as one that already bit
    this project once, in the enclosure generator.
    """
    bb = part.bounding_box()
    assert part.volume > 0, "produced an empty solid"
    for axis, lo, hi in (("X", bb.min.X, bb.max.X), ("Y", bb.min.Y, bb.max.Y)):
        assert abs(lo + BODY_HALF) < 1e-6 and abs(hi - BODY_HALF) < 1e-6, (
            f"{axis} extent is ({lo:.4f}, {hi:.4f}), expected +-{BODY_HALF}"
        )
    assert abs(bb.min.Z) < 1e-6, f"model does not sit on z=0 (min Z = {bb.min.Z:.4f})"
    assert abs(bb.max.Z - BODY_H) < 1e-6, f"height is {bb.max.Z:.4f}, expected {BODY_H}"

    # Volume, checked against a DERIVED expectation rather than a loose fraction of the
    # bounding block. A fraction-of-block bound was tried first and was useless: a plain
    # un-notched 6x6x2.05 box passed it, because the castellations only remove ~13% and
    # floating-point slop swallowed the upper bound. That is precisely the "check that
    # reports success while checking nothing" this project keeps finding, so it is derived
    # here instead.
    #
    # An un-notched body with the R0.25 corners is 36 - (4-pi)*0.25^2 = 35.946mm^2 in plan,
    # 73.69mm^3 extruded. Each castellation removes about half a cylinder of radius TERM_R
    # through the full height; 14 of them is ~9.4mm^3, and the metal shells add a little
    # back. The real solid lands near 66.6mm^3. Requiring a MINIMUM removal is what makes
    # this assertion able to fail on a body whose notches silently did not cut.
    import math

    plan_area = BODY_SQ * BODY_SQ - (4 - math.pi) * BODY_CORNER_R**2
    unnotched = plan_area * BODY_H
    notch_estimate = 14 * 0.5 * math.pi * TERM_R**2 * BODY_H
    assert part.volume < unnotched - 0.5 * notch_estimate, (
        f"volume {part.volume:.3f}mm^3 is barely under the {unnotched:.3f}mm^3 of an "
        f"UN-NOTCHED body -- the castellations did not cut. That is not cosmetic: the "
        f"castellated side terminals are the entire reason this package was chosen "
        f"(spec decision 6), and a render without them misrepresents the part."
    )
    assert part.volume > unnotched - 2.0 * notch_estimate, (
        f"volume {part.volume:.3f}mm^3 is far below the {unnotched:.3f}mm^3 un-notched "
        f"body -- a Boolean has removed much more than the 14 castellations should"
    )


# ---------------------------------------------------------------------------
# E-Switch EG1218 SPDT slide switch -- SW1, the main power switch since NP-F power
# (2026-12-06). No stock KiCad model exists for it (KiCad 10.0.5 ships EG1224/EG2219, both
# right-angle), and the board-wide test that every real component carries a 3D body
# (tests/test_footprint.py) found it bodiless at NP-F power Task 6. Same discipline as the
# ADXL354 above: dimensions from E-Switch drawing P040040 Rev C (10/30/07), the source
# npf_budget.PARTS["sw1"] and gen_wl_xshook_footprints.py's EG1218_* constants cite. The
# footprint's own constants are imported, not retyped, so the body cannot drift from the land
# pattern it sits on. Leads are not modelled: the drawing's terminal length is not needed for
# a render or for anything above the board.
# ---------------------------------------------------------------------------
from gen_wl_xshook_footprints import (  # noqa: E402
    EG1218_BODY_L, EG1218_BODY_W, EG1218_PITCH,
)

EG1218_STEP_NAME = "SW_Slide_SPDT_E-Switch_EG1218.step"
EG1218_BODY_H = 5.40        # VERBATIM  body height, side view
EG1218_ACT_H = 2.00         # VERBATIM  actuator height above the body
EG1218_ACT_W = 1.00         # DERIVED   the actuator slot's width as the footprint's F.Fab
#                           #           draws it (gen_wl_xshook_footprints.build_eg1218()).
EG1218_ACT_L = 2.00         # APPROXIMATED. The knob's own length along the slot is not
#                           #           dimensioned here; drawn at its mid-travel position,
#                           #           centred on terminal 2. Height, not length, is what a
#                           #           lid clearance check needs, and the height is verbatim.


def build_eg1218():
    """Body centred on terminal 2 (the footprint's own convention), sitting on z=0, with the
    actuator on top. The footprint origin is terminal 1, so the body centre is at
    x = EG1218_PITCH."""
    from build123d import Align, Box, Pos

    a = (Align.CENTER, Align.CENTER, Align.MIN)
    body = Pos(EG1218_PITCH, 0, 0) * Box(EG1218_BODY_L, EG1218_BODY_W, EG1218_BODY_H, align=a)
    act = Pos(EG1218_PITCH, 0, EG1218_BODY_H) * Box(EG1218_ACT_L, EG1218_ACT_W, EG1218_ACT_H,
                                                    align=a)
    return body + act


def self_check_eg1218(part) -> None:
    bb = part.bounding_box()
    assert part.volume > 0, "produced an empty solid"
    cx = EG1218_PITCH
    for lo, hi, want_lo, want_hi, axis in (
        (bb.min.X, bb.max.X, cx - EG1218_BODY_L / 2, cx + EG1218_BODY_L / 2, "X"),
        (bb.min.Y, bb.max.Y, -EG1218_BODY_W / 2, EG1218_BODY_W / 2, "Y"),
        (bb.min.Z, bb.max.Z, 0.0, EG1218_BODY_H + EG1218_ACT_H, "Z"),
    ):
        assert abs(lo - want_lo) < 1e-6 and abs(hi - want_hi) < 1e-6, (
            f"EG1218 {axis} extent ({lo:.4f}, {hi:.4f}), expected ({want_lo}, {want_hi})")
    want_v = (EG1218_BODY_L * EG1218_BODY_W * EG1218_BODY_H
              + EG1218_ACT_L * EG1218_ACT_W * EG1218_ACT_H)
    assert abs(part.volume - want_v) < 1e-3, (
        f"EG1218 volume {part.volume:.3f} mm^3, expected {want_v:.3f} -- the actuator is not "
        f"fused on top of the body")


# ---------------------------------------------------------------------------
# TDK B32529 2.2 uF / 63 V film box -- the averaging bank and the swap marker's hold
# capacitor since fab-prep Task 5b (2026-12-07). KiCad ships no model of a 7.8 x 7.8 mm body at
# 5 mm pitch, and its W7.2 FKS2/MKS2 model is 9.0 mm tall against a 13.0 mm part. A plain box
# at TDK's maxima (data sheet June 2026, p.6: w x h x l = 7.8 x 13.0 x 7.8 mm), centred
# between the pads, from the footprint's own constants. Leads are not modelled.
# ---------------------------------------------------------------------------
from gen_wl_xshook_footprints import (  # noqa: E402
    B32529_H_MAX, B32529_L_MAX, B32529_NAME, B32529_PITCH, B32529_W_MAX,
)

B32529_STEP_NAME = B32529_NAME + ".step"


def build_b32529():
    from build123d import Align, Box, Pos

    return Pos(B32529_PITCH / 2, 0, 0) * Box(B32529_L_MAX, B32529_W_MAX, B32529_H_MAX,
                                             align=(Align.CENTER, Align.CENTER, Align.MIN))


def self_check_b32529(part) -> None:
    bb = part.bounding_box()
    cx = B32529_PITCH / 2
    for lo, hi, want_lo, want_hi, axis in (
        (bb.min.X, bb.max.X, cx - B32529_L_MAX / 2, cx + B32529_L_MAX / 2, "X"),
        (bb.min.Y, bb.max.Y, -B32529_W_MAX / 2, B32529_W_MAX / 2, "Y"),
        (bb.min.Z, bb.max.Z, 0.0, B32529_H_MAX, "Z"),
    ):
        assert abs(lo - want_lo) < 1e-6 and abs(hi - want_hi) < 1e-6, (
            f"B32529 {axis} extent ({lo:.4f}, {hi:.4f}), expected ({want_lo}, {want_hi})")


def main() -> None:
    from build123d import export_step

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, build, check in (
        (STEP_NAME, build_adxl354_lcc14, self_check),
        (EG1218_STEP_NAME, build_eg1218, self_check_eg1218),
        (B32529_STEP_NAME, build_b32529, self_check_b32529),
    ):
        part = build()
        check(part)
        out_path = OUT_DIR / name
        export_step(part, str(out_path))
        assert out_path.exists() and out_path.stat().st_size > 0, "export_step wrote nothing"
        bb = part.bounding_box()
        print(f"wrote {out_path} ({out_path.stat().st_size} bytes), volume {part.volume:.3f}mm^3, "
              f"{bb.max.X - bb.min.X:.2f}x{bb.max.Y - bb.min.Y:.2f}x{bb.max.Z - bb.min.Z:.2f}mm")


if __name__ == "__main__":
    main()
