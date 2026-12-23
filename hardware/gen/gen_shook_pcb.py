"""Generator for hardware/shook/shook.kicad_pcb -- Task 10 Steps 1-3
of docs/superpowers/plans/2026-08-13-wl-shook.md: the wl-xshook board outline,
every footprint placed per hardware/shook/floorplan.md, the four captive-bolt mounting
holes, and every pad's net assigned directly from the schematic's own exported netlist.

**Scope gate, stated here because it is load-bearing, not incidental**: this generator
places. It does not route. Task 9's design review cannot be signed off yet (checklist row
11 needs a physical ADXL354C in hand to confirm pin-1 handedness, and none has been
ordered) -- but that sign-off gates INTERACTIVE ROUTING, not placement: everything this
file produces is mechanically regenerable from wl_xshook/geometry.py and the four already-
committed, already-ERC-clean sheet generators, so a mirrored footprint costs one
regenerate, not a rework. Hand-routing is not regenerable, which is why the gate sits at
Step 4 (a person, in pcbnew) and not here. Do not add copper (`segment`/`via`/`arc`
elements) to this file's output; if you are here to route, stop and re-read
task-10-brief.md's own Step 4.

Prerequisites (in order -- main() checks the netlist exists and fails loudly if it
doesn't; the sheet generators are imported directly, never assumed already-run):
    kicad-cli sch export netlist --format kicadsexpr -o hardware/shook/shook.net \\
        hardware/shook/shook.kicad_sch
    python3 hardware/gen/gen_shook_pcb.py
    kicad-cli pcb upgrade hardware/shook/shook.kicad_pcb

**Order matters** (task-10-brief.md's own words): the netlist above must be exported from
the SAME hardware/shook/shook.kicad_sch being committed alongside this board, not a stale
one left over from an earlier sheet's own bring-up. hardware/shook/shook.net is gitignored
specifically so it can never be committed instead of regenerated.

WHERE FOOTPRINT/VALUE DATA COMES FROM, AND WHY NOT THE NETLIST -- this generator imports
gen_shook_power.build(), gen_shook_frontend.build(), gen_shook_detector.build() and
gen_shook_indicators.build() directly (each returns (sch, refs); `sch.footprints[ref]` and
`sch.values[ref]` are populated as a side effect of that sheet's own generator calling
Sch.place()) rather than parsing a Footprint/Value field out of the exported netlist text,
because check_shook_netlist.py's own parse_netlist() (Task 8, imported below, NOT
reimplemented per this task's own brief) deliberately returns only {reference: {pad:
net}} -- connectivity, not footprint identity. This is the same technique
../wl-sync/hardware/gen/gen_mule_pcb.py uses for its own single-sheet board, extended here
across FOUR sibling sheets: each build() is pure (no file writes -- confirmed by reading
each sheet generator's own main(), which does the writing; build() only constructs and
returns) and each one independently reads its OWN sibling .kicad_sch files off disk to
seed instance-path-prefixes and reference-number starts, so calling all four here, in any
order, reproduces byte-identical footprint/value/reference data to what is already
committed -- confirmed empirically (129 unique references out of 129 total across all four
sheets, zero collisions) before this file was written. What must NOT be read this same
way is each component's schematic UUID: gen_mule_pcb.py's own docstring records the
concrete failure mode (a first version used the in-process `sch` object's own uuids, which
are fresh random uuid4()s per PROCESS, and none of the 72 it wrote matched the committed
.kicad_sch). check_shook_netlist.py exposes no parse_component_uuids() equivalent, so this
generator omits Board.place()'s optional `sch_uuid` cross-link entirely -- Board.place()'s
own docstring confirms that argument is "not required for DRC, the ratsnest, or routing,"
only for pcbnew's own cross-probing convenience, so nothing electrical is lost.

PLACEMENT STRATEGY -- `shelf_fill()` below packs a list of references left-to-right within
a region, wrapping to a new row when the next part would overflow, deriving each part's
own footprint-local courtyard bounding box from the REAL library footprint
(kicad_pcb.footprint_courtyard()) rather than a guessed pitch -- so two parts placed by the
same shelf_fill() call are geometrically guaranteed not to overlap each other, asymmetric
courtyards (RV1's trim pot, JP1/JP2's vertical headers -- none of which are centred on
their own placement origin) included. What shelf_fill() does NOT guarantee is that a shelf
avoids a FIXED point placed outside it (a mounting hole, or U5) -- those are placed first,
individually, and the self_check() collision pass below is what actually confirms nothing
drifted into one.

THE ONE COLLISION THIS BOARD IS SUPPOSED TO HAVE -- BOLT_XY_MM[0] (wl_xshook/geometry.py)
is, by construction (see that module's own docstring and floorplan.md's "Why the bolt sits
where the sensor is"), the SAME point as ACC_XY_MM. A captive-bolt clearance hole and an
8.4 x 8.4mm LCC-14 courtyard centred on the identical (X, Y) necessarily overlap in a 2D
layout check -- there is no hole small enough to avoid this while still landing on that
exact point, and moving the hole would defeat the entire reason it is there (the boss has
to sit directly under the sensor, not merely near it, for the short/stiff load-path
argument in spec Sec.7.2 to hold). This is a real, understood, mechanical-assembly-order
fact, not a layout defect: the hole is drilled into the bare board before U5 is
reflow-soldered on top of it, and the LCC-14 land pattern has no copper at its own
geometric centre for the hole to short against (hardware/README.md's own "Custom symbol
and footprint" section: 14 pads, all on the four package edges, none in the middle).
self_check() below therefore treats exactly this one pair, by name, as an EXPECTED
collision -- printed, not hidden, and asserted present (so a future change that makes it
go away, e.g. someone moving U5, is caught too) -- while every other pairwise overlap on
the board remains a hard failure. Left for a human at physical layout/DFM review, the same
way this project already defers the ADXL354 pin-1 handedness question to a physical
sample rather than guessing (hardware/README.md, "Physical-sample check priority").

A CIRCULAR-COURTYARD GOTCHA FOUND WRITING THIS GENERATOR, NOT DOCUMENTED IN kicad_pcb.py
ITSELF -- kicad_pcb.py's footprint_courtyard() (module docstring, vendored, not edited
here) collects raw (start|end|center|xy) coordinate pairs and reports their min/max as a
bounding box. That is exactly right for a rectangle (4 corner `xy` points) but silently
WRONG for a CIRCLE: an `fp_circle` is stored as one `(center cx cy)` plus one `(end ex ey)`
-- a single point on the circle's own edge, not the circle's full extent -- so the
"bounding box" this helper reports for any circular courtyard is a degenerate,
zero-height sliver from the centre out to that one point, not the true circle. Confirmed
directly against MountingHole:MountingHole_2.2mm_M2 (the footprint this generator uses for
all four bolt holes): footprint_courtyard() returns `(0.0, 0.0, 2.45, 0.0)` -- correct
radius (2.45mm), wrong shape entirely. This is silent: nothing raises, the value just
under-reports the part's real footprint by roughly a factor matching how far off-axis the
query point is, and it propagates into Board.place()'s own `self.courtyards[ref]`
bookkeeping the same way (that dict is built by transforming the same four, in this case
degenerate, corner points). `real_bbox()` below special-cases exactly this (any courtyard
whose raw box has zero width OR zero height is circular; rebuild a true square bbox from
the centre-to-edge distance) rather than trusting `b.courtyards` for round parts. No other
footprint this design places has a circular courtyard (checked: every R/C/diode/IC/
connector/switch/LED courtyard extracted while planning this file came back a proper
non-degenerate rectangle), so this fix is scoped to what was actually verified, not
generalised past it.
"""
from __future__ import annotations

import functools
import itertools
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_shook_netlist import DEFAULT_NET_PATH, parse_netlist  # noqa: E402
from kicad_pcb import (  # noqa: E402
    _COORD_RE,
    _child_tag,
    _split_children,
    Board,
    extract_footprint,
    four_layer_stackup,
    footprint_courtyard,
    footprint_pads,
    place_point,
    read_placed_pads,
)
import gen_shook_power as _power  # noqa: E402
import gen_shook_frontend as _frontend  # noqa: E402
import gen_shook_detector as _detector  # noqa: E402
import gen_shook_indicators as _indicators  # noqa: E402
from silk_labels import place_labels, read_geometry  # noqa: E402
import silk_art  # noqa: E402
from gen_wl_xshook_lib import ADXL354_LEFT, ADXL354_RIGHT  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wl_xshook.geometry import ACC_XY_MM, BOARD_OUTLINE_MM, BOLT_XY_MM, WALL_MM  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "shook"
PCB_PATH = OUT / "shook.kicad_pcb"

W, H = BOARD_OUTLINE_MM

#: The board's drill/place (aux axis) origin: the outline's LOWER-LEFT corner, (0, H) in board
#: coordinates (y down). fab-prep Task 6 fix round 1 (controller ruling, 2026-12-07): PCBWay's
#: centroid frame starts there -- "Even the reverse side of the board uses the lower left corner
#: as the origin's reference point" (help center, "How to create a Centroid File ...", last
#: updated 26/02/2024) and, for KiCad, "place the origin at the bottom left corner of the PCB
#: board frame" ("Generate Position File Centroid File in Kicad", last updated 16/07/2024); both
#: read 2026-12-07. export_fab.py plots the Gerbers, the drill file and the position file from
#: it and refuses a board whose origin is elsewhere. A setup line only: nothing placed or routed
#: depends on it.
PLACE_ORIGIN_MM = (0.0, H)


def set_place_origin(board_text: str, xy: tuple[float, float]) -> str:
    """The board text with `(aux_axis_origin x y)` in its (setup ...), after the tenting line
    kicad_pcb.Board.render() writes (kicad_pcb.py is vendored, so the line is added here)."""
    anchor = "\t\t(tenting front back)\n"
    assert board_text.count(anchor) == 1 and "aux_axis_origin" not in board_text
    return board_text.replace(anchor, f"{anchor}\t\t(aux_axis_origin {xy[0]:g} {xy[1]:g})\n")


#: The smallest `${REFERENCE}` text on a Fab layer, mm. fab-prep Task 6 fix round 2 (controller
#: ruling, 2026-12-07): the top assembly drawing (export_fab.py) is autoscaled onto the board's A3
#: paper and must print every reference at least 1.5 mm tall. KiCad 10.0.5's autoscale puts this
#: 96 mm outline at 3.4944x (read from the plotted PDF), so the stock 0.4 mm F.Fab reference of
#: the 0603/0805 library footprints prints 1.40 mm; 0.5 mm prints 1.75 mm and still fits inside
#: an 0603 body's 1.6 mm F.Fab outline. Fab layers only: copper, silk and the placement are
#: untouched.
FAB_REF_MIN_MM = 0.5

#: Fab references moved off a neighbour's, footprint-local (x, y), mm (fab-prep Task 6 fix round
#: 3): no two references on the assembly drawing may overlap (tests/test_export_fab.py reads
#: their boxes from the PDF). Keyed by function, not designator (fab-prep Task 7 final review):
#: each key is a net, and fab_ref_moves() resolves it to the one part of the given role with a
#: pad on it. Until the 2026-12-08 reroute this was "MAXD_X" at (0, 2): the X axis's
#: max-select diode's stock place, 2 mm above its SOD-123 body, ran into the capacitor
#: reference above it. The reroute's placement cleared that one (the stock place is now free,
#: and the mirror place below runs into the summing resistor's), and put the X converter's
#: 22 nF above the Y axis's diode instead. So the key is "MAXD_Y" (the detector's "max_d" role
#: on MAXD_Y; D4 on this board), and its reference sits on the body's centre, (0, 0): above
#: it runs into the 22 nF's reference, below it into the combiner resistor's (derived from the
#: plotted drawing's reference boxes). The part does not move.
FAB_REF_AT_BY_NET = {"MAXD_Y": (0.0, 0.0)}


def fab_ref_moves(candidates, nets: dict, by_net: dict = FAB_REF_AT_BY_NET) -> dict:
    """{reference: (x, y)} for fab_references(): each net in `by_net` resolved to the one
    reference among `candidates` with a pad on that net (`nets` is parse_netlist()'s
    {reference: {pad: net}}). Fails unless exactly one candidate matches."""
    moves = {}
    for net, at in by_net.items():
        hits = [r for r in candidates if net in nets.get(r, {}).values()]
        assert len(hits) == 1, f"{net}: expected one part with a pad on it, got {hits}"
        moves[hits[0]] = at
    return moves

_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[()]')


def _sexpr_end(text: str, start: int) -> int:
    """The index just past the list that opens at `start`, strings respected."""
    depth = 0
    for tok in _TOKEN.finditer(text, start):
        depth += {"(": 1, ")": -1}.get(tok.group(0), 0)
        if depth == 0:
            return tok.end()
    raise ValueError(f"unbalanced list at {start}")


def fab_references(board_text: str, size: float, moves: dict) -> str:
    """The board text with each footprint's `${REFERENCE}` text on F.Fab or B.Fab made fit for
    the assembly drawing. A footprint excluded from the BOM (`exclude_from_bom`: the mounting
    holes H1-H4 and the test pads TP1, TP2, nothing anyone assembles) loses it -- H1, the captive
    bolt, sits on U5, and its reference overstruck U5's. Any other smaller than `size` is raised
    to it, stroke in proportion (the stock 0.15 ratio); one named in `moves` is placed at that
    footprint-local (x, y), its angle kept. kicad_pcb.py (vendored) copies the library
    footprints in unchanged, so this works on the text, as set_place_origin() does, and reads
    each list to its closing parenthesis, whatever the layout: the generator writes one and
    pcbnew (fill_zones.py) saves another."""
    num = r"(-?\d+(?:\.\d+)?)"
    font = re.compile(rf"\(size\s+{num}\s+{num}\)(\s+)\(thickness\s+{num}\)")
    at = re.compile(rf"\(at\s+{num}\s+{num}((?:\s+{num})?)\)")
    out, i = [], 0
    for fp in re.finditer(r'\(footprint\s+"', board_text):
        if fp.start() < i:
            continue
        end = _sexpr_end(board_text, fp.start())
        block = board_text[fp.start():end]
        ref = re.search(r'\(property\s+"Reference"\s+"([^"]*)"', block).group(1)
        excluded = re.search(r"\(attr\b[^()]*\bexclude_from_bom\b", block) is not None
        parts, j = [], 0
        for m in re.finditer(r'\(fp_text\s+user\s+"\$\{REFERENCE\}"', block):
            e = _sexpr_end(block, m.start())
            text = block[m.start():e]
            if not re.search(r'\(layer\s+"[FB]\.Fab"\)', text):
                continue
            s = m.start()
            if excluded:                       # drop the text and the line it stood on
                s = len(block[:s].rstrip(" \t"))
                s -= block[:s].endswith("\n")
                parts.append(block[j:s])
                j = e
                continue
            f = font.search(text)
            if f and float(f.group(1)) < size:
                h, w, th = float(f.group(1)), float(f.group(2)), float(f.group(4))
                text = (text[:f.start()] + f"(size {size:g} {w * size / h:g}){f.group(3)}"
                        f"(thickness {round(th * size / h, 4):g})" + text[f.end():])
            if ref in moves:
                a = at.search(text)
                x, y = moves[ref]
                text = text[:a.start()] + f"(at {x:g} {y:g}{a.group(3)})" + text[a.end():]
            parts.append(block[j:m.start()] + text)
            j = e
        out.append(board_text[i:fp.start()] + "".join(parts) + block[j:])
        i = end
    return "".join(out) + board_text[i:]

# ===========================================================================
# The stack-up (fab-prep Task 2, 2026-12-06). The owner's decisions (fab-prep design,
# docs/superpowers/specs/2026-12-06-wl-shook-fab-prep-design.md): JLCPCB and PCBWay quoted,
# 1.6 mm, 1 oz copper on all four layers, ENIG, black solder mask, white silkscreen. The
# figures are JLCPCB's build (PCBWay's is not recorded here); they are JLCPCB's own
# build for that order, JLC041611-7628, the one its stack-up choice offers as "No
# requirement" (the default) for 4 layers, 1.6 mm, outer 1 oz, inner 1 oz: top copper 0.035,
# 7628 prepreg 0.203, inner copper 0.030, core 1.03 ("1.1mm 1/1OZ with copper"), inner
# copper 0.030, 7628 prepreg 0.203, bottom copper 0.035; pressed thickness 1.566 mm. Source:
# the impedance-template service behind JLCPCB's impedance calculator and stack-up picker,
#   POST https://cart.jlcpcb.com/api/overseas-shop-cart/v1/shoppingCart/
#        getImpedanceTemplateSettings
#   {"stencilLayer":4,"stencilPly":1.6,"cuprumThickness":1,"insideCuprumThickness":1}
# fetched by wl-sync on 2026-12-05 (its hardware/breakout/fab/README.md section 3; the file
# last touched at wl-sync 85a902b) and copied here unchanged:
# hardware/shook/fab/sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json.
# tests/test_fab_stackup.py reads the layers from that file, not from the literals below.
#
# The inner copper is 0.030 mm finished, not the 35 um the generic stack-up this replaces
# gave. Checked 2026-12-06 (fab-prep Task 2 report): no figure in this repository was
# computed from the inner copper's thickness. The inner layers carry the two AGND planes and
# no track (spec 2026-08-17 Sec.5.1); routing.md's plane figures are areas and polygon
# counts, which a thickness does not change; the 0.4 mm power width is a choice, not an
# IPC-2221 figure, and on the outer layers, whose copper stays 0.035 mm.
#
# epsilon_r 4.4 is JLCPCB's figure for 7628 prepreg ("7628 Prepreg 4.4",
# jlcpcb.com/capabilities/pcb-capabilities, read 2026-12-06); it publishes none for the core,
# and 4.4 is used for it too, as wl-sync does. The mask is 0.6 mil (0.01524 mm) on copper
# ("Copper-surface soldermask thickness | 0.6 mil", jlcpcb.com/help/article/
# User-Guide-to-the-JLCPCB-Impedance-Calculator, read 2026-12-06, "for reference only").
# Nothing on this board is impedance-controlled, so the dielectric figures are recorded, not
# relied on. loss_tangent 0.02 is KiCad's own FR4 figure. The board's (general (thickness))
# stays the ordered 1.6 mm (kicad_pcb.Board.render(), and BOARD_THICKNESS_MM).
# ===========================================================================
STACKUP = four_layer_stackup(
    outer_cu=0.035, inner_cu=0.030, prepreg=0.203, core=1.03,
    prepreg_material="FR4 7628 (JLC041611-7628)", core_material="FR4 core (JLC041611-7628)",
    epsilon_r=4.4, loss_tangent=0.02, mask=0.01524, finish="ENIG",
    mask_color="Black", silk_color="White")

# ===========================================================================
# The silkscreen (fab-prep Task 3, 2026-12-06). The owner orders from PCBWay (5 boards, 1
# assembled; JLCPCB was dropped the same day). PCBWay, pcbway.com/capabilities.html, read
# 2026-12-06: "Minimum Character Height (Legend) 0.8mm" and "Minimum Character Width(Legend)
# 0.15mm" ("Characters of less than 0.15mm wide will be too narrow to be identifiable").
# JLCPCB's figures, kept as the DFM check's for everything PCBWay does not publish stricter
# (hardware/shook/fab/fab-dfm.kicad_dru): line width ">=0.15mm", pad to silkscreen 0.15.
#
# SILK_STROKE_MIN_MM raises every silkscreen stroke this board writes -- the references
# (0.13 before) and the footprints' own outlines (0.12 in KiCad's stock libraries) -- to
# 0.15, through Board.silk_stroke_min, back-ported from wl-sync, whose gen_breakout_pcb.py
# holds the same constant for the same reason. REF_TEXT_MM is the references' height, the
# 0.8 mm Board.place() writes (as wl-sync's does), which is PCBWay's least. JLCPCB's 1.0 mm
# was tried first: 21 of the 156 references then had no clear place, against 13 at 0.8.
# silk_labels.place_labels() picks where each one goes (see that module), after placement
# and without moving any part, and hides the few that have no clear place.
#
# HOW MANY ARE HIDDEN DEPENDS ON THE SOLVER'S MARGIN. silk_labels.LABEL_CLEARANCE keeps a
# label 0.20 mm from pads and other silkscreen, the fabs' 0.15 plus 0.05 against the label
# box being a model: 13 hidden (2026-12-06). At the bare 0.15, 10 would be (C20, R57 and R62
# find places). 0.20 is kept. hardware/shook/floorplan.md, "Hidden silkscreen references",
# lists the 13 by function, and tests/test_placement.py pins the set the same way. Since the
# 2026-12-08 reroute's placement, 14 (D4 shows; R23 and R34, by function the Y converter's bias
# divider top and the SUMV->COMB_AVG resistor, do not).
# ===========================================================================
SILK_STROKE_MIN_MM = 0.15
REF_TEXT_MM = 0.8

# ===========================================================================
# The lab's mark on the back silkscreen (fab-prep Task 4; the owner's decision of 2026-12-06:
# no fabricator's mark, the back carries the lab's branding). The art is wl-style's outlined
# ONE-COLOUR AVATAR, 01-logo/svg/outlined/westerberg-lab-avatar-black.svg, added at wl-style
# b53eb36 ("logo: add an outlined set") and copied unchanged to hardware/shook/art/ (sha256
# ab6f5fa1...623dff0cd; tests/test_silk_art.py). One-colour because silkscreen is one ink:
# BRAND.md section 1's one-colour form swaps the magenta singleton (144 degrees) for an open
# circle. Outlined, so its Newsreader `w` and italic `l` are already paths. The domain lockup
# was ruled out (fab-prep design): its hairlines need >= 0.158 mm per art unit, which makes it
# over 106 mm wide on a 96 mm board.
#
# silk_art.py (vendored from wl-sync) reads the file. Unlike wl-sync's domain lockup, the
# avatar wraps everything in one `<g transform="translate(0.5, 3)">`, which silk_art.parse()
# refuses (it reads no transformed group); avatar_art() lifts that one translate out and
# applies it to every parsed item, so the vendored module stays unchanged.
# ===========================================================================
AVATAR_SVG = OUT / "art" / "westerberg-lab-avatar-black.svg"


def avatar_art(tol: float) -> silk_art.Art:
    """The avatar, parsed by silk_art, in the SVG's own user units (viewBox 0 0 160 160).
    `tol` is the curve-flattening tolerance in art units."""
    svg = AVATAR_SVG.read_text()
    num = r"[-+]?(?:\d+\.?\d*|\.\d+)"
    groups = re.findall(r"<g\b", svg)
    m = re.search(rf'<g transform="translate\(\s*({num})\s*,\s*({num})\s*\)">(.*?)</g>',
                  svg, re.S)
    assert len(groups) == 1 and m, "the avatar was read as ONE translated <g>; it changed"
    tx, ty = float(m.group(1)), float(m.group(2))
    art = silk_art.parse(svg[:m.start()] + m.group(3) + svg[m.end():], tol)
    art.disks = [(cx + tx, cy + ty, r) for cx, cy, r in art.disks]
    art.rings = [(cx + tx, cy + ty, r, w) for cx, cy, r, w in art.rings]
    art.rects = [(x + tx, y + ty, w, h) for x, y, w, h in art.rects]
    art.glyphs = [[[(x + tx, y + ty) for x, y in c] for c in g] for g in art.glyphs]
    return art


# AVATAR_SCALE, mm per art unit. 0.15 makes the avatar's 160-unit box 24.0 mm square, its
#   items 3.3 mm across. Two limits, and the second is the one that binds:
#   - PRINTING. Derived on the art by tests/test_silk_art.py::thinnest_stroke_units()
#     (raster morphology of the glyphs as silk_art paints them; 2.24 units at 0.025 units/px,
#     2.22 at the test's 0.05): no stroke of the `w` or the `l` breaks before an opening by a
#     disk 2.2 units across (0.33 mm here), and the two glyphs are 8.3 units apart (1.25 mm), the open
#     circle's ring 3.74 units (0.56 mm). The avatar has none of the domain lockup's italic
#     hairlines (0.95 units), so the fab-prep design's ">= 0.158 mm/unit" does not apply to
#     it: any scale above 0.15 / 2.2 = 0.07 prints. Only taper tips and notch corners are
#     finer, as in any type: opening and closing at 0.15 mm (1.0 unit) change 0.057 and
#     0.041 mm^2 in all, no piece over 0.039 mm^2.
#   - ROOM. The art, its clear space (BRAND.md section 1: one item diameter, 22 units, all
#     round) and the caption must hold no pad or hole on the back. The widest such strip on
#     this board is between C21's through-hole pad (right edge x 41.29) and R5's (left edge
#     x 72.16): 30.87 mm, so (160 + 2 x 22) units x scale <= 30.87, scale <= 0.1513. No
#     30 mm square anywhere else on the board is free of through-hole pads and the bolt
#     bosses (a search of the placed board, Task 4 report). 0.15 is the round figure under
#     that, 24.0 mm against the owner's "about 25 mm".
# AVATAR_AT: where the art's top-left corner, as seen from the back, lands on the board.
#   Mirrored, so it is the art box's top RIGHT on the board: the box is x 44.75-68.75,
#   y 30.0-54.0, its clear space x 41.45-72.05, y 26.7-57.3 (its edge 0.16 mm clear of C21's
#   pad, 0.11 of R5's, 0.575 of J1's). y puts the art's centre (y 42.0) on the caption's.
#   B.Cu tracks and TENTED vias run under it, under the mask (the controller's ruling,
#   2026-12-06, option (a) of the Task 4 report): no 30 mm square on the routed board is free
#   of vias, and keeping vias out of the mark, or only out from under its ink, left 15 and 8
#   nets unrouted. Silk printed on mask over a tented via is standard; it may print slightly
#   uneven there. So the copper is exactly what it is without the branding, and
#   tests/test_silk_art.py checks that every via under the ink or the caption is tented on
#   B.Mask.
# CAPTION: three lines of KiCad's stroke font, beside the mark on the side that reads as its
#   right from the back (smaller board x), one clear space from the art, left-justified as
#   read from the back. CAPTION_SIZE 1.2 mm, stroke 0.18 (size x 0.15), over PCBWay's 0.8 mm
#   and 0.15 mm. CAPTION_PITCH is the line step. Between C25's pad (bottom y 38.66) and
#   SW2's (top y 46.68), the band this side of the mark that holds no pad.
AVATAR_SCALE = 0.15
AVATAR_AT = (68.75, 30.0)
AVATAR_TOL_MM = 0.005           # chord error of the flattened curves on the board
AVATAR_CLEAR_UNITS = 22         # BRAND.md section 1: clear space = one item diameter d
CAPTION = ("Westerberg Lab", "westerberglab.be", "wl-xshook")
CAPTION_SIZE = 1.2
CAPTION_PITCH = 2.0
CAPTION_TOP = 39.0
# A caption line's width is at most this many CAPTION_SIZEs per character. pcbnew's own
# bounding boxes at 1.2 mm (KiCad 10's PCB_TEXT, fab-prep Task 4): "Westerberg Lab" 14.13 mm,
# "westerberglab.be" 15.44, "wl-xshook" 9.84 -- 0.84, 0.80 and 0.91 per character per mm with
# the stroke included; 1.0 bounds all three.
CAPTION_CHAR_W = 1.0


def avatar_box() -> tuple[float, float, float, float]:
    """The art box on the board (x0, y0, x1, y1), from the SVG's viewBox (AVATAR_AT is its
    top right, the art being mirrored)."""
    x1, y0 = AVATAR_AT
    return (x1 - 160 * AVATAR_SCALE, y0, x1, y0 + 160 * AVATAR_SCALE)


def avatar_clear_box() -> tuple[float, float, float, float]:
    """The art box grown by BRAND.md's clear space on all four sides."""
    c = AVATAR_CLEAR_UNITS * AVATAR_SCALE
    x0, y0, x1, y1 = avatar_box()
    return (round(x0 - c, 6), round(y0 - c, 6), round(x1 + c, 6), round(y1 + c, 6))


def caption_lines() -> list[tuple[str, float, float]]:
    """(text, x, y) for each caption line: x is the line's left edge as read from the back
    (justify left, mirrored), one clear space from the art, so the line runs toward smaller
    board x; y its top."""
    x = avatar_clear_box()[0]
    return [(t, x, round(CAPTION_TOP + k * CAPTION_PITCH, 6)) for k, t in enumerate(CAPTION)]


def caption_box() -> tuple[float, float, float, float]:
    """A box that holds the whole caption, from CAPTION_CHAR_W (an upper bound)."""
    lines = caption_lines()
    x1 = lines[0][1]
    w = max(len(t) for t in CAPTION) * CAPTION_CHAR_W * CAPTION_SIZE
    return (round(x1 - w, 6), CAPTION_TOP, x1,
            round(lines[-1][2] + 1.7 * CAPTION_SIZE, 6))


def avatar_shapes() -> list[tuple]:
    """The avatar as board shapes on the back (AVATAR_*), mirrored to read from the back."""
    art = avatar_art(AVATAR_TOL_MM / AVATAR_SCALE)
    return silk_art.board_shapes(art, AVATAR_AT, AVATAR_SCALE, mirror=True)

MOUNTING_HOLE_FP = ("MountingHole", "MountingHole_2.2mm_M2")  # no pad/net -- this
# design is deliberately floating (single AGND pour, no chassis bond -- spec Sec.5.3,
# floorplan.md), and bonding a mounting hole to AGND would reintroduce exactly the
# ground path it floats to avoid.
#
# CORRECTED 2026-09-12 (Phase 2 Task 1). This comment used to add "the enclosure is
# 3D-printed resin (non-conductive) -- there is nothing conductive for a grounded
# mounting hole to bond to". That was true of a BARE shell and is FALSE once spec
# Sec.4.1's copper-foil liner exists: the interior is then conductive and held at
# AGND, and each boss carries a chair-bolted brass bushing (spec Sec.7.2). The
# CONCLUSION is unchanged and now matters more, but it rests on the float, not on the
# shell's material. The foil, which this comment never reasoned about, is kept off the
# bosses by LINER_KEEPOUT_R_MM in enclosure/gen_enclosure.py.

# ---------------------------------------------------------------------------
# Floorplan regions -- hardware/shook/floorplan.md is the rationale; these are its
# coordinates. Each is (x0, y0, x1, y1) in board mm, interior margin WALL_MM from the
# 96 x 66 outline on every side that isn't a deliberate external-connector edge.
#
# CORRECTED 2026-08-15. This comment used to read: "there are none among these five
# regions' own bulk contents -- J2/J3, the two parts of this design that mate with an
# external cable, both sit inside their region with normal margin too; Task 12's enclosure
# is what aligns a panel cutout to them, not this generator hanging them off the bare board
# edge." That is TRUE FOR J3 and WAS FALSE FOR J2, and the difference is the mating axis,
# not the fact of having a cable. J3 is a VERTICAL BNC: it mates upward, so a lid hole
# reaches it at any setback and an interior placement is genuinely free. J2 is a HORIZONTAL
# USB-C: the plug arrives parallel to the board, so its mouth must be ON the outline or
# nothing can reach it. Packed as an ordinary part it sat 14.95mm inside the edge -- roughly
# 18mm behind the outside of the shell once WALL_MM is added, against ~6.5mm of plug
# engagement. One sentence covering two parts, checked against the one it held for.
# J2 was then reserved at the edge before its region was packed, its position derived by
# board_edge_local_y(); tests/test_placement.py asserts the general form. design-review.md
# row 14. NP-F power (2026-12-06) removed J2 with USB charging, so nothing on this board is
# a horizontal edge connector today; board_edge_local_y() and that test stay for the next.
# ---------------------------------------------------------------------------
REGION_SENSOR = (3.0, 3.0, 49.0, 47.0)      # left column, upper: ADXL354C + 3 HP stages --
# y1 grew from 45.0 (Task 10) once Phase 2's six new axis RF filters (rfi_r/rfi_c, Sec.4.4)
# joined sensor_rest: real content now reaches y=45.7 (was 43.0), and REGION_EXPFACE's own
# y0 chains off the ACTUAL y_sensor_end (main(), below) rather than off this nominal ceiling,
# so this number only has to stay a sane sanity bound for the Sensor shelf itself, not stay
# in lockstep with a second, independently hand-tuned constant below.
REGION_EXPFACE = (3.0, 43.3, 38.0, 66.0)    # bottom band, left: SW1, TEST, 3-LED gauge bar --
# shares its Y-band with REGION_POWER to its right. Its own y0, 43.3 here, is a NOMINAL
# floor -- main() raises it to clear REGION_SENSOR's actual end (y_sensor_end + 0.5; 46.18
# today), see main()'s own "Experimenter face" section.
#
# x1 MOVED 59.0 -> 38.0 AT NP-F POWER (2026-12-06, plan Task 2), handing 21 mm of this
# band to REGION_POWER. Why, measured rather than assumed:
#   - REGION_POWER's new content (pack entry, ideal diode, 4 x D8 holdover cells and their
#     SOIC-16 balancer, PNP300 inrush resistor, LDO and reference) is ~770 mm^2 of
#     courtyard against the 735 mm^2 its old 33 x 23 mm box held after H4 -- it could not
#     fit at any packing. A single tallest-first pack ran to y=83.8 at 33 mm wide, and to
#     y=72.4 at every boundary from x=45 down to x=31.
#   - This region lost J2 (10.74 x 8.25 mm, plus its 1.2 mm reservation), the CM choke,
#     the USB TVS, the CC pull-downs and entry cap, the charge-status LED and resistor, and
#     the whole USB-CONNECTED indicator (MMBT3904, 5 mm THT LED, two resistors): ~285 mm^2
#     of courtyard is all that remains here (SW1 grew: the EG1218 is 12.6 mm long).
#   - The window is narrow and both edges are measured: below x1=37.15 SW2 no longer fits
#     beside H2 on this region's first row and the pack runs to y=70.2; above px0=39.9 the
#     power strip (J1 + the bank row, 53.1 mm) no longer fits one row. 38.0 / 39.0 leaves
#     0.85 mm here and 0.9 mm there.
REGION_DETECTOR = (52.0, 3.0, 93.0, 45.0)   # right column, upper: RMS/max/combiner/LPF
REGION_OUTPUT = REGION_DETECTOR             # BNC/clamp/series-R are packed INTO the same
# shelf_fill() call as the rest of the detector region (see main()) -- three small parts
# tacked onto a 51-part sorted pack cost far less board area than a separate region with
# its own row-wrap overhead would (see shelf_fill()'s own docstring for the measured
# effect of exactly this kind of fragmentation). floorplan.md still documents "Output
# edge" as its own conceptual region -- the BNC/clamp/series-R trio ends up together and
# distinct from the rest of the detector chain because they are the last, tallest-first,
# items placed and floorplan.md's own rationale (protection at the connector) is about
# adjacency, which sorted packing does not break.
REGION_POWER = (39.0, 43.0, 93.0, 66.0)     # bottom band, right: NP-F pack entry, ideal
# diode, holdover bank, LDO, reference. Shares its Y-band with REGION_EXPFACE to its left.
#
# x0 MOVED 60.0 -> 39.0 AT NP-F POWER (2026-12-06) -- see REGION_EXPFACE for the
# measurements. This region now starts LEFT of REGION_SENSOR's right edge (49.0), so for
# x < 49 it shares a column with the sensor shelf; main() keeps power parts out of the
# sensor's band there (y < y_sensor_end + 0.5) with an explicit obstacle, and self_check()
# verifies every courtyard pairwise regardless. The doubler cluster that used to bound this
# region from its far corner is gone with the doubler.
assert WALL_MM == 3.0, "region margins below are hand-tuned to WALL_MM=3.0; re-check them"

#: Y at which the sensor region's own shelf_fill() call (main(), below) starts packing
#: U5's sibling components -- named rather than left as the inline literal it used to be
#: (Task 12c fix round 1), because this Y answers the same physical question as a
#: constant that lives in a DIFFERENT file: how far the enclosure's captive-bolt boss
#: under the sensor (enclosure/gen_enclosure.py's BOSS_D_MM, centred at ACC_XY_MM) reaches
#: toward these parts. 25.0 clears U5's own 8.4mm courtyard (reaches to y=22.2, see
#: shelf_fill()'s own call below) with 2.8mm to spare -- the requirement this figure was
#: originally picked against -- and separately clears the boss's own y=23.75 reach
#: (ACC_XY_MM[1] + BOSS_D_MM/2 = 18.0 + 5.75) by 1.25mm, tighter than the 2.8mm/2.0mm
#: margins either individual clearance suggests, because BOSS_D_MM grew (10.0mm to
#: 11.5mm) at Task 12c while this literal did not move. That second margin used to be
#: enforced only by a comment in each file, in a project that has already had one of those
#: comments go stale (see enclosure/README.md's "Also fixed: the stale footnote") --
#: tests/test_enclosure.py::test_sensor_shelf_start_still_clears_the_grown_boss now checks
#: it directly, importing this constant and BOSS_D_MM independently, without either one
#: moving from where it already lives (BOSS_D_MM staying in enclosure/gen_enclosure.py
#: rather than joining wl_xshook.geometry was reviewed and reaffirmed at Task 12c/fix round
#: 1 -- see that constant's own comment).
SENSOR_SHELF_Y0_MM = 25.0

#: The swap marker's hold timer (plan Task 4, 2026-12-06): the TLV7032, its 2.2 uF film hold
#: capacitor and nine small parts, packed as one grid_cluster(). It does NOT fit the Detector
#: region, measured rather than assumed: the region's content ran from y=39.4 to 46.9 with
#: the cluster in it (60.7 in its taller shape), against 41.0 -- the most it can reach before
#: REGION_POWER's chained y0 moves, and the Power corner has 0.5 mm of its own slack. Widening
#: REGION_DETECTOR into the 3 mm gap beside the sensor shelf (x0 52 -> 49.5) still ran to
#: 46.3-46.9 (the H3 hole and the tall first rows waste the width, not the region's area).
#: The board has no other free area outside the Sensor corner's top band (floorplan.md, "Why
#: every indicator faces the experimenter": x 3..49, y 3..25, holding only U5).
#:
#: floorplan.md declined that band because the lid's clamp pillar descends into it and a part
#: under the pillar must be reasoned against its Z-profile. This box avoids the question
#: instead of answering it: it is DISJOINT IN XY from everything the band is reserved for, so
#: no part height matters. The pillar's fat stage is a PILLAR_FAT_D_MM (8.0) circle at
#: enclosure/gen_enclosure.py's sensor_clamp_centre() = (24.0, 13.625), reaching x = 28.0;
#: U5's courtyard reaches x = 28.2; the captive-bolt boss (under the board, BOSS_D_MM 11.5
#: at (24, 18)) reaches x = 29.75. x0 = 34.0 clears all three by >= 4.25 mm, and y1 stops
#: above SENSOR_SHELF_Y0_MM. tests/test_placement_generator.py asserts both against the
#: enclosure's own constants. The hold timer is slow DC logic -- PACK_SENSE (a static
#: divider), HOLD (tau = R x C = 1.27 s; the hold it sets is 2.04 s nominal, 1.60-2.69 s worst
#: case, npf_budget.t_hold_s()), and outputs that switch only at a swap -- so its distance from the
#: output buffer costs nothing; only the SPDT has to sit at the buffer (see main()).
#:
#: y1 MOVED 15.0 -> 24.0 (Task 5 controller ruling C1, 2026-12-06) for the rail-failure
#: override -- a TLV7041 SOT-23-5, its VBAT divider and bypass cap, detector-sheet parts that
#: switch the marker level. REGION_DETECTOR and REGION_POWER both measured full (the power
#: shelf could no longer place the pack-entry cluster with it). The XY-disjointness argument
#: above depends only on x0 = 34.0, which did not move; y1 still stops above
#: SENSOR_SHELF_Y0_MM (25.0). The override is DC logic that changes state only when the
#: holdover runs out, so its distance from the SPDT (MARK_V) costs nothing.
REGION_MARKER = (34.0, 3.0, 49.0, 24.0)


# ---------------------------------------------------------------------------
# THE BNC PLUG'S COUPLING-NUT KEEP-OUT (NP-F power Task 6, fix round 2)
# ---------------------------------------------------------------------------
# The BNC is a VERTICAL PCB jack: the mating plug arrives from above, and its knurled coupling
# nut slides DOWN over the jack's barrel to engage the bayonet studs. Task 7 found two 13 mm
# averaging film caps 6.7 and 7.1 mm from the BNC's axis -- under that nut. Every number of
# the rule below is sourced:
#
# - The nut's diameter: the widest of three straight 50-ohm BNC cable plugs whose drawings
#   were retrieved on 2026-12-06 -- MilesTek MTCN0001 Rev 1 (2018), "Width/Dia. 0.571 in
#   [14.50 mm]"; MilesTek MTCN0004, 0.57 in [14.48 mm]; L-com BAC836A-58 Rev G (07/27/07),
#   coupling nut "dia .54 [13.7]". A plug's widest part IS its coupling nut.
# - How far DOWN the nut comes: MIL-STD-348B (2014) Figure 301-2, "Interface, series BNC,
#   socket contact" -- the jack this board carries -- dimension S, measured from the jack's
#   outer-conductor front face back along the barrel, minimum .414 in (10.52 mm), Note 2:
#   "Clearance for mating connector coupling nut." Any compliant jack keeps that length clear
#   for the nut, so a nut may legitimately occupy it: the nut's lowest edge can reach the
#   front face minus 10.52 mm. This is the interface standard's envelope, not one plug's
#   measured length -- conservative by construction, which is the side to err on for a
#   collision that happens at first mating.
# - The front face's height above the board: 13.70 mm, the BNC's own entry in
#   enclosure/gen_enclosure.py's PART_HEIGHTS_MM (TE customer drawing C-1478204 Rev C).
#
# So the nut's lowest mated edge is 13.70 - 10.52 = 3.18 mm above the board, and no part
# taller than that may have its courtyard inside a circle of 14.50/2 + 1.0 = 8.25 mm round the
# BNC's axis. Heights come from PART_HEIGHTS_MM itself (part_heights_mm() below), so a part
# re-selected there moves this rule with it. tests/test_placement.py::
# test_no_tall_part_stands_under_the_bnc_plugs_coupling_nut checks the committed board.
BNC_FOOTPRINT = "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
BNC_PLUG_NUT_OD_MM = 14.50            # MilesTek MTCN0001 Rev 1, widest of the three sourced
BNC_NUT_CLEARANCE_S_MIN_MM = 10.52    # MIL-STD-348B Fig. 301-2, dim S min, Note 2
BNC_NUT_KEEPOUT_MARGIN_MM = 1.0       # controller ruling, Task 6 fix round 2
#: When a keep-out pushes an EMPTY shelf row down, the row restarts at the circle's clearing Y
#: rounded UP to this step (shelf_fill()). MEASURED, not derived. The averaging-caps row is the
#: one row it moves (circle clears at y = 16.75), and five row tops were routed on 2026-12-06,
#: the board otherwise identical:
#:     16.751  the exact clearing Y                          MARK_V unrouted
#:     16.775  cap pads on the router's 0.125 mm grid         RMS_X unrouted
#:     16.875                                                 RMS_Y unrouted
#:     17.0    this step                                      88/88, attempt 3 of 4
#:     17.6    stepping by the shelf's own 1.2 mm pad         MARK_V, RMS_X unrouted
#: The routing is chaotic in placement (task-6-report.md); this is the value that closes it, and
#: it only ever moves a row further from the nut, never nearer.
KEEPOUT_ROW_STEP_MM = 0.5

_ENCLOSURE_SRC = Path(__file__).resolve().parents[2] / "enclosure" / "gen_enclosure.py"


def part_heights_mm() -> dict[str, tuple[float, str]]:
    """enclosure/gen_enclosure.py's PART_HEIGHTS_MM -- `{footprint lib id: (height above the
    board's top face, source)}` -- read from that file's own source rather than imported,
    because importing the enclosure generator imports build123d, and the board generator must
    not need the CAD stack. Only the two assignments the dict depends on (`_STOCK` and
    `PART_HEIGHTS_MM`) are executed; the table stays where it lives and is the one source of
    truth for both the lid and this keep-out."""
    import ast

    tree = ast.parse(_ENCLOSURE_SRC.read_text())
    wanted = [n for n in tree.body if isinstance(n, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id in ("_STOCK", "PART_HEIGHTS_MM")
                      for t in n.targets)]
    assert len(wanted) == 2, (
        f"expected _STOCK and PART_HEIGHTS_MM in {_ENCLOSURE_SRC}, found {len(wanted)}")
    ns: dict = {}
    exec(compile(ast.Module(body=wanted, type_ignores=[]), str(_ENCLOSURE_SRC), "exec"), ns)
    return ns["PART_HEIGHTS_MM"]


# ---------------------------------------------------------------------------
# THE SENSOR'S OWN CAPACITORS, AND WHAT MAY STAND UNDER THE LID'S CLAMP PILLAR
# (fab-prep Tasks 8b and 8c, 2026-12-07)
# ---------------------------------------------------------------------------
# Until Task 8b the band round the sensor held the sensor alone (floorplan.md, "What did not
# change"): the lid's clamp pillar comes down into it, and nothing modelled what may stand
# under the pillar, so nothing did. Its three 0.1 uF capacitors went to the sensor shelf with
# the rest of the sheet, 19-33 mm from the pins they serve (kicad-happy DC-001, fab-prep
# Task 8). The ADXL354 data sheet (Rev. B, p. 10, Table 8, pins 8 and 10): V1P8DIG and
# V1P8ANA -- "This pin requires a decoupling capacitor." Owner decision 2026-12-07, "Move them
# close": the capacitors go beside the pins, under a per-part height model of the pillar and
# the boss. Task 8c (owner, the same day): the sheet now carries the whole of Figure 58 (p. 22)
# -- 0.1 uF in parallel with 1 uF at EACH of the four supply pins; Task 8b's text said the
# figure drew "one at each supply pin", which misread it -- and each pair stands beside its own
# pin. Data-sheet pages are the Rev. B PDF's, read 2026-12-06 from a local copy not kept in the
# repo.

#: The most a sensor supply pin may be from the pad of a capacitor serving it, pad centre to
#: pad centre, mm. THE LAB'S RULE, NOT ADI'S: the data sheet (Rev. B, p. 10, Table 8; p. 22,
#: Figure 58) says the capacitors are required and draws them, and states no distance. Derived
#: from the parts: the sensor's courtyard reaches 1.40 mm past its pad centres (4.20 - 2.80,
#: ADXL354_LCC14), an 0603's pad centre sits 0.705 mm inside its own courtyard (1.48 - 0.775),
#: and CLUSTER_GAP is 0.15 -- so 2.255 mm is the nearest a capacitor outside the sensor's
#: courtyard can come, straight out from the pin. 3.0 mm allows that, plus the 0.17 mm
#: stagger two capacitors on pins 1.27 mm apart need, and not one more part's width: a
#: capacitor one position further out lands 3.7 mm or more away. Same reasoning, and the same
#: kind of figure, as tests/test_placement.py's LTC1966_SUPPORT_CAP_MAX_MM (4.0 mm round a
#: smaller package). Task 8b's VDDIO allowance (SENSOR_VDDIO_MAX_MM, 9.25 mm to VSUPPLY's
#: capacitor across the package) is retired with Task 8c: VDDIO has its own pair.
SENSOR_DECOUPLING_MAX_MM = 3.0

#: The sensor's four supply pins, by data-sheet name, and the pair of capacitors ADI draws at
#: each, nearest first. ADXL354 data sheet Rev. B, p. 22, Figure 58 "ADXL354 Application
#: Circuit" (read 2026-12-06 from a local copy not kept in the repo; the drawing rendered and
#: checked): 0.1 uF in parallel with 1 uF from each of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO to
#: ground. The figure draws no distance and no order; the 0.1 uF nearest the pin is ADI's and
#: the industry's convention (the smaller capacitor has the lower mounting inductance and works
#: highest in frequency), followed here and checked by tests/test_placement.py.
SENSOR_SUPPLY_PINS = ("VSUPPLY", "V1P8ANA", "V1P8DIG", "VDDIO")
FIGURE_58_PAIR = ("0.1uF", "1uF")

#: The allowance, mm, for the two capacitors at the ends of the column right of the sensor --
#: the 1 uF of VSUPPLY and of V1P8DIG. DERIVED, not measured, from the parts: three supply pins
#: on the sensor's right column (VSUPPLY, V1P8ANA, V1P8DIG) need six 0603s, and they stack at
#: the 1.46 mm courtyard height plus CLUSTER_GAP 0.15 = 1.61 mm, which is 1.625 mm (13 steps)
#: on the router's 0.125 mm grid (SENSOR_CAP_GRID_MM): 8.125 mm from the first to the sixth.
#: The three pins span only 3.81 mm, so the two end capacitors sit (8.125 - 3.81) / 2 = 2.16 mm
#: beyond the end pins along the column, and 2.30 mm out from them across it (the column's
#: snapped x): 3.15 mm, and up to 3.20 mm once the column's start is on the grid. Not one of
#: the six can be nearer the sensor without leaving the column (above or below the sensor's
#: courtyard every position is 3.17 mm or more from these pins). 3.25 mm rounds 3.20 up. Every
#: 0.1 uF, and the 1 uF of V1P8ANA and of VDDIO, keep SENSOR_DECOUPLING_MAX_MM.
SENSOR_COLUMN_END_MAX_MM = 3.25

#: {(pin, capacitor value): the most its pad may be from the pin, mm}: the lab's rule, bar the
#: two named column-end allowances.
SENSOR_CAP_MAX_MM = {
    **{(pin, value): SENSOR_DECOUPLING_MAX_MM
       for pin in SENSOR_SUPPLY_PINS for value in FIGURE_58_PAIR},
    ("VSUPPLY", "1uF"): SENSOR_COLUMN_END_MAX_MM,
    ("V1P8DIG", "1uF"): SENSOR_COLUMN_END_MAX_MM,
}


@dataclass(frozen=True)
class SensorBand:
    """The lid's clamp pillar and the captive-bolt boss under the sensor, in board mm."""
    pillar_xy: tuple[float, float]   # the pillar's axis (sensor_clamp_centre())
    neck_r: float                    # PILLAR_NECK_D_MM / 2 -- reaches the board's top face
    fat_r: float                     # PILLAR_FAT_D_MM / 2 -- from step_h above the board up
    step_h: float                    # PILLAR_NECK_H_MM: the fat stage's step above the board
    clearance: float                 # PILLAR_CLEARANCE_MM, the pillar's own process margin
    boss_xy: tuple[float, float]     # boss_centres()[0], the boss under the sensor
    boss_r: float                    # BOSS_D_MM / 2 -- under the board's bottom face


#: The names enclosure_sensor_geometry() executes out of enclosure/gen_enclosure.py: the
#: constants the pillar and boss are built from, and the two functions that place them.
_SENSOR_BAND_NAMES = ("BOSS_D_MM", "U5_BODY_HALFWIDTH_MM", "U5_BODY_MAX_HEIGHT_MM",
                      "PILLAR_CLEARANCE_MM", "PILLAR_NECK_D_MM", "PILLAR_CENTRE_R_MM",
                      "PILLAR_NECK_H_MM", "PILLAR_FAT_D_MM")
_SENSOR_BAND_FUNCS = ("boss_centres", "sensor_clamp_centre")


def enclosure_sensor_geometry() -> SensorBand:
    """The pillar and the boss as enclosure/gen_enclosure.py builds them -- read from that
    file's own source the way part_heights_mm() reads PART_HEIGHTS_MM (importing it would
    import build123d), never restated here. Only the constants named in _SENSOR_BAND_NAMES
    and the two functions in _SENSOR_BAND_FUNCS run, with wl_xshook.geometry's ACC_XY_MM and
    BOLT_XY_MM, which they import there too. tests/test_placement.py::
    test_the_sensor_band_model_reads_the_enclosures_own_geometry checks the result against
    the enclosure module itself."""
    import ast

    tree = ast.parse(_ENCLOSURE_SRC.read_text())
    wanted = [n for n in tree.body
              if (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name)
                                                    and t.id in _SENSOR_BAND_NAMES
                                                    for t in n.targets))
              or (isinstance(n, ast.FunctionDef) and n.name in _SENSOR_BAND_FUNCS)]
    assert len(wanted) == len(_SENSOR_BAND_NAMES) + len(_SENSOR_BAND_FUNCS), (
        f"found {len(wanted)} of the pillar/boss definitions in {_ENCLOSURE_SRC}")
    ns: dict = {"ACC_XY_MM": ACC_XY_MM, "BOLT_XY_MM": BOLT_XY_MM}
    exec(compile(ast.Module(body=wanted, type_ignores=[]), str(_ENCLOSURE_SRC), "exec"), ns)
    return SensorBand(
        pillar_xy=tuple(ns["sensor_clamp_centre"]()), neck_r=ns["PILLAR_NECK_D_MM"] / 2,
        fat_r=ns["PILLAR_FAT_D_MM"] / 2, step_h=ns["PILLAR_NECK_H_MM"],
        clearance=ns["PILLAR_CLEARANCE_MM"], boss_xy=tuple(ns["boss_centres"]()[0]),
        boss_r=ns["BOSS_D_MM"] / 2)


def has_through_hole_leads(lib: str, mod: str) -> bool:
    """True if the footprint has a plated through-hole pad: a lead that comes out of the
    board's bottom face. An unplated hole (a mounting hole) has no lead."""
    return any(_child_tag(c) == "pad" and re.match(r'\(pad\s+"[^"]*"\s+thru_hole\b', c)
               for c in _split_children(extract_footprint(lib, mod)))


def sensor_band_conflicts(parts, band: SensorBand) -> list[str]:
    """What the lid's clamp pillar or the captive-bolt boss would meet. `parts` are
    (name, courtyard box (x0, y0, x1, y1), height above the board in mm, has through-hole
    leads[, on the bottom face]). The model, per part, in the enclosure's own geometry:

    - the pillar's NECK reaches the board's top face, so no courtyard may come within
      neck_r + clearance of its axis, whatever the part's height;
    - its FAT stage steps out `step_h` above the board (PILLAR_NECK_H_MM, sized for the
      sensor's own 2.25 mm package plus the clearance), so a courtyard within fat_r +
      clearance of the axis must belong to a part no taller than step_h - clearance;
    - the BOSS is under the board's bottom face, so it meets nothing that sits on the top
      face; it meets a through-hole part's leads, so no part with them may have its
      courtyard within boss_r + clearance of the boss's axis.
    - a part ON THE BOTTOM FACE (the optional fifth field, fab-prep Task 8c; this board has
      none -- every placement is F.Cu) is the other way round: the pillar is above the board
      and cannot meet it, and the boss meets it whatever it is, so no bottom-face courtyard
      may come within boss_r + clearance of the boss's axis.

    A courtyard stands for the part's footprint in XY (conservative: it is larger than the
    body). The lid's own underside is INNER_H_MM up, above every part here (enclosure tests).
    """
    out = []
    px, py = band.pillar_xy
    for name, box, height, tht, *side in parts:
        if box is None:
            continue
        if side and side[0]:
            if rect_circle_gap(box, *band.boss_xy) < band.boss_r + band.clearance:
                out.append(f"{name}: on the board's bottom face over the captive-bolt boss "
                           f"(radius {band.boss_r} + {band.clearance} mm round {band.boss_xy})")
            continue
        gap = rect_circle_gap(box, px, py)
        if gap < band.neck_r + band.clearance:
            out.append(f"{name}: courtyard {gap:.2f} mm from the clamp pillar's axis, under "
                       f"its neck (radius {band.neck_r:.3f} + {band.clearance} mm)")
        elif gap < band.fat_r + band.clearance and height > band.step_h - band.clearance + 1e-9:
            out.append(f"{name}: {height} mm tall under the clamp pillar's fat stage (step "
                       f"{band.step_h} mm above the board, {band.clearance} mm clearance)")
        if tht and rect_circle_gap(box, *band.boss_xy) < band.boss_r + band.clearance:
            out.append(f"{name}: through-hole leads over the captive-bolt boss (radius "
                       f"{band.boss_r} + {band.clearance} mm round {band.boss_xy})")
    return out


def self_check_sensor_band(b: Board, footprints: dict, sensor_ref: str, hole_ref: str,
                           bottom: frozenset = frozenset()) -> None:
    """Every placed part against sensor_band_conflicts(), heights from PART_HEIGHTS_MM. The
    sensor and the bolt hole under it are what the pillar and boss are built round. `bottom`
    names the parts placed on B.Cu (main() passes it from its own place() calls)."""
    band = enclosure_sensor_geometry()
    heights = part_heights_mm()
    parts = [(ref, real_bbox(b, footprints, ref), heights[footprints[ref]][0],
              has_through_hole_leads(*footprints[ref].split(":", 1)), ref in bottom)
             for ref in sorted(b.ref_positions) if ref not in (sensor_ref, hole_ref)]
    bad = sensor_band_conflicts(parts, band)
    assert not bad, "parts the clamp pillar or the sensor boss would meet:\n  " + "\n  ".join(bad)
    print(f"sensor band: pillar at {band.pillar_xy}, boss at {band.boss_xy} -- every part clears")


#: The grid the sensor's capacitors are placed on: the router's (`shook_router.GRID`, 0.125 mm),
#: so their pad rows sit on its search lines. fab-prep Task 8b: unsnapped, the board did not
#: close (`BIAS_Z` left open on every attempt; see hardware/shook/floorplan.md). Stated, not
#: imported, because the generator does not import the router; `tests/test_placement.py`
#: checks the two agree.
SENSOR_CAP_GRID_MM = 0.125


def _slot_positions(items, g: float, gap: float):
    """Grid positions along a column or row for `items`, in order: each item is
    (half its courtyard along the line, d(position mm) -> its pad's distance to its pin mm,
    target position mm). Neighbours keep `gap` between courtyards; every position is a multiple
    of `g`. Exact in two passes over the grid near each target (+/- 4 mm): the least possible
    worst distance first, then -- holding to it -- the least total. Returns (positions mm,
    distances mm)."""
    win = math.ceil(4.0 / g)
    cands = [list(range(round(t / g) - win, round(t / g) + win + 1)) for _h, _d, t in items]
    dist = [{n: d(n * g) for n in c} for (_h, d, _t), c in zip(items, cands)]
    pitch = [math.ceil((a[0] + b[0] + gap) / g - 1e-9) for a, b in zip(items, items[1:])]

    def best(cost, cap):
        """{n: (cost so far, previous n)} for the last item, positions with distance <= cap."""
        layer = {n: (cost(None, dist[0][n]), None) for n in cands[0] if dist[0][n] <= cap}
        layers = [layer]
        for i in range(1, len(items)):
            nxt = {}
            for n in cands[i]:
                if dist[i][n] > cap:
                    continue
                prev = [(v[0], m) for m, v in layers[-1].items() if m <= n - pitch[i - 1]]
                if prev:
                    c, m = min(prev)
                    nxt[n] = (cost(c, dist[i][n]), m)
            layers.append(nxt)
        return layers

    worst = best(lambda c, d: d if c is None else max(c, d), math.inf)
    assert worst[-1], "no arrangement of the sensor's capacitors fits the grid window"
    limit = min(v[0] for v in worst[-1].values()) + 1e-9
    total = best(lambda c, d: d if c is None else c + d, limit)
    n = min(total[-1], key=lambda k: (total[-1][k][0], k))
    picks = [n]
    for layer in reversed(total[1:]):
        n = layer[n][1]
        picks.append(n)
    picks.reverse()
    return [k * g for k in picks], [dist[i][k] for i, k in enumerate(picks)]


def sensor_decoupling_layout(footprints: dict, nets: dict, values: dict, sensor: str,
                             serves: dict[str, str], at: tuple[float, float]
                             ) -> list[tuple[str, float, float, int]]:
    """(ref, x, y, rot) for the sensor's capacitors, each beside the supply pin it serves, for
    the sensor placed at `at`, rotation 0. `serves` is {capacitor: data-sheet pin name}, the
    schematic generator's own record (gen_shook_frontend.py, refs["sensor_c_pin"]) -- the
    netlist cannot say it, because VSUPPLY and VDDIO are the same net. Each pin must have
    exactly Figure 58's pair (FIGURE_58_PAIR) between its net and AGND.

    Capacitors for pins on the sensor's left or right column stand in one column of 0603s
    beside it, their courtyards CLUSTER_GAP off the sensor's; for pins on its top or bottom
    row, in one row above or below it. Each is turned so its pad on the pin's net is the one
    nearer the pin (its other pad is AGND). Along the column or row they keep CLUSTER_GAP
    between courtyards, on the router's grid (SENSOR_CAP_GRID_MM), at the positions
    _slot_positions() finds; across it, rounded AWAY from the sensor, never into its gap. Each
    pin's two may stand in either order along the line; every order is tried, and the one kept
    puts each 0.1 uF nearer its pin than its 1 uF (ADI's convention), then has the least worst
    distance, then the least total. Every offset comes from the library footprints."""
    pin_no = {name: num for num, name, _t in ADXL354_LEFT + ADXL354_RIGHT}
    slib, smod = footprints[sensor].split(":", 1)
    scrt = local_courtyard(slib, smod)
    spads = footprint_pads(slib, smod)
    g = SENSOR_CAP_GRID_MM
    assert sorted(set(serves.values())) == sorted(SENSOR_SUPPLY_PINS), serves
    groups: dict = {}   # (on a column?, side) -> [(pin name, pin board xy, caps nearest-first)]
    for name in SENSOR_SUPPLY_PINS:
        num = pin_no[name]
        net = nets[sensor][num]
        (pin,) = spads[num]
        caps = sorted((c for c, p in serves.items() if p == name),
                      key=lambda c: FIGURE_58_PAIR.index(values[c]))
        assert [values[c] for c in caps] == list(FIGURE_58_PAIR), (
            f"{name}: capacitors {caps} are not Figure 58's pair {FIGURE_58_PAIR}")
        for c in caps:
            assert sorted(nets[c].values()) == sorted([net, "AGND"]), (
                f"{c} serves {name} but is on {sorted(nets[c].values())}, not {net}/AGND")
        column = abs(pin[0]) > abs(pin[1])
        side = 1 if (pin[0] if column else pin[1]) > 0 else -1
        groups.setdefault((column, side), []).append(
            (name, (at[0] + pin[0], at[1] + pin[1]), caps))
    out = []
    for (column, side), pins in sorted(groups.items()):
        a_ax, c_ax = (1, 0) if column else (0, 1)   # along-axis index, across-axis index
        pins.sort(key=lambda p: p[1][a_ax])
        geo = {}
        for _name, _xy, caps in pins:
            for c in caps:
                clib, cmod = footprints[c].split(":", 1)
                cx0, cy0, cx1, cy1 = local_courtyard(clib, cmod)
                assert abs(cx0 + cx1) < 1e-9 and abs(cy0 + cy1) < 1e-9, f"{c}: courtyard off-centre"
                (cpad_num,) = [n for n, nn in nets[c].items() if nn != "AGND"]
                (cpad,) = footprint_pads(clib, cmod)[cpad_num]
                assert cpad[1] == 0 and cpad[0] != 0, f"{c}: pads are not along its own x"
                # 0603s lie along x either way; in a column their height runs along it
                geo[c] = dict(along=cy1 if column else cx1, across=cx1 if column else cy1,
                              pad=abs(cpad[0]), pad_x=cpad[0])
        edge = scrt[2] if side > 0 else scrt[0]
        if not column:
            edge = scrt[3] if side > 0 else scrt[1]
        across = at[c_ax] + edge + side * (CLUSTER_GAP + max(v["across"] for v in geo.values()))
        across = (math.ceil(across / g - 1e-9) if side > 0 else math.floor(across / g + 1e-9)) * g

        def pad_distance(c, pin_xy, u):
            """Pin to the cap's net pad for the cap centred at `u` along the line."""
            if column:   # net pad faces the sensor, across
                pad = (across - side * geo[c]["pad"], u)
                return math.dist(pad, pin_xy)
            off = abs(u - pin_xy[0])   # in a row: the nearer of its two pads
            return math.hypot(abs(off - geo[c]["pad"]), across - pin_xy[1])

        options = []
        for flips in itertools.product((False, True), repeat=len(pins)):
            order = []   # (cap, pin xy, 0.1 uF?)
            for (_name, xy, caps), flip in zip(pins, flips):
                pair = [(caps[0], xy, True), (caps[1], xy, False)]
                order += pair[::-1] if flip else pair
            items = [(geo[c]["along"], functools.partial(pad_distance, c, xy), xy[a_ax])
                     for c, xy, _n in order]
            pos, dist = _slot_positions(items, g, CLUSTER_GAP)
            got = {c: (u, d) for (c, _xy, _n), u, d in zip(order, pos, dist)}
            wrong = sum(got[caps[0]][1] >= got[caps[1]][1] for _nm, _xy, caps in pins)
            options.append(((wrong, round(max(dist), 6), round(sum(dist), 6), flips), got,
                            order))
        _key, got, order = min(options, key=lambda o: o[0])
        for c, xy, _near in order:
            u = got[c][0]
            if column:
                x, y = across, u
                rot = 0 if (geo[c]["pad_x"] < 0) == (side > 0) else 180
            else:
                x, y = u, across
                rot = 0 if (geo[c]["pad_x"] < 0) == (u > xy[0]) else 180
            out.append((c, round(x, 3), round(y, 3), rot))
    return out


def bnc_nut_keepout(axis_xy: tuple[float, float]) -> tuple[float, float, float, float]:
    """(cx, cy, radius, max_height): the coupling-nut keep-out round a BNC whose axis (pad 1,
    the centre pin) is at `axis_xy`. See the block comment above for every number."""
    jack_h, _src = part_heights_mm()[BNC_FOOTPRINT]
    nut_low = jack_h - BNC_NUT_CLEARANCE_S_MIN_MM
    assert nut_low > 0, f"the nut's lowest edge {nut_low:.2f} mm is not above the board"
    return (axis_xy[0], axis_xy[1], BNC_PLUG_NUT_OD_MM / 2 + BNC_NUT_KEEPOUT_MARGIN_MM, nut_low)


def rect_circle_gap(box: tuple[float, float, float, float], cx: float, cy: float) -> float:
    """Distance from (cx, cy) to the nearest point of the axis-aligned `box` (0 inside it)."""
    x0, y0, x1, y1 = box
    return math.hypot(max(x0 - cx, 0.0, cx - x1), max(y0 - cy, 0.0, cy - y1))


def _circular_radius_if_degenerate(crtyd: tuple[float, float, float, float]) -> float | None:
    """If `crtyd` is the degenerate (centre-point, edge-point) box footprint_courtyard()
    returns for a CIRCULAR courtyard (see module docstring, "A CIRCULAR-COURTYARD GOTCHA"),
    returns its true radius; otherwise None (crtyd is a real, non-degenerate rectangle).
    Shared by local_courtyard() (below, footprint-local, used before any placement exists)
    and real_bbox() (further below, board-placed) so both apply the identical correction."""
    x0, y0, x1, y1 = crtyd
    if abs(x1 - x0) < 1e-6 or abs(y1 - y0) < 1e-6:
        return math.dist((x0, y0), (x1, y1))
    return None


def local_courtyard(lib: str, mod: str) -> tuple[float, float, float, float] | None:
    """Footprint-LOCAL courtyard bbox, corrected for the circular-courtyard gotcha this
    module's own docstring documents -- used by shelf_fill() below, which must know a part's
    TRUE extent to pack its neighbours against, before any placement (and so before
    real_bbox()'s own placed-position correction) exists.

    Found packing TP2 (`TestPoint:TestPoint_Pad_D2.5mm`, added to detector_items by this same
    change): its raw courtyard is `(0.0, 0.0, 1.75, 0.0)`, the identical degenerate shape as
    MountingHole_2.2mm_M2's own (module docstring) -- a centre point plus one point on the
    circle's edge, not the true 3.5mm-diameter circle. Uncorrected, shelf_fill() packed C40,
    R42 and R43 hard against a courtyard it believed was 1.75mm wide by 0mm tall, overlapping
    all three -- caught only by self_check()'s own (already-corrected) collision pass, after
    the whole board was already packed. Mounting holes never hit this because they are placed
    individually, outside shelf_fill(), with hole_bbox() doing this same correction by hand
    (main(), below) for the obstacle-avoidance shelf_fill() itself is given; TP2 is the first
    circular-courtyard part actually packed BY shelf_fill(), which is why this was never
    needed here before now.
    """
    crtyd = footprint_courtyard(lib, mod)
    if crtyd is None:
        return None
    r = _circular_radius_if_degenerate(crtyd)
    if r is None:
        return crtyd
    cx, cy, _ex, _ey = crtyd  # the degenerate box's first point is the circle's own centre
    return (cx - r, cy - r, cx + r, cy + r)


@dataclass(frozen=True)
class Cluster:
    """Parts that must stay together, packed by shelf_fill() as ONE item.

    `members` are (ref, dx, dy, rot) relative to the cluster origin; `box` is the union of
    the members' own courtyards in that same frame. shelf_fill() treats `box` exactly as it
    treats a single footprint's courtyard -- tallest-first sort, row wrap, obstacle
    avoidance -- and lays every member at origin + (dx, dy). It exists because the packer has
    no adjacency term at all: anything that has to sit AT another part's pins, rather than
    merely in the same region, cannot be left to it as loose items. That is how the three
    LTC1966 channels' support caps ended up 9-31 mm from their pins.
    """
    name: str
    members: tuple[tuple[str, float, float, float], ...]
    box: tuple[float, float, float, float]


#: Courtyard-to-courtyard gap inside a Cluster, mm. Small on purpose -- the point of a
#: cluster is adjacency -- but nonzero, so self_check() never sees two courtyards touch, and
#: wide enough with the pads' own set-back that one 0.2 mm track at 0.15 mm clearance still
#: passes between an 0603's pad and an MSOP-8's (0.745 mm of pad-to-pad gap; 0.5 needed).
CLUSTER_GAP = 0.15

#: The least courtyard-to-courtyard gap the detector region's row 1 may leave between the
#: output buffer's cluster and the max op-amp's, mm (round 2 of the 2026-12-08 layout review:
#: see main(), "ROW 1'S TWO OP-AMPS"). shelf_fill() leaves 1.2 mm between items; that row now
#: leaves what the region's width allows, and this floor is the via channel the max op-amp's
#: left-hand pins fan out into: one 0.6 mm via pad and 0.15 mm of clearance to each courtyard
#: edge's pads is the least a fan-out via needs, set back from the pads by the courtyards.
ROW1_OPAMP_GAP_MIN_MM = 0.6


def ltc1966_cluster(footprints: dict, u: str, cc: str, c_b: str, c_byp: str,
                    c_hf: str, r_top: str, r_bot: str) -> Cluster:
    """One LTC1966 with the four caps that belong at its pins (gen_shook_detector.py's
    `_place_rms_axis` and `_place_reroute_capacitors`): the input coupling cap `cc` (pad 2 =
    `RMSIN_<axis>`, to IN1 = pin 2), the bias bypass `c_b` (pad 1 = `BIAS_<axis>`, to IN2 =
    pin 3), the VDD bypass `c_byp` (pad 1 = `+5V5`, to VDD = pin 7) and the 22 nF C0G `c_hf`
    in parallel with the averaging capacitor (pad 1 = `RMS_<axis>`, to OUT = pin 5).

    Every offset is DERIVED from the library footprints' own courtyards and pad positions,
    none typed:

    - `cc` and `c_b` stack on the converter's LEFT, straddling the midpoint of pins 2 and 3.
      `cc` at rot 0 already faces pin 2 with its `RMSIN` pad; `c_b` is turned 180 deg so its
      `BIAS` pad, not its `AGND` pad, is the one next to pin 3.
    - `c_byp` sits ABOVE the converter, right-aligned to its courtyard, turned 180 deg so its
      `+5V5` pad is the outer (right) one -- pin 7 escapes right and up into it -- and its
      `AGND` pad sits over pin 8, which is also ground.

    WHY ABOVE, NOT BESIDE PIN 7. Beside it (the first version) made the cluster 12.6 mm wide:
    three of them plus a film averaging cap no longer fit one 41 mm detector row, the third
    wrapped, and the row of 0603s it displaced spilled one part onto a row of its own --
    +1.2 mm of region height, which pushed REGION_POWER 0.1 mm off the board. Above, the
    cluster is ~9.5 mm wide and ~5.1 mm tall; all three share a row with the film cap.

    - `c_hf` sits BELOW the converter, turned 180 deg so its `RMS_<axis>` pad is the right one
      and stands directly under pin 5, one CLUSTER_GAP below the courtyard (1.9 mm, pad centre
      to pad centre, for the 0805 it is); its `AGND` pad lies under the package, towards
      pins 4 and 6 (both ground). LTC1966 1966fb, "Capacitor Type Selection": the second,
      smaller capacitor is there for the frequencies at which the averaging capacitor's own
      track and body are inductive, so it has to be at the pin, not at the averaging cap.
      Below costs the cluster ~2.1 mm of height and no width (the 2026-12-08 layout review).
    - the IN2 bias divider `r_top` (+5V5 -> BIAS) and `r_bot` (BIAS -> AGND) side by side,
      CLUSTER_GAP apart, top-aligned with `c_byp` over the left column and the package's left
      half, their two BIAS pads facing each other -- space the cluster's box already spanned
      and left empty. Loose in the shelf they cost the region two rows' worth of 0603 slots
      and one of them split across rows (PAIRED_BIAS_DIVIDER_NETS); here they cost nothing and
      the BIAS node, a 50 kohm source, stays a few millimetres long (same review).
    """
    def lm(ref):
        return footprints[ref].split(":", 1)
    ux0, uy0, ux1, uy1 = local_courtyard(*lm(u))
    upads = footprint_pads(*lm(u))
    cap_fps = {footprints[r] for r in (cc, c_b, c_byp)}
    assert len(cap_fps) == 1, f"{u}'s support caps use differing footprints {cap_fps}"
    cx0, cy0, cx1, cy1 = local_courtyard(*lm(cc))
    assert abs(cx0 + cx1) < 1e-9 and abs(cy0 + cy1) < 1e-9, (
        f"{footprints[cc]} courtyard is not centred on its origin; the 180 deg turn of "
        f"{c_b} below assumes it is")
    half_w, half_h = cx1, cy1

    def pin_y(n):
        (pos,) = upads[n]
        return pos[1]
    left_x = ux0 - CLUSTER_GAP - half_w
    mid23 = (pin_y("2") + pin_y("3")) / 2
    above_y = uy0 - CLUSTER_GAP - half_h
    hx0, hy0, hx1, hy1 = local_courtyard(*lm(c_hf))
    hf_pads = footprint_pads(*lm(c_hf))
    assert abs(hx0 + hx1) < 1e-9 and abs(hy0 + hy1) < 1e-9, (
        f"{footprints[c_hf]} courtyard is not centred on its origin; the 180 deg turn assumes it is")
    ((hf_p1_x, _hf_p1_y, _a),) = hf_pads["1"]
    (pin5,) = upads["5"]
    # Turned 180 deg, pad 1 lands at -hf_p1_x from the cap's origin: put it under pin 5.
    hf_x = pin5[0] + hf_p1_x
    hf_y = uy1 + CLUSTER_GAP + hy1
    members = (
        (u, 0.0, 0.0, 0),
        (cc, left_x, mid23 - half_h - CLUSTER_GAP / 2, 0),
        (c_b, left_x, mid23 + half_h + CLUSTER_GAP / 2, 180),
        (c_byp, ux1 - half_w, above_y, 180),
        (c_hf, hf_x, hf_y, 180),
    )
    boxes = [(ux0, uy0, ux1, uy1)] + [
        (dx - half_w, dy - half_h, dx + half_w, dy + half_h) for _r, dx, dy, _rot in members[1:4]] + [
        (hf_x + hx0, hf_y + hy0, hf_x + hx1, hf_y + hy1)]
    assert hf_x + hx1 <= ux1 + 1e-9, f"{c_hf} would widen {u}'s cluster past its courtyard"
    # The divider row: left edge on the left column's, top on c_byp's.
    row_top = above_y - half_h
    x = left_x - half_w
    for r in (r_top, r_bot):
        rx0, ry0, rx1, ry1 = local_courtyard(*lm(r))
        members += ((r, x - rx0, row_top - ry0, 0),)
        boxes.append((x, row_top, x + rx1 - rx0, row_top + ry1 - ry0))
        x += (rx1 - rx0) + CLUSTER_GAP
    # Clear of c_byp to its right, and of the left column and the package below it.
    byp_box, div_box = boxes[3], (left_x - half_w, row_top, x - CLUSTER_GAP, boxes[-1][3])
    assert div_box[2] + CLUSTER_GAP <= byp_box[0] + 1e-9, (u, div_box, byp_box)
    assert div_box[3] + CLUSTER_GAP <= min(uy0, boxes[1][1]) + 1e-9, (u, div_box)
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    return Cluster(name=f"{u} cluster", members=members, box=box)


def opamp_bypass_cluster(footprints: dict, u: str, c_byp: str, nets: dict) -> Cluster:
    """A quad op-amp with its own supply bypass beside its V+ pin, packed as ONE item (round 2
    of the 2026-12-08 layout review, W2). Microchip DS20001733L, section 4.4: "a local bypass
    capacitor (i.e., 0.01 uF to 0.1 uF) within 2 mm" of the supply pin; until this cluster the
    three MCP6004s' own 0.1 uF were packed loose by the shelf, 15.3-35.0 mm (pin 4 to the
    capacitor's centre) from their pins, and the router reached them through 18.8-56.6 mm of
    track and four to eight vias (shortest copper path, derived from the round-1 board).

    The capacitor stands on end (90 deg) one CLUSTER_GAP left of the package's courtyard, its
    supply pad (pad 1, the sheet's `two_pin(..., supply, "AGND")`) level with V+ (pin 4) and
    its AGND pad above it, beside pin 3. Every offset is derived from the library footprints:
    with the stock SOIC-14 and 0603 that puts pad 1 2.1 mm from pin 4, pad centre to pad
    centre, and widens the op-amp's box by one 0603's courtyard height, 1.61 mm. Resolved by
    the pads' nets, not by designator: pin 4 and the capacitor's pad 1 must share a net, and
    its pad 2 must be AGND."""
    def lm(ref):
        return footprints[ref].split(":", 1)
    assert nets[c_byp]["2"] == "AGND" and nets[c_byp]["1"] == nets[u]["4"], (
        u, nets[u].get("4"), c_byp, nets[c_byp])
    ux0, uy0, ux1, uy1 = local_courtyard(*lm(u))
    ((p4x, p4y, _a),) = footprint_pads(*lm(u))["4"]
    assert p4x < 0, f"{u}: pin 4 is not on the package's left side"
    cx0, cy0, cx1, cy1 = local_courtyard(*lm(c_byp))
    ((c1x, c1y, _b),) = footprint_pads(*lm(c_byp))["1"]
    # turned 90 deg: (lx, ly) -> (ly, -lx), as row_cluster() derives it
    rx0, ry0, rx1, ry1 = cy0, -cx1, cy1, -cx0
    p1x, p1y = c1y, -c1x
    dx = ux0 - CLUSTER_GAP - rx1
    dy = p4y - p1y
    members = ((u, 0.0, 0.0, 0), (c_byp, dx, dy, 90))
    boxes = [(ux0, uy0, ux1, uy1), (dx + rx0, dy + ry0, dx + rx1, dy + ry1)]
    assert boxes[1][1] >= uy0 and boxes[1][3] <= uy1, f"{c_byp} would make {u}'s box taller"
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes),
           max(b[2] for b in boxes), max(b[3] for b in boxes))
    return Cluster(name=f"{u} with its bypass", members=members, box=box)


def ic_side_cluster(footprints: dict, ic: str, left_cols: list[list[str]],
                    right_cols: list[list[str]]) -> Cluster:
    """An IC with its own passives in columns beside it, packed by shelf_fill() as ONE item
    (NP-F power, 2026-12-06: the LP2951 with its input cap, feedback divider, ESR resistor
    and output cap -- the packer, which sorts tallest-first, would otherwise scatter the
    0603s a row or more away from the SOIC-8 they serve).

    Each column is stacked top-down from the IC's own courtyard top, CLUSTER_GAP apart;
    `right_cols` run outward to the right of the IC's courtyard, `left_cols` outward to the
    left. Every offset is derived from the library courtyards, none typed. Members keep
    rotation 0, so a part's own courtyard box is exactly what the offsets were derived from --
    except a column entry given as `(ref, 180)`, allowed only for a part whose courtyard is
    centred on its origin, so its box is the same turned (the gauge ladder, main()).
    """
    def crt(ref):
        lib, mod = footprints[ref].split(":", 1)
        c = local_courtyard(lib, mod)
        assert c, f"{ref} ({footprints[ref]}) draws no courtyard"
        return c

    ux0, uy0, ux1, uy1 = crt(ic)
    members = [(ic, 0.0, 0.0, 0)]
    boxes = [(ux0, uy0, ux1, uy1)]

    def stack(cols, direction):
        edge = ux1 if direction > 0 else ux0
        for col in cols:
            rots = [r[1] if isinstance(r, tuple) else 0 for r in col]
            col = [r[0] if isinstance(r, tuple) else r for r in col]
            cboxes = [crt(r) for r in col]
            col_w = max(c[2] - c[0] for c in cboxes)
            left = edge + CLUSTER_GAP if direction > 0 else edge - CLUSTER_GAP - col_w
            y = uy0
            for ref, rot, (cx0, cy0, cx1, cy1) in zip(col, rots, cboxes):
                dx, dy = left - cx0, y - cy0
                assert rot in (0, 180) and (rot == 0 or (abs(cx0 + cx1) < 1e-9
                                                         and abs(cy0 + cy1) < 1e-9)), (
                    f"{ref}: turned {rot} deg, but only a centred courtyard may be turned here")
                members.append((ref, dx, dy, rot))
                boxes.append((dx + cx0, dy + cy0, dx + cx1, dy + cy1))
                y += (cy1 - cy0) + CLUSTER_GAP
            edge = left + col_w if direction > 0 else left

    stack(right_cols, +1)
    stack(left_cols, -1)
    box = (min(bx[0] for bx in boxes), min(bx[1] for bx in boxes),
           max(bx[2] for bx in boxes), max(bx[3] for bx in boxes))
    return Cluster(name=f"{ic} cluster", members=tuple(members), box=box)


#: Extra space between the holdover bank's balancer and the first cell, mm, on top of
#: CLUSTER_GAP (fab-prep Task 3, 2026-12-06, controller ruling). The balancer (SOIC-16, turned
#: 90 deg) draws a silk line across its body end, and the first cell
#: (CP_Radial_D8.0mm_P3.50mm) its polarity "+" in the corner of its square: CLUSTER_GAP apart,
#: their centrelines were 0.13 mm apart -- 0.01 mm of clear ink at the library's 0.12 mm
#: strokes, and overlapping at the fabs' 0.15 mm (the board's own DRC, silk_overlap). No
#: silkscreen-only change clears it: trimming either stock graphic makes DRC report the
#: footprint as no longer its library's (lib_footprint_mismatch). A polarity mark merged into
#: another part's outline is an assembly hazard on hand-fitted parts, so the cells move 0.2 mm
#: instead: 0.33 mm between centrelines, 0.18 mm of clear ink at 0.15 mm strokes.
BANK_BALANCER_CELL_GAP_MM = 0.2


#: Bias-divider nets whose two resistors are packed as ONE item, side by side, in the
#: Detector shelf (fab-prep Task 8b, 2026-12-07, controller ruling: "the smallest change that
#: works", the net's own parts first). Each LTC1966's midsupply IN2 bias is a 100k/100k
#: divider (gen_shook_detector.py, `r_b1`/`r_b2`), packed as two loose 0603s; X's and Y's land
#: side by side, but Z's top resistor ends row 1 at x 87.8 and its bottom one wraps to the
#: start of row 2 at x 53.5, 34 mm away. The committed board reached it by a ~70 mm route
#: round the region's north edge, and with the sensor's capacitors moved beside it (Task 8b)
#: the router left BIAS_Z open on every one of 8 ordering attempts and the repair pass
#: (route logs, task-8b-report.md). Paired, the divider ends row 1 at x 92.4, inside the
#: region's 93.0, beside its own converter's row; the bottom resistor's old slot is kept
#: empty, so no other part moves. Named by net, never by designator.
#:
#: Since the 2026-12-08 reroute every converter's divider rides in its own cluster, side by
#: side at one row_cluster pitch above the converter (ltc1966_cluster()), so all three nets
#: are named: the test that holds this tuple now holds all three pairs.
PAIRED_BIAS_DIVIDER_NETS = ("BIAS_X", "BIAS_Y", "BIAS_Z")


def row_cluster(footprints: dict, name: str, items: list[tuple[str, int]],
                gap_after: dict[str, float] | None = None) -> Cluster:
    """Parts in one row, left to right in the given order, CLUSTER_GAP apart and top-aligned,
    packed by shelf_fill() as ONE item. Each item is (ref, rot) with rot 0 or 90: the box a
    rotated part occupies is derived from its library courtyard through the same transform
    kicad_pcb.place_point() applies (+Y down, positive rotation counter-clockwise), so the
    offsets are never typed. NP-F power (2026-12-06): the holdover bank -- four D8 cells and
    the ALD810025 balancer turned 90 deg -- is one 8.5 mm-tall strip this way, where the
    balancer alone would make its row 10.4 mm tall. `gap_after`: extra space, mm, after the
    named member (BANK_BALANCER_CELL_GAP_MM)."""
    gap_after = gap_after or {}
    members, boxes, x = [], [], 0.0
    for ref, rot in items:
        lib, mod = footprints[ref].split(":", 1)
        cx0, cy0, cx1, cy1 = local_courtyard(lib, mod)
        assert rot in (0, 90), f"{ref}: row_cluster handles rot 0 or 90, not {rot}"
        if rot == 90:  # (lx, ly) -> (ly, -lx)
            cx0, cy0, cx1, cy1 = cy0, -cx1, cy1, -cx0
        dx, dy = x - cx0, -cy0
        members.append((ref, dx, dy, rot))
        boxes.append((x, 0.0, x + cx1 - cx0, cy1 - cy0))
        x += (cx1 - cx0) + CLUSTER_GAP + gap_after.get(ref, 0.0)
    box = (0.0, 0.0, max(bx[2] for bx in boxes), max(bx[3] for bx in boxes))
    return Cluster(name=name, members=tuple(members), box=box)


def grid_cluster(footprints: dict, name: str, cols: list[list[list]]) -> Cluster:
    """Parts in columns, left to right; each column a stack of rows, top-down; each row
    parts side by side -- everything CLUSTER_GAP apart, top- and left-aligned, every offset
    derived from the library courtyards, none typed. Packed by shelf_fill() as ONE item.
    Swap marker (plan Task 4): ic_side_cluster() stacks single parts; this lets two 0603s
    share a row under a wider IC, which is what makes the hold timer (a 7.7 mm film box, the
    TLV7032 and nine small parts) 14.2 x 11.8 mm. A part is a reference (rotation 0) or a
    `(reference, 90)` pair, its turned box derived as row_cluster() derives it."""
    def crt(ref, rot):
        lib, mod = footprints[ref].split(":", 1)
        c = local_courtyard(lib, mod)
        assert c, f"{ref} ({footprints[ref]}) draws no courtyard"
        assert rot in (0, 90), f"{ref}: grid_cluster handles rot 0 or 90, not {rot}"
        if rot == 90:  # (lx, ly) -> (ly, -lx)
            c = (c[1], -c[2], c[3], -c[0])
        return c

    members, boxes, x = [], [], 0.0
    for col in cols:
        y, col_w = 0.0, 0.0
        for row in col:
            rx, row_h = x, 0.0
            for item in row:
                if isinstance(item, Cluster):   # a cluster nested as one cell, box and all
                    cx0, cy0, cx1, cy1 = item.box
                    members += [(r, rx - cx0 + mx, y - cy0 + my, mr)
                                for r, mx, my, mr in item.members]
                    boxes.append((rx, y, rx + cx1 - cx0, y + cy1 - cy0))
                    rx += (cx1 - cx0) + CLUSTER_GAP
                    row_h = max(row_h, cy1 - cy0)
                    continue
                ref, rot = item if isinstance(item, tuple) else (item, 0)
                cx0, cy0, cx1, cy1 = crt(ref, rot)
                members.append((ref, rx - cx0, y - cy0, rot))
                boxes.append((rx, y, rx + cx1 - cx0, y + cy1 - cy0))
                rx += (cx1 - cx0) + CLUSTER_GAP
                row_h = max(row_h, cy1 - cy0)
            col_w = max(col_w, rx - CLUSTER_GAP - x)
            y += row_h + CLUSTER_GAP
        x += col_w + CLUSTER_GAP
    box = (0.0, 0.0, max(bx[2] for bx in boxes), max(bx[3] for bx in boxes))
    return Cluster(name=name, members=tuple(members), box=box)


def shelf_fill(lay_fn, footprints, items, x0, y0, max_w, pad=1.2, obstacles=(), keepouts=()):
    """Pack `items` (ref strings) left-to-right starting at (x0, y0), wrapping to a new
    row (below the tallest item placed so far) whenever the next one would cross
    x0+max_w. Each item's placement point is derived from ITS OWN real library courtyard
    bbox (kicad_pcb.footprint_courtyard(), not a guessed pitch), so items placed by one
    call never overlap each other regardless of how differently sized they are -- true
    for asymmetric courtyards too (a part whose bbox is not centred on its own placement
    origin, e.g. RV1's trim pot or JP1/JP2's vertical headers), because the placement
    point is computed from the bbox's own corner, not its centre. Returns the Y just
    below the last row, so a caller can chain another shelf_fill() beneath this one.

    Items are packed TALLEST-FIRST (a stable sort on each item's own courtyard height,
    ties broken by the caller's own input order) -- classic shelf/guillotine bin-packing
    practice ("shelf best-fit decreasing height"), and not a cosmetic choice here: this
    board mixes a few tall parts (SOIC-14s, THT film caps, a THT trim pot) with many
    short ones (0603 R/C), and a naive left-to-right pack in caller order let a single
    tall part dictate its WHOLE row's height while short parts sharing that row wasted
    the difference -- measured directly while laying out the Detector region (51 refs):
    46.4mm of board height needed at 44mm width in caller order, 29.5mm needed for the
    IDENTICAL item set at the SAME width once sorted tallest-first. Every other region
    on this board showed the same roughly-40% cut. Sorting only ever changes placement
    ORDER within one shelf_fill() call, never which region a part ends up in -- the
    floorplan's own regional grouping (which call a ref is passed to) is unaffected.

    `obstacles`: absolute-board-coordinate keep-out boxes (x0, y0, x1, y1), e.g. a
    mounting hole that happens to fall inside this region -- BOLT_XY_MM's own four points
    were fixed by wl_xshook/geometry.py before this floorplan existed (only the first is
    required to sit at the sensor; the other three land wherever a roughly-rectangular
    spread puts them), so three of the four DO land inside a populated region rather than
    in a gap between them. Before placing an item, if its candidate box would overlap any
    obstacle, the packer advances past the obstacle (same row if there is still room, a
    new row otherwise) instead of silently placing a footprint on top of a hole.

    `keepouts`: HEIGHT-LIMITED circles (cx, cy, r, max_h, owner) -- a region only parts no taller
    than `max_h` (enclosure/gen_enclosure.py's PART_HEIGHTS_MM, by footprint; a cluster counts
    as its tallest member) may occupy: the BNC plug's coupling nut (bnc_nut_keepout()). A
    taller item whose box would reach inside one advances, like an obstacle, to the first X
    at which it clears the circle at its own Y; a shorter one ignores it, and so does `owner`,
    the part the circle is drawn round (the BNC is not under its own plug's nut).
    """
    def box_of(item) -> tuple[float, float, float, float]:
        if isinstance(item, Cluster):
            return item.box
        lib, mod = footprints[item].split(":", 1)
        crtyd = local_courtyard(lib, mod)
        assert crtyd, f"{item} ({lib}:{mod}) draws no courtyard -- shelf_fill can't pack it"
        return crtyd

    def height_of(item) -> float:
        bx = box_of(item)
        return bx[3] - bx[1]

    heights = part_heights_mm() if keepouts else {}

    def tallest(item) -> float:
        refs = [m[0] for m in item.members] if isinstance(item, Cluster) else [item]
        # default 0: an empty slot (kept_slot) lays nothing, so stands no height
        return max((heights[footprints[r]][0] for r in refs), default=0.0)

    # the box-top Y below which every keep-out that blocked this item on its current row stops
    # mattering; reset whenever the item starts a row
    keepout_clear_y = None

    def blocked_by(box, item):
        nonlocal keepout_clear_y
        bx0, by0, bx1, by1 = box
        hits = [
            ox1 for ox0, oy0, ox1, oy1 in obstacles
            if bx0 < ox1 and ox0 < bx1 and by0 < oy1 and oy0 < by1
        ]
        for kx, ky, kr, kh, owner in keepouts:
            if item != owner and tallest(item) > kh and rect_circle_gap(box, kx, ky) < kr:
                dy = max(by0 - ky, 0.0, ky - by1)
                # the X at which this box's left edge clears the circle at this Y, less the
                # pad the caller adds back -- the circle already carries its own margin
                hits.append(kx + math.sqrt(max(kr * kr - dy * dy, 0.0)) - pad + 1e-6)
                keepout_clear_y = max(keepout_clear_y or 0.0,
                                      math.ceil((ky + kr) / KEEPOUT_ROW_STEP_MM - 1e-9)
                                      * KEEPOUT_ROW_STEP_MM)
        return max(hits) if hits else None

    x, y, row_h, first = x0, y0, 0.0, True
    for ref in sorted(items, key=height_of, reverse=True):
        bx0, by0, bx1, by1 = box_of(ref)
        w, h = bx1 - bx0, by1 - by0
        if not first and (x + w > x0 + max_w):
            x, y, row_h = x0, y + row_h + pad, 0.0
        keepout_clear_y = None
        for _ in range(8):  # bounded: a legitimate board has few obstacles per region
            cx, cy = x - bx0, y - by0
            past = blocked_by((cx + bx0, cy + by0, cx + bx1, cy + by1), ref)
            if past is None:
                break
            x = past + pad
            if x + w > x0 + max_w:
                step = row_h + pad
                if row_h == 0.0 and keepout_clear_y is not None and keepout_clear_y > y:
                    # an EMPTY row pushed off its own line by a keep-out circle: a pad-sized
                    # step means nothing here (there is no row above it to clear), so step
                    # to whichever comes first -- the next pad, or the Y at which the item's
                    # top edge passes below the circle -- not past it
                    step = min(pad, keepout_clear_y - y)
                x, y, row_h = x0, y + step, 0.0
                keepout_clear_y = None
        else:
            raise AssertionError(f"{ref}: could not find an obstacle-clear spot after 8 tries")
        if isinstance(ref, Cluster):
            for mref, dx, dy, rot in ref.members:
                if rot:
                    lay_fn(mref, round(cx + dx, 3), round(cy + dy, 3), rot=rot)
                else:
                    lay_fn(mref, round(cx + dx, 3), round(cy + dy, 3))
        else:
            lay_fn(ref, round(cx, 3), round(cy, 3))
        x += w + pad
        row_h = max(row_h, h)
        first = False
    bottom = y + row_h
    assert bottom <= 66.0, f"shelf starting at ({x0},{y0}) ran to y={bottom:.1f}, off the 66mm board"
    return bottom


def real_bbox(b: Board, footprints: dict, ref: str) -> tuple[float, float, float, float] | None:
    """Absolute-board-coordinate bounding box for `ref`, as ACTUALLY PLACED, correcting
    the circular-courtyard gotcha this module's own docstring documents (a circular
    courtyard's raw box from footprint_courtyard() -- and therefore Board.place()'s own
    self.courtyards[ref], which is built from the same raw corners -- is a degenerate,
    zero-width-or-zero-height sliver, not the real circle). For every other (rectangular)
    courtyard this is exactly b.courtyards[ref]. Returns None if the part draws no
    courtyard at all (shouldn't happen for anything this generator places; shelf_fill()
    already asserts on that for shelf-packed parts, and U5/mounting holes are checked at
    their own call sites).
    """
    lib, mod = footprints[ref].split(":", 1)
    crtyd = footprint_courtyard(lib, mod)
    if crtyd is None:
        return None
    r = _circular_radius_if_degenerate(crtyd)
    if r is not None:
        # Degenerate -- circular courtyard. Rebuild from the real placement point (never
        # from b.courtyards[ref], which inherits the same degenerate corners) and the true
        # radius -- same correction local_courtyard() applies before placement, above, for
        # the same underlying gotcha.
        #
        # The circle's centre is the raw box's FIRST point, in footprint-local coordinates --
        # NOT the placement point. They coincide for TP2 and the mounting holes, which is all
        # this ever met until NP-F power (2026-12-06) placed the first circular courtyard
        # centred OFF its origin: Capacitor_THT:CP_Radial_D8.0mm_P3.50mm, origin on pad 1,
        # circle centred between the pads at local (1.75, 0). Read as centred on the origin,
        # self_check() saw each bank cell 1.75 mm left of where it really is and reported a
        # collision with its neighbour that did not exist (and would have missed one that did).
        px, py, prot = b.ref_positions[ref]
        cx, cy = place_point(px, py, prot, crtyd[0], crtyd[1])
        return (cx - r, cy - r, cx + r, cy + r)
    return b.courtyards[ref]


def boxes_overlap(a: tuple[float, float, float, float], c: tuple[float, float, float, float]) -> bool:
    ax0, ay0, ax1, ay1 = a
    cx0, cy0, cx1, cy1 = c
    return ax0 < cx1 and cx0 < ax1 and ay0 < cy1 and cy0 < ay1


def board_edge_local_y(lib: str, mod: str) -> float | None:
    """The footprint-local Y at which a footprint declares the BOARD ITSELF must end.

    KiCad marks this with a line on `Dwgs.User` in an edge-mounted connector's footprint --
    the footprint stating that its mating face is not a free placement choice. Returns None
    for the footprints (almost all of them) that draw no such line.

    It matters only where the mating axis is PARALLEL to the board. A vertical connector
    mates upward and a lid hole reaches it at any setback, which is why this module's own
    region comment -- "J2/J3, the two parts of this design that mate with an external cable,
    both sit inside their region with normal margin too; Task 12's enclosure is what aligns
    a panel cutout to them" -- is true for `J3` and was false for `J2`. A horizontal
    receptacle recessed behind the outline cannot be reached by a plug at all: engagement is
    a few millimetres, and `J2` was 14.95mm inside it. No cutout geometry recovers that, and
    nothing else here could see it -- ERC and DRC do not model an enclosure, and the
    enclosure generator had not yet cut the panel openings, so the two halves that together
    describe the failure never met. tests/test_placement.py asserts the general form.

    ASSERTS rather than guesses when a footprint draws something there is no rule for (a
    marker at an angle, or two markers that disagree): the whole value of this function is
    that the footprint's own statement is honoured exactly, not approximated.

    A candidate for back-porting beside kicad_pcb.py's own footprint_courtyard(), which is
    where it would belong if wl-sync ever needs it. It lives here so the vendored copy stays
    byte-diffable -- see that file's own header.
    """
    ys = set()
    for child in _split_children(extract_footprint(lib, mod)):
        if _child_tag(child) != "fp_line":
            continue
        if '"Dwgs.User"' not in child and '"User.Drawings"' not in child:
            continue
        pts = _COORD_RE.findall(child)
        assert len(pts) == 2, f"{lib}:{mod}: board-edge marker is not a 2-point line: {pts}"
        (_, y0), (_, y1) = pts
        assert abs(float(y0) - float(y1)) < 1e-6, (
            f"{lib}:{mod}: board-edge marker runs from y={y0} to y={y1}. This generator "
            f"only knows how to honour a marker parallel to the footprint's own X axis."
        )
        ys.add(round(float(y0), 6))
    if not ys:
        return None
    assert len(ys) == 1, (
        f"{lib}:{mod}: draws {len(ys)} board-edge markers at different Y ({sorted(ys)}) -- "
        f"there is no single edge to place this footprint against."
    )
    return ys.pop()


def self_check_bnc_nut_keepout(b: Board, footprints: dict, bnc_ref: str) -> None:
    """Every placed part, not only the ones the detector shelf packed: none taller than the
    BNC plug nut's lowest mated edge may have its courtyard inside the nut's keep-out circle
    (bnc_nut_keepout()). By height and distance, never by designator."""
    bx, by, _rot = b.ref_positions[bnc_ref]
    kx, ky, kr, kh = bnc_nut_keepout((bx, by))
    heights = part_heights_mm()
    under = []
    for ref in sorted(b.ref_positions):
        if ref == bnc_ref:
            continue
        h = heights[footprints[ref]][0]
        box = real_bbox(b, footprints, ref)
        if box is not None and h > kh and rect_circle_gap(box, kx, ky) < kr:
            under.append(f"{ref} ({h} mm, courtyard {rect_circle_gap(box, kx, ky):.2f} mm "
                         f"from the axis)")
    assert not under, (
        f"parts taller than the BNC plug nut's lowest mated edge ({kh:.2f} mm) inside its "
        f"{kr:.2f} mm keep-out: {under}")
    print(f"BNC nut keep-out: r={kr:.2f} mm round ({kx}, {ky}), parts over {kh:.2f} mm "
          f"excluded -- clear")


def self_check(b: Board, footprints: dict, sensor_ref: str, hole_refs: list[str]) -> None:
    """SVG/render-plus-collision-check, PCB-side (task-10 brief's own "Practices that
    have found real defects on every sheet"): every pairwise courtyard overlap, and every
    placement that reaches outside the 96 x 66 outline. Mirrors the schematic-side
    methodology task-6-report.md/task-9-report.md record (parse real bounding boxes,
    transform to board space, check every pair, flag off-page separately) -- except here
    the transform is already done FOR this generator, by kicad_pcb.py's own
    Board.place(), so this is real_bbox() plus two nested loops, not a from-scratch
    s-expression parser.
    """
    refs = sorted(b.ref_positions)
    boxes = {r: real_bbox(b, footprints, r) for r in refs}

    expected = frozenset({sensor_ref, hole_refs[0]})  # see module docstring, "THE ONE
    # COLLISION THIS BOARD IS SUPPOSED TO HAVE" -- BOLT_XY_MM[0] is ACC_XY_MM by
    # construction, so U5's courtyard and the first mounting hole's own must overlap.

    collisions: list[tuple[str, str]] = []
    for i, r1 in enumerate(refs):
        if boxes[r1] is None:
            continue
        for r2 in refs[i + 1:]:
            if boxes[r2] is None:
                continue
            if boxes_overlap(boxes[r1], boxes[r2]):
                collisions.append((r1, r2))

    unexpected = [c for c in collisions if frozenset(c) != expected]

    # An edge-mounted connector's courtyard is SUPPOSED to hang past the outline: its body
    # sits over the edge, which is the whole point of the board-edge marker it draws (see
    # board_edge_local_y()). Judge such a part on the material that is meant to be on the
    # board -- its courtyard clipped at its own declared edge -- so this check still catches
    # a real off-board placement while not firing on the one overhang the design intends.
    # Narrow on purpose: only past the marker, only for footprints that declare one.
    def on_board_bbox(ref: str) -> tuple[float, float, float, float] | None:
        box = boxes[ref]
        if box is None:
            return None
        lib, mod = footprints[ref].split(":", 1)
        edge_y = board_edge_local_y(lib, mod)
        if edge_y is None:
            return box
        _, _, rot = b.ref_positions[ref]
        assert rot % 360 == 0, (
            f"{ref}: rotated {rot} deg with a board-edge marker -- clipping below assumes "
            f"the marker's local +Y is still the board's +Y."
        )
        _, fy, _ = b.ref_positions[ref]
        return (box[0], box[1], box[2], min(box[3], fy + edge_y))

    off_board = []
    for r in refs:
        clipped = on_board_bbox(r)
        if clipped is not None and (
            clipped[0] < 0 or clipped[1] < 0 or clipped[2] > W or clipped[3] > H
        ):
            off_board.append((r, clipped))

    print(f"self_check: {len(refs)} placed refs, {len(collisions)} raw pairwise collisions "
          f"({len(unexpected)} unexpected), {len(off_board)} off-board")
    if expected in {frozenset(c) for c in collisions}:
        print(f"  expected (by design, see module docstring): {sorted(expected)}")
    for r1, r2 in unexpected:
        print(f"  UNEXPECTED COLLISION: {r1} {boxes[r1]} overlaps {r2} {boxes[r2]}")
    for r, box in off_board:
        print(f"  OFF-BOARD: {r} at {box} (board is 0..{W} x 0..{H})")

    assert expected in {frozenset(c) for c in collisions}, (
        "the expected sensor/bolt overlap was not found -- did U5 or the first mounting "
        "hole move off ACC_XY_MM/BOLT_XY_MM[0]? If so wl_xshook/geometry.py's own "
        "invariant (tests/test_geometry.py) is what should have caught it first."
    )
    assert not unexpected, f"{len(unexpected)} unexpected courtyard collision(s), see above"
    assert not off_board, f"{len(off_board)} placement(s) fall outside the board outline"


def main() -> int:
    net_path = Path(DEFAULT_NET_PATH)
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Regenerate with:")
        print(
            "  kicad-cli sch export netlist --format kicadsexpr -o hardware/shook/shook.net "
            "hardware/shook/shook.kicad_sch"
        )
        return 1
    nets = parse_netlist(net_path)  # {reference: {pad: net}} -- component-keyed, Task 8's
    # own parse_netlist(), imported not reimplemented (task-10-brief.md's own instruction).

    footprints: dict[str, str] = {}
    values: dict[str, str] = {}
    role_refs: dict[str, dict] = {}
    for name, mod in (
        ("power", _power), ("frontend", _frontend),
        ("detector", _detector), ("indicators", _indicators),
    ):
        sch, refs = mod.build()
        dupes = set(sch.footprints) & set(footprints)
        assert not dupes, f"{name}.build() reused reference(s) {dupes} another sheet already used"
        footprints.update(sch.footprints)
        values.update(sch.values)
        role_refs[name] = refs
    # Derived from the netlist rather than a literal count: a hard-coded 129 (this board's
    # real count when Task 10 first wrote this file) went stale silently the moment Phase 2
    # added thirteen parts, firing this assert before placement even started rather than
    # catching the actual defect -- a part present in a sheet generator (and so in `nets`,
    # `footprints` above) but absent from one of this file's own placement lists below,
    # which is invisible to a count check against `footprints` and only shows up once the
    # written board is compared against the netlist (see tests/test_placement.py::
    # test_every_netlist_component_is_placed_on_the_board). `nets` (parsed above from the
    # same netlist) rather than a second parse_netlist(DEFAULT_NET_PATH) call -- same value,
    # one read of the file.
    expected = len(nets)
    assert len(footprints) == expected, (
        f"{len(footprints)} footprints placed against {expected} components in the "
        "netlist -- a part is in a sheet generator but not in this file's placement list"
    )

    def new_board() -> Board:
        return Board(project="shook", width=W, height=H, sch_filename="shook.kicad_sch",
                     stackup=STACKUP, silk_stroke_min=SILK_STROKE_MIN_MM)

    b = new_board()
    # Every b.place() call, kept so the board can be written again once the silkscreen pass
    # has chosen where each reference goes (see "Silkscreen references", below main()'s
    # placement). The second board is the same calls in the same order plus the labels.
    place_calls: list[tuple[tuple, dict]] = []

    def place(*args, **kwargs) -> None:
        place_calls.append((args, kwargs))
        b.place(*args, **kwargs)

    def lay(ref: str, x: float, y: float, rot: float = 0) -> None:
        """Place `ref` at (x, y), rot=0 (see module docstring, "PLACEMENT STRATEGY" --
        this is a pre-routing placement pass; Step 4's human router is free to reorient
        anything). Footprint/value come from the merged sheet-generator data above; nets
        come straight from the exported netlist's own {pad: net} map for this reference,
        or {} for a reference the netlist doesn't mention at all (shouldn't happen for
        any real component -- would happen for a mounting hole, which is why those are
        placed via b.place() directly, not through this helper)."""
        lib_id = footprints[ref]
        assert lib_id, f"{ref} has no footprint assigned"
        libname, modname = lib_id.split(":", 1)
        place(
            libname, modname, ref, values.get(ref, ""),
            x, y, rot=rot, pad_nets=nets.get(ref, {}),
        )

    # === Board outline =====================================================
    b.edge_rect(0, 0, W, H)

    # === Four captive-bolt mounting holes (BOLT_XY_MM) =====================
    # H1 is BOLT_XY_MM[0] == ACC_XY_MM -- see module docstring, "THE ONE COLLISION THIS
    # BOARD IS SUPPOSED TO HAVE." No net on any of the four: see MOUNTING_HOLE_FP above.
    hole_refs = []
    for i, (hx, hy) in enumerate(BOLT_XY_MM, start=1):
        href = f"H{i}"
        hole_refs.append(href)
        place(*MOUNTING_HOLE_FP, href, "M2 captive-bolt clearance", hx, hy, rot=0)
        footprints[href] = ":".join(MOUNTING_HOLE_FP)  # so real_bbox()/self_check() can
        # look holes up the same way as every one of the real components.

    def bbox_of(ref: str) -> tuple[float, float, float, float]:
        lib, mod = footprints[ref].split(":", 1)
        return footprint_courtyard(lib, mod)

    hole_r = math.dist(bbox_of(hole_refs[0])[:2], bbox_of(hole_refs[0])[2:])  # true
    # circular radius (see module docstring, "A CIRCULAR-COURTYARD GOTCHA") -- same fix
    # real_bbox() applies, needed again here so shelf_fill() can route packing AROUND a
    # hole rather than just detecting the overlap after the fact.

    def hole_bbox(i: int) -> tuple[float, float, float, float]:
        hx, hy = BOLT_XY_MM[i]
        return (hx - hole_r, hy - hole_r, hx + hole_r, hy + hole_r)

    # === Sensor corner (frontend.kicad_sch's own 23 references) ============
    fr = role_refs["frontend"]
    u_sensor = fr["u_sensor"]
    lay(u_sensor, *ACC_XY_MM)  # U5 -- MUST be exactly here; this is the other half of
    # the coincidence tests/test_geometry.py checks on the geometry-module side alone.

    # The sensor's own capacitors, beside the pins they serve (fab-prep Task 8b; Figure 58's
    # pair at each of its four supply pins since Task 8c -- see SENSOR_CAP_MAX_MM and
    # sensor_band_conflicts()). Placed before the shelf, which does not carry them.
    serves = fr["sensor_c_pin"]
    assert sorted(serves) == sorted(fr["sensor_c"] + fr["sensor_c_fig58"]), serves
    for cref, cx, cy, crot in sensor_decoupling_layout(footprints, nets, values, u_sensor,
                                                       serves, ACC_XY_MM):
        lay(cref, cx, cy, rot=crot)
    pin_no = {n: num for num, n, _t in ADXL354_LEFT + ADXL354_RIGHT}
    for c, name in sorted(serves.items(), key=lambda kv: (kv[1], values[kv[0]])):
        net = nets[u_sensor][pin_no[name]]
        (cp,) = [p for p, n in nets[c].items() if n == net]
        d = math.dist(b.pad_pos(u_sensor, pin_no[name]), b.pad_pos(c, cp))
        limit = SENSOR_CAP_MAX_MM[(name, values[c])]
        print(f"sensor {name} ({net}): {values[c]} {c} pad {d:.2f} mm from the pin "
              f"(limit {limit})")
        assert d <= limit + 1e-9, (
            f"the sensor's {name} is {d:.2f} mm from its {values[c]} {c}, over {limit} mm "
            "(SENSOR_CAP_MAX_MM)")

    # The shelf keeps the three capacitors' old slots, EMPTY: a Cluster with no members is
    # packed like the part it stands for and lays nothing. So every other part on the sheet
    # stays exactly where it was before fab-prep Task 8b. Taking the three out of the list
    # instead re-packed the shelf's 0603 rows -- 16 parts moved, U6's own bypass 41 mm from
    # U6 (it is 14.9) -- and routing on this board is chaotic in placement (see
    # KEEPOUT_ROW_STEP_MM's table), so the move is kept to the three parts it is about.
    def kept_slot(ref: str, why: str = "placed beside the sensor") -> Cluster:
        return Cluster(name=f"{ref}'s old shelf slot ({why})", members=(),
                       box=local_courtyard(*footprints[ref].split(":", 1)))

    sx0, sy0, sx1, sy1 = REGION_SENSOR
    u6_cluster = opamp_bypass_cluster(footprints, fr["u_opamp"], fr["opamp_byp_c"], nets)
    # U6's own height, kept in the shelf's first row by an empty item of no width (U6 itself
    # is laid at the row's end, below): so the row is as tall as it was and every row under
    # it, and REGION_EXPFACE chained below the shelf, stays where it was.
    u6_height = Cluster(name="U6's height (laid at the row's end)", members=(),
                        box=(0.0, u6_cluster.box[1], 0.0, u6_cluster.box[3]))
    sensor_rest = [
        *(kept_slot(c) for c in fr["sensor_c"]), fr["jp_range"], fr["tp_temp"],
        u6_height,
        *fr["vbias_r"], fr["vbias_c"], kept_slot(fr["opamp_byp_c"], "beside U6"),
        *fr["filter_r"], *fr["filter_c"], *fr["rfi_r"], *fr["rfi_c"],
    ]  # everything on this sheet except U5 itself: decoupling, RANGE jumper, ACC_TEMP
    # test point, the quad op-amp realising the three HP stages plus its own bias/bypass
    # network, the three axis filter stages' own 2R+2C each, and the Sec.4.4 axis RF
    # filters (rfi_r/rfi_c, R14/R17/R20 + C16/C19/C22 -- Phase 2 Task 5) that sit right
    # beside them on the same per-axis path -- one sorted shelf,
    # started clear below U5's own 8.4mm courtyard (which reaches to y=22.2) -- see
    # SENSOR_SHELF_Y0_MM's own comment, above, for what else this figure has to clear.
    #
    # U6 WITH ITS OWN BYPASS, AT THE FAR END OF THE SHELF'S FIRST ROW (round 2 of the
    # 2026-12-08 review, W2). U6's own 0.1 uF now stands beside pin 4 (opamp_bypass_cluster()),
    # which widens U6 by 1.61 mm. Packed first, as U6 was, that pushed the row's last film cap
    # 1.61 mm right and put its THT pad 0.15 mm inside the back art's clear space
    # (tests/test_silk_art.py; it cleared by 0.16 mm before). So the cluster is laid by hand
    # at the row's right end, flush with the region's edge, and handed to the shelf as an
    # obstacle: the row's THT parts (JP1 and three film caps) pack from the left and end
    # well short of the art, and U6, all SMD, may stand over the back art as SMD parts do. The
    # capacitor's old shelf slot is kept EMPTY (kept_slot(), as for the sensor's own
    # capacitors), and U6's height is kept in the row (u6_height, above), so the rows below
    # pack exactly as before: routing on this board is chaotic in placement, and the fewer
    # parts move, the less of it is re-decided.
    _u6x0, _u6y0, _u6x1, _u6y1 = u6_cluster.box
    u6_box = (sx1 - (_u6x1 - _u6x0), SENSOR_SHELF_Y0_MM, sx1,
              SENSOR_SHELF_Y0_MM + (_u6y1 - _u6y0))
    for _mref, _mdx, _mdy, _mrot in u6_cluster.members:
        _mx, _my = u6_box[0] - _u6x0 + _mdx, u6_box[1] - _u6y0 + _mdy
        if _mrot:
            lay(_mref, round(_mx, 3), round(_my, 3), _mrot)
        else:
            lay(_mref, round(_mx, 3), round(_my, 3))
    y_sensor_end = shelf_fill(lay, footprints, sensor_rest, sx0, SENSOR_SHELF_Y0_MM, sx1 - sx0,
                              obstacles=[u6_box])
    assert y_sensor_end >= u6_box[3], (y_sensor_end, u6_box)
    assert y_sensor_end <= sy1, f"sensor region ran to y={y_sensor_end:.1f}, region ends {sy1}"

    # === Detector + Output edge (all 57 of detector.kicad_sch's references, was 54 before
    # Phase 2 added FB1/C40/TP2 here -- see floorplan.md's Detector region row) ===
    # R48 (series), FB1/C40 (Sec.4.3 ferrite/shunt, Phase 2 Task 4), D6 (clamp) and J3 (BNC)
    # -- floorplan.md's own "Output edge" -- are included in this SAME sorted shelf rather
    # than packed separately: small parts tacked onto an already-sorted pack cost far less
    # board area than giving them their own region and paying shelf_fill()'s per-call
    # row-wrap overhead a second time (see that function's own docstring for the measured
    # effect of fragmenting one pack into several). "Protection at the connector"
    # (floorplan.md's rationale) is about this group staying adjacent to each other, not
    # about which call placed them, and tallest-first packing does not break adjacency
    # within the input list. (R48/D6, not R45/D5: Phase 2 inserted parts ahead of both in
    # generation order -- see floorplan.md's own renumbering note.)
    #
    # TP2 is the one exception -- see the reservation right after this shelf_fill() call.
    dt = role_refs["detector"]
    dx0, dy0, dx1, dy1 = REGION_DETECTOR

    # THE THREE RMS CHANNELS ARE PACKED AS CLUSTERS, not as loose parts -- see
    # ltc1966_cluster(). Each converter's three pin-local caps (input coupling, bias
    # bypass, VDD bypass) travel with it; its film averaging cap `c_ave` (7.2 x 7.2 mm THT)
    # stays out of the cluster, because it is on the RMS output node, not a pin-local bypass,
    # and it is taller than the whole cluster -- the three ride together instead (film_bank).
    _axis_c = dt["axis_c"]
    assert len(_axis_c) == 4 * len(dt["ltc"]), (
        f"expected (cc, c_b, c_ave, c_byp) per converter, got {_axis_c} for {dt['ltc']}")
    assert len(dt["rms_hf_c"]) == len(dt["ltc"]), (dt["rms_hf_c"], dt["ltc"])
    _rms_clusters, _rms_film = [], []
    for _i, _u in enumerate(dt["ltc"]):
        _cc, _c_b, _c_ave, _c_byp = _axis_c[4 * _i:4 * _i + 4]
        _c_hf = dt["rms_hf_c"][_i]
        assert nets[_c_hf]["1"] == nets[_u]["5"], (
            f"{_c_hf} pad 1 is {nets[_c_hf]['1']}, not {_u}'s OUT net {nets[_u]['5']}")
        # The converter's own IN2 bias divider, found by its net (pin 3's).
        _bnet = nets[_u]["3"]
        _pair = [r for r in dt["axis_r"] if _bnet in nets[r].values()]
        assert len(_pair) == 2, f"expected one two-resistor divider on {_bnet}, found {_pair}"
        (_top,) = [r for r in _pair if nets[r] == {"1": "+5V5", "2": _bnet}]
        (_bot,) = [r for r in _pair if nets[r] == {"1": _bnet, "2": "AGND"}]
        _rms_clusters.append(ltc1966_cluster(footprints, _u, _cc, _c_b, _c_byp, _c_hf,
                                             _top, _bot))
        _rms_film.append(_c_ave)
    # THE SWAP MARKER'S SPDT TRAVELS WITH THE OUTPUT BUFFER (plan Task 4). Its common is
    # BUF_IN, the buffer's +in (MCP6004 pin 12, the right-hand row of the SOIC-14), so it
    # sits in a column at the buffer's right edge with its bypass cap and the MARK_V divider
    # under it -- the 11.7 mm cluster still fits row 1 beside J3 and U_MAX. That pushes JP2
    # (8.6 mm tall) out of row 1, where on its own it would lead row 2 and cost 3.3 mm of
    # region height; turned 90 deg it is 3.5 mm tall and drops into a row of diodes instead
    # (region end 39.56, was 39.42). A shunt header has no orientation requirement.
    # THE THREE AVERAGING CAPS ARE ONE ROW (NP-F power Task 6). Their footprint grew from the
    # W 4.5 mm placeholder to the WIMA MKS 2 2.2 uF body (7.7 mm courtyard square,
    # gen_shook_detector.FOOTPRINT_C_AVE), which made them the tallest items after row 1.
    # Packed loose, pad-spaced, the third met H3 (BOLT_XY_MM[2]) and was pushed past it, RV1
    # wrapped, and the region ran to y=47.2 against 45.0. As one row_cluster, CLUSTER_GAP apart,
    # the three end left of H3 and RV1 takes the far side of the hole on the same row. The
    # three must match across axes (sheet note AVERAGING CAPACITOR BANK); side by side they
    # also share one thermal environment.
    film_bank = row_cluster(footprints, "averaging caps", [(c, 0) for c in _rms_film])
    # FAB-PREP TASK 5b (owner, 2026-12-07: "TDK 5 %, widen footprint"). The bank's footprint
    # grew from the 7.7 mm courtyard to TDK B32529's 8.3 mm, so the row is 25.2 mm wide, and
    # the 23.4 mm between the region's left edge and H3 no longer holds it. Packed as before,
    # the bank wrapped below H3 (row top 17.0 -> 20.6), the region ran to y = 44.03 against the
    # 41.0 the power corner can tolerate (REGION_MARKER's note), and the power shelf could not
    # place its parts. So the bank alone overhangs the region's left edge by exactly what it
    # lacks, into the 3 mm gap beside the marker region and the sensor shelf (x 49..52): its
    # box, as the packer sees it, keeps the old 23.4 mm width and still ends CLUSTER_GAP short
    # of H3, and every other part packs as it did. Asserted after placement: the bank leads
    # its row (nothing sits to its left) and clears REGION_MARKER's right edge.
    _h3_x0 = hole_bbox(2)[0]
    bank_overhang = max(0.0, (film_bank.box[2] - film_bank.box[0])
                        - (_h3_x0 - CLUSTER_GAP - dx0))
    film_bank = Cluster(name=film_bank.name, members=film_bank.members,
                        box=(film_bank.box[0] + bank_overhang, *film_bank.box[1:]))
    _cmp_byp, _sw_byp = dt["mark_byp_c"]
    # THE BUFFER'S OWN LOW-PASS AND SERIES RESISTOR RIDE WITH IT (NP-F power Task 6). Packed
    # loose, the 0603s of the output low-pass (`lpf`: R1 OUT_SUM->LPF_A, R2 LPF_A->LPF_B,
    # C1 LPF_A->OUT_FILT, C2 LPF_B->AGND -- nets of U11's own pins 7-10, the bottom pin on
    # each side) and the 100R series resistor (BUF_OUT, pins 13/14) were the shortest items in
    # the list and landed in the region's LAST row, ~30 mm from the SOIC-14 they close a loop
    # around; the first routing with the balancer's pads read correctly left LPF_B and
    # SHOOK_OUT (and HP_Z, crossing the same rows) unrouted. Two layouts were routed and
    # rejected, measured: the low-pass as a second column OUTSIDE the SPDT's left OUT_FILT and
    # SWAP unrouted (the SPDT's far pin row boxed in); as a column BETWEEN U11 and the SPDT it
    # routed completely but put the SPDT's centre 9.46 mm from U11's, over the 8.0 mm that
    # keeps BUF_IN -- the buffer's high-impedance +input -- short
    # (tests/test_placement_generator.py::test_the_marker_switch_sits_next_to_the_output_buffer).
    # Under U11 does not fit either: two rows of 0603s under the SOIC-14 make the cluster
    # 12.4 mm tall, taller than J3's 11.0, so it -- not J3 -- leads row 1 and J3 leaves the
    # corner TP2's slot is reserved beside. So: ONE column at U11's right pin row, the SPDT at
    # its head exactly where it was (columns are left-aligned, so its centre does not move),
    # and the small parts two abreast beneath it -- top to bottom in U11's own pin order:
    # the SPDT (BUF_IN, pin 12) with its bypass and the 100R series resistor (BUF_OUT, pins
    # 13/14), the MARK_V divider, then the low-pass (LPF_B pin 10, OUT_FILT pins 8/9).
    # 13.6 x 9.8 mm: under J3's 11.0, so row 1 is no taller. It sits before U10, directly
    # right of J3's protection column -- which shortens the OUT_PROT run from the series
    # resistor to the ferrite, the one trace the chain cannot avoid crossing row 1 with. Since
    # round 2 of the 2026-12-08 review U11's own 0.1 uF leads the cluster, beside pin 4
    # (opamp_bypass_cluster()), and the cluster is laid by hand beside the column rather than
    # packed (see "ROW 1'S TWO OP-AMPS" below).
    _lp_r1, _lp_r2, _lp_c1, _lp_c2 = dt["lpf"]
    buffer_cluster = grid_cluster(footprints, f"{dt['u_sum']} buffer", [
        [[opamp_bypass_cluster(footprints, dt["u_sum"], dt["sum_byp_c"], nets)]],
        [[dt["u_mark_sw"]], [_sw_byp, dt["r_series"]], list(dt["mark_r"]),
         [_lp_r1, _lp_r2], [_lp_c1, _lp_c2]],
    ])
    # THE GAIN-TRIM NETWORK IS ONE ITEM (the 2026-12-08 layout review). The converters'
    # clusters grew 2.1 mm with their 22 nF (ltc1966_cluster()), took the slot beside H3 that
    # RV1 used to have, and RV1 then pushed JP2 0.2 mm past the region's right edge into a row
    # of its own: the region ran to y = 43.8 against the 41.0 the power corner can tolerate
    # (derived with the packer). Packed as one grid_cluster -- the trimmer over the combiner's
    # three input-side resistors, the full-scale jumper (turned 90 deg, as before) over the two
    # that meet it at GTRIM_FB -- the network is 18.8 x 6.9 mm and shares the converters' row,
    # and its five 0603s leave the loose rows. Every part on GTRIM_FB/GTRIM_MID/GTRIM_FS_COM
    # and COMB_AVG is in it; U11, whose inputs those are, is two rows above, as RV1 was.
    _r_maxv, _r_sumv, _r_comb, _r_mid = dt["comb_r"]
    assert nets[_r_mid] == {"1": "GTRIM_FB", "2": "GTRIM_MID"}, nets[_r_mid]
    assert nets[dt["r_fs"]] == {"1": "GTRIM_FB", "2": "GTRIM_FS_COM"}, nets[dt["r_fs"]]
    gain_trim = grid_cluster(footprints, "gain trim", [
        [[dt["rv_gain"]], [_r_maxv, _r_sumv, _r_mid]],
        [[(dt["jp_fs"], 90)], [_r_comb, dt["r_fs"]]],
    ])
    # THE BIAS DIVIDERS ride in their converters' clusters (ltc1966_cluster(); the 2026-12-08
    # layout review): every axis resistor is in one, so none is left to pack loose.
    _in_clusters = {m[0] for c in _rms_clusters for m in c.members}
    assert set(dt["axis_r"]) <= _in_clusters, set(dt["axis_r"]) - _in_clusters
    _axis_items: list = []
    # WHICH CONVERTER TAKES THE SLOT BESIDE H3 (the 2026-12-08 reroute). The three clusters
    # are one height, 7.2 mm with their 22 nF, so they now outrank RV1 for the slot right of
    # H3 on the averaging caps' row, and among equals shelf_fill() keeps the input order: the
    # first cluster listed goes there, the next two lead the row below. Listed X, Y, Z, the
    # X converter landed beside H3, 38 mm from its own film cap at the bank's left end, and
    # its OUT ran 85.6 mm and 7 vias to it (derived from the routed board); the Y and Z
    # converters each sat under the wrong axis's cap. So the axis whose film cap is the
    # bank's RIGHT-hand one goes first, beside H3, and the other two lead the next row in
    # bank order, each under its own cap. Axes resolved by the converter's OUT net, the
    # bank's order by the same nets.
    _bank_axes = [nets[c]["1"] for c in _rms_film]
    _by_axis = {nets[c.members[0][0]]["5"]: c for c in _rms_clusters}
    assert all(nets[c.members[0][0]].get("7") == "+5V5" for c in _rms_clusters), (
        "ltc1966_cluster()'s first member is no longer the converter")
    assert sorted(_by_axis) == sorted(_bank_axes), (_by_axis.keys(), _bank_axes)
    _rms_clusters = [_by_axis[_bank_axes[-1]]] + [_by_axis[a] for a in _bank_axes[:-1]]
    max_cluster = opamp_bypass_cluster(footprints, dt["u_max"], dt["max_byp_c"], nets)
    detector_items = [
        *_rms_clusters, *_axis_items, film_bank,
        *dt["max_d"], dt["r_bleed"],
        *dt["r_sum"], *dt["sumv_gain_r"],
        gain_trim,
        *dt["ped_r"],
        dt["j_bnc"],
    ]  # dt["tp_shield"] (TP2), the connector-side protection column (the output clamp,
    # the RF ferrite and its shunt cap) and row 1's two op-amps (the buffer cluster and the
    # max op-amp, each with its own bypass) are NOT in this list -- see below.

    # THE SHIELD-BOND PAD'S OWN SLOT, RESERVED BEFORE THIS SHELF PACKS (spec Sec.4.1;
    # floorplan.md's "Phase 3 placement constraints"; Phase 3 Task 4). "One tie point...
    # any second tie point silently recreates the loop" -- TP2 has to sit beside J3, not
    # merely somewhere in the same region. Folded into detector_items with the other 55
    # references, shelf_fill()'s tallest-first sort has no adjacency term at all and
    # measurably put them 31.6mm apart (this task's own before-measurement; reproduced by
    # putting tp_shield back into the list above and deleting this block).
    #
    # WHY THIS IS A RESERVED SLOT, NOT A JOINT CLUSTER LIKE THE DOUBLER'S (below). J3
    # (11.0mm courtyard) is the SINGLE tallest item in the entire 57-reference detector
    # list (verified directly: the next tallest, U10/U11, is 9.16mm), so shelf_fill()'s
    # tallest-first sort places it first, unconditionally, at this region's own top-left
    # corner -- true whether or not TP2 is in the same list. A first attempt pulled J3 OUT
    # of detector_items to pack it jointly with TP2 (the reserve-then-pack technique the
    # power corner's doubler cluster then used); that measurably cost 2.86mm of extra region height, not the sub-1mm this
    # region can spend (floorplan.md's own "~0.6mm spendable" figure) -- because removing
    # J3 shrank row 1's own height from 11.0mm to 9.16mm (U10/U11 becoming its tallest
    # members instead), which shifted every later row up by that difference and changed
    # which row lands on the H3 mounting hole, cascading into a measurably worse pack.
    # Leaving J3 IN detector_items keeps row 1 at its real 11.0mm height and every row
    # below it exactly where it already was; only TP2's own reserved slot is new.
    j3_lib, j3_mod = footprints[dt["j_bnc"]].split(":", 1)
    j3_x0, j3_y0, j3_x1, _j3_y1 = local_courtyard(j3_lib, j3_mod)
    j3_x, j3_y = dx0 - j3_x0, dy0 - j3_y0  # derived, not typed -- (57.5, 8.5) today

    tp_lib, tp_mod = footprints[dt["tp_shield"]].split(":", 1)
    tp_x0, tp_y0, tp_x1, tp_y1 = local_courtyard(tp_lib, tp_mod)
    # One pad-width past J3's own right edge, top-aligned to the same row -- exactly the
    # slot shelf_fill() itself would give a second row-1 item placed right after J3.
    tp_x = (j3_x + j3_x1) + 1.2 - tp_x0
    tp_y = dy0 - tp_y0
    tp_reserved = (tp_x + tp_x0, tp_y + tp_y0, tp_x + tp_x1, tp_y + tp_y1)

    # THE CONNECTOR-SIDE PROTECTION COLUMN, UNDER TP2 (NP-F power Task 6). floorplan.md's
    # "Output edge" rationale is protection AT THE CONNECTOR -- the clamp diode (SHOOK_OUT to
    # both rails) and the Sec.4.3 RF ferrite and shunt cap -- yet packed loose the clamp was
    # the tallest item of the diode row (~22 mm from J3) and the ferrite and shunt the
    # shortest, in the last rows (~30 mm away). Stacked left-aligned under TP2, CLUSTER_GAP
    # apart, all three sit beside the connector in J3's own row, in height row 1's 11 mm
    # already pays for (TP2 3.5 + clamp 3.4 + ferrite 1.7 + shunt 1.46 + gaps = 10.5 mm).
    # Taking the clamp out of the diode row also drops that row from 3.4 to 2.3 mm, which is
    # what keeps this region inside the 41.0 mm the power corner can tolerate now that the
    # averaging caps are their real 7.7 mm size (see film_bank above).
    #
    # THE CLAMP'S OWN +5V5 CAPACITOR (N9, 2026-12-08 layout review). The BAT54S dumps an ESD
    # or a cable fault into +5V5 through its high-rail pin, which had no capacitor nearer than
    # 21.3 mm of track. Its 0.1 uF (`clamp_byp_c`) stands upright at the clamp's right,
    # CLUSTER_GAP off the column, its +5V5 pad up and within 2.0 mm of the clamp's +5V5 pin
    # (asserted). Round 1 had it level with that pin; since round 2 it stands lower, under
    # U11's own capacitor in the same strip (see "ROW 1'S TWO OP-AMPS" below). The clamp is
    # turned 90 deg so that pin (and the AGND one) face down and right, toward the strip: turned
    # 180 the column is wider (derived with the packer); turned 90 it is 0.46 mm taller, and
    # the column still ends inside J3's row (asserted below).
    prot_slots = []
    _y = tp_reserved[3]
    _clamp_c = dt["clamp_byp_c"]
    assert nets[dt["d_clamp"]] == {"1": "AGND", "2": "+5V5", "3": "SHOOK_OUT"}, nets[dt["d_clamp"]]
    assert nets[_clamp_c] == {"1": "+5V5", "2": "AGND"}, nets[_clamp_c]
    for _ref in (dt["d_clamp"], dt["fb_out"], dt["c_out_rf"]):
        _lib, _mod = footprints[_ref].split(":", 1)
        _cx0, _cy0, _cx1, _cy1 = local_courtyard(_lib, _mod)
        _rot = 0
        if _ref == dt["d_clamp"]:
            assert abs(_cx0 + _cx1) < 1e-9 and abs(_cy0 + _cy1) < 1e-9, (_ref, _cx0, _cx1)
            _rot = 90  # turned, its x extent is its y extent and the other way round
            _cx0, _cy0, _cx1, _cy1 = _cy0, _cx0, _cy1, _cx1
        _x = tp_reserved[0] - _cx0
        _py = _y + CLUSTER_GAP - _cy0
        prot_slots.append((_ref, _x, _py, (_x + _cx0, _py + _cy0, _x + _cx1, _py + _cy1), _rot))
        _y = _py + _cy1
    assert _y <= dy0 + (_j3_y1 - j3_y0), (
        f"the protection column under TP2 reaches y={_y:.2f}, below J3's row (which ends at "
        f"y={dy0 + _j3_y1 - j3_y0:.2f}) -- it would no longer sit beside J3")

    # ROW 1'S TWO OP-AMPS, EACH WITH ITS OWN BYPASS, AND THE CLAMP'S CAPACITOR BETWEEN THEM AND
    # THE COLUMN (round 2 of the 2026-12-08 layout review, W2). Row 1 is J3, the protection
    # column, the output buffer (U11's cluster) and the max op-amp, and it was full: 0.37 mm
    # of the region's width was left after the max op-amp (derived with the packer). Each
    # MCP6004's own 0.1 uF beside its V+ pin (opamp_bypass_cluster()) widens its op-amp by
    # 1.61 mm, 3.22 mm for the two, and with shelf_fill()'s 1.2 mm between items the max
    # op-amp wrapped to a row of its own: the region ran to y = 48.4 against the 41.0 the
    # power corner can tolerate. No other row has the width (each ends within 1.9 mm of the
    # region's edge) and no row has the height to spare for a 9.2 mm part.
    #
    # So the strip between the column and the buffer, which held only the clamp's capacitor
    # beside the clamp (N9), now holds two capacitors on end, one above the other, both
    # CLUSTER_GAP off the column: the buffer's own bypass (the top one, its supply pad level
    # with U11's pin 4, a member of the buffer's cluster) and the clamp's (below it, turned so
    # its supply pad faces up, toward the clamp's +5V5 pin; their two +5V5 pads face each
    # other). The buffer cluster stands CLUSTER_GAP right of the strip, and the max op-amp's
    # cluster follows the buffer at whatever of shelf_fill()'s 1.2 mm the region's width
    # still allows, asserted not under ROW1_OPAMP_GAP_MIN_MM. Both are laid here, as TP2 and
    # the column are, and handed to the shelf as obstacles: shelf_fill() keeps 1.2 mm between
    # every pair of items and cannot lay this row. Its tallest-first order is unchanged: J3
    # still leads the row, and the next item (the averaging bank) still wraps to row 2.
    _clamp_lib, _clamp_mod = footprints[_clamp_c].split(":", 1)
    _kx0, _ky0, _kx1, _ky1 = local_courtyard(_clamp_lib, _clamp_mod)
    assert (_kx0, _ky0) == (-_kx1, -_ky1), (_clamp_c, _kx0, _kx1, _ky0, _ky1)
    _strip_x0 = max(slot[3][2] for slot in prot_slots) + CLUSTER_GAP
    _strip_x0 = max(_strip_x0, tp_reserved[2] + CLUSTER_GAP)
    _buf_x0, _buf_y0, _buf_x1, _buf_y1 = buffer_cluster.box
    _u_sum_m = [m for m in buffer_cluster.members if m[0] == dt["u_sum"]]
    _sum_c_m = [m for m in buffer_cluster.members if m[0] == dt["sum_byp_c"]]
    assert len(_u_sum_m) == 1 and len(_sum_c_m) == 1, buffer_cluster.members
    # The buffer's own capacitor leads the cluster: its box's left edge is the cluster's.
    _sc_lib, _sc_mod = footprints[dt["sum_byp_c"]].split(":", 1)
    _scx0, _scy0, _scx1, _scy1 = local_courtyard(_sc_lib, _sc_mod)
    _sum_c_box_x0 = _sum_c_m[0][1] + _scy0  # turned 90 deg: (lx, ly) -> (ly, -lx)
    assert abs(_sum_c_box_x0 - _buf_x0) < 1e-9, (
        f"{dt['sum_byp_c']} is not the buffer cluster's leftmost member")
    _sum_c_bottom = dy0 - _buf_y0 + _sum_c_m[0][2] - _scx0
    # The clamp's capacitor, turned 270 deg: pad 1 (+5V5) on top, its courtyard CLUSTER_GAP
    # below the buffer's capacitor, its left edge on the strip's.
    ((_c1x, _c1y, _a),) = footprint_pads(_clamp_lib, _clamp_mod)["1"]
    _clamp_c_x = _strip_x0 + _ky1
    _clamp_c_y = _sum_c_bottom + CLUSTER_GAP + _kx1
    _clamp_c_box = (_clamp_c_x - _ky1, _clamp_c_y - _kx1, _clamp_c_x + _ky1, _clamp_c_y + _kx1)
    _d6_ref, _d6_x, _d6_y, _d6_box, _d6_rot = next(s for s in prot_slots if s[0] == dt["d_clamp"])
    ((_p2x, _p2y, _a),) = footprint_pads(*footprints[_d6_ref].split(":", 1))["2"]
    _d6_pin2 = place_point(_d6_x, _d6_y, _d6_rot, _p2x, _p2y)
    _clamp_pad1 = place_point(_clamp_c_x, _clamp_c_y, 270, _c1x, _c1y)
    _clamp_d = math.dist(_d6_pin2, _clamp_pad1)
    assert _clamp_d <= 2.0, (
        f"{_clamp_c}'s +5V5 pad is {_clamp_d:.2f} mm from the clamp's +5V5 pin, over the 2.0 mm "
        f"N9 asks for (tests/test_placement.py, CLAMP_BYPASS_MAX_MM)")
    for _slot in prot_slots:
        _sb = _slot[3]
        assert (_clamp_c_box[0] >= _sb[2] + CLUSTER_GAP - 1e-9 or _clamp_c_box[3] <= _sb[1]
                or _clamp_c_box[1] >= _sb[3]), f"{_clamp_c} would crowd {_slot[0]}"
    _clamp_c_box = tuple(round(v, 6) for v in _clamp_c_box)
    _buf_box = (_strip_x0, dy0, _strip_x0 + _buf_x1 - _buf_x0, dy0 + _buf_y1 - _buf_y0)
    _max_x0, _max_y0, _max_x1, _max_y1 = max_cluster.box
    _row1_gap = min(1.2, dx1 - _buf_box[2] - (_max_x1 - _max_x0))
    assert _row1_gap >= ROW1_OPAMP_GAP_MIN_MM - 1e-9, (
        f"the max op-amp's cluster would stand {_row1_gap:.2f} mm right of the buffer's, under "
        f"ROW1_OPAMP_GAP_MIN_MM ({ROW1_OPAMP_GAP_MIN_MM}) -- the row no longer fits the region")
    _max_box = (_buf_box[2] + _row1_gap, dy0, _buf_box[2] + _row1_gap + _max_x1 - _max_x0,
                dy0 + _max_y1 - _max_y0)
    assert _max_box[2] <= dx1 + 1e-9, (_max_box, dx1)
    assert _clamp_c_box[3] <= _buf_box[3], (
        f"{_clamp_c} reaches y={_clamp_c_box[3]:.2f}, below the buffer's row")

    # The coupling-nut keep-out round the BNC (see bnc_nut_keepout()): its axis is pad 1, the
    # centre pin, which is this footprint's own origin. The reserved protection column under
    # TP2 is inside it and is all shorter than the nut's lowest edge (checked board-wide by
    # self_check_bnc_nut_keepout() after placement, not assumed here).
    assert footprints[dt["j_bnc"]] == BNC_FOOTPRINT, footprints[dt["j_bnc"]]
    nut_keepout = bnc_nut_keepout((j3_x, j3_y))
    y_detector_end = shelf_fill(
        lay, footprints, detector_items, dx0, dy0, dx1 - dx0,
        obstacles=[hole_bbox(2), tp_reserved, *(slot[3] for slot in prot_slots),
                   _clamp_c_box, _buf_box, _max_box],
        keepouts=[(*nut_keepout, dt["j_bnc"])],
    )  # BOLT_XY_MM[2] == (78, 18) falls inside this region -- H3.
    assert y_detector_end <= dy1, f"detector region ran to y={y_detector_end:.1f}, region ends {dy1}"
    _bank_x0 = min(real_bbox(b, footprints, c)[0] for c in _rms_film)
    assert abs(_bank_x0 - (dx0 - bank_overhang)) < 1e-6, (
        f"the averaging bank starts at x={_bank_x0:.3f}, not at its row's start "
        f"{dx0 - bank_overhang:.3f}: its {bank_overhang:.2f} mm overhang is only safe there")
    assert _bank_x0 > max(REGION_MARKER[2], REGION_SENSOR[2]), (
        f"the averaging bank's overhang reaches x={_bank_x0:.3f}, into the marker/sensor column")

    # J3's REAL landing place, confirmed rather than assumed before TP2 is placed beside
    # it: if a future footprint substitution ever makes J3 no longer the tallest detector
    # item, it would land somewhere shelf_fill() chose instead of the corner this
    # reservation assumed, and tp_reserved above would then guard the wrong square of
    # board -- this is what catches that rather than silently mis-placing TP2 next to
    # empty space (or into whatever the obstacle-avoidance routed into it instead).
    assert b.ref_positions[dt["j_bnc"]][:2] == (round(j3_x, 3), round(j3_y, 3)), (
        f"J3 landed at {b.ref_positions[dt['j_bnc']][:2]}, not the {(round(j3_x, 3), round(j3_y, 3))} "
        f"this reservation assumed -- J3 is no longer the tallest item in detector_items, so "
        f"TP2's reserved slot is no longer beside it"
    )
    lay(dt["tp_shield"], round(tp_x, 3), round(tp_y, 3))
    for _ref, _x, _py, _box, _rot in prot_slots:
        lay(_ref, round(_x, 3), round(_py, 3), _rot)
    lay(_clamp_c, round(_clamp_c_x, 3), round(_clamp_c_y, 3), 270)
    for _cl, _bx in ((buffer_cluster, _buf_box), (max_cluster, _max_box)):
        _ox, _oy = _bx[0] - _cl.box[0], _bx[1] - _cl.box[1]
        for _mref, _mdx, _mdy, _mrot in _cl.members:
            if _mrot:
                lay(_mref, round(_ox + _mdx, 3), round(_oy + _mdy, 3), _mrot)
            else:
                lay(_mref, round(_ox + _mdx, 3), round(_oy + _mdy, 3))
    _tp_j3_d = math.dist(b.ref_positions[dt["tp_shield"]][:2], b.ref_positions[dt["j_bnc"]][:2])
    assert _tp_j3_d < 15.0, (
        f"TP2 (shield tie) is {_tp_j3_d:.2f}mm from J3's shell bond -- spec Sec.4.1 wants one "
        f"co-located tie point, not a second ground reference at the far end of a trace. "
        f"tests/test_placement_generator.py asserts the same threshold against the written "
        f"board, independently of how this placement was produced."
    )

    # === Swap-marker hold timer (REGION_MARKER) ==============================
    # Everything of the marker except the SPDT group above. See REGION_MARKER for why it is
    # here and what it is kept clear of.
    _ref_hi, _ref_lo, _ref_fb = dt["mark_sense_r"]
    _hold_r, _hold_c = dt["hold_rc"]
    _th_hi, _th_lo = dt["hold_th_r"]
    hold_cluster = grid_cluster(footprints, "swap-marker hold timer", [
        [[_hold_c], [dt["hold_d"]], [_hold_r, _th_hi]],
        [[dt["u_mark_cmp"]], [_ref_hi, _ref_lo], [_ref_fb, _th_lo], [_cmp_byp]],
    ])
    # The rail-failure override (Task 5 ruling C1; see REGION_MARKER): the TLV7041 with its
    # VBAT divider and bypass cap beside it.
    rail_fail_cluster = ic_side_cluster(footprints, dt["u_rail_fail"], left_cols=[],
                                        right_cols=[[*dt["rail_fail_r"], dt["rail_fail_c"]]])
    mx0, my0, mx1, my1 = REGION_MARKER
    y_marker_end = shelf_fill(lay, footprints, [hold_cluster, rail_fail_cluster], mx0, my0,
                              mx1 - mx0)
    assert y_marker_end <= my1, f"the marker hold timer ran to y={y_marker_end:.2f}, region ends {my1}"

    # === Power corner ========================================================
    # Its own y0 is chained off y_detector_end (+ a real gap) rather than a hand-picked
    # constant, so the two can never end up separated by less clearance than shelf_fill()
    # actually needed above -- a fixed REGION_POWER top edge is exactly the kind of number
    # that silently stops being true the moment REGION_DETECTOR's own content (or the
    # obstacle it routes around) changes.
    #
    # NP-F POWER (2026-12-06, plan Task 2). The doubler cluster, the LDO's reserved slot
    # beside it and the Sec.4.2 LC-radius asserts are gone with the doubler. What remains is
    # one pack: the pack entry, ideal diode, holdover bank and balancer, the LDO (as a
    # cluster with its own passives -- see ic_side_cluster()) and the reference, around H4.
    pw = role_refs["power"]
    px0, _py0_nominal, px1, py1 = REGION_POWER
    py0 = max(_py0_nominal, y_detector_end + 2.0)

    # Two passes, the same reserve-then-pack pattern this file uses elsewhere. The tall
    # strip -- the pack connector and the holdover bank (four 8.5 mm D8 cells and their
    # balancer, one row_cluster) -- is RESERVED along the board's bottom edge first; every
    # other power part then packs above it, around H4 and the sensor shelf's band. A single
    # tallest-first pack puts the 10.4 mm balancer, J1 and the cells in the first row and
    # leaves the bottom of the region to row-wrap waste: measured at 33 mm wide it ran to
    # y=83.8, and at every boundary from x=45 to x=31 to y=72.4.
    #
    # Each IC's own passives travel with it as a Cluster, so the packer cannot scatter them:
    # the LDO (ESR resistor and output cap at OUT, input cap and feedback divider at IN/FB),
    # the ideal diode (P-FET with its controller and gate resistor, then the BSS138 return,
    # the bleed that returns through it and the GND_SW clamp), the pack entry (TVS, then the ferrite and entry
    # cap, then the sense divider), and the reference with its two caps.
    ldo_cluster = ic_side_cluster(
        footprints, pw["u_ldo"],
        # LP2951 SOIC-8: OUT (1) is the top-left pin, IN (8) and FEEDBACK (7) the top-right
        # two (TI SLVS582L pin diagram). The ESR resistor and output cap go left, at OUT; the
        # input cap and the feedback divider go right, at IN and FEEDBACK.
        left_cols=[[pw["ldo_esr_r"], pw["ldo_c"][1]]],
        right_cols=[[pw["ldo_in_c"], pw["ldo_r"][0]], [pw["ldo_c"][0], pw["ldo_r"][1]]],
    )
    u_id, q_id, r_gs, q_gate = pw["ideal_diode"]
    r_sense_hi, r_sense_lo, r_bleed = pw["pack_sense_r"]
    id_cluster = ic_side_cluster(footprints, q_id, left_cols=[],
                                 right_cols=[[u_id, r_gs], [q_gate, r_bleed],
                                             [*pw["gnd_clamp"], *pw["gnd_snub"]]])
    entry_cluster = ic_side_cluster(footprints, pw["tvs"], left_cols=[],
                                    right_cols=[[pw["ferrite"], pw["entry_c"]],
                                                [r_sense_hi, r_sense_lo]])
    ref_cluster = ic_side_cluster(footprints, pw["u_ref"], left_cols=[], right_cols=[pw["ref_c"]])
    bank_cluster = row_cluster(footprints, "holdover bank",
                               [(pw["bank_bal"][0], 90), *((c, 0) for c in pw["bank_c"])],
                               gap_after={pw["bank_bal"][0]: BANK_BALANCER_CELL_GAP_MM})

    band_items = [*pw["pack_conn"], bank_cluster]
    band_h = max(bank_cluster.box[3] - bank_cluster.box[1],
                 *(bbox_of(r)[3] - bbox_of(r)[1] for r in pw["pack_conn"]))
    band_y0 = py1 - 0.5 - band_h   # 0.5 mm off the board edge, as REGION_EXPFACE's own shelf ends
    y_band_end = shelf_fill(lay, footprints, band_items, px0, band_y0, px1 - px0)
    assert y_band_end <= py1 - 0.5 + 1e-9, (
        f"the pack-connector/bank strip wrapped (ends y={y_band_end:.2f}): REGION_POWER is "
        f"{px1 - px0:.1f} mm wide and the strip needs one row"
    )
    _band_boxes = [real_bbox(b, footprints, r) for r in
                   (*pw["pack_conn"], *pw["bank_bal"], *pw["bank_c"])]
    band_reserved = (min(bx[0] for bx in _band_boxes) - 1.2, min(bx[1] for bx in _band_boxes) - 1.2,
                     max(bx[2] for bx in _band_boxes) + 1.2, max(bx[3] for bx in _band_boxes) + 1.2)

    power_items = [*pw["inrush"], id_cluster, ldo_cluster, entry_cluster, ref_cluster]
    # Everything on power.kicad_sch except SW1, which floorplan.md places on the
    # Experimenter face (see exp_items below), and the strip above.
    power_obstacles = [hole_bbox(3), band_reserved]  # BOLT_XY_MM[3]==(78,52) (H4)
    if px0 < REGION_SENSOR[2]:
        # This region starts left of REGION_SENSOR's right edge, so for x < sx1 it shares a
        # column with the sensor shelf, which ends at y_sensor_end -- below this region's
        # own py0. Keep out of that band by the same 0.5 mm REGION_EXPFACE keeps (its ey0).
        power_obstacles.append((REGION_SENSOR[0], REGION_SENSOR[1], REGION_SENSOR[2],
                                y_sensor_end + 0.5))
    y_power_end = shelf_fill(
        lay, footprints, power_items, px0, py0, px1 - px0, obstacles=power_obstacles,
    )
    assert y_power_end <= band_reserved[1], (
        f"the power parts above the bank strip ran to y={y_power_end:.2f}, into the strip's "
        f"reservation at y={band_reserved[1]:.2f}"
    )
    y_power_end = y_band_end
    assert y_power_end <= py1, f"power region ran to y={y_power_end:.1f}, region ends {py1}"

    # === Experimenter face (nothing here faces the animal) ==================
    ind = role_refs["indicators"]
    ex0, _ey0_nominal, ex1, ey1 = REGION_EXPFACE
    # Its own y0 is chained off y_sensor_end (+ a real gap), the same pattern REGION_POWER
    # already uses against y_detector_end, above, and for the same reason: REGION_SENSOR and
    # REGION_EXPFACE share a Y-band (see this module's own REGION_* comments) with only a
    # sliver of nominal overlap tolerance between them. 0.5 is a packing buffer, not the
    # real safety net: self_check() below verifies every real courtyard pairwise.
    ey0 = max(_ey0_nominal, y_sensor_end + 0.5)

    # The three gauge LEDs (gauge_led, value APT3216SGC) get their OWN dedicated
    # shelf_fill() run and are then RESERVED, so exp_items packs around them: adjacent in
    # iteration order is not adjacent in placed position, and folded into exp_items they
    # can straddle an obstacle and strand one segment away from the rest. A dedicated call
    # is what makes "one bar behind one cutout" (floorplan.md) a property of the placement.
    # ind["gauge_led"] is in GAUGE_CHANNELS order, i.e. ascending designator order.
    #
    # NP-F POWER (2026-12-06): the bar was four LEDs -- the charge-status LED made the
    # fourth -- reserved in the band J2 (the USB-C receptacle, itself reserved at the board
    # edge) occupied. J2 and the charge-status LED left with USB charging. The bar keeps the
    # same place on the panel -- this region's bottom-left corner, 0.5 mm off the board edge
    # -- now derived from the region and the LED's own courtyard instead of from J2's.
    led_run = list(ind["gauge_led"])
    _led_h = max(bbox_of(r)[3] - bbox_of(r)[1] for r in led_run)
    led_y0 = ey1 - 0.5 - _led_h
    shelf_fill(lay, footprints, led_run, ex0, led_y0, ex1 - ex0, obstacles=[hole_bbox(1)])
    # H2 (BOLT_XY_MM[1], y 49.55..54.45) is far above this band; passed anyway so a footprint
    # change that moves the bar cannot silently land a LED on the hole.
    _led_boxes = [real_bbox(b, footprints, r) for r in led_run]
    assert all(bx is not None for bx in _led_boxes), "a gauge LED draws no courtyard"
    led_reserved = (min(bx[0] for bx in _led_boxes) - 1.2, min(bx[1] for bx in _led_boxes) - 1.2,
                    max(bx[2] for bx in _led_boxes) + 1.2, max(bx[3] for bx in _led_boxes) + 1.2)
    assert (min(bx[0] for bx in _led_boxes) >= ex0
            and max(bx[2] for bx in _led_boxes) <= ex1
            and max(bx[3] for bx in _led_boxes) <= ey1), (
        f"the gauge-LED bar's own courtyards span x {min(bx[0] for bx in _led_boxes):.2f}.."
        f"{max(bx[2] for bx in _led_boxes):.2f}, y to {max(bx[3] for bx in _led_boxes):.2f} -- "
        f"outside REGION_EXPFACE ({ex0}, {ey0:.2f}, {ex1}, {ey1})"
    )
    # "One bar behind one cutout" asserted HERE as well as in tests/test_placement_generator.py,
    # resolved through role_refs, never typed designators.
    _led_xy = [b.ref_positions[r][:2] for r in led_run]
    assert len({round(y, 6) for _x, y in _led_xy}) == 1, (
        f"the gauge LEDs are on {len({round(y, 6) for _x, y in _led_xy})} different rows "
        f"({_led_xy}) -- they are meant to read as one bar, not as separate indicators"
    )
    _led_span = max(x for x, _y in _led_xy) - min(x for x, _y in _led_xy)
    assert _led_span < 25.0, f"the gauge LEDs span {_led_span:.2f}mm in x, not one bar"

    # The gauge comparator with its twelve 0603s (VBAT_SENSE divider, bypass, threshold
    # ladder, LED series resistors) in columns beside it, one Cluster -- five to a column,
    # which is what fits the SOIC-14's own 9.16 mm courtyard height. Packed loose, eleven
    # 0603s cost this region two extra rows it does not have once REGION_POWER takes the
    # width the holdover bank needs (see REGION_POWER).
    gauge_smalls = [*ind["vbat_sense_r"], ind["gauge_byp_c"], *ind["gauge_ref_r"],
                    *ind["gauge_led_r"]]
    # EACH THRESHOLD DIVIDER'S TOP RESISTOR IS TURNED 180 DEG (round 2 of the 2026-12-08
    # review). Each divider's two 0603s stand one above the other in a column; unturned, the
    # top one's tap (pad 2) sat at the column's right and the bottom one's (pad 1) at its
    # left, so every tap was a diagonal across +3V0REF and AGND pads. With U6's own capacitor
    # beside U6 (opamp_bypass_cluster()), +3V0REF reached the ladder from the east, along the
    # column, and walled in the GAUGE1_REF tap: the router left it open on all fourteen placements
    # tried with that capacitor moved and the ladder unturned (fifteen route runs, derived).
    # Turned, each top resistor's tap sits directly above its bottom one's and its +3V0REF
    # pad faces outward, and the board closes. Resolved by net: the ladder's resistors whose
    # pad 1 is +3V0REF.
    _tops = {r for r in ind["gauge_ref_r"] if nets[r].get("1") == "+3V0REF"}
    assert len(_tops) == 3 and all(nets[r]["2"].startswith("GAUGE") for r in _tops), (
        {r: nets[r] for r in ind["gauge_ref_r"]})
    gauge_cluster = ic_side_cluster(
        footprints, ind["u_gauge"], left_cols=[],
        right_cols=[[(r, 180) if r in _tops else r for r in gauge_smalls[i:i + 5]]
                    for i in range(0, len(gauge_smalls), 5)],
    )
    exp_items = [
        pw["switch"][0],   # SW1: a power-sheet part that floorplan.md places on this face
        ind["test_btn"], gauge_cluster,   # SW2 (TEST) + the gauge comparator and its passives
        # -- the LEDs themselves are led_run, above, not this list.
    ]
    y_exp_end = shelf_fill(
        lay, footprints, exp_items, ex0, ey0, ex1 - ex0,
        obstacles=[hole_bbox(1), led_reserved],
    )  # BOLT_XY_MM[1] == (24, 52) falls inside this region -- H2.
    assert y_exp_end <= ey1, f"experimenter-face region ran to y={y_exp_end:.1f}, region ends {ey1}"

    print(
        "region extents (y, mm): sensor->{:.1f}, detector->{:.1f}, power->{:.1f}, "
        "expface->{:.1f} (board height {:.0f})".format(
            y_sensor_end, y_detector_end, y_power_end, y_exp_end, H,
        )
    )

    # === Silkscreen references (fab-prep Task 3) ==============================
    # Placement is final here. Read the board as placed, choose each reference's position
    # (silk_labels.place_labels()), then write the board again from the same place() calls
    # with those positions. Only the Reference text differs between the two boards.
    courtyards = {r: real_bbox(b, footprints, r) for r in b.ref_positions}
    geo = read_geometry(b.render(), courtyards, (0.0, 0.0, W, H))
    labels = place_labels(geo, REF_TEXT_MM, SILK_STROKE_MIN_MM)
    hidden = sorted(r for r, at in labels.items() if at is None)
    print(f"silkscreen: {len(labels) - len(hidden)} of {len(labels)} references placed at "
          f"{REF_TEXT_MM} mm / {SILK_STROKE_MIN_MM} mm stroke; hidden (no clear place): "
          f"{', '.join(hidden) or 'none'}")
    b2 = new_board()
    b2.edge_rect(0, 0, W, H)
    for args, kwargs in place_calls:
        ref = args[2]
        at = labels[ref]
        extra: dict = {}
        if at is None:
            extra["ref_hide"] = True
        else:
            extra["ref_at"], extra["ref_angle"] = (at[0], at[1]), at[2]
        b2.place(*args, **kwargs, **extra)
    assert b2.ref_positions == b.ref_positions and b2.pad_positions == b.pad_positions

    # === The lab's mark and the caption on the back (fab-prep Task 4) ==========
    # After every footprint, so nothing earlier moves; AVATAR_* and CAPTION* say where.
    b2.silk_shapes(avatar_shapes(), "B.SilkS")
    for line, tx, ty in caption_lines():
        b2.silk_text(line, tx, ty, size=CAPTION_SIZE, layer="B.SilkS", justify="left top")

    board_text = fab_references(set_place_origin(b2.render(), PLACE_ORIGIN_MM),
                                FAB_REF_MIN_MM,
                                fab_ref_moves(role_refs["detector"]["max_d"], nets))

    OUT.mkdir(parents=True, exist_ok=True)
    PCB_PATH.write_text(board_text)
    print(f"wrote {PCB_PATH} ({PCB_PATH.stat().st_size} bytes)")
    print(f"{len(b.net_codes) - 1} nets, {len(b.footprints_text)} footprints placed "
          f"({expected} components + {len(hole_refs)} mounting holes)")

    self_check(b, footprints, u_sensor, hole_refs)
    self_check_bnc_nut_keepout(b, footprints, role_refs["detector"]["j_bnc"])
    self_check_sensor_band(b, footprints, u_sensor, hole_refs[0],
                           bottom=frozenset(a[2] for a, kw in place_calls
                                            if kw.get("layer", "F.Cu") == "B.Cu"))

    # Read the file back and re-measure the one distance this whole task's coupling
    # depends on -- see module docstring and gen_mule_pcb.py's own precedent ("measures
    # the artifact rather than the arithmetic that produced it").
    placed = read_placed_pads(PCB_PATH.read_text())
    u5_pads = [pos for (ref, _pad), pos in placed.items() if ref == u_sensor]
    # OUTCOME check, independent of how the fix that makes it pass actually works: until
    # task-10 fix round 1 (2026-08-13/14, task-10-report.md), ADXL354_LCC14.kicad_mod
    # (hardware/lib/wl-xshook.pretty/, gen_wl_xshook_footprints.py) encoded its Reference/
    # Value using the LEGACY `(fp_text reference "REF**" ...)` form, which kicad_pcb.py's
    # own Board.place() does not filter out of a library footprint (`_DROP_TAGS` has no
    # `fp_text` entry, only `"property"`) -- so the stale text survived placement sitting
    # alongside Board.place()'s own correct `(property "Reference" "U5" ...)`, and
    # `kicad-cli pcb upgrade` later promoted the stale one over the correct one. Since
    # read_placed_pads() identifies a footprint by its `(property "Reference" ...)` text,
    # it found U5's instance keyed under "REF**" instead of "U5": this exact list came
    # back empty even though all 14 pads were present and correctly netted in the file.
    # gen_wl_xshook_footprints.py now emits the modern `property` form instead (matching
    # every stock footprint this board places, and MountingHole:MountingHole_2.2mm_M2),
    # which lets Board.place()'s existing `_DROP_TAGS` drop the stale placeholder itself
    # -- fixed at the root, not patched here. This check stays regardless: it verifies
    # the written artifact, not whether the root fix holds. Asserting 14 here, not just
    # truthiness, confirms every pad resolved under the RIGHT name, not merely that the
    # name resolved at all.
    assert len(u5_pads) == 14, (
        f"found {len(u5_pads)} pads under reference {u_sensor!r} in the written file "
        f"(ADXL354_LCC14 has 14) -- if this is 0, U5's silkscreen reference likely "
        f"reverted to a stale placeholder (check ADXL354_LCC14.kicad_mod for a "
        f"reintroduced legacy `fp_text reference/value` -- see task-10-report.md)"
    )
    hole1_pos = [pos for (ref, _pad), pos in placed.items() if ref == hole_refs[0]]
    assert hole1_pos, f"{hole_refs[0]} has no pad in the written file"
    hx, hy = hole1_pos[0]
    d = math.dist((hx, hy), ACC_XY_MM)
    print(f"{hole_refs[0]} (bolt) measured at ({hx}, {hy}) in the written file; "
          f"ACC_XY_MM={ACC_XY_MM}; distance {d:.6f}mm")
    assert d < 1e-6, f"{hole_refs[0]} is {d:.6f}mm from ACC_XY_MM in the written file, not 0"
    u5_ref_pos = b.ref_positions[u_sensor][:2]
    print(f"{u_sensor} (sensor) placed at {u5_ref_pos}; ACC_XY_MM={ACC_XY_MM}")
    assert u5_ref_pos == ACC_XY_MM, f"{u_sensor} placed at {u5_ref_pos}, not ACC_XY_MM"

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
