**Simulated, not measured**

# NP-F hot-swap and swap marker: ngspice results (spec §8.4)

Every number here comes from ngspice-47 running benches that `hardware/spice/run.py` generates
from the exported netlist (`hardware/tilt/tilt.net`) and `hardware/gen/npf_budget.py`, using the
behavioural models in `hardware/spice/models.lib`. Nothing on this page was measured on hardware.
Bench verification of §8.4(a)–(d) and of the OFF drain is still owed on the first built unit
(spec §8 item 6).

Reproduce: `python3 hardware/spice/run.py --results` prints every number below. The acceptance
assertions are `tests/test_spice.py`.

## How the benches are built

- **Values come from the netlist, not from this directory.** Every resistor, capacitor, diode,
  ferrite, jumper and trimmer on a bench's nets is emitted with its netlist value; every IC is
  found by MPN and wired by pin function. `run.py` also checks that the netlist still carries the
  values `npf_budget` was closed on (dividers, hold timer, marker, inrush R, entry C, bank) and
  refuses to simulate if they differ.
- **`power_path`**: pack (EMF, internal resistance, presence switch) → J1 → SMAJ11A → ferrite +
  1 µF (`PACK_F`) → LTC4412HV + AO4407A, with the BSS138-gated `GND_SW` and its BAT54 clamp → 4.7 Ω
  → 4 × DGH105Q2R7 → SW1 → `VBAT` → LP2951 → `+5V5` → REF3030 → `+3V0REF` → pack-present comparator,
  hold timer, marker divider, the TLV7041 rail-failure override on `VBAT` → TS12A12511 → MCP6004 buffer → 100 Ω → ferrite → `TILT_OUT`
  (BAT54S clamps, 1 nF, receiver). The signal chain ahead of `OUT_FILT` is its resting level (the
  pedestal ratio of `+3V0REF`). The rest of the 10 mA design load is one sink on `+5V5`.
- **`swap_step`**: the whole signal chain, three axes, with `+5V5`, `+3V0REF` and `SWAP` replayed
  from `power_path`'s own waveforms for the same scenario.
- Runs start settled: a 3 s pre-run with the pack seated supplies the initial conditions, so the
  "before" half of a before/after comparison has no start-up transient in it.
- Comparison switches (`run.py` docstring): `rail_fail=False` leaves the TLV7041 out,
  `snubber=False` leaves the `GND_SW` snubber's 1 µF out, `gate_junction=False` drops the
  LTC4412HV's assumed GND–GATE junction, `cc_f=` replaces the three LTC1966 coupling capacitors.
  Each fix below is shown failing without its part and passing with it.
- Corners: the swap runs use the **end-of-life bank** (1.0 F −10 % −30 % = 0.63 F per cell, ESR
  4 × 0.4 Ω per cell). The inrush run uses the low end of every uncertain series term (bank
  +30 % C and zero ESR, inrush R −5 %, ferrite DCR 0, pack 20 mΩ). Comparators are at typical
  hysteresis (TLV7032 10 mV, TLV7041 7 mV) and zero offset; the 1N4148W at its common SPICE parameters. **The marker
  and hold numbers are therefore nominal**; `npf_budget.t_hold_s('min'|'max')` is the corner
  analysis for the hold.

## Results

Swap scenario: pack at the swap cue (`npf_budget.v_start()` = 6.98 V) removed at 1 s, an 8.4 V
pack seated at 16 s (a 15 s absence).

| Spec item / test | Criterion | Simulated |
|---|---|---|
| §8.4(a) rails through a 15 s swap | `+5V5` ptp < 10 mV and inside 5.245–5.509 V; `+3V0REF` ptp < 1 mV | `+5V5` 5.4306–5.4334 V, ptp **2.7 mV** (2026-12-12, R6 34.0 k; 5.5294–5.5321 V before); `+3V0REF` ptp **0.43 mV** (Task 8c); `VBAT` 6.910 V at removal, **5.855 V** lowest (V_min_LDO 5.7095 V, 5.8095 V until 2026-12-12; Task 9b: 5.866 V / 5.726 V before the 69.8 k / 10.0 k divider and the LP2951's typical dropout) |
| §8.4(b) marker appears | at 0.125 ± 0.025 V within 100 ms of removal | **33 ms** (pack-present output rises at 33 ms; `npf_budget` worst case for that detection is 59.9 ms) |
| §8.4(b) marker level | mean 0.125 ± 0.025 V over the absence | **124.0 mV**, flat (124.006 mV min and max) |
| §8.4(b) hold after re-seating | release 1.5–3.0 s after the pack returns | **2.04 s** (`npf_budget.t_hold_s('nom')` 2.040 s); one marker, one `SWAP` rising edge |
| §8.4(c) back to rest after the hold, no motion, JP2 default (1.0 g FS) | within ±10 mV of the pre-swap rest | rest 249.84 mV; largest deviation after release **+2.0 mV**, +0.6 mV at the end of the run (2026-12-08, Rf_a 121 k: +1.75 / +0.51 mV before; was 6.5 mV with 1 µF coupling) |
| §8.4(c), JP2 alternative (0.25 g FS) | same | **+8.25 mV** (2026-12-12, R6 34.0 k; +8.50 mV from 2026-12-08, Rf_a 121 k: the post-RMS gain is 1.2× higher; +7.0 mV from Task 8c until then; was +26.0 mV with 1 µF coupling: Finding 3). 1.75 mV inside the ±10 mV criterion at the bench's nominal RV1 (G′ 53.46). Derived worst case at the highest 0.25 g gain (RV1 = 0, G′ 56.21): +8.25 × 56.21 / 53.46 ≈ **+8.7 mV**, still inside ±10 mV (the 1.0 g setting's at G′ 16.01: about +2.5 mV) |
| In-band gain with the 0.1 µF coupling capacitors (ruling C3) | output above rest within 1 % of the 1 µF design, 0.25 g sine on all axes | 2 Hz: 767.4 vs 771.1 mV, **−0.49 %**; 10 Hz: 1381.6 vs 1381.9 mV, **−0.02 %** (2026-12-08, Rf_a 121 k; 636.7 vs 639.8 and 1146.2 vs 1146.5 mV before: the ratios did not move) |
| §8.4(d) override path in normal operation | `TILT_OUT` with the switch vs a wire, < 1 mV, OUT_FILT swept 0.25–5.0 V at 2 Hz | **0.62 µV** largest difference |
| Contact bounce on seating | one marker; release 1.5–3.0 s after the last of 5 edges in 20 ms | one `SWAP` edge; release **2.02 s** after the last edge |
| First insertion into an empty bank | pack current ≤ `npf_budget.inrush_peak_a()` 1.881 A | **1.709 A** from 2 µs after contact (body diode, LTC4412HV unpowered); normal power-on, `+5V5` in regulation 1.57 s after contact (1.62 s until 2026-12-12), no marker (`SWAP` stays 0 V) |
| — the same insertion, first microsecond — not a test | — | **420 A** peak for ~0.7 µs: the 1 µF entry capacitor charging through 20 mΩ (Finding 2) |
| Overlong swap (60 s), nominal and end-of-life bank (ruling C1) | `TILT_OUT` < 50 mV from 2 s after `+5V5` leaves regulation until re-seating | override trips **31.4 s / 19.0 s** after removal (`VBAT` 5.592 V), **3.5 s / 2.2 s before** `+5V5` leaves 5.245 V (34.9 s / 21.2 s; 1.2 s / 0.8 s before 5.340 V until 2026-12-12); `TILT_OUT` then **13.5 mV** at most to 60 s. (Task 9b, 200 mV dropout; it was 31.7 / 19.2 s, 3.3 / 2.1 s before, with 117 mV.) Without the TLV7041: 124 mV (the test's guard) |
| Switch OFF with a pack seated | `TILT_OUT` < 50 mV within 1 s | **1.5 ms** (1.47 ms since Task 9b's dropout; 1.52 ms before it; this row said 1.4 ms until 2026-12-07, which no run reproduced); no marker on the way down |
| Plate contacts after removal, **`SW1` ON** (the swap scenario) | `PACK_RAW` < 0.5 V within 1 s | below 0.5 V at **399 ms**; settles at **0.391 V**, held up by the 4 µA back-feed bound (`npf_budget.PACK_F_BACKFEED_A`) through the 100 k bleed |
| Plate contacts after removal, **`SW1` OFF**, bank charged *(row added 2026-12-06, final review)* | — | **Not simulated; open.** With the BSS138 off, the LTC4412HV is powered from `SENSE` (the bank) and its GND current returns only through the 100 k bleed into `PACK_F` and the 4.01 MΩ sense divider to `AGND`, so `PACK_RAW` may sit at a µA-limited voltage, ~0.4 V to several volts (derived). This model enables the controller only above 2.5 V across it, so it cannot settle the value. Bench item, original spec §8.2a |
| LTC4412HV GATE − GND at switch-off (abs. max −0.3 V; ruling C4) | ≥ −0.3 V, with and without the assumed GND–GATE junction | **−0.038 V** (junction) / **−0.043 V** (no junction), the BAT54 clamp's steady state. Without the snubber: −0.40 V for 0.45 ms (junction) / −2.31 V for 6.7 ms (no junction) |
| LTC4412HV GATE − GND, first insertion | — | −0.11 V lowest (`GND_SW` is held at `AGND` by the BSS138; the snubber does not act) |

**Re-run 2026-12-12, the rail change** (simulated, not measured; owner-approved,
`tilt/design-review.md` row 29). The LP2951's feedback resistor 34.8 k → 34.0 k. `run.py
--results` on the netlists before and after: `+5V5` through the swap 5.5294–5.5321 →
5.4306–5.4334 V (ripple unchanged, 2.73 mV); return to rest +2.11 → +2.05 mV at 1.0 g FS and
+8.50 → +8.25 mV at 0.25 g FS; `+5V5` in regulation after the first insertion 1.62 → 1.57 s; and
in an overlong swap `+5V5` leaves its (new) floor 2.3 s / 1.5 s later while the override trips at
the same moment. Marker level, hold, onset, inrush, in-band gain and the gate excursions moved by
under 1 %, bar the no-snubber comparison's durations (up to 4 %). The vendor-model and LTspice tests in `tests/test_spice.py` pass at the new value; the
vendor-model table below still quotes the runs at 34.8 k.

**Re-run 2026-12-08, the Rf_a / R_sum value change** (simulated, not measured; owner-approved,
`tilt/design-review.md` row 27). Rf_a 100 k → 121 k, R_sum 200 k → 2.00 M, and the bench's RV1
moved to the new 1.0 g nominal (Rg_a 9.87 kΩ, G' 13.26; was 10.0 kΩ, G' 11.0). `run.py --results`
on the netlists before and after: only the post-RMS-gain figures moved — the §8.4(c) return to
rest (+1.75 → +2.11 mV at 1.0 g FS, +7.03 → +8.50 mV at 0.25 g FS) and the in-band outputs above
rest (2 Hz 636.7 → 767.4 mV, 10 Hz 1146.2 → 1381.6 mV; their −0.49 % / −0.02 % did not move).
Every other figure is identical. That says nothing about F2: the behavioural LTC1966 drives each
RMS node from an ideal source, so no bench here sees R_sum load the RMS nodes, and the 2.00 M
change reaches these runs only as the three branch resistors' own values (and, in `noise.py`,
their thermal noise). F2's MAX-term figures are derived (`gen_tilt_detector.py` STEP 2, "F2").
`noise.py`: `TILT_OUT` at rest 257.75 → 259.38 mV, post-RMS noise
10.8 → 13.6 µV (0.1–10 Hz). Every test in `tests/test_spice.py` still passes.

**Re-run 2026-12-07, fab-prep Task 8c** (simulated, not measured). The sheet gained the
ADXL354's Figure 58 capacitors: 2 × 1 µF + 1 × 0.1 µF = 2.1 µF more on `+3V0REF`, 3.3 µF in all
(and 1 µF on each of the sensor's own 1.8 V outputs, which no bench carries). The benches take every capacitor on their
nets from the netlist, so `+3V0REF` now carries them. `run.py --results` on the netlists before
and after, same models: `+3V0REF` ptp through the swap 0.443 → 0.429 mV, `+5V5` ptp 2.690 →
2.707 mV, the JP2-alternative deviation 6.934 → 6.955 mV, the no-snubber gate excursion
0.472 → 0.451 ms; every other figure moved by under 0.1 % or not at all, and every test in
`tests/test_spice.py` still passes. The figures above that moved at their quoted precision now
read the after run. Three quoted figures had not matched the *before* run either (stale before
this task; flagged in the Task 8c report): the rails row's `+5V5` 5.5293–5.5322 V / 2.9 mV and
`+3V0REF` 0.46 mV (before run 5.5294–5.5321 V / 2.69 mV and 0.44 mV) are replaced above with
the after run, since this change moves them; switch-OFF's 1.4 ms (before and after runs 1.53 /
1.52 ms) is corrected to 1.5 ms, the after run at that precision.

Other numbers from the same runs: re-seating the 8.4 V pack onto the drained end-of-life bank
draws 0.23 A (4.7 Ω plus 6.4 Ω end-of-life ESR). On the overlong runs (300 s, no re-seat),
`+5V5` leaves its 5.340 V floor 21 s (end-of-life bank) / 35 s (nominal) after removal and
`+3V0REF` falls below 2.994 V at 57 s / 91 s. **Past the 60 s scenario** the output rises again:
from 79 s to 99 s (end-of-life) / 126 s to 158 s (nominal) it reads up to **131 mV**. That is
the collapse below `+5V5` ≈ 1.6 V. Both comparators' power-on resets release there: the TLV7041
goes open and the TLV7032 drops `SWAP`. The switch then returns to `OUT_FILT`, which this bench
models as an ideal source at the pedestal ratio of a `+3V0REF` now at ~1.5 V. Every op-amp is
below the MCP6004's 1.8 V minimum supply there, so the number describes the models, not the
part (Finding 1).

## Findings

The rail figures inside these findings (`V_min_LDO` 5.8095 V, the 5.340 V floor, the 0.99 s lag)
are those of R6 34.8 k; `tilt/design-review.md` rows 20, 23 and 29 carry the 2026-12-12 ones.

1. **An overlong swap now reads as dead (ruling C1).** Before the fix nothing turned the marker
   off when the holdover ran out: the marker is a ratio of `+3V0REF`, which stays regulated until
   `VBAT` is near 3.2 V. The fix is a TLV7041 (open drain, SLVSE13J) on `+5V5`, comparing `VBAT`
   through 909 k / 1.05 M (0.1 %) with `+3V0REF`. Below the trip it sinks `MARK_V` (the marker
   level) to `AGND`. That is 13.5 mV here: the 23.2 k / 1.00 k divider against the 117 Ω the
   model gives the output, which is the worst sink the datasheet allows (VOL 350 mV max at 3 mA).
   `npf_budget` places the worst-case trip (5.537–5.635 V with the REF30E's figures since fab-prep
   Task 5 fix round 1; 5.517–5.654 V with the REF30's) below `V_min_LDO` (5.8095 V), so
   the override never fires in a 15 s swap. With the LP2951's typical 200 mV dropout (fab-prep
   Task 9b; it was a 117 mV figure) the earliest unit's `+5V5` can leave 5.340 V at `VBAT`
   5.5405 V, above the lowest trip: the override can then act up to **0.99 s after** (1.27 s
   with the REF30's figures) the rail
   leaves regulation (`npf_budget.rail_fail_late_s()`, a new +30 % bank, 0.1–100 mA), inside
   ruling C1's 2 s. Before Task 9b it was placed above that floor (5.457 V) and acted first. The LP2951's `ERROR` output was rejected because its threshold is too late: 6 % typ
   / 7.7 % max below nominal (SLVS582L §5.5, note 4) is `+5V5` ≈ 5.20 V / 4.91 V, a further
   0.14 V or more of droop past 5.340 V. That takes 2.2 s (end-of-life bank) and 3.5 s (nominal)
   at 10 mA, outside the 2 s requirement. **Open beyond the ruling:** once `+5V5` is below
   ~1.6 V (79–99 s end-of-life, 126–158 s nominal, in a swap that long) the comparators' power-on
   resets release and the bench reads up to 131 mV. That is a region where every op-amp is below
   its minimum supply, so it describes the models, not the part.
2. **Entry-capacitor charging spike.** Seating a pack into a discharged `PACK_F` (every
   insertion, including a hot swap, since `PACK_F` collapses when the pack leaves) charges the
   1 µF entry capacitor from the pack through only its internal resistance and the contacts:
   420 A for under a microsecond in this model (no lead inductance; with the plate's ~215 mm lead
   it would be a lower, ringing peak, and ringing can overshoot `PACK_RAW` toward 2× the pack
   voltage, which the SMAJ11A clamps). The bank inrush the 4.7 Ω bounds is separate and is within
   its bound. Whether the plate contacts and the pack's protection care about a sub-microsecond,
   8.4 µC event is not answered by any datasheet the design cites.
3. **§8.4(c) at the 0.25 g full-scale jumper position (ruling C3, applied).** The mechanism is
   the LTC1966 input. `IN2` sits on a 100 k/100 k divider of `+5V5`, while `IN1` reaches its DC
   level only through the coupling capacitor into the LTC1966's 8 MΩ input impedance. Re-seating
   raises `VBAT` by up to 2.5 V. The LP2951's line regulation then moves `+5V5` by ~1 mV, `IN2`
   follows by ~0.5 mV at once, and `IN1` follows only over Cc × 8 MΩ. The converter reads the
   difference as RMS, and the gain stage multiplies it (×11 default, ×44 alternative). With 1 µF
   (τ = 8 s) that gave 6.5 / 26.0 mV, which fails at the alternative setting. With the 0.1 µF now
   fitted (τ = 0.8 s, corner 0.199 Hz) it gives **1.7 / 7.0 mV** (6.9 before fab-prep Task 8c). The cost is in-band gain:
   −0.49 % at 2 Hz and −0.02 % at 10 Hz, simulated, matching |H| = 0.99509 / 0.99980 against
   1 µF's 0.99995 / 1.00000. The 8 MΩ is the datasheet's *typical*: no minimum is given. The
   2 Hz change stays under 1 % while Cc × ZIN ≥ 0.56 s, i.e. ZIN ≥ 6.2 MΩ with Cc at −10 %. The
   LP2951 line regulation used is the datasheet's 0.2 % maximum spread linearly over its input
   range. Typical is 0.03 %, which would shrink both numbers about sevenfold.
4. **LTC4412HV GATE below GND at switch-off (ruling C4, fixed).** When SW1 opens, `VBAT` falls
   in ~1 ms and the BSS138 turns off. Without the fix, `GND_SW` then rose (through the 100 k
   bleed) in microseconds, while the gate could follow only through 1.5 MΩ into the FET's
   ~2 nF (τ ≈ 3 ms).

   4412hvfs gives GATE −0.3 V minimum referenced to GND. Its block diagram draws a "linear gate
   driver and voltage clamp" and no GND–GATE junction, and the text describes none. The junction
   in `models.lib` therefore stays an assumption, and the excursion was real either way: −0.40 V
   for 0.45 ms with the junction (0.47 ms before fab-prep Task 8c), −2.31 V for 6.7 ms without.

   The fix is 100 Ω + 1 µF (50 V X7R, the entry capacitor's part) from `GND_SW` to `PACK_ID`. It
   makes `GND_SW` rise at the bleed's ~84 µA into 1 µF (~84 V/s), about 30 times slower than the
   gate. It is returned to `PACK_ID`, not `AGND`, so there is ~0 V across it while OFF and no OFF
   drain. The 100 Ω bounds the BSS138's discharge of it when SW1 closes to 84 mA (220 mA
   continuous); that event is computed in `npf_budget`, not simulated, since no bench closes SW1
   with a pack seated. Now **−0.038 V / −0.043 V** (with / without the junction): the clamp's own
   steady state.
## Behavioural models: what each stands for, its source, what it omits

| Model | Stands for (source) | Omits |
|---|---|---|
| LP2951 | Set point from the netlist's own feedback divider and Vref 1.235 V; line regulation 0.2 % max over (VONOM + 1 V)…30 V spread linearly; ripple rejection as an envelope on or above SNVS764R Figure 6-21 (22 dB floor above 5 kHz); dropout from `npf_budget.lp2951_dropout_v()` at the design load, shaped so the output is 100 mV low at that dropout (the datasheet's definition); source-only pass element; ground current from `npf_budget.LOAD_MA` (SNVS764R §6.6) | loop dynamics and output impedance, noise, the ERROR output, temperature |
| REF3030 | 3.000 V, line regulation 375 µV/V max, PSRR rising 20 dB/dec to 0 dB at 100 kHz (SBVS032K §6.6, Figure 6-38), dropout 50 mV, IQ 59 µA | load regulation, noise, drift, turn-on settling |
| LTC4412HV | Supply from the higher of VIN/SENSE, enabled 2.5 V above its own GND; VFR 20 mV regulation with IG(SNK) 50 µA / IG(SRC) 2.5 µA; reverse turn-off pull-up (tG(OFF) ~13 µs); 7 V gate clamp; IQ 32 µA; ILEAK with the FET's IDSS as the 4 µA back-feed bound (4412hvfs EC table and Operation) | STAT, CTL, reverse-threshold hysteresis, temperature; the GND-to-GATE junction is **assumed** |
| TLV7032 (each channel) | Internal hysteresis centred on VIO (typ 10 mV, 0 mV used), tPD 3 µs, push-pull output through 75 Ω (VOH/VOL typ at 3 mA), POR holding the output low below 1.6 V and for tON 200 µs (SLVSE13J §5.9, §5.10, §6.4) | input bias, supply current (inside the load sink), output current limit, temperature |
| TLV7041 (rail-failure override) | Hysteresis centred on VIO (7 mV typ, 0 mV used), the TLV7032's 3 µs lag, open drain to V− with ROL 117 Ω (VOL 350 mV **max** at 3 mA, so `MARK_V` is modelled at its highest), 100 pA OFF leakage, POR **high-impedance** below 1.6 V and for tON 200 µs (SLVSE13J §5.7, §5.8, §6.4) | input bias, supply current (0.9 µA max, inside the load sink), temperature |
| TS12A12511 | RON 12.5 Ω max, NC on IN low / NO on IN high at a 1.6 V threshold, tON 178 ns / tOFF 95 ns max (break-before-make), 50 nA OFF leakage into COM (SCDS248E §6.7) | charge injection, capacitances, RON flatness, supply current |
| MCP6004 | GBW 1 MHz, AOL 88 dB (datasheet minimum), rail-clamped output (DS20001733L) | VOS (±4.5 mV: constant, cancels in before/after comparisons), slew, the 25 mV swing limit, noise |
| LTC1966 | Square → Z_OUT 85 kΩ into the netlist's C_AVE → square root; 8 MΩ (typical) differential input impedance (LTC1966 EC table p.3) | converter offset and dead zone at mV inputs; its output impedance into the 2.00 M R_sum branches (200 k until 2026-12-08) — the model drives the RMS node from an ideal source after the square root, so the RMS-node pull toward the three-axis mean and the averaging time-constant shift are **not simulated**: omitted; the RMS-node pull it causes is derived, not simulated (design-review row 27); its own supply rejection, ripple |
| ADXL354 (per axis) | 0 g output as 0.30 of `+3V0REF` (0.9 V / 3.0 V; datasheet: V1P8ANA/2) behind the on-chip 32 kΩ; 400 mV/g (Rev. B Table 1) | **the real part's own supply rejection** (its internal 1.8 V LDO would attenuate `+3V0REF` changes; the model passes them all), noise, 0 g offset and drift, the internal anti-alias filter |
| DGH105Q2R7 cell | C and DC ESR per corner, 8 µA leakage as a resistor (CDE DGH catalog) | **ageing beyond `BANK_AGEING`** (−30 % C, 4× ESR is the end of the rated life), charge redistribution, self-discharge dynamics, the ALD810025 balancing array |
| Discretes | AO4407A (level 1, VGS(th) −2.3 V, RDS(on) 14 mΩ at −6 V, body diode fitted to VSD 0.7 V typ at 1 A), BSS138 (level 1), BAT54 (fitted to the two VF maxima), 1N4148W (common SPICE set), SMAJ11A (breakdown at 12.2 V, no standby leakage) | sub-threshold conduction, leakage beyond IS, temperature |

Everything omits **temperature**: all figures are at 25 °C or at the datasheet's stated
condition, never swept.

**The 22 nF on each LTC1966 output (2026-12-08 reroute, design-review row 28) is in no bench,
on purpose (derived, not simulated).** It is C_AVE / 100, the companion 1966fb asks for when
C_AVE's self-resonance is at or below 1 MHz. The behavioural LTC1966 drives `RMS_*` from an
ideal source after its square root, so a capacitor there does nothing; ADI's model and the
behavioural one both lack the converter's MHz-range output ripple, which is what the companion
shunts; and in the averaging time constant it is 1 % of C_AVE. So every bench takes C_AVE as
the largest capacitor on the converter's output (`Design.averaging_cap()`, which fails if a
second one is ever more than a fiftieth of it), and no figure on this page changes.

Bench assumptions not in the netlist: pack internal resistance 20 mΩ (no Sony figure found;
deliberately low, which overstates inrush); receiver load 1 MΩ on the BNC (not specified in this
repository); RV1 set for Rg_a = 9.87 kΩ (the 1.0 g design nominal with Rf_a = 121 k, G' = 13.26,
since 2026-12-08; it was 10.0 kΩ, G' = 11, with Rf_a = 100 k); JP2 bridged 1–2 unless stated; no
lead or contact inductance. One RV1 setting only: no bench here asks whether RV1 can *reach* the
gain a given sensor needs. `tests/test_netlist.py::test_gain_trim_reaches_the_spin_target_across_the_sensor_sensitivity_spread`
asks that, from the netlist (design-review row 27).

## Real-part models (fab-prep Task 9, 2026-12-07)

**Simulated, not measured.** Task 9 re-runs the benches above with the makers' own models. It
stopped part-way on a finding in the swap cue's worst case (below), which the owner ruled on
(Task 9b), and then finished on the new netlist ("Task 9, continued", at the end).

**The finding (derived from the netlist and the data sheets; checked in ngspice; not a circuit
change).** Three LM339 inverting inputs (U15 pins 4, 6 and 10) sit on `VBAT_SENSE`, and each
sources up to 250 nA (25 °C) / 400 nA (0–70 °C) into its 87.5 kΩ Thevenin (TI SLCS006Z §6.10,
p. 10). `npf_budget.gauge1_cue_min_v()` counts one. The same arithmetic in ngspice reproduces
its **6.647 V / 6.516 V** with one input and gives **6.302 V / 5.963 V** with the netlist's
three. From 5.963 V an end-of-life bank carries 10 mA for 2.7 s and the 5.94 mA
data-sheet-maximum load for 5.3 s (`npf_budget.holdover_eol_s`), against the 11.4 s and
≥ 19.9 s the owner accepted on 2026-12-06; the behavioural swap bench from a 5.963 V cue loses
the marker 3.6 s after removal (the TLV7041 override) and `+5V5` leaves regulation at 5.7 s. A
second, smaller one: SNVS764R p. 11, Figure 6-12 gives the LP2951's *typical* dropout at 10 mA
as ~200 mV (25 °C), above the 117 mV `npf_budget.lp2951_dropout_v()` uses as its worst case
(a linear interpolation between the 100 µA and 100 mA maxima). The nominal 15 s swap still
holds with 200 mV (simulated: `+5V5` ≥ 5.529 V throughout); `V_min_LDO` and the rail-failure
trip window move.

**The ruling, and Task 9b (owner, 2026-12-07: "10× lower divider"; derived, then simulated).**
`R57` / `R58` are now **69.8 k / 10.0 k** (same 7.98 ratio, E96, 1 %; Thevenin 8.747 kΩ, 69.8 k ∥ 10.0 k; was 87.5 kΩ), and
`npf_budget` now counts every comparator input on `VBAT_SENSE` (the count is taken from the
netlist) and carries the LP2951's Figure 6-12 *typical* dropout, 200 mV at 10 mA (`V_min_LDO`
5.8095 V). With the stiffer divider the worst case moves: the tap's Thevenin (70.8 kΩ) is now
the larger, so GAUGE1's own `IN+` at zero current (the data sheet gives no minimum) with `IN−` at
IIO is the low corner, and the other two `IN−` sit at IIB max. Worst-case cue: **6.671 V** at
25 °C, **6.589 V** over 0–70 °C (`gauge1_cue_min_v(3, span)`; without input currents 6.709 /
6.654 V). *Fab-prep Task 5 fix round 1 (2026-12-07; `U4` is the REF30E, controller ruling 1):
with the REF30E's 0.1 % / 15 ppm/°C (SBVS032K pp. 6–7) in place of the REF30's 0.2 % / 50 ppm/°C
the cue is **6.678 V** at 25 °C and **6.612 V** over 0–70 °C (6.716 / 6.677 V without input
currents), and an end-of-life bank carries 10 mA from it for **11.63 s** and 5.94 mA for
**20.27 s** (20.01 s at the 6.011 mA sum). Derived. The figures in the rest of this paragraph and
the bench table below are the REF30-era ones, from 6.589 V; the higher cue only
lengthens them. Fab-prep Task 7 (2026-12-07) re-ran the 15 s swap from 6.612 V: the table's
first row.* The coordinator's estimate of about 6.7 V is the 25 °C corner, or the 0–70 °C one
with `IN+` at IIB − IIO; it is not the worst case. From 6.589 V an end-of-life bank carries
10 mA for **11.26 s** and the 5.94 mA data-sheet load for **19.65 s** (19.33 s at the new
6.03 mA sum, which carries the divider's own +95 µA): **the cue is above the 6.516 V accepted
on 2026-12-06, the 10 mA holdover 0.14 s short of the 11.4 s accepted then**, all of it from the
dropout correction (12.57 s with the old 117 mV). The 11.26 s pairs the 0–70 °C cue with the 25 °C *typical* dropout. SNVS764R Fig. 6-11 adds about 10 % to the dropout by 70 °C, roughly −0.3 s (10.95 s, derived), and the bound below covers that. IIB max is read as a bound on each pin; read as a bound on the pair's average, the cue would be about 10 mV lower, 6.578 V. The owner accepted 11.26 s on 2026-12-07, to be checked on unit 1. The worst-case dropout is not covered: the
100 mA maxima bound it up to 250 mV higher at 25 °C, which would leave 7.3 s (superseded: 8.73 s (25 °C) / ≥ 5.33 s (0–70 °C), Task 7).

| Swap from the worst-case cue, behavioural bench, ngspice (simulated) | Result |
|---|---|
| 15 s absence from **6.612 V** (the REF30E-era cue; re-run 2026-12-12, R6 34.0 k), end-of-life bank, 10 mA | marker held **13.4 s**, then the override reads dead (`VBAT` 5.592 V); `+5V5` 5.288 V lowest, **inside its 5.245 V floor for the whole 15 s** (at 34.8 k it fell below that day's 5.340 V floor from 14.2 s); `VBAT` 5.488 V lowest |
| 15 s absence from **6.589 V**, end-of-life bank, 10 mA | marker held **13.1 s**, then the override reads dead (`VBAT` 5.592 V, `TILT_OUT` 13.5 mV); `+5V5` 5.267 V lowest, below 5.340 V from 13.9 s; `VBAT` 5.467 V lowest |
| 15 s absence from the nominal **6.980 V**, same bank | `+5V5` 5.5294–5.5321 V (2.73 mV ptp), `+3V0REF` 432 µV ptp, `VBAT` 5.858 V lowest, marker held throughout |

The rows from 6.589 V and 6.980 V are at R6 34.8 k. The bench's `+5V5` is the nominal unit's
(5.434 V; 5.533 V then), not the budget's worst case (5.509 V; 5.609 V), which is why it holds
longer than derived (13.20 s from 6.612 V; 11.63 s at 34.8 k).

**How it runs.** `hardware/spice/real/benches.py` takes the bench `run.py` generates for the same
scenario and swaps named parts for the makers' models: ADI's LTC4412 and LTC1966 (LTspice only;
the LTC4412's is encrypted) run in **LTspice 26.0.2.1**, headless on macOS through the app's own
CrossOver wine (`hardware/spice/real/ltspice.py`); TI's TLV7031 and TLV7041 PSpice models run in
**ngspice-47** (`set ngbehavior=ps`). Every other part keeps its behavioural model. Where each
model comes from, its version and its sha256: `hardware/spice/vendor/models.toml`. None is kept
in the repository; REF3030 (TINA-TI, encrypted), TS12A12511 (no model), MCP6004 (Microchip
refused the download) and ADXL354 (none exists) stay behavioural. TI's LP2951 transient model
loads but is not used: it fixes dropout at 380 mV and has no line regulation.

| Bench | Model | Behavioural (this page) | Real-part model |
|---|---|---|---|
| The LTspice conversion itself (nothing swapped), 15 s swap | LTspice 26.0.2.1, behavioural models | ngspice: marker 33.7 ms, release 2.044 s, `+5V5` ptp 2.71 mV, `+3V0REF` ptp 429 µV | marker 34.0 ms, release 2.044 s, `+5V5` ptp 2.68 mV, `+3V0REF` ptp 375 µV. The ptp figures are set by the step at removal and re-seating; the two solvers place their time points differently there |
| §8.4(a)/(b), 15 s swap | ADI LTC4412 (`LTC4412.sub`, LTspice 26.0.2.1) | marker 33.7 ms, release 2.044 s, `VBAT` min 5.8654 V, `PACK_RAW` < 0.5 V at 399 ms | marker 34.1 ms, release 2.044 s, `VBAT` min 5.8657 V, `+5V5` ptp 2.66 mV, `+3V0REF` ptp 379 µV, `PACK_RAW` < 0.5 V at 399 ms. No difference beyond the solver's |
| `SW1` OFF with a pack seated: LTC4412 GATE − GND | ADI LTC4412 | −0.038 V (assumed junction) / −0.043 V (none) | **≥ 0.000 V** over the 124 ms simulated: the model's own GATE follows its GND. The run then stalled ("tolerance relaxed") once the controller's GND had risen to within 1.6 V of its supply, below its operating range, and was stopped. `TILT_OUT` < 50 mV after 1.50 ms. *Completed after Task 9b with gear integration: see "Task 9, continued"* |
| In-band gain, 0.25 g at 2 Hz, 0.1 µF vs 1 µF (cross-simulator check, behavioural LTC1966) | LTspice 26.0.2.1 | ngspice: 636.7 vs 639.8 mV above rest, −0.49 % | 637.0 vs 639.7 mV, −0.42 %; 10 Hz 1146.3 mV (ngspice 1146.2). *Run at the gain before 2026-12-08 (Rf_a 100 k, G' 11.0) and not re-run: the absolute voltages scale with the gain, the ratio compared does not* |
| LTC1966 chain | ADI LTC1966 (`LTC1966.lib`) | — | **Not run.** Its internal 160 pF / 1 kΩ node holds LTspice to sub-microsecond steps; a 12 s bench wrote 424 MB in its first minute and was stopped. Its differential input resistance is 100 MΩ (`RS3`), not the data sheet's 8 MΩ typical, so it could not have tested Finding 3's input recovery as built. *Run after Task 9b as a one-channel bench: see "Task 9, continued"* |
| §8.4(b), 15 s swap | TI TLV7031 for each TLV7032 channel, TI TLV7041 (ngspice, relaxed tolerances†) | same bench at the same tolerances: `PACK_ABSENT` 33.8 ms, release 2.044 s, level 124.006 mV, one `SWAP` edge | `PACK_ABSENT` **34.8 ms**, release 2.044 s, level 124.006 mV flat, one `SWAP` edge. The comparator's inputs cross at the same moment (33.67 / 33.70 ms); TI's output takes 1.08 ms to reach 2.5 V into the hold diode and 2.2 µF, the behavioural 0.17 ms |
| Rails in the same run | TI comparators | `+5V5` ptp 2.88 mV, `+3V0REF` ptp 444 µV | `+5V5` ptp **31.7 mV**, `+3V0REF` ptp **1.57 mV**, both for ~0.2 ms at the moment `PACK_ABSENT` rises. **A model artefact:** TI's output stage has no current limit and charges the hold capacitor at **120 mA** peak; the data sheet's short-circuit current is 29 mA sourcing (SLVSE13J §5.9), and the behavioural LP2951 (no loop dynamics) answers 120 mA with a 30 mV dip. The behavioural comparator draws 27 mA there |

† TI's comparator models switch by `IF()` expressions and stop ngspice ("timestep too small")
at run.py's tolerances the moment a comparator flips. They complete at `reltol=1e-3
abstol=1e-9 vntol=1e-6`, and every comparison with them is against the behavioural bench at
the same tolerances.

## Task 9, continued (2026-12-07, after Task 9b, on the 69.8 k / 10.0 k netlist)

**Simulated, not measured.** Every figure below is a simulation with the makers' models where
named and the behavioural ones elsewhere; each is checked by a test in `tests/test_spice.py`
that skips, saying why, when LTspice, ngspice or a model is absent.

| Bench | Behavioural | Real-part model | Why they differ |
|---|---|---|---|
| First insertion into an empty bank (LTspice, ADI LTC4412) | peak 1.709 A from 2 µs (bound 1.881 A); 419.7 A in the first µs (the input capacitors through the contact); FET on (Vgs < −2 V) at 0.296 s; `+5V5` ≥ 5.340 V at 1.621 s; `VBAT` 7.242 V at 3 s | **1.709 A**; 400.1 A first µs; FET on at 0.297 s; `+5V5` at **1.623 s**; 7.237 V at 3 s; no marker | The peak flows through `Q1`'s body diode while the controller is still unpowered, so agreement there says little about ADI's model; what it tests is the later gate turn-on (0.297 vs 0.296 s) and power-up, which agree within a few mV and ms |
| `SW1` OFF with a pack seated, GATE − GND (ruling C4) | −0.038 V (junction) / −0.043 V | **−0.0001 V** at 1.124 s over the full 1.5 s; `TILT_OUT` < 50 mV from 1.47 ms | ADI's model clamps GATE to its own GND internally; the behavioural model's assumed junction lets the BAT54 set −38 mV. It finishes with `.options method=gear cshunt=1e-15 gmin=1e-10` (84 s) |
| `PACK_PRESENT` thresholds, PACK_F ramp (ngspice, TI TLV7031)‡ | falling 4.9563 V, rising 5.5087 V | falling **4.9580 V**, rising **5.5072 V** (`+5V5` 5.533 V) | TI's model offsets; budget nominal 4.9747 / 5.4900 V at that `+5V5` (the budget carries the hysteresis at its typical) |
| Overlong (60 s) swap, end-of-life bank, TI TLV7041 | override at 19.05 s, `VBAT` 5.5918 V; `+5V5` < 5.340 V at 19.83 s; `TILT_OUT` ≤ 13.5 mV after | **19.06 s**, `VBAT` **5.5908 V**; `+5V5` leaves at 19.82 s; `TILT_OUT` ≤ **18.5 mV**. Re-run 2026-12-07 (fab-prep Task 5 fix round 1, the REF30E's 37 µA in the load split; pack not re-seated at 61 s, where ngspice stopped on the re-insertion edge): **19.02 s**, `VBAT` 5.5908 V, `+5V5` leaves at 19.78 s, `TILT_OUT` ≤ 18.5 mV | TI's output low level into the marker switch; budget window 5.5172–5.6540 V (5.5365–5.6347 V with the REF30E), nominal 5.5971 V |
| LTC1966, X channel, 0.25 g at 2 Hz (`HP_X` 45.29 mV peak; LTspice, `maxstep` 0.1 ms) | 31.582 mV, **−1.38 %** of the true RMS; ripple 6.68 mV p-p | 31.479 mV, **−1.70 %**; ripple 12.99 mV p-p | ADI's model is an implicit RMS (x²/y); the behavioural model averages x² and then takes the root, which halves the ripple. Both read low at 2 Hz: the coupling capacitor accounts for −0.49 % of the behavioural figure (two rows down) and almost none of ADI's; the rest is each converter's averaging of a 2 Hz input |
| Same, 10 Hz (80.90 mV peak) | 56.860 mV, −0.60 %; ripple 2.42 mV p-p | 56.928 mV, **−0.48 %**; ripple 4.87 mV p-p | as above |
| Coupling 0.1 µF vs 1 µF, 2 Hz | −0.49 % | −0.006 % | ADI's model has 100 MΩ across its inputs (`RS3`), so its coupling corner is 0.016 Hz; the data sheet's 8 MΩ typical (the behavioural model) puts it at 0.2 Hz. **The behavioural figure is the one to trust here** |
| Step 0 → 0.25 g at 10 Hz / 2 Hz: one-period mean within 1 % of final | 0.780 s / 1.066 s | **0.427 s / 0.700 s** | The implicit RMS loop settles faster than mean-square-then-root with the same C_AVE |
| Through to `TILT_OUT` at the 0.25 g setting (JP2 2–3) | 2 Hz 2.806 V, 10 Hz 4.852 V | ADI's RMS differences carry through unchanged: **−0.33 %** at 2 Hz, **+0.12 %** at 10 Hz | JP2 changes only the post-RMS gain. *Voltages at the gain before 2026-12-08 (Rf_a 100 k) and not re-run; the percentages do not depend on it* |

‡ TI's ramp stops ngspice ("timestep too small") at the tolerances of the table above; it
finishes at `reltol=3e-3 vntol=1e-5 abstol=1e-8 rshunt=1e12`, and the behavioural run uses the
same.

The single-channel LTC1966 bench (`benches.ltc1966_channel`) does not reproduce the
three-channel swap bench's runaway time steps: with default steps it writes ~1,000 points over
4 s; `maxstep` 0.1 ms and 0.01 ms agree, so 0.1 ms is used.

**Noise (`hardware/spice/noise.py`; ngspice `.noise` for the resistors, the parts' data-sheet
noise injected through the bench's own transfer functions).** The LTC1966 squares, so the chain
is split there; its own noise is not modelled (the data sheet gives none usable).
*Re-run 2026-12-07 (fab-prep Task 7) with the fitted reference, the REF3030E: 51 µVrms over
10 Hz–10 kHz (TI SBVS032K, revised December 2025, p. 6, §6.5), where the bench had used the
REF30's 94 µVrms (p. 8, §6.6). Only the reference's share moves; every total rounds as before
but the wideband one, 394 → 393 µV, and the resting output, 257.78 → 257.75 mV.*

| Point | Band | Simulated rms | Of which |
|---|---|---|---|
| LTC1966 input, `RMSIN_X − BIAS_X` (passband gain 334.6 mV/g) | 2–10 Hz | **18.5 µV** = 55 µg at the passband gain | ADXL354 18.49 µV; REF3030E 0.52 (0.96 with the REF30's figure); MCP6004 HP_X buffer 0.49, VBIAS buffer 0.27; resistors 0.15. **Sensor-limited** |
| same | 0.1 Hz–100 kHz | **393 µV** = 1.17 mg (394 µV, 1.18 mg with the REF30's figure) | ADXL354 392 µV (its 22.5 µg/√Hz to its 1.9 kHz bandwidth, one pole assumed); REF3030E 21 (38 with the REF30's); MCP6004 9.3; resistors 3.8 |
| `TILT_OUT`, from the three converter outputs on | 0.1–10 Hz | **13.6 µV** (10.8 before 2026-12-08) | U10D (SUMV) 9.7, U11A (COMB) 7.8, resistors 4.6 (the three 2.00 M R_sum; 1.6 with 200 k), the rest ≤ 1.5 each |
| same | 0.01 Hz–1 kHz | **17.0 µV** (13.6 before) | U10D 12.2, U11A 9.8, resistors 5.1 |

**A finding from the noise run (simulated; accepted by the controller 2026-12-07 with no
circuit change).** The converter's input bandwidth of at least 1 kHz is mandatory
(`hardware/part-selection.md` §3.1). Between the sensor and the converter there is only the
16 kHz RF shunt, so the LTC1966 measures the sensor's whole noise band, out to its 1.9 kHz bandwidth and beyond: 393 µV rms per axis at rest, of which 294 µV lies between 10 Hz and 2 kHz.
Holding all three converter outputs there moves `TILT_OUT` at rest from 249.84 mV to
**259.38 mV** (+9.5 mV) at the 1 g setting (2026-12-08, Rf_a 121 k and RV1 at its new nominal; it
was 257.75 mV, +7.9 mV, at the old gain, and 257.78 mV with the REF30's figure); JP2's 0.25 g
setting multiplies the post-RMS gain by about four (4.03 at the nominal RV1), so about **+38 mV**
(derived; +32 mV at the old gain). Against the transfer function, +9.5 mV / 4.750 V × 1 g is
**2.0 mg** of equivalent motion (derived). The 1.7 mg the old +7.9 mV gave was read against a
gain (G' 11.0) that would not have put the spin test on 4.670 V with a real sensor; the new nominal
is the gain a 400 mV/g part actually trims to, so 2.0 mg is the better estimate. The interface note's pedestal is 0.250 V with a still
sensor. The figure leans on the one-pole roll-off assumed above 1.9 kHz (254 µV of the 393 come
from above 2 kHz) and on the LTC1966 tracking a 393 µV noise input as it would a tone, which its
data sheet does not characterize at that level. Design decision 2 accepts the baseline offset,
and the design spec's §8.2 acceptance test "Noise floor at rest" measures it.
`docs/interface-note.md` states it beside the pedestal.

**Monte Carlo (`hardware/spice/tolerance.py`; 1000 copies, seed 1; uniform draws inside each
bound, which is a choice: the data sheets give bounds, not distributions).** Re-run 2026-12-07
(fab-prep Task 5 fix round 1) with the REF30E's reference figures; the shared random stream means
every row moved slightly, not only the two that use the reference. `PACK_PRESENT` rising re-run
2026-12-12 at the lower `+5V5`; no other row moved.

| Threshold | min | median | max | npf_budget worst case |
|---|---|---|---|---|
| GAUGE1 cue (`VBAT`, V) | 6.7499 | 7.0506 | 7.3285 | 6.6118 low (all three inputs, 0–70 °C) |
| Rail-fail trip (`VBAT`, V) | 5.5546 | — | 5.6156 | 5.5365 – 5.6347 |
| Marker level (V) | 0.11796 | — | 0.13008 | 0.125 ± 0.025 contract |
| `PACK_PRESENT` rising (PACK_F, V) | 5.3440 | — | 5.6275 | nominal 5.4878; all below the 6.0 V flattest pack |
| `PACK_PRESENT` falling (PACK_F, V) | 4.8166 | — | 5.1195 | nominal 4.9747 |
| `HOLD_TH` / `+5V5` | 0.19625 | — | 0.20246 | 0.19619 – 0.20257 |

GAUGE1's cue, the rail-fail trip and `HOLD_TH` / `+5V5` have worst-case bounds in npf_budget,
and every sample is inside them. The marker level is checked against the contract's
0.125 ± 0.025 V instead, and every sample is inside that too. `PACK_PRESENT` rising and falling
have only nominals in npf_budget; the samples are compared with those nominals and with the
6.0 V flattest pack, and are not checked against a bound. The cue's median sits above its nominal
6.980 V because uniform input currents average 200 nA and lift `IN+` through the tap's
70.8 kΩ; the worst case needs `IN+` at zero, the sampled corner never reaches it.

