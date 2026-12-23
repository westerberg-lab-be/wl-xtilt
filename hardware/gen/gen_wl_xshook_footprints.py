"""Generator for hardware/lib/wl-xshook.pretty/ADXL354_LCC14.kicad_mod -- the one custom
footprint this design needs that isn't in any stock KiCad .pretty library (Task 3; see
hardware/gen/gen_wl_xshook_lib.py's module docstring for why exactly one symbol/footprint,
not many).

Written as raw .kicad_mod text (there is no stock footprint to extract from), following the
low-level shape hardware/gen/kicad_pcb.py's extract_footprint()/Board.place() expect to read
back (no `uuid` on any child element, no `net` on any pad, at the LIBRARY level -- Board.
place() adds both when an instance is actually placed) -- same discipline as
../wl-sync/hardware/gen/gen_wl_sync_footprints.py, adapted here for SURFACE-MOUNT pads
(wl-sync's own footprints are all through-hole connectors, so it has no `fp_pad_smd()` to
borrow; the SMD pad syntax below is instead cross-checked against a real KiCad 10 stock
footprint, Resistor_SMD.pretty/R_0603_1608Metric.kicad_mod, for `(pad ... smd roundrect ...)`
field names/order).

GEOMETRY -- reconstructed from ADI's own Figure 80 ("PCB Footprint Pattern", ADXL354/
ADXL355 Data Sheet Rev. D, p.44), viewed directly (via a real browser session -- analog.com
blocks plain HTTP fetch tools the same way part-selection.md's own sourcing note describes)
rather than re-derived from part-selection.md's prose description alone, exactly as
part-selection.md Sec.2.4 itself instructs ("Task 3 should look at the figure directly...
rather than re-deriving it from this description alone").

Figure 80 draws 14 pads distributed UNEVENLY around the (square) body: 3 pads each on the
TOP and BOTTOM edges, 4 pads each on the LEFT and RIGHT edges (3+3+4+4=14) -- confirmed
against Figure 6 ("ADXL354 Pin Configuration", p.11), which independently shows the same
3/3/4/4 split by physical side. Every dimension below is either copied verbatim from
part-selection.md Sec.2.4 (marked VERBATIM) or algebraically derived from those verbatim
numbers (marked DERIVED, with the derivation shown) -- see hardware/README.md's "Land
pattern derivation" section for the full per-value sourcing/confidence table this docstring
summarizes.

    PAD_LONG   = 1.80 mm   VERBATIM  (Figure 80: "14 PLCS 1.8mm x 0.68mm")
    PAD_SHORT  = 0.68 mm   VERBATIM  (ditto)
    SUBPITCH   = 1.27 mm   DERIVED   Figure 80's 3.22mm dimension is the outer-edge-to-
        outer-edge envelope of a 3-pad row: 2*SUBPITCH + PAD_SHORT = 3.22  =>  SUBPITCH =
        (3.22-0.68)/2 = 1.27 mm exactly. Cross-checked against the SEPARATE 4.5mm envelope
        (a 4-pad column): 3*SUBPITCH + PAD_SHORT = 3*1.27+0.68 = 4.49 mm, which rounds to
        the datasheet's printed "4.5mm" -- consistent with 4.5mm being a 1-decimal display
        rounding of the exact value, not a second, independent pitch. 1.27mm is also this
        project's own established schematic/footprint grid value (half of the package's
        2.54mm REF terminal pitch, part-selection.md Sec.2.3).
    INNER      = 1.90 mm   DERIVED   Figure 80's 3.80mm dimension (appears twice, once
        horizontally and once vertically per part-selection.md Sec.2.4) is the gap between
        the facing INNER edges of the left/right column pads (horizontal instance) and,
        by the same package's built-in left-right/top-bottom symmetry, the top/bottom row
        pads (vertical instance): INNER = 3.80/2 = 1.90 mm.
    CENTER_OFF = 2.80 mm   DERIVED   Pad-centre distance from the package origin along its
        own radial axis: INNER + PAD_LONG/2 = 1.90+0.90 = 2.80 mm.
    BODY_HALF  = 3.00 mm   VERBATIM  (part-selection.md Sec.2.2: body 6.00mm SQ typical)
    Cross-check: pad OUTER edge sits at INNER+PAD_LONG = 1.90+1.80 = 3.70mm from centre,
        i.e. 3.70-3.00 = 0.70mm PAST the body edge -- matching Figure 80's own separate
        0.70mm dimension (part-selection.md Sec.2.4's "0.70mm (x2)") exactly. This is the
        third independent given number (after 3.22mm and 4.5mm) this derivation reproduces
        without needing to be fit to it, which is what makes the model trustworthy rather
        than merely plausible-looking. It's also the numeric confirmation of the brief's own
        design requirement: pads must extend outward past the package edge so the
        castellations are solderable with an iron and inspectable afterward.

PIN-TO-POSITION MAPPING -- taken from Figure 6 ("ADXL354 Pin Configuration"), which shows
each of the 14 pins individually by NAME at a specific physical side/position, confirmed
two independent ways within that one figure: (1) a standard pin-1 index dot printed right
next to the "RANGE 1" label, and (2) the full 14-pin numbering sequence traces one
continuous counterclockwise loop starting there (1-4 down the left side, 5-7 left-to-right
along the bottom, 8-11 bottom-to-top up the right side, 12-14 right-to-left along the top,
closing back at pin 1) -- two independent confirmations agreeing, not one.

>>> THE FIGURE 6 / FIGURE 80 DISCREPANCY IS RESOLVED (2026-08-15) -- Figure 6 is correct,
>>> this footprint is correct, and NO MIRROR IS REQUIRED. Resolved from ADI's own
>>> artifacts, per the plan's Task 11 Step 3; the full evidence table, including the
>>> mechanism that explains the disagreement, is in hardware/README.md's "Pin 1
>>> orientation" section. In brief, four ADI artifacts, three of which agree with Figure 6:
>>>
>>>   1. EVAL-ADXL354Z (ADI drawing 301-735 Rev.2, 2015-09-21) -- the IPC-D-356A netlist
>>>      exported from ADI's own Allegro board database, which carries U1's 14 pin numbers
>>>      at explicit XY coordinates. Pin 1 is at the TOP of the LEFT 4-pad column. This is
>>>      ADI laying out ADI's own part in copper, and it is not a drawing that can be
>>>      misread: it is machine-readable coordinates. See ADI_EVAL_PIN_XY_MILS below.
>>>   2. EVAL-ADXL355Z (ADI drawing 301-736 Rev.2) -- a SEPARATE board design using the
>>>      same E-14-1 package. Identical geometry, pin for pin. Independent of (1).
>>>   3. Datasheet Figure 5 (Rev.A/Rev.0 numbering; = "Figure 6" in the Rev.D copy this
>>>      file was originally written from), which is labelled "TOP VIEW (Not to Scale)"
>>>      IN THE FIGURE ITSELF and carries the pin-1 index dot at the upper LEFT.
>>>   4. Figure 76 (Rev.A/0 numbering; = "Figure 80" in Rev.D), "PCB Footprint Pattern" --
>>>      the lone dissenter, and now explained rather than merely outvoted. Its pin-1
>>>      triangle sits in the TOP-RIGHT quadrant because it was copied from the package
>>>      OUTLINE drawing (Figure 77 Rev.A / Figure 79 Rev.D), where that same 0.30mm-SQ
>>>      "PIN 1 INDEX" triangle is drawn on the **BOTTOM VIEW** -- a bottom view is
>>>      mirrored by construction. Pasting it into a top-view land pattern without
>>>      mirroring it back is what produced the contradiction. Figure 76's PAD GEOMETRY is
>>>      symmetric (4/3/4/3), so that stray triangle was the figure's only handedness
>>>      claim, and it is a drafting error. Every DIMENSION this file takes from Figure 76
>>>      (1.8 x 0.68 pad, 0.70mm overhang, 3.22/3.80/4.5mm envelopes) is unaffected and
>>>      remains in force -- the error is in one decorative glyph, not in the metrology.
>>>
>>> hardware/README.md's original hypothesis for the disagreement -- "a top-view/bottom-view
>>> mismatch common to leadless-package datasheets could equally explain it" -- was right.
>>> The note there that Figure 6's notched corner-lead glyph at pin 11 is a generic drafting
>>> artifact rather than a pin-1 cue also survives: it is unrelated to the triangle above.
>>>
>>> This resolution is now ENFORCED, not just documented: check_against_adi_eval_boards()
>>> below asserts PIN_POSITIONS against ADI's own measured board coordinates on every
>>> regeneration, and tests/test_footprint.py asserts it in the suite. Before this, ERC,
>>> DRC and all 38 tests were structurally blind to a mirrored footprint -- the board is
>>> internally consistent either way -- so a wrong resolution would have survived every
>>> check this project had and been found only in an assembled board.

PIN_POSITIONS below encodes Figure 6's mapping: LEFT column (x=-2.80) top-to-bottom is
pins 1,2,3,4; BOTTOM row (y=-2.80) left-to-right is pins 5,6,7; RIGHT column (x=+2.80)
bottom-to-top is pins 8,9,10,11; TOP row (y=+2.80) right-to-left is pins 12,13,14 (closing
the loop back to pin 1) -- matching Figure 6's counterclockwise sequence exactly.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_pcb import _find_balanced, _split_children, _child_tag  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent.parent / "lib" / "wl-xshook.pretty"

#: 3D body for this footprint, built by gen_wl_xshook_3dmodels.py from ADI's own E-14-1 package
#: drawing. `${KIPRJMOD}` is hardware/shook/ (the KiCad project directory), so this resolves to
#: hardware/lib/wl-xshook.3dshapes/ -- the same `${KIPRJMOD}/../lib/` convention
#: hardware/shook/fp-lib-table already uses to reach wl-xshook.pretty.
#:
#: Referenced here rather than attached by hand in the PCB editor so it survives regeneration:
#: `main()` rewrites this .kicad_mod from scratch every run, and anything added downstream of
#: that would be silently discarded (the plan's Task 11 Step 3b asks for exactly this).
MODEL_PATH = "${KIPRJMOD}/../lib/wl-xshook.3dshapes/ADXL354_LCC14.step"

# -- geometry constants (see module docstring for full derivation/sourcing) -----------
PAD_LONG = 1.8
PAD_SHORT = 0.68
SUBPITCH = 1.27
INNER = 1.90
CENTER_OFF = INNER + PAD_LONG / 2   # 2.80
BODY_HALF = 3.00
#: Silkscreen line width and silk-to-pad gap for every footprint this file draws (fab-prep
#: Task 3, 2026-12-06). JLCPCB, jlcpcb.com/capabilities/pcb-capabilities, read 2026-12-06
#: (hardware/shook/fab/fab-dfm.kicad_dru quotes it): silkscreen "Minimum Line Width >=0.15mm"
#: and "pad to silkscreen 0.15mm". The gap is that 0.15 plus 0.05 mm, measured from the pad's
#: copper to the near EDGE of the line, not its centre.
SILK_W = 0.15
SILK_PAD_GAP = 0.20

COURTYARD_MARGIN = 0.5  # matches ../wl-sync/hardware/gen/gen_wl_sync_footprints.py's own
# courtyard-margin convention (its M12A_5_Panel/MiniXLR footprints use the same +0.5mm over
# the outermost real feature).

# pin number -> (x, y, side) in mm, package-centre-origin, KiCad board frame (+Y down is
# irrelevant here since the pattern is symmetric top/bottom -- see the coordinate note
# below). side: "col" = pad belongs to the 4-pin LEFT/RIGHT column (long axis horizontal,
# short axis vertical); "row" = pad belongs to the 3-pin TOP/BOTTOM row (long axis
# vertical, short axis horizontal). Values per Figure 6 -- see module docstring.
#
# Coordinate note: this table is written in a conventional +Y-up drafting sense (matching
# how Figure 6/Figure 80 are drawn and read); KiCad's actual board frame is +Y-down, so
# main()/build_adxl354_lcc14() negate Y once, in one place, when emitting pad `(at ...)`
# blocks -- keeping this table itself a direct, checkable transcription of the datasheet
# figure rather than a pre-flipped, harder-to-audit copy.
PIN_POSITIONS: dict[str, tuple[float, float, str]] = {
    "1": (-CENTER_OFF, +3 * SUBPITCH / 2, "col"),   # RANGE   -- left column, top
    "2": (-CENTER_OFF, +1 * SUBPITCH / 2, "col"),   # ST1
    "3": (-CENTER_OFF, -1 * SUBPITCH / 2, "col"),   # ST2
    "4": (-CENTER_OFF, -3 * SUBPITCH / 2, "col"),   # TEMP    -- left column, bottom
    "5": (-SUBPITCH, -CENTER_OFF, "row"),           # VDDIO   -- bottom row, left
    "6": (0.0, -CENTER_OFF, "row"),                 # VSSIO   -- bottom row, centre
    "7": (+SUBPITCH, -CENTER_OFF, "row"),           # STBY    -- bottom row, right
    "8": (+CENTER_OFF, -3 * SUBPITCH / 2, "col"),   # V1P8DIG -- right column, bottom
    "9": (+CENTER_OFF, -1 * SUBPITCH / 2, "col"),   # VSS
    "10": (+CENTER_OFF, +1 * SUBPITCH / 2, "col"),  # V1P8ANA
    "11": (+CENTER_OFF, +3 * SUBPITCH / 2, "col"),  # VSUPPLY -- right column, top
    "12": (+SUBPITCH, +CENTER_OFF, "row"),          # XOUT    -- top row, right
    "13": (0.0, +CENTER_OFF, "row"),                # YOUT    -- top row, centre
    "14": (-SUBPITCH, +CENTER_OFF, "row"),          # ZOUT    -- top row, left
}
assert len(PIN_POSITIONS) == 14
assert sorted((int(n) for n in PIN_POSITIONS)) == list(range(1, 15))

# -- ADI's own answer, for the handedness check (see module docstring) ----------------
# Verbatim from the `301-735.ipc` file inside ADI's published EVAL-ADXL354Z Gerber
# package (`301-735_adxl354z_rev_2_-_gerbers.zip`, wiki.analog.com) -- an IPC-D-356A
# netlist exported from Allegro on 2015-09-21, header "Unit of Measure: mils, Decimal
# Place Accuracy: 1". Each U1 record reads e.g.
#     327m0002            U1    -1          A01X+002839Y+004750X0880Y0265     S1
# i.e. pin 1 at X=283.9 mils, Y=475.0 mils, pad 88.0 x 26.5 mils. The package centre on
# that board is exactly (400.0, 400.0) mils, so the offsets below are (X-400, Y-400) in
# mils, in the board's own +Y-up frame -- the SAME drafting sense PIN_POSITIONS uses.
#
# Kept in mils, exactly as ADI's file states them, rather than pre-converted: this table
# is meant to be diffable against the source file by eye. EVAL-ADXL355Z (301-736 Rev.2)
# was checked independently and is identical to the last digit on all 14 pins.
ADI_EVAL_PIN_XY_MILS: dict[str, tuple[float, float]] = {
    "1": (-116.1, +75.0), "2": (-116.1, +25.0), "3": (-116.1, -25.0), "4": (-116.1, -75.0),
    "5": (-50.0, -116.1), "6": (0.0, -116.1), "7": (+50.0, -116.1),
    "8": (+116.1, -75.0), "9": (+116.1, -25.0), "10": (+116.1, +25.0), "11": (+116.1, +75.0),
    "12": (+50.0, +116.1), "13": (0.0, +116.1), "14": (-50.0, +116.1),
}
MIL_MM = 0.0254
# ADI's eval boards use a 2.235mm-long pad where Figure 76/80 specifies 1.8mm, so their pad
# CENTRES sit further out radially (2.949mm vs our 2.800mm). That is a deliberate,
# documented difference in land-pattern generosity, not a disagreement about the package --
# the two agree exactly on pitch, on the along-edge position of all 14 pads, and on which
# corner is pin 1, which are the only things handedness depends on.
ADI_EVAL_PAD_LONG_MM = 2.235


def check_against_adi_eval_boards() -> None:
    """Assert PIN_POSITIONS matches ADI's own published board layouts for this package.

    This is the ONE check in this project that can catch a mirrored footprint. `self_check()`
    only verifies the emitted .kicad_mod against PIN_POSITIONS -- it would happily certify a
    perfectly self-consistent, perfectly mirrored footprint. `kicad-cli sch erc`, `pcb drc`
    and the netlist contract tests are blind to it for the same reason: the 4/3/4/3 pad
    pattern is symmetric under x-negation, so a mirrored board is internally consistent and
    every terminal simply lands on the wrong pad. The failure would surface only as a dead
    (or destroyed) accelerometer on an assembled board -- a 4-6 week respin, per the schedule
    note this project's design review opens with.

    Two things are asserted, and deliberately only two:

      * ALONG-EDGE position, exactly. For a left/right column pad that is its y; for a
        top/bottom row pad its x. This is where the pitch and the pin ORDER live, and it is
        the quantity a mirror changes.
      * The SIGN of the outward coordinate -- which side of the package the pad is on.

    The MAGNITUDE of the outward coordinate is deliberately NOT asserted equal, because ADI's
    eval boards legitimately differ there (see ADI_EVAL_PAD_LONG_MM). Asserting it would make
    this check fail for a reason that has nothing to do with handedness, and a check that
    cries wolf gets deleted.
    """
    for num, (ax_mil, ay_mil) in ADI_EVAL_PIN_XY_MILS.items():
        ox, oy, side = PIN_POSITIONS[num]
        ax, ay = ax_mil * MIL_MM, ay_mil * MIL_MM
        along_ours, along_adi, axis = (oy, ay, "y") if side == "col" else (ox, ax, "x")
        out_ours, out_adi = (ox, ax) if side == "col" else (oy, ay)
        assert abs(along_ours - along_adi) < 1e-9, (
            f"pin {num}: along-edge {axis}={along_ours}mm disagrees with ADI's own "
            f"EVAL-ADXL354Z at {along_adi}mm -- pin ORDER around the package is wrong"
        )
        assert (out_ours < 0) == (out_adi < 0), (
            f"pin {num}: sits on the {'negative' if out_ours < 0 else 'positive'} side "
            f"where ADI's own EVAL-ADXL354Z puts it on the "
            f"{'negative' if out_adi < 0 else 'positive'} side -- THE FOOTPRINT IS "
            f"MIRRORED. Negate x on all 14 PIN_POSITIONS entries, not just the 8 'col' ones."
        )


check_against_adi_eval_boards()

_OUTER = INNER + PAD_LONG
assert abs(_OUTER - BODY_HALF - 0.70) < 1e-9, (
    f"outward extension past body edge = {_OUTER - BODY_HALF}mm, expected 0.70mm "
    f"(Figure 80's own dimension) -- geometry constants are no longer self-consistent"
)


def _fmt(v: float) -> str:
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def fp_pad_smd(number: str, x: float, y: float, w: float, h: float, rect: bool = False) -> str:
    """One SMD copper pad. `rect` (sharp corners) marks pin 1, matching this project's own
    through-hole convention (../wl-sync/hardware/gen/gen_wl_sync_footprints.py's build_
    mdr68()/build_minixlr()/build_m12a_5pos() all shape pin 1 differently from the rest);
    every other pad is `roundrect`, KiCad's own modern default for rectangular SMD pads
    (confirmed against a real stock footprint, Resistor_SMD.pretty/R_0603_1608Metric.
    kicad_mod's own two pads) with a conservative 0.25 corner ratio, same value that stock
    footprint uses."""
    shape_txt = "rect" if rect else "roundrect"
    extra = "" if rect else "\n\t\t(roundrect_rratio 0.25)"
    return (
        f'\t(pad "{number}" smd {shape_txt}\n'
        f"\t\t(at {_fmt(x)} {_fmt(y)})\n"
        f"\t\t(size {_fmt(w)} {_fmt(h)})\n"
        f'\t\t(layers "F.Cu" "F.Mask" "F.Paste"){extra}\n'
        f"\t)"
    )


def fp_line(x1: float, y1: float, x2: float, y2: float, layer: str, width: float = 0.12) -> str:
    return (
        f"\t(fp_line\n"
        f"\t\t(start {_fmt(x1)} {_fmt(y1)})\n"
        f"\t\t(end {_fmt(x2)} {_fmt(y2)})\n"
        f"\t\t(stroke (width {_fmt(width)}) (type solid))\n"
        f'\t\t(layer "{layer}")\n'
        f"\t)"
    )


def fp_rect(x1: float, y1: float, x2: float, y2: float, layer: str, width: float = 0.12, fill: str = "no") -> str:
    return (
        f"\t(fp_rect\n"
        f"\t\t(start {_fmt(x1)} {_fmt(y1)})\n"
        f"\t\t(end {_fmt(x2)} {_fmt(y2)})\n"
        f"\t\t(stroke (width {_fmt(width)}) (type solid))\n"
        f"\t\t(fill {fill})\n"
        f'\t\t(layer "{layer}")\n'
        f"\t)"
    )


def fp_property_ref(x: float, y: float, size: float = 1.0) -> str:
    """Library-level `(property "Reference" "REF**" ...)` -- the MODERN form every stock
    KiCad footprint uses for its Reference field (confirmed directly against a real one,
    Resistor_SMD.pretty/R_0603_1608Metric.kicad_mod's own `(property "Reference" "REF**"
    (at 0 -1.43 0) (layer "F.SilkS") (effects ...))`), and the same form
    MountingHole:MountingHole_2.2mm_M2 -- already placed on this same board -- uses too.

    This function used to emit the LEGACY `(fp_text reference "REF**" ...)` form instead.
    That was a real, previously-shipped defect (see task-10-report.md, "A real,
    previously-undocumented defect found and worked around," 2026-08-13 fix round 0):
    hardware/gen/kicad_pcb.py's own Board.place() unconditionally drops every LIBRARY
    `property` child before writing its own fresh, correctly-numbered one (`_DROP_TAGS`
    includes `"property"`) -- exactly the mechanism that makes this a non-issue for every
    stock footprint this board places -- but `_DROP_TAGS` has no entry for `fp_text`, so
    the legacy form's stale `(fp_text reference "REF**" ...)` survived placement sitting
    alongside Board.place()'s own correct `(property "Reference" "U5" ...)`, and
    `kicad-cli pcb upgrade` then silently converted the stale survivor into a second,
    competing `property` that won over the correct one -- U5's silkscreen read "REF**",
    not "U5", in the written board. Emitting `property` here at the ROOT closes that gap
    (Board.place() now drops this footprint's stale placeholder the same way it already
    drops a stock footprint's) rather than requiring a downstream post-process to strip it
    (gen_shook_pcb.py's now-removed drop_stale_legacy_reference_text() was that
    post-process; task-10-report.md's fix round 1 removed it once this landed)."""
    return (
        f'\t(property "Reference" "REF**"\n'
        f"\t\t(at {_fmt(x)} {_fmt(y)} 0)\n"
        f'\t\t(layer "F.SilkS")\n'
        f"\t\t(effects (font (size {_fmt(size)} {_fmt(size)}) (thickness 0.15)))\n"
        f"\t)"
    )


def fp_property_val(x: float, y: float, value: str, size: float = 1.0) -> str:
    """Library-level `(property "Value" "..." ...)` -- see fp_property_ref()'s own
    docstring for the full defect history and root-cause reasoning this mirrors for the
    Value field (legacy form was `(fp_text value "..." ...)`)."""
    return (
        f'\t(property "Value" "{value}"\n'
        f"\t\t(at {_fmt(x)} {_fmt(y)} 0)\n"
        f'\t\t(layer "F.Fab")\n'
        f"\t\t(effects (font (size {_fmt(size)} {_fmt(size)}) (thickness 0.15)))\n"
        f"\t)"
    )


def fp_fab_ref(x: float, y: float, size: float = 1.0) -> str:
    """The `${REFERENCE}` text on F.Fab, in the form every stock KiCad footprint carries it
    (Package_SO.pretty/SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod; Capacitor_THT.pretty/
    C_Rect_L7.2mm_W7.2mm_P5.00mm_FKS2_FKP2_MKS2_MKP2.kicad_mod, KiCad 10.0.5). Added fab-prep
    Task 6 fix round 1: the top assembly drawing (hardware/shook/fab/shook-assembly-top.pdf)
    names every part from F.Fab, and these four project footprints were the board's only
    placed footprints without it. F.Fab only: no copper, silk or courtyard moves."""
    return (
        f'\t(fp_text user "${{REFERENCE}}"\n'
        f"\t\t(at {_fmt(x)} {_fmt(y)} 0)\n"
        f'\t\t(layer "F.Fab")\n'
        f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {_fmt(size)} {_fmt(size)})\n"
        f"\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n"
        f"\t)"
    )


def fp_model(path: str) -> str:
    """A `(model ...)` reference, in the exact shape and field order KiCad 10 writes -- checked
    against a real stock footprint (Package_SO.pretty/SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod), the
    same way `fp_pad_smd()`'s pad syntax was.

    Two details that are easy to get wrong and would both fail silently:

    * `(model ...)` comes AFTER `(embedded_fonts no)`, not up with the graphics. That is where
      the stock footprint puts it; `assemble()` places it accordingly.
    * The path uses `${KIPRJMOD}`, matching how `hardware/shook/fp-lib-table` already points at
      this project's own `wl-xshook.pretty`. `${KICAD10_3DMODEL_DIR}` would be wrong -- that
      resolves inside KiCad's own installed libraries, not this repository, and a model path
      that does not resolve renders as nothing at all, which is indistinguishable from the
      missing-model state this is meant to fix.
    """
    return (
        f'\t(model "{path}"\n'
        f"\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n"
        f"\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n"
        f"\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n"
        f"\t)"
    )


def assemble(
    modname: str,
    descr: str,
    tags: str,
    elements: list[str],
    attr: str = "smd",
    model: str | None = None,
) -> str:
    body = "\n".join(elements)
    tail = "\t(embedded_fonts no)\n" + (f"{fp_model(model)}\n" if model else "")
    return (
        f'(footprint "{modname}"\n'
        f"\t(version 20241229)\n"
        f'\t(generator "wl-xshook-gen")\n'
        f'\t(generator_version "10.0")\n'
        f'\t(layer "F.Cu")\n'
        f'\t(descr "{descr}")\n'
        f'\t(tags "{tags}")\n'
        f'\t(attr {attr})\n'
        f"\t(duplicate_pad_numbers_are_jumpers no)\n"
        f"{body}\n"
        f"{tail}"
        f")\n"
    )


# ---------------------------------------------------------------------------
# ADXL354_LCC14
# ---------------------------------------------------------------------------
def build_adxl354_lcc14() -> str:
    els: list[str] = []

    for num, (x, y_up, side) in PIN_POSITIONS.items():
        y = -y_up  # flip once here: PIN_POSITIONS is written +Y-up (drafting sense,
        # matching how the datasheet figures read); KiCad's board frame is +Y-down.
        if side == "col":
            w, h = PAD_LONG, PAD_SHORT
        else:
            w, h = PAD_SHORT, PAD_LONG
        els.append(fp_pad_smd(num, x, y, w, h, rect=(num == "1")))

    # F.Fab: true package body outline (6.00mm SQ, part-selection.md Sec.2.2) -- reference
    # only, independent of pad extent.
    els.append(fp_rect(-BODY_HALF, -BODY_HALF, BODY_HALF, BODY_HALF, "F.Fab", 0.1))

    # F.SilkS: a square OUTSIDE the castellated pads, plus one short diagonal chamfer mark
    # across its pin-1 corner (top-left, per Figure 6/PIN_POSITIONS) as a visual pin-1 cue
    # distinct from the pad-shape one.
    #
    # CHANGED 2026-12-06 (fab-prep Task 3). The square used to be the 6.00 mm body edge, at
    # 0.12 mm, which crosses the middle of all 14 pads (the pads run 0.70 mm past the body):
    # the board's own DRC read it as 14 silk_over_copper items, and the chamfer across the body
    # corner came within 0.04 mm of pad 1's copper, against JLCPCB's 0.15 mm pad-to-silk. Now
    # the square's inner edge is SILK_PAD_GAP outside the pads' outer ends (_OUTER), and it
    # stays inside the courtyard (_OUTER + COURTYARD_MARGIN), so nothing outside the part's
    # own keep-out moves. check_silk_clears_pads() asserts the gap.
    s = _OUTER + SILK_PAD_GAP + SILK_W / 2
    assert s + SILK_W / 2 <= _OUTER + COURTYARD_MARGIN, "LCC silk square outside the courtyard"
    els.append(fp_rect(-s, -s, s, s, "F.SilkS", SILK_W))
    els.append(fp_line(-s, -(s - 0.6), -(s - 0.6), -s, "F.SilkS", SILK_W))

    # F.CrtYd: pad bounding box (+-3.70mm, see module docstring's OUTER cross-check) plus
    # this project's established +0.5mm margin.
    crtyd = _OUTER + COURTYARD_MARGIN
    els.append(fp_rect(-crtyd, -crtyd, crtyd, crtyd, "F.CrtYd", 0.05))

    els.append(fp_property_ref(0, -(crtyd + 1.0)))
    els.append(fp_property_val(0, crtyd + 1.0, "ADXL354_LCC14"))
    els.append(fp_fab_ref(0, 0))

    return assemble(
        "ADXL354_LCC14",
        "ADXL354/ADXL355, 14-terminal ceramic LCC (E-14-1), castellated (pads extend "
        "past the package edge for hand-solderability/inspectability). Pad size 1.8mm x "
        "0.68mm, 14 places; 3 pads on the top/bottom edges, 4 on the left/right edges. "
        "Geometry reconstructed from the datasheet's own Figure 80 (PCB Footprint "
        "Pattern); pin assignment from Figure 6 (Pin Configuration), CONFIRMED 2026-08-15 "
        "against ADI's own EVAL-ADXL354Z/EVAL-ADXL355Z board files -- see this file's own "
        "module docstring and hardware/README.md for the full evidence table and for why "
        "Figure 80's dissenting pin-1 marker is a bottom-view glyph in a top-view drawing.",
        "accelerometer MEMS ADXL354 LCC castellated E-14-1",
        els,
        model=MODEL_PATH,
    )


def self_check(modname: str, text: str, expected_numbered_pads: int) -> None:
    """Round-trip through kicad_pcb.py's OWN parser before writing to disk (same
    discipline as ../wl-sync/hardware/gen/gen_wl_sync_footprints.py's self_check()), AND
    verify every pad's parsed position/size matches PIN_POSITIONS exactly -- catching a
    sign/transcription error in this file, not just a malformed pad count."""
    start = text.find(f'(footprint "{modname}"')
    assert start == 0, f"{modname}: footprint block must start the file"
    block = _find_balanced(text, start)
    children = _split_children(block)
    pads = [c for c in children if _child_tag(c) == "pad" and not c.startswith('(pad ""')]
    assert len(pads) == expected_numbered_pads, (
        f"{modname}: {len(pads)} numbered pads, expected {expected_numbered_pads}"
    )

    at_re = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    size_re = re.compile(r"\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    num_re = re.compile(r'^\(pad\s+"([^"]*)"')
    seen: set[str] = set()
    for pad in pads:
        num = num_re.match(pad).group(1)
        seen.add(num)
        ax, ay = (float(v) for v in at_re.search(pad).groups())
        sw, sh = (float(v) for v in size_re.search(pad).groups())
        exp_x, exp_y_up, exp_side = PIN_POSITIONS[num]
        exp_y = -exp_y_up
        assert abs(ax - exp_x) < 1e-9 and abs(ay - exp_y) < 1e-9, (
            f"pad {num}: at ({ax},{ay}) != expected ({exp_x},{exp_y})"
        )
        exp_w, exp_h = (PAD_LONG, PAD_SHORT) if exp_side == "col" else (PAD_SHORT, PAD_LONG)
        assert abs(sw - exp_w) < 1e-9 and abs(sh - exp_h) < 1e-9, (
            f"pad {num}: size ({sw},{sh}) != expected ({exp_w},{exp_h})"
        )
    assert seen == set(PIN_POSITIONS), f"pad numbers {seen} != PIN_POSITIONS keys"
    check_silk_clears_pads(modname, text)


# ---------------------------------------------------------------------------
# Through-hole parts added by the NP-F power design (2026-12-06, plan Task 2). Neither is in
# KiCad 10.0.5's stock libraries in a form whose courtyard covers the real body; both are
# drawn here from the manufacturer's own drawing, cited at each constant.
# ---------------------------------------------------------------------------
def fp_pad_tht(number: str, x: float, y: float, size: float, drill: float, square: bool = False) -> str:
    """One plated through-hole pad, in the exact field order KiCad 10's stock THT footprints
    use (checked against Resistor_THT.pretty/R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_
    Horizontal.kicad_mod and Button_Switch_THT.pretty/SW_CK_JS202011CQN_DPDT_Straight.
    kicad_mod). Pin 1 is square-cornered, the THT convention those footprints follow."""
    shape = "rect" if square else "circle"
    return (
        f'\t(pad "{number}" thru_hole {shape}\n'
        f"\t\t(at {_fmt(x)} {_fmt(y)})\n"
        f"\t\t(size {_fmt(size)} {_fmt(size)})\n"
        f"\t\t(drill {_fmt(drill)})\n"
        f'\t\t(layers "*.Cu" "*.Mask")\n'
        f"\t\t(remove_unused_layers no)\n"
        f"\t)"
    )


#: E-Switch EG1218 SPDT slide switch -- drawing P040040 Rev C (10/30/07), the source
#: npf_budget.PARTS["sw1"] cites. "RECOMMENDED P.C.B. LAYOUT": 3 x phi0.90 holes on a 2.50 mm
#: pitch. Body 11.60 x 4.00 mm (top and end views), 5.40 mm tall plus a 2.00 mm actuator;
#: terminals 0.60 x 0.50 mm (diagonal 0.78 mm, inside the 0.90 mm hole). CIRCUIT: terminal 2
#: is common, 1 and 3 the throws. Three terminals only -- no support legs -- so there is no
#: extra pad to mark no-connect. The side view draws terminal 2 on the body's centre line,
#: so the body is centred on pad 2 here; the drawing's PCB layout is marked NOT TO SCALE, so
#: the courtyard takes a 0.5 mm margin (twice KiCad's 0.25 mm default) to absorb that.
EG1218_PITCH = 2.50
EG1218_HOLE = 0.90
EG1218_PAD = 1.40           # same 0.25 mm annular ring as the stock JS202011CQN footprint (0.9/1.4)
EG1218_BODY_L, EG1218_BODY_W = 11.60, 4.00
EG1218_CRTYD_MARGIN = 0.5


def build_eg1218() -> str:
    cx = EG1218_PITCH  # body centre = pad 2
    bx0, bx1 = cx - EG1218_BODY_L / 2, cx + EG1218_BODY_L / 2
    by = EG1218_BODY_W / 2
    m = EG1218_CRTYD_MARGIN
    els = [fp_pad_tht(str(i + 1), i * EG1218_PITCH, 0, EG1218_PAD, EG1218_HOLE, square=(i == 0))
           for i in range(3)]
    els.append(fp_rect(bx0, -by, bx1, by, "F.Fab", 0.1))
    els.append(fp_rect(-1.0, -0.5, 1.0 + 2 * EG1218_PITCH, 0.5, "F.Fab", 0.1))  # actuator slot
    els.append(fp_rect(bx0 - SILK_W, -by - SILK_W, bx1 + SILK_W, by + SILK_W, "F.SilkS", SILK_W))
    els.append(fp_rect(bx0 - m, -by - m, bx1 + m, by + m, "F.CrtYd", 0.05))
    els.append(fp_property_ref(cx, -by - 1.5))
    els.append(fp_property_val(cx, by + 1.5, "SW_Slide_SPDT_E-Switch_EG1218"))
    els.append(fp_fab_ref(cx, 0))
    return assemble(
        "SW_Slide_SPDT_E-Switch_EG1218",
        "E-Switch EG1218 SPDT slide switch, 3 x phi0.90mm holes on 2.50mm pitch, body "
        "11.60 x 4.00 x 5.40mm + 2.00mm actuator (E-Switch drawing P040040 Rev C, 10/30/07). "
        "Pad 2 is the common terminal.",
        "switch slide SPDT E-Switch EG1218",
        els,
        attr="through_hole",
        # Built by gen_wl_xshook_3dmodels.build_eg1218() from the same drawing (NP-F power
        # Task 6: the footprint was the board's only real component without a 3D body).
        model="${KIPRJMOD}/../lib/wl-xshook.3dshapes/SW_Slide_SPDT_E-Switch_EG1218.step",
    )


#: YAGEO PNP300 (3 W) axial wirewound-style power resistor, the inrush element
#: (npf_budget.PARTS["inrush"]). YAGEO PNP series Product specification April 3 2024 V.4,
#: Dimensions table, PNP300: L 11.5 +/- 1.0, phiD 4.6 +/- 0.5, phid 0.8 mm. The stock
#: R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal has the right pitch and pads but a
#: 5.00 mm-tall courtyard against a body up to 5.1 mm in diameter, so its courtyard does not
#: cover the real part at the top of its tolerance. This keeps that footprint's pads exactly
#: (2.4 mm pad, 1.2 mm drill, 15.24 mm pitch -- 15.24 leaves 1.37 mm per side between the
#: 12.5 mm worst-case body and the holes for the lead bend) and sizes body and courtyard from
#: the worst-case dimensions.
PNP300_PITCH = 15.24
PNP300_PAD, PNP300_DRILL = 2.4, 1.2
PNP300_L_MAX = 11.5 + 1.0
PNP300_D_MAX = 4.6 + 0.5
PNP300_CRTYD_MARGIN = 0.25  # KiCad library convention for THT bodies
#: Silkscreen-to-pad gap, mm, measured from the pad's copper to the near EDGE of the silk
#: line (not its centre). The worst-case body ends 1.37 mm from each pad centre -- only
#: 0.17 mm past the 2.4 mm pad -- so a silk outline drawn just outside the body crosses the
#: pad's own annulus (NP-F power Task 2 drew it there: silk edge x = 1.25 against a pad that
#: ends at x = 1.2, read by DRC as silk over copper). Each end of the outline is therefore
#: broken where it passes a pad, leaving this gap; the long edges at y = +/-(r + 0.12) clear
#: the 1.2 mm pad radius by more than a millimetre and are drawn whole.
PNP300_SILK_PAD_GAP = SILK_PAD_GAP
PNP300_SILK_W = SILK_W   # 0.12 until fab-prep Task 3 (JLCPCB's 0.15 mm least line width)


def build_pnp300() -> str:
    cx = PNP300_PITCH / 2
    bx0, bx1 = cx - PNP300_L_MAX / 2, cx + PNP300_L_MAX / 2
    r = PNP300_D_MAX / 2
    m = PNP300_CRTYD_MARGIN
    els = [fp_pad_tht("1", 0, 0, PNP300_PAD, PNP300_DRILL, square=True),
           fp_pad_tht("2", PNP300_PITCH, 0, PNP300_PAD, PNP300_DRILL)]
    els.append(fp_rect(bx0, -r, bx1, r, "F.Fab", 0.1))
    els.append(fp_line(0, 0, bx0, 0, "F.Fab", 0.1))
    els.append(fp_line(PNP300_PITCH, 0, bx1, 0, "F.Fab", 0.1))
    sw = PNP300_SILK_W
    sx0, sx1, sy = bx0 - sw, bx1 + sw, r + sw
    els.append(fp_line(sx0, -sy, sx1, -sy, "F.SilkS", sw))
    els.append(fp_line(sx0, sy, sx1, sy, "F.SilkS", sw))
    # The two ends, each broken around its pad: the gap's half-height is the pad radius plus
    # PNP300_SILK_PAD_GAP plus half the line width, so the line's own edge keeps the gap.
    gap = PNP300_PAD / 2 + PNP300_SILK_PAD_GAP + sw / 2
    for sx in (sx0, sx1):
        els.append(fp_line(sx, -sy, sx, -gap, "F.SilkS", sw))
        els.append(fp_line(sx, gap, sx, sy, "F.SilkS", sw))
    x0 = min(-PNP300_PAD / 2, bx0) - m
    x1 = max(PNP300_PITCH + PNP300_PAD / 2, bx1) + m
    y = max(PNP300_PAD / 2, r) + m
    els.append(fp_rect(x0, -y, x1, y, "F.CrtYd", 0.05))
    els.append(fp_property_ref(cx, -y - 1.0))
    els.append(fp_property_val(cx, y + 1.0, "R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal"))
    els.append(fp_fab_ref(cx, 0))
    return assemble(
        "R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal",
        "YAGEO PNP300 3W axial resistor, horizontal, pitch 15.24mm; body and courtyard sized "
        "to the worst-case L 12.5mm x phiD 5.1mm (YAGEO PNP spec V.4, 2024-04-03). Pads as "
        "the stock R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal.",
        "resistor axial PNP300 power inrush",
        els,
        attr="through_hole",
        # Nominal-size stand-in body (DIN0414: L 11.9, D 4.5 against the PNP300's nominal
        # 11.5 x 4.6) -- close enough to render and clear in CAD; the courtyard above, not
        # this model, is what carries the worst-case size.
        model="${KICAD10_3DMODEL_DIR}/Resistor_THT.3dshapes/R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal.step",
    )


#: TDK B32529 (metallized PET, stacked, 5 mm lead spacing) -- the 2.2 uF / 63 V DC film part
#: the owner chose for the averaging bank and the swap marker's hold capacitor (fab-prep
#: Task 5b, 2026-12-07: "TDK 5 %, widen footprint"). TDK Electronics, "Film Capacitors --
#: Capacitors for RFI Filtering, Smoothing, General-Purpose, Series/Type B3252*C/D/E/N/Q/R/T",
#: June 2026:
#:   p.2  lead spacing 5.0 +/- 0.4 mm and lead diameter d1 0.5 +/- 0.05 mm for B32529;
#:   p.6  "Ordering codes and packing units (lead spacing 5 mm)", 63 V DC row, 2.2 uF:
#:        max. dimensions w x h x l = 7.8 x 13.0 x 7.8 mm, B32529D0225+***.
#: The body is 7.8 mm square in plan, so which of w and l lies along the pins does not matter.
#: KiCad 10 ships no C_Rect footprint of a 7.8 x 7.8 body at 5 mm pitch (L7.2_W8.5 is wide
#: enough but 0.6 mm short along the pins). This keeps the stock
#: C_Rect_L7.2mm_W7.2mm_P5.00mm_FKS2_FKP2_MKS2_MKP2's pads exactly (1.6 mm pad, 0.8 mm drill:
#: 0.25 mm round the 0.55 mm worst-case lead) and sizes body and courtyard from TDK's maxima,
#: with KiCad's 0.25 mm THT courtyard margin -- 8.3 mm square, against the stock one's 7.7.
B32529_NAME = "C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529"
B32529_PITCH = 5.0
B32529_PAD, B32529_DRILL = 1.6, 0.8
B32529_L_MAX = 7.8   # along the pins
B32529_W_MAX = 7.8   # across them
B32529_H_MAX = 13.0
B32529_CRTYD_MARGIN = 0.25  # KiCad library convention for THT bodies


def build_b32529() -> str:
    cx = B32529_PITCH / 2
    bx0, bx1 = cx - B32529_L_MAX / 2, cx + B32529_L_MAX / 2
    by = B32529_W_MAX / 2
    m, sw = B32529_CRTYD_MARGIN, SILK_W
    els = [fp_pad_tht("1", 0, 0, B32529_PAD, B32529_DRILL),
           fp_pad_tht("2", B32529_PITCH, 0, B32529_PAD, B32529_DRILL)]
    els.append(fp_rect(bx0, -by, bx1, by, "F.Fab", 0.1))
    # Silk just outside the body: its inner edge (x = -1.475) is 0.675 mm from each pad
    # (edge at x = -0.8), past SILK_PAD_GAP.
    els.append(fp_rect(bx0 - sw, -by - sw, bx1 + sw, by + sw, "F.SilkS", sw))
    els.append(fp_rect(bx0 - m, -by - m, bx1 + m, by + m, "F.CrtYd", 0.05))
    els.append(fp_property_ref(cx, -by - m - 1.0))
    els.append(fp_property_val(cx, by + m + 1.0, B32529_NAME))
    els.append(fp_fab_ref(cx, 0))
    return assemble(
        B32529_NAME,
        "TDK B32529 film capacitor, radial, pin pitch 5.00mm, body 7.8 x 7.8 x 13.0mm max "
        "(TDK B3252* data sheet, June 2026, p.6, 63 V DC 2.2 uF row; leads p.2). Pads as the "
        "stock C_Rect_L7.2mm_W7.2mm_P5.00mm_FKS2_FKP2_MKS2_MKP2.",
        "C Rect film radial pin pitch 5.00mm TDK B32529",
        els,
        attr="through_hole",
        # Built by gen_wl_xshook_3dmodels.build_b32529() from the same maxima.
        model="${KIPRJMOD}/../lib/wl-xshook.3dshapes/" + B32529_NAME + ".step",
    )


def check_tht(modname: str, text: str, expected: dict[str, tuple[float, float]]) -> None:
    """Round-trip through kicad_pcb.py's own parser and confirm every pad sits where the
    drawing puts it -- the same discipline self_check() applies to the ADXL354."""
    block = _find_balanced(text, text.find(f'(footprint "{modname}"'))
    pads = [c for c in _split_children(block) if _child_tag(c) == "pad"]
    at_re = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    got = {re.match(r'^\(pad\s+"([^"]*)"', pd).group(1):
           tuple(float(v) for v in at_re.search(pd).groups()) for pd in pads}
    assert got == expected, f"{modname}: pads {got} != {expected}"
    assert '"F.CrtYd"' in text, f"{modname}: no courtyard"
    check_silk_clears_pads(modname, text)


def check_silk_clears_pads(modname: str, text: str) -> None:
    """No F.SilkS line (or edge of an F.SilkS rectangle) may come within SILK_PAD_GAP of a
    pad's copper, measured from the line's own edge (its centre less half its width). The
    distance is from the segment to the pad's real outline: its rectangle for a rect or
    roundrect pad (every pad these footprints draw is unrotated), its disc for a round one.
    Added with the PNP300 fix (NP-F power Task 6): its first outline passed 0.05 mm outside
    the pads' extent with a 0.12 mm line, which only DRC on a routed board ever saw. Made
    exact, and given JLCPCB's pad-to-silk gap, at fab-prep Task 3 (2026-12-06): it used to
    take a rectangular pad as the disc round its diagonal, which cannot tell the LCC's long
    pads from their square's corners."""
    import math
    block = _find_balanced(text, text.find(f'(footprint "{modname}"'))
    kids = _split_children(block)
    at_re = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    size_re = re.compile(r"\(size\s+([\d.]+)\s+([\d.]+)\)")
    se_re = re.compile(r"\(start\s+(-?[\d.]+)\s+(-?[\d.]+)\)\s*\(end\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
    wid_re = re.compile(r"\(width\s+([\d.]+)\)")

    def seg_pt(x1, y1, x2, y2, px, py):
        dx, dy = x2 - x1, y2 - y1
        t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy)
                                                 / (dx * dx + dy * dy)))
        return math.hypot(x1 + t * dx - px, y1 + t * dy - py)

    def seg_rect(x1, y1, x2, y2, rx0, ry0, rx1, ry1):
        def inside(x, y):
            return rx0 <= x <= rx1 and ry0 <= y <= ry1
        if inside(x1, y1) or inside(x2, y2):
            return 0.0
        edges = [(rx0, ry0, rx1, ry0), (rx1, ry0, rx1, ry1), (rx1, ry1, rx0, ry1), (rx0, ry1, rx0, ry0)]

        def cross(ax, ay, bx, by, cx, cy):
            return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        for ex1, ey1, ex2, ey2 in edges:
            d1, d2 = cross(x1, y1, x2, y2, ex1, ey1), cross(x1, y1, x2, y2, ex2, ey2)
            d3, d4 = cross(ex1, ey1, ex2, ey2, x1, y1), cross(ex1, ey1, ex2, ey2, x2, y2)
            if d1 * d2 < 0 and d3 * d4 < 0:
                return 0.0
        return min([seg_pt(x1, y1, x2, y2, cx, cy) for cx, cy in
                    ((rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1))]
                   + [seg_pt(*e, x1, y1) for e in edges] + [seg_pt(*e, x2, y2) for e in edges])

    pads = []
    for pd in (c for c in kids if _child_tag(c) == "pad"):
        x, y = (float(v) for v in at_re.search(pd).groups())
        w, h = (float(v) for v in size_re.search(pd).groups())
        rect = re.match(r'\(pad\s+"[^"]*"\s+\w+\s+(rect|roundrect)', pd) is not None
        pads.append((x, y, w, h, rect))
    segs = []
    for c in kids:
        if '"F.SilkS"' not in c or _child_tag(c) not in ("fp_line", "fp_rect"):
            continue
        x1, y1, x2, y2 = (float(v) for v in se_re.search(c).groups())
        hw = float(wid_re.search(c).group(1)) / 2
        assert hw * 2 >= SILK_W - 1e-9, f"{modname}: silk line {hw * 2} mm, under {SILK_W}"
        if _child_tag(c) == "fp_line":
            segs.append((x1, y1, x2, y2, hw))
        else:
            segs += [(x1, y1, x2, y1, hw), (x2, y1, x2, y2, hw),
                     (x2, y2, x1, y2, hw), (x1, y2, x1, y1, hw)]
    assert segs, f"{modname}: draws no F.SilkS lines -- nothing was checked"
    for x1, y1, x2, y2, hw in segs:
        for px, py, w, h, rect in pads:
            if rect:
                d = seg_rect(x1, y1, x2, y2, px - w / 2, py - h / 2, px + w / 2, py + h / 2)
            else:
                d = max(0.0, seg_pt(x1, y1, x2, y2, px, py) - max(w, h) / 2)
            assert d - hw >= SILK_PAD_GAP - 1e-9, (
                f"{modname}: silk ({x1},{y1})-({x2},{y2}) edge is {d - hw:.3f} mm from the pad "
                f"at ({px},{py}), under the {SILK_PAD_GAP} mm silk-to-pad gap")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text = build_adxl354_lcc14()
    self_check("ADXL354_LCC14", text, 14)
    out_path = OUT_DIR / "ADXL354_LCC14.kicad_mod"
    out_path.write_text(text)
    print(f"wrote {out_path} ({len(text)} bytes), 14 pads")

    for modname, text, pads in (
        ("SW_Slide_SPDT_E-Switch_EG1218", build_eg1218(),
         {str(i + 1): (i * EG1218_PITCH, 0.0) for i in range(3)}),
        ("R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal", build_pnp300(),
         {"1": (0.0, 0.0), "2": (PNP300_PITCH, 0.0)}),
        (B32529_NAME, build_b32529(), {"1": (0.0, 0.0), "2": (B32529_PITCH, 0.0)}),
    ):
        check_tht(modname, text, pads)
        out_path = OUT_DIR / f"{modname}.kicad_mod"
        out_path.write_text(text)
        print(f"wrote {out_path} ({len(text)} bytes), {len(pads)} pads")


if __name__ == "__main__":
    main()
