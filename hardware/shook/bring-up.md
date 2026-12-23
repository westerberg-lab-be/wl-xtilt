# wl-xshook: bringing up the first board

Written 2026-12-07 (fab-prep Task 7), before any board exists. This is the order in which the
first assembled board is powered, one section at a time, from a current-limited bench supply
standing in for the pack. Each step gives what to expect and when to stop.

**Every expected value is labelled.**

- **derived**: from the design's own budget, `hardware/gen/npf_budget.py`
  (`python3 hardware/gen/npf_budget.py` prints it), or from the netlist;
- **simulated**: from `hardware/spice/results.md`, at nominal parts unless it says otherwise;
- **cited**: from a data sheet, with its page.

None of them is measured; measuring them is what this page is for. Record every reading
against its step. The design spec's acceptance tests (§8.2, and §8.2a for the NP-F power) are
the formal checks; the steps below get the board to the point where those can run, and they
carry the bring-up items that design-review rows 20 and 25 handed to this page.

**Before you start.**

- Have the print sheet (`first-article/shook-print-1to1-top.pdf`) and the assembly drawing
  (`fab/shook-assembly-top.pdf`) to hand. Designators below are the board's.
- **Shunts, and J1's lead, are not on the BOM.** Unless PCBWay was asked to fit them
  (`fab/README.md` §1), the board arrives with JP1 and JP2 bare, and neither has a usable
  setting bare (`non-bom-items.csv`). Have two 2.54 mm shunts, a JST PHR-2 housing, two
  SPH-002T-P0.5S crimps and the JST PH crimp tool (`fab-look.md` §1). RV1 is set at
  calibration (spec §8.1), not here.
- **The bank holds charge with the supply off.** It sits upstream of SW1, so with SW1 OFF and
  the supply disconnected it stays charged: ½CV² = 8.8 J at 8.4 V (derived, design-review
  row 20), and about 5 A into a short through its 1.6 Ω ESR. Meter `VHOLD` to `AGND` before
  touching anything near JP1, JP2 or the bank, as `enclosure/README.md`'s service order says.
- **Make the bench lead.** Crimp two SPH-002T-P0.5S terminals onto a pair of wires with the
  JST tool and seat them in a PHR-2 housing. Mark the wire in position 1 **+** (red) and the one
  in position 2 **−** (black): J1 pin 1 is `PACK_RAW`, pin 2 is `AGND` (derived from the board).
  Check the lead with an ohmmeter, end to end and between the wires, before it goes near the
  board; the housing is keyed, so once it is right it cannot go in reversed. The bench supply
  connects to the board **only through this lead at J1**. Most bench supplies and scopes are
  earthed; that is fine until step 11, which is about exactly that.

## 0. Unpowered

**Look.**

- U5 (ADXL354): its pin-1 corner is on the silk chamfer. It sits over the M2 bolt hole by
  design (`fab-look.md` §4).
- C2–C5: the "+" on the silk at the left of each part.
- RV1 and J1 by `fab-look.md` §3.
- **`C51.2`** (the VDDIO 0.1 µF's `AGND` pad) carries a via in its pad. If PCBWay filled and
  capped the vias (`fab/README.md` §1.1), there is nothing to see. If not, inspect the joint
  under magnification: an open via can draw the solder away from the pad. A starved joint here
  leaves one of the sensor's supply pins without its nearest capacitor (design-review row 25).

**Measure** with an ohmmeter, each to `AGND`: `PACK_RAW`, `VHOLD`, `VBAT`, `+5V5`, `+3V0REF`,
`SHOOK_OUT`. `VHOLD` reads low and climbs while the meter charges the bank; that is normal.

**Stop** on a short (a few ohms or less, not climbing) on any of them.

**Set the jumpers**, unpowered, if PCBWay did not fit the shunts:

| Jumper | Shunt on | Selects | Basis |
|---|---|---|---|
| **JP1** | **pins 1–2** | the ADXL354's RANGE pin to `AGND`: **±2 g**, the design's default. (Pins 2–3 tie RANGE to `+3V0REF`: ±8 g, the spec's escape hatch) | derived from the board: JP1 pin 1 `AGND`, pin 2 `ACC_RANGE`, pin 3 `+3V0REF`; `gen_shook_frontend.py` |
| **JP2** | **pins 1–2** | **1.0 g full scale**, the default. (Pins 2–3: 0.25 g full scale) | derived from the board: JP2 pin 1 `GTRIM_FB`, pin 2 `GTRIM_FS_COM`, pin 3 `AGND`; `gen_shook_detector.py` |

Steps 8, 9 and 12 read both JP2 settings, moving its shunt to 2–3 and back. Move a shunt only with the bank checked as above.

## 1. Entry protection, SW1 OFF

Supply **8.4 V** (a full pack, `V_PACK_MAX`), current limit **100 mA**. That is above the
board's 10 mA design load and far below the 1.881 A inrush bound (derived). SW1 OFF.

- `PACK_RAW` and `PACK_F` read the supply voltage: there is only a ferrite between them.
- D1 (SMAJ11A, 11 V standoff, cited in `npf_budget`) does not conduct at 8.4 V. It stays cold.
- While the bank charges, the supply sits at its current limit (step 2).

**Stop** if the supply stays in current limit and `VHOLD` does not rise (a short ahead of the
bank), or if D1 warms.

## 2. The bank, SW1 OFF

With SW1 OFF the ideal diode's controller has no ground return (Q2, the BSS138, is off), so
Q1 is held off and the bank charges **through Q1's body diode and the 4.7 Ω R5** (derived,
`npf_budget` state B; simulated, the first-insertion row).

- At 100 mA a nominal bank (4 × 1 F in series, 0.25 F) takes roughly **20 s** to reach 8 V
  (derived: 0.25 F × 8 V / 0.1 A). With the +30 % capacitance tolerance, about 26 s.
- `VHOLD` settles below `PACK_F` by Q1's body-diode drop at the bank's leakage current. This
  figure is not derived; record it.
- `BANK_1`, `BANK_2` and `BANK_3` split the string into four cells. Each cell should be near a
  quarter of `VHOLD`, held there by U2 (ALD810025). **None may exceed 2.7 V**, the cell's
  rating at 65 °C (`BANK_CELL_V_RATED`, CDE's DGH catalog).
- **OFF-state drain** (spec §8.2a item 2): with the bank charged, put an ammeter in series
  with the supply. Expect **≤ 20 µA**; the budget is **11.8 µA** (derived,
  `npf_budget.off_drain_ua()`). The budget uses the cells' leakage after 72 h (8 µA, CDE), so
  a freshly charged bank reads higher. Read it again after the bank has sat charged; the
  criterion applies to that reading.

**Stop** if any cell passes 2.7 V. Remove the supply and discharge the bank through a
resistor before you investigate.

## 3. Ideal diode and LDO, SW1 ON

SW1 ON. Q2 grounds the controller (`GND_SW` to `AGND`), and U1 (LTC4412HV) turns Q1 on.

- `PACK_ID` sits about **20 mV** below `PACK_F` (the LTC4412's forward regulation, VFR,
  as the behavioural model carries it from its data sheet).
- The series drop from `PACK_ID` to `VHOLD` through R5 is **≤ 49.4 mV** at the 10 mA design
  load (derived, `inrush_drop_v()`; the spec's limit is 50 mV).
- `VBAT` equals `VHOLD` less SW1's contact drop (50 mΩ, `SW1_CONTACT_OHM`).
- **`+5V5` within 5.245–5.509 V** (derived, the budget's window); about **5.434 V** on a
  nominal unit (derived). The window leaves out the 1 % tolerance of `R6` (34.0 k) and the
  10.0 k under it; with that stacked on, 5.165–5.595 V. **Record the reading:** above 5.50 V the
  three LTC1966 run past their operating maximum (their absolute maximum is 7 V), so their
  accuracy on that unit rests on the spin test, not the data sheet.
- **Supply current**: the parts' data-sheet maxima sum to **6.01 mA** (derived; the ADXL354 at
  its typical, the only figure ADI gives). The design load is the 10 mA floor.

**Stop** if `+5V5` is outside its window, or if the supply current is above 10 mA and still
rising.

## 4. LP2951 dropout, at 10 mA

This is the bring-up item from design-review row 20 (1). The holdover budget carries the
LP2951's **typical** dropout. The data sheet gives no maximum at 10 mA, only a bound from its
100 mA maxima.

Turning the supply down does not lower `VBAT`. Behind the ideal diode, once the supply falls
below the bank, Q1 blocks and the bank carries the load alone: `VBAT` falls only as the load
drains it, at I / C, about **40 mV/s** at 10 mA on a nominal 0.25 F bank, slower on a fresh
bank above nominal (derived). So the measurement is taken while the bank drains:

1. Supply at 8.4 V, SW1 ON. Load `+5V5` so that the supply current is **10 mA** in total (a
   resistor from `+5V5` to `AGND` makes up the difference to what step 3 measured).
2. Put a logging meter, or a scope at a slow timebase, on `VBAT` and `+5V5` together.
3. **Disconnect the lead at J1.** The marker appears (step 9 covers it); ignore it here. The
   bank now carries the 10 mA, and `VBAT` falls from about 8.4 V to the dropout region,
   near 5.7 V, in roughly 70 s (derived: 2.7 V at 40 mV/s).
4. Read `VBAT − +5V5` at the moment `+5V5` has fallen **100 mV** below its own reading in step 3.
   That is the data sheet's definition of dropout, which the model also uses. The rail-fail
   override (step 10) trips near here too; it acts on the output, not on the LDO.

| Expect | Figure | Basis |
|---|---|---|
| Typical | **200 mV** | cited: TI SNVS764R, Figure 6-12, 25 °C, read off the graph to about ±10 mV (`npf_budget`) |
| Bound at 25 °C | up to **+250 mV** above it, so ≤ 450 mV | derived: `lp2951_dropout_margin_v('25C')`, from the 100 mA maximum |

**What it changes.** An end-of-life bank carrying 10 mA from the swap cue lasts (derived
2026-12-07 from `npf_budget`: `gauge1_cue_min_v()`, `holdover_eol_s()`,
`lp2951_dropout_margin_v()`):

- **13.20 s** at the typical dropout, from the 0–70 °C worst-case cue, 6.612 V;
- **10.31 s** with everything at 25 °C: the 25 °C cue, 6.678 V, and the 25 °C dropout bound;
- **≥ 6.90 s** over 0–70 °C: the 6.612 V cue with the −40 to 125 °C bound (+400 mV). SNVS764R
  §6.6 tabulates the dropout only at 25 °C and over −40 to 125 °C, so this is the only bound
  that covers 0–70 °C, and it is conservative.

Record the measured dropout in `design-review.md` row 20; anything above 200 mV shortens the
holdover, and the owner decides what that means.

**Stop**, and reconnect the lead at J1 with the supply at 8.4 V:

- as soon as the reading is taken; the bank need not drain further;
- **and report before going on**, if the reading is above **450 mV**, the 25 °C bound: `+5V5`
  reaches the 100 mV mark while `VBAT` is still above it by more than that (on a nominal unit,
  `VBAT` above about 5.88 V when `+5V5` reaches 5.433 V);
- **early**, if `VBAT` falls much faster than about 40 mV/s: the load is not what step 1 set,
  or the bank is short of capacitance.

Reconnect before step 5, and let the bank recharge to 8.4 V (step 2's timing).

## 5. The reference, `+3V0REF`

- **2.997–3.003 V** at 25 °C (cited: REF3030E, ±0.1 % initial accuracy, TI SBVS032K rev.
  December 2025, p. 6, §6.5).
- **Ringing.** This is the bring-up item from design-review row 25 (1). The REF30E wants an
  output capacitor of 0.1–22 µF **with an ESR of 10–500 mΩ** (SBVS032K p. 7, footnote 3 to
  "Stable output capacitor range"). `+3V0REF` carries six MLCCs in parallel, 3.3 µF in all
  (derived), and their combined ESR may sit below 10 mΩ. On a scope, at the reference's
  output (U4 pin 2, ground at TP2):
  - at power-on (SW1 OFF → ON): the rise settles cleanly, with no sustained ringing;
  - on a load step: switch a 1 kΩ resistor from `+3V0REF` to `AGND` on and off (3 mA, inside
    the 0–10 mA the data sheet's load-regulation row covers, SBVS032K p. 7). The step settles
    without ringing.

**Stop** on sustained ringing or oscillation. Record it. The usual remedy, a small resistor in
series with the capacitors to raise the ESR, is a circuit change and the owner's decision.

## 6. The sensor

- `ACC_1V8A` and `ACC_1V8D` (the ADXL354's internal 1.8 V regulators, V1P8ANA and V1P8DIG):
  about 1.8 V each.
- With the board flat, `ACC_X` and `ACC_Y` read near **0.9 V** (the 0 g output, V1P8ANA / 2),
  and the vertical axis, `ACC_Z`, reads 0.4 V away from it (**400 mV/g** typical at ±2 g,
  368–432 min–max, ADXL354 Rev. B Table 1, as `hardware/part-selection.md` §2 tabulates it).
  Turn the board over: the vertical axis moves by about 0.8 V, the other two hardly at all.
  Repeat with each axis vertical.
- `TP1` (`ACC_TEMP`): record it, against room temperature. Spec §8.3's drift test reads it.
- If `C51.2` was not filled and capped, and step 0 found its joint doubtful, look at `ACC_X`,
  `ACC_Y` and `ACC_Z` on a scope now, for supply noise that a missing capacitor lets through.

**Stop** if an axis does not move when the board is turned, or if a 1.8 V rail is missing.

## 7. The signal chain, at rest

Board flat and still, JP2 on 1–2.

- `VBIAS`: **1.500 V**, half of `+3V0REF` (10.0 k / 10.0 k, buffered by U6; derived from the
  netlist).
- `BIAS_X`, `BIAS_Y`, `BIAS_Z` (each LTC1966's second input): half of `+5V5` (100 k / 100 k;
  about 2.72 V on a nominal unit, derived from 5.434 V).
- `RMS_X`, `RMS_Y`, `RMS_Z` (the three LTC1966 outputs): a few hundred microvolts at rest. The
  converter reads the sensor's own noise as motion: about **393 µV rms** per axis (simulated,
  re-run 2026-12-07 with the REF30E). **Record the three individually, before any
  calibration** (the 2026-12-08 layout review, W5). Calibration trims the sum, so an axis
  that rests high, from offset or leakage on its own input, is folded into the trim and
  disappears from every later reading; this is the only point at which it can be seen per
  axis. Each reads at its converter's OUT (pin 5), or at its 22 nF beside it.
- `PEDREF`: **0.2499 V** (derived, design-review row 6).
- Tap the bench beside the board: each `RMS_` line rises and decays with the 200 ms averaging.

**Stop** if a `RMS_` output sits at a rail, or if one axis does not respond to a tap.

**Once, on the first board: look at the op-amp outputs at 1–10 MHz** (the 2026-12-08 layout
review, W2). Scope each MCP6004's outputs (U6, U10 and U11: pins 1, 7, 8 and 14) at rest with a
short ground spring, at a fast timebase and full bandwidth. Expect a quiet trace: each
op-amp's own 0.1 µF stands beside its pin 4 (its supply: `+3V0REF` on U6, `+5V5` on U10 and
U11), the one directly left of the package, joined to the pin by its own short track (round 2
of the review placed it there; `tests/test_routing.py` holds that track to 3.0 mm). **If one oscillates**
(a sustained tone in the 1–10 MHz range), first check that capacitor is fitted and both its
pads are wetted, then reflow it; only if the tone stays, ask the owner before adding parts.
Record it either way.

## 8. The output, at rest

At J2 (the BNC), into the recorder or a ≥ 1 MΩ meter:

| Reading | Expect | Basis |
|---|---|---|
| `SHOOK_OUT` at rest, JP2 1–2 (1.0 g FS) | **0.259 V**: the 0.250 V pedestal plus about +9.5 mV | simulated: 259.38 mV with RV1 at its nominal (Rg_a 9.87 kΩ), re-run 2026-12-08; it scales with wherever RV1 sits |
| `SHOOK_OUT` at rest, JP2 2–3 (0.25 g FS) | about **0.288 V**: the pedestal plus about +38 mV | derived from the simulated figure; the post-converter gain is about four times higher |
| A sample below 0.250 V | never, while the board is on and a pack (supply) is seated | `docs/interface-note.md` |

**Noise floor at rest, in milli-g** (spec §8.2, "Noise floor at rest"). Record the resting
output and its noise over a still minute, and convert with the transfer function
`Vout = 0.250 V + 4.750 V × (a_rms / FS)`:

- the lift above the pedestal is about **2.0 mg** of equivalent motion at either setting
  (derived: 9.5 mV / 4.750 V × 1 g, and 38 mV / 4.750 V × 0.25 g, both from the simulated
  figures);
- the output's own noise over 0.1–10 Hz is **13.6 µV rms** (simulated), about 3 µg at 1 g FS.

Record both, at both JP2 settings. The lift's figure leans on two assumptions
(`hardware/spice/results.md`, "A finding from the noise run"): the sensor rolled off as one
pole above its 1.9 kHz bandwidth, and the LTC1966 tracking a noise input as it would a tone.
The measurement settles them.

**Stop** if the resting output sits below 0.250 V, or above about 0.35 V at 1.0 g FS.

If the resting output sits well above the figures in the table (tens of mV at 1.0 g FS) and
drifts with handling or humidity, suspect surface leakage before the circuit: `SUMV_AVG`
(U10 pin 12, where the three 2.00 M R_sum resistors meet) is about 0.69 MΩ, and 1 nA onto it
lifts the output by about 11.5 mV at 1.0 g FS and 46 mV at 0.25 g FS (derived; design-review
row 27). Clean the flux from around U10 and R28–R30 (isopropyl alcohol, dried) and read again.

Clean the converters' inputs too (the 2026-12-08 layout review, W3): **U7–U9 pins 1–3 and the
three input-coupling capacitors** (`C26`, `C30`, `C34` on this board: the 0.1 µF from each
`HP_` node to its `RMSIN_` node). `RMSIN_X/Y/Z` is the most leakage-sensitive node on the
board: the LTC1966's input impedance is about 8 MΩ (typical, cited: 1966fb p.3), the node
sits at the `BIAS_` mid-supply, about 2.77 V (derived, step 7), and pin 1 (`AGND`) is 0.25 mm
from pin 2 across the MSOP's pad gap (derived from the footprint). Leakage there is read as
motion on that axis, which is one reason step 7 records each `RMS_` line on its own.

## 9. The marker

With the supply standing in for the pack, a "removal" is **disconnecting the lead at J1**, not
switching the supply's output off: a supply that is switched off may hold `PACK_F` up or pull it
down, where a pack that leaves does neither.

| Event | Expect | Basis |
|---|---|---|
| Disconnect | `SHOOK_OUT` at **0.125 ± 0.025 V** within 100 ms | simulated 33 ms; derived worst case 59.9 ms for the detection |
| Marker level | about **124 mV**, flat | derived 123.97 mV; simulated 124.0 mV |
| Reconnect at 8.4 V | the marker holds, then releases **1.5–3.0 s** later; one marker, not several | derived 1.783 / 2.040 / 2.692 s (min / nominal / max after a 15 s absence); simulated 2.04 s |
| After release, no motion | back within **±10 mV** of the rest in step 8 | simulated +2.0 mV (1.0 g FS), +8.25 mV (0.25 g FS), both at RV1's nominal; derived worst case at the highest gain (RV1 = 0) about +2.5 mV / +8.7 mV |
| SW1 OFF with the supply connected | `SHOOK_OUT` below 50 mV within 1 s; no marker on the way down | simulated 1.5 ms |
| Switch on with the supply already connected | no 0.125 V step | simulated: none |

**A slow removal** (the 2026-12-08 layout review, W4). A real pack leaves over tens to hundreds
of milliseconds, not at once, and a comparator whose input crosses its threshold slowly can
chatter. Once: put the scope on `SWAP` (U12 pin 7) and `PACK_ABSENT` (U12 pin 1), trigger on
`SWAP` falling, and withdraw the lead from J1 slowly, rocking it out over about a second. Expect
**one clean edge on each**. If either shows a burst of edges, the bodges are, one at a time,
each from the named node to the nearest `AGND` pad: **1–10 nF on `HOLD_TH`** (U12 pin 6), for
chatter on `SWAP`; **100 pF–1 nF on `PACK_SENSE`** (U12 pin 2), for chatter on
`PACK_ABSENT`. Start at the small end, and re-run the table above after either.

**Stop** if the marker does not appear, appears at the wrong level, or repeats.

## 10. The rail-fail override

The override must pull the output dead before the rails leave regulation in an overlong
absence.

As in step 4, turning the supply down does not lower `VBAT`; draining the bank does. This is
also the real case: an absence too long for the bank.

1. Supply at 8.4 V, SW1 ON, the 10 mA load of step 4 on `+5V5` (without it the drain takes
   longer, at about 24 mV/s on the board's own 6.01 mA data-sheet sum; derived).
2. Log `VBAT`, `+5V5` and `SHOOK_OUT` together. **Disconnect the lead at J1.** The marker
   appears; then, as the bank drains, the override pulls the output dead.
3. Record the `VBAT` at which `SHOOK_OUT` drops below 50 mV, and the `VBAT` at which `+5V5`
   leaves 5.245 V. Then reconnect at 8.4 V.

| Expect | Figure | Basis |
|---|---|---|
| The trip, on `VBAT` | **5.5365–5.6347 V**, nominal 5.5971 V | derived, `rail_fail_trip_v()` with the REF30E |
| The output once tripped | **13.5 mV** at most | simulated |
| The lag after `+5V5` leaves regulation | none at 10 mA (the override acts first); at most **0.31 s** at any load to 100 mA | derived, `rail_fail_trip_floor_v()`, `rail_fail_late_s()` |

**Stop** if the output still shows a live reading, or the marker, with `+5V5` out of
regulation.

## 11. The floating ground

In use the box runs from its pack, and its only connection to anything is the BNC to the DAQ.
Every step so far had a bench supply and a scope on the board. **Either can earth `AGND`**,
and an earthed probe can hide a fault that only shows when the box floats.

This test is credited to **wl-juicer**. Its firmware README warns that "a probe on an earthed
computer ties the box's `GND` to earth, so the floating-box rows of parent spec §12 are never
run with the probe attached". Its design spec's floating-box row runs on the battery alone,
"observed with a battery-powered or differential scope only", and then earths `GND` on purpose
and requires that "every reading must be unchanged". (Read 2026-12-07 on wl-juicer's local
branch `wl-juicer-build` at `2e5647d`: `firmware/README.md` and
`docs/superpowers/specs/2026-09-12-wl-juicer-design.md` §12, "Both BNC interfaces work in a
floating box".)

1. **Float it.** A real NP-F pack on the plate, nothing else. No bench supply, no scope, no
   meter on the board. The BNC goes to the DAQ only. Record a still minute and a 15 s swap
   (step 12's procedure, without the probes).
   - Expect the same resting level as step 8, the marker as in step 9, and no hum or offset
     that step 8 did not show.
2. **The control: earth it.** Clip a scope's or a bench supply's earthed ground to `AGND`
   (TP2) and repeat the same minute and the same swap.
   - **Every reading must be unchanged.** A difference means the floating box and the probed
     box are different circuits: a return the design did not intend, or a ground loop through
     the DAQ. Record it.
3. If only a battery-powered or differential scope is to hand, it can watch step 1. A
   mains-earthed one cannot.

**Stop** on any difference between the two. Report it before the box is used.

## 12. A timed 15 s swap on unit 1

The owner accepted the end-of-life holdover on condition that unit 1 checks it ("Accept
11.26 s, check on unit 1", 2026-12-07; the figure is 13.20 s since `+5V5` came down to 5.434 V, 2026-12-12). This is spec
§8.2a item 1, with what a fresh bank can and cannot show added.

1. **Find this unit's cue.** The supply sets `VBAT` only from above: while the supply is
   higher than the bank, Q1 conducts and `VBAT` follows it, a little lower (the ideal diode's
   20 mV, R5's drop, SW1's); when the supply is turned below the bank, Q1 blocks and `VBAT`
   comes down only as the load drains the bank, about 40 mV/s at 10 mA (derived). So:
   - Turn the supply down to about **7.5 V**, so that `VBAT` sits above the top of the expected
     spread, and wait for `VBAT` to stop falling (under a minute from 8.4 V at 10 mA, longer
     at the board's own current).
   - Then step the supply down **10 mV** at a time. After each step wait until `VBAT` has
     stopped moving (a second or so: 10 mV at the drain rate), read `VBAT` itself, not the
     supply's setting, and press SW2 (TEST).
   - GAUGE1 is the last bar to stay lit; record the lowest `VBAT` at which it still lights.
     That is this unit's swap cue (design-review row 20: "run the pack down until GAUGE1 goes
     dark").
   - Expect it at or above **6.612 V**, the worst case over 0–70 °C (derived); the nominal is
     **6.980 V** (derived), and the Monte Carlo spread is 6.750–7.329 V (simulated, 1000
     copies).
2. **Swap from there.** At that `VBAT`, device ON, no motion, record `SHOOK_OUT` at the BNC
   and scope `+5V5`, `+3V0REF` and `VBAT`. Disconnect J1, wait 15 s by the clock, and connect
   at 8.4 V. Do it at both JP2 settings.
   - Expect: `+5V5` within 5.245–5.509 V throughout; `+3V0REF` peak-to-peak under 1 mV; the
     marker for the whole absence; and the release and return to rest as in step 9.
3. **Measure the bank while it carries the load.** During the absence, record the board's
   current (from step 3) and `VBAT`'s slope.
   - Expect about **40 mV/s at 10 mA**, or 24 mV/s at the 6.01 mA data-sheet sum, on a nominal
     0.25 F bank (derived).
   - The effective capacitance is the current divided by the slope.

**What this can and cannot show.** A new bank is not an end-of-life one. From 6.612 V a
nominal bank carries 10 mA for about **22.2 s**, where an end-of-life bank carries it for
**13.20 s** (derived). So unit 1 will most likely pass 15 s even if an aged one would not. The
numbers that carry over are this unit's **cue**, its **current** and its **dropout** (step 4).
Put them into `npf_budget.holdover_eol_s()` in place of the worst cases, and the result is the
end-of-life holdover for this unit, at the 25 °C typical. Record it in `design-review.md` row 20.

For comparison, the behavioural bench from 6.612 V with an end-of-life bank at 10 mA holds the
marker for **13.4 s**, and `+5V5` stays above its 5.245 V floor for the whole 15 s (simulated,
re-run 2026-12-12).

**Stop** if the rails leave regulation within the 15 s on a fresh bank: that is well outside
every figure above.

## After bring-up

Calibrate the span (spec §8.1, the spin test: 4.670 V at 1.0 g FS). Where RV1 should land
(derived 2026-12-08, `design-review.md` row 27; nothing measured): with Rf_a = 121 k, RV1's
resistance (`GTRIM_MID` to `AGND`) should come to about **1.8 kΩ, ~36 % of its 5 kΩ** for a
400 mV/g sensor, **~0.96 kΩ** for a 368 mV/g one and **~2.67 kΩ** for a 432 mV/g one (G' 13.26,
14.41, 12.28; the range is 10.26–16.01). Start from mid-travel. **Record where it lands**: that
is this unit's sensitivity, read through the chain. **Stop** if the spin target needs RV1 at
either end of its travel: the chain is not what the derivation assumes (the sensor's own 32 kΩ
output resistance and the 169 kΩ high-pass pass 0.8366 of its sensitivity; check those first).

**The 0.25 g setting (JP2 2–3) cannot reach every sensor.** Its range is 50.5–56.2 against
49.1 / 53.0 / 57.7 needed for 432 / 400 / 368 mV/g (derived): a nominal part trims at about
2.16 kΩ (~43 % of travel), but a part more than about 5 % off nominal runs RV1 to an end before
the 0.25 g spin target (4.670 V from a ~0.25 g two-axis spin) is met, leaving up to ~3 %
full-scale error at the sensitivity extremes, in the 0.25 g mode only. If RV1 reaches an end
there, record the reading at that end and the error it implies; do not move R_fs (`R37`,
`GTRIM_FB`→`GTRIM_FS_COM`) to chase it, because a smaller R_fs leaves a nominal part out of range
(`gen_shook_detector.py`, KNOWN LIMITATION). RV1 is re-trimmed from scratch after moving JP2.

Then run the rest of the
acceptance table (§8.2), the drift test (§8.3), and the NP-F bench items in §8.2a item 3: the
long absence, inrush with a real pack, the plate, the GATE clamp cold, BNC plug clearance, plate
fasteners, plate contacts with SW1 OFF, and plate orientation.
