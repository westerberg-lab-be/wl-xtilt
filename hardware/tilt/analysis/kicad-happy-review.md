# kicad-happy review of wl-shook, before fab

fab-prep Task 8, 2026-12-06. This is an independent pass over the generated design with
`kicad-happy`'s rule-based analyzers, run before the board is ordered. Every finding they
raised is listed below with what was done about it. There are four dispositions:

- **Fixed.** A confirmed defect. It was changed through a generator, a test was added, and the
  board was regenerated.
- **False positive.** A reason is given, citing a datasheet or a design document.
- **Accepted.** The finding is real but stays. The entry names who decides; anything for the
  owner goes to Task 7's fab-look.
- **Accepted, ruled.** An item the controller or owner had already ruled on before this pass.

**Every figure below is labelled:**

- *derived* means computed from the design files, with the computation named;
- *cited* means read from a document, with the date it was read;
- *simulated* means ngspice, run by the analyzer.

Nothing here is measured. No board exists yet.

**fab-prep Task 8b (2026-12-07) re-ran every analyzer** on the board regenerated with the
sensor's capacitors beside it (`findings-2026-12-07_task8b.json`, run folder
`2026-12-07_task8b`, the same commands and offline setup as below). Its changes are marked
"Task 8b" in each entry: DC-001 on `U5` is fixed; VP-001 is re-counted; BE-001 and DC-003 each
gained entries, dispositioned below. Every other rule's count is unchanged from the Task 8
*after* run.

**fab-prep Task 8c (2026-12-07) re-ran every analyzer** on the board regenerated with the
ADXL354's Figure 58 capacitors (`findings-2026-12-07_task8c.json`, run folder
`2026-12-07_task8c`, the same commands and offline setup, each output written with an explicit
`--output`). Against the Task 8b run: DC-001 is unchanged (`U6`, `U10`, `U1`; `U5` still not
flagged); DC-003 6 → 4 (`C19`/`U5` and `C21`/`U14` no longer flagged); BE-001 4 → 3 (`ACC_1V8D`
no longer flagged); VP-001 stays 55 with three pads traded (`C16.2`, `C20.2`, `R50.2` out;
`C51.2`, `R16.1`, `U6.10` in); RP-001 stays 22 (`SUMV_FB` out, `HP_X` in); the detections
re-count the five new parts (`+3V0REF` decoupling now `C10`, `C12`, `C16`, `C48`, `C51`, `C52`;
134 SMD parts; 85 `AGND` stitching vias; 49 of 155 parts with an MPN). SS-001's list of parts
without an MPN no longer names `C10` and `C15`, whose fields did not change (*derived*, netlist
diff): the analyzer appears to group by value and footprint, and their 1 µF 0603 group now holds
the new capacitors, which carry one. Every other rule's count is unchanged.

## How it was run

Tools:

- `kicad-happy` 2.1.0 (plugin manifest; every output has `schema_version` 1.4.0);
- KiCad 10.0.5 (`kicad-cli version`);
- ngspice-47.

The scripts are under the plugin's `skills/kicad/scripts`, `skills/emc/scripts` and
`skills/spice/scripts`. Each run below was done twice: once on the board as committed at
`297c70e` (the *before* run) and once on the regenerated board (the *after* run). Commands are
shown from the repository root, with `$K` standing for the plugin's `skills` directory and `$R`
for the run folder:

    analyze_schematic.py hardware/shook/shook.kicad_sch --output $R/schematic.json
    analyze_pcb.py hardware/shook/shook.kicad_pcb --full --output $R/pcb.json
    cross_analysis.py --schematic $R/schematic.json --pcb $R/pcb.json --output $R/cross_analysis.json
    analyze_emc.py --schematic $R/schematic.json --pcb $R/pcb.json --output $R/emc_analytical.json
    analyze_thermal.py -s $R/schematic.json -p $R/pcb.json -o $R/thermal.json
    extract_parasitics.py $R/pcb.json --output $R/parasitics.json
    simulate_subcircuits.py $R/schematic.json --parasitics $R/parasitics.json --simulator ngspice --workdir $R/spice_work --output $R/spice.json
    analyze_emc.py --schematic $R/schematic.json --pcb $R/pcb.json --spice-enhanced --output $R/emc.json

**Offline by design.** Every command ran with the distributor credentials removed from the
environment (`env -u DIGIKEY_CLIENT_ID -u DIGIKEY_CLIENT_SECRET -u ELEMENT14_API_KEY`). HTTP and
HTTPS proxies pointed at a closed local port, so any spec fetch failed at once instead of
reaching the network.

**Skipped, and why:**

- **Datasheet sync** (`sync_datasheets_*`). It is network-only. The project has no datasheet
  folder; its datasheet facts are cited inline in `hardware/gen/npf_budget.py` and
  `hardware/part-selection.md`.
- **The lifecycle audit** (`--lifecycle`). It is network-only.
- **The Gerber checks.** No fab outputs exist yet; Task 6 makes them.
- **Thermal.** The thermal pass ran but scored nothing ("no power data"). It needs datasheet
  extraction. This board dissipates milliwatts: its design load is 10 mA, *derived* from
  `npf_budget.design_load_a()`.

**The analysis cache moved stale outputs into new run folders.** `--analysis-dir` copies the
previous run's outputs forward. The first PCB, EMC and SPICE outputs in a new folder were
therefore August and September files for a different board. Every output used here was
deleted and rewritten with an explicit `--output`. For the next person: check each file's
timestamp, not the folder's.

**What is committed.** The raw outputs are 0.1–2 MB each and carry absolute paths, so they stay
ignored in their run folders. `trim_findings.py`, in this folder, reduces a run to its
findings. For each analyzer it keeps the rule, severity, summary, components, nets, its
summary block and its versions, with paths made relative. Its output is committed as
`findings-<run>.json`:

- `findings-2026-12-06_2203-2.json` is the *before* run;
- `findings-2026-12-06_after.json` is the *after* run.

## Summary

| Disposition | Findings |
|---|---|
| **Fixed** | DC-001 on `U5`, the ADXL354 (Task 8b; Task 8c): Figure 58's 0.1 µF + 1 µF at each of its four supply pins, 2.31–2.44 mm (0.1 µF) and 2.47–3.20 mm (1 µF) from their pins. |
| **Fixed in part** | VP-001: open vias in SMD pads. 154 flagged by the analyzer; 201 reach into a pad by geometry (*derived*). On the Task 8c board a router pass moves 130; 73 remain, none of them in the sensor's pads, as an owner item (Type VII via fill, or a placement change). |
| **Accepted, owner** (fab-look) | VP-001's remaining 73; FD-001 no fiducials; DC-001 `U6` decoupling distance; ~~the sensor's VDDIO allowance~~ (retired in Task 8c: VDDIO has its own pair); TE-001 test-point coverage; SS-001 MPN coverage (Task 5) |
| **Accepted, ruled** | PM-001 `H1`/`U5`; the 13 hidden references; the tented vias under the back logo; the 11.4 s holdover; the `SW1`/`J1` component-hole rings |
| **False positive** | every other warning and error, each with its reason below |
| **Detection / info** | logged; no claim to dispose of |

## Fixed in part, the rest to the owner

### VP-001: via in pad (154 warnings, before run)

**What it found.** The analyzer flagged 154 SMD pads with a via inside them, every one
"untented". It is right.

**What the geometry shows** (*derived*, using the same pad conventions as
`tests/test_routing.py::vias_reaching_into_smd_pads`):

- 156 via centres lie inside an SMD pad;
- 45 more vias put their 0.6 mm ring over a pad edge;
- 201 in all, every one 0.6 mm with a 0.3 mm drill, every one on the pad's own net.

They sit on 0603 passives, SOICs, `TP2`, and the ADXL354's LCC pads.

**Why it is a defect.**

- The board tents its vias: `(tenting front back)`, IPC-4761 Type I.
- But the mask aperture is the pad itself (`pad_to_mask_clearance 0`). A via reaching into a
  pad is open there, and its barrel pulls solder down the hole at reflow.
- IPC-4761 allows a via in a pad only filled and capped (Type VII), which is a paid process.
  The kicad-happy local reference `kicad/references/standards-compliance.md` says so; it was
  read 2026-12-06 (*cited*).

**Why the router put them there.**

- `forbidden_via()` kept vias off *foreign* pads only.
- On an empty patch of grid, a net's own pad is the cheapest place to change layer.

**What was changed.** It is a layout change, not a circuit change: the netlist and BOM are
untouched. `hardware/gen/shook_router.py` gains `escape_vias_from_smd_pads()`, a dog-bone pass
that runs after routing and repair:

- Every via whose ring reaches into an SMD pad of its own net is moved to the nearest legal
  site within 3 mm.
- The site is reached on `F.Cu` by the router's own A*, bounded to that window, so every
  clearance is the router's ordinary model.
- Any `B.Cu` track through the old via is carried to the new one, and an `F.Cu` bridge keeps
  the pad joined.
- The new site must keep the via's ring out of every SMD pad (`smd_pad_via_keepout()`,
  `VIA_PAD/2`). With the aperture equal to the pad, that leaves the drill at least 0.15 mm
  inside the tent. This exceeds the 0.13 mm black-mask bridge that
  `hardware/shook/fab/fab-dfm.kicad_dru` takes as binding; PCBWay's own figure is 0.114 mm.

**Result** (*derived*, measured on the regenerated board):

- 132 of the 201 were moved;
- **69 remain** (`VIAS_LEFT_IN_SMD_PADS`), on 67 pads;
- of those 69, 53 have the drill inside the pad and 16 only the ring over the edge;
- by part: 28 on resistors, 19 on capacitors, 20 on ICs and 2 on FETs.

The pads are listed in `hardware/shook/routing.md`, "Vias in SMD pads". One of them is the
ADXL354's `AGND` pad 6 (drill inside). That is the sensor's own LCC joint, the part least
able to tolerate a starved joint.

**What did not work, measured, so nobody re-tries it blind.**

1. **A keep-out inside the search** (in `build_grid()`) does not close this placement:
   - the four ordering attempts left 21, 20, 25 and 20 unresolved, against the baseline's
     9, 6 and 0;
   - a lighter keep-out, `VIA_PAD/2` only, left 20 and 22;
   - both runs were stopped during rip-up.

   This is the same shape as Task 4's via keep-out under the back art. The router uses pads
   as via sites because they are the one place a via costs no extra room.
2. **Ripping up the pocket.** For each via the escape pass could not move, the pass ripped up
   the via's net and every net within 1.5 mm, then rerouted them with the keep-out honoured.
   - The first six tries each lost a connection and were reverted.
   - Each took 30 s to 2.5 minutes (`+5V5` alone took 78–99 s per reroute).
   - That pass was removed rather than kept on hope.

   Of the 69 that remain, 60 are one shape (*derived*: for each, the `F.Cu` region its old
   centre can reach inside the 3 mm window holds no legal via site). The pad sits in a pocket
   that other nets' `F.Cu` tracks close, and the via *was* the way out. In the other 9 a site
   is reachable on `F.Cu` on the finished board, but the pass still failed. Either the
   `B.Cu` track through the old via could not follow to any of the 25 sites it tries, or
   the pass's conservative grid (old vias stay stamped until it ends) hid the site.

**fab-prep Task 8b (2026-12-07), the board this now describes** (*derived*, on the
regenerated board, `tests/test_routing.py::test_no_via_reaches_into_an_smd_pad`):

- the sensor's pads are clear. `U5.6`'s ground drop now keeps out of the sensor's pads when
  it is placed, before any signal exists (`drop_to_pour(keepout=)`); after the signals it was
  walled in by the sensor's own `+3V0REF` loop. The escape pass also clears the sensor's pads
  first (`ESCAPE_FIRST_FOOTPRINTS`), and a site it cannot bridge back to its pad now counts as
  failed rather than moving the via;
- **73 remain** (`VIAS_LEFT_IN_SMD_PADS`, up from 69): 63 with the drill inside the pad, 10
  with only the ring over the edge; 133 were moved. The routing re-ran from scratch on a new
  placement (the sensor's capacitors, and `BIAS_Z`'s divider paired to close the route), and
  the count is chaotic in placement: 63 and 64 on the three Task 8b placements that did not
  close;
- keeping every ground drop out of every pad was tried in route runs (derived, not measured): about 56 remain, but `OUT_FILT`
  did not close (`GROUND_DROPS_KEEP_OUT_OF_PADS`, False, with its table);
- the analyzer's own count is 55 (it was 46).

**fab-prep Task 8c (2026-12-07)** (*derived*, the same test on the regenerated board): **73
again**, re-derived on a board re-routed from scratch with five more capacitors. The first route
left a `+3V0REF` via in VSUPPLY's pad, `U5.11`, that the escape pass could not move; every
search now keeps its vias out of the sensor's pads (`SEARCH_KEEPS_VIAS_OUT_OF_ESCAPE_FIRST`,
`shook_router.py`), and the sensor's pads are clear again. 130 were moved. The set differs:
`C16.2`, `C20.2`, `R50.2` left it, and `C51.2` (`AGND`, the new VDDIO 0.1 µF), `R16.1` and
`U6.10` joined it. `C51.2` is one of the sensor's own decoupling joints: a fill-and-cap item with
the rest, and a post-reflow inspection item in `design-review.md` row 25's bring-up items.

**fab-prep Task 5b (2026-12-07)** (*derived*, the same test): **67, down 6**. The four 2.2 µF film
footprints grew to TDK B32529's 8.3 mm courtyard (owner decision), the averaging bank and the
marker's hold cluster moved by it, and the board was re-routed from scratch. The pass moved 134 vias.
The sensor's pads are still clear, and `C51.2` is still in the set. The routing is chaotic in
placement: counted by pad, 31 left the set and 26 joined it (the comparison of the two `routing.md`
lists).

The 67 are listed in `routing.md`, "Vias in SMD pads".

**Owner item (Task 7 fab-look, and the PCBWay quote).** For the 67 remaining vias,
choose one:

- Filled-and-capped vias (IPC-4761 Type VII), if PCBWay offers it for this build. Its cost
  is to be read from PCBWay's own quote page; nothing here states it.
- A placement change that stops walling these pads in. That is a floorplan task, not this one.
- Accepting the reflow risk on the assembled boards. The SOIC and 0603 joints may starve.
  (The ADXL354's own LCC pads are clear since Task 8b.)

**Tests**, in `tests/test_routing.py`:

- `test_no_via_reaches_into_an_smd_pad` runs on the committed board. It was RED at 201 on
  the old board. It now asserts exactly `VIAS_LEFT_IN_SMD_PADS`: fewer means the constant
  should come down; more means a regression.
- `test_the_via_in_pad_measure_sees_what_it_is_for` is the measure's own control. A via at a
  pad's centre is caught, a via 0.2 mm off its edge is caught, and one whose ring stops short
  of the edge is not.
- `test_the_router_alone_puts_a_ground_via_in_its_pad` reproduces the defect on an empty grid.
- `test_the_escape_pass_moves_a_ground_via_beside_its_pad`.
- `test_the_escape_pass_carries_a_b_cu_track_to_the_moved_via`.
- `test_the_escape_pass_reports_a_via_it_cannot_move` is the control. With no legal site, the
  via stays and is reported; it is never dropped.
- `test_the_smd_pad_via_keepout_covers_the_pad_and_stops_where_it_should`.

**Regeneration** (pipeline in `hardware/README.md`, "Routing", run twice):

- **Routing closes as before.** Attempts left 9, 6 and 0 unresolved. Before the escape pass
  the board had 1465 segments and 510 vias, the same counts as the committed board.
- **After the pass:** 2086 segments, 4184 mm of track, 510 vias. The added copper is the
  dog-bone stubs.
- **Two `+3V0REF` stubs** at `C16.1` fell back to 0.2 mm. This is a 10 mA
  board (`npf_budget.design_load_a()`). *(fab-prep Task 8b: this cited `routing.md`, which did
  not then record it. It now does, in "Power nets below the power width", measured off the
  board by net. On the Task 8b board that is `+3V0REF` 14.38 mm at `C16.1`, `+5V5` 17.12 mm at
  the three LTC1966 V+ pins and two bypass pads, and `VBAT` 34.62 mm at `R55.1`/`SW2.1`, all
  0.2 mm wide. On the Task 8c board `+3V0REF` has no such stub; `+5V5` and `VBAT` are as
  above. On the fab-prep Task 5b board, re-routed after the film footprint grew, `routing.md`
  shows `+3V0REF` 5.62 mm at `C16.1` again, `+5V5` 15.88 mm at `C29.1` and the three LTC1966
  V+ pins `U7.7`/`U8.7`/`U9.7`, and no `VBAT` entry -- all 0.2 mm wide on a 10 mA board.)*
- **DRC** (`kicad-cli pcb drc --severity-all`) and `dfm_check.py` both report
  `courtyards_overlap` 1 and `npth_inside_courtyard` 1, with 0 unconnected items. These are
  the ruled `H1`/`U5` pair only, as before.
- **Planes:** both still fill as one polygon each, 5629.7 mm².
- **Byte-identical:** a second full run produced the same `shook.kicad_pcb`, SHA-256
  `0ea088ac…71456b8`. `shook.kicad_pro` is unchanged.
- **The after run** (`findings-2026-12-06_after.json`): VP-001 154 → 46 by the analyzer's
  own count. Every other rule is unchanged except DC-003, 6 → 5.

## Accepted, owner decides (Task 7 fab-look)

- **FD-001: no fiducials** on F.Cu; 129 SMD parts, finest pad 0.40 mm. PCBWay assembles this
  board, so whether it wants global fiducials, or will work from pads, is PCBWay's question and
  the owner's call. It goes on the quote notes. Adding fiducials is a generator change in
  `gen_shook_pcb.py`, not made here: no rule in this repository requires them, and the owner
  has not asked.
- **DC-001 on `U5`: fixed in fab-prep Task 8b, completed in Task 8c; the Task 8 text follows
  for the record.** The Task 8b analyzer run no longer flagged `U5` (its DC-001 count fell 4 → 3:
  `U6`, `U10`, `U1`), and the Task 8c run does not either. The data sheet: ADXL354 Rev. B,
  p. 10, Table 8, pins 8 and 10, "This pin requires a decoupling capacitor"; p. 22, Figure 58
  "ADXL354 Application Circuit", a 0.1 µF in parallel with a 1 µF from each of VSUPPLY,
  V1P8ANA, V1P8DIG and VDDIO to ground (read 2026-12-06 from a local copy not kept in the
  repo). *Corrected in Task 8c:* this entry said Figure 58 "draws one at each supply pin"; it
  draws the pair. Task 8b moved the sheet's three 0.1 µF beside their pins and accepted VDDIO
  8.05 mm from VSUPPLY's capacitor under a 9.25 mm allowance (`SENSOR_VDDIO_MAX_MM`); Task 8c
  (owner-approved circuit change) added the four 1 µF and VDDIO's own 0.1 µF, and retired that
  allowance. Now (*derived*, pad centre to pad centre, 0.1 µF / 1 µF): VSUPPLY 2.38 / 3.20 mm,
  V1P8ANA 2.31 / 2.68 mm, V1P8DIG 2.35 / 3.11 mm, VDDIO 2.44 / 2.47 mm, against the lab's
  `SENSOR_DECOUPLING_MAX_MM` = 3.0 mm and two derived column-end allowances of 3.25 mm
  (`SENSOR_COLUMN_END_MAX_MM`, `gen_shook_pcb.py`; `floorplan.md`, "Figure 58's capacitors at
  every supply pin"). The sensor band's rule is a per-part height model against the lid's
  clamp pillar and the bolt boss (`floorplan.md`, "The sensor's capacitors beside it"). `U6`
  is unchanged and stays below.
- **DC-001: `U5` (ADXL354C) and `U6` (MCP6004) decoupling distance (Task 8).** The EMC pass says 6.7 mm
  and 8.3 mm. Measured supply pin to the nearest capacitor on the same net (*derived*, pad
  centres, `read_pads`):
  - `U5`: VSUPPLY and VDDIO are 19–21 mm from `C12`;
  - `U6`: V+ is 14.9 mm from `C16`;
  - the ADXL354's two internal-LDO outputs, `ACC_1V8A` and `ACC_1V8D`, reach their 0.1 µF
    capacitors (`C14`, `C13`) over 32.6 mm and 26.0 mm of routed track (*derived*, the before
    run's `net_lengths`).

  `gen_shook_frontend.py` calls these capacitors "local". On the board they are not, because
  the sensor band (`x 3..34`, `y 3..25`) is reserved for `U5` alone. `floorplan.md` ("What did
  not change") keeps it clear of the captive-bolt boss and the lid's clamp-pillar Z-profile, and
  declines to put parts there without a per-part height model.

  The EMC concern itself (loop inductance at RF) is small for a kHz-band analog chain. Whether
  the ADXL354's internal 1.8 V regulators are stable with their capacitors 26–33 mm away is a
  datasheet question. No ADXL354 datasheet is on this machine, and none was fetched. Owner item:
  read the ADXL354 data sheet's decoupling guidance, and if it asks for the capacitors at the
  pins, make a placement change in the sensor band that is checked against the pillar's
  Z-profile. **This is the one finding here that could matter on the bench.**
- **DC-001: `U10` and `U1`, moderate** (the two the analyzer flagged as warnings).
  - The MCP6004 `U10`'s V+ is 7.0–8.2 mm from its 0.1 µF capacitor (*derived*, pad centres);
    so are the MCP6004 `U11`'s and the TLV7032 `U12`'s, which the analyzer did **not** flag
    and which are listed here only because they are measured the same way. That much 0.2 mm
    track is about 3.0–3.5 nH (*derived*: microstrip inductance per length L′ = Z0·√εeff / c,
    Hammerstad's closed form for a 0.2 mm track 0.203 mm over `In1.Cu`, εr 4.4, the stackup in
    `gen_shook_pcb.py`, gives Z0 ≈ 72 Ω and εeff ≈ 3.17, so about 0.43 nH/mm), which is about
    0.02 Ω at the MCP6004's 1 MHz GBW (2πfL). This line said "about 6 nH ... 0.04 Ω" with no
    method until fab-prep Task 8b. Accepted: placement is floorplan-constrained, and that is a
    negligible impedance for this bandwidth.
  - `U1` (LTC4412HV) VIN on `PACK_F` is 12.3 mm from `C1`. The datasheet calls VIN bypassing
    optional ("can be bypassed ... if needed to suppress load transients", LTC4412HV data
    sheet p. 5, local copy, read 2026-12-06, *cited*). Accepted.
- **TE-001: test points on 2 of 91 nets.** Bring-up is by probe on component pads (Task 7
  writes `bring-up.md`). The two test points are the ones the design needs:
  the ADXL354 `TEMP` output, and the shield-tie pad. Owner item if more are wanted.
- **SS-001: MPN coverage 31 of 71 unique parts.** Sourcing belongs to Task 5's parts map and
  the owner. It is not a circuit defect, and nothing here changes a part.

## Accepted, ruled

- **PM-001: `H1`/`U5` courtyard overlap (0.0 mm²).** The sensor sits on the captive bolt by
  design (`wl_shook/geometry.py`: `ACC_XY_MM` is `BOLT_XY_MM[0]`; `floorplan.md` "Why the bolt
  sits where the sensor is"). It is the one DRC item, ruled in Task 3.
- **The 13 hidden references** (`floorplan.md`, silkscreen section). Ruled in Task 3; Task 7's
  fab-look carries them. 14 since the 2026-12-08 reroute's placement (`floorplan.md`).
- **The tented vias under the back logo.** Ruled in Task 4: tented, not plugged. Pinholes in the
  ink are possible, and the via treatment is an owner choice on the quote.
- **The 11.4 s worst-case NP-F holdover.** Accepted by the owner (`design-review.md` row 20,
  derived by `npf_budget.py`).
- **Component-hole rings: `SW1` 0.250 mm and `J1` 0.225 mm**, against PCBWay Advanced 0.254 mm.
  A PCBWay engineering-review item (`progress.md` ruling I1).

## False positives

### Schematic

- **PP-001 `U1.1` VIN on `PACK_F`, "no DC path to a power rail"** (error). The path is `J1`
  pin 1 → `PACK_RAW` → `FB1` (ferrite) → `PACK_F`. The analyzer does not count a battery
  connector as a source. `test_pack_entry_runs_tvs_ferrite_ideal_diode_bank_switch_in_that_order`
  pins the chain.
- **PP-001 `U15.3` (LM339) V+ on `TEST_BTN`** (error). By design the gauge is powered only while
  `SW2` is held: "switched by TEST_BTN, and ONLY by TEST_BTN" (`gen_shook_indicators.py`
  module notes); "momentary gauge" (`docs/interface-note.md`, checklist).
- **PP-001 `U2.12` (ALD810025) V+ on `VHOLD`** (error). `VHOLD` is behind the 4.7 Ω inrush
  resistor `R5` (`design-review.md` row 20). The audit bridges only resistors of 1 Ω or less
  (kicad-happy `skills/kicad/scripts/signal_detectors.py`, the PP-001 audit, read
  2026-12-06).
- **PU-001 `U1` STAT "missing pull-up"** (warning). STAT is an open-drain status output that
  nothing reads. It is left open and marked no-connect (`gen_shook_power.py`, the power-sheet
  note). The LTC4412HV data sheet p. 5 (*cited*, read 2026-12-06): "STAT (Pin 4): Open-Drain
  Output Status Pin ... can be used, along with an external resistor ...". The resistor is
  needed only if the pin is used.
- **RS-001 `VBAT_SENSE`, `VBAT_UV` "no declared source"** (warning). And **DO-DET "`U14`/`U15`
  missing decoupling on `VBAT_UV`/`VBAT_SENSE`"**. These are divider taps feeding comparator
  inputs (pin type `input`), not rails.
- **EP-AUD `J2` (BNC) "none" coverage.** Already ruled a false positive: the BAT54S clamp
  (`D6`), with the 100 Ω series resistor, `FB2` and `C41` 1 nF, is the ESD provision
  (`docs/superpowers/specs/2026-08-17-wl-shook-4layer-emc-design.md` §4.3, §7).
- **DS-002 "no datasheets directory".** True, and deliberate for this run: see *Skipped*.
- **OA-DET `U6`/`U10`/`U11` "unknown".** An analyzer limitation on the multi-unit MCP6004
  symbol. The op-amp stages are simulated in `hardware/spice/` (`results.md`).

### PCB

- **PM-002 `D8`–`D10` 0.5 mm from the board edge** (warning). Not a false positive; accepted
  by design. The gauge LEDs sit at the experimenter-facing edge (`design-review.md` row 10),
  and the board's copper passes Task 3's routed-edge rule (0.25 mm, `dfm_check.py`). Whether
  PCBWay's assembly wants more part-to-edge room, or a rail, is its review to raise. It goes
  on the fab-look list. **PM-002 `J1`** is info and by design.
- **CP-002 ×12 "no opposite-layer copper"** (info). These are the four NPTH bolt holes and the
  through-hole parts, all as designed.

### Cross-analysis

- **PS-002 "plane split" on `+3V0REF`, `+5V5`, `VBAT`, `VBAT_SENSE`** (info; 16/20/6/5 "islands" before, 13/19/6/5 after).
  These nets have no planes; they are tracks (`routing.md`, spec §2.3: "no power plane"). The
  "islands" are track segments. Connectivity is proven by DRC: 0 unconnected
  items.

### EMC (`--spice-enhanced`, FCC class B default)

- **SU-001 ×3 "adjacent signal layers"** (error). `In1.Cu` and `In2.Cu` are solid `AGND`
  planes (spec §2.3; `routing.md` "Ground planes as filled"). The analyzer reads KiCad's layer
  type, not the pours.
- **PD-001 `+5V5` anti-resonance, 1.32 Ω at 501 MHz** (error, *simulated*). The target of
  0.25 Ω assumes a 1 A transient. `+5V5`'s design load is 10 mA (*derived*,
  `npf_budget.design_load_a()`; datasheet maxima sum 5.94 mA). `+5V5` is 5.340–5.609 V
  (`npf_budget.V5V5_MIN`/`V5V5_MAX`, from `gen_shook_power.py`'s headroom note), so 5 % of
  the rail over 10 mA sets a target of about 27–28 Ω (*derived*: 0.05 × 5.340 / 0.010 =
  26.7 Ω, 0.05 × 5.609 / 0.010 = 28.0 Ω; this line said "5 % of 5 V ... 25 Ω" until fab-prep
  Task 8b), so 1.32 Ω is far inside it. Nothing on the rail switches, either:
  `npf_budget.NON_SWITCHING`.
- **DC-003 ×6 before, ×5 after, ×6 on the Task 8b board, ×4 on the Task 8c board (`C19`
  and `C21` no longer flagged), "decoupling cap far from via"**
  (warning). None of them is a decoupling capacitor:
  - `C19` (Task 8b's addition) is a 0.47 µF high-pass capacitor, `FA_X` to `FB_X`, like `C21`;
  - `C2` and `C4` are 1 F holdover-bank cells;
  - `C28` and `C32` are the LTC1966 averaging capacitors on `RMS_X`/`RMS_Y`;
  - `C21` is a 0.47 µF high-pass capacitor in the signal path.
- **RP-001 ×22 "no stitching via within 1 mm of a layer change"** (warning).
  - Both reference planes are the same `AGND` net, tied by 80 stitching vias (TS-DET; 85 on
    the Task 8c board, where RP-001 still counts 22, `HP_X` in place of `SUMV_FB`).
  - Every flagged net is a DC-to-kHz analog or static logic node. Below a few MHz the return
    current follows resistance, which the planes and stitching provide, not the
    inductance-minimal path the rule protects.
  - Spec §2.1 sets the governing EMC requirement: not injecting a carrier into an ephys rig at
    DC–10 kHz.
- **GP-005 "3 ground domains"** (warning). The three are `AGND`, `GND_SW` and `GND_SW_RC`.
  - `GND_SW` is the LTC4412HV's own switched return, through a BSS138, live only while `SW1` is
    on.
  - `GND_SW_RC` is that return's snubber node.
  - Source: `gen_shook_power.py`, the `GND_SW` note. Neither is a ground domain. There is one
    ground (`routing.md` "Ground").
- **BE-001 on the Task 8b board, four nets; three on the Task 8c board, `ACC_1V8D` no longer
  flagged** (warning): `PACK_ID` "0.19 mm", `ACC_1V8D`
  "0.20 mm", `GTRIM_FB` "0.07 mm" and `SWAP` "0.16 mm" from the board edge. None is near the
  edge (*derived*, copper edges against the 96 × 66 mm outline): `ACC_1V8D`'s nearest copper is
  19.40 mm in, `GTRIM_FB`'s 4.74 mm, `SWAP`'s 0.78 mm (a track; the router keeps all copper
  `EDGE_MARGIN` = 0.5 mm inside, and DRC enforces it), `PACK_ID`'s as below. The figures the
  rule prints are each below that DRC-enforced floor, so they are not distances to this
  outline. Same disposition as `PACK_ID`'s.
- **BE-001 `PACK_ID` "0.19 mm from the board edge"** (warning). On the board, `PACK_ID`'s
  nearest copper to the outline is a pad edge at 17.23 mm, and its nearest track edge is at
  18.05 mm (*derived*: copper edges, pad rectangles and track half-widths, against the
  96 × 66 mm outline; the same on the Task 8 and Task 8b boards). This line said "at least
  18 mm", which holds for the tracks only, until fab-prep Task 8b. The rule's premise, an edge ground ring for a chassis bond, is open
  by design anyway (spec §7).
- **IO-001 `J1` "no filtering within 25 mm"** (info). `J1`'s entry protection is the SMAJ11A
  TVS `D1` and the ferrite `FB1`. They are 22–27 mm away because the floorplan packs the power
  corner as one shelf (`floorplan.md` Power corner row), and the analyzer gives `J1` "full"
  coverage in its own EP-AUD audit. The pack is a battery, not a cable to the rig. IO-001 is
  open by design (spec §7).
- **GP-001 "return-path data not available"** (info). Raised although `--full` was passed.
  Plane continuity is read back from the filled board instead: `routing.md` "Ground planes
  as filled" counts each plane's polygons (one polygon each, 5629.7 mm² on the regenerated board), and
  `tests/test_routing.py::test_the_two_ground_planes_exist_and_are_filled` requires the fill.
- **EE-001 cavity resonances 744 MHz and up** (info). There is nothing on this board near those
  frequencies.

### SPICE (53 subcircuits, before run: 50 pass, 3 warn; *simulated*)

- **`R50`/`C43`, "expected 0.13 Hz, simulated 0.1253 Hz".** The expectation is the analyzer's
  own rounding of 1/(2π · 576 kΩ · 2.2 µF) = 0.1256 Hz (*derived*). This is the swap marker's
  hold timer.
- **`Q1` AO4407A "vth 0, i_on 0".** The generic transistor bench cannot bias a P-FET ideal
  diode. It is simulated properly in `hardware/spice/` (power path, `results.md`).
- **`R3`/`C1` "snubber".** Misclassified. `C1` is the 1 µF entry capacitor (`PACK_F`–`AGND`)
  and `R3` the 100 kΩ bleed (`PACK_F`–`GND_SW`); they share only a node. The real snubber is
  `R9`/`C11`.

## Detections and info

These carry no claim to dispose of. They are listed so that none is silently dropped:

- RC-DET ×24, VD-DET ×20, DC-DET ×3, DO-DET coverage ×4, PR-DET ×2, PP-DET, PD-DET, AD-DET,
  SI-DET, TR-DET ×2, SJ-DET ×2, LA-AUD ×3 and EP-AUD `J1`;
- PCB CC-DET ×8 and TS-DET;
- LC-007, the lifecycle audit: not run (network), recorded under *Skipped*.

## Structural return-path tests

`tests/test_return_paths.py` was added from the controller's ruling, after the `wl-juicer`
lesson. Its module docstring cites what the design says. The designed external connections of
`AGND` are three: the BNC shield, the pack's − terminal, and the one liner tie.

- Each test resolves by net and function, never by designator.
- Each has a positive control: the netlist or board text is mutated, and the check must fail.

The four checks:

1. **The BNC shell is on `AGND` only.** Checked in the netlist and on the board's four shell
   pads.
2. **The mounting holes carry no net and are NPTH.** As many holes as `BOLT_XY_MM` has bolts.
3. **`AGND`'s external connections are exactly those three.** Jumpers, switches, ferrites,
   ≤ 1 Ω resistors and FET channels are treated as bonds.
4. **No battery-side net reaches the BNC except through the LDO.** The DC closure stops at
   ICs and capacitors. The BNC side is driven only by the MCP6004 output and the LDO output,
   and the LDO's input is on the battery side.
