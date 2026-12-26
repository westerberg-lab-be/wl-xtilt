# wl-xtilt — handoff, 2026-12-07 (fab prep done: PCBWay outputs, quote notes, bring-up)

> **Renamed 2026-12-23, `wl-shook` → `wl-xshook` → `wl-xtilt`** (owner, both that day): repository,
> folder, Python package, KiCad libraries and the name on the board's back silkscreen. The second
> rename also took `hardware/shook/` to `hardware/tilt/`, the `shook.*` files to `tilt.*`, and the
> output signal from "Shook" to "Tilt" (`SHOOK_OUT` to `TILT_OUT`). Paths quoted from older commits
> still have the old names. Dated specs, plans, reports and
> analysis keep the old name, as does the UUID seed in `hardware/gen/kicad_pcb.py`, on purpose. The
> board was rebuilt through its generators; see "Fab" for the files to send.

**Read this first, then `hardware/README.md` for how to run things.** The work is on branch
**`fab-prep`, local only — it has not been pushed.** It carries the fab preparation
(`docs/superpowers/plans/2026-12-06-wl-shook-fab-prep.md`) ahead of `main`, which already holds
Phase 3's 4-layer board and the NP-F power plan, and it has `origin/main` merged in.
`main` was renamed from `feat/wl-shook-v1` on 2026-08-18; older commit messages and notes still
use the old name.

This is a handoff, not a history. How each defect was found lives in
`hardware/tilt/design-review.md` (rows 1–29); the transferable version in
[`lessons-for-future-projects.md`](lessons-for-future-projects.md); the blow-by-blow in `git log`.
What follows is only what a fresh session needs in order to act.

**Nothing has been fabricated, assembled or measured, and nothing has been quoted or
ordered.** The order is the owner's: `hardware/tilt/fab-look.md` first, then
`hardware/tilt/fab/README.md`. Every figure in this repository is derived
or sourced from a datasheet, or simulated in ngspice and labelled so. Not one is a measurement.
Preserve that distinction in anything you write — several entries below exist only because it was
once blurred.

Design record (renders, decisions, rulings, open gates; predates NP-F power):
<https://claude.ai/code/artifact/9840f907-2eab-4fac-a8b8-d08067168b6a>

---

## State

Every number here was read from the files on 2026-12-06, after the last commit of the NP-F plan, unless a row says it was updated since (fab-prep, 2026-12-07).

| | |
|---|---|
| Schematic | 4 sheets, ERC **0** (`kicad-cli sch erc --exit-code-violations`) |
| Value change, 2026-12-12 | **Owner-approved, before the order** (design-review row 29; derived unless it says simulated, nothing measured). The LP2951's feedback resistor (`+5V5`→`LDO_FB`, `R6`) **34.8 k → 34.0 k**: `+5V5` is 5.434 V nominal (was 5.533 V), because the three LTC1966 stop at 5.5 V. The reference's spread gives 5.245–5.509 V; the 1 % resistors on top reach 5.595 V, so an extreme unit can still exceed 5.5 V. Copper, Gerbers, drill, centroid and assembly drawing unchanged; **only the BOM has to be uploaded again** |
| Value change, 2026-12-08 | **Owner-approved, before the order; found by an independent pre-order review** (design-review row 27; every figure derived, nothing measured). Rf_a (`GTRIM_FB`→`COMB`) **100 k → 121 k**: the trim had been centred on the sensor's full 400 mV/g, but its own 32 kΩ output resistance against the 169 kΩ high-pass passes 0.8366 of it, so a 368 mV/g part was out of reach; G' is now 10.26–16.01 against 12.28–14.41 needed, nominal at RV1 ≈ 1.81 kΩ (~36 %). R_sum (`RMS_n`→`SUMV_AVG`) **200 k → 2.00 M**: the max selector reads the RMS nodes directly, and 200 k pulled each toward the mean by 30 %; now 4 %. R_fs stays 3.01 k; the 0.25 g setting centres a nominal part but leaves the sensitivity extremes ~3 % outside (stated limitation). Board regenerated end to end: copper identical (the board file differs only in the four Value fields), DRC unchanged. Simulated figures that scale with the post-RMS gain were re-run (`hardware/spice/results.md`, "Re-run 2026-12-08") |
| BOM | `tilt-bom.csv`: **77 lines, 161 components** (`sum(Qty)`); 33 lines carry an MPN (2026-12-08 reroute, design-review row 28: a 22 nF C0G line, Murata GRM21B5C1H223JA01L, ×3 at the RMS converters' outputs, and one more 0.1 µF at the output clamp (that line now 21); was 76 / 157 / 32. 2026-12-08: Rf_a's 121 k became a line of its own, design-review row 27; was 75. Fab-prep Task 8c, 2026-12-07: the ADXL354's Figure 58 capacitors added five parts and one line; was 74 / 152 / 31). Sixteen columns, grouped by Value, Footprint and MPN (command in `hardware/README.md`). **Not locked**; stock, price and lead time empty |
| Board | 4 layers (`F.Cu` signal / `In1.Cu` ground / `In2.Cu` ground / `B.Cu` signal). **165 footprints** (161 components + 4 mounting holes; 161 / 156 / 152 before the 2026-12-08 reroute and fab-prep Task 8c). **88 of 88 nets routed; DRC of the committed, filled board: 0 unconnected.** **Re-routed 2026-12-08** (owner-approved layout-review fixes, design-review row 28; derived from the board, nothing measured): a 22 nF C0G beside each LTC1966's OUT (1.1 mm of track, no via), a 0.1 µF beside the output clamp's `+5V5` pin (0.98 mm), each IC's supply bypass laid first (the three LTC1966 V+ loops 2.81 / 2.96 / 2.79 mm, no via; U8's was 12.6 mm with layer changes), no track or via within 2.5 mm of a mounting hole's centre on either outer layer (a KiCad rule area on each; the sensor's own pads round `H1` the one exception), OUT → averaging cap 16.4 / 20.3 / 42.6 mm (was 18.6 / 21.1 / 58.1). 1956 segments, 3810 mm of track, 481 vias; vias in SMD pads 68 (was 67), none in the sensor's; silkscreen 151 of 165 references shown, 14 hidden. **Round 2 of that review, the same day** (owner-approved, placement only, design-review row 28; derived, nothing measured): each MCP6004's own 0.1 µF stands beside its pin 4, 0.75 mm of track each with no via (on round 1's board 18.8 / 47.6 / 56.6 mm with four to eight vias), and the gauge ladder's three top resistors are turned 180° so the board closes. On the re-routed board: 22 nF and LTC1966 bypass figures held (1.1 mm, 2.79–2.96 mm, no via), OUT → averaging cap 16.4 / 20.6 / 59.7 mm, `PACK_SENSE` 2.67 mm from the nearest high-pass output (`HP_X`), its pickup bound ≤ 4 mV (was ≤ 25 mV); 1960 segments, 3827 mm of track, 484 vias; vias in SMD pads 78, none in the sensor's; silkscreen 152 of 165 shown, 13 hidden. The sentences before this round describe round 1; the paragraph below describes the board before the reroute. **DRC at zero violations (fab-prep Task 3, 2026-12-06)**: the board's own DRC and the fab DFM check (`hardware/gen/dfm_check.py`) each report only `courtyards_overlap` 1 and `npth_inside_courtyard` 1, the deliberate `H1`/`U5` bolt-under-sensor pair, the one exception `tests/test_placement.py` allows. Silkscreen: 0.8 mm references with a 0.15 mm stroke, 148 of 161 shown, 13 hidden for want of a clear place (Task 8c board). 2165 segments, 4386 mm of track, 542 vias (`routing.md`). The board was regenerated in fab-prep Task 5b, 2026-12-07, when the four 2.2 µF film parts moved to TDK B32529's 8.3 mm courtyard. The averaging bank now overhangs the Detector region's left edge by 1.8 mm, and the parts below it and beside `C43` moved 0.6 mm (`floorplan.md`, "As-built region extents"). The re-route moved `PACK_SENSE` (derived from the board, `routing.md`): 93.8 → 115.0 mm long; closest same-layer approach to a high-impedance filter node (`FA_*`/`FB_*`) 10.23 → 1.86 mm (FA_Y; floor 1.0 mm, tested); to a high-pass output 10.43 mm (HP_Y) → 0.30 mm (HP_Z). Disclosed, not re-routed (controller ruling): `PACK_SENSE` is a DC level from 0.75 MΩ that moves only at a pack swap, and the derived worst-case pickup from `HP_Z` is ≤ 34 mV against a 131 mV margin and 130 mV hysteresis (design-review row 22). Before that it was 2167 / 4119 mm / 507, after Task 5 fix round 1's `R56` 0805 change. Each ground plane is filled as one polygon. Two full regenerations are byte-identical. Routing closed on attempt 3 of 4 with no rip-up repair. The router now prunes ground-drop track that ends on nothing (`prune_pour_tails()`): this placement left one 10-segment `AGND` tail, which DRC read as `track_dangling`. Vias still in SMD pads: 67, down from 73, none in the sensor's. Routing remains chaotic in placement; expect a placement change to need care |
| Parts | `hardware/tilt/fab/parts-map.csv` (fab-prep Task 5): every BOM line's maker part for the PCBWay turnkey order, with checked alternates and the evidence in `hardware/tilt/fab/sources/parts-evidence-2026-12-07.json` (and `parts-evidence-2026-12-08.json` for the 121 k and 2.00 M rows the 2026-12-08 value change added; each row's `Checked` date names its file). Its `Open` column holds the one owner item still open — `TLV7032DGKR` (`U12`), not stocked and not second-sourced — for Task 7's fab-look. The 2.2 µF film (`C28`, `C32`, `C36`, `C43`) was closed by owner decision on 2026-12-07 (fab-prep Task 5b, "TDK 5 %, widen footprint"): it is now TDK `B32529D0225J000` (Newark and Farnell 2,460 each; DigiKey 0). It sits on the project-library footprint `wl-xtilt:C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529`, with WIMA `MKS2C042201K00JSSD` as the alternate. KEMET `MMK5225J63J06L4BULK` was checked and not listed: KEMET marks it Obsolete, and its documents do not name PET. TDK's insulation time constant is ≥ 1250 s (data sheet p.19), the figure the hold budget already used |
| Power | Sony NP-F 2S pack on an external plate → `SMAJ11A` TVS → ferrite + 1 µF → LTC4412HV ideal diode + AO4407A → 4.7 Ω inrush → four 1 F supercapacitors in series (ALD810025 balancing) → `SW1` (E-Switch EG1218) → `VBAT` → LP2951 → `+5V5`. No switcher, no USB, no charger anywhere |
| Budgets (derived) | `hardware/gen/npf_budget.py` (`python3 hardware/gen/npf_budget.py` prints them): design load 10 mA; `+5V5` 5.434 V nominal (R6 34.0 k since 2026-12-12); `V_min_LDO` 5.7095 V (LP2951 typical dropout); bank needs 0.124 F, has 0.158 F at end of life; inrush ≤ 1.88 A, 49 mV drop; OFF drain 11.8 µA of 20 µA; marker 124 mV; hold 1.60–2.69 s for absences ≥ 0.1 s (shorter between the ~60 ms detection edge and ~70 ms: `knockout_hold_edge_s()`); worst-case swap cue (not in the printout: the input count comes from the netlist, so `tests/test_netlist.py::test_the_swap_cue_counts_every_comparator_input_on_vbat_sense` computes it) 6.612 V (three LM339 inputs on `VBAT_SENSE`, now 69.8 k / 10.0 k, Task 9b; `U4` the REF30E, fab-prep Task 5 fix round 1, 2026-12-07 — it was 6.589 V with the REF30's figures) → 13.20 s at 10 mA, 22.64 s at the 6.01 mA datasheet-maximum sum (11.63 / 20.01 s until the 2026-12-12 rail change), end of life; at the LP2951 dropout's bound, 10.31 s with everything at 25 °C and ≥ 6.90 s over 0–70 °C (`gauge1_cue_min_v(n, span)`, `holdover_eol_s()`); it was 6.516 V → 11.4 s on one input and a 117 mV dropout; 11.26 s accepted by the owner 2026-12-07, checked on unit 1 |
| Fab | **`hardware/tilt/fab/`** (fab-prep Tasks 6–7, 2026-12-07), for **PCBWay alone** (owner, 2026-12-06: 5 boards, 1 assembled, turnkey; JLCPCB not ordered). Gerbers and one drill file plotted from the lower-left place origin, `tilt-gerber.zip`, `tilt-pos.csv`, PCBWay's BOM (**69 lines, 159 parts**; 67 until the 2026-12-08 value change, 68 / 155 until the same day's reroute) and centroid (**137 SMD parts**), and `tilt-assembly-top.pdf` (every assembled part's reference; 13 are hidden on the silk). `python3 hardware/gen/export_fab.py` regenerates them byte for byte; `tests/test_export_fab.py` holds them current with the board. `fab/README.md` is the PCBWay quote form and the DFM table; `fab-dfm.kicad_dru` (renamed from `jlc-dfm.kicad_dru`) holds the governing figures. `hardware/tilt/fab-look.md` is the owner's one look; `hardware/tilt/bring-up.md` the first unit's bring-up; `hardware/tilt/first-article/tilt-print-1to1-top.pdf` the 1:1 print sheet (`hardware/gen/print_sheet.py`) |
| Simulation | ngspice, `tests/test_spice.py` (runs only where ngspice is installed), results in `hardware/spice/results.md` — **simulated, not measured** |
| Output contract | Unchanged, plus the **swap marker**: 0.125 V ± 25 mV while no pack is seated and ~2 s after one is (`docs/interface-note.md`). **Since 2026-12-14 the BNC feeds the booth sensor hub (`wl-xmultitap`), not `wl-sync` directly**; the hub path adds a −5.0 V "not measured" level to the record, which is not 0 V dead (note rewritten 2026-12-23) |
| Enclosure | Base + lid only. NP-F plate (Adafruit 2089, provisional) on a wing on the base's +X wall with captive nuts; bay, hatch and USB port gone; base 110.8 × 96 × 111.95 mm. **Base fixed 2026-12-12** (0.5 mm side gap, reliefs in two bosses under leads; `enclosure/README.md`, "Not yet in this generator"): discard parts generated before it. **Un-mirrored in Y on 2026-12-06**: since enclosure Task 12 the bosses had missed the board's holes (KiCad's board frame is y-down) — `enclosure/README.md`, "NP-F power" |
| Tests | **385 passed** (2026-12-12), 0 xfailed, 0 skipped; before that 365 (`python3 -m pytest -q`, serially, with ngspice and kicad-cli 10.0.5 installed; 2026-12-08, the value change's three new tests; 362 on 2026-12-07, fab-prep Task 7; 218 on 2026-12-06). ERC 0; board DRC and the DFM check each report only the `H1`/`U5` pair, 0 unconnected; `export_fab.py` and `print_sheet.py` regenerate the committed files byte for byte |

## What NP-F power decided (2026-12-06)

The binding spec is `docs/superpowers/specs/2026-12-06-wl-shook-npf-power-design.md` (with its
dated correction notes); the plan is `docs/superpowers/plans/2026-12-06-wl-shook-npf-power.md`,
Tasks 1–8, all complete. In short:

- **Power** from any NP-F size on one external plate; charging moves off the device. The
  original spec's §5, decision 7 and the USB/charge §6 rows carry dated supersession notes.
- **Hot swap.** The bank is upstream of `SW1` and sized for 15 s from the lowest gauge bar
  (GAUGE1, 6.98 V realized), at end of life. The gauge reads 2S through a halved divider.
  *Final review, 2026-12-06:* at the cue's worst-case low (6.516 V) the end-of-life bank gives
  11.4 s at the 10 mA floor and ≥ 19.9 s at the datasheet load, so 15 s at end of life relies on
  the floor being pessimistic (derived; design-review row 20). **Owner accepted this on
  2026-12-06** — no threshold change; the first unit's timed 15 s swap (original spec §8.2a)
  is the check. The bank stays charged with `SW1`
  OFF and the pack out (8.8 J at 8.4 V): meter it before reaching in (`enclosure/README.md`).
- **Swap marker** on the existing BNC: comparator A on `PACK_SENSE` → `PACK_ABSENT`; a hold
  timer (1N4148W set diode ∥ 576 k, 2.2 µF film); comparator B → `SWAP`; a TS12A12511 puts
  `MARK_V` (≈124 mV) on the output buffer's input. Absences under ~60 ms are not marked; those
  between ~60 and ~70 ms are marked but may hold less than 1 s (the detection-edge exception,
  NP-F spec §6.1 ruling note); no marker at power-on with a pack seated.
- **Rail-failure override** (added on simulated evidence): a TLV7041 on `VBAT` pulls `MARK_V` to
  ground before `+5V5` leaves regulation, so an overlong swap reads dead, not as a swap.
- **LTC1966 input coupling 1 µF → 0.1 µF**, so the output returns to rest after a swap at the
  0.25 g setting too (simulated in-band change −0.49 % at 2 Hz).
- **LTC4412HV GATE protection**: BAT54 clamp plus 100 Ω / 1 µF snubber, `GND_SW` → `PACK_ID`.
- **`SW1`** is an EG1218, 9.5 mm below the lid's surface: a tool or fingernail switch.
- **Plate contacts** are shown dead after removal with `SW1` ON only (simulated); with `SW1` OFF
  and the bank charged `PACK_RAW` may sit at a µA-limited ~0.4 V to several volts (derived,
  open; design-review row 19). The LTC4412HV GATE is inside its full rating in all four
  pack/switch states, on paper (row 19).
- **Plate retention:** mount the plate so the pack slides in downward; Adafruit 2089's latch is
  unverified (`enclosure/README.md`). **Lead polarity:** meter the cut lead before crimping,
  `J1` pin 1 = pack + (`enclosure/README.md`).
- **Board**: BNC plug-nut keep-out (nothing taller than 3.18 mm within 8.25 mm of the BNC axis;
  MIL-STD-348B dimension S).
- Review rows 18–24 in `hardware/tilt/design-review.md`; first-built-unit bench steps in the
  original spec's new §8.2a.

---

## Do this next

1. **The owner's items** (next section). None blocks Task 11, but the plate choice and the
   pack mass decide whether the box as modelled is the box that gets printed.
2. **Phase 3 Task 10 — retire the island stitcher. DONE 2026-12-06 (fab-prep Task 1).** Each
   ground plane fills as **one polygon** (`In1.Cu` and `In2.Cu`, 5634.2 mm² each then; 5629.3 since
   fab-prep Task 3 cut both planes back 0.4 mm from the four bolt holes; measured with
   `zone_fill_summary()`; asserted every run by
   `test_each_ground_plane_filled_as_exactly_one_polygon`), so there is nothing to stitch, and
   `stitch_ground_islands.py` is deleted (nothing imported it). `repair_pour_islands()` is the
   same question inside the router, still gated off (design-review row 16).
3. **Phase 3 Task 11 — fab outputs. DONE 2026-12-07 (fab-prep Tasks 6–7).** `hardware/tilt/fab/`
   exists (State, "Fab"). Its three visual checks were re-run on the final board, rendered
   2026-12-07: `U5` and `H1` concentric at (24.00, 18.00), by design; `U5`'s pads 0.70 mm past
   its body, by design; the doubler check moot (`fab-look.md` §4; design-review row 26). The two
   Phase 3 Task 9 review findings about files generated from the board no longer reach the
   order: PCBWay's BOM takes each MPN from `fab/parts-map.csv`, not from the footprints, and
   `TP1`/`TP2` are copper only and in neither PCBWay file. **DRC on the filled board: 0
   unconnected**, only the `H1`/`U5` exception; re-check after any regeneration. The
   design-review §7 MSOP-vs-"SOIC or TSSOP" reading still covers **three** 0.65 mm parts, not one
   (LTC1966, TLV7032, TS12A12511 — §3's note); §7 is the owner's.
4. **The owner's look and the order** (`hardware/tilt/fab-look.md`, then `fab/README.md`):
   nothing is quoted or ordered from here.
5. **The final whole-branch review** of `fab-prep`, then `superpowers:finishing-a-development-branch`.
   The branch is local only; push it before anything else depends on it.

## Open items for the owner

One line each; the reasoning is where each points.

- **The board clamp and the lid: check on the first box (2026-12-25).** Four Ganter GN 616-M5 spring plungers (one KSN beside the sensor, three KN) replaced the printed pillar, and six M2 × 10 screws hold the lid (owner: "Print first, with spring", drawing approved). Calculated, not measured (`enclosure/README.md`, "The board's four spring plungers"). Check that no corner of the board rocks, that the plunger clears the sensor, and that ON is where the mark says; weigh the assembled board. Plunger price and delivery are not known yet.
- **Pack mass on the chair:** up to 348 g (an F970 plus the plate) hangs off one side of a resin box bolted to the chair; the coupling is yours (NP-F spec §2, `enclosure/README.md`).
- **NP-F plate choice and rating:** Adafruit 2089 is provisional — no current rating published, F970 not named, no dimensioned drawing.
- **Inrush data:** the 1.88 A bound comes from `J1`'s 2 A rating because Sony publishes no pack-protection data.
- **`SW1` needs a tool or fingernail** through a 10.1 × 5.6 mm lid slot; a printed slider cap needs a retention nobody has specified.
- **Implementation record:** each task's brief, report and the ledger of rulings are committed in `docs/superpowers/reports/2026-12-06-wl-shook-npf-power/`.
- **Packs with their own USB port — ruled 2026-12-06: port-less packs only.** `wl-juicer`'s local, unpushed branch `wl-juicer-build` (design spec §7.3, owner ruling R-L56 4) disqualifies any NP-F pack with a USB or other port, because a cable on a seated pack re-creates the mains bond this box's USB port used to. Since 2026-12-06 (final review) `docs/interface-note.md`'s grounding row and swap rule say the same for `wl-xtilt` — port-less packs only, never a cable in a seated pack's port — the owner's ruling, 2026-12-06 (design-review §6 item 9). Closed.
- **`wl-sync`, real-time swap detection:** a level detector for the 0.125 V marker on `wl-sync`'s side, if swaps must be acted on live. Recording needs nothing. A request to raise there, not built here.
- **`wl-juicer`, recording NP-F:** its `main` and `origin/wl-juicer-build` (`fab3534`, 2026-11-07) still give a 2S2P pack; only the **local, unpushed** `wl-juicer-build` (69 commits ahead of `origin/wl-juicer-build` as of 2026-12-06) takes two NP-F packs (§7.3). The item is that branch being pushed and reaching `main`. That same §7.3 cites this repository's interface note for the USB hazard; this plan had removed it from the note, and since 2026-12-06 (final review) the note states it again for ported packs ("Grounding with an NP-F pack").
- **`wl-works`, the checklist line:** `wl-shook USB … DISCONNECTED` was handed over in this repository's interface note but has not been carried into any `wl-works` branch as of 2026-12-06 (`git grep -i -w wl-shook` over every ref finds nothing). When a pre-session checklist is written there, it should carry `wl-xtilt pack … SWAP AT 1 BAR, BETWEEN TRIALS` (`docs/interface-note.md`), not the USB line. Not changed from here.
- **Phase 3 Tasks 10 and 11** are done (fab-prep Tasks 1, 6 and 7).
- **Before ordering, `hardware/tilt/fab-look.md`** (fab-prep Task 7, 2026-12-07). In short: **`U12` is TLV7032QDGKRQ1 since 2026-12-23** (owner), because TLV7032DGKR had no stock: same package, pinout and electrical tables, 3,093 at DigiKey that day; the order **requires filled-and-capped vias** for the 78 in SMD pads (cost quoted only after PCBWay's review); **1 assembled of 5 is to be confirmed** with PCBWay, not assumed; ask for **rails and fiducials** (copper features within 3.5 mm of the edge: the planes at 0.5005 mm, pads at 0.755 mm; no fiducials on the board); **buy separately** the 10 shunts, 5 PHR-2 housings, 10 crimps and a JST PH crimp tool that no BOM carries, or ask PCBWay to fit the shunts (`fab/README.md` §1, §1.4); PCBWay's engineering review of the SW1/J1 rings and 23 same-net gaps; and the parts resting on approved alternates (`fab-look.md` §1).
- **Holdover at end of life** (design-review row 20): 13.20 s at 10 mA from the REF30E-era worst-case cue (6.612 V; derived; 11.63 s until the 2026-12-12 rail change) at the LP2951's typical dropout; at the dropout's bound, 10.31 s with everything at 25 °C and ≥ 6.90 s over 0–70 °C (the −40 to 125 °C bound; conservative). Accepted on 2026-12-07 as "check on unit 1": `hardware/tilt/bring-up.md` steps 4 and 12.
- **`design-review.md` §7, the sign-off**: signed by the owner on 2026-12-23. The PCBWay order is planned for January 2027; recheck stock on the day.
- **Bench items on the first built unit** — the original spec's §8.2a, listed next.

## Bench items for the first built unit

**`hardware/tilt/bring-up.md`** (fab-prep Task 7) is the order to power the first board in,
section by section from a current-limited supply, with each step's expected values and stop
condition. It adds the floating-ground test (battery only, BNC to the DAQ only, then a control
with an earthed probe; credited to `wl-juicer`), `+3V0REF` ringing with six MLCCs on the
REF30E, `C51.2`'s via-in-pad, the LP2951 dropout at 10 mA, and the noise floor at rest in
milli-g. The NP-F items are all in the original spec's §8.2a, with criteria and the simulated
figure each is compared with:

- the timed 15 s swap from a pack at the GAUGE1 threshold, BNC recorded: rails, marker level and hold, return to rest at **both** `JP2` settings;
- the OFF-state pack current with `SW1` OFF (≤ 20 µA; 11.8 µA derived);
- the LTC1966 input impedance assumption behind the 0.1 µF change (≥ 6.2 MΩ keeps the in-band change < 1 %);
- the output during an absence longer than ~80 s, once `+5V5` is below 1.6 V (the model showed up to 131 mV);
- the BNC jack height (13.70 mm, sourced: Amphenol `112404`'s own drawing, 18.20 mm overall less 4.50 mm pin protrusion, `gen_tilt_detector.py`'s 2026-08-17 note; it equals the original TE part's) behind the plug-nut keep-out — a first-article check that a real plug mates, not a check of the height;
- the plate screw length (plate thickness at the holes is unpublished) and the captive nuts' retention with the plate off;
- the plate's current rating and F970 fit (Adafruit 2089 unverified);
- the 1.88 A inrush bound (no Sony protection data);
- the BAT54 clamp's margin at cold (25 °C figure only);
- `PACK_RAW` with `SW1` OFF, pack out, bank charged (derived ~0.4 V to several volts, µA-limited; no criterion set);
- plate orientation and pack retention: the pack slides in downward; whether Adafruit 2089 latches is unverified.

The LTC4412HV GATE ~8 V above its own GND with the pack absent and the bank charged, once listed here, is **closed on paper** (2026-12-06): GATE's rating is relative to the higher of VIN and SENSE, and there it sits below SENSE (design-review row 19).

**Carried, not blocking:** the old note that `enclosure/README.md`'s lid-opening constraints were
keyed to the designators `J3`, `SW1`, `SW2` is discharged. `J3` did drift (it is `J2` now); those
lines are in the Task 12d history section, and the live lid openings resolve by footprint id
(`enclosure/README.md`, "The lid openings, on the regenerated board").

**Then, in rough order of value:**

1. **Close the unsourced hardware.** Still open: the **captive panel screws** (blocked on the
   chair bracket, which spec §7.3 assigns to the owner; the bushing half is closed,
   `BUSHING_D_MM` = 3.30 mm, Tappex `002M2`) and **light pipes** for the three flat 1206 gauge
   LEDs `D8`–`D10`. The cell spring contact, hatch retention, the THT-indicator light pipe and
   the USB-C sealing plug left with the 18650, the hatch and the port. See `enclosure/README.md`'s
   "Sourcing pass on the unselected hardware".
2. **Procurement columns** — stock, price, lead time, lifecycle on all 77 lines. Left until near
   ordering on purpose; the data is volatile.

---

### Discharged: the Phase 3 entry criteria

**Everything from here to the end of this section is history, kept because the reasoning was
sound and a reader needs to know these gates were closed rather than forgotten.** All three
staleness criteria below closed on 2026-09-13 when Task 9 regenerated the board: it now contains
all 142 components, and `tests/test_board_agrees_with_schematic.py` asserts board-vs-schematic
agreement on every value and footprint on every suite run, which is the durable form of what
these three criteria checked by hand.

**Phase 2 is complete; Phase 3 is the 4-layer board.** Read
`docs/superpowers/specs/2026-08-17-wl-shook-4layer-emc-design.md` §5 and the Phase 2 plan's
"Why Phase 2 does not touch the board." Phase 2 (tasks 1–8, 2026-09-12) added the EMC/shielding
features spec §4 asks for — shield-bond pad, doubler LC, output RF filter, front-end RC filters,
USB CM choke/TVS — entirely as **schematic** edits. It deliberately never ran `gen_tilt_pcb.py`,
`tilt_router.py`, `fill_zones.py` or `stitch_ground_islands.py` (since deleted): Phase 3 re-routes this board
wholesale for the new stackup, and routing it twice buys nothing.

**Task 11 Steps 1–2 (fab outputs) is superseded, not skipped.** The section below used to send a
fresh session straight at gerbers; it predated the 4-layer spec by one day and would have produced
fab artifacts for a board Phase 3 re-routes out from under them. Step 2's three eyeball checks
*were* run, though — on 2026-09-12, against the still-current (Phase 1) board, and all three pass.
Two of them close numerically rather than by eye, independently re-verified against the live
`tilt.kicad_pcb` and `hardware/gen/gen_wl_xtilt_footprints.py` while writing this entry:

| Check | Result |
|---|---|
| ADXL354 sits over a mounting hole | `U5` and `H1` are both at (24.00, 18.00) — concentric, not merely near |
| Pads extend past the package outline | pad envelope ±3.70 mm against a 6.00 mm body (±3.00) — **0.70 mm** of toe on every side, and `gen_wl_xtilt_footprints.py:246` asserts that figure (`assert abs(_OUTER - BODY_HALF - 0.70) < 1e-9`) |
| Doubler not near the sensor corner | `U2` at (70.80, 62.30), **64.44 mm** from `U5` — diagonally opposite |

Gerbers were deliberately **not** generated. `hardware/tilt/fab/` still does not exist, and
that is now load-bearing: it is what makes every deferral below safe, because no fabrication
artifact has ever been produced from a board that disagrees with the schematic.

> **2026-12-07 (fab-prep Task 7): `fab/` now exists**, so the argument above no longer holds by
> absence. Two tests replace it, both run on every suite run:
> `tests/test_board_agrees_with_schematic.py` (the board and the schematic agree on every value
> and footprint) and `tests/test_export_fab.py` (every file in `fab/` is what `export_fab.py`
> writes from the committed board, byte for byte, so no fab file can outlive a board change).

**Phase 3 entry criteria — the board is stale in three distinct ways, and all three must close
before any fab output is generated.** "Stale" here does not mean "old"; it means the board file,
the schematic and the BOM now disagree with each other in ways a person ordering parts or
reading a designator off silkscreen would not expect:

1. **The board does not contain the thirteen parts Phase 2 added.** 133 footprints in
   `tilt.kicad_pcb` against 142 components in the schematic/BOM (`wc -l hardware/tilt/tilt-bom.csv`
   → 66 lines, 65 data rows, Qty sums to 142). The schematic and BOM have them; the `.kicad_pcb`
   does not, because Phase 2 is schematic-only by design. Phase 3's regeneration picks them up
   from the netlist automatically — **provided `gen_tilt_pcb.py`'s `role_refs` lists are updated
   first**; see `hardware/tilt/floorplan.md`'s "Phase 3 placement constraints" section, which
   this criterion depends on and does not repeat here.
2. **The schematic/PCB *value* desync — 67 references, not the 15 spec §5.3 enumerates.**
   Re-derived mechanically on 2026-09-12 (final whole-branch review), not by hand: every
   footprint's `(property "Value" ...)` in `tilt.kicad_pcb` diffed against the same
   designator's schematic `Value` via `tests/test_bom.py`'s own `parse_placed_parts()`. 129
   designators exist in both files; **67 of them disagree.** §5.3's own count of 15 was correct
   when it was written — Phase 2's reference cascade added the other 52, because a designator
   that moves takes a *different part's* value with it. **Do not work from §5.3's enumeration
   table.** It is wrong on content as well as on count: it maps board `D1` = `1N5817` to
   schematic `B5817W`, but schematic `D1` is now the USB-input TVS (`TVS 5.5V`, `D_SMA`) and the
   Schottky it means is schematic `D2`. Re-derive, do not transcribe.
3. **A schematic/PCB *footprint* desync §5.3 does not mention at all — 15 references, not
   `C4`/`C5`.** Same mechanical derivation as item 2, same run. §5.3 lists *values* only, and
   this criterion previously named only the two capacitors Task 2 moved from
   `Capacitor_SMD:C_1206_3216Metric` to `Capacitor_SMD:C_1210_3225Metric` (spec §3.6 — a 16 V
   X5R 1206 at `VDBL_RAW`'s ~8.4 V bias loses 50–70% of its marked capacitance). The real set is
   `C4`, `C5`, `C6`, `C7`, `C8`, `C15`, `C16`, `C19`, `C21`, `C24`, `C35`, `D1`, `D5`, `D6`,
   `D10`.

   **Seven of those fifteen are through-hole ↔ surface-mount flips**, not package-size changes:
   board `C15`/`C16`/`C19` are WIMA box-film THT where the schematic says 0603 SMD, board
   `C21`/`C24`/`C35` are 0603 SMD where the schematic says box-film THT, and board `D10` is a
   5 mm THT LED where the schematic says `LED_1206`. The remaining three diode rows change SMD
   outline (`D1` SOD-123→SMA, `D5` SOT-23→SOD-123, `D6` LED_1206→SOT-23). **A drilled hole where
   the schematic expects a land, or a land where it expects a hole, is not a value mismatch a
   BOM edit can absorb.**

   This criterion's own warning applied to itself: it said that reconciling values alone leaves
   a 1206 land pattern under a 1210 part, while itself under-counting the footprint set by
   thirteen. The union of items 2 and 3 is **69 references** of the 129 shared — more than half
   the board.

   **The sharpest consequence, worth stating on its own:** `D1` now means the USB-input TVS in
   the schematic and the BOM, and the `1N5817`-family Schottky doubler diode on the board — the
   same designator, two different parts, depending on which file you read. A build sheet that
   mixes a reference from the BOM with a coordinate from the board can send someone to solder the
   wrong part at the wrong location without any tool objecting.

   **No test covers any of this.** `tests/test_bom.py`'s `parse_placed_parts()` reads only
   `.kicad_sch`, so nothing can see a `.kicad_pcb` that disagrees with the schematic — on value,
   footprint, or which physical part a designator now names. Phase 3 must add that test, and it
   has to **compare `Value` AND `Footprint` across the full shared reference set, derived from
   the two files**, not work from §5.3's enumeration table or from the lists in items 2–3 above.
   Those lists are a snapshot of one derivation on one day; the reference cascade that produced
   them is the same mechanism that will invalidate them the next time a part is added. A test
   that hardcodes a designator list re-creates the defect it exists to catch — which is exactly
   how §5.3's count of 15 became 67 without anyone noticing. The absence of any such test is the
   reason items 1–3 went unnoticed rather than a detail of them.

---

## Still open, and why

- **`design-review.md` §7 was signed by the owner on 2026-12-23**, clearing the board to order. Every
  row is evaluated, including the four added during layout (13–16) and the seven added for NP-F
  power (18–24, each derived or simulated). Routing had proceeded past this gate on the owner's
  explicit instruction.
- **Row 12, `+5V5` loop stability** — passes on analysis; no measurement exists. Task 14 check 10.
  Its input side changed with NP-F (the LDO now runs from the holdover bank through `SW1`, with a
  1 µF input capacitor added); the output-side analysis is unchanged.
- **Procurement half closed.** `procurement-check.md` has a real orderable MPN per line *as of
  Phase 1–2* and found three BOM defects in the writing: through-hole diode part numbers on SMD
  footprints; `JP1`/`JP2` with no shunts on the BOM at all; and a DC-bias check on the doubler's
  reservoir caps, which NP-F power removed. It predates the NP-F parts; today 31 of the BOM's 74
  lines carry an MPN in the schematic itself.
- **Gauge thresholds still provisional** — now 6.98 / 7.34 / 7.72 V on a 2S NP-F pack, the same
  per-cell targets. No citable low-rate discharge curve exists for any candidate cell or pack.
  `gauge-thresholds.md` (written for the 2000 mAh 18650) establishes the thresholds are being read
  off the *wrong kind* of curve — this device draws C/200 (~1 mV IR sag) against published 0.2C
  curves (~48 mV) — and the error runs the unfavourable way, so the only warning this design has
  fires later than intended. **Free fix: Task 14 check 7's runtime test *is* the experiment that produces the real
  curve. Log `VBAT` during it.**
- **The BNC is marginal, and it is a first-article check.** `J2`'s (was `J3`) barrel is 11 mm of a 13.7 mm
  connector; a coupling nut needs ~5 mm proud of whatever it descends against. The lid's Ø24 dish
  and Ø16 bore leave roughly 4 mm of knurl exposed — grippable, not comfortable, and the best a
  flat lid can do at this cavity depth. **Try a real plug.** If it fails: a right-angle BNC (board
  change) or a panel-mount BNC on a pigtail (BOM change). Since 2026-12-06 the board also keeps
  every part taller than 3.18 mm out from under the plug's coupling nut.
- **`SW1` is a tool or fingernail switch; `SW2` is finger-reachable but ~10 mm recessed.** A
  printed slider cap and a captive plunger are the improvements; both need a fastener nobody has
  picked.
- **What genuinely needs hardware** is all *measuring the built device*: spin calibration (**trim
  to 4.670 V** — not 5.000, and no longer 4.663), tap test, temperature sweep against `ACC_TEMP`,
  the first-article print check — the plungers' depth and spring-back, and the board's seat on all four bosses —
  and the NP-F bench steps above (original spec §8.2a).

---

## Traps that will bite you specifically

**"Congestion" can be a placement defect — read this before blaming the router.** Phase 3 Task 9
left `RMSIN_Y` open and called it congestion, on four probes including "all nets route alone on
an empty board". The congestion was real but *caused by placement*: the shelf packer has no
adjacency term and laid the three LTC1966 channels' nine pin-local caps out as one row, 9–31 mm
from their pins. `gen_tilt_pcb.py`'s `ltc1966_cluster()` now packs each converter with its own
caps as one item (guarded by `tests/test_placement.py::test_each_rms_converters_support_caps_sit_at_their_own_pins`).
"Routes alone on an empty board" rules out a router bug; it does not rule out a placement that
makes a route needlessly hard. The NP-F board routed on attempt 3 of 4, so the margin is thin
again.

**The routing workflow is now four steps, not five** — `route → fill → fill → drc`, commands in
`hardware/README.md`. **Skipping either fill still makes the DRC report structurally incapable of
telling a good board from a bad one**, and that has not changed. What changed is the *stitch* step
between them; see the next trap.

**A pour is not a plane — ON TWO LAYERS.** That was true of this board through Phase 2 and is the
reason `stitch_ground_islands.py` and the router's own `repair_pour_islands()` both exist: bottom-
layer tracks cut the `B.Cu` pour into 8 islands, and a ground via left on a 10 mm² island is an
**open circuit that every rendering hides**.

**On four layers the premise is void, and it was measured rather than argued.** `In1.Cu` and
`In2.Cu` are poured and never routed, so nothing can cut them; a through via reaches both planes
the instant it exists, and `B.Cu` copper has no planar adjacency to inner-plane copper. Measured on
the regenerated board: **one filled polygon per plane**, 5697.4 mm² each (`routing.md`,
*"Ground planes as filled"*; asserted every run by
`test_each_ground_plane_filled_as_exactly_one_polygon`). The same parser pointed at the Phase 1
board still reports **7** polygons, which is what makes that "1" a measurement and not a parser
that can only say one thing.

**Do not resurrect `stitch_ground_islands.py` (deleted 2026-12-06).** Beyond being redundant it is now
*wrong* here: its `filled_islands()` regex-matches every `filled_polygon` from the first `(zone` to
end-of-file and **discards the captured layer**, so on a two-zone board it pools both planes and
treats the smaller as a fragment of the larger — stitching two layers that are the same net and
were never disconnected. Phase 3 Task 10 retired it (closed in fab-prep Task 1). `repair_pour_islands()` is worse than inert: it
folds unrepairable strands into the same `failed` list `main()` reads as "ground pad with no
plane", so it can **raise a false open and change which routing attempt the loop keeps** (measured:
+8 vias, +48 segments, and a false failure reported on `U9.1`, a pad `drop_to_pour()` had already
connected). Design-review row 16.

**Appending copper to a filled board must use net NAMES, not codes.** `render_segments()` writes
`(net 66)`; pcbnew writes `(net "SUMV_AVG")`, and a pcbnew-re-saved board has **zero** top-level
`(net N "name")` declarations. A bare code resolves to whatever that number now means — it silently
split an unrelated net in half and produced dangling vias. Same file, same class: `inject_copper()`
anchors on `(embedded_fonts no)`, of which a re-saved board has **134** rather than 1, and it
*strips* existing copper — so it is wrong for any additive pass.

**An assert whose anchor is a SUBSTRING of a longer form passes while the thing it guards is
silently wrong.** This one cost a full route on 2026-09-13 and every check in the pipeline missed
it. `inject_copper()` anchored on `(embedded_fonts no)`; a footprint's own two-tab
`\t\t(embedded_fonts no)` *contains* the board-level one-tab form, so on a board that had been
through `kicad-cli pcb upgrade` the anchor matched **inside the first footprint** — and 1402
segments, 450 vias and both ground planes were written one level deep inside it. The assert meant
to catch exactly this passed, because it too was a substring test. The board opened, filled and
DRC'd without complaint. Two assertions and four tests now guard it; the general form is **anchor
on a parse, or on a line-anchored pattern, never on a bare `in` against text you did not write**.

**Regenerating the root schematic sheet silently orphans every child sheet.** `gen_tilt.py` mints
a new UUID each run and the children embed it. ERC, netlist export, PCB generation and the whole
test suite once all passed with two of four sheets pointing at a root UUID that no longer existed.
Regenerate all four children after the root.

**Design rules do not live in the `.kicad_pcb`.** A `(rules ...)` block there makes KiCad refuse to
load the board; they belong in `tilt.kicad_pro`. And `min_clearance` there is a *floor*, not the
clearance DRC applies between nets — that comes from the net class.

**`INNER_H_MM` = 21.5 is not a free number.** Since NP-F power it is bound by one part, the BNC
`J2`: board top 7.6 + jack 13.70 + 0.20 clearance. The holdover bank's cans (15.5 mm) are taller,
and they sit under a 1.8 mm relief pocket in the lid rather than raising the cavity — raising it
would sink the BNC barrel 2.0 mm below the lid's underside (`enclosure/README.md`, "`INNER_H_MM`:
re-derived, and it stays 21.5"). (Until 2026-12-06 three things bound it: the 18650 in its floor
bay, the THT USB-CONNECTED indicator and the BNC; the first two are gone.) Raising it "to give the
BNC room" does not work — a plug cannot reach a barrel that ends flush with a lid at *any* cavity
height. (History: the clamp pillar was removed on 2026-12-25.) Its entire buckling chain derived from it (`enclosure/README.md`, "Task
12d"), and note that shortening it made the margin **worse**, not better: only the fat segment
shortened, so capacity rose 6.8% while axial stiffness rose 17.6%.

*(The choke in the next trap left the board with the USB port on 2026-12-06. The lesson did not.)*

**A generic KiCad symbol's pin pairing is not the real part's pin pairing — and this is the most
valuable thing Phase 2 learned.** `Device:L_Coupled`, the generic 4-pin coupled-inductor symbol,
draws its two windings as pins `{1,2}` and `{3,4}`. The Würth 744224 (WE-SL2) common-mode choke
Phase 2 Task 7 actually selected for it does not wind that way: its real windings are `{1,4}` and
`{2,3}`, straight across the body — confirmed two independent ways, from the datasheet's own
schematic diagram and, needing no datasheet at all, directly from the installed
`L_CommonMode_Wuerth_WE-SL2.kicad_mod` footprint's pad geometry (pads 1 and 4 sit on one row,
pads 2 and 3 on the other). Phase 2 Task 6 wired the choke against the *symbol's* pairing, and that
task's own review verified the wiring rigorously — including independently re-deriving the dot
convention from mutual-inductance flux linkage — and was entirely correct about the artifact it
examined. The defect was invisible to that review because nothing in a schematic-only phase checks
a symbol's pin numbering against a real part's footprint; it only became visible in Task 7, once a
real MPN existed to check the footprint against. Under the symbol's pairing, the real part would
have put `VBUS` and `AGND` on the **same physical winding** — raw USB 5 V onto the board's own
ground reference through tens of milliohms, bypassing `Q1`'s charge-inhibit interlock entirely —
while `VBUS_F` and `VBUS_RTN` shared the *other* winding, leaving the charger's own input fed by
nothing. Plugging in a charger would have shorted the supply and never charged.

The transferable lesson is narrower and more useful than "double-check your parts": **verifying
connectivity against a generic symbol proves nothing about a real part until its footprint's pin
numbering is checked against that same part's own datasheet.** This is an instance of this
document's own lesson, below — "A correct check with a narrow scope reads exactly like a broad
one" — which itself distills `lessons-for-future-projects.md` §0's *"a correct check with a
narrow scope is indistinguishable from a broad one unless it states its boundary."* Task 6's
review was not sloppy, it was scoped to an artifact (the symbol) that cannot answer the question a
real part's pinout answers. Note also that the generated sheet still *draws*
the pairing the symbol implies (KiCad renders `Device:L_Coupled` the same way regardless of which
real part's footprint is attached), so it visually resembles the short it now avoids — a future
reader "fixing" the wiring to match what the symbol's artwork seems to show would reintroduce it.
`tests/test_netlist.py::test_cm_choke_real_winding_pairs_carry_the_intended_nets` and the on-sheet
annotation beside `L1` in the generated power sheet are what defend the corrected wiring against
exactly that.

---

## The habit worth carrying forward

**Nineteen** times in this project a check reported success while checking nothing, or while
checking the wrong thing. Full table in `lessons-for-future-projects.md` §0. Two items from it that
a fresh session should actually hold onto:

**A correct check with a narrow scope reads exactly like a broad one.** The procurement audit's
*"top-mount horizontal — matches the footprint exactly"* was true, and did confirm the MPN against
the footprint. Nothing asked whether the footprint suited where the part was *placed* — and the
USB-C sat 14.95 mm behind the board edge, unmatable by any plug. **Write down what a check did not
look at.**

**A plateau at a constant number is a signal, not a limit.** Twice here a bug was mistaken for an
algorithmic ceiling: "20 unrouted is this router's ceiling" (it was the clearance model) and "38–39
is where the strategies land" (it was the pad-shape model — the real answer is **0**). Both times
the tell was identical: several different configurations landing on suspiciously similar numbers.
Both times the conclusion *reduced the work left to do*, which is exactly the kind that deserves
more scrutiny rather than less.
