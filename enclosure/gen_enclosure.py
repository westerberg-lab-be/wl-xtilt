"""Parametric wl-xtilt enclosure for the Formlabs Form 4B.

Printed in Rigid 4000, not Rigid 10K: 10K is ~2.5x stiffer but glass-filled and
brittle, and this box is unbolted and re-bolted every time the chair is cleaned,
so it will eventually be dropped. Shell stiffness is secondary anyway -- the
captive-bolt boss under the accelerometer is what keeps the load path short
(spec Sec.7.2), which is why boss placement is tested and wall thickness is not.

Heat-set inserts are an FDM technique and must NOT be used: SLA resin is a
thermoset, so it crazes rather than reflowing around a hot insert. Bosses are
sized for press-fit brass bushings bonded with epoxy. See enclosure/README.md
for the full material rationale, the copper-foil EMI liner, and -- because this
is the one place the boss/bushing choice touches a load-bearing mechanical
argument rather than a preference -- the bushing/clamp-load assessment for the
boss that sits under the ADXL354 (this file's `boss_centres()[0]`).

GEOMETRY DISCIPLINE, load-bearing not stylistic: every coordinate this module
places is IMPORTED from wl_xtilt.geometry, never restated. `boss_centres()`
returns `list(BOLT_XY_MM)` verbatim -- boss #0 lands under the accelerometer
only because BOLT_XY_MM[0] == ACC_XY_MM already, one module away, and is
checked there (tests/test_geometry.py). Two generators each keeping their own
copy of that one coordinate is exactly how a resin enclosure this thin (4 GPa,
not 70) quietly stops being acceptable -- see wl_xtilt/geometry.py's own
docstring. Do not add a local BOSS_XY_MM or similar; import boss_centres()'s
own source instead.

THE z=WALL_MM CAVITY CUT, stated because getting it wrong is silent: the
interior cavity is subtracted starting at z=WALL_MM, not z=0. Cutting from
z=0 removes the floor entirely -- the box would still "build" (the boolean
succeeds, export succeeds, nothing raises) but there would be no material left
under the bosses to stand on, and no printed floor at all. This is exactly the
kind of defect this project's own practice note warns about: a command that
exits 0 and silently produces the wrong solid. `test_base_encloses_the_board_
with_wall_clearance` checks the OUTER footprint, not the floor, so it would not
catch this either -- the floor is verified below in main() by construction
(the cavity height is INNER_H_MM, one WALL_MM short of the block's own total
height, on purpose) and by actually reading the exported solid's bounding box
and volume, not by trusting the code that produced it.

THE SENSOR-BOSS CLAMP PILLAR (Task 12b) closes the one load-path joint Task 12
left open: without it the PCB only RESTS on the sensor boss's shoulder
(gravity and the bolt shank's own snug fit in the 2.2mm hole, nothing more),
free to separate under vibration -- spec Sec.7.1 forbids exactly that anywhere
in the load path. A normal washer-and-bolt sandwich cannot close it at this
one boss: U5's own 6 x 6mm ceramic body (half-width 3.0mm, confirmed directly
against hardware/lib/wl-xtilt.pretty/ADXL354_LCC14.kicad_mod's F.Fab/F.SilkS
body rect, exactly (-3,-3) to (3,3) in the footprint's own frame) sits on the
board's TOP face directly over the boss, so even the smallest M2 hardware
would land on the package, not the board -- see enclosure/README.md's "boss
under the sensor" section for the full argument this generator was left with
at the end of Task 12.

build_lid() below closes that gap with a two-stage pillar landing in the
~2.75mm annulus between U5's body and the boss's own 5.75mm edge (TASK 12C
grew both the boss and this annulus -- see BOSS_D_MM's own comment), centred
on sensor_clamp_centre() -- offset from ACC_XY_MM toward -Y ("south"), not an
arbitrary axis: every real part floorplan.md places in the sensor corner was
read back from hardware/tilt/tilt.kicad_pcb's own placed footprints
(hardware/gen/kicad_pcb.py's footprint_courtyard()/place_point(), the same
technique that module's own docstring documents), not reasoned from U5's
symmetric footprint alone. The other three axis-aligned directions land at
2.625mm (+Y, to C15 -- the worst of the four, despite being the direction a
purely-U5-symmetric read would suggest first), 7.00mm (+X, to C16) and
7.00mm (-X, to C15) -- C15/C16 a pair of tall THT box-film filter capacitors
with no sourced standing height anywhere in this repository; -Y is the only
one with double-digit clearance (11.375mm, to C15). This direction choice
itself was set at Task 12b and re-verified, not revisited, at Task 12c.

The pillar is NECKED, not a single uniform slender post, because a uniform
post sized to the annulus buckles (Euler, fixed-free, conservative) at only a
small fraction of the stepped design's real capacity -- not obviously enough
margin over even a generously-estimated vibration retention load. Only the
bottom PILLAR_NECK_H_MM of the span shares height with U5's own package
(sourced from the ADXL354's own E-14-1 package drawing, hardware/part-
selection.md Sec.2.2: body height Max 2.25mm, plus a 0.25mm process margin)
and needs the tight annulus diameter; above that there is no more U5 package
to clear, so the pillar flares to the much stiffer PILLAR_FAT_D_MM for the
rest of its ~22mm span. This is not a marginal improvement: the fixed-free
buckling mode shape carries essentially zero bending moment at the FREE end
(the board contact, where the weak neck necessarily sits) and its maximum at
the FIXED end (the lid, where the pillar is fat), so concentrating the
tight-diameter section there costs far less capacity than a uniform post of
the same minimum diameter would. Full numbers, both bounds, and the
physically-grounded (board mass x a generous g-level, not a sourced vibration
spec) retention-force comparison are in enclosure/README.md -- not
reproduced here because they are numbers to verify against that document,
not to duplicate and risk drifting from it.

TASK 12B FIX ROUND 1 added two more numbers the brief also asked for and a
controller-ruled constant: the pillar's own LATERAL (bending) stiffness
(derived, not assumed -- and found not to govern the sensor's own load path,
for reasons specific to this joint, not just "buckling is worse"), and
PILLAR_INTERFERENCE_MM, a small provisional axial interference build_lid()
now prints the pillar long by, so it seats under real stored preload rather
than a zero-margin hard stop. See that constant's own comment and
enclosure/README.md for both -- again not reproduced here.

TASK 12C found that fix round 1's own pinned interference (0.05mm), while
safe, was NOT manufacturable at real print tolerance: an independent finite-
element buckling solver (not the Rayleigh quotient the paragraph above uses,
which turned out to read 3.7% optimistic) put the true capacity of the OLD
1.5mm neck at ~75.2N against a ~46N seating force -- and adding Form 4B's own
+-0.1mm print tolerance pushed the worst case to 0.54x margin, a failing
design. BOSS_D_MM grew from 10.0mm to 11.5mm specifically to open the neck
from 1.5mm to 2.25mm (I_neck ~ D^4, so a 5.06x stiffness gain from a 50%
diameter increase), and PILLAR_FAT_D_MM grew from 3.0mm to 6.0mm alongside it
-- both re-verified radially against the real board, not assumed. See each
constant's own comment, and enclosure/README.md's "Task 12c" section, for the
full re-derivation (finite-element eigenvalue, cross-checked against an
independent closed-form solution) and the PILLAR_INTERFERENCE_MM this
capacity supports.

TASK 12C FIX ROUND 1 found two things wrong in that first pass, both in the
numbers, not the geometry. An arbitrating review derived the same buckling
problem from scratch (the same FE method plus an independent exact
closed-form solution) and confirmed the geometry and the verdict, but caught
that every fat-stage figure above had been computed at fat_len=19.9mm -- the
bare-nominal pillar length before PILLAR_INTERFERENCE_MM is added -- while
build_lid() itself has always built fat_len=20.05mm (pillar_len minus
PILLAR_NECK_H_MM, with the interference folded into pillar_len first). The
produced SOLID was never wrong; only the hand-derived numbers describing it
were. Second, the same review confirmed PILLAR_FAT_D_MM=8.0mm -- not the
6.0mm this task first chose -- is what this task's own motivating
"~3.2x/~2.4x" margin figures actually describe, and that 8.0mm still clears
C15/C16 with comfortable room: free margin on a first-run SLA part whose
first-article measurement is still pending, worth taking. PILLAR_FAT_D_MM
grew again, 6.0mm to 8.0mm, this round; PILLAR_INTERFERENCE_MM did not move.
See each constant's own comment, and enclosure/README.md's "Task 12c" section
("Fix round 1" specifically), for the corrected derivation.

TASK 12C FIX ROUND 2 found a defect out of that round's own scope but not
willing to leave before fabrication: PILLAR_NECK_H_MM's own comment budgets
U5_BODY_MAX_HEIGHT_MM + PILLAR_CLEARANCE_MM (2.25+0.25=2.5mm) on the
assumption the fat/neck step sits that far above the board regardless of
PILLAR_INTERFERENCE_MM. build_lid() broke that assumption by folding the
interference into fat_len -- which pushed the step down by the same amount,
eating PILLAR_INTERFERENCE_MM's own length out of the U5 clearance budget and
leaving only 0.10mm of real clearance at the 0.15mm interference this project
settled on: thinner than PILLAR_CLEARANCE_MM's own 0.25mm standard, and
thinner than Form 4B's own +-0.1mm print tolerance, so roughly half of
printed units would land with the 8.0mm fat stage (which overhangs U5's
6.0mm-square package on every side) touching or bearing on the sensor's own
ceramic package -- clamp load through the accelerometer, not the board,
undetected by any test that existed before this round. Not a present
collision (re-confirmed by Boolean intersection against U5's real footprint
and Max height, both at nominal and at Form 4B's own worst case), but a
margin defect, and this project's own repeated experience is that margin
defects become collisions the first time a real tolerance stack goes the
wrong way. Fixed by charging PILLAR_INTERFERENCE_MM to the NECK instead of
the fat stage, restoring the step's height above the board to exactly
PILLAR_NECK_H_MM regardless of the interference chosen -- true nominal
clearance restored to 0.25mm, worst-case clearance to 0.15mm. Cost: a longer
neck is a longer weak segment, so buckling capacity fell from 1728.58N to
1561.18N (-9.68%) and the worst-case margin at 0.25mm from 1.89x to 1.76x --
re-derived by the same two independent methods (exact closed-form and FE)
every prior round used, still comfortably above the margin this project has
treated as a floor. See PILLAR_NECK_H_MM's and PILLAR_INTERFERENCE_MM's own
comments, and enclosure/README.md's "Task 12c" section ("Fix round 2"
specifically), for the full re-derivation and the Boolean verification.

NP-F POWER, plan Task 7 (2026-12-06; spec docs/superpowers/specs/2026-12-06-wl-shook-
npf-power-design.md Sec.7). The 18650 bay, its hatch, the recessed USB-C port and the
USB-CONNECTED indicator's opening are REMOVED -- not left unused. The box is powered from
an external Sony NP-F pack on a bought plate (Adafruit 2089) bolted to a wing of the
base's +X wall (PLATE_FACE explains the face), and the plate's lead enters through the
wall in front of J1 over a strain-relief saddle (PACK_* below). INNER_H_MM was re-derived
from a survey of every footprint on the regenerated board (PART_HEIGHTS_MM) and stays
21.5, with a 1.8 mm relief pocket over the holdover bank (BANK_RELIEF_*). Every lid
opening is now centred on the feature it serves rather than its footprint's origin. The
cell, the hatch and the USB plug, and Task 12d's reasoning about them, are history in
enclosure/README.md ("Task 12d" and "NP-F power").
"""

import math
import re
from pathlib import Path
from typing import NamedTuple

from build123d import (
    Align,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Polyline,
    Pos,
    Rot,
    export_step,
    export_stl,
    extrude,
    make_face,
)

from wl_xtilt.geometry import (
    ACC_XY_MM,
    BOARD_OUTLINE_MM,
    BOARD_THICKNESS_MM,
    BOLT_XY_MM,
    WALL_MM,
)

#: Boss outer diameter, millimetres. Deliberately larger than the ADXL354's own
#: 8.4 x 8.4mm courtyard (radius to the boss edge is 5.75mm; the courtyard's
#: nearest edge is 4.2mm out, its far corner 5.94mm out) -- this is fine, not a
#: defect, because the boss lands on the board's BOTTOM (bare, single-sided
#: assembly -- every one of this board's 133 footprints, U5 included, is on
#: F.Cu; nothing is ever placed on B.Cu, confirmed against the committed
#: hardware/tilt/tilt.kicad_pcb) while the sensor sits on the TOP. A boss
#: slightly larger than the part it supports gives the solder joints directly
#: above it MORE direct support, not less -- see README.md's clamp-load section.
#:
#: TASK 12C: grown from 10.0mm to 11.5mm -- a buckling-capacity fix, not styling.
#: BOSS_D_MM is what pins PILLAR_NECK_D_MM (below), and the neck was too thin at
#: 1.5mm: an independent finite-element buckling solver put its true capacity at
#: ~75.2N against a ~46N seating force at the (then) pinned 0.05mm interference --
#: only 1.6x margin -- and added to Form 4B's own +-0.1mm print tolerance, the
#: worst case fell to 0.54x margin (fails). Growing the boss by 1.5mm buys +0.75mm
#: on the neck's own radius (2.25mm diameter, up from 1.5mm); since I_neck ~ D^4,
#: that is a 5.06x stiffer neck, not a 50% one. Re-verified radially against the
#: real, committed board, not carried over from a prior round's note: the boss's
#: new 5.75mm reach still clears every real neighbour (nearest is C15, 7.00mm from
#: ACC_XY_MM along +Y -- 1.25mm to spare) and hardware/gen/gen_tilt_pcb.py's own
#: SENSOR_SHELF_Y0_MM still starts packing the sensor-sheet parts at y=25.0, now
#: 1.25mm clear of the boss's own y=23.75 reach (25.0 - 23.75) -- tightened from the
#: old 2.0mm margin, but still clear, not a collision. TASK 12C FIX ROUND 1: this
#: margin had been enforced only by a comment in each file (BOSS_D_MM here,
#: SENSOR_SHELF_Y0_MM there) -- both had already gone stale once (see
#: enclosure/README.md's "Also fixed: the stale footnote"). It is now also a real,
#: automated check: tests/test_enclosure.py::
#: test_sensor_shelf_start_still_clears_the_grown_boss imports BOTH constants and
#: fails the moment they drift into each other, without either one moving from
#: where it already lives (see "Should BOSS_D_MM move to wl_xtilt.geometry?"
#: below -- this is a coupling check between two existing constants, not a
#: relocation of either). See enclosure/README.md, "Task 12c," for the full
#: neighbour survey and the buckling re-derivation (a real finite-element
#: eigenvalue solve, cross-checked against an independent closed-form solution)
#: this size was chosen against.
#:
#: NOT moved to wl_xtilt.geometry despite sizing a feature that now reaches close
#: to real board neighbours -- reviewed, not skipped. Unlike BOARD_THICKNESS_MM (a
#: literal physical property of the real board that this generator needs to find a
#: real surface the pillar must touch, independently checked against the committed
#: board by its own test), BOSS_D_MM is a property of the ENCLOSURE -- a mechanical
#: sizing choice, not a fact about the board. Its one point of contact with PCB
#: layout (gen_tilt_pcb.py's own shelf_fill() start position, above) is a fact
#: about an ALREADY-COMMITTED board that will not be regenerated in response to
#: enclosure changes; it is re-checked here, by reading the real board back, not by
#: a second generator importing this constant. A future task that needs
#: gen_tilt_pcb.py to assert this relationship in code, not prose, is the point to
#: revisit this call -- see wl_xtilt/geometry.py's own note on this same review.
BOSS_D_MM = 11.5

#: Boss height above the cavity floor, millimetres.
BOSS_H_MM = 6.0

#: Gap between the board's edge and the wall, millimetres, on every side. It was zero until
#: 2026-12-12 ("the board is located by its four bolts, not by the walls" -- true, and no
#: reason for the walls to touch it): a board at any positive tolerance, or with a stub left
#: by the break-away rails on its two long edges, could not drop in. 0.5 covers, per side,
#: PCBWay's +-0.2 mm routed outline halved by centring on the bolts (0.1), the M2 bolts' own
#: 0.1 mm float in the 2.2 mm holes, Form 4B's +-0.1, and ~0.2 mm of stub (assumed; file a
#: longer one off).
BOARD_SIDE_GAP_MM = 0.5
#: The cavity's plan size, millimetres: the board plus the gap. The SHELL is sized from this;
#: board_to_part() and everything placed on the board still use BOARD_OUTLINE_MM.
CAVITY_MM = (BOARD_OUTLINE_MM[0] + 2 * BOARD_SIDE_GAP_MM,
             BOARD_OUTLINE_MM[1] + 2 * BOARD_SIDE_GAP_MM)

#: Clearance round a through-hole pad that stands over a bolt boss, millimetres radial: room
#: for the solder fillet and a slightly bent lead tail (see boss_reliefs()).
BOSS_RELIEF_CLEARANCE_MM = 0.5

#: Bushing bore diameter, millimetres -- the location hole in the resin that takes
#: the brass insert. SOURCED 2026-09-12 against the manufacturer's own table; the
#: insert's internal thread is M2 and its internal bore is not a parameter here.
#:
#: PART: Tappex 002M2, Multisert(R) unheaded, brass, M2. Its own catalogue table
#: (KVT/Tappex "Thread inserts" catalogue, Multisert section, and the identical
#: table in TME's KVT-001M2.5-EN datasheet) specifies, for the M2 size:
#:
#:     l  (insert length)      3.10 mm  (0 / -0.25)
#:     D  (LOCATION HOLE)      3.00 - 3.30 mm     <- this constant
#:     W  (min wall)           1.35 mm
#:     D1 (min boss diameter)  6.0 mm
#:     T  (min hole depth)     3.2 mm
#:
#: This boss clears every one of those with margin: wall (11.5-3.30)/2 = 4.10mm
#: against 1.35 needed, BOSS_D_MM 11.5 against 6.0, BOSS_H_MM 6.0 against 3.2.
#:
#: WAS 4.2, WHICH MATCHED NO M2-CLASS INSERT AT ALL. The old value was flagged in
#: README.md as "a plausible size ... not sourced against a specific catalogue
#: part", and it was: Tappex's location holes go 3.00-3.30 for M2, 3.70-4.00 for
#: M2.5 AND M3, and 4.60-5.00 for M3.5 -- 4.2 falls in the gap between M3 and M3.5
#: and is not the hole for any of them. Note the direction of the correction: the
#: bore SHRINKS, so the boss gains material. README.md's clamp-pillar buckling
#: analysis treats the boss as an annulus of BOSS_D_MM OD and BUSHING_D_MM bore,
#: so its section properties move the favourable way and its margins only improve
#: -- but the numbers printed there were computed at 4.2 and are now conservative
#: rather than current.
#:
#: THERMOSET CAVEAT, and why the TOP of the range is specified. Tappex position
#: the unheaded Multisert for thermoplastics, and 3.00-3.30 is a PRESS-IN range:
#: the insert OD sits above it and the interference is taken up by the plastic
#: yielding. Spec Sec.7.3 is explicit that this shell is a thermoset -- "it does
#: not reflow around an insert, it crazes" -- which is why that same sentence
#: specifies bushings "bonded with epoxy". Using 3.30, the loosest fit Tappex
#: sanction, keeps their spec while minimising the interference a thermoset has to
#: absorb, and lets the epoxy carry the joint. FIRST-ARTICLE CHECK: inspect the
#: four bosses for crazing after insertion. If they craze, spec Sec.7.3's own
#: second option -- a printed hex pocket capturing a standard M2 nut (4.0mm across
#: flats, 1.6mm thick, leaving ~3.4mm of boss wall) -- removes the interference
#: question entirely.
BUSHING_D_MM = 3.30

#: Radius, millimetres, of the annulus around each bolt boss that the copper-foil
#: liner must NOT cover. The liner is tied to AGND at one point (spec Sec.4.1); the
#: bushing inside each boss is bolted to the chair (spec Sec.7.2). Foil bridging the
#: two bonds AGND to the chair and destroys the float, which is the same failure
#: gen_tilt_pcb.py:134-139 leaves the mounting holes unnetted to prevent -- that
#: comment reasons about the PAD and is silent about the FOIL, and its premise
#: ("the enclosure is 3D-printed resin (non-conductive)") stops being true the
#: moment the liner exists. BOSS_D_MM/2 + 2.0mm: clears the boss with a margin a
#: person applying foil tape by hand can actually hold to.
LINER_KEEPOUT_R_MM = BOSS_D_MM / 2 + 2.0

#: Interior cavity height, millimetres, measured up from the floor's top face.
#:
#: 30.0 until 2026-08-15 (sized, never explicitly, for a cell lying ON the board); 21.5 from
#: Task 12d, when the 18650 moved into its own floor-level bay and three things bound the
#: cavity -- the cell (18.50 + 3.00), the 5 mm THT LED D11 (19.20 + 2.30) and J3's BNC
#: (21.30 + 0.20). See README.md, "Task 12d", kept there as history.
#:
#: NP-F POWER, plan Task 7 (2026-12-06): RE-DERIVED, AND IT DOES NOT MOVE. The cell and D11
#: are gone (spec Sec.4.1, Sec.7). PART_HEIGHTS_MM below surveys every footprint on the
#: regenerated board, each height with its source; the five tallest above the board's top
#: face (BOSS_H_MM + BOARD_THICKNESS_MM = 7.6 mm above the floor) are:
#:
#:   C2-C5  bank cells, CDE DGH105Q2R7     15.50  (L 14 + alpha 1.5 = L1)   -> 23.10
#:   J2     BNC (was J3), TE C-1478204     13.70                            -> 21.30
#:   C28/C32/C36/C43  WIMA MKS 2 2.2 uF    13.00                            -> 20.60
#:                    (TDK B32529 since fab-prep Task 5b, 2026-12-07: 13.0 max, the same)
#:   RV1    Bourns 3296W                   11.05                            -> 18.65
#:   SW1    E-Switch EG1218                 7.40  (5.40 body + 2.00 knob)   -> 15.00
#:
#: The bank cells are the tallest thing in the box, and they do NOT set this constant: they
#: sit under BANK_RELIEF (below), a 1.8 mm pocket in the lid's underside. Raising the whole
#: cavity for them instead (to 7.6 + 15.5 + 0.2 = 23.3) would sink the BNC's barrel tip from
#: 0.20 mm to 2.00 mm below the lid -- and the BNC is the one mating problem on this box that
#: is already marginal (README.md, "What the BNC still needs": Task 12d's own rule is that
#: this constant must not be raised for anything the BNC then pays for). A pocket costs the
#: lid 1.8 mm of thickness over the bank row and nothing else. So the flat-lid bound is the
#: tallest part NOT under a relief -- the BNC -- plus LID_CLEARANCE_MM, the 0.20 mm Task 12d
#: gave the binding part:
#:
#:   7.6 + 13.70 + 0.20 = 21.50
#:
#: tests/test_enclosure.py::test_inner_height_is_set_by_the_tallest_remaining_part holds that
#: arithmetic against PART_HEIGHTS_MM, and test_every_part_clears_the_seated_lid holds it
#: against the produced solid for every part on the board, the relieved bank included.
#:
#: The clamp pillar's whole buckling chain derives from this constant. It did not move, so
#: the chain's geometry did not; its NUMBERS were still re-derived (README.md, "NP-F power",
#: "The clamp-pillar chain"), and one input did change: the boss bore, 4.2 -> 3.30 mm since
#: 2026-09-12, which makes the boss stiffer and the margin very slightly WORSE, not better as
#: BUSHING_D_MM's own comment had assumed.
INNER_H_MM = 21.5

#: Clearance between the binding part and the lid's underside, millimetres -- the 0.20 mm
#: Task 12d left the BNC, made a named rule so the relief pocket below is sized by the same
#: one rather than a second number.
LID_CLEARANCE_MM = 0.20

#: `{footprint lib id: (height above the board's top face, mm; source)}` for EVERY footprint
#: on the committed board -- tests/test_enclosure.py::test_part_heights_cover_every_footprint_
#: on_the_board fails the moment a footprint arrives without one. Nothing here is measured.
#: Where the part is selected and its maker publishes a height, that height is used; where
#: KiCad's stock 3D model is a generic body of the wrong height (the bank cells' D8 model is
#: 8.0 mm, the WIMA W7.2 model 9.0 mm), the stock model is NOT used. Otherwise the figure is
#: the bounding-box top of the footprint's own KiCad 10.0.5 stock 3D model, read with
#: build123d.import_step on 2026-12-06 -- a file on disk anyone can re-read, labelled as such.
_STOCK = "KiCad 10.0.5 stock 3D model, bounding-box top (import_step, 2026-12-06)"
PART_HEIGHTS_MM = {
    "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm": (
        15.5, "CDE DGH series catalog (Mar-24), DGH105Q2R7 row: L 14 mm, alpha 1.5 mm, "
              "L1 = L + alpha (npf_budget.PARTS['bank_cell']); radial can standing on the board"),
    "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical": (
        13.70, "Amphenol RF 112404 dwg (the BOM part, gen_tilt_detector.py 2026-08-17 note): "
               "18.20 overall - 4.50 pin protrusion; the original TE C-1478204 Rev C gives "
               "the same figure (README.md, 'Component heights'); KiCad ships no model for it"),
    "wl-xtilt:C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529": (
        13.0, "TDK B3252* data sheet (June 2026) p.6, 63 V DC, 2.2 uF row, B32529D0225: max. "
              "w x h x l 7.8 x 13.0 x 7.8 (gen_tilt_detector.FOOTPRINT_C_AVE / "
              "FOOTPRINT_HOLD_C, fab-prep Task 5b; the WIMA MKS 2 body it replaced was also "
              "H 13)"),
    "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical": (11.05, _STOCK),
    "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2": (
        9.0, _STOCK + "; no MPN on the BOM yet, so no maker's height exists to prefer"),
    "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical": (
        8.54, _STOCK + " (pin tips; the shunt sits over them)"),
    "wl-xtilt:SW_Slide_SPDT_E-Switch_EG1218": (
        7.40, "E-Switch drawing P040040 Rev C (EG1218, 10/30/07): body 5.40 + actuator 2.00"),
    "wl-xtilt:R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal": (
        5.1, "YAGEO PNP series spec (April 3, 2024 V.4): PNP300 phiD 4.6 +/- 0.5, lying flat "
             "(npf_budget.PARTS['inrush'])"),
    "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal": (
        4.8, "JST PH catalogue (ePH.pdf) p.1, side-entry assembly layout '(4.8)'"),
    "Button_Switch_THT:SW_PUSH_6mm": (4.3, _STOCK),
    "wl-xtilt:ADXL354_LCC14": (
        2.25, "ADI E-14-1 package drawing, Max (U5_BODY_MAX_HEIGHT_MM; part-selection.md 2.2)"),
    "Diode_SMD:D_SMA": (2.22, _STOCK),
    "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm": (1.75, _STOCK),
    "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm": (1.75, _STOCK),
    "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm": (1.75, _STOCK),
    "Capacitor_SMD:C_1206_3216Metric": (1.6, _STOCK),
    "Package_TO_SOT_SMD:SOT-23-5": (1.55, _STOCK),
    "Package_SO:VSSOP-8_3x3mm_P0.65mm": (1.35, _STOCK),
    "Diode_SMD:D_SOD-123": (1.26, _STOCK),
    "Capacitor_SMD:C_0805_2012Metric": (1.25, _STOCK),
    "Inductor_SMD:L_0805_2012Metric": (1.25, _STOCK),
    "Package_TO_SOT_SMD:SOT-23": (1.2, _STOCK),
    "Package_TO_SOT_SMD:SOT-23-8": (1.2, _STOCK),
    "LED_SMD:LED_1206_3216Metric": (1.1, _STOCK),
    "Package_SO:MSOP-8_3x3mm_P0.65mm": (0.95, _STOCK),
    "Package_TO_SOT_SMD:TSOT-23-6": (0.95, _STOCK),
    "Capacitor_SMD:C_0603_1608Metric": (0.8, _STOCK),
    "Inductor_SMD:L_0603_1608Metric": (0.8, _STOCK),
    "Resistor_SMD:R_0603_1608Metric": (0.45, _STOCK),
    # fab-prep Task 5 fix round 1: R56 (the rail-failure divider's low leg) moved to 0805; its
    # part is chosen (YAGEO RT0805BRD071M05L, hardware/tilt/fab/parts-map.csv), so the maker's
    # height is used, kept as the larger of it and the stock model's 0.45 mm (fix round 2).
    "Resistor_SMD:R_0805_2012Metric": (
        0.60, "YAGEO RT series datasheet (Feb. 12, 2026 V.17) p.4 Table 1: RT0805 H 0.50 +/- 0.10 mm, "
              "0.60 max; the KiCad 10.0.5 stock model reads 0.45 (import_step, 2026-12-07)"),
    "MountingHole:MountingHole_2.2mm_M2": (0.0, "a drilled hole, no body"),
    "TestPoint:TestPoint_Pad_D2.5mm": (0.0, "a bare SMD pad, no body"),
    "TestPoint:TestPoint_THTPad_1.5x1.5mm_Drill0.7mm": (0.0, "a bare THT pad, no body"),
}

# ---------------------------------------------------------------------------
# The holdover bank's relief pocket (NP-F power, plan Task 7)
# ---------------------------------------------------------------------------
#: The four holdover cells (C2-C5), resolved by footprint, never by designator.
BANK_CELL_FOOTPRINT = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
BANK_CELL_COUNT = 4
#: The can's centre in the footprint's own frame: its F.Fab circle's centre (origin is pad 1,
#: the can is centred between the 3.5 mm-pitch leads).
BANK_CELL_CENTRE_LOCAL_MM = (1.75, 0.0)
#: Can diameter with its tolerance, millimetres -- npf_budget's own "D 8 mm (8.5 mm with
#: tolerance)" for the DGH105Q2R7, and the same 4.25 mm radius the footprint's courtyard draws.
BANK_CELL_D_MAX_MM = 8.5
#: Seated height, millimetres: CDE's L1 = L + alpha = 14 + 1.5 (PART_HEIGHTS_MM's own entry).
BANK_CELL_H_MM = 14.0 + 1.5
#: Radial room round each can inside the pocket, millimetres, per side: FORM4B tolerance on
#: the pocket's own edge plus the can's placement on its 0.9 mm-drilled leads, rounded up.
BANK_RELIEF_LATERAL_MM = 0.5
#: How far the pocket climbs into the lid's underside, millimetres -- DERIVED: whatever the
#: cans need above INNER_H_MM to keep LID_CLEARANCE_MM under the pocket's ceiling. 1.8 mm,
#: leaving 1.2 mm of lid; test_inner_height_is_set_by_the_tallest_remaining_part asserts that
#: is no thinner than LID_DISH_FLOOR_MM.
BANK_RELIEF_DEPTH_MM = (BOSS_H_MM + BOARD_THICKNESS_MM + BANK_CELL_H_MM + LID_CLEARANCE_MM
                        - INNER_H_MM)

# ---------------------------------------------------------------------------
# Lid panel penetrations
# ---------------------------------------------------------------------------
# Every one of these is a REACH problem, not a clearance problem: nothing collides with the
# lid, but with the cavity 21.5mm deep and the board's top face 7.6mm up, each part's
# working surface sits well below the lid's own underside. From PART_HEIGHTS_MM, as distance
# below the lid's UNDERSIDE at INNER_H_MM = 21.5:
#
#   J2  BNC barrel tip   0.20      RV1 trim screw      2.85      SW1 slide knob   6.50
#   SW2 button cap       9.60      D8-D10 (1206)      12.80
#
# Two devices handle that, and only two -- a boss does NOT help and was the first thing
# tried: extending material downward adds depth you have to reach THROUGH, it does not
# bring the surface closer.
#
#   DISH   a pocket in the lid's OUTER face, thinning it locally from WALL_MM to
#          LID_DISH_FLOOR_MM. Buys back (WALL_MM - LID_DISH_FLOOR_MM) of reach for free
#          and costs only local stiffness.
#   BORE   the opening itself, through whatever material the dish leaves -- round, or an
#          obround slot along the footprint's own X where the part moves along it (SW1).
#
# CENTRED ON THE FEATURE, NOT THE FOOTPRINT ORIGIN (NP-F Task 7). Every opening used to be
# cut at the footprint's origin, which for three of these parts is pad 1: 3.94 mm off the
# tactile switch's plunger (a Ø10 bore, so the plunger sat half under the lid), 1.49 mm off
# the trimmer's screw, 2.50 mm off the slide switch's knob. `feature_xy` is now each part's
# own feature in its footprint's frame, checked against that footprint file's F.Fab drawing by
# test_lid_openings_sit_over_the_part_feature_they_serve.

#: Material left under a dish, millimetres. 1.0mm of Rigid 4000 over a ~20mm span is thin
#: but not structural -- the lid's stiffness job is carrying the clamp pillar, which is
#: nowhere near any of these. Also the thinnest web this design accepts BETWEEN two openings
#: (test_lid_openings_clear_the_tall_parts_next_to_them).
LID_DISH_FLOOR_MM = 1.0

#: E-Switch EG1218 (SW1), drawing P040040 Rev C (10/30/07), read 2026-12-06 from E-Switch's
#: own configured-product spec sheet: actuator 2.00 x 2.00 mm, 2.00 mm above a 5.40 mm body;
#: note 7, "TRAVEL: 2.5mm". The actuator is centred on the body at mid-travel, and the body
#: on terminal 2 (gen_wl_xtilt_footprints.EG1218_PITCH = 2.50 from the origin at terminal 1).
EG1218_ACT_L_MM = 2.00
EG1218_TRAVEL_MM = 2.5
EG1218_BODY_CENTRE_X_MM = 2.50

#: SW1's slot width, millimetres. BOUNDED, not chosen: the three gauge LEDs' Ø3.0 light-pipe
#: bores sit 5.33 mm from the knob's line of travel (board y 64.37 vs 59.04), so the slot's
#: half-width can be at most 5.33 - 1.5 - LID_DISH_FLOOR_MM = 2.83. 5.6 keeps a 1.03 mm web.
#: No dish, for the same reason: a dish wide enough for a fingertip would thin the lid round
#: those light pipes. The knob is 6.5 mm below the lid's underside, so SW1 is now a tool- or
#: fingernail-operated switch, not a finger one (README.md, "NP-F power").
SW1_SLOT_W_MM = 5.6
#: SW1's slot length, millimetres -- DERIVED: the knob's own length plus its travel, plus one
#: slot width so a tool that fits the slot can get behind the knob at either end of travel.
SW1_SLOT_L_MM = EG1218_ACT_L_MM + EG1218_TRAVEL_MM + SW1_SLOT_W_MM


class LidOpening(NamedTuple):
    """One lid penetration. `feature_xy` is the served feature in the FOOTPRINT's own frame;
    the bore is `bore_l` along the footprint's local X by `bore_w` (equal for a round bore);
    `dish_d` is 0.0 for none."""

    footprint_id: str
    count: int
    feature_xy: tuple[float, float]
    bore_l: float
    bore_w: float
    dish_d: float
    purpose: str


#: Positions come from the committed board at build time, resolved by FOOTPRINT identity,
#: not by designator and not by value -- `board_placements()`'s own docstring carries the
#: argument (TASK 8B: `D6`-`D10` stopped naming these parts the moment Phase 2 renumbered the
#: `D` prefix upstream; NP-F power then made `J3` the `J2` it is now). Nothing here is a
#: coordinate.
LID_OPENINGS = (
    # J2 (the BNC, J3 until NP-F power): sized for a BNC coupling nut (~14.5mm OD) to pass,
    # NOT for fingers. See README.md: mating is MARGINAL and is a first-article check -- and
    # since NP-F power's regeneration, C28 and C32 (13 mm film) stand 6.7 / 7.1 mm from its
    # axis, inside that nut's radius (README.md, "NP-F power", concern).
    LidOpening("Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical", 1, (0.0, 0.0),
               16.0, 16.0, 24.0, "BNC -- coupling-nut clearance"),
    # The power switch, E-Switch EG1218 since NP-F power (plan Task 2 replaced the C&K
    # JS202011CQN, rated 6 VDC). A slot along the knob's travel -- see SW1_SLOT_*.
    LidOpening("wl-xtilt:SW_Slide_SPDT_E-Switch_EG1218", 1, (EG1218_BODY_CENTRE_X_MM, 0.0),
               SW1_SLOT_L_MM, SW1_SLOT_W_MM, 0.0, "power switch -- slot over the knob's travel"),
    # The plunger is the footprint's F.Fab circle, (3.25, 2.25) from pad 1.
    LidOpening("Button_Switch_THT:SW_PUSH_6mm", 1, (3.25, 2.25),
               10.0, 10.0, 14.0, "TEST button -- finger access"),
    # The gain trim Task 14's spin calibration turns; its screw is the footprint's F.Fab
    # circle, (0.955, 1.15) from pad 1. It sat inside the BNC's dish on the Phase 3 board; on
    # the regenerated one it is 34 mm away and cut through the full lid on its own.
    LidOpening("Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical", 1, (0.955, 1.15),
               4.0, 4.0, 0.0, "gain trim -- screwdriver access at bring-up"),
    # The battery gauge: THREE 1206 SMD LEDs since NP-F power (plan Task 2) -- the fourth, the
    # charge-status LED, left with the charger, and the USB-CONNECTED indicator's own opening
    # (LED_THT:LED_D5.0mm) left with the USB port. ONE entry with count=3, not three separate
    # ones, because nothing about the footprint distinguishes one gauge bar from another and
    # the lid does not need it to. They sit ~12.8mm below the lid; a bare hole that deep is a
    # bad indicator. Ø3.0 is a press fit for a standard 3mm light pipe -- UNSOURCED, like the
    # boss counterbores. The hole is defined; the pipe is not.
    LidOpening("LED_SMD:LED_1206_3216Metric", 3, (0.0, 0.0),
               3.0, 3.0, 0.0, "battery gauge (x3) -- light pipe"),
)

# ---------------------------------------------------------------------------
# The sensor-boss clamp pillar
# ---------------------------------------------------------------------------
#: U5's own body half-width, millimetres -- the PACKAGE, not the 4.2mm-half-width
#: courtyard BOSS_D_MM's own comment cites above. Confirmed directly against the library
#: footprint (hardware/lib/wl-xtilt.pretty/ADXL354_LCC14.kicad_mod): its F.Fab/F.SilkS
#: body rectangle is exactly (-3,-3) to (3,3) in the footprint's own local frame -- an
#: exact match to the datasheet package drawing's 6.00mm SQ Typ body dimension
#: (hardware/part-selection.md Sec.2.2), not the datasheet's own looser front-page
#: rounding ("6 x 5.6 x 2.2mm").
U5_BODY_HALFWIDTH_MM = 3.0

#: U5's own body height, millimetres -- the E-14-1 package drawing's own Max column
#: (hardware/part-selection.md Sec.2.2: Max 2.25, Typ 2.05, Min 1.85mm), the conservative
#: figure to clear, not the Typ or the datasheet's own looser front-page rounding
#: ("2.2mm"). PILLAR_NECK_H_MM (below) is sized directly against this -- see that
#: constant's own comment, including TASK 12C FIX ROUND 2's note on why this needed to
#: become a named constant rather than stay folded into a bare literal.
U5_BODY_MAX_HEIGHT_MM = 2.25

#: Radial clearance the sensor-boss clamp pillar (below) keeps from both U5's body edge
#: and the boss's own outer edge, millimetres -- an SLA/assembly tolerance allowance
#: (Form 4B dimensional accuracy plus SMT placement accuracy for U5 itself), not a sourced
#: spec figure.
PILLAR_CLEARANCE_MM = 0.25

#: Formlabs Form 4B's own worst-case per-feature dimensional-accuracy figure, millimetres
#: -- used throughout this module as the worst-case print-tolerance envelope on a single
#: printed dimension (Task 12b fix round 1's own controller ruling introduced this "+-0.1mm"
#: figure in prose; TASK 12C FIX ROUND 2 is the first time it is used in more than one
#: place, hence named here rather than restated). NOT independently sourced against a
#: Formlabs document anywhere in this repository -- same status as the looser +-0.1-0.3mm
#: estimate it replaced -- carried as a worst-case-envelope input for margin checks, not a
#: citation.
FORM4B_PRINT_TOLERANCE_MM = 0.1

#: Sensor-boss clamp pillar's neck diameter, millimetres -- whatever is left of the
#: ~2.75mm annulus between U5's body and the boss edge once PILLAR_CLEARANCE_MM is taken
#: off both sides. This is the ONLY part of the pillar sized against that annulus -- see
#: PILLAR_FAT_D_MM below. TASK 12C: 2.25mm now (was 1.5mm), tracking BOSS_D_MM's own
#: growth -- this formula did not change, only the BOSS_D_MM it depends on did; see that
#: constant's own comment for why.
PILLAR_NECK_D_MM = (BOSS_D_MM / 2 - U5_BODY_HALFWIDTH_MM) - 2 * PILLAR_CLEARANCE_MM

#: Radius from ACC_XY_MM at which the clamp pillar's own axis sits, millimetres -- the
#: midpoint of the clear annulus.
PILLAR_CENTRE_R_MM = U5_BODY_HALFWIDTH_MM + PILLAR_CLEARANCE_MM + PILLAR_NECK_D_MM / 2

#: Sensor-boss clamp pillar's neck height, millimetres -- must clear U5's own package
#: height along the neck's ENTIRE span, since the neck's diameter is only that tight
#: because U5's body occupies that space. U5_BODY_MAX_HEIGHT_MM (above, the E-14-1
#: package drawing's own conservative Max column, hardware/part-selection.md Sec.2.2)
#: plus PILLAR_CLEARANCE_MM's own standard process margin -- the SAME clearance standard
#: this design applies everywhere else, not a one-off number. Above this height there is
#: no more U5 package to clear, so the pillar is free to flare out to PILLAR_FAT_D_MM for
#: the remainder of its span -- see build_lid().
#:
#: TASK 12C FIX ROUND 2: this constant's own VALUE is unchanged (2.25+0.25=2.5mm, same as
#: every prior round), but it stopped being what the BUILT solid actually delivered the
#: moment PILLAR_INTERFERENCE_MM became nonzero (Task 12b fix round 1): build_lid() folded
#: the interference entirely into fat_len, which pushed the fat/neck STEP itself down by
#: the same amount -- silently eating PILLAR_INTERFERENCE_MM's own length out of this
#: constant's 0.25mm process margin. At the 0.15mm interference this project settled on,
#: that left only 2.5-0.15=2.35mm of real step height above the board, i.e. only
#: 2.35-2.25=0.10mm of real clearance to U5's own Max height: thinner than
#: PILLAR_CLEARANCE_MM's own standard, and thinner than FORM4B_PRINT_TOLERANCE_MM itself
#: -- so roughly half of real printed units would have landed with the fat stage touching
#: or bearing on U5's ceramic package. The fat stage is 8.0mm diameter over a 6.0mm-square
#: package, so it overhangs U5 on every side; if it lands there, clamp load transfers
#: through the accelerometer instead of the board, defeating this pillar's entire reason
#: to exist -- and nothing previously bounded this axially (the neck-vs-U5/boss test below
#: only ever bounded the RADIAL clearance). Not a present collision -- re-confirmed by a
#: real Boolean intersection against a box standing in for U5's real footprint and Max
#: height, both at nominal and at FORM4B_PRINT_TOLERANCE_MM's own worst case (see
#: tests/test_enclosure.py::test_fat_neck_step_clears_u5s_real_package_height) -- but a
#: margin defect, not a rounding nicety.
#:
#: FIXED in build_lid(): the interference is now absorbed by lengthening the NECK, not the
#: fat stage (`neck_len = PILLAR_NECK_H_MM + PILLAR_INTERFERENCE_MM`; `fat_len = pillar_len
#: - neck_len`, which cancels PILLAR_INTERFERENCE_MM out of fat_len exactly -- see
#: build_lid()'s own comment). The step's height above the board is therefore THIS
#: constant's own value, always, regardless of whatever PILLAR_INTERFERENCE_MM is chosen --
#: restoring the true nominal clearance to exactly PILLAR_CLEARANCE_MM (0.25mm = 2.5-2.25,
#: by construction, not a coincidence) and FORM4B_PRINT_TOLERANCE_MM's own worst case to
#: 0.15mm (2.5-0.1-2.25) -- both real margin, not razor-thin. The pillar's total reach
#: (pillar_len) is UNCHANGED by this fix -- only which segment the interference's own
#: length is charged to -- so the produced lid's overall Z-height and board-contact tip
#: position are both unchanged; only the internal fat/neck SPLIT moved, and only toward the
#: neck. See PILLAR_INTERFERENCE_MM's own comment, "TASK 12C FIX ROUND 2," for the
#: buckling-capacity cost this incurs (a longer neck is a longer weak segment -- quantified
#: there, not assumed negligible) and the re-derived margins.
PILLAR_NECK_H_MM = U5_BODY_MAX_HEIGHT_MM + PILLAR_CLEARANCE_MM

#: Sensor-boss clamp pillar's diameter above the neck, millimetres. NOT constrained by
#: U5's courtyard at all (see PILLAR_NECK_H_MM's own comment) -- sized instead against the
#: real placed neighbours in hardware/tilt/tilt.kicad_pcb: the nearest of them on the -Y
#: side the pillar is offset toward (sensor_clamp_centre()) is C15, a THT box-film filter
#: capacitor, 11.375mm clear of ACC_XY_MM (re-verified this round against the real,
#: committed board, not carried over from a prior round's figure -- it moved from 11.0mm
#: because PILLAR_CENTRE_R_MM itself grew along with BOSS_D_MM, below).
#:
#: TASK 12C grew this from 3.0mm to 6.0mm alongside the boss/neck growth above: widening
#: this segment raises its bending stiffness fast (I_fat ~ D^4) while only mildly raising
#: the axial stiffness that converts a given interference into seating force (k_fat ~
#: D^2) -- a real net win (at the OLD, tighter 1.5mm neck this same trade saturated near
#: breakeven -- see enclosure/README.md's "Task 12c" section for why the neck, not the fat
#: stage, was always the binding constraint there).
#:
#: TASK 12C FIX ROUND 1 grew it again, 6.0mm to 8.0mm. An arbitrating review, re-deriving
#: the buckling problem from scratch, confirmed fat=8.0mm -- not 6.0mm -- is what this
#: task's own motivating "~3.2x/~2.4x" margin figures actually describe (Task 12c's own
#: 6.0mm derivation gave 2.44x/1.83x and flagged the gap rather than force a match, which
#: was the right call: forcing it would have hidden the fat_len basis error
#: PILLAR_INTERFERENCE_MM's own comment describes). 8.0mm (4.0mm radius) leaves 7.375mm
#: clear of C15 and 7.442mm clear of C16 at this pillar's own south position -- down from
#: 8.375mm/8.442mm at 6.0mm, but nowhere near either courtyard, and free margin on a
#: first-run SLA part is worth taking. Re-verified the same way the radial position
#: itself was (hardware/gen/kicad_pcb.py's footprint_courtyard() + place_point() against
#: the real board), and bounded going forward by
#: tests/test_enclosure.py::test_fat_stage_clears_the_real_neighbours_c15_and_c16, which
#: the neck-vs-U5/boss test above does NOT cover (it only ever checked the neck) and which
#: needed no code change to cover the new diameter (it reads PILLAR_FAT_D_MM directly).
#:
#: NP-F POWER, plan Task 7 (2026-12-06): every C15/C16 figure above is the PHASE 3 board's.
#: The board NP-F Task 6 regenerated renumbered them (C15/C16 are now 0603s elsewhere) and
#: emptied the sensor corner: the nearest courtyard to the pillar's axis other than U5's and
#: H1's is now R50 at 10.000 mm, then D7 10.011 and U14 10.269 -- so the fat stage clears
#: everything by 6.0 mm. The test above was renamed and re-pointed to every placed
#: courtyard (test_fat_stage_clears_every_real_neighbour), because by designator it had
#: gone on passing while checking two parts nowhere near the pillar.
#:
#: fab-prep Task 8b (2026-12-07): the sensor's three 0.1 uF capacitors now sit beside its
#: right-hand pins (hardware/tilt/floorplan.md, "The sensor's capacitors"). The nearest
#: courtyard to this axis is the VSUPPLY capacitor's, at 4.65 mm (derived from the committed
#: board), so the fat stage clears it by 0.65 mm in XY, and it is an 0.8 mm part under a
#: step 2.5 mm up in any case. The test is now a height model, the one
#: hardware/gen/gen_tilt_pcb.py's sensor_band_conflicts() applies. This diameter is unchanged.
PILLAR_FAT_D_MM = 8.0

#: Nominal axial interference the pillar is printed long by, millimetres -- PROVISIONAL,
#: pending first-article measurement (Task 12b fix round 1, controller ruling). At zero
#: interference the pillar's neck meets the board's own top face as a hard, non-compliant
#: bearing surface with no stored preload; real print and board tolerances put the
#: as-built gap in a band straddling zero, so roughly half of realistic builds would land
#: on the clearance side -- silently reopening a smaller version of the exact defect this
#: task exists to close, while every test and document reports it shut. Printing the
#: pillar this much longer than nominal (absorbed entirely by lengthening the NECK stage in
#: build_lid() -- see PILLAR_NECK_H_MM's own comment, "TASK 12C FIX ROUND 2," for why the
#: neck rather than the fat stage, and what went wrong when an earlier version of this
#: comment said the opposite) moves the whole tolerance band onto the interference side.
#:
#: TASK 12C: raised from 0.05mm to 0.15mm -- now squarely inside the controller ruling's
#: own original band (0.1-0.2mm), which the OLD (1.5mm neck, 3.0mm fat) geometry could not
#: safely reach (round 1 had to retreat below it). The grown neck (above) changes the
#: arithmetic enough to reopen that band with real margin. This value itself did NOT move
#: again at fix round 1 below -- only PILLAR_FAT_D_MM did -- so the reasoning for 0.15mm
#: specifically (why not 0.10 or 0.20) is unchanged; only the capacity it is checked
#: against was corrected, then improved further.
#:
#: TASK 12C FIX ROUND 1 found the numbers below (not the geometry) had a basis error: every
#: fat-stage figure Task 12c published was computed at fat_len=19.9mm -- the BARE-NOMINAL
#: pillar length before this constant is added -- while build_lid() has always actually
#: built fat_len=20.05mm (pillar_len - PILLAR_NECK_H_MM, with PILLAR_INTERFERENCE_MM folded
#: into pillar_len first: 30.0-6.0-1.6+0.15-2.5=20.05). An arbitrating review derived the
#: buckling problem from scratch (the same two independent methods below) and caught the
#: mismatch: at the correct fat_len=20.05mm, the published numbers do not reproduce. The
#: produced SOLID was never wrong (it was always built at 20.05mm, confirmed by the Z-slice
#: table in README.md); only the hand-derived numbers describing it were. The same review
#: also confirmed PILLAR_FAT_D_MM=8.0mm -- not the 6.0mm Task 12c first chose -- is what
#: this task's own motivating "~3.2x/~2.4x" figures actually describe (see
#: PILLAR_FAT_D_MM's own comment). Both fixed below; this constant is untouched.
#:
#:   I_neck=1.2581mm^4 (unchanged), I_fat=201.0619mm^4 (at the new 8.0mm; was 63.6173mm^4 at
#:   6.0mm). Buckling capacity of the stepped column, fat_len=20.05mm (the CORRECT basis): a
#:   real finite-element eigenvalue solve (Euler-Bernoulli beam-column elements, consistent
#:   geometric stiffness matrix, solving K.phi = lambda.Kg.phi) gives P_cr = 1728.58N,
#:   cross-checked against an independently-derived EXACT closed-form solution (direct
#:   solution of EI w'''' + P w'' = 0 in each segment, matched at the step) to 5+ sig figs
#:   (1728.5839N FE vs 1728.5844N exact). Both methods, re-run at fat=6.0mm with ONLY the
#:   fat_len basis corrected (20.05mm, not 19.9mm), give P_cr=1034.70N -- not the
#:   previously-published 1044.18N, which both methods reproduce exactly when deliberately
#:   run at the wrong 19.9mm basis, confirming that basis, not a methodology error, was the
#:   whole discrepancy. A Rayleigh quotient was deliberately NOT used as the reported
#:   figure, same reasoning as Task 12c: Task 12b fix round 1's own Rayleigh estimate for
#:   the OLD geometry read 78.04N against a true (FE) capacity of ~75.2N, 3.7% optimistic --
#:   exactly the kind of gap this task exists to close.
#:
#:   Axial stiffnesses (E=4000MPa, fat_len=20.05mm throughout): neck k=6361.7N/mm
#:   (unchanged), fat k=10,028.0N/mm (at 8.0mm; correct-basis 6.0mm value is 5640.8N/mm --
#:   previously published as 5683.3N/mm, the 19.9mm-basis answer), series
#:   k_pillar=3892.4N/mm; boss (11.5mm OD, 4.2mm bore, 6.0mm tall, unchanged by this fix)
#:   k_boss=60,009.7N/mm; series k_total (pillar+boss, the SEATING-force question -- a
#:   fixed relative displacement across two stacked springs, not the parallel combination
#:   the DYNAMIC-stiffness question below uses) = 3655.3N/mm.
#:
#:   F = k_total x delta:  0.05mm->182.8N (9.46x)  0.10mm->365.5N (4.73x)
#:                         0.15mm->548.3N (3.15x)  0.20mm->731.1N (2.36x)
#:                         0.25mm->913.8N (1.89x, this value + Form 4B's own +-0.1mm print
#:                         tolerance, worst case -- up from 1.45x at 6.0mm/correct-basis)
#:
#:   0.15mm still keeps real margin (3.15x nominal) at BOTH ends of that +-0.1mm tolerance
#:   band: worst-case-high (0.25mm) now clears capacity at 1.89x, and worst-case-low
#:   (0.05mm) leaves 9.46x margin rather than drifting back to the zero-interference defect
#:   the way a 0.10mm nominal would (0.10-0.10=0.00mm exactly). That two-sided safety, not
#:   just hitting the ruling's midpoint, remains why 0.15mm and not 0.10 or 0.20.
#:
#: RECONCILED at fix round 1: this task's own brief quoted "~3.2x margin at 0.15mm, ~2.4x
#: at 0.20mm." Task 12c's first pass (fat=6.0mm) could not reproduce this and flagged the
#: gap rather than force a match -- the right call, since forcing it would have hidden the
#: fat_len basis error above. Task 12c's own discrepancy note speculated the brief's
#: figures assumed "boss growth alone" (fat left at 3.0mm) -- TESTED and found FALSE: at
#: fat=3.0mm with the NEW 2.25mm neck, P_cr~=76.8N (barely above the OLD geometry, because
#: the unwidened fat stage becomes the new bottleneck), giving 0.45x/0.34x margin at
#: 0.15mm/0.20mm -- a clear failure, not "~3.2x/~2.4x." fat=8.0mm is what actually
#: reproduces the brief's figures (3.15x/2.36x) -- one step past the 3.0-6.0mm range Task
#: 12c searched. CORRECTED at fix round 2: this comment previously said the agreement was
#: "within ~2.4%" -- arithmetic error, not a re-derivation. The real gap, computed both
#: ways (against the quoted ~3.2x/~2.4x, and against the full-precision derived
#: 3.1526x/2.3645x, not the numbers as rounded for display) is ~1.5%; using the rounded
#: display figures (3.15x, 2.36x) as the numerator instead widens it slightly to
#: ~1.6-1.7%. Every interpretation lands well inside "~1.5-1.7%", nowhere near "~2.4%" --
#: the agreement was, and is, better than previously claimed.
#:
#: TASK 12C FIX ROUND 2: the margins immediately above (3.15x/2.36x/1.89x at
#: 0.15/0.20/0.25mm) described this task's OWN interference-allocation bug -- fat_len
#: carrying PILLAR_INTERFERENCE_MM, which is what silently ate into PILLAR_NECK_H_MM's own
#: U5-clearance margin (see that constant's own comment for the defect and
#: enclosure/README.md's "Task 12c fix round 2" section for the Boolean-verified fix).
#: Moving the interference to the neck instead makes the neck a longer weak segment, which
#: costs real buckling capacity -- quantified, not assumed small:
#:
#:   New split at nominal interference (0.15mm): fat_len=19.9mm (CONSTANT now, independent
#:   of PILLAR_INTERFERENCE_MM -- was 20.05mm, varying with it), neck_len=2.65mm (was
#:   2.5mm, fixed). I_fat, I_neck unchanged (cross-sections did not move, only lengths).
#:   P_cr: exact closed-form 1561.1831N, FE 1561.1831N (agree to 7 sig figs) -- DOWN from
#:   1728.5844N, a 9.68% capacity loss, entirely from re-lengthening the weak segment by
#:   0.15mm at the strong segment's expense.
#:
#:   Axial stiffnesses at the new split: neck k=6001.6N/mm (was 6361.7N/mm, now divided by
#:   2.65mm not 2.5mm), fat k=10,103.6N/mm (was 10,028.0N/mm, now divided by the constant
#:   19.9mm not a delta-dependent 20.05mm), series k_pillar=3765.1N/mm (was 3892.4N/mm);
#:   k_boss=60,009.7N/mm unchanged (the boss itself was not touched); series
#:   k_total=3542.8N/mm (was 3655.3N/mm).
#:
#:   F = k_total x delta, P_cr held at the design-nominal (0.15mm) value, same convention
#:   as the table above:  0.05mm->177.1N (8.81x)  0.10mm->354.3N (4.41x)
#:                         0.15mm->531.4N (2.94x)  0.20mm->708.6N (2.20x)
#:                         0.25mm->885.7N (1.76x, worst case -- down from 1.89x, but still
#:                         comfortably above the ~1.5x floor this margin was checked
#:                         against before accepting the fix)
#:
#: The clearance restored is worth more than the margin spent: the alternative (leaving
#: the bug in place) has ~half of real printed units bearing directly on U5's ceramic
#: package under full clamp preload, an undetected load path onto a precision MEMS part;
#: the buckling margin after the fix (1.76x worst case) is still real, verified two
#: independent ways, and nowhere near the failing designs this whole chain has already
#: rejected (0.54x, 0.45x/0.34x). Not a silent trade -- both numbers are here because the
#: brief for this fix asked for both, explicitly, rather than one absorbed into the other.
#:
#: Justified against two figures, one sourced in this repository, one not. Rigid 4000's
#: own E~4000 MPa (this project's own consistently-used figure, per PILLAR_NECK_H_MM's own
#: comment and README.md) gives the elastic "give" over this distance -- the resin's own
#: compliance under forced compression -- that is the mechanism turning a rigid
#: interference into stored, working preload rather than a crack or a lid that will not
#: seat. Form 4B's +-0.1mm print-tolerance figure used above (this task's own brief) is
#: NOT independently sourced against a Formlabs document anywhere in this repository
#: either (same status as the older +-0.1-0.3mm figure it replaces) -- carried forward as
#: context for the worst-case check, not as a citation.
#:
#: Still PROVISIONAL pending first-article measurement, same as round 1: confirm
#: contact/preload is actually achieved AND inspect the neck for any visible bow or set --
#: not just one.
#:
#: NP-F POWER, plan Task 7 (2026-12-06): RE-DERIVED, NOT CARRIED. INNER_H_MM did not move
#: (21.5), so fat_len, neck_len and pillar_len did not: 11.40 / 2.65 / 14.05 mm. Task 12d's
#: own figures at 21.5 (README.md, "Task 12d": P_cr 1667.8781 N; 1.60x at 0.25 mm) were
#: computed with the 4.2 mm boss bore, and BUSHING_D_MM has been 3.30 since 2026-09-12 --
#: a stiffer boss, so MORE seating force for the same interference and slightly LESS margin
#: (BUSHING_D_MM's own comment had it the other way round). Recomputed both ways (stepped
#: fixed-free column, closed form and a 400-element Euler-Bernoulli eigensolve, agreeing to
#: 7 significant figures; E = 4000 MPa):
#:   P_cr 1667.8781 N (geometry unchanged);  k_neck 6001.6, k_fat 17637.0,
#:   k_boss 63543.9 (was 60009.7 at the 4.2 bore), k_total 4183.1 N/mm (was 4166.9)
#:   0.05 -> 209.2 N (7.97x)  0.10 -> 418.3 N (3.99x)  0.15 -> 627.5 N (2.66x)
#:   0.20 -> 836.6 N (1.99x)  0.25 -> 1045.8 N (1.59x, worst case; was 1.60x)
#:
#: LID FASTENING (2026-12-25): RAISED 0.15 -> 0.30, AND THE FORCES ABOVE ARE SUPERSEDED. Every
#: figure above holds the lid's plate rigid. It is not: a plate analysis of the real lid held by
#: its five screws gives about 400 N/mm at the pillar, a tenth of the 4183 N/mm used above, so the
#: lid is the spring that sets the force. That makes 0.15 mm too LITTLE, not too much. See
#: README.md, "The lid's screws", for the analysis, the tolerance band (0.10-0.50 mm) and the
#: forces. The band assumes the bare board's thickness is measured before the lid is printed.
PILLAR_INTERFERENCE_MM = 0.30

# --- The lid's screws (owner, 2026-12-25: "Screws, less force") -----------------------------------
#: M2 screws through tabs outside the wall, because the board fills the cavity. Part frame, (x, y).
#: Two flank the clamp pillar and carry about 95 % of its force. They keep clear of the BNC's dish,
#: the pack-lead saddle and the plate wing (tests/test_enclosure.py).
LID_SCREW_Y_MM = CAVITY_MM[1] / 2 + WALL_MM + 3.5
LID_SCREWS = ((-44.0, LID_SCREW_Y_MM), (-6.0, LID_SCREW_Y_MM), (44.0, LID_SCREW_Y_MM),
              (-44.0, -LID_SCREW_Y_MM), (44.0, -LID_SCREW_Y_MM))
LID_TAB_W_MM = 12.0
#: Reach of a tab beyond the wall's outer face, millimetres: 3.5 mm either side of the screw, so
#: the insert keeps 1.85 mm of wall (Tappex asks 1.35) and a boss over its 6.0 mm minimum.
LID_TAB_REACH_MM = 7.0
#: The lid is thicker at its tabs, where it bends hardest; the pad runs back over the wall.
LID_TAB_T_MM = 5.0
LID_SCREW_CLEARANCE_D_MM = 2.4
#: The insert (the chair bosses' Tappex 002M2) goes in from BELOW, up against this shoulder, so
#: the screw pulls it into resin and not out of its glue.
LID_LUG_SHOULDER_MM = 2.0
LID_LUG_H_MM = 7.5
#: Screw: M2 x 10. Lid tab 5.0 + shoulder 2.0 + insert 3.1 = 10.1.
LID_SCREW_L_MM = 10.0

#: "ON", engraved beside the power switch's slot at its terminal-1 end. E-Switch P040040 Rev C
#: draws the actuator over terminal 1 with terminals 1 and 2 (common) closed, and SW1 pin 1 is VBAT.
ON_MARK_H_MM = 3.2
ON_MARK_STROKE_MM = 0.6
ON_MARK_DEPTH_MM = 0.4

OUT = Path(__file__).parent / "out"

#: The committed board, read at build time so no position is ever retyped here.
BOARD_PATH = Path(__file__).parents[1] / "hardware/tilt/tilt.kicad_pcb"

# ---------------------------------------------------------------------------
# The NP-F battery plate (NP-F power, spec Sec.7; plan Task 7)
# ---------------------------------------------------------------------------
# A bought holder with its own spring contacts and slide rails, fastened to the enclosure
# and wired in (spec Sec.7: "Contacts are not printed"). npf_budget.PARTS["npf_plate"]:
# Adafruit product 2089 -- PROVISIONAL there (no current rating published; the F970 is not
# among the packs it names). Everything below is from its product page, read 2026-12-06
# (adafruit.com/product/2089): "Dimensions: 89mm x 96mm x 16mm", "Mounting hole distance:
# 66mm x 69mm", four 4mm holes, "Weight: 28g", a "215mm / 8.5" long" lead. NO dimensioned
# drawing is published -- only photos -- and the page does not say which outline dimension
# pairs with which hole spacing.
#
# WHICH FACE, AND WHY NOT THE LID TOP (spec Sec.7 named the lid top "the expected
# candidate"; the call is the builder's, within its constraints). The plate is 89 x 96 mm and
# the lid is 102 x 72. A plate on the lid covers the lid -- all of it: the BNC, SW1, SW2,
# RV1 and the gauge are every one under it, which Sec.7 forbids outright, and a pack pushed
# onto it would push on the lid that carries the clamp pillar's preload, which Sec.7 also
# forbids. The underside is the chair face. That leaves the four walls, none of which is
# anywhere near 89 mm tall, so the plate stands on a WING -- a flange of the base rising
# beside the box. Which wall:
#
#   +X   nearest opening is RV1's screw, 9.8 mm in from the outer face -- a bring-up-only
#        trim turned with a screwdriver from straight above, which a wall beside it does
#        not obstruct. Nothing else within 40 mm.                                 CHOSEN
#   -X   SW1's knob is 9.3 mm from the inner wall and slides ALONG X, toward that wall;
#        the gauge LEDs are 5.3 mm in.
#   +Y   (board y = 0 edge): the BNC's axis is 11.5 mm from the outer face, and the BNC is
#        mated every session; a plug with its cable needs room all round.
#   -Y   (board y = 66 edge, J1's): the gauge LEDs are 1.6 mm from the inner wall, and a
#        96 mm plate behind them blocks the line of sight to the indicators.
#
# On a wing of the BASE, a pack pushed or pulled loads the base -- the chair bolts' side --
# and never the lid: the seated lid does not touch the wing anywhere
# (test_pack_insertion_loads_the_base_not_the_lid). The mass of an F970 hanging off one side
# of a box bolted to a primate chair (up to PACK_MASS_MAX_G + PLATE_MASS_G = 348 g, against
# a resin shell) is the OWNER's open item, spec Sec.2 non-goals and Sec.9: this generator
# does not design the chair coupling.
PLATE_FACE = "+X"

#: Adafruit 2089 outline, millimetres, as published (which is which is not stated).
PLATE_W_MM = 89.0
PLATE_L_MM = 96.0
PLATE_T_MM = 16.0
#: The plate's in-plane keep-clear square, millimetres: the LARGER published dimension on
#: both axes, because the page does not say which way the 89 runs. CONSERVATIVE on that,
#: and it ASSUMES the hole pattern is centred on the outline -- the photos suggest it, no
#: dimension says it. First-article: check it against the real plate.
PLATE_ENVELOPE_MM = max(PLATE_W_MM, PLATE_L_MM)
#: Hole pattern and hole size, millimetres, as published.
PLATE_HOLE_PITCH_MM = (66.0, 69.0)
PLATE_HOLE_D_MM = 4.0
#: The plate's own lead, millimetres, and its mass, grams, as published.
PLATE_LEAD_L_MM = 215.0
PLATE_MASS_G = 28.0

#: The largest NP-F pack the box must take, the NP-F970, as an envelope `(L, W, H)` in
#: millimetres, H being its height OFF the plate (the dimension the F550/F750/F970 sizes
#: grow in). The MAXIMUM per axis across the sources read on 2026-12-06, not one vendor's
#: nominal, because the lab will stock "any and all" (spec Sec.1):
#:   Ansmann NP-F970 (thomann.co.uk product page)   70.8 x 38.4 x 60   mm, 290 g
#:   Nitecore NP-F970 (nitecore.com/product/np-f970) 70.7 x 39.3 x 59.7 mm, 320 g
#: Sony's own NP-F970 pages (sony.ca, sony.co.in) refused the fetch (HTTP 403); a search
#: summary quoted them as W 38.2 x H 59.5 x D 55.6 mm, 225 g -- inside this envelope, and
#: NOT used as a source since the page itself was not read.
PACK_ENVELOPE_MAX_MM = (70.8, 39.3, 60.0)
PACK_MASS_MAX_G = 320.0

#: Gap between the wing and the seated lid's edge above the base, millimetres: twice Form
#: 4B's own +-0.1 mm, so print tolerance cannot make the lid rub the wing.
LID_SIDE_GAP_MM = 2 * FORM4B_PRINT_TOLERANCE_MM

# THE PLATE'S FASTENERS ARE CAPTIVE INSIDE THE WING (fix round 1, 2026-12-06). The first
# version put a washer and nut on the wing's INNER face, 0.5 mm above the lid: reachable with
# the lid on, but the nut and the screw's tail stood over the lid's +X rim, so the lid could
# not be lifted while the plate was bolted on -- every lid removal would have meant
# unbolting the plate's two lower screws. Now nothing is on the inner face at all. Each M3
# nut sits in a slot inside the wing's thickness, slid in from the wing's own +-Y edge (flats
# up and down, so it cannot turn), and the screw comes from the plate side and ends in a
# BLIND bore. Through the wing, outside to inside:
#
#   outer web (clamped between the plate and the nut)   PLATE_OUTER_WEB_MM      2.0
#   nut slot                                            PLATE_NUT_SLOT_DEPTH_MM 2.6
#   room for the screw's tail                           PLATE_SCREW_TAIL_MM     2.0
#   resin floor, never drilled through                  PLATE_INNER_FLOOR_MM    1.0
#   relief standing off the lid                         LID_SIDE_GAP_MM         0.2
#                                                       PLATE_WING_T_MM         7.8
#
# Heat-set inserts are NOT an option: this resin is a thermoset (module docstring, and
# README.md "Fasteners: no heat-set inserts").
#: ISO 4032 M3 hex nut: width across flats 5.5, height m 2.4 mm -- standard values, not read
#: from a document in this task. Across corners is the sharp-hex figure, AF / cos 30.
NUT_M3_AF_MM = 5.5
NUT_M3_M_MM = 2.4
NUT_M3_E_MM = NUT_M3_AF_MM / math.cos(math.radians(30.0))
#: M3 screw nominal diameter, and its clearance bore (ISO 273 medium series, 3.4 mm --
#: standard values, not read from a document in this task). Adafruit ships "four mounting
#: screws" without naming them; use screws chosen by PLATE_SCREW_GRIP_* below, not those.
PLATE_SCREW_D_MM = 3.0
PLATE_SCREW_CLEARANCE_D_MM = 3.4
#: Slot clearance per side, millimetres: twice Form 4B's +-0.1, so a nut at tolerance slides.
PLATE_NUT_SLOT_CLEARANCE_MM = 2 * FORM4B_PRINT_TOLERANCE_MM
PLATE_NUT_SLOT_W_MM = NUT_M3_AF_MM + 2 * PLATE_NUT_SLOT_CLEARANCE_MM
PLATE_NUT_SLOT_DEPTH_MM = NUT_M3_M_MM + PLATE_NUT_SLOT_CLEARANCE_MM
#: The web the screw clamps against the nut, millimetres: twice the 1.0 mm thinnest web this
#: design accepts (LID_DISH_FLOOR_MM), because this one carries the screw's clamp load.
PLATE_OUTER_WEB_MM = 2.0
#: Room past the nut for the screw's tail, millimetres. M3 cap and button screws above 6 mm
#: come in 2 mm length steps (ISO 4762 / ISO 7380 length series -- standard values, not read
#: in this task), so the length window below must be at least 2 mm wide; this makes it 2.2.
PLATE_SCREW_TAIL_MM = 2.0
#: Resin left between the longest screw's tip and the wing's (relieved) inner face, mm.
PLATE_INNER_FLOOR_MM = 1.0
#: The wing's thickness, millimetres -- DERIVED, the stack above (was 4.0 before fix round 1).
#:
#: A static check, not a vibration claim: the worst pack plus plate (348 g) with its centre of
#: mass 49.9 mm off the wing's mid-plane (3.9 + 16 + 30), on a 96 mm-wide root, bends the root
#: at 0.18 MPa per g of vertical acceleration (6M / (b t^2)); acceleration normal to the wing,
#: acting at the plate's centre 39.5 mm above the base's top, gives 0.14 MPa per g. Stiffness
#: against the chair's own motion is the owner's open item (spec Sec.2), not settled by this.
PLATE_WING_T_MM = (PLATE_OUTER_WEB_MM + PLATE_NUT_SLOT_DEPTH_MM + PLATE_SCREW_TAIL_MM
                   + PLATE_INNER_FLOOR_MM + LID_SIDE_GAP_MM)
#: THE SCREW-LENGTH RULE. Length under the head = the plate's own thickness at its mounting
#: hole (NOT published -- measure it) + a grip between these two, millimetres: at least
#: through the whole nut, at most to the end of the tail bore. Anything longer bottoms in the
#: blind bore (it cannot reach the lid); anything shorter does not engage the full nut.
PLATE_SCREW_GRIP_MIN_MM = PLATE_OUTER_WEB_MM + NUT_M3_M_MM
PLATE_SCREW_GRIP_MAX_MM = PLATE_OUTER_WEB_MM + PLATE_NUT_SLOT_DEPTH_MM + PLATE_SCREW_TAIL_MM
#: Room between the nut slot and the lid's top plane, millimetres.
PLATE_NUT_CLEARANCE_MM = 0.5

_BASE_TOP_Z_MM = WALL_MM + INNER_H_MM
_LID_TOP_Z_MM = _BASE_TOP_Z_MM + WALL_MM
#: The lowest hole row, millimetres above the chair face. With the nuts captive in the wing
#: the lid no longer bounds it; it is kept just above the lid's top plane (the slot's half
#: height + PLATE_NUT_CLEARANCE_MM) so the pack's keep-clear volume stays as high off the
#: chair face as before (~16 mm, the only clearance to the chair the repository can state)
#: without growing the base's height.
PLATE_HOLE_Z0_MM = _LID_TOP_Z_MM + PLATE_NUT_SLOT_W_MM / 2 + PLATE_NUT_CLEARANCE_MM
#: Which pitch runs which way. The plate fits its rectangular pattern in four rotations, two
#: of which put the 66 vertical, so whichever way the real plate's 66 runs, it mounts --
#: possibly turned 90 degrees, which turns its slide direction, not its fit. The 66 is put
#: vertical because it puts the pack 1.5 mm lower.
#: RETENTION (final-review fix I3, 2026-12-06; documentation only, no geometry changes): the
#: rotation that is chosen at assembly is NOT free. The wing is vertical, so the plate must be
#: turned so the pack slides in DOWNWARD -- inserted from above, travelling toward the chair
#: face -- and gravity holds it seated (this assumes the box is mounted chair face down, z up,
#: as the wing's static check above does). Upward is never acceptable: the pack falls out.
#: Horizontal only with a latch that holds the pack; whether Adafruit 2089 has a latch is
#: UNVERIFIED (its page shows photos only). A first-article check (original spec §8.2a).
PLATE_PITCH_Y_MM, PLATE_PITCH_Z_MM = max(PLATE_HOLE_PITCH_MM), min(PLATE_HOLE_PITCH_MM)
PLATE_CENTRE_Z_MM = PLATE_HOLE_Z0_MM + PLATE_PITCH_Z_MM / 2
#: `(y, z)` of the four holes, millimetres, in the BASE's frame (y across the +X face, z up
#: from the chair face) -- on a side face, not "lid coordinates" as the plan's interface
#: assumed for a lid-top mount.
PLATE_HOLES = [
    (sy * PLATE_PITCH_Y_MM / 2, PLATE_HOLE_Z0_MM + k * PLATE_PITCH_Z_MM)
    for k in (0, 1) for sy in (-1, 1)
]

# ---------------------------------------------------------------------------
# The pack lead's entry (spec Sec.7: "the plate's lead is the box's only external conductor
# besides the BNC; it passes through the shell with strain relief")
# ---------------------------------------------------------------------------
# WHERE is not a choice. J1 (JST S2B-PH-K-S, side entry) faces the board's y = 66 edge, and
# JST's own assembly layout puts the mated PHR-2's rear 9.6 mm from the header's pad row --
# 2.35 mm PAST the board edge, inside the wall. So the lead enters through the wall directly
# in front of J1: the PHR-2 housing passes through an aperture into the header, and outside
# the wall the lead lies on a saddle and is held by a cable tie through a tunnel under it, so
# a tug on the lead loads the saddle and not J1's solder joints.
PACK_CONN_FOOTPRINT = "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal"
#: JST PH catalogue (ePH.pdf, read 2026-12-06): S2B-PH-K-S B = 5.9 (p.3 header table);
#: side-entry assembly layout (p.1) mated length "(9.6)" from the pad row, height "(4.8)";
#: PHR-2 housing B = 5.8, 4.5 thick, 6.85 long (p.3). Pads at local x = 0 and 2.0, so the
#: header -- and the housing -- are centred at local x = 1.0, mating along local +Y.
JST_PH_HEADER_W_MM = 5.9
JST_PH_MATED_L_MM = 9.6
JST_PH_MATED_H_MM = 4.8
JST_PH_AXIS_LOCAL_X_MM = 1.0
PHR2_W_MM = 5.8
PHR2_H_MM = 4.5
PHR2_L_MM = 6.85
#: Clearance round the housing in the aperture, millimetres per side: three times Form 4B's
#: own +-0.1 mm, so a housing at tolerance still slides in square.
PACK_APERTURE_CLEARANCE_MM = 3 * FORM4B_PRINT_TOLERANCE_MM
PACK_APERTURE_W_MM = JST_PH_HEADER_W_MM + 2 * PACK_APERTURE_CLEARANCE_MM
PACK_APERTURE_H_MM = JST_PH_MATED_H_MM + PACK_APERTURE_CLEARANCE_MM
#: The entry's governing width, millimetres: the lead enters through the aperture the PHR-2
#: housing passes and lies in a channel of the same width on the saddle. Adafruit publishes
#: no jacket diameter for the 2089's lead; its conductors, crimped into J1's housing, are
#: within the SPH-002T-P0.5S's 0.8-1.5 mm insulation range (JST ePH p.2) by construction.
#: First-article: confirm the jacket lies in 6.5 mm.
CABLE_ENTRY_D_MM = PACK_APERTURE_W_MM
#: The cable tie: HellermannTyton T18R (article 111-00643), technical data sheet read
#: 2026-12-06: width 2.5 mm, thickness 1.1 mm, bundle 1.0-22.0 mm, 80 N min tensile.
TIE_W_MM = 2.5
TIE_T_MM = 1.1
#: Tunnel clearance per side, and the resin skin round it, millimetres.
TIE_CLEARANCE_MM = 2 * FORM4B_PRINT_TOLERANCE_MM
PACK_SADDLE_SKIN_MM = 1.5
#: Saddle cheeks either side of the channel, millimetres.
PACK_SADDLE_CHEEK_MM = 2.0
#: How far the saddle stands out from the wall, millimetres -- DERIVED: the tie tunnel plus
#: a skin each side of it.
PACK_SADDLE_L_MM = TIE_W_MM + 2 * TIE_CLEARANCE_MM + 2 * PACK_SADDLE_SKIN_MM


def boss_centres() -> list[tuple[float, float]]:
    """Boss positions, straight from the board's bolt positions. Never a local copy.

    This is the entire coupling: wl_xtilt/geometry.py fixes BOLT_XY_MM[0] ==
    ACC_XY_MM once, tests/test_geometry.py checks it there, and every consumer
    -- this one included -- inherits the invariant by importing rather than
    retyping it. `tests/test_enclosure.py::test_boss_centres_track_the_board_
    bolts` asserts this function returns exactly `list(BOLT_XY_MM)`, not
    something merely equal-by-value today.
    """
    return list(BOLT_XY_MM)


def sensor_clamp_centre() -> tuple[float, float]:
    """Board (x, y) of the sensor-boss clamp pillar's own axis (build_lid()).

    Offset PILLAR_CENTRE_R_MM from ACC_XY_MM -- imported, never restated, the same
    discipline boss_centres() holds for BOLT_XY_MM -- toward -Y ("south" of the sensor).
    That direction is load-bearing, not arbitrary: every real neighbour floorplan.md
    places in the sensor corner was read back from hardware/tilt/tilt.kicad_pcb's own
    placed footprints (hardware/gen/kicad_pcb.py's footprint_courtyard() + place_point()),
    not reasoned from U5's own symmetric footprint alone. +Y lands 2.625mm from C15 (the
    worst of the four), +X lands 7.00mm from C16, and -X lands 7.00mm from C15 (tall THT
    box-film filter capacitors, no sourced standing height anywhere in this repository);
    -Y is the only axis-aligned direction with double-digit clearance (11.375mm, to C15).

    TASK 12C: these four figures were re-measured from the real board after
    PILLAR_CENTRE_R_MM grew from 4.0mm to 4.375mm (tracking BOSS_D_MM's own growth) --
    +Y tightened (3.00mm -> 2.625mm, reinforcing it as the worst direction, not just
    unchanged), -Y improved (11.00mm -> 11.375mm), +X/-X are unchanged (C16/C15 sit
    squarely in line with either candidate centre along the axis that does not move).
    The DIRECTION choice itself (south) was not revisited -- it was already correct and
    remains so, by a wider margin than before. See enclosure/README.md for the full
    neighbour survey, including the fat stage's own (larger) clearance to the same
    neighbours, which this function's own radius does not by itself bound -- see
    PILLAR_FAT_D_MM.

    NP-F POWER (plan Task 7): the C15/C16 figures above describe the Phase 3 board. On the
    regenerated board nothing but U5 and H1 lies within 10 mm of this axis (PILLAR_FAT_D_MM's
    comment), so the south offset is no longer forced by a neighbour -- it is kept because
    moving it would move the whole verified pillar chain for no gain. fab-prep Task 8b
    (2026-12-07) put the sensor's capacitors on its +X side, 4.65 mm from this axis at the
    nearest (PILLAR_FAT_D_MM's comment): south still leaves them clear of both stages.
    """
    x, y = ACC_XY_MM
    return (x, y - PILLAR_CENTRE_R_MM)


def board_xy(ref: str) -> tuple[float, float]:
    """Any placed footprint's `(x, y)` in board millimetres, from the committed `.kicad_pcb`.

    Every panel feature in this generator USED TO BE positioned through this function, never
    from a coordinate typed here. That was not caution for its own sake -- this project has
    been bitten twice. `J3`'s coordinate sat in `enclosure/README.md` at its pre-swap position
    long enough to be quoted as an input to the panel work, and the 2026-08-15 re-pack that
    pulled `J2` to the board edge moved SEVEN of the parts this lid cuts openings for: `SW1`
    (5.25, 54.61) -> (37.53, 44.25), `SW2` -> (13.10, 44.80), and all four of `D6`-`D9`. A lid
    drawn from the old numbers would have cut its switch opening 32mm away from the switch.

    TASK 8B: no production code calls this anymore -- every panel feature is now positioned
    through `board_xy_all()`, keyed by footprint identity rather than a designator (see that
    function's own docstring for why a THIRD incident, worse than the two above, made a
    reference designator untenable as this generator's resolution key). Kept, and not
    deleted, as a by-REFERENCE probe for tests and one-off diagnostics -- callers for whom
    "which designator" is the actual question being asked, not something to route around.
    """
    text = BOARD_PATH.read_text()
    i = text.find(f'"{ref}"')
    assert i != -1, f"no {ref} in {BOARD_PATH} -- cannot place a panel feature for it"
    block = text[text.rfind("(footprint", 0, i):]
    m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", block)
    assert m, f"{ref} in {BOARD_PATH} has no (at ...) -- PARSER failure, not an unplaced part"
    return float(m.group(1)), float(m.group(2))


def board_to_part(x: float, y: float) -> tuple[float, float]:
    """A board point `(x, y)` (KiCad millimetres, as written in the .kicad_pcb) in the
    enclosure's own frame: origin at the board's centre, z up from the chair face.

    ONE function, used by every feature this generator places from the board -- the bosses,
    the clamp pillar, the lid's openings and relief, the pack-lead entry -- so the frame
    convention lives in one place and one test pins it.

    KiCad's board frame is y-DOWN (hardware/gen/kicad_pcb.place_point()), and this frame is
    z-up and right-handed, so board y is NEGATED: a part near the board's y = 66 edge is at
    -Y here, exactly as in KiCad's own 3-D export, which puts board (x, y) at (x, -y).
    Until 2026-12-06 this was (x - w/2, y - h/2), and the whole enclosure was the board's
    mirror image in Y -- bosses that missed the holes -- from Task 12 on.
    tests/test_enclosure.py::test_bosses_land_on_the_holes_in_kicads_own_3d_board checks
    it against kicad-cli's own export of the committed board.
    """
    w, h = BOARD_OUTLINE_MM
    return (x - w / 2, h / 2 - y)


def _place_point(fx: float, fy: float, rot: float, lx: float, ly: float) -> tuple[float, float]:
    """Board position of the footprint-local point (lx, ly) for a footprint placed at
    `(at fx fy rot)` -- the transform hardware/gen/kicad_pcb.place_point() documents and
    verified against kicad-cli, restated here only because this module runs as a script
    without hardware/gen on its path. tests/test_enclosure.py::
    test_board_to_part_handles_footprint_rotation_like_kicad holds the two equal."""
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return (fx + lx * c + ly * s, fy - lx * s + ly * c)


def board_placements(footprint_id: str, expect: int) -> list[tuple[float, float, float]]:
    """Every placed instance of one footprint, as `(x, y, rotation)` in board millimetres
    and degrees, sorted.

    THE THIRD INCIDENT `board_xy()`'s own docstring did not yet know about when it called
    itself "bitten twice": `LID_OPENINGS` named `D6`-`D10`, and Phase 2 inserted parts
    upstream of the indicator LEDs and renumbered the whole `D` prefix. `board_xy()` only
    ever asserted that a reference *exists* -- `D6` always does -- not that it still names
    the same part, so nothing caught it. See `hardware/tilt/floorplan.md`'s "same warning
    one level worse" note. NP-F power did it again one prefix over: the BNC was `J3` and is
    now `J2`, because the USB-C receptacle that was `J2` is gone.

    THE KEY IS THE FOOTPRINT, DELIBERATELY NOT THE VALUE: the value string is not stable
    across a regeneration (`APTL3216SGC` became `APT3216SGC` at Phase 2), and a lid bore's
    size is a function of the PACKAGE, not the part number. Re-sourcing to a different green
    1206 LED changes the value and must not change the hole; moving 1206 to 0805 changes
    the footprint and must.

    Instance counts on the board NP-F power Task 6 regenerated (and in the current netlist,
    test_lid_openings_resolve_correctly_against_the_current_netlist):
    `Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical` 1,
    `wl-xtilt:SW_Slide_SPDT_E-Switch_EG1218` 1, `Button_Switch_THT:SW_PUSH_6mm` 1,
    `Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical` 1, `LED_SMD:LED_1206_3216Metric` 3,
    `Capacitor_THT:CP_Radial_D8.0mm_P3.50mm` 4, `Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_
    Horizontal` 1.

    PARSING: a plain `str.find` for the block-opening marker and a regex for its first
    `(at ...)` -- correct because a footprint's own placement `(at ...)` always precedes its
    pads' (confirmed against this board).

    `expect` is asserted, not trusted: a renumbering, or a fourth gauge LED, must fail loudly
    with the diagnosis -- which designators were actually found -- rather than silently cut
    n-1 holes.
    """
    text = BOARD_PATH.read_text()
    marker = f'(footprint "{footprint_id}"'
    found: list[tuple[float, float, float, str]] = []
    i = 0
    while True:
        i = text.find(marker, i)
        if i == -1:
            break
        j = text.find("(footprint", i + 1)
        block = text[i:j if j != -1 else len(text)]
        m_at = re.search(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", block)
        assert m_at, (
            f"{footprint_id} instance in {BOARD_PATH} has no (at ...) -- PARSER failure, "
            f"not an unplaced part"
        )
        m_ref = re.search(r'\(property "Reference" "([^"]*)"', block)
        found.append((float(m_at.group(1)), float(m_at.group(2)), float(m_at.group(3) or 0.0),
                      m_ref.group(1) if m_ref else "?"))
        i = j if j != -1 else len(text)
    assert len(found) == expect, (
        f"{footprint_id}: expected {expect} placed instance(s) in {BOARD_PATH}, found "
        f"{len(found)} ({', '.join(f[3] for f in found) or 'none'})"
    )
    return sorted((x, y, r) for x, y, r, _ref in found)


def board_xy_all(footprint_id: str, expect: int) -> list[tuple[float, float]]:
    """`board_placements()` without the rotation: every placed instance's `(x, y)`."""
    return [(x, y) for x, y, _r in board_placements(footprint_id, expect)]


def through_hole_pads() -> list[tuple[float, float, float]]:
    """Every plated through-hole pad on the committed board, as `(x, y, radius)` in board
    millimetres (radius: half the pad's longer side). Leads and solder fillets stand BELOW the
    board there. Same plain parsing as board_placements(); a footprint's first `(at ...)` is
    its own placement, and a pad's `(at ...)` is footprint-local."""
    pads = []
    for block in BOARD_PATH.read_text().split('(footprint "')[1:]:
        fx, fy, rot = (float(v or 0.0) for v in re.search(
            r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", block).groups())
        for lx, ly, sx, sy in re.findall(
                r'\(pad "[^"]*" thru_hole \w+\s*\(at ([-\d.]+) ([-\d.]+)[^)]*\)\s*'
                r"\(size ([\d.]+) ([\d.]+)\)", block):
            pads.append((*_place_point(fx, fy, rot, float(lx), float(ly)),
                         max(float(sx), float(sy)) / 2))
    return pads


def boss_reliefs() -> list[tuple[float, float, float]]:
    """`(x, y, radius)`, board millimetres, of each cut the bosses need: one round every
    through-hole pad whose solder joint, plus BOSS_RELIEF_CLEARANCE_MM, reaches a boss. Found
    from the board, not listed: on the 2026-12-08 layout they are SW2's two pads and one lead
    of an averaging film capacitor, and a lead on a boss holds the board off it."""
    return [(x, y, r + BOSS_RELIEF_CLEARANCE_MM) for x, y, r in through_hole_pads()
            if any(math.dist((x, y), c) < r + BOSS_RELIEF_CLEARANCE_MM + BOSS_D_MM / 2
                   for c in boss_centres())]


def lid_opening_features() -> list[tuple[LidOpening, tuple[float, float, float]]]:
    """Every lid opening's served feature as `(opening, (x, y, angle))`: board millimetres,
    and the BOARD-frame angle in degrees of the footprint's local +X (a slot's long axis).
    KiCad's +Y is down and a positive rotation turns a part counter-clockwise on screen, so
    local +X points along (cos r, -sin r) -- an angle of -r."""
    out = []
    for opening in LID_OPENINGS:
        for fx, fy, rot in board_placements(opening.footprint_id, opening.count):
            bx, by = _place_point(fx, fy, rot, *opening.feature_xy)
            out.append((opening, (bx, by, -rot)))
    return out


def pack_entry_board_xy() -> tuple[float, float]:
    """Where J1's mating axis meets the board edge, in board millimetres.

    Asserted, not assumed: J1 unrotated (its mating direction local +Y = board +Y), and its
    mated housing reaching past the board's y = h edge -- which is what puts the entry in that
    wall. If a regeneration moves or turns J1, this stops the build rather than cutting a hole
    in a wall the lead no longer needs to cross.
    """
    w, h = BOARD_OUTLINE_MM
    [(jx, jy, rot)] = board_placements(PACK_CONN_FOOTPRINT, 1)
    assert rot == 0.0, f"J1 is rotated {rot} deg -- the pack-lead entry assumes it faces +Y"
    assert jy + JST_PH_MATED_L_MM > h, (
        f"J1's mated housing ends at y={jy + JST_PH_MATED_L_MM:.2f}, inside the board edge at "
        f"{h} -- the lead no longer has to cross the wall there"
    )
    return (jx + JST_PH_AXIS_LOCAL_X_MM, h)


def pack_saddle_frame() -> dict[str, float]:
    """The pack-lead saddle's key extents in the BASE frame: its X span and the cable-tie
    tunnel's Y and Z spans (tunnel_y0 nearer the wall). Shared by build_base() and the test
    that probes the produced solid."""
    h = BOARD_OUTLINE_MM[1] + BOARD_SIDE_GAP_MM    # the wall's inner face, board millimetres
    ex, ey = pack_entry_board_xy()
    floor_z = WALL_MM + BOSS_H_MM + BOARD_THICKNESS_MM
    half = PACK_APERTURE_W_MM / 2 + PACK_SADDLE_CHEEK_MM
    x0, _ = board_to_part(ex - half, ey)
    x1, _ = board_to_part(ex + half, ey)
    _, ty0 = board_to_part(ex, h + WALL_MM + PACK_SADDLE_SKIN_MM)
    _, ty1 = board_to_part(ex, h + WALL_MM + PACK_SADDLE_SKIN_MM + TIE_W_MM
                           + 2 * TIE_CLEARANCE_MM)
    tz1 = floor_z - PACK_SADDLE_SKIN_MM
    tz0 = tz1 - (TIE_T_MM + 2 * TIE_CLEARANCE_MM)
    return {"x0": min(x0, x1), "x1": max(x0, x1), "tunnel_y0": ty0, "tunnel_y1": ty1,
            "tunnel_z0": tz0, "tunnel_z1": tz1, "bottom_z": tz0 - PACK_SADDLE_SKIN_MM}


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float):
    """An axis-aligned box from explicit extents (in any order), as a solid."""
    xa, xb = sorted((x0, x1))
    ya, yb = sorted((y0, y1))
    za, zb = sorted((z0, z1))
    return Pos((xa + xb) / 2, (ya + yb) / 2, (za + zb) / 2) * Box(xb - xa, yb - ya, zb - za)


def _obround(p0: tuple[float, float], p1: tuple[float, float], radius: float, z0: float,
             height: float):
    """A slot of `radius` round the segment p0-p1 (a cylinder if they coincide), from z0 up."""
    a = Align.CENTER, Align.CENTER, Align.MIN
    solid = Pos(p0[0], p0[1], z0) * Cylinder(radius, height, align=a)
    length = math.dist(p0, p1)
    if length > 1e-9:
        solid = solid + Pos(p1[0], p1[1], z0) * Cylinder(radius, height, align=a)
        ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, z0)
        solid = solid + Pos(*mid) * Rot(0, 0, ang) * Box(length, 2 * radius, height, align=a)
    return solid


def _hex_nut(x0: float, y: float, z: float, af: float, m: float):
    """An M3-style hex prism, axis along X from x0 inward (-X) by m, flats facing +-Z."""
    e = 2 * af
    one = Pos(x0 - m / 2, y, z) * Box(m, e, af)
    return (one & (Pos(x0 - m / 2, y, z) * Rot(60, 0, 0) * Box(m, e, af))
            & (Pos(x0 - m / 2, y, z) * Rot(120, 0, 0) * Box(m, e, af)))


def build_npf_plate_mount():
    """The wing the NP-F plate bolts to, in the BASE's frame: a PLATE_WING_T_MM flange on
    the +X wall, PLATE_ENVELOPE_MM wide and as tall as the plate, fused to the wall up to the
    base's top and standing LID_SIDE_GAP_MM off the lid's edge above it. At each of the four
    PLATE_HOLES: a clearance bore from the outer face, BLIND, ending PLATE_INNER_FLOOR_MM
    short of the relieved inner face; and a nut slot inside the wing's thickness, from the
    hole out to the wing's own +-Y edge, so the nut slides in from the side. See PLATE_FACE
    for why this face, and LID_SIDE_GAP_MM's block for why the nuts are captive."""
    w, h = CAVITY_MM
    ow = w + 2 * WALL_MM
    xa, xb = ow / 2, ow / 2 + PLATE_WING_T_MM
    half = PLATE_ENVELOPE_MM / 2
    top = PLATE_CENTRE_Z_MM + half
    wing = _box(xa, xb, -half, half, 0.0, top)
    wing = wing - _box(xa - 1.0, xa + LID_SIDE_GAP_MM, -half - 1.0, half + 1.0,
                       _BASE_TOP_Z_MM, top + 1.0)
    bore_end = xb - PLATE_SCREW_GRIP_MAX_MM
    slot_in = xb - PLATE_OUTER_WEB_MM
    slot_out = slot_in - PLATE_NUT_SLOT_DEPTH_MM
    reach = NUT_M3_E_MM / 2 + PLATE_NUT_SLOT_CLEARANCE_MM
    for y, z in PLATE_HOLES:
        s = 1.0 if y > 0 else -1.0
        wing = wing - Pos(bore_end, y, z) * Rot(0, 90, 0) * Cylinder(
            PLATE_SCREW_CLEARANCE_D_MM / 2, xb + 1.0 - bore_end,
            align=(Align.CENTER, Align.CENTER, Align.MIN))
        wing = wing - _box(slot_out, slot_in, y - s * reach, s * (half + 1.0),
                           z - PLATE_NUT_SLOT_W_MM / 2, z + PLATE_NUT_SLOT_W_MM / 2)
    return wing


def plate_fastener_hardware() -> list:
    """The plate's fastener hardware as solids, in the BASE's frame, at its WORST case for
    the lid: each nut seated against the outer web, each screw at the LONGEST length the
    rule allows (PLATE_SCREW_GRIP_MAX_MM past the wing's outer face). Not printed -- built so
    tests can check that none of it reaches into the seated lid's lift-off column, and that
    all of it fits the wing's bores and slots."""
    w, _h = CAVITY_MM
    xb = w / 2 + WALL_MM + PLATE_WING_T_MM
    parts = []
    for y, z in PLATE_HOLES:
        parts.append(_hex_nut(xb - PLATE_OUTER_WEB_MM, y, z, NUT_M3_AF_MM, NUT_M3_M_MM))
        parts.append(Pos(xb - PLATE_SCREW_GRIP_MAX_MM, y, z) * Rot(0, 90, 0) * Cylinder(
            PLATE_SCREW_D_MM / 2, PLATE_SCREW_GRIP_MAX_MM,
            align=(Align.CENTER, Align.CENTER, Align.MIN)))
    return parts


def npf_keepout():
    """The plate plus the largest pack, as the volume nothing else may occupy: the plate's
    PLATE_ENVELOPE_MM square, standing PLATE_T_MM + the NP-F970's height off the wing. The
    pack's own L x W (70.8 x 39.3) lies inside that square in any orientation and with any
    slide stroke that keeps it on the plate -- the stroke is not published, so the square is
    the bound."""
    w, _h = CAVITY_MM
    ow = w + 2 * WALL_MM
    x0 = ow / 2 + PLATE_WING_T_MM
    half = PLATE_ENVELOPE_MM / 2
    return _box(x0, x0 + PLATE_T_MM + PACK_ENVELOPE_MAX_MM[2], -half, half,
                PLATE_CENTRE_Z_MM - half, PLATE_CENTRE_Z_MM + half)


def build_lid_lugs():
    """The base's five lid-screw lugs, in the BASE's frame: a block outside the wall, flush with
    the base's top, over a 45-degree wedge that prints without supports of its own. Bored right
    down for the insert, except the shoulder at the top, which takes only the screw."""
    lugs = None
    face = CAVITY_MM[1] / 2 + WALL_MM
    z1, z0 = _BASE_TOP_Z_MM, _BASE_TOP_Z_MM - LID_LUG_H_MM
    a = (Align.CENTER, Align.CENTER, Align.MIN)
    for x, y in LID_SCREWS:
        s = 1.0 if y > 0 else -1.0
        half = LID_TAB_W_MM / 2
        block = _box(x - half, x + half, s * (face - 0.01), s * (face + LID_TAB_REACH_MM), z0, z1)
        with BuildPart() as wedge:
            with BuildSketch(Plane.YZ.offset(x - half)):
                with BuildLine():
                    Polyline((s * (face - 0.01), z0), (s * (face + LID_TAB_REACH_MM), z0),
                             (s * (face - 0.01), z0 - LID_TAB_REACH_MM), close=True)
                make_face()
            extrude(amount=LID_TAB_W_MM)
        lug = block + wedge.part
        lug = lug - Pos(x, y, 0.0) * Cylinder(BUSHING_D_MM / 2, z1 - LID_LUG_SHOULDER_MM, align=a)
        lug = lug - Pos(x, y, 0.0) * Cylinder(LID_SCREW_CLEARANCE_D_MM / 2, z1 + 1.0, align=a)
        lugs = lug if lugs is None else lugs + lug
    return lugs


def lid_tab_pads():
    """The lid's five screw tabs, in the LID's frame, before their holes."""
    face = CAVITY_MM[1] / 2 + WALL_MM
    half = LID_TAB_W_MM / 2
    return [_box(x - half, x + half, math.copysign(face - WALL_MM, y),
                 math.copysign(face + LID_TAB_REACH_MM, y), 0.0, LID_TAB_T_MM)
            for x, y in LID_SCREWS]


def on_mark():
    """"ON" as strokes (no font, so it is the same solid on every machine), in the LID's frame,
    centred between the switch slot's terminal-1 end and the lid's edge, as a cutter."""
    (feature,) = [f for o, f in lid_opening_features()
                  if o.footprint_id == "wl-xtilt:SW_Slide_SPDT_E-Switch_EG1218"]
    fx, fy = board_to_part(feature[0], feature[1])
    h, s = ON_MARK_H_MM, ON_MARK_STROKE_MM
    o_w, n_w, gap = 2.4, 2.2, 0.7
    left = -(CAVITY_MM[0] / 2 + WALL_MM)
    x0 = (left + fx - SW1_SLOT_L_MM / 2 - (o_w + gap + n_w)) / 2
    y0 = fy - h / 2
    z0, z1 = WALL_MM - ON_MARK_DEPTH_MM, WALL_MM + 1.0
    ring = (_box(x0, x0 + o_w, y0, y0 + h, z0, z1)
            - _box(x0 + s, x0 + o_w - s, y0 + s, y0 + h - s, z0 - 1.0, z1 + 1.0))
    n0 = x0 + o_w + gap
    n = (_box(n0, n0 + s, y0, y0 + h, z0, z1) + _box(n0 + n_w - s, n0 + n_w, y0, y0 + h, z0, z1)
         + _obround((n0 + s / 2, y0 + h - s / 2), (n0 + n_w - s / 2, y0 + s / 2), s / 2, z0,
                    z1 - z0))
    return ring + n


def build_base():
    """Base shell: floor, walls, one boss + bushing bore per BOLT_XY_MM, the pack-lead entry
    and its saddle in front of J1, and the NP-F plate wing on +X.

    Open-topped -- the lid (build_lid()) closes over it rather than this function drawing a
    ceiling, so INNER_H_MM (the cavity) plus WALL_MM (the floor) equals the shell's own full
    height. NP-F power (plan Task 7) removed the 18650 bay that grew it in Y and the
    recessed USB-C port: the shell is the board plus BOARD_SIDE_GAP_MM and one wall each
    side, and the only things outside that are the saddle and the wing.
    """
    w, h = CAVITY_MM
    ow, oh = w + 2 * WALL_MM, h + 2 * WALL_MM
    offsets = [board_to_part(x, y) for x, y in boss_centres()]

    with BuildPart() as base:
        Box(ow, oh, INNER_H_MM + WALL_MM, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Cavity starts at z=WALL_MM, not z=0 -- otherwise it cuts straight through
        # and the box has no floor for the bosses to stand on.
        with Locations((0.0, 0.0, WALL_MM)):
            Box(w, h, INNER_H_MM, align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT)
        with Locations(*[(x, y, WALL_MM) for x, y in offsets]):
            Cylinder(BOSS_D_MM / 2, BOSS_H_MM, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations(*[(x, y, 0.0) for x, y in offsets]):
            Cylinder(BUSHING_D_MM / 2, WALL_MM + BOSS_H_MM,
                     align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)
    part = base.part

    # --- Reliefs in the bosses under any through-hole lead, boss top down to the floor.
    for x, y, r in boss_reliefs():
        px, py = board_to_part(x, y)
        part = part - Pos(px, py, WALL_MM) * Cylinder(
            r, BOSS_H_MM + 1.0, align=(Align.CENTER, Align.CENTER, Align.MIN))

    # --- The pack-lead entry (spec Sec.7). Built in BOARD coordinates and mapped, so it lands
    # in whichever wall board_to_part() puts the board's y = h edge in.
    ex, ey = pack_entry_board_xy()
    h = BOARD_OUTLINE_MM[1] + BOARD_SIDE_GAP_MM    # the wall's inner face, board millimetres
    floor_z = WALL_MM + BOSS_H_MM + BOARD_THICKNESS_MM
    t = pack_saddle_frame()

    def board_box(x0, x1, y0, y1, z0, z1):
        (ax, ay), (bx, by) = board_to_part(x0, y0), board_to_part(x1, y1)
        return _box(ax, bx, ay, by, z0, z1)

    aw = PACK_APERTURE_W_MM / 2
    y_out = h + WALL_MM + PACK_SADDLE_L_MM
    # Saddle: a block on the outer wall face, from the tie tunnel's lower skin up to the
    # aperture's top, with a channel the aperture's width down to the aperture's floor.
    part = part + board_box(ex - aw - PACK_SADDLE_CHEEK_MM, ex + aw + PACK_SADDLE_CHEEK_MM,
                            h + WALL_MM - 0.01, y_out, t["bottom_z"],
                            floor_z + PACK_APERTURE_H_MM)
    part = part - board_box(ex - aw, ex + aw, h + WALL_MM - 0.02, y_out + 1.0, floor_z,
                            floor_z + PACK_APERTURE_H_MM + 1.0)
    # The aperture through the wall the PHR-2 housing passes, from the board's top face.
    part = part - board_box(ex - aw, ex + aw, h - 0.5, h + WALL_MM + 0.01, floor_z,
                            floor_z + PACK_APERTURE_H_MM)
    # The cable-tie tunnel, right across the saddle under the channel floor.
    part = part - _box(t["x0"] - 1.0, t["x1"] + 1.0, t["tunnel_y0"], t["tunnel_y1"],
                       t["tunnel_z0"], t["tunnel_z1"])

    # --- The NP-F plate wing.
    return part + build_npf_plate_mount() + build_lid_lugs()


def build_lid():
    """Lid plate, matching the base's outer footprint, plus a two-stage clamp pillar over
    the sensor boss, the panel penetrations (LID_OPENINGS) and the bank's relief pocket.

    THE CLAMP PILLAR closes the one load-path gap Task 12 found and left open: without
    it the PCB only RESTS on the sensor boss's shoulder, free to separate under
    vibration -- see the module docstring's own "THE SENSOR-BOSS CLAMP PILLAR"
    paragraph and enclosure/README.md for the full mechanical argument, the
    real-neighbour survey behind sensor_clamp_centre()'s -Y offset, and the
    bending/buckling numbers behind this NECK/FAT two-stage shape. Built as two
    coaxial cylinders sharing one flat annular step at the height U5's own package
    ends: PILLAR_FAT_D_MM diameter from the lid's own underside (this part's local
    z=0) down to that step, then PILLAR_NECK_D_MM the rest of the way to the board's
    own top face (z=-pillar_len, computed from INNER_H_MM, BOSS_H_MM and
    BOARD_THICKNESS_MM -- not a separate literal, so it cannot silently drift from
    the geometry that actually determines it), PLUS PILLAR_INTERFERENCE_MM: the pillar
    is printed that much longer than the bare nominal gap, on purpose (Task 12b fix
    round 1, controller ruling) -- see PILLAR_INTERFERENCE_MM's own comment above for
    why zero designed interference is not safe at real print tolerances, and why this
    figure specifically. TASK 12C FIX ROUND 2: the extra length is absorbed entirely by
    the NECK stage (neck_len below), not the fat stage -- charging it to the fat stage
    (an earlier version of this generator did exactly that) moves the fat/neck step
    itself closer to the board by the same amount, silently eating into the U5-package
    clearance PILLAR_NECK_H_MM's own comment budgets; charging it to the neck instead
    cancels PILLAR_INTERFERENCE_MM out of fat_len exactly, so the step's height above the
    board -- and so the clearance to U5's real package -- is always PILLAR_NECK_H_MM,
    independent of whatever interference is chosen. Only the pillar's own TIP moves.
    """
    w, h = CAVITY_MM
    ow, oh = w + 2 * WALL_MM, h + 2 * WALL_MM
    with BuildPart() as lid:
        Box(ow, oh, WALL_MM, align=(Align.CENTER, Align.CENTER, Align.MIN))

        lx, ly = board_to_part(*sensor_clamp_centre())

        # Lid underside (z=0 here) down to the board's own TOP face -- BOSS_H_MM
        # alone only reaches the board's BOTTOM face; BOARD_THICKNESS_MM is what
        # gets from there to the top the pillar actually has to touch. Then
        # PILLAR_INTERFERENCE_MM on top of that nominal gap, on purpose -- see
        # PILLAR_INTERFERENCE_MM's own comment.
        #
        # TASK 12C FIX ROUND 2: absorbed by the NECK, not the fat stage, which cancels
        # PILLAR_INTERFERENCE_MM out of fat_len exactly:
        #   fat_len = pillar_len - neck_len
        #           = (nominal_gap + PILLAR_INTERFERENCE_MM) - (PILLAR_NECK_H_MM + PILLAR_INTERFERENCE_MM)
        #           = nominal_gap - PILLAR_NECK_H_MM   -- independent of PILLAR_INTERFERENCE_MM
        # so the step's height above the board is always PILLAR_NECK_H_MM.
        pillar_len = INNER_H_MM - BOSS_H_MM - BOARD_THICKNESS_MM + PILLAR_INTERFERENCE_MM
        neck_len = PILLAR_NECK_H_MM + PILLAR_INTERFERENCE_MM
        fat_len = pillar_len - neck_len

        with Locations((lx, ly, 0.0)):
            Cylinder(PILLAR_FAT_D_MM / 2, fat_len, align=(Align.CENTER, Align.CENTER, Align.MAX))
        with Locations((lx, ly, -fat_len)):
            Cylinder(PILLAR_NECK_D_MM / 2, neck_len,
                     align=(Align.CENTER, Align.CENTER, Align.MAX))
    part = lid.part

    # --- Panel penetrations. Dish first, then bore, per instance, so a bore inside a dish is
    # cut through whatever material is actually left. Each is centred on its part's FEATURE
    # (LidOpening.feature_xy), resolved from the committed board by footprint.
    for opening, (bx, by, ang) in lid_opening_features():
        px, py = board_to_part(bx, by)
        if opening.dish_d > 0.0:
            part = part - Pos(px, py, WALL_MM) * Cylinder(
                opening.dish_d / 2, WALL_MM - LID_DISH_FLOOR_MM,
                align=(Align.CENTER, Align.CENTER, Align.MAX))
        half = (opening.bore_l - opening.bore_w) / 2
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        p0 = board_to_part(bx - half * ux, by - half * uy)
        p1 = board_to_part(bx + half * ux, by + half * uy)
        part = part - _obround(p0, p1, opening.bore_w / 2, -1.0, WALL_MM + 2.0)

    # --- The holdover bank's relief pocket: one slot round the row of cans, from the
    # underside up BANK_RELIEF_DEPTH_MM (see INNER_H_MM for why a pocket, not a taller box).
    cans = [board_to_part(*_place_point(fx, fy, rot, *BANK_CELL_CENTRE_LOCAL_MM))
            for fx, fy, rot in board_placements(BANK_CELL_FOOTPRINT, BANK_CELL_COUNT)]
    r = BANK_CELL_D_MAX_MM / 2 + BANK_RELIEF_LATERAL_MM
    for a, b in zip(cans, cans[1:]):
        part = part - _obround(a, b, r, -1.0, 1.0 + BANK_RELIEF_DEPTH_MM)

    # --- The screw tabs, their holes, and the switch's ON mark.
    for pad in lid_tab_pads():
        part = part + pad
    for x, y in LID_SCREWS:
        part = part - Pos(x, y, -1.0) * Cylinder(
            LID_SCREW_CLEARANCE_D_MM / 2, LID_TAB_T_MM + 2.0,
            align=(Align.CENTER, Align.CENTER, Align.MIN))
    return part - on_mark()


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, part in (("tilt-base", build_base()), ("tilt-lid", build_lid())):
        export_step(part, str(OUT / f"{name}.step"))
        export_stl(part, str(OUT / f"{name}.stl"))
        # Read the produced solid back rather than trusting the export call
        # exited 0 -- this project's own recurring lesson (see module
        # docstring and enclosure/README.md) is that a command can look right
        # and silently produce the wrong artifact.
        bb = part.bounding_box()
        print(
            f"wrote {name}.step and {name}.stl "
            f"(bbox {bb.size.X:.2f} x {bb.size.Y:.2f} x {bb.size.Z:.2f} mm, "
            f"volume {part.volume:.1f} mm^3)"
        )


if __name__ == "__main__":
    main()
