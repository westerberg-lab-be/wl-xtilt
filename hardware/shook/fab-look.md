# wl-xshook: the one look before ordering

Written 2026-12-07 (fab-prep Task 7). This page lists, once, what the owner should see before
the order goes to PCBWay: every part that is flagged, and every design item that passes DRC
but deserves a person's eye. **Nothing on this page signs anything off.** The design review's
sign-off (`design-review.md` §7) is the owner's alone.

Every figure is labelled: **cited** (a page or data sheet, with the date it was read),
**derived** (from the committed board or the design's own budget, `hardware/gen/npf_budget.py`)
or **simulated** (`hardware/spice/results.md`). Nothing is measured.

The quote notes are `fab/README.md`; the first unit's bring-up is `bring-up.md`.

## 1. Supply

Stock is as `fab/parts-map.csv` recorded it on 2026-12-07 (DigiKey, Newark, Farnell). Check it
again on the day of the order.

| Part | What | The look |
|---|---|---|
| U12 TI TLV7032QDGKRQ1 (pack-present and hold timer) | **Changed 2026-12-23 (owner)** from TLV7032DGKR, which had no stock (DigiKey 0, 26-week lead). DigiKey **3,093** on 2026-12-23; Newark and Farnell list neither | Resolved. It is the automotive-qualified version: same package, pinout and electrical tables (TI SNOSDA5D against SLVSE13J). The old part is the approved alternate. TI is the only maker and DigiKey the only stock read, so check it again on the day of the order |
| C28, C32, C36, C43 TDK B32529D0225J000 (2.2 µF film) | DigiKey 0 (24-week lead, 1,000 estimated 19-Jul-2027); **Newark and Farnell 2,460 each**. The WIMA alternate (MKS2C042201K00JSSD) is not stocked either | PCBWay can buy it from Newark or Farnell stock. The owner chose TDK 5 % and the wider footprint (2026-12-07) |
| Q1 AO4407A (the ideal diode's FET) | DigiKey: **Not For New Designs**, 29,836 in stock | Covers this order. For later builds DigiKey suggests FDS6679AZ and SI4425DDY-T1-GE3, neither checked against the LTC4412HV's gate drive or the inrush budget |
| C2–C5 CDE DGH105Q2R7 (the 1 F bank) | DigiKey **Active**, 44,440; Newark NO_LONGER_STOCKED (17,681); Farnell NO_LONGER_MANUFACTURED (1) | The distributors disagree on its lifecycle. Covers this order; **confirm the lifecycle with CDE** before later builds |
| R56 YAGEO RT0805BRD071M05L (1.05 MΩ 0.1 %, rail-fail divider) | DigiKey 7,093 | **YAGEO by controller ruling** (2026-12-07): the owner's choice was KOA RN73R2ATTD1054B25 or Stackpole RNCF0805BTE1M05, whichever was stocked, and neither was |
| C1, C8, C11 Murata GRM21BR71H105KA12L | **Obsolete** (Farnell 3,000 left on a full reel) | The order rests on the approved alternate, KEMET C0805C105K5RACTU (Substitutes: Yes) |
| C10, C15, C48–C50, C52 Samsung CL10B105KA8NNNC | No stock anywhere (DigiKey 61-week lead) | Rests on the alternate CL10B105KA8VPNC (DigiKey 34,429) |
| D3, D4, D5, D7 Diodes 1N4148W-7-F | No stock anywhere | Rests on the alternate Vishay 1N4148W-E3-08 |
| D6 Diodes BAT54S-7-F | No stock anywhere | Rests on the alternate Vishay BAT54S-E3-08 |
| U15 TI LM339DR | No stock anywhere (2,500 due 01-Feb-2027) | Rests on the alternate onsemi LM339DR2G |
| U2 ALD810025SCLI | DigiKey Active, not kept in stock (8 weeks); single maker | Rests on ALD's own C grade, ALD810025SCL (DigiKey 92) |
| R55 Vishay PCF0603R-909KBI (909 kΩ 0.1 %) | No DigiKey record; Newark and Farnell 9,150 | The only stocked part of its grade found |
| C7 Samsung CL31B106KAHNNNE | DigiKey 11; Newark 12,000 | Enough |
| U4 TI REF3030EAIDBZR | Single source (TI); DigiKey 2,099 | The fitted reference since fab-prep Task 5 fix round 1 |

No BOM line is missing an MPN, and no part is left to hand-fit: PCBWay places all 159.

The 2026-12-08 reroute added one line: **C53–C55 Murata GRM21B5C1H223JA01L** (22 nF C0G 0805,
at each RMS converter's output), Active, DigiKey 52,338, Newark 22,822, Farnell 21,272 (read
2026-12-08, `fab/sources/parts-evidence-2026-12-08.json`); and a 21st part on the 0.1 µF line
(C56, at the output clamp). Neither needs a look.

**Buy separately: what no BOM carries** (`non-bom-items.csv`; quantities for 5 boards,
derived from its per-board column; `fab/README.md` §1.4):

- **10 shunts**, 2.54 mm, Würth 60900213421 (one strip): JP1 and JP2 each need one, and
  neither has a usable setting without it. Or ask PCBWay to supply and fit two on the
  assembled board, JP1 on 1–2 (±2 g) and JP2 on 1–2 (1.0 g full scale): the owner's choice,
  worded for the order notes in `fab/README.md` §1.
- **5 JST PHR-2 housings and 10 SPH-002T-P0.5S crimps** (plus spares to practise on), J1's
  mating half, for the battery cable and for the bench lead `bring-up.md` uses.
- **A JST PH crimp tool.** Generic pliers risk an intermittent battery connection (the CSV).
- **No stencil** for the assembled board: PCBWay's assembly price includes its own (assembly
  FAQ Q10). Order one only to paste the four bare boards by hand.

The CSV has stock and price for the shunt only (2026-08-17); the rest are unchecked.

## 2. The board

**Before ordering**

- **Vias in pads: 78**, none in the ADXL354's (derived, `routing.md`; 68 after the
  2026-12-08 reroute, 67 before it; round 2 of that review moved each op-amp's own bypass
  beside it and turned the gauge ladder's three top resistors, which hold six of the 78). The order *requires* "All vias filled with resin and capped", a
  board-wide option whose cost PCBWay states only after review (`fab/README.md` §1.1), and the
  special-request note asks for the vias that only overlap a pad to be filled and capped like
  via-in-pad, with flat caps on the 0603 and SOT-23-8 pads.
- **26 vias under the back branding** (28 by a touch count after round 2 of the 2026-12-08 review, 27 after the reroute; `fab/README.md` §4a), tented, not plugged. Expect pinholes or uneven patches
  in the white ink over them, which is cosmetic. Filling and capping every via should make
  them moot, because the mask then lies flat: confirm with PCBWay (`fab/README.md` §4a).
- **Two through-hole rings under PCBWay Advanced's 0.254 mm**: SW1 (EG1218) at **0.250 mm**
  and J1 (JST PH) at **0.225 mm** (derived). Both pass the governing 0.20 mm. This is an
  engineering-review item for PCBWay, not a board change (controller ruling, fab-prep Task 3).
- **23 same-net track pairs closer than JLCPCB's 0.25 mm**, the least 0.05 mm, on 13 nets
  (derived, approximate scan, after round 2 of the 2026-12-08 review; 28 on 14 after the
  reroute, 27 on 12 before it; PCBWay states no figure). They are router doglegs. No electrical
  fault is possible; listed, not changed (`fab/README.md` §4.2).
- **No fiducials, and copper features within 3.5 mm of the edge** (derived, taken to the
  `Edge.Cuts` line): the `AGND` planes at 0.5005 mm, pads at 0.755 mm (D8–D10), courtyards at
  0.455 mm (D8–D10, J1). Ask PCBWay for rails on the two 96 mm edges, with fiducials on them
  (`fab/README.md` §5.2).
- **The drill file is plotted from the place origin**, where PCBWay's screenshot shows
  Absolute, so that the holes line up with the Gerbers. Say so in the order notes
  (`fab/README.md` §1.3).

**Accepted, and worth knowing**

- **The captive bolt under the sensor.** H1 (M2) and U5 (ADXL354) are concentric at
  (24.00, 18.00) on purpose. It is the board's one DRC exception (`courtyards_overlap` 1,
  `npth_inside_courtyard` 1), and the tests allow exactly that pair.
- **The averaging bank overhangs the Detector region by 1.8 mm** since the four film parts
  moved to TDK's 8.3 mm courtyard (fab-prep Task 5b; `floorplan.md`, "As-built region
  extents").
- **`PACK_SENSE` keeps 2.67 mm from the nearest high-pass output (`HP_X`)** since round 2 of
  the 2026-12-08 review (`routing.md`; 2.475 mm by a polygon check of the copper). After the
  reroute it ran within 0.30 mm of `HP_Y` (0.225 mm by polygon); before it, 0.30 mm of `HP_Z`.
  Its length within 3 mm of any high-pass output fell from 22.2 mm after the reroute (11.1 mm
  each by `HP_Y` and `HP_Z`, summed though they overlap) and about 33 mm before it to
  **3.5 mm** (by `HP_X`), so the worst-case pickup bound falls from **≤ 25 mV** (≤ 34 mV
  before the reroute) to **≤ 4 mV** (3.5 mm × 1.115 mV/mm = 3.9 mV), against a **131 mV**
  margin and 130 mV hysteresis (derived, design-review rows 22 and 28). The routes are the
  router's, not chosen: a new placement can move them back, and the 1.0 mm floor is the only
  part held. That floor to the filter nodes (`FA_*`/`FB_*`) is kept by the router's search,
  not by luck of order: 4.05 mm (`FB_Z`) on this board, tested.
- **The VDDIO 8.05 mm allowance is retired.** Task 8b allowed the sensor's VDDIO pin to share
  VSUPPLY's capacitor 8.05 mm away under a 9.25 mm allowance. Task 8c superseded it: VDDIO now
  has its own pair, 0.1 µF at 2.44 mm and 1 µF at 2.47 mm (derived; design-review row 25).
- **The resting output sits above the 0.250 V pedestal once the sensor is fitted**: about
  **+9.5 mV** at 1 g full scale and **+38 mV** at 0.25 g full scale (simulated, re-run
  2026-12-08 at the corrected gain trim, Rf_a 121 k: 259.38 mV at 1 g FS; it was +7.9 / +32 mV
  at the old trim's nominal). The converter reads the sensor's
  own wideband noise, about 393 µV rms per axis, as motion. Design decision 2 accepts the
  offset; `docs/interface-note.md` states it.
- **Holdover from the low-battery cue, at end of life.** From the worst-case cue (**6.612 V**,
  0–70 °C, with the REF30E) an end-of-life bank carries 10 mA for **13.20 s** at the LP2951's
  typical dropout (derived; 11.63 s until `+5V5` came down to 5.434 V on 2026-12-12, design-review row 29; it was 11.26 s with the REF30, which the owner accepted on
  2026-12-07, "check on unit 1"). The data sheet bounds the dropout only at 25 °C and over
  −40 to 125 °C (TI SNVS764R §6.6), so the bound is quoted at one temperature span at a time:
  **10.31 s** with everything at 25 °C (the 25 °C cue, 6.678 V, and the 25 °C dropout bound,
  +250 mV); **≥ 6.90 s** over 0–70 °C (the 6.612 V cue with the −40 to 125 °C bound, +400 mV,
  the only bound that covers 0–70 °C, so conservative) (derived 2026-12-07 from `npf_budget`'s
  `gauge1_cue_min_v()`, `holdover_eol_s()` and `lp2951_dropout_margin_v()`). The behavioural 15 s swap from
  6.612 V holds the marker for **13.4 s**, after which the rail-fail override reads dead; `+5V5`
  stays above its 5.245 V floor for the whole 15 s (simulated, re-run 2026-12-12). So **15 s at end of life from
  the lowest bar relies on the 10 mA design load being pessimistic**. Unit 1's timed swap is
  the check (`bring-up.md`, step 12).

## 3. Silk audit

From the silk graphics on the board (fab-prep Task 6) and the renders of 2026-12-07 (§4):

- **RV1 has no pin-1 mark on the silk.** Its outline is symmetric; pin 1 is shown only by its
  square pad. It is wired as a rheostat (pins 1 and 2
  on `GTRIM_MID`, pin 3 on `AGND`; derived from the board), and its three pins are in line with
  the wiper in the middle, so a part turned end for end gives the same range with the screw
  turning the other way. Check it in PCBWay's placement confirmation anyway.
- **J1's pin-1 mark is unconfirmed.** The JST PH footprint's silk has only a small asymmetry,
  and none shows on the render. The housing is keyed, so the plate's plug cannot go in
  reversed, but the part itself could be placed rotated. Check it in PCBWay's placement
  confirmation.
- **The max-select diodes' references all show above their parts since the 2026-12-08
  reroute; D4's sits 1.95 mm right of its centre** (derived from the
  board; before it, D3's sat below, D4's was hidden and D5's to its right). Read the diode
  row by its cathode brackets, which all three carry, not by the labels.
- **C2–C5 read correctly on the render**: a "+" on the silk beside each, at the left, and the
  part's negative stripe on the right.
- **Thirteen references are hidden on the silk** since round 2 of the 2026-12-08 review: C45,
  C47, R23, R34, R44, R47, R53, R57, R58, R59, R62, R65 and H1 (fourteen after the reroute,
  with C20, the Y-axis high-pass capacitor, which shows again; thirteen before the reroute,
  with D4 in place of R23 and R34; `floorplan.md` names each by function). `fab/shook-assembly-top.pdf` shows every assembled part's reference
  for PCBWay.

## 4. Phase 3 Task 11's visual checks, on the final board

Rendered 2026-12-07 with `kicad-cli pcb render --side top|bottom --quality high
--use-board-stackup-colors` (black mask, white silk) from the committed board. The renders are
in the task's working folder, `.superpowers/sdd/2026-12-06-wl-shook-fab-prep/task-7-render-top.png`
and `task-7-render-bottom.png`, which git ignores; run the command again to see them.

| Check | Result |
|---|---|
| The ADXL354 over a mounting hole | **Yes, by design**: U5 and H1 both at (24.00, 18.00), concentric (derived with pcbnew). The bolt clamps the sensor to the enclosure; it is the DRC exception above. The bottom render shows H1's hole under U5's place |
| The ADXL354's pads past the package outline | **Yes, by 0.70 mm on every side**: the pad envelope is ±3.70 mm against the 6.00 mm body, ±3.00 (derived with pcbnew; the F.Fab outline is drawn at ±3.05 with its 0.1 mm line). `gen_wl_xshook_footprints.py` asserts the 0.70 mm |
| The doubler away from the sensor corner | **Moot**: there is no doubler, and no switcher of any kind, since the NP-F power design (2026-12-06) |

These match the 2026-09-12 results recorded in `docs/CHECKPOINT.md`, now on the regenerated
board.
