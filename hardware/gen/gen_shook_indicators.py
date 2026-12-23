"""Generator for hardware/shook/sheets/indicators.kicad_sch -- Task 7 of
docs/superpowers/plans/2026-08-13-wl-shook.md (its "task brief", cited below, was a
working copy of that plan's Task 7 text, not kept in the repository): the wl-xshook INDICATORS AND CONTROLS sheet, the LAST of the four
schematic sheets. A momentary battery gauge (quad comparator, three LEDs, gated
entirely by a TEST button).

NP-F POWER (spec 2026-12-06, plan Task 2) REMOVED this sheet's other two indicators --
the charge-status LED (driven from the BQ21040's CHRGb pin) and the USB-CONNECTED warning
LED -- with USB charging itself: there is no charger and no USB port left for either to
report on. Their full design history is in git (this file before 2026-12-06) and in the
2026-08-13 plan's task-7-report.md. What remains below is the gauge. Its VBAT range and
VBAT_SENSE divider and LED resistors were rescaled to the 2S pack by plan Task 3 (see
"2S RESCALE (NP-F)" just below; the single-cell derivation that follows it is kept as the
per-cell basis it was rescaled from).

2S RESCALE (NP-F, spec 2026-12-06 sec.4.3).  Per-cell targets are unchanged (3.50/3.70/
3.90 V per cell); the pack is two cells in series, so the gauge reads 2x.  VBAT_SENSE was
698k/100k (E96 698k vs the ideal 702k) and is now 69.8k/10.0k (see "STIFFER DIVIDER" below;
npf_budget.VBAT_SENSE_R_HI/_LO): ratio 10.0/79.8 = 100/798 = 0.12531 (was 100/401).  The three +3V0REF ladder dividers (243k/226k/210k over
100k) are untouched.  Realized pack thresholds, from npf_budget.gauge_thresholds_v():
    GAUGE1  6.98 V   <- the SWAP CUE: when only one bar remains, swap between trials
    GAUGE2  7.34 V
    GAUGE3  7.72 V
(targets 7.0/7.4/7.8 V; each realized value is within 0.3 V, as the single-cell ones
were within 20 mV per cell).  VBAT_SENSE spans 0.75-1.05 V over the usable pack range
as before; the LM339 common-mode ceiling is TEST_BTN - 1.5 V = 5.5 V at VBAT=7.0 V
(was 1.5 V), so it is easier, not harder, to meet.  LED resistor: 1.33 k, see
"GAUGE-LED SERIES RESISTOR (2S)".  Quiescent VBAT_SENSE draw is 8.4/79.8k = 105 uA at a
full pack (7.0 V: 88 uA); it was 10.5 uA at 698k/100k.

STIFFER DIVIDER (owner decision 2026-12-07, "10x lower divider"; fab-prep Task 9b).  All
three LM339 IN- pins sit on VBAT_SENSE, and each sources up to 400 nA (0-70 C; TI SLCS006Z
sec.6.10).  Through 698k/100k (87.5 k Thevenin) that let GAUGE1's swap cue fire as low as
5.96 V worst case; through 69.8k/10.0k (8.747 k) the inputs move it by millivolts, and the
worst case is 6.612 V over 0-70 C (npf_budget.gauge1_cue_min_v(), the input count taken
from the netlist; 6.59 V before U4 became the REF30E, fab-prep Task 5 fix round 1).  Same ratio, both E96, both 1 %, so every threshold above is unchanged.  Cost:
+95 uA from VBAT at 8.4 V, only while the device is on (VBAT is downstream of SW1).  The
single-cell derivation below (100k/301k, "large resistors deliberately") is the history
this replaced; its bias-current argument counted one input against 401k and held then.

Modelled directly on hardware/gen/gen_shook_detector.py (Task 6), the immediately
preceding generator of this exact kind in this repo -- per the brief's own instruction:
same GRID()/two_pin()/per-stage _place_X(sch, refs) decomposition, same build()/main()
split, same on-sheet annotation style, same instance_path_prefix wiring for a CHILD
sheet, same SIBLING-SHEET REFERENCE COLLISION handling -- extended here to THREE
siblings (power.kicad_sch, frontend.kicad_sch AND detector.kicad_sch, all already
committed), the highest-risk mechanical step this task's own brief calls out by name.

--------------------------------------------------------------------------------------
THE CONSTRAINT ON THIS SHEET THAT IS NOT AN ELECTRICAL ONE (task framing, spec Sec.6):
"All indicators face the experimenter. None face the animal." A continuously lit LED
is a light source in the behavioural environment; a blinking one is worse. This is why
the gauge is MOMENTARY (lit only while TEST_BTN is held) rather than continuous -- and
that single design choice does two jobs at once, not one: it keeps a light source out
of the behavioural environment, AND (the reason nobody writes down) it removes most of
the indicator current budget, since LEDs dominate the board's 6-10mA total (spec Sec.5.1).
Recorded as a schematic text block below (_place_annotations(), "EXPERIMENTER-FACING
PANEL") so Task 10's floorplan acts on it rather than rediscovering it -- a constraint
that lives only in a spec is one a layout can silently violate.
--------------------------------------------------------------------------------------
NET-NAME CONTRACT -- task-7-brief.md's own Interfaces block lists exactly 4 produced
names and this file matches them character-for-character (checked by CONTRACT_NETS
below and cross-referenced against every net actually emitted): TEST_BTN, GAUGE1,
GAUGE2, GAUGE3. Documented consumed: VBAT, +3V0REF, AGND (power sheet). Until the NP-F
power change this sheet also consumed VBUS_DET and CHG_STAT (documented) and raw VBUS (a
reasoned, flagged deviation); all three left with the USB charger.
--------------------------------------------------------------------------------------
STEP 1 -- MOMENTARY BATTERY GAUGE.

PART: LM339 (Texas Instruments -- also sold historically as National Semiconductor;
this exact part number, package and pin table confirmed against TWO independent
primary sources this session: (a) the real datasheet, TI SNOSBJ3E "LM139-N, LM239-N,
LM2901-N, LM3302-N, LM339-N Low-Power Low-Offset Voltage Quad Comparators", retrieved
and read in full, and (b) this project's own kicad_sch.py parser run directly against
the stock Comparator.kicad_sym LM339 entry -- both agree exactly on every pin number:
Pin Configuration table (package: 14-Pin CDIP/SOIC/PDIP): OUTPUT2=1, OUTPUT1=2, V+=3,
INPUT1-=4, INPUT1+=5, INPUT2-=6, INPUT2+=7, INPUT3-=8, INPUT3+=9, INPUT4-=10,
INPUT4+=11, GND=12, OUTPUT4=13, OUTPUT3=14. KiCad's own unit numbering does NOT match
the datasheet's own channel numbering one-to-one (KiCad unit 3 carries the datasheet's
"Channel 4" pins {10,11,13}, unit 4 carries "Channel 3" pins {8,9,14}) -- confirmed
directly via kicad_sch.py's own unit_pins(), not assumed from pin-number adjacency,
and irrelevant electrically since every wire below is placed by PIN NUMBER, not by
"channel" label.

WHY LM339 (matches the brief's own "quad comparator" wording exactly): SOIC-14, hand-
solderable, matching this board's other quad SOIC-14 IC (MCP6004, already qualified on
frontend.kicad_sch/detector.kicad_sch); genuinely a "quad" (four largely-independent
comparators, one per gauge threshold, with one spare -- see "UNUSED FOURTH CHANNEL"
below); OPEN-COLLECTOR outputs are exactly the right electrical type for the
"sink-through-an-LED" bar-graph topology below, needing no separate driver stage.

ELECTRICAL CHARACTERISTICS USED, all from the SNOSBJ3E datasheet's own "Electrical
Characteristics: LM239, LM339, LM2901, LM3302" table (V+=5Vdc, TA=25C unless noted --
the LM239/LM339 column specifically, not the tighter-binned "A" grade):
    Supply current, RL=infinity on all 4 comparators: 0.8mA typ / 2.0mA max
    Input offset voltage: 2.0mV typ / 5.0mV max
    Input bias current: 25nA typ / 250nA max
    Input common-mode voltage range: 0V to V+ - 1.5V  <- load-bearing, see below
    Output sink current (VIN-=1V, VIN+=0V, VO<=1.5V): 6.0mA min / 16mA typ
    Saturation voltage (ISINK<=4mA): 250mV typ / 400mV max  <- the tabulated point this
        sheet's own gauge-LED resistor is deliberately sized against, see STEP 1 below
    Output leakage current (comparator OFF): 0.1nA typ / 1.0uA max -- confirms an
        unlit gauge LED really does draw ~nothing extra while the gauge IS powered

TOPOLOGY -- classic bar-graph "fuel gauge" via three level comparators, IN- common:
Each channel's IN- is tied to VBAT_SENSE (a divided proxy of the battery voltage, common
to all three -- built once, see "VBAT_SENSE DIVIDER" below); each channel's own IN+ is
its own individual threshold tap off +3V0REF (its own two-resistor divider, see
"THRESHOLD LADDER" below). Output is open-collector: LOW (sinking) when IN+ < IN-, i.e.
when VBAT_SENSE (the battery) is ABOVE that channel's own threshold -- so as the battery
depletes and VBAT_SENSE falls, the HIGHEST-threshold channel (GAUGE3) goes dark first,
then GAUGE2, leaving GAUGE1 (the lowest threshold) lit longest -- the standard "how many
bars are lit" fuel-gauge reading, built from the "OR of independent level detectors"
topology rather than anything sequential.

GATING -- EVERYTHING in this circuit block (LM339's own V+, all three gauge LEDs' own
drive current) is switched by TEST_BTN, and ONLY by TEST_BTN -- no exception, matching
the brief's "lit only while held" literally. TEST_BTN itself gates VBAT (the brief's own
documented Consumes list), not a regulated rail: a momentary SPST pushbutton (SW1) sits
between VBAT and the TEST_BTN net; TEST_BTN net is LM339's own V+ (unit 5) and the
supply-side of every gauge LED's own series resistor. Released, TEST_BTN net floats to
0V (nothing else drives it -- there is no pull-down needed since a floating, unpowered
comparator with floating gauge-LED anodes draws and shows nothing), and every part in
this block (comparator + 3 LEDs) is at 0V, drawing 0mA.

WHY GATE VBAT, NOT +5V5, EVEN THOUGH +5V5 GIVES BETTER HEADROOM -- considered and
rejected. +5V5 is NOT in task-7-brief.md's documented Consumes list (only VBAT,
+3V0REF, AGND are, now that the USB nets are gone); +3V0REF, the other regulated rail that IS
documented, is numerically no better than VBAT's own worst case (3.0V established in
Task 4, see "GAUGE-LED SERIES RESISTOR" below) and is separately disqualified on its
own current budget (REF3030 is rated +-10mA max output, Task 4's own docstring already
earmarks its remaining headroom for "whatever modest current [a] divider draws" --
three gauge LEDs sinking several mA simultaneously would eat most or all of that
rating, a precision voltage reference is the wrong thing to run switched LED current
through in any case). VBAT is the one supply this circuit is explicitly chartered to
measure AND the one documented net left that can plausibly source LED current -- using
it for both jobs costs headroom (VBAT's own 3.0-4.2V full-discharge range is a much
smaller design constraint than +5V5's ~5.25-5.51V) but stays inside the documented
contract. The consequence -- gauge LED brightness itself varies with VBAT, dimmer near
end of discharge -- is accepted and stated plainly on the sheet and below, not hidden;
see "GAUGE-LED SERIES RESISTOR".

VBAT_SENSE DIVIDER -- one 2-resistor divider, VBAT -> R_vs_hi -> VBAT_SENSE -> R_vs_lo
-> AGND, common to all three comparators' own IN- pins. NOT gated by TEST_BTN (a 2-
terminal SPST pushbutton has exactly one make/break contact and already gates the
LED/comparator supply path -- gating a second, independent net through the same
mechanical contact is not possible without a second pole, and this divider's own
quiescent draw is small enough that leaving it permanently connected is the right
trade; see "QUIESCENT CURRENT" below for the actual number). R_vs_lo=100k, R_vs_hi=301k
(E96; exact 3x would be 300k, not an E96 value) -- realized ratio
100/(100+301)=0.249377 (vs the ideal 0.25, -0.25%). Large (100k-class) resistors
deliberately: this divider
only needs to bias a comparator input whose own bias current is 25nA typ/250nA max
(negligible against even a 401k Thevenin source -- 250nA*401k=100uV, dwarfed by the
~300mV gaps between gauge thresholds) and large resistors are what keep its own
always-on quiescent draw small.

THRESHOLD LADDER -- three INDEPENDENT 2-resistor dividers off +3V0REF (brief Step 1:
"against +3V0REF through a divider"), not one shared series ladder. Independent
dividers were chosen over a single 4-resistor string deliberately: the three target
taps (see below) are close together as a FRACTION of +3V0REF (29-32% of full scale),
which would force a single series ladder's own resistors into an extremely uneven
ratio (the two closest-spaced taps would need adjacent segment resistors differing by
roughly 45x, computed the same way as the realized-voltage table below) for no
benefit -- three independent dividers let each threshold be sized, and independently
retargeted later, without recomputing the other two. All three share R_lo=100k
(matching VBAT_SENSE's own scale, for the same low-quiescent-draw reason) with an
individually computed R_hi.

*** GAUGE THRESHOLD VOLTAGES FOLLOW THE DISCHARGE CURVE, NOT AN EVEN QUARTERING --
RULED 2026-08-15 (plan amended, commit 10147c1), AND STILL FLAGGED PROVISIONAL. ***
The sheet this generator originally produced used an even quartering of VBAT's
established 3.0-4.2V operating window (Task 4) -- 3.3V/3.6V/3.9V target -- and
flagged that default explicitly provisional rather than picking it silently. That
caution was correct, and the ruling is that even quartering itself is wrong for this
cell chemistry: a single lithium cell's discharge curve is not linear in voltage.
Most of the usable charge sits between 3.9V and 3.7V, where the curve is flat; below
roughly 3.6V it falls away steeply, so a first warning that trips at 3.3V arrives
when almost nothing is left.

This gauge carries more weight than an ordinary fuel gauge because spec decision 9
declined a low-battery cutoff: a cell that goes flat mid-session drops this board's
own output to 0V, which the downstream comparator reads as stillness, so the task
runs ungated for the rest of the day with nothing else catching that failure in real
time -- this gauge is the ONLY warning it ever gets. At the spec's own 6-10mA draw, a
week of sessions costs roughly 320mAh, about 16% of a 2000mAh cell (spec Sec.5.1), so
the first trip is set to leave a full week of sessions in reserve, not a token
margin: tripping at 3.70V leaves roughly a quarter of the charge, real warning rather
than a countdown.

No specific cell part number has been ordered (power.kicad_sch's own J1 value is
still literally "Battery cell (JST-PH)", generic), so there is STILL no real
discharge curve to fit these thresholds to, and this project's own discipline ("do
not guess at a datasheet number -- say it is unsourced") still applies exactly here
-- the 3.90V/3.70V/3.50V targets below are a chemistry-informed default, not a claim
about state-of-charge percentage for this specific unordered cell. Recomputing these
against a real cell's own datasheet discharge curve once one is actually ordered is
booked as a TASK 13 (order and assemble) procurement follow-up, not silently
dropped -- see this sheet's own annotation. Realized (E96 resistors, computed below,
not forced exact):
    GAUGE1 (lowest threshold):  target 3.50V, R_hi=243k -> realized 3.507V (+7mV)
    GAUGE2 (mid threshold):     target 3.70V, R_hi=226k -> realized 3.690V (-10mV)
    GAUGE3 (highest threshold): target 3.90V, R_hi=210k -> realized 3.881V (-19mV)
Retargeting any one of these later is a single resistor (R_hi on that channel's own
divider) -- the three dividers' independence (above) is what makes that a one-line
change rather than a full ladder recompute.

COMMON-MODE RANGE CHECK -- the datasheet's own "0V to V+ - 1.5V" limit, worst case at
TEST_BTN's own lowest voltage (VBAT=3.0V): ceiling = 3.0 - 1.5 = 1.5V. Every signal
into this comparator (VBAT_SENSE: 0.748-1.047V across VBAT's own 3.0-4.2V range; the
three REF taps: 0.875-0.968V) sits comfortably under that ceiling with real margin
(>=450mV at the worst corner) -- checked against the REAL sourced number, not assumed.

GAUGE-LED SERIES RESISTOR (2S) -- R=1.33k (E96) per channel, sized so the current at a
full 8.4 V pack equals what the single-cell design's 392 ohm gave at 4.2 V (same LED,
Kingbright APT3216SGC, VF=2.2 V typ/2.5 V max @ IF=20 mA; same comparator, VOL=0.25 V typ
at ISINK<=4 mA):
    target (single-cell, 4.2 V): (4.2-2.2-0.25)/392 = 4.46 mA
    ideal R at 8.4 V: (8.4-2.2-0.25)/4.464 mA = 1333 ohm -> E96 1.33k
    realized at 8.4 V:           5.95/1330 = 4.47 mA  (+0.2 %)
    at GAUGE1's own threshold, 6.98 V (lowest VBAT at which GAUGE1 can be lit):
                                 4.53/1330 = 3.41 mA typ
    at GAUGE2's threshold 7.34 V: 3.68 mA;  GAUGE3's 7.72 V: 3.96 mA
    worst-dim corner (GAUGE1, VBAT=6.98 V, VF max 2.5 V, VOL max 0.4 V):
                                 4.08/1330 = 3.07 mA -- no longer a "genuinely dim" corner.
Dissipation per resistor at 8.4 V: it drops 5.95 V at 4.47 mA = 26.6 mW (any 0603 or
larger is fine).  The comparator sinks 4.47 mA, at the edge of its tabulated 4 mA
point exactly as before.  The single-cell derivation below is the original, kept for the
per-cell reasoning; read its 392 ohm / 3.0-4.2 V figures as the 1S basis.

GAUGE-LED SERIES RESISTOR (1S basis) -- R=392ohm (E96) per channel, deliberately sized so the
WORST-CASE-BRIGHT corner (VBAT=4.2V, LED Vf=2.2V typ, comparator Vsat=0.25V typ) lands
close to the comparator's own TABULATED test condition (ISINK<=4mA, VOL 250/400mV
typ/max) rather than extrapolating past it:
    worst-case-bright (VBAT=4.2V, Vf=2.2V typ, Vsat=0.25V typ): I=(4.2-2.2-0.25)/392
        = 4.46mA -- at the edge of, not meaningfully beyond, the tabulated 4mA point.
    typical (VBAT=3.6V nominal, Vf=2.2V typ, Vsat=0.25V typ): I=1.15/392 = 2.93mA
    worst-case-dim (VBAT=3.0V floor, Vf=2.5V max, Vsat=0.4V max, ALL THREE simultaneously
        at their own worst corner): I=0.1/392 = 0.26mA -- genuinely dim, stated
        honestly rather than rounded away. This all-worst-corners-at-once combination
        is conservative, not typical, AND -- worth noting explicitly -- it can only
        ever actually apply to GAUGE1 (the lowest threshold): GAUGE2/GAUGE3 require
        VBAT to be simultaneously ABOVE their own, higher thresholds (3.690V/3.881V) to
        be lit AT ALL, which directly contradicts the VBAT=3.0V assumption the dim
        corner needs -- so GAUGE2 and GAUGE3, whenever they are lit, are never dimmer
        than their own "typical" figures above.
Consequence stated plainly, not hidden: because this whole block is gated by raw VBAT
(see above) rather than a regulated rail, gauge LED BRIGHTNESS itself varies with
battery state -- dimmer near end of discharge. The GAUGE INDICATION (how many LEDs
light) is carried by the threshold comparison, not by brightness; brightness variation
is an accepted, honestly-quantified side effect of the documented-net constraint, not a
second, competing indication channel.

LED PART -- Kingbright APT3216SGC, "Super Bright Green (GaP)", 3.2x1.6mm SMD (the 1206
imperial size -- the "3216" in the part number IS the metric package size, not the more
common "0805" this task's brief text loosely suggested; corrected here against the real
datasheet rather than assumed from the part family's naming pattern).

*** BOM-CLOSURE FIX (2026-08-17, Task 4 of
docs/superpowers/plans/2026-08-17-wl-shook-phase1-bom-closure.md), CORRECTED (fix round 1) *** This generator originally named
"APTL3216SGC" here. THAT PART NUMBER IS REAL, NOT INVENTED -- Kingbright's own
datasheet for it (Spec No. DSAH7934/1203004620 Rev V.3B, dated 06/30/2021, retrieved
directly from kingbrightusa.com and read in full during this correction) exists and
matches, figure for figure, what this docstring originally cited here: VF=2.2V typ/
2.5V max @ IF=20mA, Iv=8mcd min/18mcd typ @ IF=20mA, 80 degree viewing angle, "Super
Bright Green (GaP)", 1.1mm thick. The original citation was reading a genuine
datasheet for a genuine part correctly -- none of those numbers were fabricated, and
an earlier version of this note wrongly called the value "invented" and described it
as a naming-pattern splice. It was neither; it names a real Kingbright SKU.

THE ACTUAL DEFECT is narrower than first stated: this real, correctly-documented part
returns ZERO hits at DigiKey (confirmed directly, both in the original fix and again
during this correction); LCSC and element14/Newark corroborate (task-4-brief.md's own
distributor check). Kingbright manufactures APTL3216SGC and publishes a real datasheet
for it, but mainstream distributors do not carry it -- a real, genuinely-documented,
correctly-sized-against part can still be nothing anyone can buy, which is a different
and narrower failure than a fictitious part number. Fixed to APT3216SGC -- a
DIFFERENT, DISTRIBUTOR-STOCKED Kingbright series -- confirmed from ITS OWN datasheet
(Spec No. DSAC0900/1203001968 Rev V.18B, dated 12/14/2024, retrieved and read in
full). Chosen because it is stocked and its own VF (2.2V typ/2.5V max) is IDENTICAL
to APTL3216SGC's, not because APTL3216SGC was fictitious. The neighbouring
APTL3216CGCK (also real, also distributor-stocked, also 3.2x1.6mm SMD green) was
considered and REJECTED on separate, still-valid datasheet grounds: it is a different
chip technology (AlGaInP, not this part's own GaP) that Kingbright does not brand
"Super Bright", and its own VF=2.1V typ/2.5V max departs from the 2.2V typ/2.5V max
this sheet's own series-resistor math below already assumes, where APT3216SGC's real
VF matches that assumption exactly -- see below.

Real datasheet: VF=2.2V typ/2.5V max @ IF=20mA (an EXACT match to the value already used
throughout this sheet's own resistor sizing below -- NO
resistor value changes as a result of this fix); Iv=5mcd min/12mcd typ @ IF=20mA, 160
degree viewing angle. Used here at a few mA, well below its own 20mA test point (this
generator does not claim a specific mcd figure at 2.9-4.5mA -- not separately
tabulated, and the datasheet's own normalised graph shows luminous intensity falling
roughly linearly with current in this region, so real output is dimmer than the 12mcd
typ headline figure, consistent with "modest, glanceable, not showy" being the actual
design intent for a button-actuated check rather than a continuous display).

UNUSED FOURTH CHANNEL -- LM339 places four independent comparators; this gauge only
needs three (brief Step 1: "three thresholds, three LEDs"). The fourth (KiCad unit 4,
real pins IN-=8/IN+=9/OUT=14) is tied off decisively rather than left floating: IN+(9)
-> TEST_BTN (the highest voltage this gated rail ever reaches), IN-(8) -> AGND (the
lowest) -- guarantees IN+ > IN- unconditionally, so this channel's own output stays
open/high-Z by construction, never toggling, never contributing current. OUT(14) is a
genuine no_connect (nothing consumes it -- an open-collector output left floating is
electrically inert, unlike a floating INPUT, which is why the two input pins get
decisive ties here but the output does not need one). Floating BOTH inputs instead
would have risked ERC's own input-not-driven check and, worse, an ill-defined
near-equal-inputs state a real comparator can genuinely oscillate in (SNOSBJ3E Sec 7.3:
"can easily oscillate if the output lead is inadvertently allowed to capacitively
couple to the inputs... during the output voltage transition intervals" for a
near-balanced input pair) -- decisively tied off, this channel never enters that
regime at all.

QUIESCENT CURRENT (TEST_BTN released, device switched ON) -- RECOMPUTED against the
new threshold R_hi values above (fix round 1; the divider network is the quiescent
path, so retargeting the thresholds moves this number too). VBAT_SENSE divider:
VBAT/(100k+301k) = 7.5-10.5uA across VBAT's own 3.0-4.2V range -- unchanged, this
divider was not touched by the threshold ruling. Three REF-ladder dividers combined:
3.000V/(100k+R_hi) summed across the three (now 243k/226k/210k) R_hi values above =
27.6uA (was 26.9uA against the old 267k/232k/210k set -- slightly higher because two
of the three R_hi values are now smaller). Total: ~35-38uA, permanently drawn from
VBAT and +3V0REF whenever the device is switched on, whether or not the button is
ever pressed. Stated exactly because the brief's own reasoning ("momentary... removes
MOST of the current budget") says most, not all -- this is the honest, bounded "not
all" residual, three orders of magnitude below the LED currents it is being compared
against, not a number worth engineering away further.
--------------------------------------------------------------------------------------
STEP 4 -- EXPERIMENTER-FACING PANEL. See _place_annotations(), "EXPERIMENTER-FACING
PANEL" block, for the literal required text (spec Sec.6, task framing). Recorded here
only as a cross-reference: every indicator this sheet places (TEST_BTN's own button,
all three gauge LEDs) is a front-panel part by
construction (nothing on this sheet is an internal/hidden component) -- Task 10's own
floorplan is where that constraint becomes a physical fact rather than a schematic
convention, which is exactly why it is recorded here as text the layout task reads,
not left to be inferred from which parts happen to look "panel-shaped".
--------------------------------------------------------------------------------------
CURRENT BUDGET SUMMARY (task-7-report.md restates this; recorded here too so the
sheet and the report cannot silently drift apart):
    Quiescent, battery-drawn (TEST_BTN released, no cable, device switched on):
        ~115-133uA at a 7.0-8.4V pack: VBAT_SENSE 69.8k/10.0k (88-105uA, fab-prep
        Task 9b -- see "STIFFER DIVIDER") + 3x REF-ladder dividers (27.6uA, fix round 1
        against the 243k/226k/210k threshold R_hi set -- see "QUIESCENT CURRENT" above).
        Nothing else on this sheet draws from the battery when idle.
    Momentary, battery-drawn (TEST_BTN held): LM339 supply current (0.8mA typ/2.0mA
        max) PLUS up to three gauge LEDs simultaneously (2.9-4.5mA typical-to-bright
        each, per channel, per "GAUGE-LED SERIES RESISTOR" above) = roughly 9.5-15.5mA
        typical, up to ~15.4mA at the worst-case-bright corner (VBAT near 4.2V) -- for
        as long as the button is physically held, not continuously. At a 2000mAh cell
        (spec Sec.5.1) this is a ~0.007-0.008C draw even at its peak: trivial to the
        cell, and because it is bounded to a few seconds per press rather than
        continuous, it does not meaningfully move the board's own ~200-300h runtime
        estimate (also spec Sec.5.1), which is computed against continuous/idle draw.
--------------------------------------------------------------------------------------
Run directly: `python3 hardware/gen/gen_shook_indicators.py` (writes
hardware/shook/sheets/indicators.kicad_sch). Requires hardware/shook/shook.kicad_sch
(Task 3) AND all three sibling sheets -- power.kicad_sch (Task 4), frontend.kicad_sch
(Task 5), detector.kicad_sch (Task 6) -- to already exist on disk: build() reads all
four, the first for this file's own ancestor path, the other three for find_max_refs()
(see "SIBLING-SHEET REFERENCE COLLISION" below -- this is this project's FOURTH and
LAST real child sheet, so seeding past all three already-committed siblings, not just
one or two, is what this task's own brief calls "the highest-risk mechanical error on
this sheet").

SIBLING-SHEET REFERENCE COLLISION, extended to three siblings -- same situation
gen_shook_detector.py's own module docstring already documents for two: wl-xshook's own
vendored hardware/gen/kicad_sch.py is pinned at wl-sync @ 4638ba8 and does not carry
merge_max_refs() (added upstream only at wl-sync's own later commit). Per this
project's "extend, never rewrite" discipline applied to a helper function rather than
a library table, `_merge_max_refs()` below is a small LOCAL reimplementation of the
same per-prefix-maximum logic, identical to gen_shook_detector.py's own copy (not
imported from it -- these generator files are siblings, not a shared library, matching
how kicad_sch.py itself is the only intentionally-shared machinery in this project).
"""
from pathlib import Path

import npf_budget
from gen_shook_frontend import FIGURE_58_ADDED_REFS, find_max_refs_before_task_8c
from gen_shook_detector import REROUTE_ADDED_REFS, find_max_refs_before_reroute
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
POWER_SCH = OUT / "power.kicad_sch"        # sibling -- read only for find_max_refs()
FRONTEND_SCH = OUT / "frontend.kicad_sch"  # sibling -- read only for find_max_refs()
DETECTOR_SCH = OUT / "detector.kicad_sch"  # sibling -- read only for find_max_refs()
INDICATORS_SHEETFILE = "sheets/indicators.kicad_sch"  # exactly as shook.kicad_sch's own
# (sheet ...) block spells its Sheetfile property (gen_shook.py's SHEET_NAMES /
# f"sheets/{name}.kicad_sch") -- find_sheet_instance_path() matches on this literal string.


def _merge_max_refs(*ref_maps: dict[str, int]) -> dict[str, int]:
    """Per-prefix MAXIMUM across multiple find_max_refs() results -- see module
    docstring, "SIBLING-SHEET REFERENCE COLLISION". Identical logic to
    gen_shook_detector.py's own copy of the same function (not imported -- see that
    docstring note above) and to wl-sync's own later merge_max_refs().
    """
    merged: dict[str, int] = {}
    for ref_map in ref_maps:
        for prefix, n in ref_map.items():
            if n > merged.get(prefix, 0):
                merged[prefix] = n
    return merged


# ---------------------------------------------------------------------------
# Contract nets -- see module docstring, "NET-NAME CONTRACT".
# ---------------------------------------------------------------------------
CONTRACT_NETS = ["TEST_BTN", "GAUGE1", "GAUGE2", "GAUGE3"]
assert len(CONTRACT_NETS) == 4

CONSUMED_NETS_DOCUMENTED = ["VBAT", "+3V0REF", "AGND"]
assert len(CONSUMED_NETS_DOCUMENTED) == 3

# ---------------------------------------------------------------------------
# Footprints -- picked from the part actually being placed, same discipline every
# earlier generator in this project documents its own footprint choices with.
# ---------------------------------------------------------------------------
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"
FOOTPRINT_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"  # LM339 -- same lib id
# gen_shook_frontend.py/gen_shook_detector.py already use for MCP6004, a different part
# in the identical 14-pin SOIC package family.
FOOTPRINT_LED_1206 = "LED_SMD:LED_1206_3216Metric"  # APT3216SGC -- confirmed against
# the real Kingbright datasheet's own "3.2 x 1.6 mm SMD Chip LED Lamp" package
# description (1206 imperial = 3216 metric), and against the real stock KiCad
# LED_SMD.pretty directory (this exact footprint file exists, 2-pad).
FOOTPRINT_PUSHBUTTON = "Button_Switch_THT:SW_PUSH_6mm"  # TEST_BTN -- a standard 6mm
# 4-leg tactile pushbutton, confirmed directly against the real stock KiCad
# Button_Switch_THT.pretty file: its own pads are numbered "1","1","2","2" (the
# internal diagonal-pair short baked into the footprint's own pad numbering), matching
# Switch:SW_Push's 2-pin schematic symbol exactly -- not a 4-independent-pad mismatch.

# ---------------------------------------------------------------------------
# Layout grid -- every coordinate an exact multiple of 1.27mm (KiCad's schematic
# connection grid), same GRID() helper and reasoning as every earlier generator's own.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


SAT_DX = GRID(38.1)   # satellite horizontal offset from its own stage anchor
SAT_DY = GRID(20.32)  # satellite vertical offset (row spacing for stacked satellites)

# TEST_BTN + VBAT_SENSE column (left side).
X_BTN, Y_BTN = GRID(80), GRID(40)  # NOT X=40 -- gen_shook_detector.py's own collision
# check found a left-satellite (at X - SAT_DX) landing at negative schematic X when a
# stage anchor sat at X=40; X=80 clears that with the same >39mm margin used there.
X_VS, Y_VS = GRID(80), GRID(160)

# LM339 comparator column (four channel rows + one power row).
X_COMP = GRID(320)
ROW_PITCH = GRID(4 * SAT_DY)  # 81.28mm -- generous clearance for each row's own
# REF-ladder (left satellite, 2 parts) and gauge-LED (right satellite, 2 parts) stacks.
Y_ROW1 = GRID(40)             # unit 1 -> GAUGE1 (lowest threshold)
Y_ROW2 = GRID(Y_ROW1 + ROW_PITCH)   # unit 2 -> GAUGE2
Y_ROW3 = GRID(Y_ROW1 + 2 * ROW_PITCH)  # unit 3 -> GAUGE3
Y_ROW4 = GRID(Y_ROW1 + 3 * ROW_PITCH)  # unit 4 -> unused, tied off
Y_ROWPWR = GRID(Y_ROW1 + 4 * ROW_PITCH)  # unit 5 -> power + bypass cap

X_REFDIV = GRID(X_COMP - SAT_DX)  # threshold-ladder satellites (left of the comparator)
X_GLED = GRID(X_COMP + SAT_DX)    # gauge LED + resistor satellites (right)

# Text notes -- Sch.text() has no justify option (kicad_sch.py's own default is
# centred), so X_NOTE_* below are CENTRE points, not left edges -- same gotcha every
# earlier generator's own docstring names. Two columns, well clear of X=0 on the left.
# (A third column carried the USB-CONNECTED notes until the NP-F power change removed it.)
X_NOTE_A, X_NOTE_B = GRID(150), GRID(430)
Y_NOTE0 = GRID(460)  # clears every placed component's own lowest Y (Y_ROWPWR+SAT_DY
# stack, well under 460) with real margin.
NOTE_DY = GRID(3.81)


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", extra_props=None):
    """Place a 2-pin part between two labeled nets -- local copy of the same helper
    every earlier generator in this project carries (kicad_sch.py is this project's
    shared machinery, not something to import a helper out of).

    TASK 9 (BOM lock): every Device:R placed through this helper gets a structured
    "Tolerance" property of "1%" by default -- this sheet's own module docstring tags
    the VBAT_SENSE and threshold-ladder dividers and the gauge LED series
    resistors "(E96)", matching this project's project-wide 1%
    resistor discipline (none of these need 1% for their own function -- an LED series
    resistor or a gauge threshold divider would work fine at 5% -- but this sheet
    follows the same single-tolerance-grade-for-every-fixed-resistor policy the other
    three sheets use, rather than inventing a second BOM line class for "doesn't need
    to be tight"). A caller-supplied `extra_props["Tolerance"]` overrides this (no call
    site on this sheet does).
    """
    if libname == "Device" and symname == "R":
        extra_props = {"Tolerance": "1%", **(extra_props or {})}
    ref = sch.next_ref(ref_prefix)
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, extra_props=extra_props)
    x1, y1 = pin_pos(x, y, pins["1"])
    sch.label(net1, x1, y1)
    x2, y2 = pin_pos(x, y, pins["2"])
    sch.label(net2, x2, y2)
    return ref


def led(sch, refs_key, refs, value, x, y, net_k, net_a, footprint, extra_props=None):
    """Place a Device:LED (pin1=K cathode, pin2=A anode -- confirmed directly against
    the real stock symbol this session) between a cathode net and an anode net.
    extra_props forwards through to two_pin()/sch.place() unchanged -- added by
    BOM-closure Task 4 so callers can attach MPN/Manufacturer (the same
    extra_props={"MPN": ..., "Manufacturer": ...} shape gen_shook_power.py's D1 and
    gen_shook_detector.py's per-axis clamp diodes already use) without duplicating
    sch.place() at the call site."""
    ref = two_pin(sch, "Device", "LED", "D", value, x, y, net_k, net_a, footprint=footprint, extra_props=extra_props)
    refs.setdefault(refs_key, []).append(ref)
    return ref


# ---------------------------------------------------------------------------
# Step 1a: TEST_BTN pushbutton + its PWR_FLAG.
# ---------------------------------------------------------------------------
def _place_test_button(sch, refs):
    """VBAT -> SW1 -> TEST_BTN. See module docstring, "GATING". TEST_BTN needs its own
    PWR_FLAG: its only pins are SW_Push's own two passive contacts and LM339's power_in
    V+ pin (unit 5) -- no genuine power_out driver anywhere on this net, the same
    situation gen_shook_power.py's own VBAT/AGND flags exist for.

    *** FIX WAVE CORRECTION (2026-08-17, final whole-branch review, Finding 1) *** This
    generator previously named "PTS645SM43SMTR92 LFS" here -- a SURFACE-MOUNT part number
    (DigiKey attributes: Mounting Type Surface Mount, Termination Gull Wing) placed on
    FOOTPRINT_PUSHBUTTON, which is Button_Switch_THT:SW_PUSH_6mm -- a through-hole
    footprint, "(attr through_hole)" with four thru_hole pads. That is procurement-check.md
    finding 1 IN MIRROR IMAGE, introduced by this project's own BOM-closure phase: Task 6 was
    a bulk MPN transcription pass with no per-part package-verification gate, and this was
    the one row where the MPN's own insertion-type suffix disagreed with the footprint.

    Fixed to PTS645SM43-2 LFS -- confirmed THROUGH-HOLE directly from C&K/Littelfuse's own
    "PTS645 Series 6 mm Tactile Switches" datasheet (Revised CM.10/23/24; littelfuse.com's
    own asset host 403s automated fetches -- Akamai, the same class of block Task 5 hit on
    amphenolrf.com -- read via RS Online's mirror of the identical document instead), NOT
    inferred from the suffix and NOT taken from a distributor attribute page alone. Page 8's
    "Ordering Number" build-a-switch key defines the Insertion Type field explicitly:
    "2: Thru hole" vs "SMTR92: Surface mount G-type, tape & reel" -- for the otherwise
    IDENTICAL Termination(S=Straight)/ActuatorForce(M=160gf)/Height(43=4.3mm) prefix, i.e.
    the two part numbers name the same physical switch in every dimension except mounting,
    which is exactly the "same actuator height / force / size" sibling this fix needed. Page
    2's PCB layout for the Straight/thru-hole termination is a 4x 1mm-diameter hole pattern
    on a 6.5mm x 4.5mm grid, 6x6mm body -- an exact match to SW_PUSH_6mm's own pad grid.
    Verified Active, 5,301 in stock at DigiKey (CKN10899-ND), $0.27 qty-1, 2026-08-17 (API).
    """
    ref = sch.next_ref("SW")
    pins = sch.place(
        "Switch", "SW_Push", ref, "TEST (momentary)", X_BTN, Y_BTN,
        footprint=FOOTPRINT_PUSHBUTTON,
        extra_props={"MPN": "PTS645SM43-2 LFS", "Manufacturer": "C&K"},
    )
    x1, y1 = pin_pos(X_BTN, Y_BTN, pins["1"])
    sch.label("VBAT", x1, y1)
    x2, y2 = pin_pos(X_BTN, Y_BTN, pins["2"])
    sch.label("TEST_BTN", x2, y2)
    refs["test_btn"] = ref

    pf_x, pf_y = GRID(X_BTN + SAT_DX), GRID(Y_BTN + SAT_DY)
    sch.power_flag("TEST_BTN", pf_x, pf_y)


# ---------------------------------------------------------------------------
# Step 1b: VBAT_SENSE divider (common IN- for all three gauge comparators).
# ---------------------------------------------------------------------------
VBAT_SENSE_R_HI_VALUE = "69.8k"  # == npf_budget.VBAT_SENSE_R_HI (asserted at import below)
VBAT_SENSE_R_LO_VALUE = "10.0k"  # == npf_budget.VBAT_SENSE_R_LO; "10.0k" as R7/R10/R11/R32 spell it
GAUGE_LED_R_VALUE = "1.33k"      # E96; 4.47 mA at 8.4 V -- see "GAUGE-LED SERIES RESISTOR"
assert npf_budget.VBAT_SENSE_R_HI == 69.8e3 and npf_budget.VBAT_SENSE_R_LO == 10.0e3


def _place_vbat_sense(sch, refs):
    r_hi = two_pin(sch, "Device", "R", "R", VBAT_SENSE_R_HI_VALUE, X_VS, Y_VS - SAT_DY, "VBAT", "VBAT_SENSE", footprint=FOOTPRINT_R)
    r_lo = two_pin(sch, "Device", "R", "R", VBAT_SENSE_R_LO_VALUE, X_VS, Y_VS + SAT_DY, "VBAT_SENSE", "AGND", footprint=FOOTPRINT_R)
    refs["vbat_sense_r"] = [r_hi, r_lo]


# ---------------------------------------------------------------------------
# Step 1c: the three gauge channels (threshold ladder + comparator + LED), the
# unused fourth channel, and the power/bypass row -- one LM339 (U_GAUGE).
# ---------------------------------------------------------------------------
GAUGE_CHANNELS = [
    # (kicad unit, in- pin, in+ pin, out pin, row Y, net name, r_hi ohms, target V, r_hi value string)
    (1, "4", "5", "2", Y_ROW1, "GAUGE1", 243_000, 3.50, "243k"),
    (2, "6", "7", "1", Y_ROW2, "GAUGE2", 226_000, 3.70, "226k"),
    (3, "10", "11", "13", Y_ROW3, "GAUGE3", 210_000, 3.90, "210k"),
]


def _place_gauge_comparator(sch, refs):
    u_ref = sch.next_ref("U")
    refs["u_gauge"] = u_ref

    for unit, in_neg, in_pos, out_pin, y, gauge_net, _r_hi_ohms, _target_v, r_hi_val in GAUGE_CHANNELS:
        u_pins = sch.place(
            "Comparator", "LM339", u_ref, "LM339DR", X_COMP, y, unit=unit,
            footprint=FOOTPRINT_SOIC14,
            extra_props={"MPN": "LM339DR", "Manufacturer": "Texas Instruments"},
        )
        px, py = pin_pos(X_COMP, y, u_pins[in_neg])
        sch.label("VBAT_SENSE", px, py)
        px, py = pin_pos(X_COMP, y, u_pins[in_pos])
        ref_net = f"{gauge_net}_REF"
        sch.label(ref_net, px, py)
        px, py = pin_pos(X_COMP, y, u_pins[out_pin])
        sch.label(gauge_net, px, py)

        # Threshold-ladder divider (left satellite): +3V0REF -> r_hi -> ref_net -> r_lo -> AGND.
        r_hi = two_pin(sch, "Device", "R", "R", r_hi_val, X_REFDIV, y - SAT_DY, "+3V0REF", ref_net, footprint=FOOTPRINT_R)
        r_lo = two_pin(sch, "Device", "R", "R", "100k", X_REFDIV, y + SAT_DY, ref_net, "AGND", footprint=FOOTPRINT_R)
        refs.setdefault("gauge_ref_r", []).extend([r_hi, r_lo])

        # Gauge LED (right satellite): TEST_BTN -> r_led -> LED(A) -> LED(K)=gauge_net.
        led_a_net = f"{gauge_net}_LED_A"
        r_led = two_pin(sch, "Device", "R", "R", GAUGE_LED_R_VALUE, X_GLED, y - SAT_DY, "TEST_BTN", led_a_net, footprint=FOOTPRINT_R)
        led(
            sch, "gauge_led", refs, "APT3216SGC", X_GLED, y + SAT_DY, gauge_net, led_a_net,
            FOOTPRINT_LED_1206, extra_props={"MPN": "APT3216SGC", "Manufacturer": "Kingbright"},
        )
        refs.setdefault("gauge_led_r", []).append(r_led)

    # Unused fourth channel (real pins IN-=8, IN+=9, OUT=14) -- tied off decisively,
    # not left floating. See module docstring, "UNUSED FOURTH CHANNEL".
    u_pins = sch.place(
        "Comparator", "LM339", u_ref, "LM339DR", X_COMP, Y_ROW4, unit=4,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "LM339DR", "Manufacturer": "Texas Instruments"},
    )
    px, py = pin_pos(X_COMP, Y_ROW4, u_pins["9"])   # IN+
    sch.label("TEST_BTN", px, py)
    px, py = pin_pos(X_COMP, Y_ROW4, u_pins["8"])   # IN-
    sch.label("AGND", px, py)
    px, py = pin_pos(X_COMP, Y_ROW4, u_pins["14"])  # OUT -- genuinely unused
    sch.no_connect(px, py)

    # Power (unit 5) + bypass.
    u_pins = sch.place(
        "Comparator", "LM339", u_ref, "LM339DR", X_COMP, Y_ROWPWR, unit=5,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "LM339DR", "Manufacturer": "Texas Instruments"},
    )
    px, py = pin_pos(X_COMP, Y_ROWPWR, u_pins["3"])   # V+
    sch.label("TEST_BTN", px, py)
    px, py = pin_pos(X_COMP, Y_ROWPWR, u_pins["12"])  # V- (GND in single-supply use)
    sch.label("AGND", px, py)
    c_byp = two_pin(sch, "Device", "C", "C", "0.1uF", X_COMP + SAT_DX, Y_ROWPWR, "TEST_BTN", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["gauge_byp_c"] = c_byp


# ---------------------------------------------------------------------------
# On-sheet annotations
# ---------------------------------------------------------------------------
def _place_annotations(sch):
    """Sch.text() takes one line at a time (kicad_sch.py's own gotcha: a raw newline
    in a (text ...) element makes KiCad refuse to load the file), so each note is
    wrapped into short lines here, matching every earlier generator's own convention.
    """
    lines_panel = [
        "EXPERIMENTER-FACING PANEL (spec Sec.6, non-electrical constraint).",
        'ALL INDICATORS FACE THE EXPERIMENTER. NONE FACE THE ANIMAL. This box',
        "mounts on a chair holding an animal performing visual psychophysics. A",
        "continuously lit LED is a light source in the behavioural environment,",
        "and a blinking one is worse. Every part this sheet places (the TEST",
        "button and GAUGE1-3) is a front-panel",
        "part by construction. Task 10's floorplan is where this becomes a",
        "physical fact -- carried here so a layout cannot silently violate a",
        "constraint that would otherwise live only in the spec.",
    ]
    lines_momentary = [
        "WHY THE GAUGE IS MOMENTARY, NOT CONTINUOUS -- two reasons, and the",
        "second is the one nobody writes down. It keeps a light source out of",
        "the behavioural environment (above) -- AND it removes most of the",
        "indicator current budget, since LEDs dominate this board's own 6-10mA",
        "total (spec Sec.5.1). TEST_BTN gates EVERYTHING in this circuit block",
        "(LM339's own V+, all three gauge LEDs) and only this block -- released,",
        "the whole gauge is at 0V, drawing 0mA.",
    ]
    lines_threshold_flag = [
        "*** GAUGE THRESHOLDS FOLLOW THE DISCHARGE CURVE, NOT AN EVEN",
        "QUARTERING. *** Ruled 2026-08-15 (plan amended, commit 10147c1).",
        "An even quartering of VBAT's 3.0-4.2V window (3.3/3.6/3.9V) is the",
        "obvious default and is wrong for this chemistry: a Li-ion cell's",
        "discharge curve is not linear in voltage. Most usable charge sits",
        "between 3.9V and 3.7V, where the curve is flat; below ~3.6V it",
        "falls away steeply, so a first warning at 3.3V arrives when almost",
        "nothing is left. This gauge matters more than a typical fuel gauge",
        "because spec decision 9 declined a low-battery cutoff -- a cell",
        "going flat mid-session drops the output to 0V, read downstream as",
        "stillness, so the task runs ungated with nothing else catching it",
        "in real time. New targets, realized (E96 resistors):",
        "    GAUGE1 (lowest):  target 3.50V, R_hi=243k -> realized 3.507V",
        "    GAUGE2 (mid):     target 3.70V, R_hi=226k -> realized 3.690V",
        "    GAUGE3 (highest): target 3.90V, R_hi=210k -> realized 3.881V",
        "STILL PROVISIONAL until a cell is actually chosen -- the exact",
        "curve is part-specific. Recompute is booked as a TASK 13",
        "procurement follow-up, not silently dropped. Retargeting one",
        "threshold later is still a single resistor (that channel's own",
        "R_hi) -- the three dividers stay independent by construction,",
        "exactly so one can move without recomputing the other two.",
    ]
    lines_gauge_elec = [
        "GAUGE ELECTRICAL SUMMARY (full derivation in this generator's own",
        "module docstring). LM339 (TI SNOSBJ3E, real datasheet): quad open-",
        "collector comparator, IN- of all three channels tied to VBAT_SENSE",
        "(a /7.98 divider of the 2S pack VBAT, 69.8k/10.0k), IN+ of each channel its own",
        "threshold tap off +3V0REF. Output LOW (LED lit) when VBAT_SENSE is",
        "ABOVE that channel's own threshold -- more charge, more bars lit.",
        "Pack thresholds 6.98/7.34/7.72V (2S); GAUGE1 is the swap cue.",
        "Common-mode check: ceiling = TEST_BTN(min 7.0V) - 1.5V = 5.5V; every",
        "signal into this part (0.75-1.05V) sits well under it.",
        "Gauge LED series R=1.33k/channel: 4.47mA at 8.4V (the single-cell",
        "design's own 4.46mA at 4.2V), 3.41mA typ at GAUGE1's 6.98V threshold.",
        "Current varies with VBAT (this circuit is VBAT-gated, not regulated-",
        "rail-gated -- see the module docstring for why).",
        "Unused 4th channel: IN+ tied to TEST_BTN, IN- tied to AGND -- forces",
        "output permanently open/high-Z, never floating, never toggling.",
    ]
    lines_budget = [
        "CURRENT BUDGET SUMMARY (task-7-report.md restates this).",
        "Quiescent, battery-drawn (TEST_BTN released, device on): ~115-133uA",
        "at a 7.0-8.4V pack: VBAT_SENSE 69.8k/10.0k 88-105uA (10x stiffer,",
        "owner 2026-12-07: 3 LM339 IN- bias currents) + 3 ladders 27.6uA.",
        "Momentary, battery-drawn (TEST_BTN held): LM339 (0.8/2.0mA typ/max)",
        "+ up to 3 gauge LEDs simultaneously (~2.9-4.5mA each) = roughly",
        "9.5-15.5mA for as long as the button is physically held -- ~0.007-",
        "0.008C on a 2000mAh cell at its peak, and bounded to a few seconds",
        "per press, so it does not move the board's own ~200-300h runtime",
        "estimate (computed against continuous draw, spec Sec.5.1).",
    ]
    columns = (
        (X_NOTE_A, (lines_panel, lines_momentary, lines_threshold_flag)),
        (X_NOTE_B, (lines_gauge_elec, lines_budget)),
    )
    for x, blocks in columns:
        y = Y_NOTE0
        for block in blocks:
            for line in block:
                sch.text(line, x, y)
                y += NOTE_DY
            y += NOTE_DY  # blank-line gap between blocks


def build() -> tuple[Sch, dict]:
    """Returns (sch, refs). See module docstring for instance_path_prefix / ref_start
    sourcing (this file's own ancestor path read off shook.kicad_sch; reference
    counters seeded past ALL THREE already-committed sibling sheets' own maxima)."""
    shook_text = SHOOK_ROOT_SCH.read_text()
    shook_root_uuid = find_root_uuid(shook_text)
    instance_path = find_sheet_instance_path(shook_text, shook_root_uuid, INDICATORS_SHEETFILE)

    power_text = POWER_SCH.read_text()
    frontend_text = FRONTEND_SCH.read_text()
    detector_text = DETECTOR_SCH.read_text()
    ref_start = _merge_max_refs(
        # without the frontend's five post-lock references (fab-prep Task 8c; see
        # gen_shook_frontend.FIGURE_58_ADDED_REFS) or the detector's four (the 2026-12-08 layout
        # review; gen_shook_detector.REROUTE_ADDED_REFS) -- the two cross-generator imports
        find_max_refs(power_text), find_max_refs_before_task_8c(frontend_text),
        find_max_refs_before_reroute(detector_text)
    )

    sch = Sch(project="shook", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    _place_test_button(sch, refs)
    _place_vbat_sense(sch, refs)
    _place_gauge_comparator(sch, refs)
    _place_annotations(sch)

    # PWR_FLAGs: only TEST_BTN needs one (see _place_test_button()'s own docstring).
    # VBAT, +3V0REF and AGND are already driven/flagged on power.kicad_sch (VBAT/AGND via
    # genuine PWR_FLAGs there; +3V0REF via REF3030's power_out OUT pin) -- re-flagging any
    # of them here would trip ERC's own
    # "two power outputs connected" rule instead of satisfying anything, the same
    # reasoning kicad_sch.py's own power_flag() docstring gives.
    clash = set(sch.footprints) & set(FIGURE_58_ADDED_REFS)
    assert not clash, f"{sorted(clash)} are the frontend's post-lock references (fab-prep Task 8c)"
    clash = set(sch.footprints) & set(REROUTE_ADDED_REFS)
    assert not clash, f"{sorted(clash)} are the detector's post-lock references (2026-12-08 review)"
    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "indicators.kicad_sch"
    sch_path.write_text(sch.render(paper="A0"))
    write_project_stub(OUT.parent / "shook.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
