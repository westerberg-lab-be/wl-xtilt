"""Generator for hardware/shook/sheets/detector.kicad_sch -- Task 6 of
docs/superpowers/plans/2026-08-13-wl-shook.md (its "task brief", cited below, was a
working copy of that plan's Task 6 text, not kept in the repository): the wl-xshook DETECTOR sheet. **This sheet is the device** -- everything
else on the board supports it. Three true-RMS-to-DC converters (one per axis), a
precision-max/sum combiner, a two-stage weighted summing amplifier (trimmed span gain --
with a solder-selectable 1.0g/0.25g full-scale gain jumper, JP2, added fix round 1 -- then
a fixed pedestal add), a 2-pole ~10Hz output filter, and a protected buffer driving the
BNC.

FIX ROUND 1 (2026-08-15) -- three changes on top of the original, cleanly-reviewed build
(commit 5e45da1): (1) the JP2 full-scale gain jumper this summary just mentioned, confined
to Stage 3a -- see "FULL-SCALE GAIN JUMPER" under STEP 3 below; (2) a clarity-only fix to
the Stage 3a trim-pot wiring comment, naming pin 2 as the wiper and citing the symbol's
own Sim.Pins property (the wiring itself was already correct and is unchanged); (3) a
clarity-only fix to the on-sheet CALIBRATION CROSS-REFERENCE annotation's wording, which
had overstated the two-axis spin-test corner as exactly "the bottom of the error band by
construction" -- for the realized Ra/Rb it is very slightly (~0.17%) above the true
minimum, which sits at the single-axis corner instead. No resistor value changed for
either (2) or (3).

PRE-ORDER VALUE CHANGE (2026-12-08, owner-approved; found by an independent pre-order
review; design-review.md row 27). Two values, no net or footprint change, every figure
DERIVED (nothing here is measured): (F1) Rf_a 100k -> 121k, because the trim range was
centred on the sensor's nominal 400 mV/g reaching the RMS stage, and it does not -- the
ADXL354's on-chip 32k plus the 1.00k RF resistor divide against the 169k high-pass, a
passband factor of 169/202 = 0.8366 (hardware/spice/results.md: "passband gain 334.6
mV/g") -- so the old range could not reach a 368 mV/g part at all; see "Gain stage" under
STEP 3. (F2) R_sum 200k -> 2.00M, because Millman makes SUMV_AVG exact but each RMS_n node
is itself pulled toward the average through its LTC1966's 85k output impedance, and U10's
max selector reads those loaded nodes directly; see "SECONDARY CHANNEL-MATCHING NOTE"
under STEP 2.

Modelled directly on hardware/gen/gen_shook_frontend.py (Task 5), the immediately
preceding generator of this exact kind in this repo: same GRID()/two_pin()/per-stage
_place_X(sch, refs) decomposition, same build()/main() split, same on-sheet annotation
style, same instance_path_prefix wiring for a CHILD sheet, same SIBLING-SHEET REFERENCE
COLLISION handling -- extended here to TWO siblings (power.kicad_sch AND
frontend.kicad_sch, both already committed), not just one.

--------------------------------------------------------------------------------------
NET-NAME CONTRACT -- task-6-brief.md's own Interfaces block lists exactly 9 produced
names and this file matches them character-for-character (checked by
CONTRACT_NETS below and cross-referenced against every net actually emitted): RMS_X,
RMS_Y, RMS_Z, MAXV, SUMV, COMB, OUT_SUM, OUT_FILT, SHOOK_OUT. Consumed: HP_X, HP_Y, HP_Z
(Task 5), +5V5, +3V0REF, AGND (Task 4).
NP-F power (2026-12-06, plan Task 4) added the swap marker: produced SWAP, MARK_V, BUF_IN
(12 produced); consumed PACK_SENSE from the power sheet (7 consumed). See
_place_swap_marker().
--------------------------------------------------------------------------------------
STEP 1 -- THREE TRUE-RMS-TO-DC CONVERTERS (LTC1966, per hardware/part-selection.md
Sec.3.4's recommendation -- LTC1968 disqualified on supply current, LTC1967 offers
nothing over LTC1966 here, AD8436 is the documented fallback only if measured crest
factors exceed 4).

Pin table sourced THREE independent ways, all agreeing: (a) the real LTC1966 datasheet
(Linear Technology 1966fb, retrieved and read in full this session -- Pin Configuration
p.2, Applications Information p.10-24), (b) the stock KiCad Analog:LTC1966 symbol's own
pin names/numbers (extracted directly via this project's own kicad_sch.py parser, not
eyeballed), and (c) part-selection.md Sec.3.2's own summary. All three agree:
    1 GND (power_in)   2 IN1 (input)   3 IN2 (input)   4 VSS (power_in)
    5 VOUT (output)     6 OUT RTN (input)   7 VDD (power_in)   8 ENABLE (passive)
Datasheet transfer function (Applications Information, "Linearity of an RMS-to-DC
Converter", p.12): "an RMS-to-DC converter has a transfer function, RMS volts in to DC
volts out, that should ideally have a 1:1 transfer function" -- confirmed genuinely
unity gain, not merely assumed.

SINGLE-SUPPLY WIRING (datasheet p.14-16, followed verbatim): VDD(7)=+5V5, GND(1)=AGND,
VSS(4)=AGND ("For single supply operation, a 0.01uF capacitor from VDD (Pin 7) to GND
(Pin 1) located close to the device will suffice" -- no separate VSS bypass is needed
because VSS IS GND here, not a second rail). ENABLE(8)=AGND ("Don't forget to enable the
device by grounding Pin 8, or driving it with a logic low", p.16). OUT RTN(6)=AGND ("For
most applications, Pin 6 will be tied to ground (Pin 1), and this will result in the best
accuracy", p.15) -- which also means the averaging capacitor (datasheet: "the averaging
capacitor should be connected between Pins 5 and 6", p.16) is simply RMS_x to AGND, since
pin 6 IS AGND here.

INPUT COUPLING -- the one piece of Step 1 that is NOT a plug-and-play unity buffer, and
why. HP_x arrives from frontend.kicad_sch as an AC signal riding on that sheet's own
~1.5V VBIAS pedestal (frontend runs single-supply off +3V0REF with no split rail, so its
own Sallen-Key output sits at a DC bias, not at AGND -- see gen_shook_frontend.py's own
module docstring, "SINGLE-SUPPLY ARCHITECTURE"). The LTC1966 datasheet is explicit that
DC-coupling this straight into a differential input would compute the RMS of the
*combined* AC+DC signal ("The LTC1966 input is differential and DC coupled... responds to
the RMS value of the differential voltage... including the DC portion", p.14) -- i.e. it
would report approximately 1.5V regardless of motion, burying the real signal. The
datasheet's own Figure 9b ("Single-Ended AC-Coupled Input Connection Alternatives", p.15)
is the documented fix for exactly this case (a bipolar AC signal on an unknown DC bias,
single supply): a series coupling capacitor on IN1, and IN2 tied to a LOCAL midsupply
reference built from two equal resistors -- "If there is... not [an existing reference],
a midsupply voltage can be created with two resistors as shown in Figure 9b." Values
100k/100k are Figure 9b's own literal values, reused here rather than re-derived. This
sheet does NOT reach into frontend.kicad_sch's own VBIAS net (which would work
electrically -- kicad_sch.py's label() emits KiCad global labels, so VBIAS is technically
visible project-wide -- but is not a documented contract net, and Figure 9b's own local
midsupply reference is the datasheet-recommended, contract-clean way to solve this that
does not depend on frontend's own internal bias point).

Cc = 0.1uF (ceramic -- "a ceramic chip capacitor will usually suffice" for input
coupling, p.15, a DIFFERENT recommendation from the averaging capacitor's own, see
below). Sized against the datasheet's own formula ("calculate the low frequency coupling
time constant desired, and divide by the LTC1966 differential input impedance", p.15)
using ZIN(diff) = 8MOhm typ (Electrical Characteristics table, p.3): corner =
1/(2*pi*0.1uF*8Mohm) = 0.199Hz, a decade below the front end's own 2Hz high-pass:
|H| = 0.9951 at 2 Hz and 0.9998 at 10 Hz, an in-band change of 0.49 % / 0.02 % from the
1.0uF this was until 2026-12-06. WHY IT SHRANK (Task 5 controller ruling C3, simulated in
hardware/spice): IN1 reaches its DC level only through Cc into the 8 Mohm (tau = Cc x 8 Mohm),
while IN2's midsupply divider follows +5V5 at once, so a millivolt step on +5V5 (an NP-F
re-seat, through the LP2951's line regulation) reads as an RMS input until IN1 catches up. At
1.0uF (tau 8 s) the output was still 26 mV off rest after the swap hold at the 0.25 g
full-scale setting; at 0.1uF (tau 0.8 s) it is under 10 mV at both settings. ZIN is a
typical figure only (no minimum is tabulated): the 2 Hz change stays under 1 % down to
Cc x ZIN = 0.56 s, i.e. ZIN 22 % below typical with Cc at its -10 % tolerance.

Each axis's own R_bias1/R_bias2 (100k/100k) midsupply node gets a 0.1uF bypass cap to
AGND -- NOT in the datasheet figure, added here because the LTC1966's IN2 is a switched-
capacitor sampling input (~200kHz internal clock, p.16), and an un-bypassed 50k-Thevenin
divider is not a genuinely AC-quiet reference at that rate. This is a reasoned addition
for this specific application, not a datasheet-verbatim value -- flagged as such rather
than presented with the same sourcing confidence as the values that ARE verbatim.

AVERAGING CAPACITOR BANK -- solder-selectable 50ms/200ms/1s, default 200ms (brief Step
1), following Ruling 16 exactly the way gen_shook_frontend.py's own HP corner did: ONE
capacitor stuffed per position (not a multi-footprint DNP bank -- kicad_sch.py's
Sch.place() hard-codes (dnp no) with no override, and a bank whose unstuffed positions
still appear in the netlist/BOM is worse than no bank at all), alternates printed on the
sheet, rework needs no document but the sheet. See _place_annotations() "AVERAGING
CAPACITOR BANK".

Value-to-time-constant relationship: the datasheet's own text gives this directly, not
derived here. p.19: "The 85kOhm output impedance of the LTC1966 working into a 1uF
capacitor forms a 1st order LPF with a -3dB frequency of ~1.8Hz" -- checked:
1/(2*pi*85e3*1e-6) = 1.873Hz, matching the datasheet's own rounded "~1.8Hz" statement,
confirming tau = ZOUT * CAVE (ZOUT = 85kOhm typ, Electrical Characteristics table p.3) is
the datasheet's own model, not an outside approximation substituted in its place.
    50ms:  CAVE = 0.05/85e3 = 0.588uF -> nearest E12 0.56uF -> tau = 47.6ms (-4.8%)
    200ms: CAVE = 0.20/85e3 = 2.35uF  -> nearest E12 2.2uF  -> tau = 187ms  (-6.5%)
    1s:    CAVE = 1.00/85e3 = 11.76uF -> nearest E12 12uF   -> tau = 1.02s  (+2.0%)
All three film (per the datasheet's own recommendation, p.14: "For critical
applications, a film capacitor... will be a much better choice" over ceramic, citing
both leakage-driven DC offset and value stability -- and this sheet's whole resting-
baseline accuracy sits directly on this component, see task framing). The 12uF/1s
position is the one flagged as needing a stock/footprint check before layout -- a film
capacitor at this value is markedly larger than the smaller two positions. The stuffed
2.2uF position uses FOOTPRINT_C_AVE, sized since fab-prep Task 5b from TDK B32529's
2.2uF/63VDC row (7.8 x 13.0 x 7.8 mm; WIMA MKS 2's 7.2 mm body before it); until NP-F power
Task 6 it reused frontend's small-body FOOTPRINT_C_FILM (W 4.5 mm), which the real part does
not fit.

ALL THREE AXES MUST SWITCH TOGETHER -- a per-axis mismatch here is a channel-gain error
Task 14's spin test surfaces as three disagreeing readings, not as anything ERC can see.
Annotated on the sheet, matching the instruction verbatim.
--------------------------------------------------------------------------------------
STEP 2 -- PRECISION MAX OF THREE DC VALUES, PLUS THE SUMV BUFFER (one quad op-amp,
MCP6004 -- reusing Task 5's own part rather than introducing a second op-amp number;
same rail-to-rail single-supply CMOS part, same SOIC-14 footprint, same per-unit pin map
already verified there and re-verified here directly against this project's own
kicad_sch.py parser, not re-guessed).

CLASSIC PRECISION-MAX TOPOLOGY, three channels: each op-amp's + input is one axis's own
RMS_x; its - input is fed back from the SHARED MAXV node; its output drives a 1N4148
anode, with the cathode on MAXV. Diode orientation checked, not assumed: for the
currently-largest channel's op-amp to PULL MAXV up to match its own input, current must
flow FROM the op-amp output INTO MAXV, i.e. forward through the diode with anode at the
op-amp output and cathode at MAXV -- exactly what is wired. The other two channels' own
op-amps see MAXV (fed back to their own - input) sitting ABOVE their own, smaller +
input, so their outputs saturate low and their own diodes sit reverse-biased,
contributing no current -- the textbook "OR of ideal diodes" precision-max circuit,
applied to DC.

R_bleed (100k, MAXV to AGND) is required, not decorative: a diode can only ever SOURCE
current into MAXV, never sink it, so without a discharge path MAXV could rise to track
an increasing max but could never fall when the true max later decreases. This is a pure
dynamics/response-time choice (100k gives a fast discharge against whatever parasitic
capacitance sits on the node) -- it does NOT affect DC accuracy of the "winning" channel,
whose own op-amp output can easily supply whatever extra trickle R_bleed draws from
inside its own closed loop.

SUMV = RMS_X + RMS_Y + RMS_Z, built from the 4th op-amp channel, and it is NOT a plain
follower (a follower has one input; this needs three summed). Three equal 2.00M resistors
(200k until 2026-12-08, F2 below) from RMS_X/RMS_Y/RMS_Z meet at one high-impedance node (the op-amp's own + input, which
by construction draws ~0 current on a CMOS part) -- by Millman's theorem this gives the
AVERAGE (RMS_X+RMS_Y+RMS_Z)/3 at that node, independent of the resistor value chosen and
independent of the LTC1966's own 85k output impedance (it appears identically in all
three branch totals and cancels out of the ratio, PROVIDED the three branches are
matched -- see the note on LTC1966 output-impedance spread below). The op-amp's own
feedback network is then set to GAIN 3 (Rf=20.0k, Rg=10.0k, gain=1+20/10=3.000 exactly),
which turns the average back into the true sum: SUMV = 3 * (RMS_X+RMS_Y+RMS_Z)/3 =
RMS_X+RMS_Y+RMS_Z exactly, by construction, not by approximation.

SECONDARY CHANNEL-MATCHING NOTE, distinct from the averaging-capacitor one the brief
calls out: LTC1966's own output impedance is specified 75k/85k/95k (Min/Typ/Max,
Electrical Characteristics table). The R_sum branch resistors are sized large relative
to this +-10k spread (2.00M+85k=2.085M branch total; a +-10k spread on that total is
+-0.48%) so that channel-to-channel ZOUT variation between the three real LTC1966 parts
does not meaningfully skew SUMV's 1/3-1/3-1/3 weighting. A small, bounded, second-order
effect -- flagged rather than engineered away with per-channel trims, since it is well
inside the combiner's own +-7.4% budget (Sec.4.4). (With the original 200k it was
200k+85k=285k and +-3.5%.)

F2, CHANGED 2026-12-08 (owner-approved; derived, not measured): R_sum 200k -> 2.00M.
Millman makes SUMV_AVG exact, as above, but that is a statement about the AVERAGED node.
Each RMS_n node is ALSO read directly by U10's max selector, and that node is loaded: with
the converter's own Z_OUT in series, node_n = V_n - Z/(Z+R_sum)*(V_n - Vbar), every node
pulled toward the three-axis mean. At 200k (Z 85k typ) the pull factor was 85/285 = 0.298:
for motion on one axis alone the MAX term read -19.9 % and the output -11.6 %; at the
two-axis spin point -9.9 % / -4.1 %. At 2.00M it is 85/2085 = 0.0408 (0.0453 at Z_OUT max
95k): single-axis MAX term -2.7 %, output -1.6 %; two-axis MAX term -1.4 %, output -0.56 %
(absorbed by calibration, which is done at the two-axis point -- so single-axis motion then
reads ~1.0 % low after calibration, against ~7.8 % before). The averaging time constant
also moves back toward its 187 ms design value: one axis driven, the node's Thevenin
resistance is 85k in parallel with R_sum plus the other two branches (85k||342.5k = 68.1k
at 200k, ~150 ms; 85k||3.04M = 82.7k at 2.00M, ~182 ms). SUMV_AVG feeds a CMOS op-amp
input (MCP6004): I_B is +-1.0 pA typ at 25 C and 19 pA typ at +85 C, typical figures only,
no maximum published (Microchip DS20001733L p.3, DC Electrical Specifications, "Input Bias
Current"; read 2026-12-08 from a local copy, SHA-256 4f879ab3...). SUMV_AVG's source
resistance is now (2.00M+85k)/3 = 0.695M (was (200k+85k)/3 = 95k), and its gain to SHOOK_OUT
is 3 (SUMV) x 0.4167 (Rb's share) x G', about 16.6 at 1.0g and 66 at 0.25g (derived): 19 pA
is then 0.22 mV / 0.88 mV at the output, negligible. THE TRADE-OFF (derived): the node is now
7.3x higher impedance, so SURFACE LEAKAGE onto it matters -- 1 nA lifts the resting output
by about 11.5 mV at 1.0g FS and 46 mV at 0.25g FS, against about 1.3 mV at 200k with the old
gain (G' 11.0). Keep SUMV_AVG clean: flux residue and humidity are the risk (fab/README.md's
conformal-coating row, bring-up.md's cleaning step).

SUPPLY RAIL: +5V5, not +3V0REF -- reasoned, not the frontend sheet's default. SUMV can
reach up to 3x a single channel's own RMS value under simultaneous strong motion on all
three axes; +5V5 gives comfortable output headroom for that where +3V0REF would leave
little margin. There is no ratiometric-drift argument pulling the other way here (unlike
frontend's ADXL354/filter-bias case, Sec.4.1): this stage's accuracy depends on resistor
RATIOS and op-amp gain/offset specs, both specified across MCP6004's full 1.8-6.0V range,
not tied to one particular supply value. task-6-brief.md's own Interfaces block lists
+5V5 as consumed by this whole sheet for exactly this kind of reason.

Op-amp input offset (Step 2's own brief text: "input offset low enough to be negligible
[against signal levels at this stage]"): MCP6004 VOS is -4.5mV to +4.5mV max (Microchip
DS20001733L, DC Electrical Specifications table, directly retrieved and read this
session -- NOT assumed from frontend's own citation, which did not need this figure).
4.5mV against the 250mV pedestal is 1.8% worst case -- small relative to the combiner's
own +-7.4% approximation budget (Sec.4.4) and to the accepted baseline-drift risk (spec
decision 2), stated honestly here rather than claimed exactly negligible. Reusing MCP6004
(already qualified on this board) rather than introducing a second op-amp part number for
a marginal offset improvement is the better trade for a decade-service instrument.
--------------------------------------------------------------------------------------
STEP 3 -- THE WEIGHTED SUMMING AMPLIFIER, REALIZED AS TWO OP-AMP STAGES ON ONE QUAD IC,
AND WHY THAT DEVIATES FROM THE BRIEF'S OWN "IN ONE STAGE" WORDING (read in full, please,
before treating this as a shortcut -- it is the single most consequential judgement call
on this sheet).

Brief Step 3, literally: "Implements, in one stage, the combiner and the output scaling:
OUT_SUM = G*(0.544*MAXV+0.385*(RMS_X+RMS_Y+RMS_Z))+0.250V... G is trimmed in Task 14 Step
2... the 0.250V pedestal comes from +3V0REF through a divider into the summing node."

A single op-amp stage has exactly ONE feedback resistor (or, for a trimmed design, one
feedback resistor whose value is swept by a pot). EVERY term summed into that stage's own
input network is scaled by that SAME feedback path. Worked algebraically (see this file's
own history/derivation notes, not reproduced in full here): whether the pedestal enters as
an input-resistor branch into an inverting summing junction, or as a non-AGND reference on
the non-inverting input's own gain-setting resistor, the pedestal's OWN contribution to the
output ends up multiplied by the same gain factor that is being trimmed for G. There is no
single-feedback-resistor topology in which trimming G (a resistor inside that one loop)
leaves the pedestal's contribution untouched -- the coupling is intrinsic to using one
shared feedback path, not a wiring mistake to route around.

This coupling is a REAL functional problem, not a pedantic one: spec Sec.8.2's acceptance
test lists "Pedestal at rest: 0.250V, within tolerance" and "Spin test: 4.670V" as TWO
INDEPENDENT criteria, both checked after Task 14's own calibration is complete. If G's
trim also perturbed the pedestal (which any single-shared-feedback-resistor realization
does), there would be no separate knob left to null the pedestal back to 0.250V once G is
set for span -- the two acceptance criteria could not both be satisfied by one trim
adjustment. Decoupling them requires the pedestal to enter the signal path through a
stage whose OWN gain is fixed, separate from the stage whose gain is being trimmed.

RESOLUTION, on this sheet: Stage 3a (op-amp unit 1) realizes the combiner AND the
trimmed gain G, producing COMB = G*(0.544*MAXV+0.385*SUMV) -- no pedestal anywhere in
this stage, so trimming G's resistor cannot touch a pedestal that is not there. Stage 3b
(op-amp unit 2) is a SEPARATE, FIXED-gain (not trimmed) stage that adds the pedestal:
OUT_SUM = COMB + 0.250V, built so the pedestal's own resistor path is entirely
independent of Stage 3a's trim pot. Both stages together are "the weighted summing
amplifier" the brief names as a functional block; realizing that block as two op-amp
channels on the SAME quad IC (rather than one channel with one feedback resistor) is the
change made here, made because the literal one-stage reading cannot pass the spec's own
two-criterion acceptance test, not as an unexplained expansion of scope. This also fills
the quad IC exactly (Stage 3a=unit1, Stage 3b=unit2, Stage 4a=unit3, Stage 4b=unit4,
power=unit5) with no unused/parked channel to manage.

STAGE 3a -- COMBINER + TRIMMED GAIN G, producing COMB.
Two-resistor weighted average into a high-impedance node (same Millman's-theorem
technique as SUMV's own 3-way average, Step 2): R_a=100k from MAXV, R_b=140k from SUMV,
meeting at COMB_AVG (op-amp unit1's + input). Both MAXV and SUMV are themselves op-amp
OUTPUTS (low impedance), so -- unlike SUMV's own R_sum branches, which had to account for
LTC1966's comparatively large 85k output impedance -- this average is not subject to the
same source-impedance loading concern; Ra:Rb sets the RATIO cleanly.

Because ANY resistor average normalizes to weights summing to 1 (a mathematical
invariant, not a design choice), and the target coefficients 0.544+0.385=0.929 do NOT sum
to 1, the average alone cannot hit both coefficients' absolute values -- only their
RATIO. The op-amp's own gain (Rf_a over a TRIMMED Rg_a) supplies the remaining, needed
overall scale factor; because Rf_a and Rg_a set an overall multiplier applied AFTER the
resistor-set ratio, trimming Rg_a scales both coefficients together and preserves their
ratio, which is exactly the behaviour "G is trimmed" needs.
    Ra=100k, Rb=140k (nearest clean E96 pair to the exact 0.544:0.385 ratio; the EXACT
    ratio needs Rb/Ra=1.41299, an irrational number no resistor pair hits exactly).
    Realized: alpha=Rb/(Ra+Rb)=0.58333, beta=Ra/(Ra+Rb)=0.41667.
    a_actual = alpha * 0.929 = 0.541917  (target 0.544, -0.38%)
    b_actual = beta  * 0.929 = 0.387083  (target 0.385, +0.54%)
    (0.929 here is a+b, the scale the gain trim holds fixed -- NOT the two-axis
    corner. They are numerically equal only for the ideal pair; see below.)
    Both deviations are an order of magnitude smaller than the combiner's own inherent
    +-7.4% approximation budget (Sec.4.4) -- stated exactly, not silently rounded away,
    matching this project's "state the real number" discipline (e.g. frontend's own
    169k giving 2.004Hz against a 2.000Hz target).
Gain stage: Rf_a=121k fixed (100k until 2026-12-08, F1 below), Rg_a = R_gtrim_fixed(8.06k)
in series with a 5.00k trim pot wired as a rheostat (pins 1+2 shorted -- pin 2 is the
WIPER, confirmed against the stock Device:R_Potentiometer_Trim symbol's own Sim.Pins
property, "1=r0 2=wiper 3=r1", not assumed from the pin numbering alone -- pin 3 to AGND)
-- bounded 8.06k..13.06k, giving a non-inverting gain G' = 1+Rf_a/Rg_a range of 16.01x
down to 10.26x. Center point chosen against a worked NOMINAL estimate (not a spec'd target
-- G is explicitly empirical, Task 14 Step 2): at the two-axis spin-test point (spec
Sec.8.1), MAXV=RMS_z/sqrt2-style values give COMB_AVG ~= 0.4007V for a 400mV/g, +-2g-range
ADXL354 at 1.0g FS IF the full 400mV/g reached the RMS stage, and the target COMB there is
4.750V*0.9306=4.42040V (spec Sec.8.1's own 4.670V minus the 0.250V pedestal) -- the ideal
G' = 4.4204/0.4007 = 11.03. This nominal is expected to move once real sensor/session data
exists (spec Sec.12 item 3) -- the pot's whole job is to absorb exactly that.

F1, CHANGED 2026-12-08 (owner-approved; every figure DERIVED, nothing measured): Rf_a
100k -> 121k. The ideal 11.03 assumed the full sensitivity reaches the RMS stage. It does
not: the ADXL354's on-chip 32k output resistance plus the 1.00k RF series resistor divide
against the Sallen-Key high-pass's 169k to VBIAS, a passband factor k = 169/(169+32+1) =
0.8366 (the noise run in hardware/spice/results.md already reports "passband gain 334.6
mV/g", 400 x 0.8366). F2's residual MAX-term loading at the two-axis point costs a further
0.56 % (factor 0.9944). So the required G' is 11.03/0.8366/0.9944 = 13.26 for a nominal
400 mV/g part, and across the ADXL354's +-2g sensitivity spread 368/400/432 mV/g
(part-selection.md Sec.2.8: ADXL354 data sheet Table 1, min/typ/max) it is 14.41 / 13.26
/ 12.28. The old 100k range, 8.66x-13.41x, could not reach a 368 mV/g part at all and
put even a nominal part at RV1 = 0.10k, 2% from the end of the pot (and with the old 200k
R_sum loading, F2, a nominal part needed 13.75x -- past the end). 121k gives 10.26x-16.01x, covering the whole spread: nominal at
RV1 ~= 1.81k (~36 % of travel, Rg_a = 9.87k), 368 mV/g at ~0.96k (~19 %), 432 mV/g at
~2.67k (~53 %).

FULL-SCALE GAIN JUMPER (JP2) -- added 2026-08-15, fix round 1. task-6-brief.md was
regenerated after a plan change to require this: spec Sec.3 specifies a 1.0g/0.25g
full-scale jumper and the plan's Global Constraints repeat it, but no task step asked for
it until now -- the original implementer flagged the gap rather than guessing (see
task-6-report.md's own "Concerns" item 3), and this fix round closes it.

NOT redundant with Task 5's own sensor RANGE jumper -- the two extend range in OPPOSITE
directions. RANGE moves the ADXL354's OWN output range +-2g -> +-8g, cutting the sensor's
own V/g sensitivity 4x for a LOUDER chair (part-selection.md Sec.2.8: "ground = lower
range"). JP2 here moves the DETECTOR's full-scale acceleration 1.0g -> 0.25g, raising
Stage 3a's OWN gain ~4x for a QUIETER one -- spec Sec.12 item 3 flags the 1.0g full-scale
figure itself as an estimate nobody has measured, "as likely to move down as up" once real
session data exists.

PLACEMENT CONSTRAINT, satisfied by construction, not merely by argument: JP2 and its own
series resistor R_fs are placed entirely inside THIS function (_place_combiner_gain(),
Stage 3a) and touch ONLY the Rg_a branch (GTRIM_FB to AGND) that RV1 already lives on.
Ra, Rb (the combiner ratio, above) and Rf_a (the fixed feedback resistor, above) are
untouched, and every part of Stage 3b (_place_pedestal_adder(), a SEPARATE function,
below -- the 0.250V pedestal) is not edited by this change at all. Selecting JP2 cannot
perturb the pedestal or the 0.9306 two-axis-corner coefficient the calibration annotation
depends on.

TOPOLOGY: R_fs (3.01k, E96) runs from GTRIM_FB to JP2's own common/wiper pin ("C",
number 2). JP2 is Jumper:Jumper_3_Bridged12 -- the SAME symbol Task 5's own RANGE jumper
already uses (pin1="A", pin2="C"/common, pin3="B", pins 1-2 pre-bridged in the symbol's
own drawn default; confirmed directly against the real Jumper.kicad_sym library file this
session, not assumed from the RANGE jumper's own docstring). Default (as drawn, pins 1-2
bridged): JP2 pin1("A") -> GTRIM_FB. With the default bridge in place, R_fs's own far end
(reached via the jumper's common pin) ties back to GTRIM_FB -- R_fs's OWN near end -- so
both of R_fs's terminals land on the same net: no potential difference, no current, no
effect on the circuit. Rg_a is exactly R_gtrim_fixed+RV1, bit-for-bit the pre-jumper
design. Alt (shunt moved to bridge pins 2-3): JP2 pin3("B") -> AGND. R_fs's far end now
ties to AGND instead, placing R_fs in PARALLEL with the existing (R_gtrim_fixed+RV1)
network from GTRIM_FB to AGND -- Rg_a drops, G' rises.

Schematic-netlist note (same pattern Task 5's own RANGE jumper already establishes, and
already ERC-clean there -- not a new risk introduced here): JP2's three pins are three
SEPARATE schematic nets (GTRIM_FB, GTRIM_FS_COM, AGND); the physical bridge that actually
joins two of them is a real-world fact invisible to schematic-level connectivity, exactly
like RANGE's own ACC_RANGE/AGND/+3V0REF split (gen_shook_frontend.py's own docstring,
"_place_range_jumper()"). GTRIM_FB already carries several passive pins (op-amp -in,
Rf_a, R_gtrim_fixed); JP2's own pin1 is one more, not a new ERC concern. GTRIM_FS_COM is
a clean 2-pin net (R_fs's far end + JP2 pin2), no dangling/single-pin net anywhere.

SIZING R_fs: a computed, reasoned resistor-network choice, same category as Ra/Rb/Rf_a/
R_gtrim_fixed themselves -- NOT a datasheet number. Target: at the SAME trim-pot position
that gives the 1.0g design's own nominal G', G' should read ~4x higher once R_fs is
switched in, so the SAME physical pot setting is a sensible starting point in either jumper
position. As first sized (Rf_a=100k, nominal G'=11.0 at Rg_a=10.0k): 1/2.326k = 1/R_fs +
1/10.0k gave R_fs = 3.031k, nearest E96 3.01k. Recomputed for F1 (2026-12-08, derived):
nominal G'=13.26 at Rg_a=9.87k wants G'_alt=53.04, Rg_a_alt=121k/52.04=2.325k, so 1/R_fs =
1/2.325k - 1/9.87k gives R_fs = 3.04k -- nearest E96 is STILL 3.01k (-1.0%; 3.09k is
+1.6%), because a 4x ratio at one pot position fixes Rg_a/Rg_a_alt, which Rf_a hardly
touches. R_fs stays 3.01k. Realized: Rg_a_alt = 3.01k || (8.06k+RV1) ranges 2.1916k
(RV1=0) to 2.4462k (RV1=5.00k) -> G'_alt = 56.21x .. 50.46x (41.88x..46.63x with the old
100k). At RV1 ~= 1.81k (the 1.0g nominal position), G'_alt computes to 53.46x -- 4.03x the
1.0g nominal, matching the ~4x design intent to within 1%, not forced exact (like G'
itself, the FS ratio is not a spec'd tolerance -- it is verified empirically at bring-up).

KNOWN LIMITATION, stated rather than hidden: RV1's own 5.00k of travel produces a much
SMALLER relative adjustment once R_fs (3.01k) is switched in parallel -- R_fs dominates
the parallel sum, compressing the alt-position gain range to 50.46x..56.21x (a 1.114x,
~11% relative spread) versus the default range's own 10.26x..16.01x (a 1.560x, ~56%
spread). The 0.25g mode needs 4x the 1.0g figures, 49.1 / 53.0 / 57.7 for 432 / 400 / 368
mV/g (derived). The nominal part is centred (RV1 ~= 2.16k, ~43% of travel solves 53.04x
exactly); the two sensitivity extremes sit ~3% outside (49.1 is 2.7% under 50.46; 57.7 is
2.6% over 56.21), so at those extremes the 0.25g mode's full scale carries an error of up
to ~3%, in the 0.25g mode only. That is inherent in the parallel-trim topology: its range
ratio, (R_fs||13.06k)/(R_fs||8.06k), is ~1.11 for any R_fs near the ~3k a 4x gain step
needs, and covering +-8% of sensitivity needs 57.7/49.1 = 1.175. R_fs = 2.8k was
considered (2026-12-08, a reviewer's figure computed with the old 200k loading) and
rejected: with R_sum = 2.00M it gives 53.48x..59.23x, leaving a NOMINAL part (53.04x) out
of range. If the 0.25g mode ever needs the full spread, the fix is a topology change (a
second, independent trim), not another R_fs value.

INTERACTION WITH THE TASK 14 STEP 2 TRIM, stated exactly because getting this wrong would
be silently dangerous at bring-up, not merely inelegant: selecting JP2 does NOT change the
calibration TARGET VOLTAGE -- still 0.250V + 4.750V*0.9306 = 4.670V, because that number
depends only on the +5V5/AGND rail headroom and the Ra/Rb ratio, and JP2 touches neither.
It DOES mean RV1 must be RE-TRIMMED from scratch: the alt-position range (50.46x-56.21x)
does not overlap the default range (10.26x-16.01x) at all, so no single RV1 setting is
correct for both jumper positions. And it DOES mean the two-axis spin-test STIMULUS itself
must be roughly 4x weaker (~0.25g of real two-axis acceleration, not ~1.0g) when trimming
in the alt position -- reusing the SAME ~1.0g stimulus that calibrates the default position
would, at the alt position's ~4x higher gain, try to drive OUT_SUM toward something like
4x4.670V, which a +5V5-supplied op-amp simply cannot produce: Stage 3a would saturate at
the rail well before RV1 reached the correct setting, and the spin test would read a
meaningless, rail-clamped value instead of a usable calibration point.

STAGE 3b -- FIXED PEDESTAL ADD, producing OUT_SUM = COMB + 0.250V.
PEDREF divider off +3V0REF (brief's own "+3V0REF through a divider into the summing
node"): R_pedhi=11.0k, R_pedlo=1.0k, ratio 1/12, PEDREF = 3.000V/12 = 0.250V nominal.
Draws 3.000V/12.0k = 250uA from +3V0REF -- power.kicad_sch's own docstring already
budgets for "whatever modest current Task 6's own pedestal divider draws" against
REF3030's +-10mA rating; 250uA is 2.5% of that budget.
Two-resistor weighted average (again, Millman's theorem): Rc=1.0M from COMB, Rd=1.0M
from PEDREF, meeting at OUTSUM_AVG (op-amp unit2's + input); fixed gain 2 (Rf_b=100k,
Rg_b=100k) recovers OUT_SUM = 2*(COMB+PEDREF)/2 = COMB+PEDREF exactly, PROVIDED Rc and Rd
are genuinely equal. Rc/Rd sized at 1.0M (not the more ordinary 100k) specifically to
swamp PEDREF's own ~917 ohm Thevenin source impedance (11.0k || 1.0k) down to a <0.1%
loading error rather than the ~0.9% a 100k choice would have left uncorrected -- computed
exactly, not waved off: with Rd effectively 1.000917M against Rc's clean 1.000M (COMB is
a low-impedance op-amp output, unaffected), OUT_SUM's actual pedestal contribution works
out to ~0.2499V (a -0.11mV, -0.04% error) and its signal gain to ~1.00046x -- both
negligible against REF3030's own +-0.1% initial accuracy and every other budgeted error
on this sheet, stated as computed rather than assumed exactly 0.250V.
--------------------------------------------------------------------------------------
STEP 4 -- OUTPUT FILTER, BUFFER, PROTECTION (op-amp units 3 and 4 of the same U_SUM
quad).

STAGE 4a -- 2-pole ~10Hz Sallen-Key low-pass, unity gain, equal components (R1=R2=R,
C1=C2=C), producing OUT_FILT. Textbook dual of gen_shook_frontend.py's own Sallen-Key
HIGH-pass (series C's + shunt R's there; here series R's + a feedback C + a shunt C) --
same well-established equal-component result applies: Q=0.5 exactly (critically damped,
no peaking), the same non-ringing argument frontend's own docstring gives for its HPF
applies here to a shake-onset transient on the OUTPUT the comparator gates on, and this
stage was not asked to be solder-selectable (brief Step 4 gives one fixed "~10Hz", unlike
Step 1's averaging bank), so no channel-matching concern applies to a single instance.
    R1=R2=158k (E96), C1=C2=0.1uF (ceramic -- this stage smooths an already-averaged DC-
    ish envelope, not a precision timing constant the way the averaging capacitor is, so
    ceramic's value/temperature coefficient is not in the same critical category the
    datasheet's own averaging-cap guidance addresses).
    fc = 1/(2*pi*158e3*0.1e-6) = 10.07Hz -- ~10Hz as specified, stated exactly rather
    than rounded away.
"Transparent to a 200ms envelope, and it is what makes the Task 4 charge pump benign"
(brief) -- both already established: spec Sec.5.1 computes ~80dB of attenuation at the
doubler's 80kHz carrier from this same 2-pole ~10Hz corner, and 10Hz is two decades
above a 200ms (5Hz-equivalent) envelope's own bandwidth, negligibly perturbing it.

STAGE 4b -- rail-to-rail buffer (unity-gain follower) from +5V5, producing BUF_OUT, then
100R series (brief's own explicit value) into SHOOK_OUT, then a BAT54S dual-Schottky
clamp to the rails at the connector.

CLAMP PART AND TOPOLOGY -- follows ../wl-sync/hardware/gen/gen_breakout_analog_frontend.py's
own bidirectional_clamp() precedent exactly (this project's context explicitly invites the
comparison: "mirrors the treatment wl-sync Sec.8 gives every panel input"), not
independently re-derived: BAT54S (Diode:BAT54S, already in this project's Diode library),
one SOT-23 package, genuine internal series diode pair rather than two discrete diodes.
Pin table confirmed directly against THIS project's own kicad_sch.py parser (not assumed
from wl-sync's docstring): pin1=A (anode only), pin2=K (cathode only), pin3=COM (the real
series midpoint). Wired pin1(A)->AGND, pin3(COM)->SHOOK_OUT, pin2(K)->+5V5: the low-side
diode (anode=AGND, cathode=COM) conducts and clamps SHOOK_OUT from going below AGND minus
a diode drop; the high-side diode (anode=COM, cathode=+5V5) conducts and clamps SHOOK_OUT
from exceeding +5V5 plus a diode drop -- "clamp diodes to the rails" (spec Sec.4.5),
literally. The 100R series resistor sits between the buffer and this clamp (buffer ->
100R -> clamp+BNC, matching the brief's own ordering) so it also limits the current an
ESD event drives back into the op-amp's own output stage while BAT54S diverts the bulk of
the transient -- "without them one static discharge takes out the buffer" (spec Sec.4.5)
is a stated, not hypothetical, failure mode this pairing is built to prevent.

BNC CONNECTOR -- Connector:Conn_Coaxial + Connector_Coaxial:BNC_TEConnectivity_1478204_
Vertical (a vertical PCB-mount BNC). This was wl-sync's own BNC_PanelMountable_Vertical
until 2026-08-15; see FOOTPRINT_BNC's own comment below for why that footprint drilled a
9.65mm hole through U10/U11 and how it stayed invisible. The symbol and pin numbering are
unchanged by the swap. Pin map confirmed directly (this project's own parser):
pin1=In (center signal, passive), pin2=Ext (shield, passive). pin1->SHOOK_OUT,
pin2->AGND -- a DIRECT bond, not through a series resistor the way wl-sync's own
multi-channel BNC bank does its shield returns: that resistor there exists to manage
star-grounding discipline across MANY simultaneously-populated isolated BNC inputs on one
shared board (wl-sync's own concern), which does not apply to this single, floating,
battery-powered, one-BNC-only device (spec Sec.3: "Grounding: Floating... shield is
signal return" -- a direct connection, not a resistor-mediated one).
--------------------------------------------------------------------------------------
Run directly: `python3 hardware/gen/gen_shook_detector.py` (writes
hardware/shook/sheets/detector.kicad_sch). Requires hardware/shook/shook.kicad_sch (Task
3), hardware/shook/sheets/power.kicad_sch (Task 4) AND hardware/shook/sheets/
frontend.kicad_sch (Task 5) to already exist on disk -- build() reads all three: the
first for this file's own ancestor path, the second AND third for find_max_refs() (see
"SIBLING-SHEET REFERENCE COLLISION" below -- this is this project's THIRD real child
sheet, so seeding past only one sibling is no longer sufficient, exactly the situation
wl-sync's own README flags as needing "the same treatment extended to read all of them").

SIBLING-SHEET REFERENCE COLLISION, extended to two siblings -- wl-xshook's own vendored
hardware/gen/kicad_sch.py is pinned at wl-sync @ 4638ba8 and does NOT carry
merge_max_refs() (added upstream at wl-sync's own later Task 9, confirmed by diffing
against ../wl-sync/hardware/gen/kicad_sch.py: it has merge_max_refs(), this repo's copy
does not). Per this repo's own explicit instruction, kicad_sch.py is not touched to add
it. `_merge_max_refs()` below is a small, LOCAL reimplementation of the exact same
per-prefix-maximum logic, living in this generator file rather than in the vendored one
-- consistent with the project's "extend, never rewrite" discipline applied to a helper
function instead of a library table.
"""
from pathlib import Path

from gen_shook_frontend import FIGURE_58_ADDED_REFS, find_max_refs_before_task_8c
from kicad_sch import (
    Sch,
    find_max_refs,
    find_root_uuid,
    find_sheet_instance_path,
    pin_pos,
    write_project_stub,
)

import npf_budget as B  # the swap marker's every value and part (spec 2026-12-06 Sec.6)

OUT = Path(__file__).resolve().parent.parent / "shook" / "sheets"
SHOOK_ROOT_SCH = OUT.parent / "shook.kicad_sch"
POWER_SCH = OUT / "power.kicad_sch"        # sibling -- read only for find_max_refs()
FRONTEND_SCH = OUT / "frontend.kicad_sch"  # sibling -- read only for find_max_refs()
DETECTOR_SHEETFILE = "sheets/detector.kicad_sch"  # exactly as shook.kicad_sch's own
# (sheet ...) block spells its Sheetfile property (gen_shook.py's SHEET_NAMES /
# f"sheets/{name}.kicad_sch") -- find_sheet_instance_path() matches on this literal string.


def _merge_max_refs(*ref_maps: dict[str, int]) -> dict[str, int]:
    """Per-prefix MAXIMUM across multiple find_max_refs() results -- see module
    docstring, "SIBLING-SHEET REFERENCE COLLISION". Identical logic to wl-sync's own
    later merge_max_refs() (../wl-sync/hardware/gen/kicad_sch.py), reimplemented here
    rather than back-ported into the vendored, pinned copy this repo carries.
    """
    merged: dict[str, int] = {}
    for ref_map in ref_maps:
        for prefix, n in ref_map.items():
            if n > merged.get(prefix, 0):
                merged[prefix] = n
    return merged


# ---------------------------------------------------------------------------
# The 2026-12-08 layout-review additions (owner-approved; design-review.md row 28)
# ---------------------------------------------------------------------------

#: The four references the layout review added, minted AFTER every sheet's own numbering and
#: above the frontend's post-lock five (C48-C52, FIGURE_58_ADDED_REFS), the board's highest
#: until now. Numbered in this sheet's order they would have taken C-numbers in the middle of
#: this sheet and pushed every later capacitor here and on the indicators sheet up by up to four,
#: so they are named here, as Task 8c named its own, and gen_shook_indicators.py seeds its
#: numbering from find_max_refs_before_reroute(), which leaves them out. build() asserts no
#: sibling sheet uses them; gen_shook_pcb.py's main() asserts no reference is placed twice.
#:   C53  RMS_X 22 nF    C54  RMS_Y 22 nF    C55  RMS_Z 22 nF    (each converter's OUT, to AGND)
#:   C56  +5V5 0.1 uF at the output clamp (to AGND)
REROUTE_ADDED_REFS = ("C53", "C54", "C55", "C56")

#: R1, the averaging capacitor's high-frequency companion. LTC1966 data sheet 1966fb,
#: "Capacitor Type Selection" (CITED): "If the self resonant frequency of the averaging
#: capacitor is 1MHz or less, a second smaller capacitor should be added in parallel to reduce
#: the impedance seen by the LTC1966 output stage at high frequencies. A capacitor 100 times
#: smaller than the averaging capacitor will typically be small enough to be a low cost ceramic
#: with a high quality dielectric such as X7R or NPO/COG." 2.2 uF / 100 = 22 nF, C0G (owner:
#: stable). The layout review estimated (derived, not measured) the averaging capacitors' SRF at
#: ~0.6-1.0 MHz through 18.6 / 21.1 / 58.1 mm of routed OUT track.
#:
#: WHY 0805, NOT THE 0603 THE BRIEF NAMED. No 22 nF C0G/NP0 0603 is catalogued at DigiKey
#: (API v4, 2026-12-08): KEMET's whole C0603C223 family (179 listings) is X7R, U2J, X5R, X8R or
#: Y5V; a description search for 0.022 uF C0G 0603 returns nothing; the largest C0G 0603 found
#: was 18 nF (TDK C1608C0G1V183J080AC, 35 V). Murata GRM1885C1H223JA01D, the brief's example,
#: is not catalogued at DigiKey, Newark or Farnell. The value and the dielectric are the
#: electrical requirement; the case size is not, so the case grows: Murata GRM21B5C1H223JA01L,
#: 22 nF +/-5 % 50 V C0G 0805, Active (fab/sources/parts-evidence-2026-12-08.json). The MPN is
#: pinned because the BOM groups on Value, Footprint and MPN.
RMS_HF_C_VALUE = "22nF"
FOOTPRINT_C_RMS_HF = "Capacitor_SMD:C_0805_2012Metric"
RMS_HF_C = {"Voltage": "50V", "Tolerance": "5%", "Dielectric": "C0G",
            "MPN": "GRM21B5C1H223JA01L", "Manufacturer": "Murata"}


def find_max_refs_before_reroute(sch_text: str) -> dict[str, int]:
    """find_max_refs() of detector.kicad_sch with REROUTE_ADDED_REFS left out: what the
    indicators sheet, generated after this one, seeds its reference counters from, so the four
    post-lock references move nothing (see REROUTE_ADDED_REFS)."""
    for ref in REROUTE_ADDED_REFS:
        sch_text = sch_text.replace(f'(property "Reference" "{ref}"', '(property "Reference" "_"')
    return find_max_refs(sch_text)


# ---------------------------------------------------------------------------
# Contract nets -- see module docstring, "NET-NAME CONTRACT".
# ---------------------------------------------------------------------------
CONTRACT_NETS = [
    "RMS_X", "RMS_Y", "RMS_Z", "MAXV", "SUMV", "COMB", "OUT_SUM", "OUT_FILT", "SHOOK_OUT",
    # The swap marker (NP-F power, plan Task 4 -- see _place_swap_marker()).
    "SWAP", "MARK_V", "BUF_IN",
]
assert len(CONTRACT_NETS) == 12

# PACK_SENSE: the power sheet's unswitched pack-present divider tap (gen_shook_power.py).
CONSUMED_NETS = ["HP_X", "HP_Y", "HP_Z", "+5V5", "+3V0REF", "AGND", "PACK_SENSE", "VBAT"]
assert len(CONSUMED_NETS) == 8  # VBAT: the rail-failure override (Task 5 ruling C1)

# ---------------------------------------------------------------------------
# Footprints -- picked from the part actually being placed, same discipline every
# earlier generator in this project documents its own footprint choices with.
# ---------------------------------------------------------------------------
FOOTPRINT_LTC1966 = "Package_SO:MSOP-8_3x3mm_P0.65mm"  # stock KiCad Analog:LTC1966's
# own Footprint property, verbatim lib id -- matches the real MS8 package (part-
# selection.md Sec.3.2's own package row).
FOOTPRINT_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"  # MCP6004, same lib id
# gen_shook_frontend.py already uses for the identical part.
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"
#: Ferrite bead, 0805 -- hand-solderable, and the common size for a signal-line bead.
FOOTPRINT_FB = "Inductor_SMD:L_0805_2012Metric"
FOOTPRINT_C_FILM = "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2"  # WIMA
# MKS2-class box film, same lib id gen_shook_frontend.py uses for its own critical-timing
# caps. NOT the averaging capacitor's footprint any more -- see FOOTPRINT_C_AVE.
#: The averaging capacitor (CAVE, default 2.2 uF). Until NP-F power Task 6 (2026-12-06) it
#: reused FOOTPRINT_C_FILM above, a W 4.5 mm body -- narrower than the part; from then until
#: fab-prep Task 5b it was KiCad's stock C_Rect_L7.2mm_W7.2mm (the WIMA MKS 2 2.2 uF / 63 VDC
#: body, W 7.2 x H 13 x L 7.2 mm). Owner decision 2026-12-07, "TDK 5 %, widen footprint": no
#: 5 % 2.2 uF PET part in the 7.2 mm body is stocked (WIMA and KEMET quote 26-29 weeks), so
#: the part is TDK B32529D0225J000, 7.8 x 13.0 x 7.8 mm max on a 5 mm pitch (TDK B3252* data
#: sheet, June 2026, p.6), and the footprint is the project library's body of exactly that
#: size (gen_wl_xshook_footprints.build_b32529()). The same 5 mm pads as the stock body, so the
#: map's alternate WIMA MKS 2 (7.2 x 7.2 mm) also fits inside it. Shared, by function, with
#: the swap marker's hold capacitor (FOOTPRINT_HOLD_C, below) -- the same part.
#: The 12uF/1s alternate position is still flagged in the module docstring as needing its
#: own stock/footprint check; this footprint is asserted for the stuffed 2.2 uF only.
FOOTPRINT_C_AVE = "wl-xshook:C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529"
FOOTPRINT_SOT23 = "Package_TO_SOT_SMD:SOT-23"  # BAT54S -- same lib id wl-sync's own
# gen_breakout_analog_frontend.py uses for the identical part.
FOOTPRINT_TRIMPOT = "Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical"  # Bourns
# 3296-series cermet trimmer, industry-standard small THT trim pot, hand-solderable.
FOOTPRINT_JUMPER3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"  # 0.1"
# 3-pin header + a removable 2-pin shunt -- added 2026-08-15 for the Stage 3a full-scale
# gain jumper (JP2). Same lib id gen_shook_frontend.py's own RANGE jumper already uses for
# the identical symbol (Jumper:Jumper_3_Bridged12) -- both the symbol library ("Jumper")
# and this footprint library ("Connector_PinHeader_2.54mm") were already registered in
# hardware/shook/sym-lib-table and hardware/shook/fp-lib-table at Task 5; no library table
# edit needed for this addition.
FOOTPRINT_BNC = "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
# CHANGED 2026-08-15, and this was a board-killing defect, not a preference.
#
# This was `Connector_Coaxial:BNC_PanelMountable_Vertical`, inherited from wl-sync's own
# gen_breakout_analog_frontend.py on the reasonable-sounding grounds that it is "the same
# isolated 2-pad BNC wl-sync uses for every one of its panel BNCs". Nobody looked at its
# geometry. It has TWO pads, as advertised -- but pad 2 is a **15.24mm annular ring around a
# 9.65mm DRILL**, the clearance hole a panel-mounted BNC's body passes through, and it sits at
# local **(-12.7, 0)**: half an inch away from the signal pin, entirely outside the
# footprint's own courtyard of (-4.75,-4.5)..(4.5,4.5).
#
# Placed at (73.95, 7.5), that hole landed at (61.25, 7.5) -- on top of U10 and U11, the two
# MCP6004 quad op-amps that ARE the detector output stage. Seven of their pins fell inside the
# drill diameter; 30 pads overlapped the ring. A fabricated board would have had a 9.65mm hole
# where its output stage should be.
#
# It was invisible to everything. gen_shook_pcb.py's placement self_check() compares
# COURTYARDS, and this footprint's courtyard does not contain its own pad -- so the check
# compared a rectangle that was not the part and reported "0 unexpected collisions". ERC does
# not read placement. DRC had never run, because the board was unrouted. No test read pad
# geometry. floorplan.md records J3 in the Output edge at (73.95, 7.5), which is true and looks
# fine; the damage is 12.7mm away in the Detector region. It surfaced only when the router
# could not connect U11 pin 8 to pin 9 -- two adjacent pins on one package.
#
# The replacement is a real vertical PCB-mount BNC (TE 1-1478204-0): pin 1 the centre signal,
# pin 2 four ground posts, courtyard (-5.5,-5.5)..(5.5,5.5) enclosing every pad (furthest pad
# centre 3.17mm out). Same `Connector:Conn_Coaxial` symbol and the same pin numbering, so the
# schematic, the netlist and the output contract are all unchanged -- pin1->SHOOK_OUT,
# pin2->AGND exactly as below. Still `Connector_Coaxial`, already registered in
# hardware/shook/fp-lib-table (Task 3), so no library-table edit.
#
# tests/test_placement.py now asserts the general form of this defect on every run: no pad of
# one component may overlap another's, nothing may sit inside another part's hole, and every
# footprint's courtyard must enclose its own pads. That last one is the root cause, and it is
# the check that would have caught this on the day the footprint was chosen.
#
# NOTE FOR wl-sync: this footprint is still `FOOTPRINT_BNC` in gen_breakout_mux_intan.py,
# gen_breakout_opto_intan.py and gen_breakout_taskpc_digital.py, and its breakout netlist
# carries **62 instances**. That board has no .kicad_pcb yet, so it has not been bitten -- but
# it will be, 62 times, by the same courtyard-based collision check.
#
# UPDATE 2026-08-17 (BOM closure, task 5): the replacement part above, TE `1-1478204-0`,
# has itself now gone Obsolete with 0 stock at DigiKey and is absent from Newark and LCSC --
# the whole `1478204` family returns exactly one hit and it is this dead part. The fix for
# the defect documented above had become unbuyable.
#
# Replacement: Amphenol RF `112404` ("BNC P.C. MOUNT RECEPT., JACK, 50 ohm TF-4 POST", dwg
# 112404 Rev A, Amphenol Connex). FOOTPRINT_BNC below is kept EXACTLY as it is, deliberately
# -- 112404's own "PCB MOUNTING HOLE" drawing gives 4x ground holes Ø1.50 at
# (+-3.175,+-3.175)mm and 1x signal hole Ø1.30 at (0,0), the same positions as this
# footprint's own pads (pad 1 at (0,0)/drill 1.27/dia 3.556, pad 2 x4 at
# (+-3.175,+-3.175)/drill 1.524/dia 3.81). The 0.02-0.03mm gap between 112404's recommended
# drill and this footprint's actual drill is ordinary cross-vendor rounding (1.50 vs
# 1.524mm = 0.060", 1.30 vs 1.27mm = 0.050"), not a fit problem. Body height above the PCB
# matches too: 112404's dwg gives 18.20mm overall less 4.50mm pin protrusion = 13.70mm,
# identical to the 13.70mm this repo already cites for the TE part (enclosure/README.md,
# "Component heights"), so INNER_H_MM's 0.20mm margin is unaffected and the already-cut lid
# penetrations do not move.
#
# Datasheet: https://www.amphenolrf.com/en-us/part/112404/461/ (Amphenol RF's own site
# returns 403 to automated fetches; the customer drawing was read via its distributor
# mirror at https://octopart.com/datasheet/amphenol-rf/112404, which serves Amphenol's own
# dwg 112404 image unmodified). Full pad-by-pad comparison: task-5-report.md.
#
# Molex `0731000105`, the other task-5 candidate, was rejected without a geometry check:
# Molex's own part page gives its Orientation as "Right Angle", not vertical -- it mates
# sideways, not upward, a different panel penetration entirely and not a land-pattern
# question at all.

# ---------------------------------------------------------------------------
# Layout grid -- every coordinate an exact multiple of 1.27mm (KiCad's schematic
# connection grid), same GRID() helper and reasoning as every earlier generator's own.
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


SAT_DX = GRID(38.1)   # satellite horizontal offset from its own stage anchor
SAT_DY = GRID(20.32)  # satellite vertical offset (row spacing for stacked satellites)

# Four columns, two vertical tiers per column -- chosen to keep this sheet's overall
# extent within a single A0 page (1189x841mm) despite the part count, rather than a
# strict one-column-per-stage layout that would run well past any standard page width.
X_C1 = GRID(80)     # Step 1: three LTC1966 channels (own column, 3 rows). NOT 40 --
# a first draft at X=40 put the -SAT_DX satellite column (Cc, R_bias1/2, C_bias) at
# X=1.9mm, and Device:C's own body graphic extends ~2.7mm further left of its own
# placement anchor, landing part of the capacitor body at a NEGATIVE schematic X --
# off the left edge of the page. Confirmed by this file's own collision-check script
# (see task-6-report.md) directly against every placed symbol's real lib_symbols
# bounding box, not eyeballed. X=80 clears it with >39mm margin.
X_C2 = GRID(320)    # Step 2 (upper tier) + Stage 3a (lower tier)
X_C3 = GRID(680)    # Stage 3b (upper tier) + Stage 4a (lower tier)
X_C4 = GRID(960)    # Stage 4b + BNC

Y_X, Y_Y, Y_Z = GRID(35), GRID(260), GRID(485)   # Step 1's three axis rows

Y_UPPER = GRID(35)    # upper tier (Step 2, Stage 3b, Stage 4b)
Y_LOWER = GRID(340)   # lower tier (Stage 3a, Stage 4a)

X_SUMV = GRID(X_C2 + 3 * SAT_DX)  # Step 2's 4th channel (SUMV buffer) sits further right
# within the same column-2 upper tier, clear of the three max-diode channels' own
# satellite reach.

X_NOTE_A, X_NOTE_B = GRID(150), GRID(550)  # Sch.text() has no justify option -- these
# are CENTRE points (kicad_sch.py's own default, same gotcha gen_shook_power.py's own
# docstring names). This sheet's own longest note line is ~75 characters, ~140-150mm
# wide at 1.27mm font (matching gen_shook_power.py's own "~80 characters, roughly
# 150-160mm wide" figure for the same font size) -- X=150 keeps even that line's own
# left edge on-page with margin, where an earlier draft at X=40 would have run it well
# into negative X (the same off-page-text failure mode gen_shook_power.py's own
# docstring already names, here avoided up front rather than found by rendering).
X_NOTE_C = GRID(950)  # THIRD note column, added 2026-08-15 for the new FS-gain-jumper
# note (lines_fsjumper) and lines_solder (relocated here from column A). Needed because
# column A's own height, with lines_calib's corrected wording (+6 lines) AND a ~24-line
# fsjumper block simply appended, would run to ~837mm on this A0 page's own 841mm height
# -- under 4mm of margin, confirmed by hand before this was ever rendered (see
# task-6-report.md's fix-round entry). X=950 clears column B's own widest line (X=550,
# +-75mm half-width -> right edge ~625mm) with a large margin, and its own right edge
# (~1025mm) stays well inside the page's 1189mm width. Column C's own text starts at the
# same Y_NOTE0 the other two columns use -- safe because every placed COMPONENT on this
# sheet stays at Y<=~530mm (per the original collision check), well clear of Y_NOTE0=620.
Y_NOTE0 = GRID(620)
NOTE_DY = GRID(3.81)

# A0 page, and the margin this sheet's note columns have to live inside. Both figures are
# the page's real dimensions (the sheet renders with paper="A0"), not a convention.
PAGE_H_MM, PAGE_W_MM = 841.0, 1189.0
NOTE_BOTTOM_MARGIN_MM = 5.0  # keep the last line of text off the page edge itself


def _assert_notes_fit_the_page(*columns) -> None:
    """Fail the build if any note column runs off the bottom of the A0 page.

    X_NOTE_C's own comment records that this was previously "confirmed by hand before this
    was ever rendered" -- which was true, and which is exactly the kind of check that stops
    being true the next time someone adds three lines to a note block. Column A is the one
    that has grown twice already. Computing it costs nothing and removes the need to
    remember.

    Note that OVERFLOW HERE IS SILENT IN EVERY OTHER CHECK: `kicad-cli sch erc` does not
    care where text sits, the netlist does not contain annotation text at all, and the
    contract tests read nets rather than graphics. An off-page note is only ever found by
    a human opening the sheet -- and the whole point of these notes is to be read by
    whoever routes or reworks the board, so losing one silently is a real cost.
    """
    limit = PAGE_H_MM - NOTE_BOTTOM_MARGIN_MM
    for name, x_col, blocks in columns:
        n_lines = sum(len(b) for b in blocks)
        # last line sits at Y_NOTE0 + (lines + gaps - 1)*NOTE_DY; one gap per block, and
        # the final block's trailing gap holds no text.
        bottom = Y_NOTE0 + (n_lines + len(blocks) - 2) * NOTE_DY
        assert bottom <= limit, (
            f"note column {name} (x={x_col}) runs to y={bottom:.2f}mm on an "
            f"{PAGE_H_MM:.0f}mm A0 page -- {bottom - limit:.2f}mm past the "
            f"{NOTE_BOTTOM_MARGIN_MM}mm bottom margin. Move a block to another column "
            f"(that is what column C exists for) or shorten it; do not just let it run "
            f"off the page, because nothing else in this project would tell you."
        )


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", extra_props=None,
            ref=None):
    """Place a 2-pin part between two labeled nets -- local copy of the same helper
    every earlier generator in this project carries (kicad_sch.py is this project's
    shared machinery, not something to import a helper out of).

    `ref`, when given, is used as-is instead of the next counter value: only for
    REROUTE_ADDED_REFS (the 2026-12-08 layout review), the parts added after the BOM lock.

    TASK 9 (BOM lock): every Device:R placed through this helper gets a structured
    "Tolerance" property of "1%" by default -- this sheet's own module docstring tags
    almost every resistor value "(E96)" (Ra/Rb, Rf_a, R_gtrim_fixed, R_fs, the pedestal
    divider, the output-filter R1/R2, the SUMV gain resistors...), matching this
    project's project-wide 1% resistor discipline. A caller-supplied
    `extra_props["Tolerance"]` overrides this (no call site on this sheet does).
    DELIBERATELY EXCLUDED: RV1 (Device:R_Potentiometer_Trim), placed directly via
    sch.place() below, not through this helper (it has 3 pins) -- its own
    manufacturing tolerance does not matter, since Task 14 Step 2 trims it empirically
    to the correct gain at bring-up; giving it a numeric "Tolerance" here would assert
    a spec that has no bearing on the circuit. Film capacitor tolerance (5%) is carried
    separately, via FILM_DIELECTRIC below, since it applies to Device:C, not Device:R.
    """
    if libname == "Device" and symname == "R":
        extra_props = {"Tolerance": "1%", **(extra_props or {})}
    if ref is None:
        ref = sch.next_ref(ref_prefix)
    else:
        assert ref in REROUTE_ADDED_REFS, f"{ref}: an explicit reference must be a post-lock one"
        assert ref not in sch.footprints, f"{ref} is already placed on this sheet"
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, extra_props=extra_props)
    x1, y1 = pin_pos(x, y, pins["1"])
    sch.label(net1, x1, y1)
    x2, y2 = pin_pos(x, y, pins["2"])
    sch.label(net2, x2, y2)
    return ref


# TASK 9 (BOM lock): "Tolerance" is a structured property, not just prose in "Dielectric" --
# same reasoning as gen_shook_frontend.py's own FILM_DIELECTRIC. Set to 5%: task-6-brief.md
# and this sheet's own module docstring do not separately restate a percentage for the
# averaging-capacitor bank the way task-5-brief.md's own text states "5% film capacitors"
# for the high-pass stage -- this value is carried over BY ANALOGY to that sibling ruling
# (same physical part class -- WIMA MKS2-class film, same "must match across all three
# axes" role this design keeps flagging for the averaging bank specifically), not
# independently re-sourced from a brief that is silent on the number. Flagged here, in
# task-9-report.md, and in hardware/shook/design-review.md rather than asserted as an
# equally-sourced fact: if this needs a different (or explicitly stated) percentage, it is
# a one-line change, isolated to this dict.
#
# Fab-prep Task 7 final review (2026-12-07): the Dielectric text now names the fitted part, as
# HOLD_C_PROPS (the swap marker's hold capacitor) already does. Since fab-prep Task 5b the
# averaging capacitors are TDK B32529D0225J000 (PET, 5 %, FOOTPRINT_C_AVE; parts-map.csv), not
# a WIMA MKS2-class part. The dict is still attached by function: _place_rms_axis()'s c_ave.
FILM_DIELECTRIC = {
    "Dielectric": "Film (PET, TDK B32529) -- NOT ceramic, see sheet note AVERAGING "
    "CAPACITOR BANK",
    "Tolerance": "5%",
}


# ---------------------------------------------------------------------------
# Step 1: three true-RMS-to-DC channels
# ---------------------------------------------------------------------------
def _place_rms_axis(sch, refs, axis: str, x: float, y: float, hp_net: str) -> str:
    """One axis's own LTC1966 channel: AC-coupled/midsupply-biased input, single-supply
    wiring, solder-selectable averaging capacitor. See module docstring, "STEP 1".
    Returns the axis's own RMS_<axis> net name.
    """
    rms_net = f"RMS_{axis}"
    bias_net = f"BIAS_{axis}"
    in_net = f"RMSIN_{axis}"  # node between Cc and LTC1966's own IN1 pin

    # Input coupling cap (Figure 9b): HP_x --Cc--> IN1.
    cc = two_pin(sch, "Device", "C", "C", "0.1uF", x - SAT_DX, y - SAT_DY, hp_net, in_net, footprint=FOOTPRINT_C_SMALL)

    # Midsupply bias divider for IN2 (Figure 9b's own literal 100k/100k), bypassed.
    r_b1 = two_pin(sch, "Device", "R", "R", "100k", x - SAT_DX, y, "+5V5", bias_net, footprint=FOOTPRINT_R)
    r_b2 = two_pin(sch, "Device", "R", "R", "100k", x - SAT_DX, y + SAT_DY, bias_net, "AGND", footprint=FOOTPRINT_R)
    c_b = two_pin(sch, "Device", "C", "C", "0.1uF", x - SAT_DX, y + 2 * SAT_DY, bias_net, "AGND", footprint=FOOTPRINT_C_SMALL)

    # LTC1966 itself.
    u_ref = sch.next_ref("U")
    # OPEN QUESTION (task-6-report.md): commercial-grade LTC1966CMS8#PBF is recorded below
    # per the brief. Industrial-grade LTC1966IMS8#PBF was also verified Active (0 at DigiKey,
    # 29 at Newark, 179 at LCSC) -- a temperature-range decision for whoever signs the design
    # review, not an availability one, and not resolved here.
    u_pins = sch.place(
        "Analog", "LTC1966", u_ref, "LTC1966", x, y, footprint=FOOTPRINT_LTC1966,
        extra_props={"MPN": "LTC1966CMS8#PBF", "Manufacturer": "Analog Devices"},
    )
    u_map = {
        "1": "AGND", "2": in_net, "3": bias_net, "4": "AGND",
        "5": rms_net, "6": "AGND", "7": "+5V5", "8": "AGND",
    }
    for num, net in u_map.items():
        px, py = pin_pos(x, y, u_pins[num])
        sch.label(net, px, py)

    # Averaging capacitor -- solder-select bank position, default 2.2uF/200ms (module
    # docstring, "AVERAGING CAPACITOR BANK"). Between VOUT(5)=RMS_x and OUT RTN(6)=AGND.
    c_ave = two_pin(sch, "Device", "C", "C", "2.2uF", x + SAT_DX, y, rms_net, "AGND", footprint=FOOTPRINT_C_AVE, extra_props=FILM_DIELECTRIC)

    # Single-supply VDD-GND bypass (datasheet p.16, verbatim value).
    c_byp = two_pin(sch, "Device", "C", "C", "0.01uF", x + SAT_DX, y + SAT_DY, "+5V5", "AGND", footprint=FOOTPRINT_C_SMALL)

    refs.setdefault("ltc", []).append(u_ref)
    refs.setdefault("axis_c", []).extend([cc, c_b, c_ave, c_byp])
    refs.setdefault("axis_r", []).extend([r_b1, r_b2])
    return rms_net


# ---------------------------------------------------------------------------
# Step 2: precision max + SUMV buffer (one quad op-amp, U_MAX)
# ---------------------------------------------------------------------------
def _place_precision_max(sch, refs, x: float, y_upper: float):
    """Step 2: precision max of RMS_X/Y/Z -> MAXV, and the 4th channel's own
    RMS_X+RMS_Y+RMS_Z -> SUMV. See module docstring, "STEP 2"."""
    u_max = sch.next_ref("U")
    refs["u_max"] = u_max

    axes = ["X", "Y", "Z"]
    rows = [y_upper, y_upper + 2 * SAT_DY, y_upper + 4 * SAT_DY]
    in_pin = {1: "3", 2: "5", 3: "10"}
    out_pin = {1: "1", 2: "7", 3: "8"}
    fb_pin = {1: "2", 2: "6", 3: "9"}

    diode_refs = []
    for unit, axis, yrow in zip((1, 2, 3), axes, rows):
        u_pins = sch.place(
            "Amplifier_Operational", "MCP6004", u_max, "MCP6004-I/SL", x, yrow, unit=unit,
            footprint=FOOTPRINT_SOIC14,
            extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
        )
        px, py = pin_pos(x, yrow, u_pins[in_pin[unit]])
        sch.label(f"RMS_{axis}", px, py)
        px, py = pin_pos(x, yrow, u_pins[fb_pin[unit]])
        sch.label("MAXV", px, py)
        maxd_net = f"MAXD_{axis}"
        px, py = pin_pos(x, yrow, u_pins[out_pin[unit]])
        sch.label(maxd_net, px, py)

        d_ref = sch.next_ref("D")
        d_pins = sch.place(
            "Diode", "1N4148", d_ref, "1N4148W-7-F", x + SAT_DX, yrow,
            footprint="Diode_SMD:D_SOD-123",
            extra_props={"MPN": "1N4148W-7-F", "Manufacturer": "Diodes Incorporated"},
        )
        ax, ay = pin_pos(x + SAT_DX, yrow, d_pins["2"])  # A (anode) -- op-amp output side
        sch.label(maxd_net, ax, ay)
        kx, ky = pin_pos(x + SAT_DX, yrow, d_pins["1"])  # K (cathode) -- MAXV side
        sch.label("MAXV", kx, ky)
        diode_refs.append(d_ref)
    refs["max_d"] = diode_refs

    # R_bleed: MAXV's own discharge path (module docstring -- required for dynamics,
    # not DC accuracy).
    r_bleed = two_pin(sch, "Device", "R", "R", "100k", x + SAT_DX, y_upper + 5 * SAT_DY, "MAXV", "AGND", footprint=FOOTPRINT_R)
    refs["r_bleed"] = r_bleed

    # Power (unit 5) + bypass, at the bottom of this sub-column.
    y_pwr = y_upper + 6 * SAT_DY
    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_max, "MCP6004-I/SL", x, y_pwr, unit=5,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y_pwr, u_pins["4"])
    sch.label("+5V5", px, py)
    px, py = pin_pos(x, y_pwr, u_pins["11"])
    sch.label("AGND", px, py)
    c_byp = two_pin(sch, "Device", "C", "C", "0.1uF", x + SAT_DX, y_pwr, "+5V5", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["max_byp_c"] = c_byp

    # SUMV buffer (unit 4), its own sub-position to the right (module docstring).
    x_sumv = X_SUMV
    y_sumv = y_upper + 2 * SAT_DY
    r_sum = []
    for i, axis in enumerate(axes):
        yy = y_sumv + (i - 1) * SAT_DY
        # R_sum 2.00M (200k until 2026-12-08): module docstring, STEP 2, "F2".
        r = two_pin(sch, "Device", "R", "R", "2.00M", x_sumv - SAT_DX, yy, f"RMS_{axis}", "SUMV_AVG", footprint=FOOTPRINT_R)
        r_sum.append(r)
    refs["r_sum"] = r_sum

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_max, "MCP6004-I/SL", x_sumv, y_sumv, unit=4,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x_sumv, y_sumv, u_pins["12"])  # +in
    sch.label("SUMV_AVG", px, py)
    px, py = pin_pos(x_sumv, y_sumv, u_pins["13"])  # -in
    sch.label("SUMV_FB", px, py)
    px, py = pin_pos(x_sumv, y_sumv, u_pins["14"])  # out
    sch.label("SUMV", px, py)

    rf_sum = two_pin(sch, "Device", "R", "R", "20.0k", x_sumv + SAT_DX, y_sumv - SAT_DY, "SUMV_FB", "SUMV", footprint=FOOTPRINT_R)
    rg_sum = two_pin(sch, "Device", "R", "R", "10.0k", x_sumv + SAT_DX, y_sumv + SAT_DY, "SUMV_FB", "AGND", footprint=FOOTPRINT_R)
    refs["sumv_gain_r"] = [rf_sum, rg_sum]


# ---------------------------------------------------------------------------
# Stage 3a: combiner + trimmed gain G -> COMB (unit 1 of U_SUM)
# ---------------------------------------------------------------------------
def _place_combiner_gain(sch, refs, x: float, y: float, u_sum: str):
    r_a = two_pin(sch, "Device", "R", "R", "100k", x - SAT_DX, y - SAT_DY, "MAXV", "COMB_AVG", footprint=FOOTPRINT_R)
    r_b = two_pin(sch, "Device", "R", "R", "140k", x - SAT_DX, y + SAT_DY, "SUMV", "COMB_AVG", footprint=FOOTPRINT_R)

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_sum, "MCP6004-I/SL", x, y, unit=1,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y, u_pins["3"])   # +in
    sch.label("COMB_AVG", px, py)
    px, py = pin_pos(x, y, u_pins["2"])   # -in
    sch.label("GTRIM_FB", px, py)
    px, py = pin_pos(x, y, u_pins["1"])   # out
    sch.label("COMB", px, py)

    # Rf_a 121k (100k until 2026-12-08): module docstring, STEP 3, "F1".
    rf_a = two_pin(sch, "Device", "R", "R", "121k", x + SAT_DX, y - SAT_DY, "GTRIM_FB", "COMB", footprint=FOOTPRINT_R)
    r_gtrim_fixed = two_pin(sch, "Device", "R", "R", "8.06k", x + SAT_DX, y, "GTRIM_FB", "GTRIM_MID", footprint=FOOTPRINT_R)

    # Trim pot as a bounded rheostat: pins 1+2 shorted (both -> GTRIM_MID), pin 3 -> AGND.
    # Pin 2 is the WIPER -- confirmed against the stock Device:R_Potentiometer_Trim
    # symbol's own Sim.Pins property ("1=r0 2=wiper 3=r1"), not assumed from the pin
    # numbering alone. Shorting the wiper (2) to one end of the track (1) is the
    # textbook FAIL-SAFE rheostat: the 2-terminal resistance (GTRIM_MID to AGND) sweeps
    # the full 0..5.00k range monotonically as the wiper travels from the r0 end to the
    # r1 end, and if the wiper ever loses contact (a real trim-pot wear failure mode),
    # pin 1's own hard connection to r0 still carries current through the WHOLE track to
    # pin 3 -- a bounded, known resistance, not an open circuit that could let GTRIM_MID
    # float.
    rv_ref = sch.next_ref("RV")
    rv_pins = sch.place(
        "Device", "R_Potentiometer_Trim", rv_ref, "5.00k", x + SAT_DX, y + SAT_DY,
        footprint=FOOTPRINT_TRIMPOT,
        extra_props={"MPN": "3296W-1-502LF", "Manufacturer": "Bourns"},
    )
    px, py = pin_pos(x + SAT_DX, y + SAT_DY, rv_pins["1"])
    sch.label("GTRIM_MID", px, py)
    px, py = pin_pos(x + SAT_DX, y + SAT_DY, rv_pins["2"])
    sch.label("GTRIM_MID", px, py)
    px, py = pin_pos(x + SAT_DX, y + SAT_DY, rv_pins["3"])
    sch.label("AGND", px, py)

    # FULL-SCALE GAIN JUMPER (JP2, 1.0g default / 0.25g alt) -- added fix round 1, see
    # module docstring "FULL-SCALE GAIN JUMPER" for the complete derivation. Confined
    # entirely to THIS function (Stage 3a): touches only the Rg_a branch (GTRIM_FB to
    # AGND) that RV1 already lives on. Ra, Rb, Rf_a above, and all of Stage 3b
    # (_place_pedestal_adder(), the 0.250V pedestal -- a separate function, untouched by
    # this change) are unaffected by construction.
    r_fs = two_pin(sch, "Device", "R", "R", "3.01k", x + 2 * SAT_DX, y - SAT_DY, "GTRIM_FB", "GTRIM_FS_COM", footprint=FOOTPRINT_R)

    jp_ref = sch.next_ref("JP")
    jp_pins = sch.place(
        "Jumper", "Jumper_3_Bridged12", jp_ref, "FS select (1.0g default, 0.25g alt)",
        x + 2 * SAT_DX, y + SAT_DY, footprint=FOOTPRINT_JUMPER3,
        extra_props={"MPN": "61300311121", "Manufacturer": "Würth"},
    )
    # Default (pins 1-2 bridged, as drawn): pin "A"(1) -> GTRIM_FB, the SAME net R_fs's
    # own near end sits on. With the default bridge in place, R_fs's far end (reached via
    # the jumper's common "C"/pin2) ties back to GTRIM_FB too -- both of R_fs's terminals
    # on the same net, no potential difference, no current: R_fs is electrically inert
    # and Rg_a is exactly R_gtrim_fixed+RV1, bit-for-bit unchanged from the pre-jumper
    # design. Alt (shunt moved to bridge pins 2-3): pin "B"(3) -> AGND instead, placing
    # R_fs in PARALLEL with the existing (R_gtrim_fixed+RV1) network -- Rg_a drops, G'
    # rises ~4x (50.46x..56.21x vs the default 10.26x..16.01x -- module docstring has the
    # full derivation). Same three-separate-schematic-nets pattern Task 5's own RANGE
    # jumper already establishes (ERC-clean there); GTRIM_FS_COM is a clean 2-pin net.
    jp_map = {"1": "GTRIM_FB", "2": "GTRIM_FS_COM", "3": "AGND"}
    for num, net in jp_map.items():
        px, py = pin_pos(x + 2 * SAT_DX, y + SAT_DY, jp_pins[num])
        sch.label(net, px, py)

    refs["comb_r"] = [r_a, r_b, rf_a, r_gtrim_fixed]
    refs["rv_gain"] = rv_ref
    refs["r_fs"] = r_fs
    refs["jp_fs"] = jp_ref


# ---------------------------------------------------------------------------
# Stage 3b: fixed pedestal add -> OUT_SUM (unit 2 of U_SUM)
# ---------------------------------------------------------------------------
def _place_pedestal_adder(sch, refs, x: float, y: float, u_sum: str):
    # PEDREF divider off +3V0REF (0.250V nominal, module docstring).
    r_pedhi = two_pin(sch, "Device", "R", "R", "11.0k", x - 2 * SAT_DX, y - SAT_DY, "+3V0REF", "PEDREF", footprint=FOOTPRINT_R)
    r_pedlo = two_pin(sch, "Device", "R", "R", "1.0k", x - 2 * SAT_DX, y + SAT_DY, "PEDREF", "AGND", footprint=FOOTPRINT_R)

    rc = two_pin(sch, "Device", "R", "R", "1.0M", x - SAT_DX, y - SAT_DY, "COMB", "OUTSUM_AVG", footprint=FOOTPRINT_R)
    rd = two_pin(sch, "Device", "R", "R", "1.0M", x - SAT_DX, y + SAT_DY, "PEDREF", "OUTSUM_AVG", footprint=FOOTPRINT_R)

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_sum, "MCP6004-I/SL", x, y, unit=2,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y, u_pins["5"])   # +in
    sch.label("OUTSUM_AVG", px, py)
    px, py = pin_pos(x, y, u_pins["6"])   # -in
    sch.label("PEDFB", px, py)
    px, py = pin_pos(x, y, u_pins["7"])   # out
    sch.label("OUT_SUM", px, py)

    rf_b = two_pin(sch, "Device", "R", "R", "100k", x + SAT_DX, y - SAT_DY, "PEDFB", "OUT_SUM", footprint=FOOTPRINT_R)
    rg_b = two_pin(sch, "Device", "R", "R", "100k", x + SAT_DX, y + SAT_DY, "PEDFB", "AGND", footprint=FOOTPRINT_R)

    refs["ped_r"] = [r_pedhi, r_pedlo, rc, rd, rf_b, rg_b]


# ---------------------------------------------------------------------------
# Stage 4a: 2-pole ~10Hz Sallen-Key low-pass -> OUT_FILT (unit 3 of U_SUM)
# ---------------------------------------------------------------------------
def _place_output_filter(sch, refs, x: float, y: float, u_sum: str):
    r1 = two_pin(sch, "Device", "R", "R", "158k", x - SAT_DX, y - SAT_DY, "OUT_SUM", "LPF_A", footprint=FOOTPRINT_R)
    r2 = two_pin(sch, "Device", "R", "R", "158k", x + SAT_DX, y - SAT_DY, "LPF_A", "LPF_B", footprint=FOOTPRINT_R)
    c1 = two_pin(sch, "Device", "C", "C", "0.1uF", x - SAT_DX, y + SAT_DY, "LPF_A", "OUT_FILT", footprint=FOOTPRINT_C_SMALL)
    c2 = two_pin(sch, "Device", "C", "C", "0.1uF", x + SAT_DX, y + SAT_DY, "LPF_B", "AGND", footprint=FOOTPRINT_C_SMALL)

    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_sum, "MCP6004-I/SL", x, y, unit=3,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y, u_pins["10"])  # +in
    sch.label("LPF_B", px, py)
    px, py = pin_pos(x, y, u_pins["9"])   # -in
    sch.label("OUT_FILT", px, py)
    px, py = pin_pos(x, y, u_pins["8"])   # out
    sch.label("OUT_FILT", px, py)

    refs["lpf"] = [r1, r2, c1, c2]


# ---------------------------------------------------------------------------
# Stage 4b: buffer, 100R series, BAT54S clamp, BNC (unit 4 + unit 5 of U_SUM)
# ---------------------------------------------------------------------------
def _place_output_buffer(sch, refs, x: float, y_upper: float, u_sum: str):
    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_sum, "MCP6004-I/SL", x, y_upper, unit=4,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y_upper, u_pins["12"])  # +in -- BUF_IN, the swap marker's SPDT
    sch.label("BUF_IN", px, py)  # common (see _place_swap_marker); OUT_FILT reaches it
    # through the switch's normally-closed throw, MARK_V through its normally-open one.
    px, py = pin_pos(x, y_upper, u_pins["13"])  # -in
    sch.label("BUF_OUT", px, py)
    px, py = pin_pos(x, y_upper, u_pins["14"])  # out
    sch.label("BUF_OUT", px, py)

    r_series = two_pin(sch, "Device", "R", "R", "100", x + SAT_DX, y_upper, "BUF_OUT", "OUT_PROT", footprint=FOOTPRINT_R)

    # RF INGRESS AT THE OUTPUT (spec Sec.4.3). The ferrite and the 1nF sit OUTSIDE
    # the 100ohm, so the published output impedance (interface-note.md: "100 ohm
    # series, with clamp diodes to the rails at the connector") is unchanged and the
    # buffer still sees a resistor between itself and every capacitance -- which is
    # what keeps it stable into the new shunt without touching compensation.
    #
    # 1nF against the existing 100ohm puts the corner at
    #     f = 1 / (2*pi * 100ohm * 1nF) = 1.59MHz
    # five decades above the ~10Hz output bandwidth: invisible to the signal,
    # effective against RF arriving on the cable. The shunt returns to AGND, which
    # is floating, so it creates no path to the rig.
    #
    # The ferrite's DCR lands on the published 100ohm. CORRECTED (Task 7, wording fixed
    # again in fix round 1 -- the first correction was itself wrong): <= 0.5ohm does NOT
    # "stay inside the +-1ohm the resistor's own 1% tolerance already carries" -- a 1%
    # 100ohm part spans 99-101ohm on its own, and adding a fixed 0.5ohm in series shifts
    # the worst case to 101.5ohm, outside that band, not inside it. The first fix's own
    # replacement claim, that 0.5ohm is "half the WIDTH" of the 1% band, was ALSO wrong:
    # the +-1% band is 2ohm wide (99 to 101), so 0.5ohm is a quarter of that width, not
    # half. The exactly true statement: 0.5ohm is 0.5% of 100ohm, HALF of the resistor's
    # own 1% tolerance FIGURE (0.5% vs 1%) -- not half the band's width, and, as already
    # stated above, not absorbed by the band either. The enforced limit is the DCR_max
    # below, unaffected by either wording error.
    #
    # MPN (Task 7): Wurth Elektronik 742792040, WE-CBF SMT EMI Suppression Ferrite
    # Bead, 0805. Verified against the manufacturer's own datasheet ("WE-CBF SMT EMI
    # Suppression Ferrite Bead", order code 742792040, Rev 003.010, dated 2020-09-30,
    # retrieved via DigiKey this session and read in full, not the search-result
    # summary field), Electrical Properties table: Impedance @ 100MHz = 600ohm +-25%,
    # DC Resistance R_DC @ 20C = 0.15ohm max -- comfortably inside the <=0.5ohm limit
    # above. Rated Current 1500mA (dT=20K) / 2000mA (dT=40K), far past anything this
    # signal-level output stage draws. AEC-Q200 Grade 1, Active, 353,205 in stock at
    # DigiKey 2026-09-12.
    fb_out = two_pin(sch, "Device", "FerriteBead", "FB", "600R@100MHz",
                     x + SAT_DX, y_upper + SAT_DY, "OUT_PROT", "SHOOK_OUT",
                     footprint=FOOTPRINT_FB,
                     extra_props={"DCR_max": "0.5ohm", "MPN": "742792040",
                                  "Manufacturer": "Wurth Elektronik"})
    c_out_rf = two_pin(sch, "Device", "C", "C", "1nF",
                       x + 2 * SAT_DX, y_upper + SAT_DY, "SHOOK_OUT", "AGND",
                       footprint=FOOTPRINT_C_SMALL, extra_props={"Voltage": "50V", "Tolerance": "5%",
                                                                 "Dielectric": "C0G"})

    d_ref = sch.next_ref("D")
    d_pins = sch.place(
        "Diode", "BAT54S", d_ref, "BAT54S-7-F", x + 2 * SAT_DX, y_upper,
        footprint=FOOTPRINT_SOT23,
        extra_props={"MPN": "BAT54S-7-F", "Manufacturer": "Diodes Incorporated"},
    )
    ax, ay = pin_pos(x + 2 * SAT_DX, y_upper, d_pins["1"])  # A -- low rail
    sch.label("AGND", ax, ay)
    kx, ky = pin_pos(x + 2 * SAT_DX, y_upper, d_pins["2"])  # K -- high rail
    sch.label("+5V5", kx, ky)
    cx, cy = pin_pos(x + 2 * SAT_DX, y_upper, d_pins["3"])  # COM -- signal
    sch.label("SHOOK_OUT", cx, cy)

    j_ref = sch.next_ref("J")
    j_pins = sch.place(
        "Connector", "Conn_Coaxial", j_ref, "SHOOK_OUT (BNC)",
        x + 3 * SAT_DX, y_upper,
        footprint=FOOTPRINT_BNC,
        extra_props={"MPN": "112404", "Manufacturer": "Amphenol RF"},
    )
    ix, iy = pin_pos(x + 3 * SAT_DX, y_upper, j_pins["1"])  # In -- center signal
    sch.label("SHOOK_OUT", ix, iy)
    ex, ey = pin_pos(x + 3 * SAT_DX, y_upper, j_pins["2"])  # Ext -- shield
    sch.label("AGND", ex, ey)

    # SHIELD BOND PAD (spec Sec.4.1, promoting Sec.7.4 from prose to a board feature).
    # The copper-foil liner's ONE soldered tab lands here. Placed in this generator,
    # beside J3, because Sec.4.1 requires it co-located with the BNC shell bond: the
    # BNC shell is already the other conductor tied to AGND, and a tie point anywhere
    # else makes the liner a SECOND ground reference instead of an extension of the
    # first. Phase 3 honours the co-location at placement (floorplan.md).
    tp_ref = sch.next_ref("TP")
    tp_pins = sch.place(
        "Connector", "TestPoint", tp_ref, "SHIELD tie (foil liner)",
        x + 3 * SAT_DX, y_upper + SAT_DY,
        footprint="TestPoint:TestPoint_Pad_D2.5mm",
    )
    sx, sy = pin_pos(x + 3 * SAT_DX, y_upper + SAT_DY, tp_pins["1"])
    sch.label("AGND", sx, sy)
    refs["tp_shield"] = tp_ref

    # Power (unit 5) + bypass for U_SUM, its own row below the buffer.
    y_pwr = y_upper + 2 * SAT_DY
    u_pins = sch.place(
        "Amplifier_Operational", "MCP6004", u_sum, "MCP6004-I/SL", x, y_pwr, unit=5,
        footprint=FOOTPRINT_SOIC14,
        extra_props={"MPN": "MCP6004-I/SL", "Manufacturer": "Microchip"},
    )
    px, py = pin_pos(x, y_pwr, u_pins["4"])
    sch.label("+5V5", px, py)
    px, py = pin_pos(x, y_pwr, u_pins["11"])
    sch.label("AGND", px, py)
    c_byp = two_pin(sch, "Device", "C", "C", "0.1uF", x + SAT_DX, y_pwr, "+5V5", "AGND", footprint=FOOTPRINT_C_SMALL)

    refs["r_series"] = r_series
    refs["fb_out"] = fb_out
    refs["c_out_rf"] = c_out_rf
    refs["d_clamp"] = d_ref
    refs["j_bnc"] = j_ref
    refs["sum_byp_c"] = c_byp


# ---------------------------------------------------------------------------
# Swap marker (spec 2026-12-06 Sec.6; plan Task 4): one TLV7032 (two comparators), the hold
# timer, and a TS12A12511 SPDT ahead of the output buffer. Every value and part is
# npf_budget's -- this function only wires the circuit that module models and tests.
# ---------------------------------------------------------------------------
FOOTPRINT_VSSOP8 = B.PARTS["marker_comparator"].footprint
FOOTPRINT_SOT23_8 = B.PARTS["marker_switch"].footprint
FOOTPRINT_HOLD_D = B.PARTS["hold_diode"].footprint
#: HOLD_C, npf_budget's 2.2 uF 63 VDC film, tolerance +/-5 %. Until fab-prep Task 5b it was
#: WIMA MKS2C042201K00JSSD (MKS 2 General Data, 63 VDC, 2.2 uF: W 7.2 x H 13 x L 7.2 mm,
#: PCM 5). Owner decision 2026-12-07, "TDK 5 %, widen footprint": TDK B32529D0225J000 -- TDK
#: B3252* data sheet, June 2026: p.6, 63 V DC, 2.2 uF, w x h x l 7.8 x 13.0 x 7.8 mm max,
#: lead spacing 5 mm, code J = +/-5 %, 000 = untaped; p.19, tau = CR x Rins >= 1250 s
#: (CR > 0.33 uF, VR <= 100 V DC, minimum as-delivered), the figure the hold budget uses;
#: p.2, dielectric polyethylene terephthalate (PET). The same part, and so the same footprint,
#: as the averaging capacitor's FOOTPRINT_C_AVE -- NOT FOOTPRINT_C_FILM (W 4.5).
FOOTPRINT_HOLD_C = FOOTPRINT_C_AVE
HOLD_C_PROPS = {
    "MPN": "B32529D0225J000", "Manufacturer": "TDK", "Voltage": "63V",
    "Tolerance": f"{B.HOLD_C_TOL:.0%}",
    "Dielectric": "Film (PET, TDK B32529) -- NOT ceramic: its insulation resistance "
                  "(1250 s) is in the hold-time budget",
}


def _ohms(r: float) -> str:
    """KiCad value text for an E96 resistor, three significant figures -- the same formatter
    gen_shook_power.py uses for npf_budget's values ("4.22M", "576k", "1.00k")."""
    for scale, suffix in ((1e6, "M"), (1e3, "k")):
        if r >= scale:
            v = r / scale
            return (f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 100 else f"{v:.0f}") + suffix
    return f"{r:g}"


def _farads(c: float) -> str:
    assert 1e-6 <= c < 1e-3, f"{c} F: _farads() only writes uF values"
    return f"{c * 1e6:g}uF"


def _place_swap_marker(sch, refs, x: float, y: float):
    """The swap marker (module docstring NET-NAME CONTRACT; sheet note SWAP MARKER).

    Comparator A (pack present), npf_budget's inverting-with-positive-feedback form:
        INA- = PACK_SENSE (power sheet's 3.01M/1.00M tap of PACK_F)
        INA+ = PACK_REF: +3V0REF -237k- PACK_REF -174k- AGND, and 4.22M from OUTA
        OUTA = PACK_ABSENT, high while no pack is seated.
    Hold timer: PACK_ABSENT -1N4148W (A->K)- HOLD, and 576k PACK_ABSENT-HOLD in parallel;
        2.2uF film HOLD-AGND. Absent: the diode charges HOLD fast. Returned: PACK_ABSENT low,
        the diode is reverse-biased and HOLD discharges through 576k.
    Comparator B: INB+ = HOLD, INB- = HOLD_TH (+5V5 -1.00M- HOLD_TH -249k- AGND), OUTB =
        SWAP, high while HOLD is above HOLD_TH.
    Switch: TS12A12511 COM = BUF_IN, NC = OUT_FILT, NO = MARK_V, IN = SWAP; MARK_V =
        +3V0REF -23.2k- MARK_V -1.00k- AGND.
    Both ICs on +5V5/AGND, each with its own 0.1uF.
    """
    u_cmp = sch.next_ref("U")
    pins = sch.place(
        "wl-xshook", "TLV7032", u_cmp, "TLV7032", x, y, footprint=FOOTPRINT_VSSOP8,
        extra_props={"MPN": B.PARTS["marker_comparator"].mpn,
                     "Manufacturer": B.PARTS["marker_comparator"].manufacturer},
    )
    for pin, net in (("1", "PACK_ABSENT"), ("2", "PACK_SENSE"), ("3", "PACK_REF"),
                     ("4", "AGND"), ("5", "HOLD"), ("6", "HOLD_TH"), ("7", "SWAP"),
                     ("8", "+5V5")):
        sch.label(net, *pin_pos(x, y, pins[pin]))

    xl, xr, xrr = x - SAT_DX, x + SAT_DX, x + 2 * SAT_DX
    ref_hi = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_REF_R_HI), xl, y - SAT_DY,
                     "+3V0REF", "PACK_REF", footprint=FOOTPRINT_R)
    ref_lo = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_REF_R_LO), xl, y,
                     "PACK_REF", "AGND", footprint=FOOTPRINT_R)
    ref_fb = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_REF_R_FB), xl, y + SAT_DY,
                     "PACK_ABSENT", "PACK_REF", footprint=FOOTPRINT_R)

    hold_r = two_pin(sch, "Device", "R", "R", _ohms(B.HOLD_R), xr, y - SAT_DY,
                     "PACK_ABSENT", "HOLD", footprint=FOOTPRINT_R)
    d_ref = sch.next_ref("D")
    d_pins = sch.place(
        "Diode", "1N4148", d_ref, B.PARTS["hold_diode"].mpn, xr, y, footprint=FOOTPRINT_HOLD_D,
        extra_props={"MPN": B.PARTS["hold_diode"].mpn,
                     "Manufacturer": B.PARTS["hold_diode"].manufacturer},
    )
    sch.label("PACK_ABSENT", *pin_pos(xr, y, d_pins["2"]))  # A -- charges HOLD
    sch.label("HOLD", *pin_pos(xr, y, d_pins["1"]))         # K
    hold_c = two_pin(sch, "Device", "C", "C", _farads(B.HOLD_C), xr, y + SAT_DY,
                     "HOLD", "AGND", footprint=FOOTPRINT_HOLD_C, extra_props=HOLD_C_PROPS)

    th_hi = two_pin(sch, "Device", "R", "R", _ohms(B.HOLD_TH_R_HI), xrr, y - SAT_DY,
                    "+5V5", "HOLD_TH", footprint=FOOTPRINT_R)
    th_lo = two_pin(sch, "Device", "R", "R", _ohms(B.HOLD_TH_R_LO), xrr, y,
                    "HOLD_TH", "AGND", footprint=FOOTPRINT_R)
    cmp_byp = two_pin(sch, "Device", "C", "C", "0.1uF", xrr, y + SAT_DY, "+5V5", "AGND",
                      footprint=FOOTPRINT_C_SMALL)

    y_sw = y + 4 * SAT_DY
    u_sw = sch.next_ref("U")
    pins = sch.place(
        "wl-xshook", "TS12A12511", u_sw, "TS12A12511", x, y_sw, footprint=FOOTPRINT_SOT23_8,
        extra_props={"MPN": B.PARTS["marker_switch"].mpn,
                     "Manufacturer": B.PARTS["marker_switch"].manufacturer},
    )
    for pin, net in (("1", "BUF_IN"), ("2", "OUT_FILT"), ("3", "AGND"), ("4", "+5V5"),
                     ("6", "SWAP"), ("7", "AGND"), ("8", "MARK_V")):
        sch.label(net, *pin_pos(x, y_sw, pins[pin]))
    sch.no_connect(*pin_pos(x, y_sw, pins["5"]))  # "N.C. -- Not internally connected"

    mark_hi = two_pin(sch, "Device", "R", "R", _ohms(B.MARK_R_HI), xr, y_sw - SAT_DY,
                      "+3V0REF", "MARK_V", footprint=FOOTPRINT_R)
    mark_lo = two_pin(sch, "Device", "R", "R", _ohms(B.MARK_R_LO), xr, y_sw,
                      "MARK_V", "AGND", footprint=FOOTPRINT_R)
    sw_byp = two_pin(sch, "Device", "C", "C", "0.1uF", xr, y_sw + SAT_DY, "+5V5", "AGND",
                     footprint=FOOTPRINT_C_SMALL)

    refs["u_mark_cmp"] = u_cmp
    refs["u_mark_sw"] = u_sw
    refs["mark_r"] = [mark_hi, mark_lo]
    refs["mark_sense_r"] = [ref_hi, ref_lo, ref_fb]
    refs["hold_rc"] = [hold_r, hold_c]
    refs["hold_d"] = d_ref
    refs["hold_th_r"] = [th_hi, th_lo]
    refs["mark_byp_c"] = [cmp_byp, sw_byp]


# ---------------------------------------------------------------------------
# Rail-failure override (Task 5 controller ruling C1, 2026-12-06)
# ---------------------------------------------------------------------------
X_U_UV, Y_UV = GRID(1100), GRID(360)
FOOTPRINT_SOT23_5 = B.PARTS["rail_fail_comparator"].footprint
#: The divider's low leg (VBAT_UV -> AGND, RAIL_FAIL_R_LO) is 0805, not 0603. Owner decision
#: 2026-12-07 (fab-prep Task 5 fix round 1): no 1.05M 0.1 % 25 ppm/C resistor is stocked or
#: catalogued in 0603 at DigiKey, Newark or Farnell (read 2026-12-07), while the 0805 grade
#: exists (YAGEO RT0805BRD071M05L, KOA RN73R2ATTD1054B25, Stackpole RNCF0805BTE1M05; see
#: hardware/shook/fab/parts-map.csv and its evidence file). Value, tolerance and TCR are
#: unchanged; only the land pattern grows. The high leg (909k) stays 0603, where it is stocked.
FOOTPRINT_R_RAIL_LO = "Resistor_SMD:R_0805_2012Metric"


def _place_rail_fail(sch, refs):
    """The swap marker's off-switch for an exhausted holdover (npf_budget "Rail-failure
    override" has the derivation and the trip window). TLV7041 (open drain) on +5V5/AGND:
    IN+ = VBAT through 909k/1.05M (0.1 %), IN- = +3V0REF, OUT = MARK_V. While VBAT is above the
    trip (5.537-5.635 V worst case with the REF30E's figures, fab-prep Task 5 fix round 1;
    5.597 V nominal) the output is off and the marker untouched;
    below it the output sinks and pulls MARK_V -- the marker level -- to AGND, so an exhausted
    holdover reads dead (~0 V) instead of "swapping". In normal operation MARK_V is not on the
    output at all (the SPDT's NO throw is open), so nothing here adds error to the normal
    signal. Below VS 1.6 V the comparator's power-on reset leaves the output high-impedance
    (SLVSE13J §6.4): the override lets go only once +5V5 itself has collapsed.
    Placed LAST on this sheet so no existing designator moves. Stock KiCad
    Comparator:TLV7041DBV (extends MCP6566): pin numbers are SLVSE13J Table 4-1's SOT-23
    column -- OUT 1, V- 2, IN+ 3, IN- 4, V+ 5.
    """
    u = sch.next_ref("U")
    pins = sch.place("Comparator", "TLV7041DBV", u, "TLV7041", X_U_UV, Y_UV,
                     footprint=FOOTPRINT_SOT23_5,
                     extra_props={"MPN": B.PARTS["rail_fail_comparator"].mpn,
                                  "Manufacturer": B.PARTS["rail_fail_comparator"].manufacturer})
    for pin, net in (("1", "MARK_V"), ("2", "AGND"), ("3", "VBAT_UV"), ("4", "+3V0REF"),
                     ("5", "+5V5")):
        sch.label(net, *pin_pos(X_U_UV, Y_UV, pins[pin]))
    tol = {"Tolerance": f"{B.RAIL_FAIL_R_TOL * 100:g}%"}
    r_hi = two_pin(sch, "Device", "R", "R", _ohms(B.RAIL_FAIL_R_HI), X_U_UV - SAT_DX, Y_UV - SAT_DY,
                   "VBAT", "VBAT_UV", footprint=FOOTPRINT_R, extra_props=tol)
    r_lo = two_pin(sch, "Device", "R", "R", _ohms(B.RAIL_FAIL_R_LO), X_U_UV - SAT_DX, Y_UV,
                   "VBAT_UV", "AGND", footprint=FOOTPRINT_R_RAIL_LO, extra_props=tol)
    c_byp = two_pin(sch, "Device", "C", "C", "0.1uF", X_U_UV + SAT_DX, Y_UV, "+5V5", "AGND",
                    footprint=FOOTPRINT_C_SMALL)
    refs["u_rail_fail"] = u
    refs["rail_fail_r"] = [r_hi, r_lo]
    refs["rail_fail_c"] = c_byp
    note = [
        "RAIL-FAILURE OVERRIDE (Task 5 ruling C1; npf_budget). TLV7041 open drain pulls",
        f"MARK_V to AGND while VBAT < {B.rail_fail_trip_v('min'):.3f}-{B.rail_fail_trip_v('max'):.3f}V "
        f"(nominal {B.rail_fail_trip_v('nom'):.3f}V; 909k/1.05M 0.1%",
        f"vs +3V0REF). +5V5 can leave its floor at VBAT {B.rail_fail_trip_floor_v():.3f}V (typ dropout),",
        f"so it acts <= {B.rail_fail_late_s():.1f}s after (C1 allows 2s); below V_min_LDO {B.v_min_ldo():.3f}V",
        "(never during a 15 s swap). An exhausted holdover reads ~0V (dead), not the",
        "marker. Normal operation: MARK_V is off the output (SPDT NO open); 100pA typ",
        "leakage into MARK_V's ~1k moves the marker ~0.1uV. Below VS 1.6V the POR leaves",
        "the output open (SLVSE13J 6.4): the override lets go only once +5V5 is gone.",
    ]
    y = Y_UV + 2 * SAT_DY
    for line in note:
        sch.text(line, X_U_UV, y)
        y += NOTE_DY


# ---------------------------------------------------------------------------
# On-sheet annotations
# ---------------------------------------------------------------------------
#: Top of the swap-marker note: below the marker block (whose lowest part, the switch's
#: bypass cap at Y_LOWER + 5*SAT_DY, reaches ~450mm) and clear of Y_NOTE0.
Y_NOTE_MARKER = GRID(470)


def _swap_marker_note() -> list[str]:
    """SWAP MARKER sheet note. Every figure is computed from npf_budget here, not typed, so
    the note cannot drift from the budget the tests hold the circuit to."""
    t15 = [B.t_hold_s(w, 15.0) for w in ("min", "nom", "max")]
    t1 = B.t_hold_s("min", 1.0)
    thev = B.MARK_R_HI * B.MARK_R_LO / (B.MARK_R_HI + B.MARK_R_LO)
    sense_low_pack = 6.0 * B.PACK_SENSE_R_LO / (B.PACK_SENSE_R_HI + B.PACK_SENSE_R_LO)
    return [
        "SWAP MARKER (spec 2026-12-06 Sec.6; every value: hardware/gen/npf_budget.py).",
        f"{B.mark_v()*1e3:.1f}mV on SHOOK_OUT while no NP-F pack is seated, and for T_hold",
        "after one is: every swap lands in the NI record, and the seating jolt never",
        "reaches wl-sync as motion. MARK_V = 23.2k/1.00k of +3V0REF.",
        "CH A, PACK PRESENT: PACK_SENSE on IN-; IN+ = PACK_REF (237k/174k of +3V0REF,",
        "4.22M positive feedback from the output). Output PACK_ABSENT is HIGH with no",
        f"pack. Trips at PACK_F {B.PACK_PRESENT_FALL_V:.3f}V falling, {B.PACK_PRESENT_RISE_V:.3f}V "
        "rising (at +5V5 max),",
        "both under a low 2S pack's 6.0V.",
        "CH B, HOLD: PACK_ABSENT charges HOLD (2.2uF film) through the 1N4148W and 576k",
        "in parallel; when the pack returns, PACK_ABSENT goes low and HOLD discharges",
        f"through 576k alone. SWAP is HIGH while HOLD > {B.HOLD_TH_RATIO:.4f} x +5V5 (1.00M/249k).",
        f"T_hold after a 15s swap: {t15[0]:.2f} / {t15[1]:.2f} / {t15[2]:.2f}s min/nom/max; "
        f"after 1s out, {t1:.2f}s min.",
        "LIMIT: T_hold does not follow the averaging bank. At the 1.02s position a",
        "jolt's tail can outlast it (spec Sec.6.1 allows documenting this).",
        f"BOUNCE: an absence shorter than {B.pack_f_fall_time_s()*1e3:.0f}ms (PACK_F's worst-case "
        "fall to the",
        "falling threshold) is never detected -- contact bounce is rejected by that.",
        "POWER-ON: NO marker with a pack seated. TLV703x POR holds both outputs LOW",
        "below VS min (SLVSE13J Sec.6.4); then PACK_SENSE (>= "
        f"{sense_low_pack:.2f}V at 6.0V) is above",
        f"PACK_REF (<= {B._pack_ref_v(B.V5V5_MAX):.2f}V), so PACK_ABSENT stays low, HOLD stays "
        "empty, SWAP",
        "stays low. Deliberate: 0.125V then means ONLY 'alive, pack being swapped';",
        "the power-on transient already reads as the existing contract describes.",
        "Switched on with NO pack (bank only), the marker shows -- correctly.",
        "OUTPUT PATH: TS12A12511 SPDT. COM = BUF_IN (the buffer's +in), NC = OUT_FILT,",
        "NO = MARK_V, IN = SWAP. The filter chain keeps running while the marker",
        "shows; only the buffer's input is switched. All on +5V5 (held up through a",
        "swap); neither IC has an oscillator or charge pump (npf_budget.NON_SWITCHING).",
        "NORMAL-OPERATION ERROR (IN low, NC on). TS12A12511 SCDS248E Sec.6.7, 5V,",
        "-40..85C: Ron 12.5 ohm max; ON and OFF leakage 50nA max each.",
        " - Ron x buffer input bias: MCP6004 IB 1pA typ, 19pA @85C, 1.1nA @125C",
        "   (DS20001733L publishes no max): 1.1nA x 12.5 ohm = 14nV.",
        " - Leakage, both channels, <= 100nA: through Ron 1.25uV; into OUT_FILT, a",
        "   unity-feedback op-amp output, Rout = Ro/(1+Aol), Aol >= 88dB. 1mV would",
        "   need Ro >= 250 Mohm -- an output that could not source the 23mA ISC",
        "   the datasheet types. TOTAL < 2uV: three decades under 1mV.",
        f"MARKER LEVEL: {B.mark_v()*1e3:.1f}mV, +-1.9% from the 1% pair (+-2.4mV), +-4.5mV "
        "buffer",
        f"Vos, 50nA x {thev:.0f}+12.5 ohm = 49uV: ~117-131mV, clear of 0V (dead) and",
        "of the 0.250V pedestal. It scales with +3V0REF exactly as the pedestal does.",
    ]


def _place_annotations(sch):
    """Sch.text() takes one line at a time (kicad_sch.py's own gotcha: a raw newline in
    a (text ...) element makes KiCad refuse to load the file), so each note is wrapped
    into short lines here, matching every earlier generator's own convention.
    """
    lines_device = [
        "THIS SHEET IS THE DEVICE. Everything else on this board supports it: power",
        "and frontend feed it, indicators has no bearing on it. The resting baseline",
        "this sheet produces is not cosmetic -- wl-sync's own breakout board runs",
        "SHOOK_OUT into a comparator whose fixed threshold gates task progression,",
        "sitting directly on top of whatever this sheet reads at rest.",
    ]
    lines_order = [
        "ORDERING CONSTRAINT -- the one thing on this sheet most likely to be",
        '"simplified" into being wrong. Averaging happens per axis, BEFORE',
        "combining. Vector RMS over a window is the L2 norm of the per-axis RMS",
        "values: a_rms = sqrt(<x^2>+<y^2>+<z^2>). RMS first, combine second.",
        "Combining first and averaging second computes a DIFFERENT quantity, not",
        "an approximation of the same one.",
    ]
    lines_combiner = [
        "COMBINER COEFFICIENTS: f = 0.544*max(Rx,Ry,Rz) + 0.385*(Rx+Ry+Rz).",
        "Approximates the L2 norm to +-7.4% (1.16:1 spread). Two cheaper",
        "alternatives are both wrong:",
        "  - A plain sum is an L1 norm, direction-dependent by 1.73:1 -- a 4.8dB",
        "    gain that depends which way the animal pushes, sitting underneath a",
        "    behavioural threshold.",
        "  - Summing the three AC signals and taking ONE RMS is worse and is a",
        "    trap: equals vector RMS only if the axes are uncorrelated. Real",
        "    chair shaking is one rigid-body motion projecting onto all three",
        "    axes with locked phase -- strongly correlated. There exist shake",
        "    directions where x+y+z partially cancels and the device reads near",
        "    zero while the chair is visibly moving.",
        "Worst case is an interior direction proportional to (a+b,b,b), not a",
        "corner -- sampling only the axis corners understates the error. A",
        "three-term max/mid/min form reaches only 1.13:1, for a second quad",
        "op-amp and three more diodes -- not worth it.",
    ]
    lines_calib = [
        "CALIBRATION CROSS-REFERENCE (spec Sec.8.1): the two-axis spin test",
        "lands the combiner at its own TWO-AXIS corner, which for the realized",
        "Ra=100k/Rb=140k is 0.9306 of a true L2 norm.",
        "CORRECTED 2026-08-15: this sheet used to say 0.929 here, and 0.929 is",
        "a DIFFERENT corner. 0.929 is a+b, which the gain trim holds fixed by",
        "construction, so it is exactly the SINGLE-axis corner and exactly the",
        "octant minimum. The two-axis corner coincides with it only for the",
        "IDEAL 0.544/0.385 (0.9291 -- 0.015% apart, invisible). The realized",
        "E96 pair separates them by 0.17%, which is small but lands squarely",
        "in the one number bring-up trims against, so it is corrected rather",
        "than rounded away. 0.17% is still two orders below the +-7.4% budget",
        "and smaller than the MCP6004 offset (1.8%) or LTC1966 matching spread",
        "(<0.5% since R_sum went to 2.00M) already accepted on this sheet.",
        "Target at 1.0g FS: 0.250V + 4.750V*0.9306 = 4.670V. Task 14 Step 2",
        "trims G to hit THIS value -- not 5.000V, and not the 4.663V this",
        "sheet used to print, which was 7.65mV low (2% of the error budget:",
        "negligible in effect, but it was this sheet's own stated rule not",
        "applied to itself). If the resistor ratios on this sheet ever move",
        "(Ra/Rb in Stage 3a), 0.9306 moves with them and 4.670V must be",
        "recomputed and re-targeted TOGETHER -- they are one derived pair, not",
        "two independent numbers. tests/test_netlist.py now asserts Ra/Rb and",
        "recomputes this target, so the pair cannot silently drift again.",
    ]
    lines_solder = [
        "AVERAGING CAPACITOR BANK (per axis): ONE film capacitor stuffed per",
        "position, not a multi-footprint DNP bank -- kicad_sch.py has no way to",
        "mark a placed part DNP that the exported netlist honours (vendored, not",
        "edited here), and three real parts in true parallel would be silently",
        "wrong regardless of which one's Value string claims to be \"the\" part.",
        "Default stuffed: 2.2uF -> tau = 187ms, NOT the 200ms the bank",
        "position is named after (tau = ZOUT*CAVE, ZOUT = 85k typ per the",
        "LTC1966 datasheet). Exact at ZOUT typ, all three positions:",
        "  0.56uF -> 47.6ms     2.2uF -> 187ms     12uF -> 1.02s",
        "The names 50ms/200ms/1s are nominal labels; the default is the",
        "worst-deviating of the three (-6.5%). AND ZOUT ITSELF IS SPEC'D",
        "75k/85k/95k min/typ/max, so the default position is really",
        "165-209ms part to part. Matching CAVE across the three axes",
        "cannot match ZOUT -- that spread is the LTC1966's, not the",
        "capacitor's, and no capacitor tolerance addresses it.",
        "To change the constant, replace CAVE on ALL THREE axes together.",
        "ALL THREE AXES MUST SWITCH TOGETHER. A per-axis mismatch here is a",
        "channel-GAIN error, not just a timing error -- Task 14's spin test",
        "surfaces it as three disagreeing readings, not as anything ERC can see.",
    ]
    lines_input = [
        "INPUT COUPLING (per axis): HP_x arrives riding on frontend's own ~1.5V",
        "VBIAS pedestal (that sheet's single-supply Sallen-Key bias point), not",
        "on AGND. DC-coupling it straight into the LTC1966 would RMS the 1.5V",
        "pedestal itself, burying the real signal. Cc (0.1uF) AC-couples IN1;",
        "IN2 is biased to a LOCAL 100k/100k midsupply reference (LTC1966",
        "datasheet Figure 9b, values verbatim) rather than reaching into",
        "frontend's own VBIAS net -- this sheet's contract only names HP_X/Y/Z.",
    ]
    lines_max = [
        "PRECISION MAX (Step 2): classic diode-OR max circuit. Each axis's own",
        "op-amp output drives a 1N4148 anode into the shared MAXV node, with",
        "MAXV fed back to that SAME op-amp's own - input -- the winning",
        "(largest) channel's loop forces MAXV to equal its own input exactly,",
        "diode drop and all, cancelled by the loop. The losing channels' own",
        "diodes sit reverse-biased, contributing nothing. R_bleed (100k) is",
        "MAXV's only discharge path -- required because a diode can source",
        "current onto MAXV but never sink it, so without a bleed path MAXV",
        "could rise to track an increasing max but never fall again.",
    ]
    lines_sumv = [
        "SUMV (Step 2, 4th channel): three 2.00M resistors from RMS_X/Y/Z meet",
        "at one high-impedance node, giving their AVERAGE (Millman's theorem --",
        "true regardless of the LTC1966's own 85k output impedance, which",
        "cancels out of the ratio when all three branches are matched). A",
        "fixed gain-of-3 stage (20.0k/10.0k) turns that average back into the",
        "true SUM: SUMV = RMS_X+RMS_Y+RMS_Z exactly, by construction.",
        "The RMS_n nodes themselves are still loaded: see F2, column C.",
    ]
    lines_twostage = [
        "WHY STEP 3 IS TWO OP-AMP STAGES, NOT ONE (deviates from the task",
        'brief\'s own "in one stage" wording -- reasoned here, not silent).',
        "A single feedback resistor applies ONE gain to every term summed",
        "through it, pedestal included. Trimming that resistor for G (spec",
        "Sec.8.1's span calibration) would ALSO scale the 0.250V pedestal --",
        "but spec Sec.8.2 checks \"pedestal at rest = 0.250V\" and \"spin test =",
        "4.670V\" as TWO INDEPENDENT criteria, both after calibration. One",
        "trim knob cannot satisfy two independently-specified targets if it",
        "moves both. Stage 3a (unit 1) combines MAXV/SUMV with the TRIMMED",
        "gain G, producing COMB -- no pedestal present, so the trim cannot",
        "disturb one. Stage 3b (unit 2) adds the FIXED 0.250V pedestal on a",
        "completely separate, untrimmed feedback path: OUT_SUM = COMB +",
        "0.250V. Together they realise exactly the formula the brief gives;",
        "only the number of op-amp channels used to do it differs from the",
        "literal wording, and only because the literal one-stage reading",
        "cannot pass the spec's own two-criterion acceptance test.",
    ]
    lines_rail = [
        "SUPPLY RAIL: both quad op-amps on this sheet (U_MAX, U_SUM) run from",
        "+5V5, not +3V0REF -- unlike frontend's own op-amp stage. SUMV can",
        "reach up to 3x a single channel's RMS value under simultaneous",
        "strong motion on all axes, and OUT_SUM must swing toward 5V at full",
        "scale; +5V5 gives comfortable headroom for both where +3V0REF would",
        "not. No ratiometric-drift argument applies here the way it does to",
        "frontend's ADXL354/filter-bias case -- this stage's accuracy rests",
        "on resistor ratios and op-amp specs, both supply-range-independent.",
    ]
    lines_clamp = [
        "OUTPUT PROTECTION: the BNC is exposed on a chair and a person will",
        "touch it. 100R series (limits ESD current into the buffer) then a",
        "BAT54S dual-Schottky clamp to +5V5/AGND at the connector -- without",
        "it, one static discharge takes out the buffer (spec Sec.4.5). Same",
        "part and topology as wl-sync's own panel-input clamps.",
    ]
    lines_fsjumper = [
        "FULL-SCALE GAIN JUMPER (JP2, spec Sec.3 + Sec.12 item 3) -- Stage 3a's",
        "OWN gain range, NOT Task 5's sensor RANGE jumper: RANGE cuts sensor",
        "sensitivity 4x (+-2g->+-8g) for a LOUDER chair; JP2 raises Stage 3a's",
        "gain ~4x (1.0g->0.25g FS) for a QUIETER one -- Sec.12 item 3's own FS",
        "estimate is unmeasured, as likely to move down as up.",
        "Default (pins 1-2 bridged, as drawn): R_fs(3.01k) shorts to its own",
        "near end via GTRIM_FB -- electrically inert. Rg_a = R_gtrim_fixed+RV1",
        "exactly as already designed, UNCHANGED: 1.0g FS, G'=10.26x..16.01x.",
        "Alt (shunt moved to 2-3): R_fs parallels Rg_a to AGND. Rg_a_alt =",
        "2.19k..2.45k, G' = 50.46x..56.21x -- 0.25g FS, ~4.03x the default",
        "gain at the same pot position. Touches ONLY Rg_a: Ra, Rb, Rf_a, and",
        "all of Stage 3b (the pedestal) are untouched -- the 0.250V pedestal",
        "cannot move from selecting JP2.",
        "RV1 MUST BE RE-TRIMMED after moving JP2 -- the alt range is a",
        "DIFFERENT set of pot positions, not a superset of the default one.",
        "Task 14 Step 2 TARGET VOLTAGE is UNCHANGED (0.250V+4.750V*0.9306=",
        "4.670V -- depends only on rail headroom and Ra/Rb, neither touched",
        "by JP2), but reaching it now needs a two-axis spin at ~0.25g, not",
        "~1.0g: the old ~1.0g stimulus would drive Stage 3a toward the rail",
        "at the new gain, not through it.",
        "CAVEAT: JP2's alt-position adjustability is proportionally narrower",
        "(~11% vs the default range's ~56%, since 3.01k dominates the",
        "parallel sum). It centres a nominal 400 mV/g part (53.0x) but a",
        "432 or 368 mV/g part (49.1x / 57.7x needed) sits ~3% outside it:",
        "up to ~3% full-scale error in the 0.25g mode only (derived).",
    ]
    lines_f1f2 = [
        "PRE-ORDER VALUE CHANGE (2026-12-08, owner-approved; derived, not",
        "measured). F1 Rf_a 100k->121k: G'=10.26x..16.01x. The 1.0g spin",
        "needs 12.28/13.26/14.41 for 432/400/368 mV/g, because the sensor's",
        "32k + 1.00k against the 169k high-pass pass only 0.8366 of its",
        "sensitivity. Nominal at RV1 ~1.81k (~36% of travel).",
        "F2 R_sum 200k->2.00M: each RMS_n node, read directly by U10's max, is",
        "pulled toward the mean by ZOUT/(ZOUT+R_sum) -- now <4.6% at ZOUT max,",
        "a -1.4% MAX term at the two-axis point (-9.9% at 200k).",
    ]
    lines_marker = _swap_marker_note()
    col_a = (lines_device, lines_order, lines_combiner, lines_calib)
    col_b = (lines_input, lines_max, lines_sumv, lines_twostage, lines_rail, lines_clamp)
    col_c = (lines_solder, lines_fsjumper, lines_f1f2)  # column C, added fix round 1 (lines_f1f2
    # 2026-12-08: column B had one line of margin left) -- see X_NOTE_C's
    # own comment for why lines_solder moved here (column A no longer has margin for it
    # once lines_calib grows and a new block is added).

    _assert_notes_fit_the_page(("A", X_NOTE_A, col_a), ("B", X_NOTE_B, col_b),
                               ("C", X_NOTE_C, col_c))

    for x_col, blocks in ((X_NOTE_A, col_a), (X_NOTE_B, col_b), (X_NOTE_C, col_c)):
        y = Y_NOTE0
        for block in blocks:
            for line in block:
                sch.text(line, x_col, y)
                y += NOTE_DY
            y += NOTE_DY

    # The swap marker's note sits in its own band, under the marker block (X_C4, Y_LOWER)
    # and above the note columns' Y_NOTE0 -- column C has no room left for 40 more lines.
    y = Y_NOTE_MARKER
    for line in lines_marker:
        sch.text(line, X_NOTE_C, y)
        y += NOTE_DY
    assert y <= Y_NOTE0 - NOTE_DY, (
        f"the SWAP MARKER note runs to y={y:.2f}mm, into the note columns at {Y_NOTE0}mm")


def _place_reroute_capacitors(sch, refs):
    """The layout review's capacitors (see REROUTE_ADDED_REFS), placed LAST on the sheet with
    explicit post-lock references, so no existing designator anywhere moves:

    - R1: a 22 nF C0G (RMS_HF_C) from each converter's OUT (RMS_<axis>, pin 5) to AGND, in
      parallel with that axis's averaging capacitor -- drawn under its VDD bypass;
    - N9: a 0.1 uF from +5V5 to AGND at the BAT54S output clamp, whose +5V5 (high-rail) pin
      had no capacitor nearer than 21.3 mm of track (derived from the 067a328 board). The same
      unrated 0603 0.1 uF as every other one on the board (parts-map.csv's 0.1uF row).

    refs["rms_hf_c"] lists the 22 nF in axis order (X, Y, Z), refs["clamp_byp_c"] the 0.1 uF:
    gen_shook_pcb.py places each beside the pin it serves."""
    hf = []
    for ref, axis, y in zip(REROUTE_ADDED_REFS[:3], ("X", "Y", "Z"), (Y_X, Y_Y, Y_Z)):
        two_pin(sch, "Device", "C", "C", RMS_HF_C_VALUE, X_C1 + SAT_DX, y + 2 * SAT_DY,
                f"RMS_{axis}", "AGND", footprint=FOOTPRINT_C_RMS_HF, extra_props=dict(RMS_HF_C),
                ref=ref)
        hf.append(ref)
    refs["rms_hf_c"] = hf
    refs["clamp_byp_c"] = two_pin(sch, "Device", "C", "C", "0.1uF", X_C4 + 2 * SAT_DX,
                                  Y_UPPER + 2 * SAT_DY, "+5V5", "AGND",
                                  footprint=FOOTPRINT_C_SMALL, ref=REROUTE_ADDED_REFS[3])


def build() -> tuple[Sch, dict]:
    """Returns (sch, refs). See module docstring for instance_path_prefix / ref_start
    sourcing (this file's own ancestor path read off shook.kicad_sch; reference
    counters seeded past BOTH already-committed sibling sheets' own maxima)."""
    shook_text = SHOOK_ROOT_SCH.read_text()
    shook_root_uuid = find_root_uuid(shook_text)
    instance_path = find_sheet_instance_path(shook_text, shook_root_uuid, DETECTOR_SHEETFILE)

    power_text = POWER_SCH.read_text()
    frontend_text = FRONTEND_SCH.read_text()
    # find_max_refs_before_task_8c(): the frontend's five post-lock references (C48-C52, fab-prep
    # Task 8c) sit above every sheet's numbering and must not move this sheet's. The one
    # cross-generator import: what it reads is a fact about the frontend sheet.
    ref_start = _merge_max_refs(find_max_refs(power_text),
                                find_max_refs_before_task_8c(frontend_text))

    sch = Sch(project="shook", instance_path_prefix=instance_path, ref_start=ref_start)
    refs: dict = {}

    rms_x = _place_rms_axis(sch, refs, "X", X_C1, Y_X, "HP_X")
    rms_y = _place_rms_axis(sch, refs, "Y", X_C1, Y_Y, "HP_Y")
    rms_z = _place_rms_axis(sch, refs, "Z", X_C1, Y_Z, "HP_Z")
    assert (rms_x, rms_y, rms_z) == ("RMS_X", "RMS_Y", "RMS_Z")

    _place_precision_max(sch, refs, X_C2, Y_UPPER)

    u_sum = sch.next_ref("U")
    refs["u_sum"] = u_sum
    _place_combiner_gain(sch, refs, X_C2, Y_LOWER, u_sum)
    _place_pedestal_adder(sch, refs, X_C3, Y_UPPER, u_sum)
    _place_output_filter(sch, refs, X_C3, Y_LOWER, u_sum)
    _place_output_buffer(sch, refs, X_C4, Y_UPPER, u_sum)
    _place_swap_marker(sch, refs, X_C4, Y_LOWER)
    _place_rail_fail(sch, refs)
    _place_reroute_capacitors(sch, refs)  # last: post-lock references (2026-12-08 review)

    _place_annotations(sch)

    # No PWR_FLAGs on this sheet: +5V5 and +3V0REF already have real power_out drivers
    # (power.kicad_sch's own LDO OUT / REF3030 OUT pins) and AGND already carries a
    # PWR_FLAG (also power.kicad_sch) -- all three are global labels, driven project-wide
    # the instant ERC runs on the root sheet. Every net THIS sheet introduces has a
    # genuine output-typed pin driving it somewhere on this sheet: each LTC1966's own
    # VOUT (RMS_X/Y/Z), each op-amp's own output pin (MAXD_*, MAXV via the diode loop,
    # SUMV, COMB, OUT_SUM, OUT_FILT, BUF_OUT/SHOOK_OUT) -- none are a bare,
    # nothing-drives-it contract net. The swap marker's own nets: PACK_ABSENT and SWAP are
    # TLV7032 outputs; PACK_REF, HOLD_TH, HOLD, MARK_V and BUF_IN are resistor/switch
    # (passive) nodes feeding inputs, which ERC accepts as driven.
    clash = set(sch.footprints) & set(FIGURE_58_ADDED_REFS)
    assert not clash, f"{sorted(clash)} are the frontend's post-lock references (fab-prep Task 8c)"
    # No sibling sheet may already hold one of this sheet's post-lock references.
    for sib in (POWER_SCH, FRONTEND_SCH, OUT / "indicators.kicad_sch"):
        if sib.exists():
            clash = [r for r in REROUTE_ADDED_REFS
                     if f'(property "Reference" "{r}"' in sib.read_text()]
            assert not clash, f"{sib.name} already uses {clash}"
    return sch, refs


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "detector.kicad_sch"
    sch_path.write_text(sch.render(paper="A0"))
    write_project_stub(OUT.parent / "shook.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
