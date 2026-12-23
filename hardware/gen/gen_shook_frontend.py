"""Generator for hardware/shook/sheets/frontend.kicad_sch -- Task 5 of
docs/superpowers/plans/2026-08-13-wl-shook.md (its "task brief", cited below, was a
working copy of that plan's Task 5 text, not kept in the repository): the wl-xshook front-end sheet. Places the ADXL354C accelerometer and
three identical per-axis 2nd-order, 2 Hz Sallen-Key high-pass stages that feed Task 6's
detector sheet.

Modelled directly on hardware/gen/gen_shook_power.py (Task 4), the immediately preceding
example of this exact kind of generator in this repo, already twice-reviewed: same GRID(),
two_pin(), per-stage _place_X(sch, refs) decomposition, same build()/main() split, same
on-sheet annotation style, same instance_path_prefix wiring for a CHILD sheet (this file is
a child of the already-committed hardware/shook/shook.kicad_sch, not a hierarchy root).

--------------------------------------------------------------------------------------
NET-NAME CONTRACT -- broader than the task brief's own Interfaces block, on a documented
ruling. task-5-brief.md's Interfaces block lists only "Produces: HP_X, HP_Y, HP_Z,
ACC_TEMP" -- but Task 8's future netlist assertions check for ACC_X/ACC_Y/ACC_Z by name,
and the plan's own "Net naming convention" table lists them under "Sensor raw"
(ACC_X, ACC_Y, ACC_Z, ACC_TEMP). The plan's table is authoritative over the brief's
Interfaces block on this point -- a known, already-ruled-on gap in the brief, not a scope
expansion invented here. CONTRACT_NETS below is 7 names, not 4, for that reason.
--------------------------------------------------------------------------------------
SINGLE-SUPPLY ARCHITECTURE -- this sheet's own interface contract (task-5-brief.md) lists
only +3V0REF and AGND as consumed from Task 4, not +5V5 (contrast Task 6's detector sheet,
whose own contract explicitly adds +5V5). Read here as a real constraint, not an omission:
the entire front end -- sensor AND the three active filters -- runs from the precision
3.000V reference alone, never from a battery-derived rail. Design spec Sec.4.1's own
reasoning (ADXL354 sensitivity is ratiometric to its own supply, so a rail that sags with
state of charge would make sensitivity itself drift across a session) applies with equal
force to the op-amp stage: if the FILTER's own supply sagged with the battery, the RC
networks' shared virtual-ground bias point would move with it too, adding a second, needless
drift term on top of the one spec decision 2 already accepts. Running the whole sheet from
+3V0REF removes that term entirely, at the cost of needing a local single-supply bias
network (VBIAS, see _place_vbias() below) that a split-rail design would not have needed.
--------------------------------------------------------------------------------------
SIBLING-SHEET REFERENCE COLLISION -- this is this project's SECOND real child sheet
(hardware/shook/sheets/power.kicad_sch, Task 4, already committed with real content: J1-J2,
SW1, R1-R10, C1-C9, Q1, U1-U4, D1, #PWR1-4). Per ../wl-sync/hardware/README.md's own "KiCad
gotchas" entry ("Two sibling child sheets, each built by an independent Sch instance,
silently mint DUPLICATE reference designators the moment both have real content" --
confirmed there to be silent for `kicad-cli sch erc` and visible only as a
`kicad-cli sch export netlist` warning, i.e. NOT caught by this task's own Step 4
verification command), build() below seeds `Sch(ref_start=find_max_refs(...))` from
power.kicad_sch's own already-committed text -- exactly the mechanism gen_shook_power.py's
own backport of kicad_sch.py added "for Task 5 on, which will need it the same way
wl-sync's own Task 8 did" (that file's own header comment). Confirmed empirically after
generation (see task-5-report.md): reference counters start past power.kicad_sch's own
maxima, and a fresh netlist export carries no "annotation errors" warning.
--------------------------------------------------------------------------------------
FILTER TOPOLOGY -- unity-gain Sallen-Key high-pass, EQUAL components (R1=R2=R, C1=C2=C) at
every axis. From nodal analysis (full derivation in task-5-report.md):

    H(s) = s^2 R1 R2 C1 C2 / (s^2 R1 R2 C1 C2 + s R1(C1+C2) + 1)
    wo = 1/sqrt(R1 R2 C1 C2)        Q = wo * C1 C2 R2 / (C1+C2)

With R1=R2=R, C1=C2=C: wo=1/(RC), Q=0.5 EXACTLY -- a repeated real pole, critically damped,
no peaking. Deliberate, not the textbook-default Butterworth (Q=0.707) alignment:
(a) it needs only ONE resistor value and ONE capacitor value, not two of each that could
each drift independently across three axes -- makes "match the three channels" (brief
Step 3) trivial rather than a second tolerance budget to track; (b) a non-peaking response
cannot ring on a shake-onset transient, which a higher-Q alignment can. The spec's own
"~30 dB on postural drift" framing (Sec.4.2) is about attenuation far below the corner,
which the asymptotic 40 dB/decade slope delivers regardless of Q -- Q only shapes the
transition near 2 Hz itself, and non-peaking is worth more there than passband flatness for
a signal this sheet's whole job is to keep free of self-inflicted artifacts.

C = 0.47uF (film, 5%, brief Step 2/3), R = 169k (E96, 1%): RC = 0.07943 s,
fc = 1/(2*pi*R*C) = 2.004 Hz. See _place_axis_filter() below.
--------------------------------------------------------------------------------------
SOLDER-SELECTABLE CORNER, AND WHY THIS SHEET DOES NOT BUILD A STUFFED DNP BANK -- brief
Step 2 requires the corner be solder-selectable (spec Sec.12 item 8: "2 Hz is a guess...").
The obvious literal implementation -- three parallel candidate resistor footprints per
position (R1/R2), two marked DNP -- was considered and NOT built, for a concrete, checked
reason: kicad_sch.py's Sch.place() hard-codes `(dnp no)` on every placed instance (no
parameter to set it otherwise), and this file must not edit that vendored function (repo
convention, and this task's own instructions). Faking DNP status via a Value-text suffix or
a hidden custom property would not change what `kicad-cli sch export netlist` or
`kicad-cli sch erc` actually see: three real resistor symbols wired in true parallel between
the same two nodes ARE three resistors electrically in this generator's own output,
regardless of what their Value string claims -- exactly the "plausible but wrong" silent
netlist-corruption failure mode hardware/README.md's gotchas warn about, here self-inflicted
rather than found in a stock library. Rather than risk that for a Step-2 checkbox, this
sheet places ONE resistor per position (R1x=R2x=169k) and documents the rework path on the
sheet itself (see _place_annotations(), "SOLDER-SELECT"): both R1 and R2 move together to a
different matched pair to change the corner (340k for ~1.0 Hz, 84.5k for ~4.0 Hz, C fixed,
Q=0.5 preserved either way) -- a genuine, pre-computed, single-footprint-per-position
solder-selectable design, just not a pre-stuffed bank. Flagged here for a reviewer to weigh
in on, and again in task-5-report.md; Task 6's detector sheet faces the identical question
for its own averaging-capacitor bank and should make its own call, not treat this as binding
precedent.
--------------------------------------------------------------------------------------
OP-AMP -- MCP6004 (Microchip), quad, rail-to-rail input/output, 1.8-6.0V single supply,
1MHz GBWP, ~100uA/amplifier IQ. Search-corroborated against multiple independent secondary
sources this session (radiolocman, components101, wellpcb, kynix, icdictionary all agree),
consistent with the KiCad stock symbol's own recorded Datasheet property and Description
("1MHz, Low-Power Op Amp"). THREE separate attempts to fetch Microchip's own primary PDF
this session were blocked or failed (direct URL 403, a wrong guessed Digikey URL, a Mouser
mirror timeout, an Octopart URL that resolved to an unrelated packaging-spec document) --
see task-5-report.md for the attempts. Confidence: HIGH on the numbers themselves (multiple
independent sources agree, and they match well-established, widely-taught characteristics
of one of the industry's most common low-power op-amps) but NOT independently read from
Microchip's own PDF this session -- said so plainly rather than presented with the same
confidence as the ADXL354's part-selection.md-sourced pin table.

STOCK SYMBOL STRUCTURE -- `Amplifier_Operational:MCP6004`, `(extends "LM2902")`, confirmed
via kicad_sch.py's OWN parser before writing this file (not assumed from a flat grep, which
mis-groups sub-blocks across adjacent unrelated symbols): units 1-4 carry three pins each
(in+/in-/out per amplifier), and V+(pin4)/V-(pin11) live in a FIFTH unit (unit=5) on their
own -- not merged into units 1-4, and not in a "unit 0" common block the way IH1215D's split
pins were (wl-sync README gotcha). Verified directly:
    unit 1: 1:out, 2:in-, 3:in+        unit 2: 5:in+, 6:in-, 7:out
    unit 3: 8:out, 9:in-, 10:in+       unit 4: 12:in+, 13:in-, 14:out
    unit 5: 4:V+, 11:V-
So this sheet places FIVE separate instances under the SAME reference (one `next_ref("U")`
call, four more `sch.place(..., unit=2..5, ...)` calls reusing that ref string) -- the
identical pattern gen_shook_power.py already uses for SW1's two DPDT poles (unit=1, unit=2,
same ref). One unit per axis (X=unit1, Y=unit2, Z=unit3) plus one for the VBIAS buffer
(unit4) plus the shared power pins (unit5).
--------------------------------------------------------------------------------------
Run directly: `python3 hardware/gen/gen_shook_frontend.py` (writes
hardware/shook/sheets/frontend.kicad_sch). Requires hardware/shook/shook.kicad_sch (Task 3)
AND hardware/shook/sheets/power.kicad_sch (Task 4) to already exist on disk -- build() reads
both: the first for its own ancestor path (see gen_shook_power.py's own module docstring for
why a child sheet needs this), the second for find_max_refs() (see "SIBLING-SHEET REFERENCE
COLLISION" above).
"""
from pathlib import Path

from kicad_sch import (
    Sch,
    find_max_refs,
    find_root_uuid,
    find_sheet_instance_path,
    pin_pos,
    write_project_stub,
)

OUT = Path(__file__).resolve().parent.parent / "shook" / "sheets"
SHOOK_ROOT_SCH = OUT.parent / "shook.kicad_sch"
POWER_SCH = OUT / "power.kicad_sch"  # sibling sheet -- read only for find_max_refs() below
FRONTEND_SHEETFILE = "sheets/frontend.kicad_sch"  # exactly as shook.kicad_sch's own (sheet
# ...) block spells its Sheetfile property (gen_shook.py's SHEET_NAMES /
# f"sheets/{name}.kicad_sch") -- find_sheet_instance_path() matches on this literal string.

# ---------------------------------------------------------------------------
# Contract nets -- see module docstring, "NET-NAME CONTRACT". 7 names, not the brief's
# literal 4: ACC_X/ACC_Y/ACC_Z are added per a documented ruling (this task's own
# instructions), matching Task 8's future netlist assertions and the plan's own
# "Net naming convention" table ("Sensor raw" row).
# ---------------------------------------------------------------------------
CONTRACT_NETS = [
    "ACC_X", "ACC_Y", "ACC_Z", "HP_X", "HP_Y", "HP_Z", "ACC_TEMP",
]
assert len(CONTRACT_NETS) == 7

# ---------------------------------------------------------------------------
# Footprints -- picked from the part actually being placed, same discipline
# gen_shook_power.py's own footprint-assignment comments document.
# ---------------------------------------------------------------------------
FOOTPRINT_ADXL354 = "wl-xshook:ADXL354_LCC14"  # Task 3's own footprint, verbatim lib id.
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"  # bypass/decoupling/bias -- ceramic is
# fine here: none of these are in the 2Hz signal path (see FOOTPRINT_C_FILM for the ones
# that are).
FOOTPRINT_C_FILM = "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2"  # WIMA
# MKS2-class (or Kemet/Vishay/Panasonic equivalent) polyester/PP box film, 5mm lead pitch --
# the real KiCad stock footprint for exactly this WIMA series/body size. Brief Step 2: "Use
# film capacitors: at 2 Hz the values are large, and a ceramic's voltage coefficient and
# dielectric absorption both land directly in the measurement band." A 0.47uF film cap is
# not practically available as a small SMD chip (a film dielectric needs physical bulk a
# ceramic chip package doesn't have at this value) -- THT is the correct, standard choice
# here, not a departure from this board's otherwise-SMD-first practice, which already
# includes THT for the JST cell connector and the DPDT switch (Task 4).
FOOTPRINT_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"
FOOTPRINT_JUMPER3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"  # 0.1" 3-pin
# THT header + a separate, off-BOM 2-pin shorting shunt -- matches the brief's own "jumper"
# language (a field-removable shunt, no soldering iron) as distinct from "solder-selectable"
# (used for the HP corner here, and per the plan, Task 6's averaging bank) -- a real,
# intentional distinction the brief draws between the two mechanisms, not an arbitrary
# implementation choice made here.
FOOTPRINT_TESTPOINT = "TestPoint:TestPoint_THTPad_1.5x1.5mm_Drill0.7mm"

# ---------------------------------------------------------------------------
# Layout grid -- every coordinate an exact multiple of 1.27mm (KiCad's schematic connection
# grid), same GRID() helper and reasoning as gen_shook_power.py's own.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


SAT_DX = GRID(38.1)   # satellite horizontal offset from its own stage anchor
SAT_DY = GRID(20.32)  # satellite vertical offset (row spacing for stacked satellites)

X_U_SENSOR, Y_U_SENSOR = GRID(40), GRID(35)      # ADXL354C
X_JP1, Y_JP1 = GRID(40), GRID(130)               # RANGE jumper
X_TP1, Y_TP1 = GRID(40), GRID(165)               # ACC_TEMP test point
# ADXL354's own LEFT-side pins (VSUPPLY/VDDIO/V1P8ANA/V1P8DIG/VSS/VSSIO) already crowd their
# own net labels against the symbol body -- Sch.label() always left-justifies (extends
# RIGHTWARD from the pin's own connection point) regardless of which side of the symbol that
# pin is on, so a LEFT-pointing pin's label runs back TOWARD the body rather than away from
# it (see task-5-report.md, "Self-review findings", for the full explanation -- this is an
# inherited characteristic of Task 3's pin layout meeting kicad_sch.py's label() behaviour,
# not something this task can fix without touching either). X_U_SENSOR is shifted right of
# gen_shook_power.py's usual X=20 start specifically to keep those left-pointing labels'
# own left edge on the page (confirmed empirically -- see task-5-report.md): at X=20 they
# reach a NEGATIVE schematic X, off the page entirely.
#
# The sensor's own three decoupling caps do NOT sit to its left either (an earlier draft
# placed them at X_U_SENSOR-SAT_DX, which layered a second set of labels directly into that
# same already-crowded, off-page zone, confirmed by rendering). They sit in their own row
# below the sensor instead, clear of every pin label.
X_SENSOR_C0, Y_SENSOR_C = GRID(40), GRID(70)
# Figure 58's added capacitors (fab-prep Task 8c): each 1 uF one row below its own pin's
# 0.1 uF, and VDDIO's pair in a third row under the V1P8 columns -- the free space between the
# capacitor row and JP1 (Y_JP1), clear of JP1's own column.
Y_SENSOR_C_BULK = Y_SENSOR_C + SAT_DY
Y_SENSOR_C_VDDIO = Y_SENSOR_C + 2 * SAT_DY

# ---------------------------------------------------------------------------
# FIGURE 58'S CAPACITORS (fab-prep Task 8c; owner decision 2026-12-07, "do what ever makes the
# best board"): ADXL354 data sheet Rev. B, p. 22, Figure 58 "ADXL354 Application Circuit"
# (read 2026-12-06 from a local copy not kept in the repo; the drawing rendered and checked)
# draws 0.1 uF in parallel with 1 uF from each of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO to ground.
# This sheet had one 0.1 uF per supply NET -- nothing at VDDIO, which shares +3V0REF with
# VSUPPLY -- and no 1 uF anywhere. Added: a 1 uF at each of the four pins and a 0.1 uF at VDDIO.
# ---------------------------------------------------------------------------

#: The five references, minted AFTER the BOM lock and above every sheet's own numbering
#: (C47, indicators, was the board's highest). Numbered in this sheet's order, they would have
#: taken C26-C30 and pushed every capacitor on the detector and indicators sheets up by five --
#: about twenty renamed parts for a change that adds five. So they are named here, and the two
#: sheets that seed their numbering off this one (gen_shook_detector.py, gen_shook_indicators.py)
#: read find_max_refs_before_task_8c(), which leaves these five out. build() asserts no sibling
#: sheet uses them; gen_shook_pcb.py's main() asserts no reference is placed twice.
#:   C48  VSUPPLY  1 uF     C49  V1P8DIG  1 uF     C50  V1P8ANA  1 uF
#:   C51  VDDIO    0.1 uF   C52  VDDIO    1 uF
FIGURE_58_ADDED_REFS = ("C48", "C49", "C50", "C51", "C52")

#: The four 1 uF capacitors' rating, chosen on DC bias at the rail they sit on (1.8 V on the
#: internal LDO outputs, 3.0 V on +3V0REF) and on height under the lid's clamp pillar. Samsung
#: Electro-Mechanics product pages, product.samsungsem.com/mlcc/<part>.do, read 2026-12-07 --
#: specification table and the page's own DC-bias curve (typical, 25 C, 1 kHz), interpolated:
#:   CL10B105KA8NNN  1.0 uF +/-10 % 25 V X7R 0603, 0.80 +/- 0.10 mm   -1.8 % @ 1.8 V  -7.1 % @ 3.0 V
#:   CL10A105KA8NNN  the same in X5R                                  -8.8 %          -23.2 %
#:   CL05A105KA5NQN  1.0 uF 25 V X5R 0402                             -9.8 %          -23.6 %
#: X7R 0603 keeps 0.93 uF at 3.0 V where either X5R keeps about 0.77 uF, and X7R holds over the
#: wider temperature range (-55..+125 C, against X5R's +85 C). The 0402 would sit closer (its
#: courtyard is 0.54 mm shorter) and buys nothing back for the derating. Height: 0.90 mm at
#: most, under the 2.25 mm the clamp pillar's fat stage allows (gen_shook_pcb.py,
#: sensor_band_conflicts()). 25 V is the rating whose curve was read; a lower-voltage X7R
#: substitute must show the same derating at 3.0 V. The MPN is pinned because the BOM groups on
#: Value, Footprint and MPN: without one these four would merge with C10/C15's MPN-less 1 uF
#: 0603 row and lend it this rating. Murata's pages were under maintenance on 2026-12-07 and TDK's
#: refused the fetch, so Samsung's is the one curve read.
SENSOR_BULK_C = {
    "Tolerance": "10%", "Voltage": "25V", "Dielectric": "X7R",
    "MPN": "CL10B105KA8NNNC", "Manufacturer": "Samsung Electro-Mechanics",
}


def find_max_refs_before_task_8c(sch_text: str) -> dict[str, int]:
    """find_max_refs() of frontend.kicad_sch with FIGURE_58_ADDED_REFS left out: what the
    sibling sheets generated after this one seed their reference counters from, so the five
    post-lock references move nothing (see FIGURE_58_ADDED_REFS)."""
    for ref in FIGURE_58_ADDED_REFS:
        sch_text = sch_text.replace(f'(property "Reference" "{ref}"', '(property "Reference" "_"')
    return find_max_refs(sch_text)

X_VBIAS, Y_VBIAS = GRID(140), GRID(35)           # bias divider + opamp unit 4 (buffer)
X_OPAMP_PWR, Y_OPAMP_PWR = GRID(140), GRID(130)  # opamp unit 5 (V+/V-) + its own bypass cap

X_FILT_X, Y_FILT_X = GRID(320), GRID(35)         # X-axis Sallen-Key stage (opamp unit 1)
X_FILT_Y, Y_FILT_Y = GRID(320), GRID(130)        # Y-axis (unit 2)
X_FILT_Z, Y_FILT_Z = GRID(320), GRID(225)        # Z-axis (unit 3)
# Every "row 1" Y anchor above (sensor, VBIAS, filter X) sits at Y=35, not Y=20 --
# gen_shook_power.py's own Y=20 start left a stage anchor's own -SAT_DY satellite (e.g. a
# filter's C1, at y-SAT_DY) only 0.32mm below the page's own top edge; by the time that
# satellite's OWN pin geometry is added the actual drawn element reached a small negative Y
# -- a few mm off the top of the page, confirmed by the same coordinate check. +15mm of
# headroom clears it with margin.
# X_VBIAS to X_FILT_* started at only a 90mm nominal gap (X_FILT_X was 230), which shrank to
# ~14mm between the VBIAS buffer's own OUTPUT PIN (opamp unit 4, offset +SAT_DX right of its
# own anchor) and the X-axis filter's C2 (offset -SAT_DX left of ITS anchor) -- confirmed as
# a genuine rendered collision (component bodies overlapping, not just label crowding) by
# rendering to SVG and inspecting it. Widened to a 180mm nominal gap (>100mm effective) --
# see task-5-report.md for the measured distances before and after.

# Text notes -- Sch.text() has no justify option (centres on X, gen_shook_power.py's own
# gotcha), so X_NOTE is a CENTRE point. Placed well right of every component column above,
# and the notes run down their own column starting near the top of the page.
X_NOTE, Y_NOTE0 = GRID(420), GRID(20)
NOTE_DY = GRID(3.81)


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", extra_props=None,
            ref=None):
    """Place a 2-pin part between two labeled nets -- local copy of the same helper
    gen_shook_power.py/gen_breakout_power.py each carry (kicad_sch.py is this project's
    shared machinery, not something to import a helper out of).

    TASK 9 (BOM lock): every Device:R placed through this helper gets a structured
    "Tolerance" property of "1%" by default, per this sheet's own explicit brief text
    ("Use 1% resistors and 5% film capacitors from the same reel across all three
    axes") and its own module docstring ("R = 169k (E96, 1%)") -- R1/R2 on all three
    axis filters and the VBIAS divider are all E96 1% values. A caller-supplied
    `extra_props["Tolerance"]` overrides this (no call site on this sheet does). Film
    capacitor tolerance (5%) is carried separately, via FILM_DIELECTRIC below, since
    it applies to Device:C, not Device:R.

    `ref`, when given, is used as-is instead of the next counter value: only for
    FIGURE_58_ADDED_REFS (fab-prep Task 8c), the parts added after the BOM lock.
    """
    if libname == "Device" and symname == "R":
        extra_props = {"Tolerance": "1%", **(extra_props or {})}
    if ref is None:
        ref = sch.next_ref(ref_prefix)
    else:
        assert ref in FIGURE_58_ADDED_REFS, f"{ref}: an explicit reference must be a post-lock one"
        assert ref not in sch.footprints, f"{ref} is already placed on this sheet"
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, extra_props=extra_props)
    x1, y1 = pin_pos(x, y, pins["1"])
    sch.label(net1, x1, y1)
    x2, y2 = pin_pos(x, y, pins["2"])
    sch.label(net2, x2, y2)
    return ref


def _place_sensor(sch, refs):
    """Step 1: ADXL354C, powered from +3V0REF (never a rail -- see module docstring),
    RANGE set to +-2g by default via a jumper (_place_range_jumper()), TEMP brought to an
    internal test point (_place_temp_testpoint()).

    Pin table and names taken verbatim from hardware/part-selection.md Sec.2.6 via Task 3's
    own gen_wl_xshook_lib.py (ADXL354_LEFT/ADXL354_RIGHT) -- not re-derived here. Every pin
    covered:
      RANGE(1)->ACC_RANGE(jumper)   ST1(2)->AGND   ST2(3)->AGND   TEMP(4)->ACC_TEMP
      VDDIO(5)->+3V0REF   VSSIO(6)->AGND   STBY(7)->+3V0REF (measurement mode, continuous --
        this design has no MCU to sequence standby/measurement, which is the whole point)
      V1P8DIG(8)->ACC_1V8D (local, decoupled only)   VSS(9)->AGND
      V1P8ANA(10)->ACC_1V8A (ditto)   VSUPPLY(11)->+3V0REF
      XOUT/YOUT/ZOUT(12/13/14)->ACC_X/ACC_Y/ACC_Z (contract nets)

    V1P8DIG/V1P8ANA are the part's own internal-LDO outputs (etype power_out -- Task 3's own
    reasoned choice for this design's mode, since VSUPPLY is tied to +3V0REF here, not to
    VSS, so the internal LDOs are active). The data sheet's pin table (Rev. B, p. 10, Table 8,
    pins 8 and 10): "This pin requires a decoupling capacitor." Task 5 placed one 0.1 uF per
    supply net here as a generic default; fab-prep Task 8c (2026-12-07) read Figure 58 (p. 22)
    -- 0.1 uF in parallel with 1 uF at each of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO -- and
    _place_figure_58_capacitors() adds the rest. The three 0.1 uF below keep their references.

    refs["sensor_c_pin"] records which supply pin each of the sensor's capacitors serves, by
    data-sheet pin name: the board generator places each beside that pin. It cannot be read
    off the netlist alone, because VSUPPLY and VDDIO are the same net.
    """
    u_ref = sch.next_ref("U")
    u_pins = sch.place(
        # Value stays "ADXL354C" -- tests/test_netlist.py locates this component by
        # `value == "ADXL354C"` (2 call sites), not by reference designator; changing
        # Value to the MPN would silently break connectivity-test lookups, which the
        # BOM-closure brief requires stay unchanged. MPN recorded via extra_props only.
        "wl-xshook", "ADXL354", u_ref, "ADXL354C",
        X_U_SENSOR, Y_U_SENSOR, footprint=FOOTPRINT_ADXL354,
        extra_props={"MPN": "ADXL354CEZ", "Manufacturer": "Analog Devices"},
    )
    u_map = {
        "1": "ACC_RANGE", "2": "AGND", "3": "AGND", "4": "ACC_TEMP",
        "5": "+3V0REF", "6": "AGND", "7": "+3V0REF",
        "8": "ACC_1V8D", "9": "AGND", "10": "ACC_1V8A", "11": "+3V0REF",
        "12": "ACC_X", "13": "ACC_Y", "14": "ACC_Z",
    }
    for num, net in u_map.items():
        x, y = pin_pos(X_U_SENSOR, Y_U_SENSOR, u_pins[num])
        sch.label(net, x, y)
    refs["u_sensor"] = u_ref

    # Below the sensor, not to its left -- see X_SENSOR_C0's own comment above.
    c_vsupply = two_pin(sch, "Device", "C", "C", "0.1uF", X_SENSOR_C0, Y_SENSOR_C, "+3V0REF", "AGND", footprint=FOOTPRINT_C_SMALL)
    c_1v8d = two_pin(sch, "Device", "C", "C", "0.1uF", X_SENSOR_C0 + SAT_DX, Y_SENSOR_C, "ACC_1V8D", "AGND", footprint=FOOTPRINT_C_SMALL)
    c_1v8a = two_pin(sch, "Device", "C", "C", "0.1uF", X_SENSOR_C0 + 2 * SAT_DX, Y_SENSOR_C, "ACC_1V8A", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["sensor_c"] = [c_vsupply, c_1v8d, c_1v8a]
    refs["sensor_c_pin"] = {c_vsupply: "VSUPPLY", c_1v8d: "V1P8DIG", c_1v8a: "V1P8ANA"}


def _place_figure_58_capacitors(sch, refs):
    """Figure 58's capacitors this sheet lacked (see FIGURE_58_ADDED_REFS): a 1 uF beside each
    supply pin's 0.1 uF, and VDDIO's own 0.1 uF and 1 uF. Placed LAST on the sheet, with
    explicit post-lock references, so no existing designator anywhere moves. Each 1 uF is the
    SENSOR_BULK_C part; VDDIO's 0.1 uF is the same unrated 0603 as the other three."""
    bulk = dict(SENSOR_BULK_C)
    pin_of = refs["sensor_c_pin"]
    col = {pin: x for x, pin in zip(
        (X_SENSOR_C0, X_SENSOR_C0 + SAT_DX, X_SENSOR_C0 + 2 * SAT_DX),
        ("VSUPPLY", "V1P8DIG", "V1P8ANA"))}
    net = {"VSUPPLY": "+3V0REF", "V1P8DIG": "ACC_1V8D", "V1P8ANA": "ACC_1V8A", "VDDIO": "+3V0REF"}
    plan = [  # (reference, pin, value, x, y, extra properties)
        ("C48", "VSUPPLY", "1uF", col["VSUPPLY"], Y_SENSOR_C_BULK, bulk),
        ("C49", "V1P8DIG", "1uF", col["V1P8DIG"], Y_SENSOR_C_BULK, bulk),
        ("C50", "V1P8ANA", "1uF", col["V1P8ANA"], Y_SENSOR_C_BULK, bulk),
        ("C51", "VDDIO", "0.1uF", col["V1P8DIG"], Y_SENSOR_C_VDDIO, None),
        ("C52", "VDDIO", "1uF", col["V1P8ANA"], Y_SENSOR_C_VDDIO, bulk),
    ]
    assert tuple(p[0] for p in plan) == FIGURE_58_ADDED_REFS
    added = []
    for ref, pin, value, x, y, props in plan:
        two_pin(sch, "Device", "C", "C", value, x, y, net[pin], "AGND",
                footprint=FOOTPRINT_C_SMALL, extra_props=props, ref=ref)
        pin_of[ref] = pin
        added.append(ref)
    refs["sensor_c_fig58"] = added
    # Figure 58's whole pair at each pin.
    for pin in ("VSUPPLY", "V1P8ANA", "V1P8DIG", "VDDIO"):
        assert sorted(sch.values[r] for r, p in pin_of.items() if p == pin) == ["0.1uF", "1uF"], pin


def _place_range_jumper(sch, refs):
    """RANGE default/alternate select (brief Step 1): a 3-pin 0.1" header + a 2-pin
    shorting shunt (off-BOM, field-removable -- matching the brief's own "jumper" language).
    Symbol Jumper:Jumper_3_Bridged12's own graphic shows pins 1-2 pre-bridged by default --
    pin1 (name "A", number "1") = AGND, pin2 (name "C", number "2", the common/wiper) =
    ACC_RANGE, pin3 (name "B", number "3") = +3V0REF. Default (1-2 bridged) = RANGE tied to
    AGND = +-2g (part-selection.md Sec.2.8: "ground = lower range"); moving the shunt to 2-3
    ties RANGE to +3V0REF (=VDDIO) = +-8g (spec Sec.12 item 3's escape hatch).

    ERC note: ACC_RANGE's only pins are the jumper's own "C" (passive) and the ADXL354's
    RANGE (input) -- no genuine driver directly on this local net, by design (the real
    connection is made by the shunt's physical bridge to AGND or +3V0REF, invisible to
    schematic-level connectivity). This is the same pattern gen_shook_power.py's own
    TS_BIAS net already uses (BQ21040's TS pin, input, fed only through a passive resistor
    to AGND) and that passed ERC clean there -- not a new risk introduced here.
    """
    jp_ref = sch.next_ref("JP")
    jp_pins = sch.place(
        "Jumper", "Jumper_3_Bridged12", jp_ref, "RANGE select (+-2g default, +-8g alt)",
        X_JP1, Y_JP1, footprint=FOOTPRINT_JUMPER3,
        extra_props={"MPN": "61300311121", "Manufacturer": "Würth"},
    )
    jp_map = {"1": "AGND", "2": "ACC_RANGE", "3": "+3V0REF"}
    for num, net in jp_map.items():
        x, y = pin_pos(X_JP1, Y_JP1, jp_pins[num])
        sch.label(net, x, y)
    refs["jp_range"] = jp_ref


def _place_temp_testpoint(sch, refs):
    """ACC_TEMP internal test point (brief Step 1, spec Sec.4.1/8.3): exists solely so a
    bench measurement (Task 14 Step 4) can characterise baseline drift against temperature
    -- the measurement the project accepted decision 2's drift risk on the explicit
    condition would be possible later. Internal only, reached with a probe or a soldered
    lead on an assembled board, not a front-panel connector (spec Sec.6's "no configuration
    exposed on the outside" is about controls; this is a measurement point, but it stays
    internal all the same).
    """
    tp_ref = sch.next_ref("TP")
    tp_pins = sch.place(
        "Connector", "TestPoint", tp_ref, "ACC_TEMP (bring-up only)",
        X_TP1, Y_TP1, footprint=FOOTPRINT_TESTPOINT,
    )
    x, y = pin_pos(X_TP1, Y_TP1, tp_pins["1"])
    sch.label("ACC_TEMP", x, y)
    refs["tp_temp"] = tp_ref


def _place_vbias(sch, refs, opamp_ref):
    """Single-supply bias network (module docstring, "SINGLE-SUPPLY ARCHITECTURE"): this
    sheet has no split rail, so each Sallen-Key stage's own "AC ground" (R2's far end, see
    _place_axis_filter()) needs a real, low-impedance DC reference at mid-supply, not true
    AGND -- tying R2 straight to AGND would starve every stage's own output swing to
    essentially zero (a single-supply op-amp output cannot go negative).

    R_biasA/R_biasB: 10.0k/10.0k from +3V0REF to AGND -> 1.500V at VBIAS_RAW. BUFFERED
    (opamp unit 4, a unity-gain follower) rather than used raw: three separate filter
    channels each load this node through their own R2 leg, and a shared HIGH-IMPEDANCE bias
    node would let one channel's own signal modulate the bias the other two see --
    cross-channel coupling through a shared reference is exactly the kind of channel
    mismatch brief Step 3 warns matters (Task 14's spin test compares the three axes
    against each other). A buffered, low-impedance VBIAS removes that coupling path
    entirely.
    """
    r_a = two_pin(sch, "Device", "R", "R", "10.0k", X_VBIAS, Y_VBIAS, "+3V0REF", "VBIAS_RAW", footprint=FOOTPRINT_R)
    r_b = two_pin(sch, "Device", "R", "R", "10.0k", X_VBIAS, Y_VBIAS + SAT_DY, "VBIAS_RAW", "AGND", footprint=FOOTPRINT_R)
    c_bias = two_pin(sch, "Device", "C", "C", "1uF", X_VBIAS, Y_VBIAS + 2 * SAT_DY, "VBIAS_RAW", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["vbias_r"] = [r_a, r_b]
    refs["vbias_c"] = c_bias

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", opamp_ref, "MCP6004-I/SL", X_VBIAS + SAT_DX, Y_VBIAS,
        unit=4, footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    x, y = pin_pos(X_VBIAS + SAT_DX, Y_VBIAS, u_pins["12"])  # IN+
    sch.label("VBIAS_RAW", x, y)
    x, y = pin_pos(X_VBIAS + SAT_DX, Y_VBIAS, u_pins["13"])  # IN- (feedback)
    sch.label("VBIAS", x, y)
    x, y = pin_pos(X_VBIAS + SAT_DX, Y_VBIAS, u_pins["14"])  # OUT
    sch.label("VBIAS", x, y)


def _place_opamp_power(sch, refs, opamp_ref):
    """MCP6004's shared V+/V- pins (unit 5 -- see module docstring, "OP-AMP") plus its own
    local supply bypass cap. V+(4)->+3V0REF, V-(11)->AGND: single-supply, ground-referenced,
    matching every other IC on this sheet (there is no second ground domain anywhere on this
    board -- plan's own floorplan section: "Ground is a single AGND pour... no split to get
    wrong").
    """
    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", opamp_ref, "MCP6004-I/SL",
        X_OPAMP_PWR, Y_OPAMP_PWR, unit=5, footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    x, y = pin_pos(X_OPAMP_PWR, Y_OPAMP_PWR, u_pins["4"])   # V+
    sch.label("+3V0REF", x, y)
    x, y = pin_pos(X_OPAMP_PWR, Y_OPAMP_PWR, u_pins["11"])  # V-
    sch.label("AGND", x, y)

    c_byp = two_pin(sch, "Device", "C", "C", "0.1uF", X_OPAMP_PWR, Y_OPAMP_PWR + SAT_DY, "+3V0REF", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["opamp_byp_c"] = c_byp


# Hidden per-instance property marking the film-cap positions as such in the BOM --
# "Dielectric" rather than "Description" specifically so it cannot collide with (or shadow)
# Device:C's own library-level Description field; place()'s extra_props appends a genuinely
# new property rather than overriding an existing one, but there is no reason to court the
# ambiguity when a distinct name is free.
#
# TASK 9 (BOM lock): "Tolerance" is now a SEPARATE structured property (not just parsed out
# of the Dielectric string above) so `kicad-cli sch export bom --fields "...,Tolerance,..."`
# actually emits a populated column for these six parts (C1/C2 on all three axis filters) --
# 5%, per this sheet's own brief text ("Use 1% resistors and 5% film capacitors... across all
# three axes") and Global Constraints. This is the one place on this board where a wrong
# capacitor tolerance is not cosmetic: these six parts are what Task 14's spin test can only
# tell apart from three genuinely-matched channels by disagreeing readings, not by an ERC or
# DRC check.
FILM_DIELECTRIC = {
    "Dielectric": "Film (WIMA MKS2-class polyester/PP or equivalent, 5% per brief Step 3) "
    "-- NOT ceramic, see sheet note HIGH-PASS STAGE",
    "Tolerance": "5%",
}


def _place_axis_filter(sch, refs, axis, unit, opamp_ref, in_net, out_net, x, y):
    """One 2nd-order, 2 Hz, unity-gain Sallen-Key high-pass stage (brief Step 2; module
    docstring "FILTER TOPOLOGY" for the derivation). Equal components: R1=R2=169k (1%),
    C1=C2=0.47uF (film, 5%) -- Q=0.5 exactly, fc=1/(2*pi*169k*0.47uF)=2.004Hz.

        in_net --C1-- FA --C2-- FB --(opamp +in)
                        |                |
                        R1               R2
                        |                |
                     out_net           VBIAS

    opamp: +in=FB, -in=out_net (unity-gain feedback), out=out_net. `unit` selects which of
    MCP6004's three per-axis amplifier units (1=X, 2=Y, 3=Z) this call wires -- pin numbers
    per axis confirmed directly against kicad_sch.py's own unit_pins() before writing this
    file (module docstring, "OP-AMP").
    """
    fa = f"FA_{axis}"
    fb = f"FB_{axis}"

    # FRONT-END RF SUSCEPTIBILITY (spec Sec.4.4, closing Sec.7.4's second clause:
    # "the high-impedance analog front end is opened to the rig's own fields").
    #
    # THE SERIES RESISTANCE IS NOT JUST THE ONE ON THIS BOARD. The ADXL354 drives
    # each of XOUT/YOUT/ZOUT through a fixed, on-chip 32kohm resistor, and the
    # datasheet names that resistor as the one an external capacitor is MEANT to
    # work against -- Theory of Operation, "Analog Output" (Rev.B 6/2020; see "HOW
    # THAT PASSAGE WAS READ" below): "The external filter uses a fixed, on-chip, 32 kOhm resistance in
    # series with each output in conjunction with the external capacitors to
    # implement the low-pass filter antialiasing and noise reduction prior to the
    # external ADC", and "These analog outputs also have an internal 32 kOhm series
    # resistor that can be used with an external capacitor to set the bandwidth of
    # the output". The figure is now also carried in part-selection.md Sec.2.8's
    # electricals table; its absence from that table is what let the Phase 2 plan
    # size this RC against the board resistor alone.
    #
    # HOW THAT PASSAGE WAS READ, stated because this number is load-bearing:
    # UPGRADED 2026-09-12 (second pass) from a third-party HTML transcription to a
    # real PDF -- the Farnell mirror farnell.com/datasheets/4097455.pdf, Rev.B (6/2020),
    # 42 pages, text extracted with pdftotext; URL from the DigiKey Product Information
    # v4 media endpoint for ADXL354CEZ. ADI's own analog.com PDF still read-timed-out on
    # every attempt across two sessions, so this is a distributor mirror rather than
    # ADI's own file -- but it is a primary document.
    #
    # The read also CORRECTED an earlier claim here: the 32k is NOT prose-only. It is a
    # tabulated spec -- Table 1, under "OUTPUT AMPLIFIER (XOUT, YOUT, ZOUT, and TEMP
    # pins)": "Output Series Resistance ... 32 ... kOhm", the 32 sitting in the TYP
    # column with Min and Max BLANK. So the datasheet publishes no bounded spread for
    # it, and the realized corner below is a NOMINAL figure whose part-to-part
    # variation the datasheet does not bound. That is tolerable only because of the
    # margin: 16.08kHz clears part-selection.md Sec.3.1's mandatory >=1kHz floor by 16x,
    # so even a large unpublished spread leaves the requirement met.
    #
    # REALIZED CORNER, with that term included:
    #   R_series = 32.0k (on-chip) + 1.00k (r_in below) = 33.0k
    #   fc = 1/(2*pi*33.0k*300pF) = 16.08kHz
    # Not 1/(2*pi*1.00k*C). The plan's own derivation omitted the 32k and therefore
    # specified 10nF, which realizes 1/(2*pi*33.0k*10nF) = 482Hz -- BELOW the
    # sensor's own 1.5kHz anti-alias cutoff instead of a decade above it, and below
    # the >=1kHz input-bandwidth requirement part-selection.md Sec.3.1 makes
    # MANDATORY and the LTC1966-over-LTC1967/LTC1968 selection rests on. That is a
    # filter that narrows what the instrument measures, which is exactly what spec
    # Sec.4.4's "sized to sit decades above 2 Hz" exists to forbid. 300pF restores
    # the intent: 16.08kHz is 10.7x above the 1.5kHz anti-alias cutoff, 8.5x above
    # the 1.9kHz overall -3dB figure, 6.7x above the 2.4kHz mechanical resonance,
    # 16.1x above the mandatory >=1kHz floor, and 8022x above this sheet's own
    # 2.004Hz high-pass. Nothing the sensor can report reaches it.
    #
    # WHETHER THE 1.00k STILL EARNS ITS PLACE -- examined, not inherited. Against
    # 32k it contributes 3.0% of the series impedance; drop it and the corner moves
    # 16.08kHz -> 16.58kHz, still correct on every count above. So it is retained,
    # not required, and the reason is that it is the ONLY part of this RC's series
    # impedance the board controls. The 32k dominates, and the datasheet states it as
    # a single fixed figure with no tolerance beside it (see part-selection.md
    # Sec.2.8) -- so the spread of an untrimmed on-chip resistor is not something this
    # design can bound from the document it read. If a built board's realized corner
    # turns out wrong because real silicon is not 32.0k, r_in is the single footprint per
    # axis that can correct it without touching c_in, which is also the part that
    # sets axis-to-axis match. Same reasoning as this sheet's own "SOLDER-SELECT"
    # note on R1/R2: keep one deliberately-chosen element in a network you would
    # otherwise have no handle on. It is NOT kept for its 3%.
    #
    # It cannot move the published 2 Hz corner: 1.00k / 169k = 0.59%, smaller than
    # the 1% tolerance the 169k resistors already carry. Sec.6 is a gate on this.
    #
    # MATCHED ACROSS AXES for the same reason this stage's own Sallen-Key R1/R2 and
    # C1/C2 are (see FILM_DIELECTRIC above): a per-axis mismatch is a channel gain
    # error, not a timing one. Order all three R and all three C as one line each,
    # from one reel. (Not cited by reference designator: ref_start seeding from
    # sibling sheets, plus this stage's own new parts, means those six caps are not
    # even contiguous any more -- not a stable identity to hang a claim on.)
    filt_net = f"{in_net}_F"
    r_in = two_pin(sch, "Device", "R", "R", "1.00k", x - 2 * SAT_DX, y - SAT_DY,
                   in_net, filt_net, footprint=FOOTPRINT_R)
    c_in = two_pin(sch, "Device", "C", "C", "300pF", x - 2 * SAT_DX, y,
                   filt_net, "AGND", footprint=FOOTPRINT_C_SMALL,
                   extra_props={"Voltage": "50V", "Tolerance": "5%", "Dielectric": "C0G"})
    refs.setdefault("rfi_r", []).append(r_in)
    refs.setdefault("rfi_c", []).append(c_in)

    c1 = two_pin(sch, "Device", "C", "C", "0.47uF", x - SAT_DX, y - SAT_DY, filt_net, fa, footprint=FOOTPRINT_C_FILM, extra_props=FILM_DIELECTRIC)
    c2 = two_pin(sch, "Device", "C", "C", "0.47uF", x - SAT_DX, y, fa, fb, footprint=FOOTPRINT_C_FILM, extra_props=FILM_DIELECTRIC)
    r1 = two_pin(sch, "Device", "R", "R", "169k", x - SAT_DX, y + SAT_DY, fa, out_net, footprint=FOOTPRINT_R)
    r2 = two_pin(sch, "Device", "R", "R", "169k", x + SAT_DX, y - SAT_DY, fb, "VBIAS", footprint=FOOTPRINT_R)
    refs.setdefault("filter_c", []).extend([c1, c2])
    refs.setdefault("filter_r", []).extend([r1, r2])

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", opamp_ref, "MCP6004-I/SL", x, y,
        unit=unit, footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    pin_in_plus = {1: "3", 2: "5", 3: "10"}[unit]
    pin_in_minus = {1: "2", 2: "6", 3: "9"}[unit]
    pin_out = {1: "1", 2: "7", 3: "8"}[unit]
    px, py = pin_pos(x, y, u_pins[pin_in_plus])
    sch.label(fb, px, py)
    px, py = pin_pos(x, y, u_pins[pin_in_minus])
    sch.label(out_net, px, py)
    px, py = pin_pos(x, y, u_pins[pin_out])
    sch.label(out_net, px, py)


def _place_annotations(sch):
    """On-sheet documentation notes -- Sch.text() takes one line at a time (kicad_sch.py's
    own gotcha: a raw newline in a (text ...) element makes KiCad refuse to load the file),
    so each note is wrapped into short lines here rather than passed as one multi-line
    string, matching gen_shook_power.py's own convention.
    """
    lines_quote = [
        "WHY THIS STAGE EXISTS AT ALL (brief Step 2, verbatim):",
        '"A series capacitor rejects DC exactly, so the 1 g gravity component is',
        'removed rather than subtracted -- which is what makes mounting orientation',
        'irrelevant. 2nd order puts ~30 dB on postural drift where 1st order manages',
        '~16 dB."',
    ]
    lines_supply = [
        "SUPPLY: ADXL354C runs from +3V0REF, never a rail. Sensitivity is ratiometric",
        "to its own supply (spec Sec.4.1) -- powering it from a battery-derived rail",
        "would make gain track state of charge, a slow, invisible drift across a",
        "session. The op-amp stage on this sheet is powered from +3V0REF too, for the",
        "identical reason: a sagging supply would move each filter's own VBIAS bias",
        "point along with it, adding a second drift term on top of the one spec",
        "decision 2 already accepts.",
    ]
    lines_decoupling = [
        "DECOUPLING (fab-prep Task 8c, owner 2026-12-07): 0.1uF in parallel with 1uF",
        "from each of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO to ground -- ADXL354 data",
        "sheet Rev. B, p. 22, Figure 58. The 1uF parts are X7R 25V 0603 (CL10B105KA8NNNC):",
        "-7.1% at 3.0V on its maker's DC-bias curve, where an X5R loses ~23%. On the",
        "board each 0.1uF sits nearest its pin. C48-C52 are numbered past every sheet",
        "so that no existing designator moved.",
    ]
    lines_temp = [
        "ACC_TEMP (TP1) exists solely so a bench measurement (spec Sec.8.3, Task 14",
        "Step 4) can characterise baseline drift against temperature. The project",
        "accepted a known baseline-drift risk (spec decision 2) on the explicit",
        "condition that this measurement is possible later -- this test point is",
        "what keeps that promise.",
    ]
    lines_range = [
        "RANGE (JP1): 3-pin header + a removable 2-pin shunt. Default (pins 1-2",
        "bridged, as drawn) ties RANGE to AGND = +-2g. Move the shunt to pins 2-3 to",
        "tie RANGE to +3V0REF (=VDDIO) = +-8g -- the escape hatch spec Sec.12 item 3",
        "flags as the thing most likely to need changing after the first real",
        "session.",
    ]
    lines_filter = [
        "HIGH-PASS STAGE, per axis (X/Y/Z identical): unity-gain Sallen-Key,",
        "R1=R2=169k (1%), C1=C2=0.47uF (film, 5%). Equal components give Q=0.5",
        "exactly (a repeated real pole -- critically damped, no peaking), a",
        "deliberate choice over the textbook Butterworth Q=0.707: it needs only ONE",
        "R value and ONE C value to match across all three axes (brief Step 3), and",
        "cannot ring on a shake-onset transient. fc = 1/(2*pi*R*C) =",
        "1/(2*pi*169k*0.47uF) = 2.004 Hz.",
    ]
    lines_solder = [
        "SOLDER-SELECT: R1/R2 are a single, deliberately-chosen 1% resistor per",
        "position, not a pre-stuffed multi-footprint bank -- a true parallel bank",
        "was considered and rejected because this generator has no way to mark a",
        "placed part DNP that kicad-cli's own netlist export actually honours",
        "(kicad_sch.py is vendored and not edited here), and faking DNP via text",
        "would leave three real resistors in true parallel in the exported netlist,",
        "silently wrong. To change the corner, replace BOTH R1 and R2 (same axis)",
        "with a matched pair: 340k for ~1.0 Hz, 84.5k for ~4.0 Hz (C fixed at",
        "0.47uF, Q=0.5 preserved either way). Moving only one resistor shifts Q as",
        "well as fc -- always change the pair together.",
    ]
    lines_match = [
        "CHANNEL MATCHING: R1/R2/C1/C2 use the identical nominal value on all three",
        "axes -- order all six 169k resistors and all six 0.47uF film caps as one",
        "batch from one reel/lot (brief Step 3). Task 14's spin test compares the",
        "three axes against each other; channel mismatch here is the error that",
        "actually shows up, and it shows up as three disagreeing readings, not as",
        "anything ERC can see.",
    ]
    lines_vbias = [
        "VBIAS: this sheet has no split rail, so each stage's own R2 returns to a",
        "buffered 1.500V mid-supply node (opamp unit 4), not to AGND -- a",
        "single-supply op-amp output cannot swing negative. The buffer (not a bare",
        "divider tap) keeps the three channels' own signal currents from coupling",
        "into each other through a shared high-impedance reference, which would",
        "itself be a channel-matching error Task 14's spin test would catch as",
        "three disagreeing axes.",
    ]
    y = Y_NOTE0
    for block in (
        lines_quote, lines_supply, lines_decoupling, lines_temp, lines_range, lines_filter,
        lines_solder, lines_match, lines_vbias,
    ):
        for line in block:
            sch.text(line, X_NOTE, y)
            y += NOTE_DY
        y += NOTE_DY  # blank-line gap between blocks


def build() -> tuple[Sch, dict]:
    """Returns (sch, refs). `sch` is constructed with an explicit `instance_path_prefix`
    (read off the real, already-committed shook.kicad_sch, this file's own parent sheet --
    see kicad_sch.py's Sch class docstring and gen_shook_power.py's own module docstring)
    AND an explicit `ref_start` (read off the real, already-committed power.kicad_sch, this
    file's own SIBLING sheet -- see module docstring, "SIBLING-SHEET REFERENCE COLLISION").
    """
    shook_text = SHOOK_ROOT_SCH.read_text()
    shook_root_uuid = find_root_uuid(shook_text)
    instance_path = find_sheet_instance_path(shook_text, shook_root_uuid, FRONTEND_SHEETFILE)

    power_text = POWER_SCH.read_text()
    ref_start = find_max_refs(power_text)

    sch = Sch(project="shook", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    _place_sensor(sch, refs)
    _place_range_jumper(sch, refs)
    _place_temp_testpoint(sch, refs)

    opamp_ref = sch.next_ref("U")
    refs["u_opamp"] = opamp_ref
    _place_vbias(sch, refs, opamp_ref)
    _place_opamp_power(sch, refs, opamp_ref)
    _place_axis_filter(sch, refs, "X", 1, opamp_ref, "ACC_X", "HP_X", X_FILT_X, Y_FILT_X)
    _place_axis_filter(sch, refs, "Y", 2, opamp_ref, "ACC_Y", "HP_Y", X_FILT_Y, Y_FILT_Y)
    _place_axis_filter(sch, refs, "Z", 3, opamp_ref, "ACC_Z", "HP_Z", X_FILT_Z, Y_FILT_Z)
    _place_figure_58_capacitors(sch, refs)  # last: post-lock references (fab-prep Task 8c)
    # No sibling sheet may already hold a post-lock reference (the indicators sheet, last in the
    # chain, would mint C48 next if a part were added there).
    for sib in (POWER_SCH, OUT / "detector.kicad_sch", OUT / "indicators.kicad_sch"):
        if sib.exists():
            clash = [r for r in FIGURE_58_ADDED_REFS
                     if f'(property "Reference" "{r}"' in sib.read_text()]
            assert not clash, f"{sib.name} already uses {clash}"

    _place_annotations(sch)

    # No PWR_FLAGs on this sheet: +3V0REF already has a real power_out driver (REF3030's OUT
    # pin, power.kicad_sch) and AGND already carries a PWR_FLAG (also power.kicad_sch) --
    # both are global labels, so both are "driven" project-wide the instant ERC is run on
    # the root sheet (which recursively flattens every child), not just on the sheet that
    # happens to place the flag. Every net this sheet itself introduces (ACC_X/Y/Z, HP_X/Y/Z,
    # ACC_TEMP, ACC_RANGE, ACC_1V8D, ACC_1V8A, VBIAS_RAW, VBIAS, FA_*/FB_*) has a genuine
    # output/power_out-typed pin driving it somewhere on THIS sheet (an ADXL354 output pin or
    # an MCP6004 output pin) -- none of them are a bare, nothing-drives-it contract net the
    # way VBAT/VBUS were on the power sheet.
    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "frontend.kicad_sch"
    sch_path.write_text(sch.render(paper="A1"))
    write_project_stub(OUT.parent / "shook.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
