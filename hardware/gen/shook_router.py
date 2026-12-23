"""Autorouter for hardware/shook/shook.kicad_pcb -- two SEARCHED layers on a four-layer board.

WHAT THIS IS, STATED PLAINLY BEFORE ANYTHING ELSE

This is a grid maze router written for this board. It is **not** a substitute for a human
laying out a precision analog instrument, and it does not finish the board: it leaves a
handful of connections unrouted, concentrated in the dense detector region. What it does route
is electrically correct, and `hardware/shook/routing.md` -- regenerated from the finished board
and an actual DRC report -- is where that is established. **This docstring deliberately states
no counts.** It used to say "about three quarters of the nets" and "DRC reports zero clearance
violations, zero shorts and zero dangling vias": the first drifted, and so did the exact
count that replaced it here in Phase 3 -- wrong within a day of being written -- and the second
is a DRC result asserted by a file that never ran DRC. Read the report, not this paragraph.

"Two-layer" in the title is about the SEARCH SPACE and is correct on a four-layer board: spec
Sec.5.1 keeps `F.Cu`/`B.Cu` as the only routed layers, and `In1.Cu`/`In2.Cu` are solid ground
planes this router pours (`render_ground_planes()`) and never searches.

Why write one at all: KiCad 10 ships no autorouter, and its CLI has no Specctra DSN export
(`kicad-cli pcb export` offers gerbers/drill/pos/step/... and no `dsn`), so the usual
freerouting round-trip is not reachable from a script. The alternative was leaving the board
unrouted.

WHAT IT DOES NOT DO, so nobody has to discover it from the output:

  * **No differential pairs, no length matching, no impedance control.** This board needs
    none -- it carries no switching regulator or charge pump (the LM2660 doubler left with the
    NP-F power change, 2026-12-06, and spec Sec.2 of that change forbids adding one), so
    everything is sub-10 Hz analog or logic that changes state only at a pack swap -- but a
    future revision that needs them will not get them here.
  * **No thermal relief on TRACKED pads.** A track meets its pad directly. At this board's
    power levels (6-10 mA typical) that is fine, and it is better for the analog nodes. Pads
    joined to a ground PLANE do get relief -- `render_ground_planes()`'s `connect_pads` sets no
    mode, which KiCad reads as thermal reliefs at the 0.5 mm gap/spoke given there.
  * **No teardrops, no via stitching, no copper balancing.**
  * **It does not know what a signal MEANS.** Net-class widths and the ordering constraints
    below are the only electrical knowledge it has. It will happily run a quiet analog trace
    beside a switching node if the grid allows it -- which is why, while the board carried
    the doubler, its nets were routed first and then measured rather than left to the
    general pass.

THE SWITCHING-NET CONSTRAINT, AND WHY IT IS EMPTY TODAY

Until NP-F power (2026-12-06) `floorplan.md` put the LM2660 doubler in the far corner from
the sensor -- the only switcher in the box, high-impedance accelerometer outputs, no Faraday
cage in a printed shell -- and this router kept that placement decision from being undone by
routing: the pump's flying-capacitor nets were routed FIRST, and
`assert_switching_nets_stayed_local()` then measured the finished copper and failed the build
if either spanned more than `SWITCHING_SLACK_MM` beyond its own pad cluster.

The doubler is gone and nothing replaced it: every IC the NP-F design added is certified
non-switching (`npf_budget.NON_SWITCHING`, asserted by
tests/test_netlist.py::test_every_power_sheet_ic_is_certified_non_switching). So
`SWITCHING_NETS` is empty and the mechanism is kept, not deleted: name a net there and it is
routed first and measured again. `RETIRED_SWITCHING_NETS` makes the empty tuple safe -- if
the doubler's own nets ever reappear on a board while nothing is declared, the build fails.

Everything else is ordinary: power nets first (widest, most constrained), then the rest
shortest-first, which is the standard heuristic for reducing blocking.
"""
from __future__ import annotations

import heapq
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_pcb import _find_balanced, _split_children, uid  # noqa: E402

# -- design rules -------------------------------------------------------------------
# Targeting a standard low-cost 2-layer process (JLCPCB/PCBWay 1 oz class), whose stated
# floors are 0.127mm track/space and 0.3mm drill. Everything below sits well clear of those,
# because there is no reason to buy tolerance this board does not need.
GRID = 0.125             # routing grid pitch, mm
CLEARANCE = 0.15         # minimum copper-to-copper clearance, mm
W_SIGNAL = 0.2           # default track width, mm
W_POWER = 0.4            # track width for the nets in POWER_NETS, mm
# These were 0.2/0.25/0.5 and could not fit 10 of the 82 nets. Nothing required those
# numbers -- they were a round-number guess, not a constraint. JLCPCB/PCBWay's standard
# 2-layer process floors are 0.127mm track and 0.127mm space, so 0.15/0.2 still leaves ~18%
# margin on space and ~57% on width while roughly halving the corridor each track needs.
# This board carries 6-10mA and its fastest edge is 80kHz; there is no electrical reason for
# wider copper than this, and buying fab tolerance the design cannot use cost it 10 nets.
# `write_design_rules()` writes these same numbers into shook.kicad_pro so
# `kicad-cli pcb drc` checks what was actually designed to, not KiCad's defaults.
VIA_PAD = 0.6            # via annular pad diameter, mm
VIA_DRILL = 0.3          # via drill diameter, mm
# Phase 3 (4 layers, spec Sec.2.3): on two layers a via's barrel passed through nothing
# between F.Cu and B.Cu. On four it also passes through both inner GROUND PLANES (In1.Cu,
# In2.Cu -- see `render_ground_planes()`), and each needs a clearance void around the barrel
# -- an anti-pad -- or a foreign-net via shorts to the plane.
#
# CORRECTION (post-Task-7 review): an earlier version of this comment said the grid's
# via-placement check below "reserves" that void on the plane layers. IT CANNOT: `Grid.copper`
# is shape (2, ny, nx) -- F_CU/B_CU only, and nothing in this router's model touches
# In1.Cu/In2.Cu at all (by design -- spec Sec.5.1, below). What actually PREVENTS the short is
# KiCad's own zone fill: wherever a foreign-net via crosses a zone, KiCad automatically clears
# a void around it, sized from the ZONE's own clearance -- `render_ground_planes()`'s
# `connect_pads (clearance CLEARANCE)`, confirmed by round-tripping a `ZONE.SetLocalClearance()`
# call through `pcbnew.SaveBoard()` and reading back exactly that field -- and the via's real
# copper diameter, VIA_PAD. Both of those were already correct before this task touched
# anything: Task 6 set the zone's clearance, and this router has always stamped/emitted a
# via's copper at VIA_PAD (`_commit()`, `render_vias()`), never touched here.
#
#   ANTIPAD_D = VIA_PAD + 2*CLEARANCE = 0.6 + 2*0.15 = 0.9mm
#
# This is the diameter of that automatic anti-pad -- a description of what KiCad will do, not
# an instruction to it. What ANTIPAD_D is used for BELOW, in `Grid.forbidden_via()`, is a
# narrower, different thing: distance between a NEW via and OTHER NETS' copper on the ROUTED
# layers (F.Cu/B.Cu). A different-net via or through-hole pad also gets an automatic anti-pad on
# the planes; two such anti-pads overlapping (or merging into a sliver too thin to survive the
# fill) is a real risk in a dense cluster, even though neither via individually shorts to
# anything. The algebra makes ANTIPAD_D the exact right number for THIS purpose too: dilating a
# foreign via's own VIA_PAD-sized stamped copper by `CLEARANCE + ANTIPAD_D/2` puts the new via's
# centre at least `VIA_PAD/2 + CLEARANCE + ANTIPAD_D/2 = ANTIPAD_D` from the foreign via's centre
# -- which is exactly two ANTIPAD_D/2 radii, i.e. the two vias' own anti-pad circles end up
# tangent, not overlapping. Real and defensible, but it is "keeps anti-pads from colliding in a
# dense cluster," not "prevents the short" -- the short was already prevented, automatically, by
# values this router already emitted correctly.
#
# NARROWED AT PHASE 3 TASK 9, and this is the important sentence: **that argument is about
# objects that PIERCE the planes, and it was being applied to everything.** A foreign track or
# SMD pad lives only on F.Cu/B.Cu, punches nothing through In1.Cu/In2.Cu, and therefore has no
# anti-pad of its own to keep tangent to -- the only rule against it is ordinary copper-to-copper
# clearance against the new via's real pad, `CLEARANCE + VIA_PAD/2`. Sizing the whole check to
# ANTIPAD_D reserved a 0.60mm radius against surface copper where 0.45mm is the actual rule: 33%
# more room, on a premise that does not hold for it. `forbidden_via()` now applies ANTIPAD_D to
# piercing copper and VIA_PAD to the rest; the arithmetic above is untouched for the objects it
# actually governs. Controller ruling, Phase 3 Task 9 -- a correctness fix in its own right,
# taken independently of what it does or does not do for any particular net.
#
# The router does not model In1.Cu/In2.Cu as separate grid layers -- spec Sec.5.1: the A*
# search space does not change, only F.Cu/B.Cu are searched, the inner layers are poured,
# not routed (`GRID` above is still a 2-layer grid).
ANTIPAD_D = VIA_PAD + 2 * CLEARANCE   # 0.9mm -- see the arithmetic above
MIN_HOLE_TO_HOLE = 0.25  # minimum edge-to-edge gap between two drilled holes, mm
EDGE_MARGIN = 0.5        # keep all copper this far inside Edge.Cuts, mm
#: Cost of a grid step that runs AGAINST a layer's preferred direction. F.Cu prefers
#: horizontal, B.Cu prefers vertical -- the classic Manhattan/HV discipline. This is not a
#: ban: a hard rule over-constrains a two-layer board whose through-hole pads must be
#: reachable from both sides. It is a bias, and the bias is the point. Letting both layers run
#: any direction means same-layer tracks block each other constantly and every crossing is a
#: collision to be routed around; with preferred directions a crossing becomes a via BY
#: CONSTRUCTION, which is what makes two-layer boards route at all in practice.
OFF_DIRECTION_COST = 3
PREFERRED_AXIS = {0: "x", 1: "y"}   # F.Cu horizontal, B.Cu vertical

VIA_COST = 10            # A* penalty for a layer change, in grid steps (2.5mm of detour).
                         # This has been tuned twice in opposite directions, and both times the
                         # right value followed from what was actually scarce. It started at 12
                         # to keep the bottom layer clear for the pour; that starved the router
                         # of its second layer (40 of 82 nets unroutable) back when a via was
                         # modelled as costing no more room than a track, so it was dropped to
                         # 4. Once vias were checked against their REAL clearance -- a 0.6mm pad
                         # needs a 0.45mm clear radius on both layers -- they became the scarce
                         # resource rather than the free one, and a cost that encourages them is
                         # exactly backwards. Back to 10: prefer a 2.5mm detour over a via.

#: Nets carrying supply current, routed wide. +5V5 and +3V0REF are the analog rails everything
#: else references; VBAT feeds them. NP-F power (2026-12-06) replaced VBUS/VBUS_CHG (the USB
#: charger) and VPUMP (the doubler) with the pack's own path, every net of which carries the
#: whole supply current and the bank's charging current: PACK_RAW (J1) -> FB1 -> PACK_F ->
#: the ideal-diode FET -> PACK_ID -> the inrush resistor -> VHOLD, the bank's top, then down
#: the four series cells through BANK_3/BANK_2/BANK_1. The inrush into an empty bank is
#: bounded by npf_budget.inrush_peak_a() (1.881 A; 1.709 A simulated, hardware/spice/
#: results.md) and decays over about a second; these nets get the same 0.4 mm as every other
#: supply net.
POWER_NETS = frozenset({
    "PACK_RAW", "PACK_F", "PACK_ID", "VHOLD", "BANK_3", "BANK_2", "BANK_1",
    "VBAT", "+5V5", "+3V0REF", "LDO_OUT_ESR",
})

#: Nets carried by a copper pour rather than by tracks. Each pad instead gets a short stub
#: and a via down to the pour layer; through-hole pads already reach it and get nothing.
#:
#: This is how a two-layer analog board is actually built, and here it is also what makes the
#: board route at all. AGND has 81 pads -- 22% of every connection on this board. Routing it
#: as ordinary 0.5mm tracks consumed the detector region (54 references in a 41x42mm box) and
#: left 21 nets unroutable, almost all of them in exactly that region. Moving it to the pour
#: returns that space to the signals that have nowhere else to go, and gives the analog front
#: end a continuous return path underneath it, which is worth more than any track would be.
POUR_NETS = frozenset({"AGND"})

#: **Phase 3 Task 9 ruling: `repair_pour_islands()` runs only if this is True, and it is
#: False.** Flip it back here -- one line, with this reasoning in view -- if the argument
#: below is ever falsified; do NOT delete the function or comment out its call site, because
#: the thing that makes this defensible is that it stayed reversible and was tested.
#:
#: THE ARGUMENT. `repair_pour_islands()` re-drops a ground via whose `B.Cu` neighbourhood is
#: no longer part of `B.Cu`'s largest connected free region. On the 2-layer board that was a
#: real open circuit: `AGND`'s pour lived on `B.Cu`, signal tracks cut it into fragments, and
#: a via stranded on a fragment was a ground pad connected to nothing while every rendering
#: showed it connected. Task 6 (`render_ground_planes()`) moved the pour to `In1.Cu`/`In2.Cu`
#: -- layers this router never signal-routes onto at all (spec Sec.5.1: the A* search space
#: does not change, only F.Cu/B.Cu are searched). Nothing cuts those planes, so a via placed
#: by `drop_to_pour()` reaches real ground copper the moment the zone is filled, whatever
#: `B.Cu` looks like around it afterwards. The pass still FIRES -- that was reproduced
#: directly by the Tasks 6+7+8 implementer, and the function's own docstring records it --
#: but what it now reacts to is ordinary `B.Cu` congestion from OTHER nets, uncorrelated with
#: `AGND`'s connectivity, and every firing spends a real via, a real track and real board area
#: for no electrical benefit.
#:
#: NOT TAKEN ON FAITH, AND THE COMPARISON WAS RUN. Task 9 was instructed to make the route
#: itself the test rather than disable the function on analysis. Two routes, same baseline
#: placement, same clearance model, this constant the ONLY difference:
#:
#:                          gate OFF (this default)   gate ON
#:     unrouted nets        1 (RMSIN_Y)               1 (RMSIN_Y)
#:     unrouted conns       1                         1
#:     vias                 474                       475
#:     segments             1221                      1222
#:     total track          3706.0mm                  3706.9mm
#:     AGND pads unreachable  0                       0
#:     strands "repaired"   -- (skipped)              1
#:
#: **It fires, it spends a via and 0.9mm of track, and it changes nothing.** Identical
#: connectivity, identical failing net, zero unreachable ground pads either way.
#:
#: A SECOND FINDING, instrumented on a single attempt because the table above hides it. On
#: identical input, with signal routing necessarily identical (this pass runs AFTER it):
#:
#:                            gate OFF    gate ON
#:     signal-failed nets     2 (HP_Y, HP_Z)   2 (HP_Y, HP_Z)  -- identical
#:     pour failures          0           1  (U9.1)
#:     n_bad                  2           3
#:     vias                   460         468   (+8)
#:     segments               1177        1225  (+48)
#:
#: `U9.1` is a ground pad `drop_to_pour()` had already connected. This function folds any
#: strand it cannot re-drop into the SAME `failed` list `main()` treats as "a ground pad with
#: no plane", so on a 4-layer board it can report a FALSE OPEN CIRCUIT on a connected pad --
#: and because that list feeds `n_bad`, it can also change which attempt the retry loop keeps
#: as best. So it is not merely inert here: it costs copper, it can report a false open, and
#: it can bias attempt selection. That is why it stays gated off. (Phase 3 Task 10, closed in
#: fab-prep Task 1 on 2026-12-06, deleted the separate stitcher and left this gate off.)
#:
#: `drop_to_pour()`'s own ordering (ground vias BEFORE the signals) is untouched by this and
#: stays: its justification is independent -- a ground via needs a free spot on BOTH layers,
#: and five AGND pads had none left when the drops went last.
REPAIR_POUR_ISLANDS = False

#: Fast-switching nets to route first and keep local -- EMPTY since NP-F power (2026-12-06).
#: They were the LM2660 doubler's flying-capacitor nodes, `PUMP_P`/`PUMP_N`, two-pad nets
#: swinging at 80 kHz, the only switching copper this board ever carried. The doubler left
#: with the 2S pack (which runs the LP2951 directly), and spec Sec.2 of that change forbids
#: adding any switcher, so there is nothing to name here. See the module docstring.
#:
#: If a name is ever listed, `assert_switching_nets_stayed_local()` fails loudly unless it
#: exists, so a rename cannot silently turn the constraint off -- the failure mode this
#: project keeps finding: a check that still runs, still passes, and no longer checks anything.
SWITCHING_NETS: tuple[str, ...] = ()

#: The doubler's own switching nets. While `SWITCHING_NETS` is empty, a board on which either
#: of these reappears fails the build: it would mean the switcher came back without its
#: locality constraint.
RETIRED_SWITCHING_NETS = ("PUMP_P", "PUMP_N")

#: How far a switching net may stray from its own cluster's bounding box, mm. Not a sourced
#: figure -- a deliberately tight budget that the doubler cluster's own placement (floorplan.md
#: reserved it at the power corner's far corner, until NP-F power) met with room to spare. If
#: this ever has to be relaxed, that is a placement problem, not a routing one.
SWITCHING_SLACK_MM = 4.0

#: How many net-ORDERING attempts `main()` gives `route_board()`. Named rather than passed as
#: a literal so `write_routing_report()`'s Cost section can quote the real number instead of
#: carrying its own: that section said "up to 14 ordering attempts" for as long as this was a
#: literal `4` at the call site, which is the same defect as any other figure a report states
#: without reading.
#:
#: **4, and that was measured rather than left at a default.** Phase 3 Task 9 ran twelve
#: ordering attempts against this board (146 footprints, 89 routable nets) to test whether the
#: residual unrouted count was an ordering problem. Scores, in order, under the clearance model
#: AS IT THEN WAS (`forbidden_via()` had not yet been narrowed -- see its docstring):
#:
#:     attempt   1   2   3   4   5   6   7   8   9  10
#:     unrouted  5   3   9   7   4  10   8   8   8  10
#:
#: Nothing after attempt 4 ever beat attempt 2, so raising this buys wall clock and nothing
#: else. The SPREAD (3 to 10) was itself the useful result: `docs/CHECKPOINT.md`'s "a plateau at
#: a constant number is a signal, not a limit" warns about several configurations landing on
#: SIMILAR numbers, and that is the opposite of this pattern.
#:
#: **Re-measured after `forbidden_via()` was narrowed, same board, same four attempts:**
#:
#:     attempt   1   2   3   4
#:     unrouted  2   2   2   1
#:
#: The correct model is not merely better, it is better BEHAVED -- the spread collapses and the
#: best attempt moves to 4. Both tables are kept because the first is what justifies the value
#: of this constant (more attempts do not help) and the second would not, on its own, show that.
#: `route_board()` keeps the best attempt, so a bad ordering cannot be what gets written.
ROUTE_ATTEMPTS = 4

F_CU, B_CU = 0, 1
LAYER_NAME = {F_CU: "F.Cu", B_CU: "B.Cu"}

# The REAL board's total copper layer count (spec Sec.2.3: Sig/GND/GND/Sig) -- NOT the same
# thing as F_CU/B_CU above. Those are the router's own internal indices for the two layers
# it searches, and per spec Sec.5.1 that never changes ("the A* search space does not
# change"): In1.Cu/In2.Cu are poured (`render_ground_planes()`), not routed. This constant
# exists so `write_design_rules()` can record, in the one place this project owns end to
# end, that the rules it wrote were generated for a 4-layer board -- see that function's
# docstring for why this is NOT also a `shook.kicad_pro` JSON key.
COPPER_LAYERS = 4

#: How far the two AGND planes stand back from an UNPLATED hole's wall, mm -- the four
#: captive-bolt mounting holes (fab-prep Task 3, 2026-12-06). Until then the planes took only
#: the zone's own CLEARANCE (0.15) there, and the DFM check measured 0.1505 mm from each hole
#: to both planes. Fab figures, both read 2026-12-06: JLCPCB "NPTH to track 0.2mm"
#: (jlcpcb.com/capabilities/pcb-capabilities); PCBWay publishes no NPTH figure, and its
#: "Minimum isolation ring of Inner layer" for 4 layers, ">=7MIL" (0.178 mm), is the looser
#: (pcbway.com/capabilities.html). 0.4 is twice JLCPCB's figure. A plane edge further from
#: the hole wall also keeps inner-layer AGND copper further from the bolt shank and brass
#: bushing in the hole, which this floating design must never bond to (gen_shook_pcb.py,
#: MOUNTING_HOLE_FP). Nothing in the enclosure depends on where the plane ends: the bosses
#: bear on the board's bare bottom face (enclosure/README.md, "Does the bushing fit").
NPTH_PLANE_CLEARANCE = 0.4
#: Sides of the polygon cut round each unplated hole. Circumscribed (its edges, not its
#: corners, sit at the radius), so the clearance above is a minimum, not an average.
NPTH_CUTOUT_SIDES = 32

#: No copper of any net -- track, via, pad or pour -- within this radius of an unplated hole's
#: centre on `F.Cu` or `B.Cu`, mm (the 2026-12-08 layout review, owner-approved). Every unplated
#: hole on this board is one of the four captive-bolt holes (wl_xshook/geometry.py BOLT_XY_MM),
#: and each is bonded to the primate chair: the bushing in its boss is bolted to the chair
#: (enclosure/gen_enclosure.py, the comment above LINER_KEEPOUT_R_MM). Until then the router
#: kept only CLEARANCE from the 2.2 mm hole, and B.Cu ACC_Y ran 1.40 mm from H1's centre,
#: +3V0REF 1.43 mm from H3's, F.Cu OUT_PROT 1.40 mm from H3's -- solder mask the only thing
#: between a signal and chair potential (derived from the 067a328 board). The radius is the
#: largest metal either face can meet, CITED from enclosure/README.md:
#:   - top face, H2-H4: "a plain washer-and-screw sandwich works there", a DIN 125 M2 washer at
#:     "5mm OD/2.5mm radius" (section "Caveat on the other three bosses") -> 2.5 mm;
#:   - bottom face: the boss and its brass bushing "contacting only its bare bottom face",
#:     the bushing in a BUSHING_D_MM = 3.30 mm bore -> 1.65 mm, inside the washer's radius;
#:   - top face, H1: no hardware may bear there ("it must never be torqued down against the
#:     PCB's top surface"), only the bolt shank in the 2.2 mm hole -> 1.1 mm.
#: One radius on both faces: 2.5 mm, the washer's. The inner planes keep NPTH_PLANE_CLEARANCE
#: (inner copper cannot touch the bushing). Where a part's OWN pads lie inside the radius --
#: the sensor's, round H1, by design (U5 sits over the captive bolt) -- the pads stay and only
#: tracks and vias are kept out; nothing metal can reach them (see `hole_keepouts()`).
HOLE_COPPER_KEEPOUT_R = 2.5
#: What the router adds to HOLE_COPPER_KEEPOUT_R so the copper it lays stays outside the rule
#: area KiCad checks: one grid cell, for the polygon's corners (NPTH_CUTOUT_SIDES-gon,
#: circumscribed, so its corners reach 2.512 mm) and for grid quantisation.
HOLE_KEEPOUT_ROUTER_MARGIN = GRID


# ---------------------------------------------------------------------------
# Reading the placed board
# ---------------------------------------------------------------------------
class Pad:
    __slots__ = ("ref", "num", "net", "x", "y", "w", "h", "layers", "is_th", "drill",
                 "shape", "rratio", "npth")

    def __init__(self, ref, num, net, x, y, w, h, layers, is_th, drill=0.0,
                 shape="rect", rratio=0.25, npth=False):
        self.ref, self.num, self.net = ref, num, net
        self.x, self.y, self.w, self.h = x, y, w, h
        self.layers, self.is_th, self.drill = layers, is_th, drill
        self.shape, self.rratio = shape, rratio
        self.npth = npth   # an unplated hole (`np_thru_hole`): no barrel, no net

    def contains(self, x: float, y: float, eps: float = 1e-9) -> bool:
        """Is (x, y) on this pad's REAL copper -- not merely inside its bounding box?

        The distinction is the whole reason this method exists. `size` gives a bounding box,
        and for the 44 `circle` and 5 `oval` pads on this board that box is up to 41% larger
        in area than the copper. Routing to a box corner puts a track end in bare board
        beside a round pad, and the router cannot tell: on the grid it connected.

        That cost 26 pads and most of 40 unconnected items, across every through-hole part on
        the board -- SW1, SW2, JP1, JP2, RV1, J3, D10 and all six THT film capacitors. It is
        the SAME defect `_cells_of()` already documents fixing once ("cells whose centre is
        just OUTSIDE the pad ... accounted for most of 104 unconnected items"): that round
        used the pad RECTANGLE, which is right for a rect pad and wrong for a round one. One
        shape class deeper, same silence.
        """
        dx, dy = abs(x - self.x), abs(y - self.y)
        rx, ry = self.w / 2, self.h / 2
        if self.shape == "circle":
            return dx * dx + dy * dy <= rx * rx + eps
        if self.shape == "oval":
            # KiCad's oval is a stadium (rectangle capped by semicircles on the short axis),
            # not an ellipse -- an ellipse would understate the copper and needlessly reject
            # usable connection cells.
            r = min(rx, ry)
            if rx >= ry:
                return dx <= rx - r + eps or (dx - (rx - r)) ** 2 + dy * dy <= r * r + eps
            return dy <= ry - r + eps or dx * dx + (dy - (ry - r)) ** 2 <= r * r + eps
        if self.shape == "roundrect":
            r = min(rx, ry) * 2 * self.rratio
            ix, iy = max(dx - (rx - r), 0.0), max(dy - (ry - r), 0.0)
            return dx <= rx + eps and dy <= ry + eps and ix * ix + iy * iy <= r * r + eps
        return dx <= rx + eps and dy <= ry + eps

    def __repr__(self):
        return f"Pad({self.ref}.{self.num} {self.net!r} @({self.x:.2f},{self.y:.2f}))"


_REF_RE = re.compile(r'\(property "Reference" "([^"]+)"')
_AT_RE = re.compile(r"\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)")
_PAD_RE = re.compile(r'\(pad "([^"]*)" (\w+) (\w+)')
_SIZE_RE = re.compile(r"\(size ([-\d.]+) ([-\d.]+)\)")
# Two serialisations, both real. `gen_shook_pcb.py` writes `(net 5 "ACC_X")`; a board re-saved
# through pcbnew (as `fill_zones.py` does) writes `(net "ACC_X")` -- name only, no code, and
# the numeric net table at the top of the file disappears entirely. A regex accepting only the
# first form reads every pad as netless on a filled board, silently.
_NET_RE = re.compile(r'\(net (?:(\d+) )?"([^"]*)"\)')
_LAYERS_RE = re.compile(r"\(layers ([^)]*)\)")
_DRILL_RE = re.compile(r"\(drill (?:oval )?([\d.]+)")
_RRATIO_RE = re.compile(r"\(roundrect_rratio ([\d.]+)\)")


def read_pads(pcb_text: str) -> list[Pad]:
    """Every pad on the board, in absolute board coordinates.

    Only multiples of 90 degrees occur on this board (checked -- `main()` asserts it), so a
    rotated pad rectangle stays axis-aligned and rotation reduces to swapping w and h at 90.
    A general router would need the rotated bounding box; this one refuses to guess instead,
    which is why `assert_axis_aligned()` exists.

    **A pad's own `(at X Y ANGLE)` ANGLE is already ABSOLUTE** -- library angle plus footprint
    rotation, in the board frame -- while its X/Y stay footprint-local (kicad_pcb.py's module
    docstring, constraint 6, established from pcbnew-authored boards; `Board.place()` writes
    it that way and pcbnew re-saves it that way). So the swap is decided by the pad's angle
    ALONE. This used to add the footprint's rotation on top, which counted it twice: a pad
    in a 90-degree footprint reads `(at x y 90)`, 90 + 90 = 180, and no swap. Nothing showed
    it while the only 90-degree footprints carried square pads (JP2's 1.7 x 1.7 header) or
    near-square 0603s. NP-F power's balancer -- a SOIC-16 turned 90 degrees in the holdover
    bank strip, 1.95 x 0.6 mm pads -- was routed as if every pad lay along X instead of Y:
    15 shorts and 9 unconnected items, every one at that part, in the first DRC.
    """
    pads: list[Pad] = []
    for m in re.finditer(r'\(footprint "', pcb_text):
        block = _find_balanced(pcb_text, m.start())
        children = _split_children(block)
        ref_m = next((_REF_RE.match(c) for c in children if _REF_RE.match(c)), None)
        ref = ref_m.group(1) if ref_m else "?"
        at_child = next(c for c in children if c.startswith("(at "))
        fx, fy, frot = _AT_RE.match(at_child).groups()
        fx, fy, frot = float(fx), float(fy), float(frot or 0)
        assert frot % 90 == 0, f"{ref}: rotation {frot} is not a multiple of 90"
        ca, sa = int(round(math.cos(math.radians(frot)))), int(round(math.sin(math.radians(frot))))
        for child in children:
            pm = _PAD_RE.match(child)
            if not pm:
                continue
            num, ptype, pshape = pm.group(1), pm.group(2), pm.group(3)
            pat = _AT_RE.search(child)
            px, py, prot = float(pat.group(1)), float(pat.group(2)), float(pat.group(3) or 0)
            sm = _SIZE_RE.search(child)
            if not sm:
                continue
            w, h = float(sm.group(1)), float(sm.group(2))
            nm = _NET_RE.search(child)
            net = nm.group(2) if nm else ""
            # footprint rotation is CLOCKWISE in KiCad's +Y-down frame
            ax = fx + px * ca + py * sa
            ay = fy - px * sa + py * ca
            if prot % 180 == 90:   # absolute already -- see the docstring
                w, h = h, w
            lm = _LAYERS_RE.search(child)
            layers = lm.group(1) if lm else ""
            is_th = ptype in ("thru_hole", "np_thru_hole")
            dm = _DRILL_RE.search(child)
            rrm = _RRATIO_RE.search(child)
            pads.append(Pad(ref, num, net, ax, ay, w, h, layers, is_th,
                            float(dm.group(1)) if dm else 0.0, pshape,
                            float(rrm.group(1)) if rrm else 0.25,
                            npth=(ptype == "np_thru_hole")))
    return pads


def assert_axis_aligned(pcb_text: str) -> None:
    for rot in re.findall(r"^\t\t\(at [-\d.]+ [-\d.]+ ([-\d.]+)\)", pcb_text, re.M):
        assert float(rot) % 90 == 0, f"footprint rotation {rot} is not a multiple of 90"


# ---------------------------------------------------------------------------
# The grid
# ---------------------------------------------------------------------------
BLOCKED = -1  # permanently unusable (board edge margin)
NO_NET = -2   # real copper belonging to no routable net: unplated holes, and pads
              # on `unconnected-*` nets. Foreign to every net, so always dilated.


class Grid:
    """Physical copper per layer, plus a permanent keep-out mask.

    `copper[layer]` holds the net id of copper that PHYSICALLY EXISTS at each cell -- pad
    bodies, routed track (dilated to its real width), and via pads. It holds no clearance
    halo at all.

    Clearance is applied per net at routing time by `forbidden_for()`, which dilates "copper
    belonging to some OTHER net" by the radius this net needs. That is the correction to this
    router's first occupancy model, which baked a halo into the grid and marked it with the
    owning net's id, claimed first-come-first-served. Two nets whose halos overlapped could
    then each legally route into the shared cells -- because each cell was only ever owned by
    one of them, and the owner was allowed in. DRC found 499 clearance violations and 51
    outright shorts from exactly that. A halo is not a property of one net; it is a
    relationship between two, and it cannot be stored in a single-owner array.
    """

    def __init__(self, width_mm: float, height_mm: float):
        self.nx = int(round(width_mm / GRID)) + 1
        self.ny = int(round(height_mm / GRID)) + 1
        self.copper = np.zeros((2, self.ny, self.nx), dtype=np.int32)
        self.hard = np.zeros((2, self.ny, self.nx), dtype=bool)
        # Where a via may not go because another via's DRILL is too close. Separate from
        # `copper` because it must apply to a net's OWN vias too: `forbidden_for()` never
        # forbids a net from its own copper -- correctly, or no branch could join its trunk --
        # but two same-net vias still have to keep their holes apart, and DRC found a pair of
        # RMS_Y vias 0.2154mm apart against a 0.2495mm hole-to-hole rule.
        self.via_keepout = np.zeros((self.ny, self.nx), dtype=bool)
        # Which copper is a THROUGH object -- a via barrel or a drilled pad -- and therefore
        # punches an anti-pad through `In1.Cu`/`In2.Cu`. 2D, not per-layer, because a barrel
        # pierces the whole stack by definition. See `forbidden_via()` for what it is for.
        #
        # NOT derivable from the arrays above. `copper[F_CU] == copper[B_CU]` is the obvious
        # guess and it is wrong twice over: same-net copper coincides on both layers all the
        # time with no barrel joining it, and `build_grid()` stamps NO-NET SMD pads onto both
        # layers too (deliberately -- see its own comment). The only honest discriminator is
        # whether the object has a DRILL, which is exactly the test `mark_hole()` is already
        # gated on, so this is stamped beside it.
        self.pierces = np.zeros((self.ny, self.nx), dtype=bool)

    def cell(self, x_mm: float, y_mm: float) -> tuple[int, int]:
        return (int(round(x_mm / GRID)), int(round(y_mm / GRID)))

    def mm(self, ix: int, iy: int) -> tuple[float, float]:
        return (ix * GRID, iy * GRID)

    def stamp_rect(self, layer: int | None, cx, cy, w, h, value: int) -> None:
        """Mark every cell the rectangle TOUCHES as copper of `value`."""
        x0 = max(int(math.floor((cx - w / 2) / GRID)), 0)
        x1 = min(int(math.ceil((cx + w / 2) / GRID)), self.nx - 1)
        y0 = max(int(math.floor((cy - h / 2) / GRID)), 0)
        y1 = min(int(math.ceil((cy + h / 2) / GRID)), self.ny - 1)
        if x1 < x0 or y1 < y0:
            return
        for l in ((F_CU, B_CU) if layer is None else (layer,)):
            self.copper[l, y0:y1 + 1, x0:x1 + 1] = value

    def block_rect(self, cx, cy, w, h) -> None:
        x0 = max(int(math.floor((cx - w / 2) / GRID)), 0)
        x1 = min(int(math.ceil((cx + w / 2) / GRID)), self.nx - 1)
        y0 = max(int(math.floor((cy - h / 2) / GRID)), 0)
        y1 = min(int(math.ceil((cy + h / 2) / GRID)), self.ny - 1)
        self.hard[:, y0:y1 + 1, x0:x1 + 1] = True

    def stamp_disc(self, layer: int | None, cx, cy, r_mm: float, value: int) -> None:
        r = int(math.ceil(r_mm / GRID))
        ix, iy = self.cell(cx, cy)
        for l in ((F_CU, B_CU) if layer is None else (layer,)):
            for dy in range(-r, r + 1):
                yy = iy + dy
                if not (0 <= yy < self.ny):
                    continue
                dx = int(math.sqrt(max(r * r - dy * dy, 0)))
                x0, x1 = max(ix - dx, 0), min(ix + dx, self.nx - 1)
                if x1 >= x0:
                    self.copper[l, yy, x0:x1 + 1] = value

    def mark_pierce_rect(self, cx, cy, w, h) -> None:
        """Record that this rectangle belongs to a through object (a drilled pad)."""
        x0 = max(int(math.floor((cx - w / 2) / GRID)), 0)
        x1 = min(int(math.ceil((cx + w / 2) / GRID)), self.nx - 1)
        y0 = max(int(math.floor((cy - h / 2) / GRID)), 0)
        y1 = min(int(math.ceil((cy + h / 2) / GRID)), self.ny - 1)
        if x1 < x0 or y1 < y0:
            return
        self.pierces[y0:y1 + 1, x0:x1 + 1] = True

    def mark_pierce_disc(self, cx, cy, r_mm: float) -> None:
        """Record that this disc belongs to a through object (a via barrel's pad)."""
        r = int(math.ceil(r_mm / GRID))
        ix, iy = self.cell(cx, cy)
        for dy in range(-r, r + 1):
            yy = iy + dy
            if not (0 <= yy < self.ny):
                continue
            dx = int(math.sqrt(max(r * r - dy * dy, 0)))
            x0, x1 = max(ix - dx, 0), min(ix + dx, self.nx - 1)
            if x1 >= x0:
                self.pierces[yy, x0:x1 + 1] = True

    def mark_via(self, cx: float, cy: float) -> None:
        """Record a via's hole so no other via -- of any net -- may land too close to it."""
        self.mark_hole(cx, cy, VIA_DRILL)

    def mark_hole(self, cx: float, cy: float, drill: float) -> None:
        """Keep vias away from any drilled hole by the hole-to-hole rule.

        Applies to through-hole PADS as well as vias: a drill is a drill, and the rule does
        not care which kind of object made it.
        """
        r_mm = VIA_DRILL / 2 + drill / 2 + MIN_HOLE_TO_HOLE
        r = int(math.ceil(r_mm / GRID))
        ix, iy = self.cell(cx, cy)
        for dy in range(-r, r + 1):
            yy = iy + dy
            if not (0 <= yy < self.ny):
                continue
            dx = int(math.sqrt(max(r * r - dy * dy, 0)))
            x0, x1 = max(ix - dx, 0), min(ix + dx, self.nx - 1)
            if x1 >= x0:
                self.via_keepout[yy, x0:x1 + 1] = True

    def forbidden_for(self, nid: int, width: float) -> np.ndarray:
        """Cells net `nid` may not put a track CENTRE on, given its track width.

        `copper` already carries every other object's true physical extent, so dilating by
        (clearance + half this track's width) is exactly the rule: any centre outside the
        dilation is at least `CLEARANCE` of bare board away from the nearest foreign copper.
        """
        from scipy import ndimage  # local import: only the router needs scipy

        # No + GRID/2 term here, and its removal is the single change that made the
        # finest-pitch part on this board routable.
        #
        # It was added to chase 279 clearance violations sitting just under the limit
        # (0.1374 mm against 0.15 mm). That diagnosis was wrong: 275 of those 279 involved a
        # VIA, and the real cause was layer changes being checked against the 0.2 mm track
        # mask instead of the 0.6 mm via's -- fixed properly by `forbidden_via`. The extra
        # half-cell was treating a symptom, and it double-counted, because `stamp_rect`
        # already over-covers by up to half a cell on its own.
        #
        # What it cost: the LTC1966's MSOP-8 pads sit on a 0.65 mm pitch, so a trace escaping
        # ALONG its own pad clears the neighbouring pad by 0.200 mm -- comfortable. With the
        # extra term the model left 0.0125 mm of margin, a tenth of a grid cell, which any
        # off-grid placement erases. Ten pads -- every inner pin of all three LTC1966s -- were
        # unroutable ON AN EMPTY BOARD as a result, and no amount of rip-up could ever have
        # fixed them, because nothing was in the way.
        #
        # Measured after removal, worst case against off-grid 0603 and MSOP pads, for 0.2 mm
        # and 0.4 mm tracks and 0.6 mm vias: 0.24-0.27 mm actual against a 0.15 mm rule.
        r = int(math.ceil((CLEARANCE + width / 2) / GRID))
        yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
        disc = (xx * xx + yy * yy) <= r * r
        out = np.empty_like(self.hard)
        for l in (F_CU, B_CU):
            foreign = (self.copper[l] != 0) & (self.copper[l] != nid)
            out[l] = ndimage.binary_dilation(foreign, structure=disc) | self.hard[l]
        return out

    def _clearance_disc(self, width: float) -> "np.ndarray":
        """The structuring element `forbidden_for()` uses, factored out for `forbidden_via()`
        so the two cannot drift apart on the one line that defines the whole model."""
        r = int(math.ceil((CLEARANCE + width / 2) / GRID))
        yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
        return (xx * xx + yy * yy) <= r * r

    def forbidden_via(self, nid: int) -> "np.ndarray":
        """Cells net `nid` may not put a VIA CENTRE on. **Two radii, by what the obstacle is.**

        Task 7 sized the whole via check to `ANTIPAD_D`, on an argument that is correct and is
        about ONE class of obstacle: a foreign via or through-hole pad punches its own anti-pad
        through `In1.Cu`/`In2.Cu`, and two such anti-pads overlapping (or leaving a sliver too
        thin to survive the fill) is a real risk in a dense cluster. The arithmetic is exact and
        is preserved here unchanged --

            VIA_PAD/2 + CLEARANCE + ANTIPAD_D/2  =  0.3 + 0.15 + 0.45  =  0.9mm  =  ANTIPAD_D

        -- which puts the two vias' own ANTIPAD_D/2 anti-pad circles exactly tangent rather
        than overlapping.

        **What that argument does not cover is everything else on the routed layers.** A
        foreign TRACK, or a foreign SMD pad, lives only on `F.Cu`/`B.Cu`. It punches nothing
        through either plane, so there is no anti-pad of its own to keep tangent to, and the
        only constraint against it is ordinary copper-to-copper clearance against the new via's
        real pad -- `CLEARANCE + VIA_PAD/2`, which is what this check used before Task 7.
        Dilating surface copper by `ANTIPAD_D` instead reserves a 0.60mm radius where 0.45mm is
        the actual rule: 33% more room, for a reason that does not apply to it.

        Phase 3 Task 9 measured that this over-constraint is real (it is the difference between
        `+5V5`/`BIAS_Y` routing and not) and the controller ruled it a correctness fix in its
        own right, independent of whether it buys those nets back: a model that reserves space
        on a false premise goes on misleading whoever reads it next.

        So: **`ANTIPAD_D` against copper that pierces the board, `VIA_PAD` against copper that
        does not.** `self.pierces` is the discriminator and is stamped only where a drill
        actually exists -- see its definition for why it cannot be derived from `copper`.
        """
        from scipy import ndimage  # noqa: PLC0415

        wide = self._clearance_disc(ANTIPAD_D)     # foreign vias and through-hole pads
        narrow = self._clearance_disc(VIA_PAD)     # foreign tracks and SMD pads
        out = np.empty_like(self.hard)
        for l in (F_CU, B_CU):
            foreign = (self.copper[l] != 0) & (self.copper[l] != nid)
            out[l] = (ndimage.binary_dilation(foreign & self.pierces, structure=wide)
                      | ndimage.binary_dilation(foreign & ~self.pierces, structure=narrow)
                      | self.hard[l])
        return out


def build_grid(pads: list[Pad], net_ids: dict[str, int], width, height,
               no_via_refs: frozenset = frozenset()) -> Grid:
    """The routing grid for `pads`. `no_via_refs`: parts whose SMD pads no via may enter, in
    every search -- signals, ground drops and repair alike (SEARCH_KEEPS_VIAS_OUT_OF_ESCAPE_FIRST;
    the grid remembers them, so `_rebuild()` keeps them)."""
    g = Grid(width, height)
    g.no_via_refs = frozenset(no_via_refs)
    # + W_POWER/2: the margin is a CLEARANCE requirement on copper, but `hard` blocks cell
    # CENTRES, and a track centred one margin in still puts its edge half a width closer.
    # DRC caught three VBUS_DET tracks sitting 0.40mm from the board edge against a 0.50mm
    # rule -- exactly half a 0.2mm track width short.
    m = int(math.ceil((EDGE_MARGIN + W_POWER / 2) / GRID))
    g.hard[:, :m, :] = True
    g.hard[:, -m:, :] = True
    g.hard[:, :, :m] = True
    g.hard[:, :, -m:] = True
    # A via's pad radius (0.3mm) is larger than the widest track's half-width (0.2mm), so the
    # band that keeps TRACKS legal at the board edge is not wide enough to keep VIAS legal.
    # DRC caught a SW_CHG_INH via over the edge limit once preferred directions changed where
    # vias landed.
    mv = int(math.ceil((EDGE_MARGIN + VIA_PAD / 2) / GRID))
    g.via_keepout[:mv, :] = True
    g.via_keepout[-mv:, :] = True
    g.via_keepout[:, :mv] = True
    g.via_keepout[:, -mv:] = True

    for p in pads:
        # Every drilled pad is a hole, and a via has to keep hole-to-hole distance from it.
        # `via_keepout` originally tracked only vias this router placed, so a via could land
        # 0.2154mm from C31's through-hole drill against a 0.2495mm rule -- latent until
        # preferred-direction routing moved the vias around and DRC found it.
        if p.drill > 0:
            g.mark_hole(p.x, p.y, p.drill)
            # A drill is a drill: plated through-hole pad or unplated mounting hole alike,
            # it goes through In1.Cu/In2.Cu and the zone fill voids around it. The pad's
            # COPPER extent is what the void is sized from, not the drill, so stamp (w, h).
            # Same gate as mark_hole() above, deliberately -- one test, both consequences.
            g.mark_pierce_rect(p.x, p.y, p.w, p.h)
        nid = net_ids.get(p.net, 0) if p.net else 0
        if not nid:
            # No net: an unplated mounting hole, or a pad on a net with nothing to connect
            # (`unconnected-(U3-VTAP-Pad6)` and friends). Both need CLEARANCE, not just a
            # keep-out. Marking them only in `hard` let tracks run right up to the pad edge
            # and touch it -- DRC found 19 `shorting_items` against exactly these nets. They
            # go into `copper` under a sentinel id so `forbidden_for()` dilates them like any
            # other foreign copper, AND stay in `hard` so nothing routes through them.
            g.stamp_rect(None, p.x, p.y, p.w, p.h, NO_NET)
            g.block_rect(p.x, p.y, p.w, p.h)
            continue
        layer = None if p.is_th else (F_CU if "F.Cu" in p.layers else B_CU)
        g.stamp_rect(layer, p.x, p.y, p.w, p.h, nid)
    if g.no_via_refs:
        g.via_keepout |= smd_pad_via_keepout(g, [p for p in pads if p.ref in g.no_via_refs])
    # The chair-bonded holes' copper keep-out (HOLE_COPPER_KEEPOUT_R): no track centre within
    # R + W_POWER/2 (the widest track's edge then stays outside R), no via centre within
    # R + VIA_PAD/2, both plus HOLE_KEEPOUT_ROUTER_MARGIN. `hole_cells` is the track mask on its
    # own, so `_cells_of()` can keep a pad's connection points out of it too.
    g.hole_cells = np.zeros((g.ny, g.nx), dtype=bool)
    yy, xx = np.mgrid[0:g.ny, 0:g.nx]
    for hx, hy, _pads_inside in hole_keepouts(pads):
        d = np.hypot(xx * GRID - hx, yy * GRID - hy)
        g.hole_cells |= d < HOLE_COPPER_KEEPOUT_R + HOLE_KEEPOUT_ROUTER_MARGIN + W_POWER / 2
        g.via_keepout |= d < HOLE_COPPER_KEEPOUT_R + HOLE_KEEPOUT_ROUTER_MARGIN + VIA_PAD / 2
    g.hard |= g.hole_cells[None, :, :]
    return g


def hole_keepouts(pads: list[Pad]) -> list[tuple[float, float, tuple[str, ...]]]:
    """(x, y, refs) for every unplated hole: its centre, and the parts whose OWN pads have
    copper inside HOLE_COPPER_KEEPOUT_R of it (pads are placement's, not the router's, so they
    are reported, not moved). Found by pad type, as npth_cutouts() finds them.

    On this board that list is empty at H2-H4 and is the sensor at H1, by design: U5 sits over
    the captive bolt (gen_shook_pcb.py) and its pads' inner edges are 1.9 mm from the centre.
    Nothing metal can reach them: at H1 no fastener, nut or washer may bear on the top face --
    the bolt threads into the bonded bushing below and "must never be torqued down against the
    PCB's top surface" (enclosure/README.md, "Is clamping the board directly under an LCC's
    solder joints acceptable?") -- so the only metal there is the M2 shank inside the 2.2 mm
    hole (radius 1.0-1.1 mm), 0.8 mm short of the pads, with the hole wall between; the lid's
    clamp pillar that lands round U5 is resin. The bottom face carries no pads."""
    out = []
    for h in pads:
        if not h.npth:
            continue
        inside = sorted({p.ref for p in pads if not p.npth and p.ref != h.ref
                         and _rect_gap(p, h.x, h.y) < HOLE_COPPER_KEEPOUT_R})
        out.append((h.x, h.y, tuple(inside)))
    return sorted(out)


def _rect_gap(p: Pad, x: float, y: float) -> float:
    """Distance from (x, y) to pad `p`'s rectangle (0 inside it) -- conservative for round
    and roundrect pads, as stamp_rect() is."""
    dx = max(abs(x - p.x) - p.w / 2, 0.0)
    dy = max(abs(y - p.y) - p.h / 2, 0.0)
    return math.hypot(dx, dy)


def smd_pad_via_keepout(g: Grid, pads: list[Pad]) -> "np.ndarray":
    """Cells where no via centre may sit: within `VIA_PAD/2` of any SMD pad's copper, its own
    net's included (fab-prep Task 8, kicad-happy VP-001) -- so a via's ring never enters a pad.

    Why that radius and no more: the board's mask aperture is the pad itself
    (`pad_to_mask_clearance 0`), so a ring that stops at the pad edge leaves the 0.3 mm drill
    at least 0.15 mm inside the tent. That is above the 0.13 mm black-mask bridge
    `hardware/shook/fab/fab-dfm.kicad_dru` takes as the binding figure (PCBWay's own is
    0.114), so the tent prints. Own-net copper needs no `CLEARANCE`; another net's is kept
    further off by `forbidden_via()` as always. Grid quantisation adds up to a cell more.

    `forbidden_via()` keeps a via off a FOREIGN pad. Nothing kept one off its OWN pad, and on
    an empty patch of grid the pad itself is the cheapest place to change layer: `_search()`
    and `drop_to_pour()` put 156 via centres inside SMD pads and 45 more over a pad's edge on
    the board `escape_vias_from_smd_pads()` was written for. Through-hole pads are left out:
    their barrel is the joint, and `mark_hole()` already spaces vias from them. Pads are
    taken as their rectangle, as `stamp_rect()` stamps copper -- conservative for round and
    roundrect pads.
    """
    from scipy import ndimage  # noqa: PLC0415 -- only the router needs scipy

    smd = np.zeros((g.ny, g.nx), dtype=bool)
    for p in pads:
        if p.is_th:
            continue
        x0 = max(int(math.floor((p.x - p.w / 2) / GRID)), 0)
        x1 = min(int(math.ceil((p.x + p.w / 2) / GRID)), g.nx - 1)
        y0 = max(int(math.floor((p.y - p.h / 2) / GRID)), 0)
        y1 = min(int(math.ceil((p.y + p.h / 2) / GRID)), g.ny - 1)
        if x1 >= x0 and y1 >= y0:
            smd[y0:y1 + 1, x0:x1 + 1] = True
    if not smd.any():
        return smd
    r = int(math.ceil((VIA_PAD / 2) / GRID))
    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
    return ndimage.binary_dilation(smd, structure=(xx * xx + yy * yy) <= r * r)


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------
class Router:
    def __init__(self, grid: Grid, net_ids: dict[str, int]):
        self.g = grid
        self.net_ids = net_ids
        # Copper this router has actually LAID, kept separate from `grid.occ`.
        #
        # They cannot be the same array, and conflating them was the first bug this router
        # had: `occ` marks every PAD with its net id before routing starts, so "cells
        # carrying net N" includes N's unrouted pads. Seeding A*'s start set from that meant
        # every search began already standing on its own goal, returned a one-cell path, and
        # emitted no segments -- while reporting 78 of 82 nets routed successfully. It took
        # `0 segments` in the summary line to notice, which is exactly the failure mode
        # docs/CHECKPOINT.md closes on: open the output and read it.
        self.routed = np.zeros_like(grid.copper)
        #: Pads only, snapshotted before any track is laid -- see `_rebuild()` for why this
        #: cannot be recovered from `copper` minus `routed` later.
        self.pad_copper = grid.copper.copy()
        self.segments: list[tuple[float, float, float, float, int, float, str]] = []
        self.vias: list[tuple[float, float, str]] = []
        self.failed: list[tuple[str, tuple, tuple]] = []
        self.narrowed: list[tuple[str, str, str]] = []   # power branches that fell back
        #: {net: [(IC supply pin, its capacitor pad)]} -- `bypass_pairs()`; set by
        #: `_route_once()`, read by every `route_net()` (repair included).
        self.bypass: dict[str, list] = {}
        #: {net: islands} laid by `_route_once()`'s pre-pass and not yet joined by
        #: `route_net()`, which takes them (see `route_pairs()`).
        self.islands: dict[str, list] = {}

    # -- A* ---------------------------------------------------------------
    def _search(self, net: str, starts: list[tuple[int, int, int]],
                goals: set[tuple[int, int, int]], forbidden,
                forbidden_via=None) -> list[tuple[int, int, int]] | None:
        """Least-cost path from any start cell to any goal cell. Cells are (layer, ix, iy).

        `forbidden` is this net's clearance mask for its TRACK width; a cell is passable iff
        it is False there. Own-net copper and own pads are never forbidden, so a branch may
        join its own trunk anywhere.

        `forbidden_via` is the separate, larger mask for a VIA, and it is not an optimisation
        -- it is a correctness fix. A via is a 0.6mm pad; a signal track is 0.2mm. Checking a
        layer change against the track mask lets the router drop a via into a gap only wide
        enough for a trace, on both layers at once. That single omission produced **275 of
        279 clearance violations** in a DRC run -- 235 Track-Via, 31 Pad-Via, 9 Via-Via -- and
        was completely invisible from the router's own output, which reported the board
        routed. Only the pairing in the DRC report gave it away: almost every violation had a
        via on one side of it.
        """
        nid = self.net_ids[net]
        nx, ny = self.g.nx, self.g.ny
        goal_xy = {(x, y) for _l, x, y in goals}

        def h(x, y):
            # Manhattan to the nearest goal column/row -- admissible for 4-connected moves.
            return min(abs(x - gx) + abs(y - gy) for gx, gy in goal_xy)

        fvia = forbidden_via
        dist: dict[tuple[int, int, int], int] = {}
        prev: dict[tuple[int, int, int], tuple[int, int, int]] = {}
        pq: list[tuple[int, int, tuple[int, int, int]]] = []
        for s in starts:
            dist[s] = 0
            heapq.heappush(pq, (h(s[1], s[2]), 0, s))
        while pq:
            _f, d, cur = heapq.heappop(pq)
            if d > dist.get(cur, 1 << 30):
                continue
            if cur in goals:
                path = [cur]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return path[::-1]
            l, x, y = cur
            along = 1 if PREFERRED_AXIS[l] == "x" else OFF_DIRECTION_COST
            across = OFF_DIRECTION_COST if PREFERRED_AXIS[l] == "x" else 1
            nbrs = ((l, x + 1, y, along), (l, x - 1, y, along),
                    (l, x, y + 1, across), (l, x, y - 1, across),
                    (1 - l, x, y, VIA_COST))
            for nl, nxx, nyy, cost in nbrs:
                if not (0 <= nxx < nx and 0 <= nyy < ny):
                    continue
                if nl != l:
                    # A layer change means a via, which needs room for its whole pad on BOTH
                    # layers -- not just room for the track that arrives at it.
                    if fvia is None or fvia[0, nyy, nxx] or fvia[1, nyy, nxx]:
                        continue
                    if self.g.via_keepout[nyy, nxx]:
                        continue
                elif forbidden[nl, nyy, nxx]:
                    continue
                nd = d + cost
                key = (nl, nxx, nyy)
                if nd < dist.get(key, 1 << 30):
                    dist[key] = nd
                    prev[key] = cur
                    heapq.heappush(pq, (nd + h(nxx, nyy), nd, key))
        return None

    # -- committing a path -------------------------------------------------
    def _commit(self, net: str, path: list[tuple[int, int, int]], width: float) -> None:
        nid = self.net_ids[net]
        # emit segments, merging collinear runs so the board file carries a handful of long
        # tracks rather than one 0.25mm stub per grid step
        run: list[tuple[int, int, int]] = [path[0]]
        for cell in path[1:]:
            if cell[0] != run[-1][0]:                       # layer change -> via
                self._flush(net, run, width)
                x_mm, y_mm = self.g.mm(run[-1][1], run[-1][2])
                self.vias.append((x_mm, y_mm, net))
                self.g.stamp_disc(None, x_mm, y_mm, VIA_PAD / 2, nid)
                self.g.mark_via(x_mm, y_mm)
                self.g.mark_pierce_disc(x_mm, y_mm, VIA_PAD / 2)
                self.routed[:, run[-1][2], run[-1][1]] = nid
                run = [cell]
            else:
                run.append(cell)
        self._flush(net, run, width)
        # NO STUB HERE, deliberately. A via whose landing run is a single cell -- the normal
        # shape of a pour drop: pad, hop down, done -- once looked like a `via_dangling`
        # violation, and the first fix was to give it a short stub to sit on. That was fixing
        # the symptom of an UNFILLED pour: with the zone actually filled by
        # `hardware/gen/fill_zones.py`, KiCad sees the via land in the plane and via_dangling
        # went to zero on its own. The stubs then became 65 tracks with a free end --
        # `track_dangling` -- i.e. the workaround outlived the problem and became the problem.
        # record the copper actually laid, at its real width -- no halo (see Grid's docstring)
        for l, x, y in path:
            x_mm, y_mm = self.g.mm(x, y)
            self.g.stamp_rect(l, x_mm, y_mm, width, width, nid)
            self.routed[l, y, x] = nid

    def _flush(self, net: str, run: list[tuple[int, int, int]], width: float) -> None:
        if len(run) < 2:
            return
        layer = run[0][0]
        pts = [self.g.mm(x, y) for _l, x, y in run]
        start = 0
        for i in range(1, len(pts)):
            if i == len(pts) - 1 or not _collinear(pts[start], pts[i], pts[i + 1]):
                x1, y1 = pts[start]
                x2, y2 = pts[i]
                if (x1, y1) != (x2, y2):
                    self.segments.append((x1, y1, x2, y2, layer, width, net))
                start = i

    # -- the quiet node's distance, kept by the search ---------------------------
    def _keep_away(self, net: str, width: float):
        """(track mask, via mask) of cells `net` may not use because they come within
        QUIET_NODE_MIN_SEPARATION_MM of the copper it must stay away from on the same layer --
        `QUIET_NODE` from the high-pass nodes (HIGH_PASS_NET_RE), and each high-pass node from
        `QUIET_NODE` -- or None for every other net (the 2026-12-08 reroute).

        Until then the floor was measured on the finished copper and held only because of the
        order the nets happened to route in: the reroute's first closing route put
        `PACK_SENSE` 0.61 mm from `FA_Y` at the Y filter's capacitor (derived from the routed
        board), the test failed, and no ordering knob said why. The search now keeps the
        distance itself, both ways round, so neither net can be laid inside it whichever goes
        first. Radii as `forbidden_for()` builds them: the floor plus half the track (or via
        pad), on copper `stamp_rect()` already over-covers -- so it is conservative."""
        if net == QUIET_NODE:
            others = [i for n, i in self.net_ids.items() if HIGH_PASS_NET_RE.match(n)]
        elif HIGH_PASS_NET_RE.match(net) and QUIET_NODE in self.net_ids:
            others = [self.net_ids[QUIET_NODE]]
        else:
            return None
        from scipy import ndimage

        def disc(radius):
            r = int(math.ceil(radius / GRID))
            yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
            return (xx * xx + yy * yy) <= r * r
        near = np.isin(self.g.copper, others)
        track = np.empty_like(self.g.hard)
        via_l = np.empty_like(self.g.hard)
        for l in (F_CU, B_CU):
            track[l] = ndimage.binary_dilation(
                near[l], structure=disc(QUIET_NODE_MIN_SEPARATION_MM + width / 2))
            via_l[l] = ndimage.binary_dilation(
                near[l], structure=disc(QUIET_NODE_MIN_SEPARATION_MM + VIA_PAD / 2))
        via = np.stack([via_l[F_CU] | via_l[B_CU]] * 2)
        return track, via

    # -- bypass loops first ---------------------------------------------------
    def route_pairs(self, net: str, pairs: list[tuple[Pad, Pad]], width: float) -> list:
        """Join each (IC supply pin, its own capacitor pad) pair of `net` directly, on the
        pin's own layer and WITHOUT A VIA, before anything else of the net is routed (the
        2026-12-08 layout review, W1; see `bypass_pairs()`). Returns the islands this laid:
        [((id(pin), id(cap)), [cells])], for `route_net()` to join to the rest of the net --
        keyed by the Pad objects themselves, because a reference and pad number do not name a
        pad uniquely (a tactile switch has two pad 1s and two pad 2s).

        A pair with no via-free path is left to the ordinary MST rather than failed: the
        connection still gets made, only not first -- the measurement (tests/test_routing.py)
        is what says whether that is good enough."""
        if not pairs:
            return []
        nid = self.net_ids[net]
        forbidden = self.g.forbidden_for(nid, width)
        narrow = None
        islands = []
        for ic_pad, cap_pad in pairs:
            starts = self._cells_of(ic_pad, nid)
            goals = set(self._cells_of(cap_pad, nid))
            if not starts or not goals:
                continue
            # forbidden_via=None: `_search()` takes no layer change at all.
            path = self._search(net, starts, goals, forbidden, None)
            used = width
            if path is None and width > W_SIGNAL:
                if narrow is None:
                    narrow = self.g.forbidden_for(nid, W_SIGNAL)
                path = self._search(net, starts, goals, narrow, None)
                used = W_SIGNAL
            if path is None:
                continue
            self._commit(net, path, used)
            if used != width:
                self.narrowed.append((net, cap_pad.ref, cap_pad.num))
            islands.append(((id(ic_pad), id(cap_pad)), path))
        return islands

    # -- one net -----------------------------------------------------------
    def route_net(self, net: str, pads: list[Pad], width: float) -> None:
        """Connect every pad of `net` by routing MST-style: repeatedly join the nearest
        not-yet-connected pad to the growing connected set. Routing to the whole existing
        copper of the net (not just to one pad) is what lets later branches tap the trunk.

        Bypass loops first (the 2026-12-08 layout review, W1). Minimising total length is what
        a nearest-pad MST does, and it is the wrong objective for a decoupling capacitor: on
        067a328 U8's VDD bypass, 2.3 mm from its pin, was reached 12.6 mm round through three
        vias because the cap had already joined the trunk from another side. So a net's
        `bypass_pairs()` are laid first (`route_pairs()`, or the pre-pass in `_route_once()`),
        and the MST then treats each pair as one island: it is joined to the rest as a whole,
        and never confused with the connected set -- tapping an island's copper is not
        reaching the trunk."""
        if len(pads) < 2:
            return
        islands = self.islands.pop(net, None)
        if islands is None:
            islands = self.route_pairs(net, self.bypass.get(net, []),
                                       width) if self.bypass.get(net) else []
        if not islands:
            self._route_tree(net, pads, width)
            return
        self._route_tree_with_islands(net, pads, width, islands)

    def _route_tree(self, net: str, pads: list[Pad], width: float) -> None:
        """The MST of `route_net()` for a net with no bypass islands -- unchanged since before
        the islands, so a net without a pair routes exactly as it always did."""
        nid = self.net_ids[net]
        # One clearance mask per net: other nets' copper does not change while this net routes,
        # and this net's own new copper is never forbidden to it, so recomputing per connection
        # would give the same answer at ~200x the cost.
        forbidden = self.g.forbidden_for(nid, width)
        # Two radii, by what the obstacle is: ANTIPAD_D against foreign copper that pierces
        # the planes, VIA_PAD against foreign copper that does not. See `forbidden_via()`.
        forb_via = self.g.forbidden_via(nid)
        away = self._keep_away(net, width)
        if away is not None:
            forbidden = forbidden | away[0]
            forb_via = forb_via | away[1]
        narrow = None  # lazily built only if a wide branch fails
        connected = [pads[0]]
        remaining = pads[1:]
        while remaining:
            # nearest remaining pad to anything already connected
            best_i, best_d = 0, float("inf")
            for i, p in enumerate(remaining):
                d = min((p.x - q.x) ** 2 + (p.y - q.y) ** 2 for q in connected)
                if d < best_d:
                    best_i, best_d = i, d
            target = remaining.pop(best_i)
            goals = self._cells_of(target, nid)
            starts = [c for p in connected for c in self._cells_of(p, nid)]
            starts += self._cells_of_existing(nid)
            if not starts or not goals:
                self.failed.append((net, (target.ref, target.num), ("no-access",)))
                connected.append(target)
                continue
            path = self._search(net, starts, set(goals), forbidden, forb_via)
            used_width = width
            if path is None and width > W_SIGNAL:
                # Narrow-width fallback. The wide class exists for IR drop, and this board
                # draws 6-10mA total (spec 5.1) -- a 0.2mm trace carries that with absurd
                # margin. Refusing to narrow a single blocked branch and leaving the net
                # UNCONNECTED instead is strictly worse electrically than a thinner trace,
                # which is the trade the first version of this router silently made.
                if narrow is None:
                    narrow = self.g.forbidden_for(nid, W_SIGNAL)
                    if away is not None:
                        narrow = narrow | self._keep_away(net, W_SIGNAL)[0]
                path = self._search(net, starts, set(goals), narrow, forb_via)
                used_width = W_SIGNAL
            if path is None:
                self.failed.append((net, (connected[0].ref, connected[0].num),
                                    (target.ref, target.num)))
            else:
                self._commit(net, path, used_width)
                if used_width != width:
                    self.narrowed.append((net, target.ref, target.num))
            connected.append(target)

    def _route_tree_with_islands(self, net: str, pads: list[Pad], width: float,
                                 islands: list) -> None:
        """`_route_tree()` for a net whose bypass pairs are already laid. The same MST --
        nearest pad to the connected set, by pad centres, ties to the earlier pad -- over
        COMPONENTS: a pad alone, or a pair with the copper between. The connected set's starts
        are its pads and the copper laid for it, never an island's; a target's goals are all
        of its component's pads and copper."""
        nid = self.net_ids[net]
        forbidden = self.g.forbidden_for(nid, width)
        forb_via = self.g.forbidden_via(nid)
        away = self._keep_away(net, width)
        if away is not None:
            forbidden = forbidden | away[0]
            forb_via = forb_via | away[1]
        narrow = None

        def key(p):
            return id(p)   # not (ref, num): see route_pairs()
        comp = {key(p): i for i, p in enumerate(pads)}
        cells: dict[int, list] = defaultdict(list)
        island_cells = set()
        for (ka, kb), path in islands:
            island_cells.update(path)
            if ka not in comp or kb not in comp:
                continue
            ca, cb = comp[ka], comp[kb]
            if ca != cb:
                for k, c in comp.items():
                    if c == cb:
                        comp[k] = ca
                cells[ca] += cells.pop(cb, [])
            cells[ca] += path
        root = comp[key(pads[0])]
        # Copper of this net laid before this call and not part of an island (none on a
        # fresh route) belongs to the connected set, as in `_route_tree()`.
        cells[root] += [c for c in self._cells_of_existing(nid) if c not in island_cells]

        def merge(c):
            for k, v in comp.items():
                if v == c:
                    comp[k] = root
            cells[root] += cells.pop(c, [])

        while True:
            connected = [p for p in pads if comp[key(p)] == root]
            remaining = [p for p in pads if comp[key(p)] != root]
            if not remaining:
                break
            best_i, best_d = 0, float("inf")
            for i, p in enumerate(remaining):
                d = min((p.x - q.x) ** 2 + (p.y - q.y) ** 2 for q in connected)
                if d < best_d:
                    best_i, best_d = i, d
            target = remaining[best_i]
            tc = comp[key(target)]
            goals = [c for p in pads if comp[key(p)] == tc for c in self._cells_of(p, nid)]
            goals += cells.get(tc, [])
            starts = [c for p in connected for c in self._cells_of(p, nid)]
            run = cells.get(root, [])
            if len(run) > 4000:   # the same cap `_cells_of_existing()` applies
                run = run[::len(run) // 4000 + 1]
            starts += run
            if not starts or not goals:
                self.failed.append((net, (target.ref, target.num), ("no-access",)))
                merge(tc)
                continue
            path = self._search(net, starts, set(goals), forbidden, forb_via)
            used_width = width
            if path is None and width > W_SIGNAL:
                if narrow is None:
                    narrow = self.g.forbidden_for(nid, W_SIGNAL)
                    if away is not None:
                        narrow = narrow | self._keep_away(net, W_SIGNAL)[0]
                path = self._search(net, starts, set(goals), narrow, forb_via)
                used_width = W_SIGNAL
            if path is None:
                self.failed.append((net, (connected[0].ref, connected[0].num),
                                    (target.ref, target.num)))
            else:
                self._commit(net, path, used_width)
                cells[root] += path
                if used_width != width:
                    self.narrowed.append((net, target.ref, target.num))
            merge(tc)

    # -- rip-up support ----------------------------------------------------
    def blockers_on_ideal_path(self, net: str, pa: Pad, pb: Pad, limit: int) -> list[str]:
        """Which nets are ACTUALLY in the way between two pads.

        Route the connection as if no other net's TRACKS existed -- only the board edge and
        everyone's pads, which are immovable -- and see whose copper sits on the resulting
        path. Those nets are the ones worth ripping out.

        This replaced a bounding-box heuristic that picked whichever nets had the most
        segments in the rectangle between the endpoints. That worked once and then stalled
        completely: it is deterministic and it was choosing the same wrong nets every round,
        so repair round 2 fixed nothing at all. Asking the router itself where it WANTS to go
        finds the obstruction rather than guessing at it.
        """
        nid = self.net_ids[net]
        # Permissive mask: pads and hard keep-outs only. `copper` holds pads AND tracks, so
        # subtract this net's own and every other net's TRACK cells from the foreign set by
        # rebuilding the obstacle from `routed` rather than from `copper`.
        from scipy import ndimage  # noqa: PLC0415

        r = int(math.ceil((CLEARANCE + W_SIGNAL / 2 + GRID / 2) / GRID))
        yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
        disc = (xx * xx + yy * yy) <= r * r
        permissive = np.empty_like(self.g.hard)
        for l in (F_CU, B_CU):
            pads_only = (self.pad_copper[l] != 0) & (self.pad_copper[l] != nid)
            permissive[l] = ndimage.binary_dilation(pads_only, structure=disc) | self.g.hard[l]

        starts = self._cells_of(pa, nid)
        goals = set(self._cells_of(pb, nid))
        if not starts or not goals:
            return []
        path = self._search(net, starts, goals, permissive, permissive)
        if path is None:
            # No route even ignoring every track: the obstruction is pads or the board edge,
            # and ripping nets out cannot help. Distinct from "found nothing in the way".
            return []

        # Attribute against `copper`, NOT `routed`. `routed` holds each track's centre line
        # only; the ideal path crosses other nets' copper constantly but almost never lands
        # exactly on a centre-line cell, so attributing from `routed` found blockers for zero
        # of every failure sampled. `copper` is stamped at real track width, which is what
        # "in the way" actually means -- minus pads, which are immovable and not rippable.
        counts: dict[str, int] = {}
        by_id = {v: k for k, v in self.net_ids.items()}
        for l, x, y in path:
            other = int(self.g.copper[l, y, x])
            if other and other != nid and self.pad_copper[l, y, x] == 0:
                name = by_id.get(other)
                if name:
                    counts[name] = counts.get(name, 0) + 1
        return [n for n, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:limit]]

    def _cells_of(self, pad: Pad, nid: int) -> list[tuple[int, int, int]]:
        """Grid cells inside a pad that this net may occupy -- its connection points."""
        out = []
        layers = (F_CU, B_CU) if pad.is_th else ((F_CU,) if "F.Cu" in pad.layers else (B_CU,))
        # Only cells whose CENTRE lies on the pad's REAL COPPER. `copper` is stamped with the
        # touching rule, so it also marks cells whose centre is just OUTSIDE the pad -- and a
        # path starting on one of those emits a track that begins in bare board next to the
        # pad instead of on it. KiCad then reports exactly what is happening: "Track [NET] on
        # F.Cu, length 0.1250 mm" unconnected to "Pad 10 [NET] of U5". The track is real, the
        # net is right, and it touches nothing. That accounted for most of 104 unconnected
        # items, and it is invisible without a DRC run -- the router believed it had connected
        # them, because on the grid it had.
        #
        # `pad.contains()`, NOT the bounding box. The first fix for the above tested the pad
        # RECTANGLE, which is correct for a rect pad and wrong for a round one: `size` is a
        # bounding box, and a circle fills only 79% of it. Routing to a corner reproduced the
        # very defect this comment describes, on 26 pads -- every through-hole part on the
        # board -- and it survived a full DRC-checked routing run because the failure mode is
        # identical and the earlier fix looked like it already covered it.
        x0, x1 = pad.x - pad.w / 2, pad.x + pad.w / 2
        y0, y1 = pad.y - pad.h / 2, pad.y + pad.h / 2
        ix0, ix1 = int(math.ceil(x0 / GRID)), int(math.floor(x1 / GRID))
        iy0, iy1 = int(math.ceil(y0 / GRID)), int(math.floor(y1 / GRID))
        cx, cy = self.g.cell(pad.x, pad.y)
        # Not inside a chair-bonded hole's keep-out either (HOLE_COPPER_KEEPOUT_R): a track that
        # starts on a pad cell there starts inside the rule area. The sensor's pads round H1
        # reach 3.7 mm out, so each keeps cells outside it.
        hole = getattr(self.g, "hole_cells", None)
        for l in layers:
            found = False
            for x in range(max(ix0, 0), min(ix1, self.g.nx - 1) + 1):
                for y in range(max(iy0, 0), min(iy1, self.g.ny - 1) + 1):
                    if hole is not None and hole[y, x]:
                        continue
                    if self.g.copper[l, y, x] == nid and pad.contains(*self.g.mm(x, y)):
                        out.append((l, x, y))
                        found = True
            if (not found and 0 <= cx < self.g.nx and 0 <= cy < self.g.ny
                    and not (hole is not None and hole[cy, cx])):
                # Pad smaller than one grid cell in some direction: the cell nearest its
                # centre is the best available and is inside it by construction.
                out.append((l, cx, cy))
        return out

    def _cells_of_existing(self, nid: int) -> list[tuple[int, int, int]]:
        """Every cell of copper ALREADY LAID for this net, so a new branch can tap the trunk
        anywhere along it rather than only at a pad. Reads `self.routed`, never `grid.occ` --
        see `__init__` for why that distinction is load-bearing.

        Capped: a huge start set slows A* without helping, and the connected pads' own cells
        are in the frontier regardless."""
        ls, ys, xs = np.nonzero(self.routed == nid)
        if len(xs) > 4000:
            step = len(xs) // 4000 + 1
            ls, ys, xs = ls[::step], ys[::step], xs[::step]
        return [(int(l), int(x), int(y)) for l, x, y in zip(ls, xs, ys)]


    # -- pour nets ---------------------------------------------------------
    def drop_to_pour(self, net: str, pads: list[Pad], reach_mm: float = 3.0,
                     keepout: "np.ndarray | None" = None) -> dict:
        """Connect every pad of a poured net down to a via that reaches the ground planes.

        Through-hole pads already have copper on every layer they pass through, `In1.Cu` and
        `In2.Cu` included, so nothing is emitted for them. Surface-mount pads on F.Cu each get
        a short stub and one via down to B.Cu.

        CORRECTED (post-Task-6/7 review): this used to say "B.Cu ... so the pour reaches
        them" -- true on two layers, false on four. Task 6 moved the pour to `In1.Cu`/
        `In2.Cu`; `B.Cu` is now an ordinary routed signal layer. This still works, though:
        this router's grid only ever models `F_CU`/`B_CU` (spec Sec.5.1 -- the inner planes
        are poured, not searched), and every via it places is a through via
        (`render_vias()`: `(layers "F.Cu" "B.Cu")`, spanning everything between). So
        targeting `B.Cu` as this via's landing layer is just this model's way of forcing
        exactly one layer change -- the resulting via reaches both real ground planes the
        moment it exists, regardless of which layer the search called its goal.

        `reach_mm` bounds how far a stub may wander looking for room for a via; a pad that
        cannot place one within that radius is reported rather than quietly skipped, because
        a ground pad with no via to the planes is a real open circuit and is exactly the kind
        of thing a pour makes invisible -- the board LOOKS connected in every rendering.

        `keepout` (fab-prep Task 8b): cells where this drop may not put a via centre, on top of
        everything else -- `smd_pad_via_keepout()` of the pads that must not carry one.
        `_route_once()` passes the sensor's (`ESCAPE_FIRST_FOOTPRINTS`), because its middle
        ground pin is walled in by its own `+3V0REF` loop once the signals are down, and the
        escape pass that runs after them then has nowhere to take its via.
        """
        nid = self.net_ids[net]
        forbidden = self.g.forbidden_for(nid, W_SIGNAL)
        # Two radii, by what the obstacle is: ANTIPAD_D against foreign copper that pierces
        # the planes, VIA_PAD against foreign copper that does not. See `forbidden_via()`.
        base_via = self.g.forbidden_via(nid)
        # `keepout` goes into the search's own via mask, not just the goals: a path may change
        # layer anywhere, and the via it puts there must keep out of these pads too. Where no
        # site outside them is reachable, the drop falls back to the unconstrained mask -- a
        # via in a pad is a fab question; no via at all is an open ground.
        masks = ([base_via | keepout[None, :, :], base_via] if keepout is not None
                 else [base_via])
        stats = {"tht_direct": 0, "vias": 0, "failed": []}
        r_cells = int(reach_mm / GRID)
        for pad in pads:
            if pad.is_th:
                stats["tht_direct"] += 1
                continue
            starts = self._cells_of(pad, nid)
            if not starts:
                stats["failed"].append(f"{pad.ref}.{pad.num}")
                continue
            cx, cy = self.g.cell(pad.x, pad.y)
            path = None
            for forb_via in masks:
                goals = set()
                for dx in range(-r_cells, r_cells + 1):
                    for dy in range(-r_cells, r_cells + 1):
                        x, y = cx + dx, cy + dy
                        if not (0 <= x < self.g.nx and 0 <= y < self.g.ny):
                            continue
                        if dx * dx + dy * dy > r_cells * r_cells:
                            continue
                        # a via needs room on BOTH layers
                        if (not forb_via[F_CU, y, x] and not forb_via[B_CU, y, x]
                                and not self.g.via_keepout[y, x]):
                            goals.add((B_CU, x, y))
                        # ...or join ground copper this net already has on the TOP layer,
                        # which reaches the plane through a via already paid for. Giving
                        # every ground pad its own via cost 71 of them, and a via needs a
                        # 0.45mm clear radius once its real clearance is enforced -- that
                        # consumed enough board to leave 20 nets unroutable. Neighbouring
                        # ground pads sharing one drop is both cheaper and what a person
                        # would draw.
                        if self.routed[F_CU, y, x] == nid:
                            goals.add((F_CU, x, y))
                if goals:
                    path = self._search(net, starts, goals, forbidden, forb_via)
                if path is not None:
                    break
            if path is None:
                stats["failed"].append(f"{pad.ref}.{pad.num}")
                continue
            self._commit(net, path, W_SIGNAL)
            stats["vias"] += 1
        return stats

    def pour_components(self, nid: int) -> "np.ndarray":
        """Label the connected free regions of `B.Cu` specifically. See `repair_pour_islands()`,
        its only caller, for what that now means and does not mean.

        CORRECTED (post-Task-6/7 review): this used to call `B.Cu` "the pour" and this method
        the thing that labels the fragments it is cut into. Task 6 moved the pour to
        `In1.Cu`/`In2.Cu`, which this router never models (spec Sec.5.1). `B.Cu` is now an
        ordinary routed signal layer, so what this labels is how fragmented B.Cu's OTHER
        signal routing happens to leave it -- a fact about that congestion, not about AGND's
        own connectivity.
        """
        from scipy import ndimage

        free = ~self.g.forbidden_for(nid, W_SIGNAL)[B_CU]
        labels, _n = ndimage.label(free)
        return labels

    def repair_pour_islands(self, net: str, pads: list[Pad], reach_mm: float = 6.0) -> dict:
        """Re-drop any ground via whose B.Cu neighbourhood is no longer part of B.Cu's
        largest connected free region, per `pour_components()`.

        THE ORDERING THAT CAUSES `drop_to_pour()` TO RUN BEFORE THE SIGNALS IS DELIBERATE AND
        STAYS, for a reason unrelated to this function: a ground via needs its own spot on
        BOTH layers, and by the time every signal is routed the bottom layer under a
        fine-pitch pin is already spoken for -- five AGND pads had no path to place a via at
        all when drops went last, on the 2-layer board. Dropping first avoids that failure.
        This function's own job is different: it reacts to whatever the signal routing that
        follows does to B.Cu's free space.

        INVESTIGATED, NOT JUST RE-WORDED (post-Task-6/7 review). On two layers that reaction
        was protecting something real: AGND's own pour lived on B.Cu, and signal tracks
        routed across B.Cu genuinely cut it into disconnected fragments, stranding a via that
        was fine when it was placed (this docstring used to describe exactly that). On four
        layers AGND's pour is `In1.Cu`/`In2.Cu` (Task 6) -- planes this router never
        signal-routes onto at all (spec Sec.5.1). Nothing ever cuts THOSE, so a via
        `drop_to_pour()` places reaches the real ground planes UNCONDITIONALLY the moment it
        exists, regardless of what B.Cu looks like afterward.

        This function still FIRES, though -- reproduced directly: place a via, then stamp
        foreign copper on B.Cu around it (simulating later signal routing); `pour_components()`
        correctly reports it stranded from B.Cu's main free region, and this function spends a
        second via and track re-dropping it, exactly as designed. What has changed is that
        "designed to do" no longer means "fixes a real open circuit": what it now reacts to is
        ordinary B.Cu signal-routing congestion from OTHER nets, uncorrelated with AGND's actual
        connectivity, and "repairing" it spends real routing budget -- a via, a track, board
        area -- for zero electrical benefit whenever it fires.

        RULED ON, Phase 3 Task 9: **this pass is gated off.** `REPAIR_POUR_ISLANDS` (near
        `POUR_NETS`) is `False`, and carries the reasoning plus the experiment that tested
        it rather than assuming it. The function is kept, not deleted, so restoring the old
        behaviour is one constant. Note that `drop_to_pour()`'s own reasoning above for
        running before the signals still independently justifies that ordering -- this
        function riding on top of it does not, and the gate does not disturb it.
        """
        labels = self.pour_components(self.net_ids[net])
        sizes = np.bincount(labels.ravel())
        sizes[0] = 0
        main = int(sizes.argmax())
        stats = {"checked": 0, "stranded": [], "repaired": [], "failed": []}

        nid = self.net_ids[net]
        forbidden = self.g.forbidden_for(nid, W_SIGNAL)
        # Two radii, by what the obstacle is: ANTIPAD_D against foreign copper that pierces
        # the planes, VIA_PAD against foreign copper that does not. See `forbidden_via()`.
        forb_via = self.g.forbidden_via(nid)
        r_cells = int(reach_mm / GRID)
        for pad in pads:
            if pad.is_th:
                continue
            stats["checked"] += 1
            # Is any B.Cu copper this pad reaches on the MAIN body?
            cx, cy = self.g.cell(pad.x, pad.y)
            mine = [(x, y) for (l, x, y) in self._cells_of_existing(nid)
                    if l == B_CU and abs(x - cx) <= r_cells and abs(y - cy) <= r_cells]
            if any(labels[y, x] == main for x, y in mine):
                continue
            stats["stranded"].append(f"{pad.ref}.{pad.num}")
            starts = self._cells_of(pad, nid)
            goals = set()
            for dx in range(-r_cells, r_cells + 1):
                for dy in range(-r_cells, r_cells + 1):
                    x, y = cx + dx, cy + dy
                    if not (0 <= x < self.g.nx and 0 <= y < self.g.ny):
                        continue
                    if dx * dx + dy * dy > r_cells * r_cells:
                        continue
                    # Only the main body counts now -- that is the whole point of this pass.
                    if (labels[y, x] == main and not forb_via[F_CU, y, x]
                            and not forb_via[B_CU, y, x] and not self.g.via_keepout[y, x]):
                        goals.add((B_CU, x, y))
            if not starts or not goals:
                stats["failed"].append(f"{pad.ref}.{pad.num}")
                continue
            path = self._search(net, starts, goals, forbidden, forb_via)
            if path is None:
                stats["failed"].append(f"{pad.ref}.{pad.num}")
                continue
            self._commit(net, path, W_SIGNAL)
            stats["repaired"].append(f"{pad.ref}.{pad.num}")
        return stats


def _collinear(a, b, c) -> bool:
    return abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < 1e-9


# ---------------------------------------------------------------------------
# Emitting copper
# ---------------------------------------------------------------------------
def _f(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def _unique_copper(items, key_of, what: str) -> list:
    """Drop exact-duplicate copper, keep first-seen order, and refuse two DIFFERENT items
    that format to the same UUID key (i.e. differ only below `_f()`'s precision).

    The UUID is a hash of the key (kicad_pcb.uid), so a repeated key is a repeated UUID, and
    pcbnew keeps a duplicate KIID and saves the pair in an order that varies between saves --
    measured by the post-Task-9 review. An exact duplicate is the same copper twice; dropping
    it changes nothing electrical. Two distinct items behind one key is a real ambiguity and
    fails loudly instead.
    """
    seen: dict[str, object] = {}
    out = []
    for it in items:
        k = key_of(it)
        if k in seen:
            assert seen[k] == it, f"two different {what}s share UUID key {k!r}: {seen[k]} vs {it}"
            continue
        seen[k] = it
        out.append(it)
    return out


def _seg_key(s) -> str:
    x1, y1, x2, y2, layer, width, net = s
    return f"seg:{net}:{layer}:{_f(width)}:{_f(x1)}:{_f(y1)}:{_f(x2)}:{_f(y2)}"


def _via_key(v) -> str:
    x, y, net = v
    return f"via:{net}:{_f(x)}:{_f(y)}"


def render_segments(segments, net_codes) -> str:
    out = []
    for seg in _unique_copper(segments, _seg_key, "segment"):
        x1, y1, x2, y2, layer, width, net = seg
        out.append(
            f"\t(segment\n"
            f"\t\t(start {_f(x1)} {_f(y1)})\n"
            f"\t\t(end {_f(x2)} {_f(y2)})\n"
            f"\t\t(width {_f(width)})\n"
            f'\t\t(layer "{LAYER_NAME[layer]}")\n'
            f"\t\t(net {net_codes[net]})\n"
            f'\t\t(uuid "{uid(_seg_key(seg))}")\n'
            f"\t)"
        )
    return "\n".join(out)


def render_vias(vias, net_codes) -> str:
    out = []
    for via in _unique_copper(vias, _via_key, "via"):
        x, y, net = via
        out.append(
            f"\t(via\n"
            f"\t\t(at {_f(x)} {_f(y)})\n"
            f"\t\t(size {_f(VIA_PAD)})\n"
            f"\t\t(drill {_f(VIA_DRILL)})\n"
            f'\t\t(layers "F.Cu" "B.Cu")\n'
            f"\t\t(net {net_codes[net]})\n"
            f'\t\t(uuid "{uid(_via_key(via))}")\n'
            f"\t)"
        )
    return "\n".join(out)


def npth_cutouts(pads) -> list[tuple[float, float, float]]:
    """(x, y, radius) of the plane cutout round every unplated hole: its drill radius plus
    NPTH_PLANE_CLEARANCE. Found by pad type, not by designator."""
    return sorted((p.x, p.y, p.drill / 2 + NPTH_PLANE_CLEARANCE) for p in pads if p.npth)


def render_ground_planes(width, height, net_codes, net="AGND", cutouts=()) -> str:
    """AGND ground planes on In1.Cu and In2.Cu, covering the board inside the edge margin.

    Spec Sec.2.3's stackup is Sig/GND/GND/Sig (established by Task 5): `F.Cu` and `B.Cu` are
    both routed signal layers now, and the two inner layers are ground. TWO zones, not one,
    because each signal layer needs its own adjacent reference plane -- `In1.Cu` is F.Cu's,
    `In2.Cu` is B.Cu's -- and pouring only one would leave the other signal layer
    unreferenced, which is SU-001, the finding this 4-layer move exists to clear (spec
    Sec.5.4: "GP-001 (x41) and SU-001 clear structurally -- every signal on either outer
    layer references an unbroken plane at a known distance").

    ONE net, not two domains, on BOTH planes: this board has a single ground (spec's
    floating, battery-only scheme), and `gen_shook_power.py` calls the AGND/DGND split
    `wl-sync` runs explicitly unnecessary here. Splitting it would invent a return-path
    discontinuity under the one high-impedance analog node this design cares about.

    **Emitted UNFILLED, same as the 2-layer board's single pour.** KiCad computes fill
    polygons when the board is opened (or on `Edit > Fill All Zones`), and this generator
    does not attempt to reproduce that computation -- a hand-rolled polygon boolean is
    exactly the kind of thing that silently produces slightly-wrong copper.

    **That makes the fill MANDATORY, not optional: on this board the planes ARE AGND's
    connectivity.** AGND is in `POUR_NETS`, so it is not routed with tracks: each SMD ground
    pad gets a short stub and a via (`drop_to_pour()`), and through-hole ground pads reach
    the planes directly. Without a filled plane those pads connect to nothing. (An earlier
    version of this docstring said every net "AGND included" was tracked and the board was
    complete without the pours; that was never true of this router, and believing it would
    plot gerbers with every SMD ground pad open.) `fill_zones.py` fills both planes with
    KiCad's own filler, and DRC is only meaningful on the filled board.

    `cutouts`: (x, y, radius) circles -- npth_cutouts() -- each written as a HOLE in both
    planes' outline: a zone's first `(polygon ...)` is its outline and every later one a hole
    in it (KiCad's own format; the filled board shows the copper gone). A hole inside the
    outline leaves each plane one polygon (tests/test_routing.py).
    """
    m = EDGE_MARGIN
    pts = [(m, m), (width - m, m), (width - m, height - m), (m, height - m)]
    xy = "\n".join(f"\t\t\t\t\t(xy {_f(x)} {_f(y)})" for x, y in pts)
    n = NPTH_CUTOUT_SIDES
    holes = ""
    for cx, cy, r in cutouts:
        rc = r / math.cos(math.pi / n)   # circumscribed: every edge is at least r out
        ring = "\n".join(
            f"\t\t\t\t\t(xy {_f(cx + rc * math.cos(2 * math.pi * (k + 0.5) / n))} "
            f"{_f(cy + rc * math.sin(2 * math.pi * (k + 0.5) / n))})" for k in range(n))
        holes += f"\t\t(polygon\n\t\t\t(pts\n{ring}\n\t\t\t)\n\t\t)\n"

    def _zone(layer: str) -> str:
        return (
            f"\t(zone\n"
            f"\t\t(net {net_codes[net]})\n"
            f'\t\t(net_name "{net}")\n'
            f'\t\t(layers "{layer}")\n'
            f'\t\t(uuid "{uid(f"zone:{net}:{layer}")}")\n'
            f'\t\t(name "AGND pour ({layer})")\n'
            f"\t\t(hatch edge 0.5)\n"
            f"\t\t(connect_pads\n\t\t\t(clearance {_f(CLEARANCE)})\n\t\t)\n"
            f"\t\t(min_thickness 0.25)\n"
            f"\t\t(filled_areas_thickness no)\n"
            f"\t\t(fill\n"
            f"\t\t\t(thermal_gap 0.5)\n"
            f"\t\t\t(thermal_bridge_width 0.5)\n"
            f"\t\t)\n"
            f"\t\t(polygon\n\t\t\t(pts\n{xy}\n\t\t\t)\n\t\t)\n"
            f"{holes}"
            f"\t)"
        )

    # Same fill parameters (hatch, connect_pads clearance, min_thickness, thermal_gap,
    # thermal_bridge_width) and the same EDGE_MARGIN inset as the 2-layer board's single
    # pour, on both inner layers -- so each plane matches the pour this board's copper was
    # originally verified against.
    return "\n".join(_zone(layer) for layer in ("In1.Cu", "In2.Cu"))


def render_hole_keepouts(holes) -> str:
    """One KiCad rule area (keep-out zone) per chair-bonded hole, on `F.Cu` and `B.Cu`, a
    NPTH_CUTOUT_SIDES-gon circumscribed on HOLE_COPPER_KEEPOUT_R: tracks, vias and copper pour
    not allowed, so the board's own DRC enforces what the router's grid already keeps out
    (`build_grid()`). Pads and footprints are ALLOWED, measured rather than assumed: with
    `(pads not_allowed)` KiCad 10.0.5's DRC reports the hole's own NPTH pad as an item not
    allowed in its own keep-out (`items_not_allowed`, "NPTH pad of H2"), and the sensor's
    pads round H1 are placement's by design (`hole_keepouts()`). Pads are placement's, so
    placement answers for them: tests/test_routing.py measures every pad's copper against
    HOLE_COPPER_KEEPOUT_R, with the sensor's round H1 the one named exception.

    `holes`: one entry per unplated hole whose first two fields are its centre --
    `npth_cutouts()`'s (x, y, r), as `inject_copper()` passes it, or `hole_keepouts()`'s.
    Named by position, never by designator."""
    n = NPTH_CUTOUT_SIDES
    # Circumscribed, so every edge is at least the radius from the centre -- plus 0.1 um,
    # because `_f()` writes 4 decimals: without it the rounded corners put two edges of the
    # (78, 52) polygon at 2.49998 mm (derived from the written file).
    rc = (HOLE_COPPER_KEEPOUT_R + 1e-4) / math.cos(math.pi / n)
    zones = []
    for cx, cy, *_rest in holes:
        ring = "\n".join(
            f"\t\t\t\t(xy {_f(cx + rc * math.cos(2 * math.pi * (k + 0.5) / n))} "
            f"{_f(cy + rc * math.sin(2 * math.pi * (k + 0.5) / n))})" for k in range(n))
        zones.append(
            f"\t(zone\n"
            f"\t\t(net 0)\n"
            f'\t\t(net_name "")\n'
            f'\t\t(layers "F.Cu" "B.Cu")\n'
            f'\t\t(uuid "{uid(f"hole-keepout:{_f(cx)}:{_f(cy)}")}")\n'
            f'\t\t(name "chair-bonded hole keep-out ({_f(cx)}, {_f(cy)})")\n'
            f"\t\t(hatch edge 0.5)\n"
            f"\t\t(connect_pads\n\t\t\t(clearance 0)\n\t\t)\n"
            f"\t\t(min_thickness 0.25)\n"
            f"\t\t(filled_areas_thickness no)\n"
            f"\t\t(keepout\n"
            f"\t\t\t(tracks not_allowed)\n"
            f"\t\t\t(vias not_allowed)\n"
            f"\t\t\t(pads allowed)\n"
            f"\t\t\t(copperpour not_allowed)\n"
            f"\t\t\t(footprints allowed)\n"
            f"\t\t)\n"
            f"\t\t(fill\n\t\t\t(thermal_gap 0.5)\n\t\t\t(thermal_bridge_width 0.5)\n\t\t)\n"
            f"\t\t(polygon\n\t\t\t(pts\n{ring}\n\t\t\t)\n\t\t)\n"
            f"\t)")
    return "\n".join(zones)


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------
def switching_net_extent(segments, vias, pads_by_net) -> dict[str, tuple[float, float]]:
    """(cluster bbox diagonal, routed copper bbox diagonal) per switching net."""
    out = {}
    for net in SWITCHING_NETS:
        pads = pads_by_net.get(net, [])
        if not pads:
            continue
        px = [p.x for p in pads]
        py = [p.y for p in pads]
        cluster = math.dist((min(px), min(py)), (max(px), max(py)))
        xs, ys = list(px), list(py)
        for x1, y1, x2, y2, _l, _w, n in segments:
            if n == net:
                xs += [x1, x2]
                ys += [y1, y2]
        for x, y, n in vias:
            if n == net:
                xs.append(x)
                ys.append(y)
        routed = math.dist((min(xs), min(ys)), (max(xs), max(ys)))
        out[net] = (cluster, routed)
    return out


def assert_switching_nets_stayed_local(extents: dict[str, tuple[float, float]],
                                       board_nets=frozenset()) -> None:
    """A switcher's placement advantage must survive routing.

    `floorplan.md` used to put the LM2660 as far from the sensor corner as the outline
    allowed, because it was the only switcher in the box and the printed shell provides no
    Faraday cage. A single trace wandering out of that corner throws the decision away, and
    nothing else in this project would notice -- DRC does not care where a net goes. This is
    that check.

    With `SWITCHING_NETS` empty (NP-F power: no switcher on the board) it checks the one
    thing that can still go wrong: that none of `RETIRED_SWITCHING_NETS` is among
    `board_nets`, i.e. that a switcher has not come back without being declared here.
    """
    if not SWITCHING_NETS:
        back = sorted(set(RETIRED_SWITCHING_NETS) & set(board_nets))
        assert not back, (
            f"{back} are on the board but SWITCHING_NETS is empty -- the doubler's switching "
            f"nets came back without their locality constraint. Declare them in SWITCHING_NETS."
        )
        return
    assert extents, (
        f"none of {SWITCHING_NETS} exist in the netlist -- either the switcher was removed "
        f"or its nets were renamed. Do not just delete this check: find the new names, or "
        f"the only EMI constraint this router enforces silently stops applying."
    )
    for net, (cluster, routed) in sorted(extents.items()):
        assert routed <= cluster + SWITCHING_SLACK_MM, (
            f"switching net {net} routes over a {routed:.2f}mm span from a {cluster:.2f}mm "
            f"pad cluster -- more than {SWITCHING_SLACK_MM}mm of detour. The switcher's "
            f"placement (floorplan.md) is being undone by routing."
        )


def check_all_nets_connected(pads_by_net, failed) -> list[str]:
    """Nets the router could not fully connect. Returned rather than raised so `main()` can
    report every one at once instead of stopping at the first."""
    bad = sorted({net for net, _a, _b in failed})
    return bad


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
BOARD_PATH = Path(__file__).resolve().parent.parent / "shook" / "shook.kicad_pcb"


def read_board_nets(pcb_text: str) -> dict[str, int]:
    """Net name -> code, from EITHER serialisation.

    `gen_shook_pcb.py` writes a numeric table (`(net 5 "ACC_X")`). Once pcbnew re-saves the
    board -- which `fill_zones.py` does -- that table is gone entirely and nets are referenced
    by name on each pad. Reading only the numeric form returned an EMPTY dict on such a board
    and rendering then died with `KeyError: 'PUMP_P'` (the doubler's net, since removed).

    This is the third parser in this project to break on that same difference (after
    `parse_segments` and the pad-net regex), which is the useful lesson: any regex written
    against a generated file's format is a latent bug the moment another tool touches it.
    """
    table = re.findall(r'^\t\(net (\d+) "([^"]*)"\)', pcb_text, re.M)
    if table:
        return {name: int(code) for code, name in table}
    # name-only form: rebuild a stable code assignment from the names present on pads
    names = sorted({n for n in re.findall(r'\(net "([^"]*)"\)', pcb_text) if n})
    return {n: i + 1 for i, n in enumerate(names)}


#: How far, pad centre to pad centre, an IC's supply pin and a capacitor to AGND may be for
#: `bypass_pairs()` to call that capacitor the pin's own bypass, mm. gen_shook_pcb.py places each
#: one beside its pin: the LTC1966 support caps within tests/test_placement.py's 4.0 mm
#: (LTC1966_SUPPORT_CAP_MAX_MM), the sensor's Figure 58 pairs within 3.25 mm, the 22 nF at
#: each converter's OUT and the clamp's 0.1 uF within 2 mm. A capacitor further off than this
#: was not placed as anyone's bypass, and pairing it would only spend copper.
BYPASS_PAIR_MAX_MM = 4.0


def bypass_pairs(pads: list[Pad]) -> dict[str, list[tuple[Pad, Pad]]]:
    """{net: [(IC pin, capacitor pad)]}: every surface-mount capacitor between a net and AGND,
    matched to the nearest pin on that net of a part with three or more pads (an IC, a
    transistor, the BAT54S clamp), pad centre to pad centre, within BYPASS_PAIR_MAX_MM --
    nearest pairs first, each pin and each capacitor used once (the 2026-12-08 layout review,
    W1; `Router.route_pairs()` lays them first). Resolved by net and pad count, the capacitor
    by its designator CLASS ("C"), never by a designator."""
    by_ref: dict[str, list[Pad]] = defaultdict(list)
    for p in pads:
        by_ref[p.ref].append(p)
    caps, pins = [], []
    for ref, ps in by_ref.items():
        nets = {q.net for q in ps}
        if (ref[:1] == "C" and ref[1:].isdigit() and len(ps) == 2 and "AGND" in nets
                and len(nets) == 2):
            (q,) = [q for q in ps if q.net != "AGND"]
            if not q.is_th:
                caps.append(q)
        elif len(ps) >= 3:
            pins += [q for q in ps if q.net and q.net != "AGND" and not q.is_th
                     and not q.net.startswith("unconnected-")]
    cands = sorted((math.dist((a.x, a.y), (c.x, c.y)), a.ref, a.num, c.ref, a, c)
                   for c in caps for a in pins
                   if a.net == c.net and math.dist((a.x, a.y), (c.x, c.y)) <= BYPASS_PAIR_MAX_MM)
    used_pins, used_caps = set(), set()
    out: dict[str, list[tuple[Pad, Pad]]] = defaultdict(list)
    for _d, _ar, _an, _cr, a, c in cands:
        if (a.ref, a.num) in used_pins or c.ref in used_caps:
            continue
        used_pins.add((a.ref, a.num))
        used_caps.add(c.ref)
        out[a.net].append((a, c))
    return dict(out)


def net_order(pads_by_net: dict[str, list[Pad]], priority: frozenset = frozenset()) -> list[str]:
    """Routing order, and the reasoning is the whole point of the function.

    1. **Switching nets first.** `SWITCHING_NETS` get an empty board so they can be as short
       as their placement allows -- the only ordering choice made for an electrical reason
       rather than a packing one. Empty since NP-F power removed the doubler (`PUMP_P`/
       `PUMP_N`); see the module docstring.
    2. **Power next.** Widest tracks, so they are the hardest to fit; giving them an
       uncongested board is the standard heuristic. AGND is NOT in this order: it is a
       `POUR_NETS` net, given stub-and-via drops to the planes before any signal is routed
       (see `_route_once`), so its connectivity is the filled planes -- see
       `render_ground_planes()`.
    3. **Everything else shortest-first.** A short net that fails is usually a real
       obstruction; a long net that fails is usually just late. Doing the short ones first
       leaves the long ones the most freedom.
    """
    def span(net):
        ps = pads_by_net[net]
        return math.dist((min(p.x for p in ps), min(p.y for p in ps)),
                         (max(p.x for p in ps), max(p.y for p in ps)))

    # Nets promoted by a previous attempt's failures (see `route_board`'s retry loop). They
    # go straight after the switching nets, ahead of even the power rails.
    promoted = [n for n in sorted(priority) if n in pads_by_net]

    switching = [n for n in SWITCHING_NETS if n in pads_by_net]
    power = sorted((n for n in pads_by_net if n in POWER_NETS and n not in switching
                    and n not in POUR_NETS and n not in promoted),
                   key=span, reverse=True)
    rest = sorted((n for n in pads_by_net if n not in POWER_NETS and n not in switching
                   and n not in POUR_NETS and n not in promoted), key=span)
    return switching + promoted + power + rest


def _route_once(pads, pads_by_net, net_codes, width, height, priority, verbose,
                fanout=None, clear_pads_of: frozenset = frozenset()):
    net_ids = {n: i + 1 for i, n in enumerate(sorted(pads_by_net))}
    grid = build_grid(pads, net_ids, width, height,
                      no_via_refs=clear_pads_of if SEARCH_KEEPS_VIAS_OUT_OF_ESCAPE_FIRST
                      else frozenset())
    router = Router(grid, net_ids)
    # fab-prep Task 8b: the ground drops keep out of SMD pads -- see `drop_to_pour()`'s
    # `keepout` and GROUND_DROPS_KEEP_OUT_OF_PADS. Every SMD pad when that is set, else only
    # those of `clear_pads_of`; None when neither, so the board routes exactly as before.
    keep_pads = (pads if GROUND_DROPS_KEEP_OUT_OF_PADS
                 else [p for p in pads if p.ref in clear_pads_of])
    drop_keepout = smd_pad_via_keepout(grid, keep_pads) if keep_pads else None
    if fanout is not None:
        fanout(router, pads, verbose=verbose)

    # Bypass loops FIRST of all (the 2026-12-08 layout review, W1): each IC supply pin to its
    # own capacitor, direct and via-free, on an empty board -- before even the ground drops,
    # whose vias would otherwise take the cells between a pin and its capacitor. The MST of
    # each net later joins these islands to the rest (`Router.route_net()`).
    router.bypass = bypass_pairs(pads)
    for net in sorted(router.bypass):
        if net in pads_by_net:
            router.islands[net] = router.route_pairs(
                net, router.bypass[net], W_POWER if net in POWER_NETS else W_SIGNAL)
    if verbose:
        n_pairs = sum(len(v) for v in router.bypass.values())
        n_laid = sum(len(v) for v in router.islands.values())
        print(f"   bypass loops: {n_laid} of {n_pairs} laid first, via-free")

    # Ground vias BEFORE the signals, not after.
    #
    # They were last at first, on the reasoning that a via needs a few free cells rather than
    # a corridor and can therefore take leftovers. That is true about SPACE and false about
    # LAYERS: a ground via needs its own spot on BOTH layers, and by the time every signal has
    # been routed the bottom layer under a fine-pitch pin is already spoken for. Five AGND pads
    # -- two of them LTC1966 MSOP-8 pins, whose 0.65mm pitch leaves no room to escape sideways
    # at all -- ended up with no path to the plane. Dropping them first costs the signals
    # almost nothing (a via is 0.6mm) and is also just how a ground-referenced analog board is
    # built: the return path comes first.
    pour_stats = {}
    for net in sorted(n for n in POUR_NETS if n in pads_by_net):
        pour_stats[net] = router.drop_to_pour(net, pads_by_net[net], keepout=drop_keepout)
        s = pour_stats[net]
        if verbose:
            print(f"   pour {net}: {s['tht_direct']} through-hole pads reach the plane "
                  f"directly, {s['vias']} vias dropped, {len(s['failed'])} unreachable")

    order = net_order(pads_by_net, priority)
    for i, net in enumerate(order, 1):
        w = W_POWER if net in POWER_NETS else W_SIGNAL
        router.route_net(net, pads_by_net[net], w)
        if verbose and (i % 20 == 0 or i == len(order)):
            print(f"   routed {i}/{len(order)} nets, {len(router.segments)} segments, "
                  f"{len(router.vias)} vias, {len(router.failed)} failures")

    # AFTER the signals -- on the 2-layer board, because the signals were what cut the pour
    # the ground vias were aimed at. GATED OFF on the 4-layer board: see REPAIR_POUR_ISLANDS
    # (near POUR_NETS) for the full ruling, and Router.repair_pour_islands() for the
    # mechanism. The loop is kept intact behind the flag rather than deleted, so flipping the
    # constant restores the old behaviour exactly.
    if REPAIR_POUR_ISLANDS:
        for net in sorted(n for n in POUR_NETS if n in pads_by_net):
            rep = router.repair_pour_islands(net, pads_by_net[net])
            pour_stats[net]["stranded"] = rep["stranded"]
            pour_stats[net]["repaired"] = rep["repaired"]
            # A pad this pass could not repair is still a ground pad with no plane. Fold it
            # into the SAME `failed` list drop_to_pour() reports through, so it reaches the
            # summary line and `check_all_nets_connected()` rather than being a quieter kind
            # of failure.
            for ref in rep["failed"]:
                if ref not in pour_stats[net]["failed"]:
                    pour_stats[net]["failed"].append(ref)
            if verbose and (rep["stranded"] or rep["failed"]):
                print(f"   pour {net}: {len(rep['stranded'])} drops stranded on a fragment by "
                      f"signal routing, {len(rep['repaired'])} re-dropped onto the main body, "
                      f"{len(rep['failed'])} still unreachable")
    elif verbose:
        print("   pour repair: SKIPPED (REPAIR_POUR_ISLANDS is False) -- the planes are "
              "In1.Cu/In2.Cu and no signal routing cuts them")

    return router, pour_stats


def route_board(pcb_text: str, width=96.0, height=66.0, verbose=True, attempts=1):
    """Route the whole board, retrying with a different net order while it helps.

    MEASURED, not assumed (hardware/gen/router_bench.py, 8 strategies from one placement):
    the reordering earns nothing. Attempt 1 was the best attempt in every run, and later
    attempts landed 30-50% worse. `attempts=1`.

    What the same benchmark showed actually works, against a `greedy` baseline of 11 unrouted:

        + preferred layer directions (hv)  ->  1 unrouted   (-10)   and FASTER
        + fanout escapes first            ->  8 unrouted   ( -3)
        + rip-up and reroute              ->  8 unrouted   ( -3)   at 5x the runtime
        + all three together              ->  0 unrouted   (-11)   0 electrical violations

    Preferred directions is the whole game and costs about ten lines. Rip-up -- which is what
    this router reached for first, and spent the most effort on -- is the worst value in the
    table: the same -3 as fanout for five times the wall clock.

    A full pass takes about half a minute, which makes the cheapest useful improvement over a
    single-pass greedy router simply RUNNING IT AGAIN with the nets that failed promoted to
    the front. A net usually fails because it was routed late into a region others had already
    filled; giving it first refusal next time normally fixes it, and any net displaced in the
    process gets promoted on the pass after that.

    This is not rip-up-and-reroute -- it never un-routes a single connection to make room for
    another, it just reorders whole nets between passes. It is the crude version, and it is
    enough here. The loop keeps the BEST attempt seen, not the last, so a pass that makes
    things worse cannot be what gets written: promoting the two nets that failed at 0.95mm
    pitch once made it 4 failures instead of 2, and without keeping the best that regression
    would have shipped.
    """
    assert_axis_aligned(pcb_text)
    net_codes = read_board_nets(pcb_text)
    pads = read_pads(pcb_text)

    pads_by_net: dict[str, list[Pad]] = defaultdict(list)
    for p in pads:
        if p.net and not p.net.startswith("unconnected-"):
            pads_by_net[p.net].append(p)
    pads_by_net = {n: ps for n, ps in pads_by_net.items() if len(ps) > 1}

    # FANOUT IS OFF, and the reason is a measurement that contradicted the expectation.
    # `router_bench.py` scored it against DRC's unconnected-item count -- the arbiter -- and
    # fanout made the board WORSE: greedy 83 -> greedy+fanout 96. The minimal stub version
    # implemented here lays escape copper that the later net route does not reliably join, so
    # it manufactures orphan copper. The idea is standard and sound; this implementation of it
    # is not, and an unproven idea does not get to stay on because it sounds right.
    fanout_escapes = None
    escape_first = refs_with_footprint(pcb_text, ESCAPE_FIRST_FOOTPRINTS)

    best = None
    priority: frozenset = frozenset()
    tried: set[frozenset] = set()
    for attempt in range(1, attempts + 1):
        if priority in tried:
            break
        tried.add(priority)
        router, pour_stats = _route_once(
            pads, pads_by_net, net_codes, width, height, priority, verbose=False,
            fanout=None, clear_pads_of=escape_first)
        n_bad = len({n for n, _a, _b in router.failed}) + len(pour_stats.get("AGND", {}).get("failed", []))
        if verbose:
            print(f"   attempt {attempt}: {len(router.segments)} segments, "
                  f"{len(router.vias)} vias, {n_bad} unresolved"
                  + (f" (promoted {len(priority)})" if priority else ""))
        if best is None or n_bad < best[0]:
            best = (n_bad, router, pour_stats)
        if n_bad == 0:
            break
        # ACCUMULATE rather than replace. Replacing made the loop oscillate between two
        # orderings and stop early on `priority in tried`; the union grows monotonically, so
        # each pass explores somewhere new and every net that has ever failed keeps its
        # promotion.
        priority = priority | frozenset(n for n, _a, _b in router.failed)
    _n, router, pour_stats = best

    # Rip-up-and-reroute on the best attempt. Reordering alone plateaus; this is the pass
    # that can take copper away from one net to give it to another.
    if router.failed:
        if verbose:
            before = len({n for n, _a, _b in router.failed})
            print(f"   repairing {before} unrouted nets by rip-up and reroute...")
        repair_failures(router, pads, pads_by_net, width, height,
                        rounds=12, max_rip=7, verbose=verbose)

    # Only once the board closes: see the pass's docstring for why it is not a keep-out.
    esc = escape_vias_from_smd_pads(router, pads, first=escape_first, size=(width, height))
    if verbose:
        print(f"   via-in-pad escape: {esc['moved']} vias moved out of SMD pads, "
              f"{len(esc['stuck'])} walled in")
    if verbose and esc["stuck"]:
        print("      still in a pad (VIAS_LEFT_IN_SMD_PADS): " + ", ".join(esc["stuck"]))

    dropped = dedupe_segments(router)
    if verbose and dropped:
        print(f"   duplicate segments dropped: {len(dropped)}, "
              + ", ".join(f"{n} {_LAYER_NAMES[l]} ({x1:g},{y1:g})-({x2:g},{y2:g})"
                          for x1, y1, x2, y2, l, _w, n in dropped))
    trimmed = trim_escape_tails(router, pads)
    if verbose and trimmed:
        print(f"   escape tails trimmed: {len(trimmed)}, "
              + ", ".join(f"{n} {_LAYER_NAMES[l]} free end ({x:g},{y:g}) cut {d:.3f}mm"
                          for n, l, (x, y), d in trimmed))
    pruned = prune_pour_tails(router, pads)
    if verbose and pruned:
        print(f"   pour tails pruned: {len(pruned)} segment(s) with a free end, "
              + ", ".join(f"{n} {_LAYER_NAMES[l]} ({x1:g},{y1:g})-({x2:g},{y2:g})"
                          for x1, y1, x2, y2, l, _w, n in pruned))

    return router, pads_by_net, net_codes, pour_stats


_LAYER_NAMES = {F_CU: "F.Cu", B_CU: "B.Cu"}


def prune_pour_tails(router, pads) -> list:
    """Remove pour-net track that ends on nothing, after routing is done (fab-prep Task 5b).

    `drop_to_pour()`'s search may change layer before it reaches its goal cell. The via goes
    where the layer changed and already reaches both planes; the rest of the path then runs
    on `B.Cu` to the goal and ends there, on no pad and no via. DRC calls that
    `track_dangling`. The first board to show it was the one with the wider film footprint:
    one `AGND` tail of ten segments, 2.6 mm from its via at (81.25, 34.25) to (80.625, 36.625).

    Only `POUR_NETS` are pruned, and only once nothing more will be routed, so no search ever
    sees a grid without this copper. Routing and every other net are therefore unchanged. A
    segment end counts as anchored if it lies:
      - on a same-net via;
      - on a same-net pad that is on that layer (through-hole, or SMD on its own side); or
      - on another same-net segment of that layer (an end, or a T into its middle).
    Ends that are not anchored are removed, repeatedly, until none are left. A net that
    reaches its pads through vias into the planes keeps every via, and the via's own landing
    copper on the pad side stays.
    """
    def on_seg(px, py, s):
        x1, y1, x2, y2 = s[:4]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        return math.hypot(x1 + t * dx - px, y1 + t * dy - py) < 1e-6

    def pad_on(p, layer):
        if p.is_th:
            return True
        name = _LAYER_NAMES[layer]
        return name in p.layers or ("*.Cu" in p.layers)

    removed = []
    for net in POUR_NETS:
        vias = [(x, y) for x, y, n in router.vias if n == net]
        npads = [p for p in pads if p.net == net]
        while True:
            segs = [s for s in router.segments if s[6] == net]
            free = []
            for s in segs:
                for px, py in ((s[0], s[1]), (s[2], s[3])):
                    if any(math.hypot(px - vx, py - vy) < 1e-6 for vx, vy in vias):
                        continue
                    if any(pad_on(p, s[4]) and p.contains(px, py) for p in npads):
                        continue
                    if any(o is not s and o[4] == s[4] and on_seg(px, py, o) for o in segs):
                        continue
                    free.append(s)
                    break
            if not free:
                break
            gone = set(map(id, free))
            router.segments = [s for s in router.segments if id(s) not in gone]
            removed += free
    return removed


def dedupe_segments(router) -> list:
    """Drop every segment that repeats another -- same net, layer and two ends, either way
    round -- keeping the widest (the 2026-12-08 reroute). Returns the dropped ones.

    `escape_vias_from_smd_pads()` lays a stub from the old via's centre to the new site and a
    bridge from the same centre into the pad; where the pad's copper begins one cell from the
    old centre, both start with the same cell-to-cell step, and the board carries that
    segment twice (`AGND` on `F.Cu`, (57.125, 28.75)-(56.875, 28.75), beside an LTC1966's pin
    1). Two copies of one stub anchor each other's free end, so `prune_pour_tails()` kept
    both and KiCad reported `track_dangling`. A repeated segment is no copper the board does
    not already have; removing it changes nothing but the count, and lets the tail passes
    see the end as free."""
    best: dict = {}
    for i, s in enumerate(router.segments):
        k = (s[6], s[4], frozenset({(s[0], s[1]), (s[2], s[3])}))
        if k not in best or s[5] > router.segments[best[k]][5]:
            best[k] = i
    keep = set(best.values())
    dropped = [s for i, s in enumerate(router.segments) if i not in keep]
    router.segments = [s for i, s in enumerate(router.segments) if i in keep]
    return dropped


def trim_escape_tails(router, pads) -> list:
    """Cut back signal and power track that ends on nothing, after the via-in-pad escape (the
    2026-12-08 reroute). Returns [(net, layer, (x, y) of the free end, length cut)].

    `escape_vias_from_smd_pads()` moves a via out of a pad and carries any `B.Cu` track that
    met it to the new site. When the new site lies ON that track -- the track ran on past it to
    the old via -- the track's last stretch now runs from the new via to where the old via
    was, and ends there on nothing: `+5V5` on `B.Cu`, 0.75 mm from (37.0, 16.375) to
    (37.0, 17.125), reported by KiCad as `track_dangling`. `prune_pour_tails()` handles the
    pour nets and removes whole segments; a segment here can carry a via in its middle, so
    this one SHORTENS a segment to the nearest anchor on it, measured from the free end, and
    removes it only when nothing anchors it at all. Anchors are those of
    `prune_pour_tails()`: a same-net via, a same-net pad on that layer, or another same-net
    segment of that layer (an end, or a T into its middle) -- plus, here, the end of another
    segment lying on this one. Repeated until no end is free. An end that is free is never
    an electrical connection, so cutting it changes no net's connectivity."""
    def on_seg(px, py, s):
        x1, y1, x2, y2 = s[:4]
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
        return math.hypot(x1 + t * dx - px, y1 + t * dy - py) < 1e-6

    def pad_on(p, layer):
        if p.is_th:
            return True
        return _LAYER_NAMES[layer] in p.layers or ("*.Cu" in p.layers)

    cut = []
    for net in sorted({s[6] for s in router.segments} - set(POUR_NETS)):
        vias = [(x, y) for x, y, n in router.vias if n == net]
        npads = [p for p in pads if p.net == net]
        changed = True
        while changed:
            changed = False
            segs = [s for s in router.segments if s[6] == net]

            def anchored(px, py, s):
                return (any(math.hypot(px - vx, py - vy) < 1e-6 for vx, vy in vias)
                        or any(pad_on(q, s[4]) and q.contains(px, py) for q in npads)
                        or any(o is not s and o[4] == s[4] and on_seg(px, py, o) for o in segs))
            for s in segs:
                for end in (0, 1):
                    fx, fy = (s[0], s[1]) if end == 0 else (s[2], s[3])
                    if anchored(fx, fy, s):
                        continue
                    ox, oy = (s[2], s[3]) if end == 0 else (s[0], s[1])
                    # Anchors on this segment, nearest the free end first.
                    pts = [(vx, vy) for vx, vy in vias if on_seg(vx, vy, s)]
                    pts += [(e[0], e[1]) for o in segs if o is not s and o[4] == s[4]
                            for e in ((o[0], o[1]), (o[2], o[3])) if on_seg(e[0], e[1], s)]
                    pts = [q for q in pts if math.hypot(q[0] - fx, q[1] - fy) > 1e-6]
                    i = router.segments.index(s)
                    if not pts:
                        del router.segments[i]
                        cut.append((net, s[4], (fx, fy), math.dist((fx, fy), (ox, oy))))
                    else:
                        nx, ny = min(pts, key=lambda q: math.hypot(q[0] - fx, q[1] - fy))
                        if math.hypot(nx - ox, ny - oy) < 1e-6:
                            del router.segments[i]
                        else:
                            router.segments[i] = ((nx, ny, ox, oy) if end == 0
                                                  else (ox, oy, nx, ny)) + tuple(s[4:])
                        cut.append((net, s[4], (fx, fy), math.dist((fx, fy), (nx, ny))))
                    changed = True
                    break
                if changed:
                    break
    return cut


def write_design_rules(project_path: Path) -> dict:
    """Write this router's rules into `shook.kicad_pro`, which is where KiCad keeps them.

    NOT into the `.kicad_pcb`. A first attempt put a `(rules ...)` block inside the board's
    own `(setup)` and KiCad refused to load the file at all -- "Unexpected rules in
    shook.kicad_pcb, line 46, offset 4". Board files carry geometry and a little plot/stackup
    state; the design rules a DRC run checks against live in the PROJECT file, under
    `board.design_settings.rules`.

    Worth recording because the failure was loud and immediate, which is the GOOD case. A rule
    KiCad had quietly ignored instead would have left DRC checking its own defaults while
    `routing.md` claimed the board was verified against these numbers -- a check reporting
    success while checking something else, which is the exact pattern docs/CHECKPOINT.md
    closes on.

    Phase 3 (4 layers, spec Sec.2.3): checked, rather than assumed, whether `shook.kicad_pro`
    has anywhere of its own to declare a copper layer count. It does not -- confirmed two
    ways: none of the real committed file's `board.design_settings`'s 12 keys have that shape
    (`rules`, `defaults`, `rule_severities`, ... -- and `rules` ITSELF, the sub-dict below,
    has 19, all DRC-rule-floor-shaped), and grepping KiCad 10.0.5's own `libkicommon` binary
    for every JSON path string it embeds (the same technique that found `rules.min_clearance`
    literally present, confirming the method works) turns up nothing resembling `layer_count`
    or `stackup` either. Layer count is a `.kicad_pcb`-only concept -- its `(layers ...)` list,
    which Task 5's `kicad_pcb.py` already writes correctly.
    Writing a same-shaped but fake key into THIS function's own `rules` dict would be exactly
    the failure warned about one paragraph up: a value KiCad silently ignores while something
    claims it was checked. So `COPPER_LAYERS` is recorded in this function's own RETURN VALUE
    instead -- data this project owns end to end -- not smuggled into a JSON key that looks
    like a real KiCad setting and is not one.

    Every rule value below is UNCHANGED from the 2-layer board, deliberately: spec Sec.5.1
    keeps every router constant this function reads -- CLEARANCE, W_SIGNAL, VIA_PAD,
    VIA_DRILL, EDGE_MARGIN -- untouched ("this is a stackup change wearing a router change's
    clothes"), and no 4-layer fab has been chosen for this project to source a different
    process floor from (the same gap Task 5 recorded for dielectric thickness). Task 7's
    ANTIPAD_D needs no rule of its own here either: when KiCad eventually fills a plane, the
    anti-pad it cuts around a via comes from the ZONE's own clearance -- already set to
    CLEARANCE by `render_ground_planes()`'s `connect_pads` -- not from a project-level rule.
    """
    import json

    data = json.loads(project_path.read_text()) if project_path.exists() else {}
    ds = data.setdefault("board", {}).setdefault("design_settings", {})
    ds["rules"] = {
        "min_clearance": CLEARANCE,
        "min_track_width": W_SIGNAL,
        "min_via_annular_width": (VIA_PAD - VIA_DRILL) / 2,
        "min_via_diameter": VIA_PAD,
        "min_through_hole_diameter": VIA_DRILL,
        "min_hole_clearance": CLEARANCE,
        "min_hole_to_hole": 0.25,
        "min_copper_edge_clearance": EDGE_MARGIN,
        "min_silk_clearance": 0.0,
        "min_text_height": 0.8,
        "min_text_thickness": 0.08,
    }
    ds["defaults"] = {
        **ds.get("defaults", {}),
        "track_width": W_SIGNAL,
        "via_diameter": VIA_PAD,
        "via_drill": VIA_DRILL,
    }
    # `min_clearance` above is a FLOOR the rule checker enforces, not the clearance DRC
    # actually applies between two nets -- that comes from the net class. Setting only
    # `min_clearance` left DRC reporting "clearance 0.2000 mm; actual 0.1400 mm" against
    # KiCad's default net class while this file claimed the board was designed to 0.15 mm.
    # Both have to be set, and the net class is the one that decides.
    net_settings = data.setdefault("net_settings", {})
    classes = net_settings.setdefault("classes", [])
    default = next((c for c in classes if c.get("name") in ("Default", "")), None)
    if default is None:
        default = {"name": "Default"}
        classes.insert(0, default)
    default.update({
        "clearance": CLEARANCE,
        "track_width": W_SIGNAL,
        "via_diameter": VIA_PAD,
        "via_drill": VIA_DRILL,
        "microvia_diameter": 0.3,
        "microvia_drill": 0.1,
    })
    project_path.write_text(json.dumps(data, indent=2) + "\n")
    return {"rules": ds["rules"], "default_netclass": default, "copper_layers": COPPER_LAYERS}


#: The board-level `(embedded_fonts no)` that `inject_copper()` inserts before: a whole line,
#: at exactly ONE tab of indentation, anchored at both ends. Every character of that is
#: load-bearing -- see `inject_copper()`.
_INJECT_ANCHOR_RE = re.compile(r"^\t\(embedded_fonts no\)$", re.M)


def inject_copper(pcb_text: str, router: Router, net_codes, width, height,
                  cutouts=None) -> str:
    """Insert segments/vias/zones just before the file's closing `(embedded_fonts no)`.

    Done as a text insertion rather than by extending `kicad_pcb.py`'s `Board` class: that
    file is VENDORED from wl-sync, and every change to it is either a back-port of wl-sync's
    own code or recorded in its header as local (the keyed uid(), the stackup colours, and
    since fab-prep Task 3, Board.place()'s `ref_hide`, marked there as a candidate to offer
    upstream). The old claim here, byte-identical to upstream apart from its header, stopped
    being true when those landed. A `track()`/`via()`/`zone()` API there would be the
    natural place for this function's work and a far larger fork, so it stays a text
    insertion.

    THE ANCHOR IS A WHOLE LINE AT ONE TAB, AND IT IS ASSERTED UNIQUE. Until Phase 3 Task 9
    this was a bare substring test -- `assert marker in pcb_text` with
    `marker = "\\t(embedded_fonts no)"`, then `str.replace(marker, ..., 1)`. `docs/CHECKPOINT.md`
    already recorded half of the hazard: a pcbnew-re-saved board has 134 of these rather than
    1, because a re-save gives every FOOTPRINT its own `(embedded_fonts no)` at TWO tabs. What
    that note did not say, and what cost this task a full route, is that a two-tab occurrence
    **contains a one-tab occurrence as a substring** -- so the old test did not merely find the
    wrong copy, it PASSED, consumed one of the footprint's two tabs, and injected 1402
    segments, 450 vias and both ground planes INSIDE THE FIRST FOOTPRINT. The file stayed
    paren-balanced, the router printed a normal summary, and the board was structurally wrong.

    `kicad-cli pcb upgrade` does the same thing as a re-save, which is the specific way it was
    hit: `gen_shook_pcb.py`'s own prerequisites list ends with an upgrade (correct for a
    placement-only workflow -- the file it writes has exactly ONE `(embedded_fonts no)` and no
    footprint-level copies at all), while `hardware/README.md`'s Routing sequence goes straight
    from `gen_shook_pcb.py` to this router with no upgrade between. Both are right about their
    own workflow and running them concatenated is not. **Do not upgrade a board between
    placement and routing**; `fill_zones.py`'s own `pcbnew.SaveBoard()` re-writes the file
    afterwards anyway.

    So the anchor is now `^\\t\\(embedded_fonts no\\)$` under `re.M` -- start-of-line, exactly one
    tab, end-of-line -- and the count is asserted to be exactly 1. A board carrying 0 or 134
    now fails here, loudly, naming the cause, instead of producing a plausible-looking file.

    `cutouts`: the planes' holes round unplated holes (render_ground_planes()); None reads
    them off `pcb_text` with npth_cutouts().
    """
    if cutouts is None:
        cutouts = npth_cutouts(read_pads(pcb_text))
    body = "\n".join(x for x in (
        render_segments(router.segments, net_codes),
        render_vias(router.vias, net_codes),
        render_ground_planes(width, height, net_codes, cutouts=cutouts),
        render_hole_keepouts(cutouts),
    ) if x)
    # strip any copper from a previous run so this is idempotent
    pcb_text = _strip_existing_copper(pcb_text)
    hits = _INJECT_ANCHOR_RE.findall(pcb_text)
    assert len(hits) == 1, (
        f"expected exactly ONE board-level `(embedded_fonts no)` LINE to inject copper "
        f"before; found {len(hits)}. Zero means the serialisation changed -- fix this "
        f"anchor, do not weaken it back into a substring test. More than one means the "
        f"board's own structure changed and the insertion point is no longer unambiguous."
    )
    return _INJECT_ANCHOR_RE.sub(lambda m: body + "\n" + m.group(0), pcb_text, count=1)


def assert_freshly_generated(pcb_text: str) -> int:
    """Fail unless this board still carries its numeric net table. Returns the row count.

    THE GUARD THAT SAYS "DO NOT ROUTE THIS FILE", and it is not the same question as
    `inject_copper()`'s anchor. Measured across the three states this board file is ever in:

        as `gen_shook_pcb.py` writes it   net-table rows 97   footprint `(embedded_fonts)` 0
        after `kicad-cli pcb upgrade`     net-table rows  0   footprint `(embedded_fonts)` 146
        after `fill_zones.py` (pcbnew)    net-table rows  0   footprint `(embedded_fonts)` 133

    Both an upgrade and a pcbnew re-save DELETE the `(net <code> "<name>")` table and move
    every net reference to a bare name on each pad. `read_board_nets()` handles that by
    inventing a fresh code assignment from the names it can see -- documented, deliberate, and
    fine for reading. It is NOT fine for writing: `render_segments()`, `render_vias()` and
    `render_ground_planes()` all emit `(net <code>)` NUMERICALLY, so injecting into a re-saved
    board writes codes from an invented table into a file whose real table is gone. That is
    the trap `docs/CHECKPOINT.md` records as having *"once silently split an unrelated net"* --
    a bare code resolves to whatever that number now means.

    So this is checked BEFORE the route, not after: a route is minutes of work and the answer
    does not change during it.
    """
    rows = len(re.findall(r'^\t\(net (\d+) "([^"]*)"\)', pcb_text, re.M))
    assert rows > 0, (
        "this board has no numeric `(net <code> \"<name>\")` table, which means it has been "
        "re-saved by pcbnew (`fill_zones.py`) or upgraded by `kicad-cli pcb upgrade`. The "
        "router writes net references as CODES, and on such a file the codes it would write "
        "come from a table `read_board_nets()` invents from pad names -- which is how an "
        "unrelated net once got silently split. Re-run `gen_shook_pcb.py` and route the file "
        "IT writes. Do not run `kicad-cli pcb upgrade` between placement and routing: "
        "`gen_shook_pcb.py`'s own prerequisite list ends with an upgrade because it describes "
        "a placement-only workflow, while `hardware/README.md`'s Routing sequence goes "
        "straight from placement to this router. Concatenating the two is what breaks it."
    )
    return rows


def _strip_existing_copper(pcb_text: str) -> str:
    """Remove segments/vias/zones from a previous run.

    Makes re-running the router idempotent instead of stacking a second copy of the copper on
    top of the first -- which would be invisible in a diff summary, pass DRC (identical
    overlapping tracks are legal), and double the file size every run.
    """
    for tag in ("segment", "via", "zone"):
        while True:
            m = re.search(rf"^\t\({tag}\b", pcb_text, re.M)
            if not m:
                break
            block = _find_balanced(pcb_text, m.start())
            pcb_text = pcb_text[:m.start()] + pcb_text[m.start() + len(block):]
    return re.sub(r"\n{3,}", "\n\n", pcb_text)


def main() -> int:
    rules = write_design_rules(BOARD_PATH.parent / "shook.kicad_pro")
    text = BOARD_PATH.read_text()
    assert_freshly_generated(text)   # before the route, not after -- see its docstring
    width, height = 96.0, 66.0
    print(f"routing {BOARD_PATH.name}: grid {GRID}mm, clearance {CLEARANCE}mm, "
          f"tracks {W_SIGNAL}/{W_POWER}mm, via {VIA_PAD}/{VIA_DRILL}mm")
    # attempts=4, not 1. The `attempts=1` default and the benchmark behind it
    # ("the reordering earns nothing -- attempt 1 was the best attempt in every run") were
    # both measured while Pad.contains() did not exist, so 26 pads were unreachable for a
    # GEOMETRIC reason no amount of reordering could fix. With that fixed the only remaining
    # failures are CONGESTION -- RMSIN_Y spans 9mm between adjacent parts and still failed --
    # which is precisely what promoting a failed net to the front of the next pass addresses.
    # (Postscript, 2026-12-06: the parts were not adjacent -- the cap sat 5.5mm off its pin --
    # and RMSIN_Y closed by fixing the placement, not by more passes. See
    # gen_shook_pcb.py's `ltc1966_cluster()`.)
    # A conclusion measured under a broken model does not survive fixing the model.
    router, pads_by_net, net_codes, pour_stats = route_board(
        text, width, height, attempts=ROUTE_ATTEMPTS)

    extents = switching_net_extent(router.segments, router.vias, pads_by_net)
    assert_switching_nets_stayed_local(extents, board_nets=pads_by_net.keys())
    for net, (cluster, routed) in sorted(extents.items()):
        print(f"   switching net {net}: pads span {cluster:.2f}mm, "
              f"copper spans {routed:.2f}mm (budget {cluster + SWITCHING_SLACK_MM:.2f}mm)")

    # Pour-drop failures are REAL unrouted connections and must be counted here. They used to
    # live only in `pour_stats`, so the summary line could report "0 incompletely routed" on a
    # board DRC then found 54 missing connections on -- 28 of them AGND. A router that grades
    # its own homework and omits a whole category is worse than one that just fails.
    pour_failed = sorted({n for n, s in (pour_stats or {}).items() if s.get("failed")})
    failed_nets = sorted(set(check_all_nets_connected(pads_by_net, router.failed)) | set(pour_failed))
    # Stated on EVERY run, not only on failure, and stated unconditionally rather than inferred
    # from a line that did not appear. `route_board()` calls `_route_once(verbose=False)`, so
    # the per-net pour lines never reach the log -- which meant the evidence for "no ground pad
    # was left unreachable" was the ABSENCE of a message. That is the same shape as a check that
    # passes by not running. This says the numbers out loud, and says whether the island-repair
    # pass ran, because Phase 3 gated it off and a reader of this log should not have to know
    # that to interpret the rest.
    for _net, _s in sorted((pour_stats or {}).items()):
        print(f"   pour {_net}: {_s.get('tht_direct', 0)} through-hole pads reach the planes "
              f"directly, {_s.get('vias', 0)} vias dropped, {len(_s.get('failed', []))} "
              f"unreachable; island repair "
              + ("RAN" if REPAIR_POUR_ISLANDS else "SKIPPED (REPAIR_POUR_ISLANDS=False)"))
    if pour_failed:
        n_pads = sum(len(pour_stats[n]["failed"]) for n in pour_failed)
        print(f"   pour drops that failed: {n_pads} pads across {pour_failed}")
    n_pairs = sum(len(v) for v in router.bypass.values())
    print(f"   bypass loops: {n_pairs} (IC pin, capacitor) pairs laid first, via-free where a "
          f"path existed (bypass_pairs(), BYPASS_PAIR_MAX_MM={BYPASS_PAIR_MAX_MM})")
    for _hx, _hy, _inside in hole_keepouts(read_pads(text)):
        print(f"   hole keep-out r={HOLE_COPPER_KEEPOUT_R}mm at ({_hx:g}, {_hy:g}): "
              + (f"pads of {', '.join(_inside)} inside (placement's), tracks and vias kept out"
                 if _inside else "tracks, vias and pads kept out"))
    out = inject_copper(text, router, net_codes, width, height)
    BOARD_PATH.write_text(out)

    if router.narrowed:
        # A power branch that fell back to signal width is a real, reviewable fact, not an
        # implementation detail: it is the router quietly choosing a thinner conductor over no
        # conductor. Harmless on a 6-10mA board, but it should never be something a reader has
        # to reverse-engineer from track widths in the file.
        by_net = {}
        for net, ref, pad in router.narrowed:
            by_net.setdefault(net, []).append(f"{ref}.{pad}")
        print(f"   {len(router.narrowed)} power branch(es) fell back to "
              f"{W_SIGNAL}mm from {W_POWER}mm:")
        for net, where in sorted(by_net.items()):
            print(f"      {net}: {', '.join(where)}")

    total_len = sum(math.dist((s[0], s[1]), (s[2], s[3])) for s in router.segments)
    # The zone count is COUNTED, not typed. It was the literal `1` until Phase 3 Task 9, left
    # over from the single B.Cu pour; Task 6 made `render_ground_planes()` emit two and this
    # line went on printing "1 zone" over a board carrying two. A summary line that states a
    # structural fact it did not read is the same defect class as a routing report generated
    # from the router's own tallies -- which is the thing `write_routing_report()` exists to
    # avoid -- so it reads the text it just wrote.
    n_zones = len(re.findall(r"^\t\(zone\b", out, re.M))
    print(f"\nwrote {BOARD_PATH} ({len(out)} bytes)")
    print(f"   {len(router.segments)} segments, {total_len:.0f}mm total track, "
          f"{len(router.vias)} vias, {n_zones} zone(s)")
    print(f"   {len(pads_by_net)} routable nets, {len(failed_nets)} incompletely routed")
    if failed_nets:
        print(f"   INCOMPLETE: {failed_nets}")
    return 1 if failed_nets else 0



# ---------------------------------------------------------------------------
# Reading copper back off a board -- ONE parser, used by both the report and the tests
# ---------------------------------------------------------------------------
#: Matches both serialisations. This router writes `(net 5)`; once the board is re-saved
#: through pcbnew (as fill_zones.py does) KiCad rewrites every reference as `(net "ACC_X")`
#: -- a NAME, not a code -- and deletes the numeric net table at the top of the file.
_READ_SEG_RE = re.compile(
    r"\(segment\s*\n\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\n\s*\(end ([-\d.]+) ([-\d.]+)\)"
    r"\s*\n\s*\(width ([-\d.]+)\)\s*\n\s*\(layer \"([^\"]+)\"\)"
    r"\s*\n\s*\(net (?:(\d+)|\"([^\"]*)\")\)")


def parse_segments(board_text: str) -> list[tuple[float, float, float, float, float, str, str]]:
    """(x1, y1, x2, y2, width, layer, net) for every track segment on a board.

    THIS FUNCTION EXISTS TO BE THE ONLY COPY. It was written twice -- once here for the
    routing report and once in tests/test_routing.py -- and only one copy was fixed when
    pcbnew's re-save changed `(net 5)` to `(net "ACC_X")`. The tests went green and
    `routing.md` reported **0 track segments on a fully routed board**, which is precisely
    the state that report exists to make impossible to ship. Two parsers of the same format
    is one parser and one liability.

    The assertion below is the same guard, made local: parsing nothing out of a file that
    plainly contains `(segment` is a PARSER failure and must never be reported as an empty
    board. That is the wl-sync defect this project already catalogued, and it has now been
    reproduced here twice.
    """
    out = [(float(a), float(b), float(c), float(d), float(w), layer, code or name)
           for a, b, c, d, w, layer, code, name in _READ_SEG_RE.findall(board_text)]
    assert out or "(segment" not in board_text, (
        "parsed zero track segments from a board file that contains `(segment` -- the "
        "serialisation has changed again. Fix _READ_SEG_RE; do not weaken what depends on it."
    )
    return out


def zone_fill_summary(board_text: str) -> list[dict]:
    """Per ZONE, on the layer that zone is actually on: how many polygons it filled as.

    LAYER-AWARE ON PURPOSE, and that is the whole reason this function exists rather than
    reusing the (since-deleted) `stitch_ground_islands.py`'s `filled_islands()`. That helper matches
    `(filled_polygon (layer "[^"]+") (pts ...))` over everything from the first `(zone` to
    end-of-file and discards the captured layer, so every polygon of every zone lands in one
    pooled list sorted by area, and `islands[0]` is called "the main body". On the 2-layer
    board that was harmless -- there was exactly one zone, on `B.Cu`. Task 6 made
    `render_ground_planes()` emit TWO, one per inner layer, so pooling them declares the
    smaller PLANE a fragment of the larger one. A function that answers "is this plane in one
    piece?" has to keep the planes apart to answer it at all.

    Returns one dict per zone: `net`, `layer`, `polygons` (count), `areas_mm2` (descending)
    and `area_mm2` (their sum). A zone that filled as exactly one polygon is a continuous
    sheet: there is nothing stranded on it and nothing to stitch.

    Area is the shoelace formula on each filled polygon's own outline. KiCad expresses a void
    (an anti-pad, a thermal gap) as a keyhole slit in that single outline rather than as a
    separate hole list, so the outline area already has the voids subtracted and a perforated
    but continuous plane is still ONE polygon -- which is exactly the distinction being
    measured. Cross-check it against `fill_zones.py`'s own `GetFilledArea()` print, which
    comes from pcbnew rather than from this parser; the two agreeing is what says the parse
    is right.
    """
    out: list[dict] = []
    i = 0
    while True:
        m = re.search(r"^\t\(zone\b", board_text[i:], re.M)
        if not m:
            break
        start = i + m.start()
        block = _find_balanced(board_text, start)
        i = start + len(block)
        # A rule area (`render_hole_keepouts()`) is a zone that is never filled and carries no
        # copper: it is not a plane, and this function answers questions about planes.
        if re.search(r"\(keepout\b", block):
            continue

        # BOTH serialisations, the same trap `parse_segments()` already carries a scar for.
        # This generator writes `(net 13)` plus `(net_name "AGND")`; a pcbnew re-save -- which
        # `fill_zones.py` performs, so it is the state this function is USUALLY reading --
        # collapses that to a single `(net "AGND")` and drops the numeric net table. Matching
        # only the first spelling silently produced a blank net column on a correctly filled
        # board, which is how this was found.
        mn = (re.search(r'\(net_name "([^"]*)"\)', block)
              or re.search(r'\(net "([^"]+)"\)', block))
        net = mn.group(1) if mn else ""
        # The zone's own layer. This generator writes `(layers "In1.Cu")`; a pcbnew re-save
        # rewrites a single-layer zone as `(layer "In1.Cu")`. Accept both -- reading only one
        # spelling is how a check silently starts measuring nothing.
        zl = re.search(r'\(layers? "([^"]*)"\)', block)
        zone_layer = zl.group(1) if zl else "?"

        areas: list[float] = []
        poly_layers: set[str] = set()
        j = 0
        while True:
            mp = re.search(r"\(filled_polygon\b", block[j:])
            if not mp:
                break
            ps = j + mp.start()
            pblock = _find_balanced(block, ps)
            j = ps + len(pblock)
            pl = re.search(r'\(layer "([^"]*)"\)', pblock)
            if pl:
                poly_layers.add(pl.group(1))
            pts = [(float(a), float(b))
                   for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", pblock)]
            if len(pts) >= 3:
                s = sum(pts[k][0] * pts[(k + 1) % len(pts)][1]
                        - pts[(k + 1) % len(pts)][0] * pts[k][1]
                        for k in range(len(pts)))
                areas.append(abs(s) / 2.0)
        areas.sort(reverse=True)
        out.append({
            "net": net,
            "layer": zone_layer,
            "polygon_layers": sorted(poly_layers),
            "polygons": len(areas),
            "areas_mm2": areas,
            "area_mm2": sum(areas),
        })
    return out


# ---------------------------------------------------------------------------
# The routing report
# ---------------------------------------------------------------------------
REPORT_PATH = Path(__file__).resolve().parent.parent / "shook" / "routing.md"


#: The sensor shelf's high-pass nodes that are HIGH-IMPEDANCE: each axis's two filter-internal
#: nodes (FA_*: between the two series caps; FB_*: the op-amp's +input side), 169 kOhm /
#: 0.47 uF at 2 Hz, before anything buffers them -- the most coupling-sensitive copper on the
#: board, and what `PACK_SENSE` (QUIET_NODE) must stay away from. HP_* are NOT in this set:
#: each is a unity-follower OUTPUT (U6 pins 1/2, 6/7, 8/9 tie output to -input), i.e. driven
#: by an op-amp, and each must leave the shelf and cross the x = 49..52 channel to its RMS
#: converter's coupling cap in the Detector region -- the same channel PACK_SENSE runs down.
#: Their approach is measured and reported (DRIVEN_HP_NET_RE), not floored.
HIGH_PASS_NET_RE = re.compile(r"^(FA|FB)_[XYZ]$")
DRIVEN_HP_NET_RE = re.compile(r"^HP_[XYZ]$")
#: NP-F power's long high-impedance route: the pack-sense divider's ~750 kOhm midpoint, from
#: the pack entry in the Power corner to the swap marker's comparator in REGION_MARKER.
QUIET_NODE = "PACK_SENSE"
#: The least edge-to-edge distance PACK_SENSE copper may come to a high-pass node on the same
#: layer. 1.0 mm is ~6.7x this board's 0.15 mm clearance: far enough that the mutual
#: capacitance of a parallel run is a small fraction of the same run at minimum clearance,
#: which is the only proximity a router minimising length would otherwise produce. It is a
#: guard against the router threading PACK_SENSE through the shelf, not an analysed limit.
QUIET_NODE_MIN_SEPARATION_MM = 1.0


def _seg_seg_distance(a: tuple[float, float, float, float],
                      b: tuple[float, float, float, float]) -> float:
    """Exact minimum distance between two 2-D line segments (0 if they cross)."""
    def pt_seg(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / ll))
        return math.hypot(x1 + t * dx - px, y1 + t * dy - py)

    def orient(ax, ay, bx, by, cx, cy):
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)

    (x1, y1, x2, y2), (x3, y3, x4, y4) = a, b
    d1, d2 = orient(x3, y3, x4, y4, x1, y1), orient(x3, y3, x4, y4, x2, y2)
    d3, d4 = orient(x1, y1, x2, y2, x3, y3), orient(x1, y1, x2, y2, x4, y4)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4):
        return 0.0
    return min(pt_seg(x1, y1, x3, y3, x4, y4), pt_seg(x2, y2, x3, y3, x4, y4),
               pt_seg(x3, y3, x1, y1, x2, y2), pt_seg(x4, y4, x1, y1, x2, y2))


def quiet_node_separation(board_text: str, net: str = QUIET_NODE,
                          victims: re.Pattern = HIGH_PASS_NET_RE) -> dict:
    """Where `net`'s routed copper went relative to the `victims` nets, MEASURED.

    Returns the closest SAME-LAYER copper-edge-to-copper-edge approach between any of `net`'s
    track segments and any victim track segment or victim pad, plus the bounding box and
    length of `net`'s copper. A pad is modelled as a stadium -- a segment along its long axis
    widened by its short side -- which is exact for oval pads and within a fraction of the
    short side for rectangular ones (it rounds their corners off). Copper on the other outer
    layer is screened by the 4-layer stack's two AGND planes and is not counted.
    """
    segs = parse_segments(board_text)
    pads = read_pads(board_text)
    mine = [s for s in segs if s[6] == net]
    vic_segs = [s for s in segs if victims.match(s[6] or "")]
    vic_pads = [p for p in pads if victims.match(p.net or "")]
    best = (math.inf, None)
    for x1, y1, x2, y2, w, layer, _n in mine:
        for vx1, vy1, vx2, vy2, vw, vlayer, vnet in vic_segs:
            if vlayer != layer:
                continue
            d = _seg_seg_distance((x1, y1, x2, y2), (vx1, vy1, vx2, vy2)) - (w + vw) / 2
            if d < best[0]:
                best = (d, vnet)
        for p in vic_pads:
            if not (p.is_th or layer in p.layers):
                continue
            # the pad as a segment along its long axis, widened by its short side
            if p.w >= p.h:
                ps = (p.x - (p.w - p.h) / 2, p.y, p.x + (p.w - p.h) / 2, p.y); pw = p.h
            else:
                ps = (p.x, p.y - (p.h - p.w) / 2, p.x, p.y + (p.h - p.w) / 2); pw = p.w
            d = _seg_seg_distance((x1, y1, x2, y2), ps) - (w + pw) / 2
            if d < best[0]:
                best = (d, f"{p.net} ({p.ref}.{p.num})")
    xs = [v for s in mine for v in (s[0], s[2])]
    ys = [v for s in mine for v in (s[1], s[3])]
    return {
        "segments": len(mine),
        "length_mm": sum(math.dist(s[:2], s[2:4]) for s in mine),
        "bbox": (min(xs), min(ys), max(xs), max(ys)) if mine else None,
        "closest_mm": best[0],
        "closest_to": best[1],
    }


def _via_in_pad_lines(board_text: str) -> list[str]:
    """The routing report's via-in-pad section, read off the board (fab-prep Task 8)."""
    pads = [p for p in read_pads(board_text) if not p.is_th and p.net]
    vias = [(float(a), float(b), n) for a, b, n in re.findall(
        r'\(via\s+\(at ([-\d.]+) ([-\d.]+)\).*?\(net (?:\d+ )?"?([^")]*)"?\)', board_text, re.S)]
    hits = sorted({(p.ref, p.num, p.net) for x, y, _n in vias for p in pads
                   if _via_reaches_pad(p, x, y)})
    lines = [
        "## Vias in SMD pads",
        "",
        f"**{len(hits)} SMD pads still have a via reaching into them** (derived from this board;",
        f"`VIAS_LEFT_IN_SMD_PADS` = {VIAS_LEFT_IN_SMD_PADS} vias). The router uses a net's own pad",
        "as its cheapest via site, and the board tents its vias, but the mask aperture is the pad",
        "itself, so a via in a pad is an open barrel at reflow (kicad-happy VP-001, fab-prep",
        "Task 8). `escape_vias_from_smd_pads()` moves every one it can to a dog-bone site after",
        "routing; these are the walled-in ones it cannot. Whether to fill and cap them (IPC-4761",
        "Type VII) or change the placement is the owner's call: see",
        "`hardware/shook/analysis/kicad-happy-review.md`.",
        "",
    ]
    if hits:
        lines += ["Pads: " + ", ".join(f"`{r}.{n}` ({net})" for r, n, net in hits), ""]
    return lines


def _narrowed_power_lines(board_text: str) -> list[str]:
    """The routing report's section on power-net copper laid below `W_POWER`, read off the
    board (fab-prep Task 8b; the Task 8 review cited this report for two such `+3V0REF`
    stubs, which it did not then record). The router falls back to `W_SIGNAL` where the power
    width does not fit (`Router.narrowed`; the escape pass's dog-bone stubs too), and says so
    on its console; this states it where a reader looks."""
    segs = [s for s in parse_segments(board_text)
            if s[6] in POWER_NETS and s[4] < W_POWER - 1e-9]
    lines = ["## Power nets below the power width", ""]
    if not segs:
        return lines + [f"Every segment of every power net is {W_POWER} mm wide.", ""]
    pads = [p for p in read_pads(board_text) if p.net in POWER_NETS]
    lines += [
        f"Where the {W_POWER} mm power width does not fit, the router lays {W_SIGNAL} mm",
        "rather than nothing (`Router.narrowed`), and so does the via-in-pad escape pass for a",
        "dog-bone stub. Derived from this board, by net: segments, length, and the pads they",
        "touch. The board's design load is about 10 mA (`npf_budget.design_load_a()`).",
        "",
        "| Net | Width | Segments | Length | Pads touched |",
        "|---|---|---|---|---|",
    ]
    by_net: dict[str, list] = defaultdict(list)
    for s in segs:
        by_net[s[6]].append(s)
    for net in sorted(by_net):
        ss = by_net[net]
        touched = sorted({f"{p.ref}.{p.num}" for s in ss for p in pads if p.net == net
                          and (p.contains(s[0], s[1]) or p.contains(s[2], s[3]))})
        widths = "/".join(f"{w} mm" for w in sorted({s[4] for s in ss}))
        length = sum(math.dist((s[0], s[1]), (s[2], s[3])) for s in ss)
        lines.append(f"| `{net}` | {widths} | {len(ss)} | {length:.2f} mm | "
                     + (", ".join(f"`{t}`" for t in touched) or "none") + " |")
    return lines + [""]


def write_routing_report(board_path: Path = BOARD_PATH, drc_json: Path | None = None) -> Path:
    """Write `hardware/shook/routing.md` from the FINISHED BOARD, not from the router.

    Deliberately reads the committed `.kicad_pcb` and (if present) a real `kicad-cli pcb drc`
    report, rather than reporting the router's own in-memory tallies. Those two can disagree
    -- a router that thinks it routed everything and a board file that contains nothing is
    precisely the state this router was in for its first two runs, and the summary line was
    what gave it away. A report generated from the artifact cannot make that mistake.
    """
    import collections
    import json

    text = board_path.read_text()
    segs = parse_segments(text)
    vias = len(re.findall(r"^\t\(via\b", text, re.M))
    zones = len(re.findall(r"^\t\(zone\b", text, re.M))
    planes = zone_fill_summary(text)

    # Minimum connection count -- (pads - 1) per routable net, the same quantity the router's
    # search is sized by. Measured off this board rather than typed: it was "~280" in prose
    # from the 82-net Phase 1 board and did not move when Phase 2 added thirteen parts.
    _pads_by_net: dict[str, int] = collections.Counter()
    for _p in read_pads(text):
        if _p.net and not _p.net.startswith("unconnected-"):
            _pads_by_net[_p.net] += 1
    conns = sum(n - 1 for n in _pads_by_net.values() if n > 1)

    by_layer = collections.Counter()
    by_width = collections.Counter()
    length = 0.0
    for x1, y1, x2, y2, w, layer, _net in segs:
        d = math.dist((x1, y1), (x2, y2))
        length += d
        by_layer[layer] += d
        by_width[w] += d

    _q = quiet_node_separation(text)
    _qd = quiet_node_separation(text, victims=DRIVEN_HP_NET_RE)
    if _q["segments"]:
        _bx = _q["bbox"]
        quiet_lines = [
            f"- `{QUIET_NODE}`: {_q['segments']} segments, {_q['length_mm']:.1f} mm, copper "
            f"within x {_bx[0]:.2f}..{_bx[2]:.2f}, y {_bx[1]:.2f}..{_bx[3]:.2f} mm.",
            f"- Closest same-layer approach to a high-impedance high-pass node (`FA_*`/`FB_*`, "
            f"the filter-internal nodes inside the sensor shelf): "
            f"**{_q['closest_mm']:.2f} mm**, edge to edge, to {_q['closest_to']}."
            if _q["closest_to"] else
            "- It shares no layer with any high-impedance high-pass node's copper.",
            f"- Closest same-layer approach to a high-pass OUTPUT (`HP_*`, each a unity-"
            f"follower output, so driven, not high-impedance): **{_qd['closest_mm']:.2f} mm**, "
            f"to {_qd['closest_to']}. Every `HP_*` net crosses the x = 49..52 channel between "
            f"the sensor shelf and the Detector region to reach its RMS converter; so does "
            f"`{QUIET_NODE}`. Not floored, reported."
            if _qd["closest_to"] else
            "- It shares no layer with any high-pass output's copper.",
            "- `tests/test_routing.py::test_pack_sense_stays_clear_of_the_high_pass_nodes` "
            "fails the build if the `FA_*`/`FB_*` approach falls under "
            f"{QUIET_NODE_MIN_SEPARATION_MM} mm.",
        ]
    else:
        quiet_lines = [f"- `{QUIET_NODE}` has no routed copper on this board."]

    # DRC types this board accepts, with the reason. Silkscreen findings left this list at
    # fab-prep Task 3 (2026-12-06): the generator places every reference clear
    # (silk_labels.py), so a silk_overlap or silk_over_copper is now a must-fix. Kept as data rather than prose so the
    # report cannot claim something is accepted without saying why, and so a reader can
    # disagree with a specific line rather than with a vibe.
    accepted = {
        "courtyards_overlap":
            "H1 and U5 overlap ON PURPOSE -- the mounting bolt sits directly under the "
            "accelerometer to close the mechanical load path (spec 7.2). "
            "tests/test_geometry.py asserts this coincidence; it is a design decision, not a "
            "collision (floorplan.md, \"Why the bolt sits where the sensor is\"; "
            "enclosure/README.md, \"The sensor-boss clamp pillar\"). The only exception "
            "tests/test_placement.py's zero-violation tests allow.",
        "npth_inside_courtyard":
            "Same H1/U5 pair, stated the other way round by DRC.",
        "lib_footprint_issues":
            "Library-table bookkeeping, not geometry.",
        "starved_thermal":
            "A pad reaches a ground plane through a single thermal spoke instead of two. It IS "
            "connected; the concern is solderability -- one spoke sinks less heat away, which "
            "if anything makes hand-soldering easier. A human finishing this layout may want "
            "to give it a solid connection instead.",
        "track_dangling":
            "Every one of these is a stub of a net the router could not finish -- see the "
            "unconnected list. They are not spurious copper; they are the routed part of an "
            "incomplete net, and they disappear as those nets are completed. Listed as "
            "accepted here only so the count is not read twice.",
    }

    drc_lines = ["_No DRC report was supplied when this file was written._"]
    if drc_json and drc_json.exists():
        d = json.loads(drc_json.read_text())
        v = collections.Counter(i.get("type") for i in (d.get("violations") or []))
        unconn = len(d.get("unconnected_items") or [])
        blocking = {t: n for t, n in v.items() if t not in accepted}
        n_block = sum(blocking.values()) + unconn
        drc_lines = [
            "Run with `kicad-cli pcb drc --severity-all` against the rules in the project",
            "file's own `board.design_settings.rules` and default net class, written by",
            "`write_design_rules()`. **Both ground planes must be filled first** -- see below; an",
            "unfilled zone makes DRC report every ground connection as missing.",
            "",
            f"**Blocking: {n_block}.**"
            + (" Nothing here should go to fab." if n_block
               else " Nothing blocks fab; every remaining finding is accepted below, with its reason."),
            "",
            "| Type | Count | Status |",
            "|---|---|---|",
        ]
        for typ, n in v.most_common():
            status = "**must fix**" if typ not in accepted else "accepted, see below"
            drc_lines.append(f"| `{typ}` | {n} | {status} |")
        drc_lines.append(f"| `unconnected_items` | {unconn} | "
                         + ("**must fix**" if unconn else "none") + " |")
        if any(t in accepted for t in v):
            drc_lines += ["", "**Accepted, with reasons:**", ""]
            for typ in v:
                if typ in accepted:
                    drc_lines.append(f"- **`{typ}` ({v[typ]})** — {accepted[typ]}")
        if unconn:
            u = d.get("unconnected_items") or []
            nets = sorted({
                m.group(1)
                for i in u for it in i.get("items", [])
                if (m := re.search(r"\[([^\]]+)\]", it.get("description", "")))
            })
            drc_lines += [
                "",
                f"**Nets with missing connections ({len(nets)}):** "
                + ", ".join(f"`{n}`" for n in nets),
                "",
                "Each is a connection that exists in the netlist and has no copper. Do not read",
                "that as \"the router's failure, not the placement's\": this paragraph used to,",
                "on the strength of `tests/test_placement.py` passing -- but that file rules out",
                "overlapping pads, not a placement that makes a route needlessly hard. The last",
                "net listed here (`RMSIN_Y`, Phase 3) was a coupling cap packed 5.5 mm off its",
                "own pin, and moving it closed the net. Look at the placement first. An interactive router",
                "(KiCad's own push-and-shove, or freerouting via a DSN export from the GUI,",
                "which the CLI cannot produce) will finish them far faster than this script",
                "would. **This paragraph deliberately no longer estimates how long that takes.**",
                "It used to say \"an hour or two in the PCB editor\" -- written when this list was",
                f"long, and still printed verbatim at {unconn} missing connection(s), which is a",
                "figure the report states without deriving it. The count above is the measurement;",
                "how long it takes a person is not something this file knows.",
            ]

    # The ground planes, measured rather than asserted. Phase 3 Task 9 skipped the
    # `stitch_ground_islands.py` pass (deleted 2026-12-06, fab-prep Task 1) on a structural argument -- inner planes are not routed
    # on, so nothing cuts them -- and was instructed to falsify that argument rather than
    # believe it. THIS TABLE IS THAT FALSIFICATION TEST, and it is in the generated artifact
    # rather than in a one-off script so it is re-run on every routing change: one polygon per
    # plane means the plane is continuous and there was nothing to stitch; more than one means
    # something genuinely fragments an inner plane and the argument is wrong.
    plane_lines = [
        "## Ground planes as filled",
        "",
        "Read back from the filled board by `zone_fill_summary()` — **per zone, on that zone's",
        "own layer.** The layer matters: pooling both planes' polygons into one list and calling",
        "the largest \"the main body\" declares the smaller PLANE a fragment of the larger one,",
        "which is what `stitch_ground_islands.py` did and why Phase 3 never ran it (it was",
        "deleted on 2026-12-06, fab-prep Task 1).",
        "",
        "**A plane that fills as exactly one polygon is a continuous sheet** — nothing is",
        "stranded on it and there is nothing to stitch. More than one would mean something",
        "fragments an inner plane, which nothing in this design predicts and which is worth",
        "understanding before repairing.",
        "",
        "| Zone net | Layer | Filled polygons | Area (mm²) |",
        "|---|---|---|---|",
    ]
    if planes:
        for z in planes:
            areas = ", ".join(f"{a:.1f}" for a in z["areas_mm2"]) or "—"
            flag = "" if z["polygons"] == 1 else "  ⚠ **fragmented**"
            plane_lines.append(
                f"| `{z['net']}` | `{z['layer']}` | **{z['polygons']}**{flag} | {areas} |")
        worst = max(z["polygons"] for z in planes)
        plane_lines += [
            "",
            ("**Every zone filled as a single polygon.** The planes are continuous; the island "
             "stitcher has nothing to do on this board."
             if worst == 1 else
             f"**At least one zone filled as {worst} polygons.** That contradicts the structural "
             "argument above — investigate before repairing, and do not run a layer-blind "
             "stitcher at it."),
        ]
    else:
        plane_lines.append("| _no zones_ | | | |")
        plane_lines += [
            "",
            "**No zones were found on the board.** Either the router has not run or the fill "
            "has not; either way the DRC section below cannot be read as a statement about "
            "ground connectivity.",
        ]
    plane_lines.append("")

    lines = [
        "# wl-xshook routing",
        "",
        "**Generated by `hardware/gen/shook_router.py`'s `write_routing_report()`, by reading",
        "the committed `shook.kicad_pcb` and a real DRC report — not by asking the router what",
        "it thinks it did.** Re-run it after any routing change rather than editing this file.",
        "",
        "## What produced this copper",
        "",
        "A grid maze router written for this board (`shook_router.py`). KiCad 10 ships no",
        "autorouter and its CLI has no Specctra DSN export, so the usual freerouting round-trip",
        "is not reachable from a script; the alternative was leaving the board unrouted.",
        "",
        "**Read this as a PARTIAL first pass that a person finishes and then improves — not as",
        "a finished layout for a precision analog instrument, and not as a complete one.** What",
        "is missing is missing, and is listed by net in the DRC section below. **Whether the",
        "copper that DOES exist is electrically correct is that section's verdict, not a claim",
        "made here** — this paragraph used to assert \"zero clearance violations, zero shorts,",
        "zero dangling vias\" in prose, which is a report stating a result it did not read.",
        "What it does not do: no length",
        "matching, no impedance control, no thermal relief on tracked pads (pads joined to a",
        "plane get KiCad's default relief, 0.5 mm gap and spokes), no teardrops, no copper balancing,",
        "and no understanding of what any signal means. Net-class widths and the two inner",
        "ground planes are the only electrical knowledge in it (the switching-net ordering",
        "constraint is still there, and empty: see below).",
        "",
        "## Design rules",
        "",
        "| Rule | Value | Note |",
        "|---|---|---|",
        f"| Clearance | {CLEARANCE} mm | See the note below this table |",
        f"| Track width, signal | {W_SIGNAL} mm | |",
        f"| Track width, power | {W_POWER} mm | {', '.join(sorted(POWER_NETS))} |",
        f"| Via | {VIA_PAD} mm pad / {VIA_DRILL} mm drill | |",
        f"| Edge clearance | {EDGE_MARGIN} mm | |",
        f"| Routing grid | {GRID} mm | |",
        "",
        "**On the clearance figure, and what this repository can and cannot vouch for.** This",
        "line used to read *\"JLCPCB/PCBWay 2-layer floor is 0.127 mm\"* — a **2-layer** process",
        "figure, cited on a board that is now 4-layer, and carrying no record of where it came",
        "from. Both halves are corrected by removal rather than by swapping the digit: nobody",
        f"here has retrieved a 4-layer figure from either fab, so {CLEARANCE} mm is stated as",
        "**this design's own choice**, not as a margin against a vendor limit. What justifies it",
        "is internal and checkable: the board's design load is about 10 mA, it carries no",
        "switching regulator or charge pump, and `write_design_rules()` writes this same number",
        "into `shook.kicad_pro`",
        "so `kicad-cli pcb drc` checks what was designed to. Confirm it against the chosen fab's",
        "own published capability before ordering, and record the retrieval channel beside it the",
        "way `hardware/part-selection.md` does for every sourced number.",
        "",
        "These were 0.2 / 0.25 / 0.5 mm at first and left 10 of 82 nets unroutable. Nothing",
        "required those numbers — the board then carried 6–10 mA and its fastest edge was the",
        "80 kHz charge pump of a doubler it no longer has. Buying fab tolerance the design cannot",
        "use cost it ten nets.",
        "",
        "**The power width carries one transient the old design did not have.** The NP-F pack's",
        "path — `PACK_RAW` through the ferrite, the ideal-diode FET and the inrush resistor to",
        "`VHOLD`, then down the four series bank cells — carries the bank's charging current when",
        "a pack is seated on an empty bank: bounded by `npf_budget.inrush_peak_a()` at 1.881 A",
        "(1.709 A simulated, `hardware/spice/results.md`), decaying over about a second. Those",
        f"nets are in the {W_POWER} mm class with the rails; that is a choice made here, not a",
        "current-capacity figure sourced from a fab or from IPC-2221.",
        "",
        "## What is on the board",
        "",
        "| | |",
        "|---|---|",
        f"| Track segments | {len(segs)} |",
        f"| Total track length | {length:.0f} mm |",
        f"| Vias | {vias} |",
        f"| Zones | {zones} |",
    ]
    for layer, d in sorted(by_layer.items()):
        # `length or 1` rather than a bare divide: a board with no copper is the ONE state
        # this report most needs to be able to describe, and crashing on it would leave the
        # reader with a traceback instead of the number that matters.
        lines.append(f"| &nbsp;&nbsp;on `{layer}` | {d:.0f} mm ({100 * d / (length or 1):.0f}%) |")
    for w, d in sorted(by_width.items()):
        lines.append(f"| &nbsp;&nbsp;at {w} mm | {d:.0f} mm |")
    lines += [
        "",
        "**The by-layer rows can only ever be `F.Cu` and `B.Cu`, and that is correct.** `In1.Cu`",
        "and `In2.Cu` are **poured, not routed** — solid ground planes the router never searches",
        "(spec §5.1) — so zero track length on them is the designed result, not two missing rows.",
        "Their copper is measured as filled area, below, not as track length.",
        "",
    ] + _via_in_pad_lines(text) + _narrowed_power_lines(text) + [
        "## Ground",
        "",
        "`AGND` is **not** tracked. It is carried by **two solid ground planes, on `In1.Cu` and",
        "`In2.Cu`** — one per signal layer, so each outer layer references an unbroken plane at a",
        "known distance (spec §2.3's `Sig / GND / GND / Sig` stackup; `render_ground_planes()`).",
        "`B.Cu` is an ordinary routed signal layer, not a pour. Every surface-mount ground pad",
        "gets a short stub and a via down to the planes, and every through-hole ground pad",
        "already reaches them. One ground, not two domains — this board has a single ground",
        "(spec's floating, battery-only scheme), and splitting it would invent a return-path",
        "discontinuity under the one high-impedance analog node this design cares about.",
        "",
        "**The router emits both zones unfilled; `fill_zones.py` fills them.** This generator",
        "does not attempt the fill itself — a hand-rolled polygon boolean is exactly the kind of",
        "thing that silently produces slightly-wrong copper — so `fill_zones.py` runs KiCad's own",
        "filler, twice, before DRC. The fill is **mandatory**: `AGND` reaches its SMD pads only",
        "through the planes, so an unfilled board has every SMD ground pad open.",
        "",
        "## What the planes cost, stated rather than left implicit",
        "",
        "**This section used to say the opposite, and the inversion is the point.** On two layers",
        "the pour lived on `B.Cu`, the router treated `B.Cu` as ordinary routing space, and every",
        "bottom-layer trace was therefore a slot in the return path — a real, DRC-invisible cost,",
        "worst exactly where it mattered most, under `U5`. That section recommended keeping `B.Cu`",
        "solid beneath the sensor as the highest-value hand revision available. The 4-layer",
        "stackup did structurally better than that recommendation: the planes are **inner** layers",
        "this router never routes on (spec §5.1 — the A* search space is unchanged, only `F.Cu`",
        "and `B.Cu` are searched), so no track on either outer layer cuts either plane, and the",
        "return path under the sensor corner is continuous **by construction** rather than by",
        "careful routing.",
        "",
        "What remains is smaller and worth naming rather than replacing with silence: **the",
        "anti-pad voids.** Every foreign-net via and every through-hole pad crosses both planes,",
        "and KiCad's fill clears a void around each one — `VIA_PAD + 2 × CLEARANCE = "
        f"{VIA_PAD + 2 * CLEARANCE:.1f} mm` for a via — so each plane is a solid sheet perforated",
        "at every such crossing. That is the normal and accepted geometry of a 4-layer board, not",
        "a defect, but it is not literally unbroken copper: a return current whose path crosses a",
        "dense via cluster detours around those voids. It is invisible in any DRC report, the same",
        "way the two-layer slots were. Where it would matter most is the same place as before —",
        "the sensor corner — and the mitigation is the same shape: a hand revision that thins the",
        "foreign-net via population under `U5` and its bias network, rather than one that repairs",
        "a plane. The polygon counts below (`## Ground planes as filled`) are what says whether",
        "the perforation ever went so far as to split a plane; on this board it did not.",
        "",
    ] + plane_lines + [
        "## The switching-net constraint, and why it checks nothing today",
        "",
        "Until the NP-F power change (2026-12-06) `floorplan.md` put the LM2660 doubler as far",
        "from the sensor corner as the outline allowed — the only switcher in the box, and a",
        "printed shell whose copper-foil liner (spec §7.4, bonded once at `TP2` beside the BNC)",
        "does nothing about a switching node routed across the board. Routing could undo that",
        "placement in one careless trace and DRC would not notice, so the doubler's",
        "`PUMP_P`/`PUMP_N` were routed first and `assert_switching_nets_stayed_local()`",
        f"**measured** the finished copper, failing the build if either spanned more than",
        f"{SWITCHING_SLACK_MM} mm beyond its own pad cluster.",
        "",
        "The 2S pack runs the LP2951 directly; the doubler is gone and nothing replaced it —",
        "every IC the NP-F design added is certified non-switching (`npf_budget.NON_SWITCHING`,",
        "asserted by `tests/test_netlist.py`). "
        + (f"`SWITCHING_NETS` names {', '.join(f'`{n}`' for n in SWITCHING_NETS)}."
           if SWITCHING_NETS else
           "`SWITCHING_NETS` is therefore **empty**, and the only thing the check still does is"
           " fail the build if the doubler's own nets (`RETIRED_SWITCHING_NETS`) reappear on a"
           " board with nothing declared."),
        "",
        "**What replaced it as a routing concern is a quiet node, not a noisy one.** `PACK_SENSE`",
        "— the pack-sense divider's ~750 kΩ midpoint — runs from the pack entry in the power",
        "corner to the swap marker's comparator in `REGION_MARKER`, past the sensor shelf whose",
        "high-pass filter-internal nodes are the board's most sensitive. It is static, so it radiates nothing,",
        "but a high-impedance trace beside a high-impedance one couples both ways. Where it",
        "actually went, derived from this board by `quiet_node_separation()`:",
        "",
    ] + quiet_lines + [
        "",
        "## DRC",
        "",
    ] + drc_lines + [
        "",
        "## Cost, so nobody is surprised",
        "",
        "A full route is **under five minutes** (4 min 37 s timed in fab-prep Task 8 with the",
        "via-in-pad escape pass; 3 min 51 s before it, Phase 3 Task 9; both on an",
        "Apple-silicon laptop): up to "
        f"{ROUTE_ATTEMPTS} ordering attempts followed by a rip-up-and-reroute pass, each",
        f"A*-searching a 769x529 two-layer grid for ~{conns} connections. **This line said",
        "\"30-45 minutes\" until it was timed** — that figure predated the preferred-axis",
        "discipline and was never re-measured after it. **Two-layer is correct on a",
        "4-layer board and is not a leftover:** `In1.Cu`/`In2.Cu` are poured, not routed, so the",
        "search space is `F.Cu` and `B.Cu` only and is identical to the 2-layer board's (spec",
        "§5.1 — \"this is a stackup change wearing a router change's clothes\"). The retry loop",
        "keeps the BEST attempt rather than iterating to convergence, which is what makes the",
        "cost bounded and predictable rather than open-ended.",
        "",
        "If this ever does need to be faster, the first thing to attack is the grid",
        "resolution (0.125 mm is finer than the 0.65 mm minimum pad pitch needs), not the",
        "search.",
        "",
        "## Known limits of this report",
        "",
        "- Track length is the sum of segment lengths, which is **not** electrical net length:",
        "  it double-counts nothing, but it also says nothing about the longest path within a",
        "  net, which is what would matter if this board ever had a timing constraint.",
        "- Nothing here measures coupling between adjacent traces, which is the thing most",
        "  likely to matter on an analog board and the thing this router understands least.",
    ]
    REPORT_PATH.write_text("\n".join(lines) + "\n")
    return REPORT_PATH


# ---------------------------------------------------------------------------
# Rip-up and reroute
# ---------------------------------------------------------------------------
def _rebuild(router: "Router", pads: list[Pad], width: float, height: float) -> None:
    """Reconstruct the grid from pads plus whatever copper `router` currently holds.

    This is what makes rip-up possible at all: the grid is a DERIVED quantity, not a log.
    Given the segment and via lists, every occupancy array can be rebuilt exactly, so
    "remove a net" is just "drop its entries and rebuild" rather than an incremental undo
    that has to be correct in both directions.

    Every segment this router emits is axis-aligned (A* moves 4-connected), so a segment is
    ONE rectangle -- `w` wide across its length. Stamping it that way rather than walking it
    cell by cell is the difference between a repair pass finishing and not: the first version
    made ~55,000 `stamp_rect` calls per rebuild and a repair round timed out at ten minutes.
    """
    g = build_grid(pads, router.net_ids, width, height,
                   no_via_refs=getattr(router.g, "no_via_refs", frozenset()))
    router.g = g
    # Pads only, captured BEFORE any track copper is stamped. `blockers_on_ideal_path()` needs
    # to know what is immovable, and it cannot derive that by subtracting `routed` from
    # `copper`: `routed` marks a track's CENTRE LINE while `copper` is stamped at full width,
    # so every track's flanking cells would look like pads. That mismatch made the permissive
    # mask block almost everything, the ideal path found no obstruction to blame, and repair
    # fixed zero nets where the cruder bounding-box version had fixed three.
    router.pad_copper = g.copper.copy()
    router.routed = np.zeros_like(g.copper)
    for x1, y1, x2, y2, layer, w, net in router.segments:
        nid = router.net_ids[net]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        bw = abs(x2 - x1) + w
        bh = abs(y2 - y1) + w
        g.stamp_rect(layer, cx, cy, bw, bh, nid)
        # `routed` needs the centre line only -- it is the "where can a branch tap the
        # trunk" map, not the copper map.
        ix0, iy0 = g.cell(min(x1, x2), min(y1, y2))
        ix1, iy1 = g.cell(max(x1, x2), max(y1, y2))
        ix0, iy0 = max(ix0, 0), max(iy0, 0)
        ix1, iy1 = min(ix1, g.nx - 1), min(iy1, g.ny - 1)
        if ix1 >= ix0 and iy1 >= iy0:
            router.routed[layer, iy0:iy1 + 1, ix0:ix1 + 1] = nid
    for (vx, vy, net) in router.vias:
        nid = router.net_ids[net]
        g.stamp_disc(None, vx, vy, VIA_PAD / 2, nid)
        g.mark_via(vx, vy)
        # Must be replayed with the rest. `build_grid()` above rebuilds `pierces` from the
        # PADS only, so without this line every via placed before a rip-up would come back
        # as ordinary surface copper and the anti-pad spacing would silently stop applying
        # to it -- exactly the class of regression `_rebuild()`'s own docstring is about.
        g.mark_pierce_disc(vx, vy, VIA_PAD / 2)
        ix, iy = g.cell(vx, vy)
        if 0 <= ix < g.nx and 0 <= iy < g.ny:
            router.routed[:, iy, ix] = nid


def repair_failures(router: "Router", pads: list[Pad], pads_by_net, width, height,
                    rounds: int = 4, max_rip: int = 5, verbose: bool = True) -> int:
    """Rip-up-and-reroute: the thing a net-reordering loop cannot do.

    The retry loop in `route_board()` reorders whole nets between attempts but never
    un-routes a single connection to make room for another. Against this placement it
    plateaus at 20 unrouted from three different directions -- shared ground vias, baseline,
    and a raised via cost -- which is the signature of an algorithmic ceiling rather than a
    tuning one.

    This lifts it. For each failed connection: identify the nets whose copper actually sits
    in the corridor between the two endpoints, rip those out along with the failing net,
    route the failing net FIRST into the space that opens, then put the ripped nets back.
    Keep the result only if the total number of unrouted nets went down; otherwise restore
    the snapshot exactly. That acceptance test is what stops a repair from trading one
    failure for two, which is the obvious way this goes wrong.

    Cheap compared to a full pass: a repair re-routes a handful of nets, not eighty.
    """
    pad_of = {(p.ref, p.num): p for p in pads}

    def width_of(net):
        return W_POWER if net in POWER_NETS else W_SIGNAL

    def unrouted():
        return {n for n, _a, _b in router.failed}

    for rnd in range(1, rounds + 1):
        if not router.failed:
            break
        progress = 0
        for (net, a, b) in list(router.failed):
            if net not in pads_by_net:
                continue
            pa, pb = pad_of.get(a), pad_of.get(b)
            if pa is None or pb is None:
                continue
            before = len(unrouted())
            snap = (list(router.segments), list(router.vias),
                    list(router.failed), list(router.narrowed))

            # Widen the rip set on each successive round. Round 1 fixes what a small,
            # precise rip can reach; after that the same blockers get chosen again and the
            # round fixes nothing -- observed twice, both times exactly zero on round 2.
            # Growing the set is what makes later rounds explore instead of repeat.
            blockers = router.blockers_on_ideal_path(net, pa, pb, max_rip + 3 * (rnd - 1))
            if not blockers:
                continue

            victims = [net] + blockers
            router.segments = [s for s in router.segments if s[6] not in victims]
            router.vias = [v for v in router.vias if v[2] not in victims]
            router.failed = [f for f in router.failed if f[0] not in victims]
            _rebuild(router, pads, width, height)

            for n in victims:                      # the failing net goes first, deliberately
                router.route_net(n, pads_by_net[n], width_of(n))

            after = len(unrouted())
            if after >= before:
                (router.segments, router.vias,
                 router.failed, router.narrowed) = [list(x) for x in snap]
                _rebuild(router, pads, width, height)
            else:
                progress += before - after
                if verbose:
                    print(f"      repaired {net} (ripped {len(blockers)}): "
                          f"{before} -> {after} unrouted")
        if verbose:
            print(f"   repair round {rnd}: {len(unrouted())} nets still unrouted "
                  f"({progress} fixed this round)")
        if not progress:
            break
    return len(unrouted())


#: How far `escape_vias_from_smd_pads()` may carry a via away from the pad it sat in, mm.
#: Every search it makes is boxed to this window, so a stub stays a stub: unbounded, the first
#: version walked up to 17 mm round an obstacle and added 770 mm of track. The vias it cannot
#: move are not out of reach -- they are walled in (see `VIAS_LEFT_IN_SMD_PADS`).
ESCAPE_REACH_MM = 3.0

#: How many VIAS -- distinct vias, not (via, pad) pairs: one via can reach two pads -- still
#: reach into an SMD pad on the committed board, counted by
#: `tests/test_routing.py::test_no_via_reaches_into_an_smd_pad` (fab-prep Task 8b, review
#: minor 2). The history: `escape_vias_from_smd_pads()` could not move 69 of the 201 that
#: reached into an SMD pad (fab-prep Task 8, measured on the route log and asserted on the
#: committed board by `tests/test_routing.py::test_no_via_reaches_into_an_smd_pad`). 60 of
#: the 69 are one shape, measured: a pad in a pocket other nets' tracks close on `F.Cu`, where
#: the via WAS the way out, so no stub reaches a legal site (the other 9 have a site the
#: pass did not take: a B.Cu track that could not follow, or its conservative grid). Only
#: moving those tracks opens the pocket,
#: and that was measured too: ripping the via's net plus every net within 1.5 mm and
#: rerouting them with the keep-out honoured lost a connection on every one of the first
#: six tried (each reverted), at 30 s to 2.5 min apiece -- so that pass was not kept. What is
#: left is an OWNER decision for Task 7's fab-look, recorded in
#: `hardware/shook/analysis/kicad-happy-review.md`: PCBWay's filled-and-capped via-in-pad
#: (IPC-4761 Type VII) for the board, or a placement change that stops walling these pads
#: in. Lower this number when a change moves more; never raise it to make a test pass.
#:
#: **fab-prep Task 8b (2026-12-07): 73, up 4, and why that is not a raise to pass a test.**
#: The board changed under it: the sensor's three capacitors moved beside it and `BIAS_Z`'s
#: divider became one pair (`gen_shook_pcb.py`, PAIRED_BIAS_DIVIDER_NETS), both by ruling, and
#: the routing re-ran from scratch on the new placement. On it the pass moved 133 and left 73,
#: and NONE of the 73 is in the sensor's pads (Task 8's board had `U5.6`; the sensor's ground
#: drops now keep out of its pads at drop time, and the pass clears its pads first). The count
#: is chaotic in placement -- 63 and 64 on the three Task 8b placements that did not close --
#: and the way to about 56 found by route runs is GROUND_DROPS_KEEP_OUT_OF_PADS, which needs a placement
#: that closes `OUT_FILT` under it. Two-sided as before: the test asserts exactly this.
#:
#: **fab-prep Task 8c (2026-12-07): 73 again, re-derived, not carried.** Five capacitors were
#: added round the sensor (Figure 58's pairs) and the board re-routed from scratch. The first
#: route left a `+3V0REF` via in VSUPPLY's own pad, `U5.11`, walled in by the new capacitor
#: column; SEARCH_KEEPS_VIAS_OUT_OF_ESCAPE_FIRST now keeps every search out of the sensor's
#: pads, and on that route the pass moved 130 and left 73 -- none in the sensor's pads, one
#: (`C51.2`, AGND) in a new capacitor's. The set differs from Task 8b's (C16.2, C20.2, R50.2
#: gone; C51.2, R16.1, U6.10 new); the count is the same.
#:
#: **fab-prep Task 5b (2026-12-07): 67, down 6.** The four 2.2 uF film footprints grew from
#: 7.7 to 8.3 mm courtyards (TDK B32529, owner decision), and the averaging bank and the
#: marker's hold cluster moved by it (floorplan.md, "As-built region extents"). The board was
#: re-routed from scratch, and the pass moved 134 vias and left 67. None is in the sensor's
#: pads. The count moved because the placement did, not because the pass changed.
#:
#: **The 2026-12-08 reroute: 68, up 1, re-derived, not carried, and not a raise to pass a
#: test.** Owner-approved layout-review fixes changed the placement by ruling: four parts
#: added (a 22 nF C0G at each LTC1966's OUT, a 0.1 uF at the output clamp), every converter's
#: bias divider moved into its cluster, the gain-trim network packed as one cluster, and the
#: converter clusters reordered (`gen_shook_pcb.py`); the router now lays each IC's bypass
#: pair first and keeps 2.5 mm round the mounting holes (HOLE_COPPER_KEEPOUT_R). Re-routed
#: from scratch, the pass moved 147 vias and left 68. None is in the sensor's pads; two are in
#: new parts' pads (`C54.2`, `C55.2`, both AGND, the 22 nF's ground ends, which the
#: order's fill-and-cap covers like every other). GROUND_DROPS_KEEP_OUT_OF_PADS was tried
#: again on this placement, twice, and left `OUT_FILT` open both times, so it stays off.
#:
#: **Round 2 of the 2026-12-08 review: 78, up 10, re-derived, not carried, and not a raise to
#: pass a test.** Placement-only, by ruling: each MCP6004's own 0.1 uF moved beside its pin 4
#: (`gen_shook_pcb.opamp_bypass_cluster()`), row 1 of the detector region laid by hand to
#: make room (the buffer and the max op-amp, the clamp's capacitor under the buffer's), the
#: +3V0REF quad with its capacitor laid at the far end of the sensor shelf's first row, and
#: the gauge ladder's three top resistors turned 180 deg so GAUGE1_REF closes. Re-routed from
#: scratch, the pass moved 135 vias and left 78. None is in the sensor's pads; six are in the
#: turned ladder resistors' pads (three +3V0REF, three taps), all covered by the order's
#: fill-and-cap like every other. The count is chaotic in placement: the trial placements of
#: this round left 65 to 80 (route runs, derived), and only the turned ladder closed the
#: board once the +3V0REF quad's capacitor moved.
VIAS_LEFT_IN_SMD_PADS = 78


#: Whether ground drops (`drop_to_pour()`) keep their via out of EVERY SMD pad, or only the
#: sensor's (`ESCAPE_FIRST_FOOTPRINTS`). fab-prep Task 8b, 2026-12-07: **False, from route runs.**
#: The idea is sound -- the drops run before any signal, so a site beside the pad usually
#: exists then, where the escape pass after the signals finds the pad walled in (19 of the 73
#: vias it left on the closing Task 8b board are AGND drops) -- and it is not the keep-out
#: Task 8 rejected (inside every search, signals included). Derived from route runs on the
#: committed placement, same four ordering attempts ("measured" before Task 8c: nothing here
#: is a measurement of hardware):
#:
#:     every pad, no fallback          AGND (2 pads unreachable) and OUT_FILT open; 55 in pads
#:     every pad, in-pad fallback      OUT_FILT open (attempts 8, 2, 1; repair 0);  56 in pads
#:     the sensor's pads only (this)   closes (10, 6, 2, 1; repair fixes RMS_Z);    73 in pads
#:
#: So it would take the in-pad count from 73 to about 56 if the board closed with it; a
#: placement change that closes OUT_FILT under it is the way to collect that, recorded for
#: Task 7. The in-pad fallback in `drop_to_pour()` stays: with this False it never fires on
#: this board (the sensor's drops all find a site), and it is what makes True safe to try.
GROUND_DROPS_KEEP_OUT_OF_PADS = False


#: Footprints whose pads the escape pass clears first, in every round, so they have first
#: pick of the free sites (fab-prep Task 8b, owner decision 2026-12-07: "the sensor's
#: first"). The ADXL354's LCC: its castellated joints are the ones on this board least able
#: to take a starved fillet, and the sensor is the reason the box exists. Named by footprint,
#: never by designator.
ESCAPE_FIRST_FOOTPRINTS = ("wl-xshook:ADXL354_LCC14",)

#: Whether EVERY search -- signals, ground drops, repair -- keeps its vias out of the pads of
#: the ESCAPE_FIRST_FOOTPRINTS parts (`build_grid()`'s `no_via_refs`), rather than leaving it
#: to the escape pass after routing. fab-prep Task 8c, 2026-12-07: **True.** With Figure 58's
#: pair at each of the sensor's four supply pins, `+3V0REF` has four capacitor pads round the
#: sensor and the route took a via in VSUPPLY's own pad (`U5.11`) that the escape pass could
#: not move (walled in by the six-capacitor column), on a board that otherwise closed. A
#: keep-out in the search was rejected for EVERY pad in Task 8 (it does not close this
#: placement; `escape_vias_from_smd_pads()`'s docstring); for the sensor's fourteen it costs
#: the search one LCC's worth of via sites. The escape pass still runs for every other pad.
SEARCH_KEEPS_VIAS_OUT_OF_ESCAPE_FIRST = True


def refs_with_footprint(pcb_text: str, lib_ids) -> frozenset:
    """The references of every footprint on the board whose library id is in `lib_ids`."""
    out = set()
    for m in re.finditer(r'\(footprint "([^"]+)"', pcb_text):
        if m.group(1) in lib_ids:
            ref = _REF_RE.search(_find_balanced(pcb_text, m.start()))
            if ref:
                out.add(ref.group(1))
    return frozenset(out)


def _via_reaches_pad(p: Pad, x: float, y: float) -> bool:
    """True if a via's pad (`VIA_PAD`) at (x, y) touches or overlaps SMD pad `p`'s copper,
    taking a round pad as its circle and every other shape as its rectangle -- the same
    measure as `tests/test_routing.py::vias_reaching_into_smd_pads()`."""
    if p.shape == "circle":
        gap = math.hypot(x - p.x, y - p.y) - max(p.w, p.h) / 2
    else:
        gap = math.hypot(max(abs(x - p.x) - p.w / 2, 0.0), max(abs(y - p.y) - p.h / 2, 0.0))
    return gap - VIA_PAD / 2 <= 1e-9


def vias_in_smd_pads(router: "Router", pads: list[Pad],
                     first: frozenset = frozenset()) -> list[tuple[tuple, Pad]]:
    """Every (via, pad) where a via of `router` reaches into an SMD pad of its own net, nearest
    pad first, in a fixed order -- vias in the pads of the parts named in `first` ahead of
    every other (`ESCAPE_FIRST_FOOTPRINTS`). A foreign pad cannot occur: `forbidden_via()`
    prevents it."""
    by_net: dict[str, list[Pad]] = defaultdict(list)
    for p in pads:
        if not p.is_th and p.net:
            by_net[p.net].append(p)
    out = []
    for v in router.vias:
        hits = [p for p in by_net.get(v[2], ()) if _via_reaches_pad(p, v[0], v[1])]
        if hits:
            hits.sort(key=lambda p: math.hypot(p.x - v[0], p.y - v[1]))
            out.append((v, hits[0]))
    out.sort(key=lambda t: (t[1].ref not in first, t[0][2], t[0][0], t[0][1]))
    return out


def escape_vias_from_smd_pads(router: "Router", pads: list[Pad],
                              reach_mm: float = ESCAPE_REACH_MM,
                              first: frozenset = frozenset(),
                              size: tuple[float, float] | None = None) -> dict:
    """Move every via that reaches into an SMD pad out of it, dog-bone style (fab-prep Task 8,
    kicad-happy VP-001). Runs once, after routing and repair, on copper that already closes.

    **Why after, and not a keep-out in the search.** The board tents its vias (IPC-4761 Type
    I), but a pad's mask aperture voids the tent wherever a via reaches into the pad, and an
    open barrel in a pad draws solder down the hole at reflow; IPC-4761 allows a via in a pad
    only filled and capped (Type VII, a paid process). The first fix put
    `smd_pad_via_keepout()` into `build_grid()`, so the search could never choose a pad as a
    via site. Measured against this placement it does not close: 21, 20, 25 and 20
    unresolved over the four ordering attempts, against 9, 6 and 0 without it -- the same
    shape fab-prep Task 4 met with a via keep-out under the back art. The router leans on
    pads as via sites because they are the one place a via costs no extra room. So routing is
    left exactly as it was, and this pass then relocates each offending via, one at a time,
    to the nearest legal site, the way a person would fix it by hand:

    * the old via is dropped; a new one goes where `forbidden_via()`, `via_keepout` and the
      SMD-pad keep-out (`smd_pad_via_keepout()`) all allow, reached from the old via's centre
      on `F.Cu` by the router's own A*, inside a `reach_mm` window (so every clearance is the
      router's ordinary model, nothing new);
    * any `B.Cu` track that ended at the old via is carried to the new one by a `B.Cu`-only
      search back to the old centre;
    * an `F.Cu` bridge from the old centre into the pad keeps the pad joined even when the old
      via only overlapped its edge.

    A site is taken only if all three searches succeed. One whose `B.Cu` track cannot follow,
    or whose bridge cannot reach the pad, is a failed site: the via does not move there (a
    via moved without its bridge leaves the pad it served open -- fab-prep Task 8b).

    The old via's copper stays stamped in the grid until the pass ends, which only makes
    later relocations more conservative, never less. So, given the board's `size`, the pass
    then rebuilds the grid from the copper as it now stands (`_rebuild()`) and tries the
    vias it could not move again, round after round while a round still moves one: a site a
    moved via used to cover is free on the next round. `first` names the parts whose vias
    go first in every round (`ESCAPE_FIRST_FOOTPRINTS`). A via with no legal site within
    `reach_mm` is left where it is and reported, not hidden -- see `VIAS_LEFT_IN_SMD_PADS`
    for how many, what they are, and who decides about them.
    """
    stats = {"moved": 0, "stuck": []}
    while True:
        moved, stuck = _escape_round(router, pads, reach_mm, first)
        stats["moved"] += moved
        stats["stuck"] = stuck
        if not moved or not stuck or size is None:
            return stats
        _rebuild(router, pads, *size)


def _escape_round(router: "Router", pads: list[Pad], reach_mm: float,
                  first: frozenset) -> tuple[int, list[str]]:
    """One pass of `escape_vias_from_smd_pads()` over the vias in pads now: (moved, stuck)."""
    g = router.g
    keep = smd_pad_via_keepout(g, pads)
    moved, stuck = 0, []
    r_cells = int(reach_mm / GRID)
    offending = vias_in_smd_pads(router, pads, first)

    for (vx, vy, net), pad in offending:
        nid = router.net_ids[net]
        ox, oy = g.cell(vx, vy)
        width = W_POWER if net in POWER_NETS else W_SIGNAL
        # Any same-net B.Cu track whose centre line passes through the via -- not only one
        # that ENDS there: a later branch may run straight across a via of its own net.
        b_ends = any(s[4] == B_CU and s[6] == net
                     and min(s[0], s[2]) - 1e-9 <= vx <= max(s[0], s[2]) + 1e-9
                     and min(s[1], s[3]) - 1e-9 <= vy <= max(s[1], s[3]) + 1e-9
                     for s in router.segments)
        fvia = router.g.forbidden_via(nid)
        legal = ~(fvia[F_CU] | fvia[B_CU] | g.via_keepout | keep)
        # Every search below stays inside the reach window: a stub is a stub, and an
        # unbounded A* will happily walk 17 mm round an obstacle to reach a site 1 mm away.
        outside = np.ones((g.ny, g.nx), dtype=bool)
        m = r_cells + 2
        outside[max(oy - m, 0):oy + m + 1, max(ox - m, 0):ox + m + 1] = False
        placed = False
        for w in ((width, W_SIGNAL) if width != W_SIGNAL else (W_SIGNAL,)):
            forb = g.forbidden_for(nid, w) | outside
            goals = set()
            for dx in range(-r_cells, r_cells + 1):
                for dy in range(-r_cells, r_cells + 1):
                    x, y = ox + dx, oy + dy
                    if (0 <= x < g.nx and 0 <= y < g.ny and dx * dx + dy * dy <= r_cells * r_cells
                            and legal[y, x]):
                        goals.add((B_CU, x, y))
            tried: set = set()
            while goals - tried and len(tried) < 25:
                path = router._search(net, [(F_CU, ox, oy)], goals - tried, forb,
                                      np.stack([~legal, ~legal]))
                if path is None:
                    break
                sx, sy = path[-1][1], path[-1][2]
                back = None
                if b_ends:
                    back = router._search(net, [(B_CU, sx, sy)], {(B_CU, ox, oy)}, forb, None)
                    if back is None:
                        tried.add((B_CU, sx, sy))
                        continue
                bridge = router._search(net, [(F_CU, ox, oy)], set(router._cells_of(pad, nid))
                                        or {(F_CU, ox, oy)}, forb, None)
                if bridge is None:
                    tried.add((B_CU, sx, sy))
                    continue
                if (vx, vy, net) in router.vias:
                    router.vias.remove((vx, vy, net))
                router._commit(net, path, w)
                # A `B.Cu` track that ran straight THROUGH the old via may run through the new
                # site too; the carried track is then copper the net already has, and laid on
                # top of it it ends mid-track where the old via was -- which KiCad reports as
                # `track_dangling` (GND_SW, the 2026-12-08 reroute). Only new copper is laid.
                if back is not None and not all(router.routed[B_CU, y, x] == nid
                                                for _l, x, y in back):
                    router._commit(net, back, w)
                router._commit(net, bridge, w)
                if w != width:
                    router.narrowed.append((net, pad.ref, pad.num))
                placed = True
                break
            if placed:
                break
        if placed:
            moved += 1
        else:
            stuck.append(f"{net}@{pad.ref}.{pad.num}")
    return moved, stuck


# The entry point stays at the very BOTTOM of this file, and that is not cosmetic. It was
# appended-past once: `repair_failures()` was added below the guard, so running the module as a
# script called `main()` before that definition existed and died with a NameError after a
# twenty-minute route. Importing the module worked fine, which is exactly why the smoke test
# missed it -- it exercised a different invocation path from the real one. Anything added to
# this file goes ABOVE here.
if __name__ == "__main__":
    raise SystemExit(main())
