# wl-xshook: fabrication and assembly, quoted at PCBWay

The board is ordered from **PCBWay alone**: 5 bare boards, 1 of them assembled, turnkey (the
owner, 2026-12-06). **JLCPCB: not ordered; owner decision 2026-12-06.** Its published figures
still fill the gaps in PCBWay's (§4), and the board's stack-up block still records its build
(§3).

Nothing here has been uploaded, quoted or ordered. Those steps are the owner's. Every figure
below is one of three kinds, and says which:

- **cited**: from a page or data sheet, with the date it was read;
- **derived**: read from the committed board (pcbnew, or DRC with the rule file in this
  folder), or computed from the design;
- **simulated**: `hardware/spice/results.md`.

Nothing is measured. The one-look list for the owner is `../fab-look.md`; the first unit's
bring-up is `../bring-up.md`.

## 1. The PCBWay quote form

PCBWay quotes assembly by hand: its engineers review the files and send the price. The form
(pcbway.com/orderonline.aspx, read 2026-12-07) is set as below. The labels are the form's
where it has one; the rest say what to ask for.

| Setting | Value | Why, and the source |
|---|---|---|
| Board type | Single pieces, **with rails** (or "Panel by Supplier" with rails) | §5.2: copper features sit 0.5005 mm from the edge (the planes; pads 0.755 mm), under PCBWay's 3.5 mm, so PCBWay asks for rails on the two long edges |
| Layers | 4 | |
| Dimensions | **96 × 66 mm** | derived from the board outline (`Edge.Cuts`) |
| Material | FR-4 | |
| Thickness | 1.6 mm | |
| Outer / inner copper | 1 oz / 1 oz | the form's inner copper starts at 1 oz |
| Min track / spacing | **5/5 mil** | the finest of the form's choices (3/3, 4/4, 5/5, 6/6, "8/8mil ↑") the board meets: its least track is 0.20 mm (7.9 mil) and its least clearance **0.1505 mm (5.9 mil)**, with 512 clearances under 6 mil's 0.1524 mm (derived, §4; DRC on a scratch copy at 0.1524 mm), so 6/6 is not met. PCBWay publishes no price per setting; its tolerances page "strongly suggest[s] to design spacing above 6mil(0.15mm) to save cost" (pcbway.com/pcb_prototype/PCB_Manufacturing_tolerances.html, "© 2024", read 2026-12-07), so a finer setting can cost more, and 5/5 is the cheapest setting this board meets |
| Min hole size | 0.3 mm | the board's least hole is the 0.3 mm via (§4) |
| Solder mask | **Black** | |
| Silkscreen | **White** | |
| Surface finish | **Immersion gold (ENIG)** | flat pads for the 0.65 mm-pitch parts and the ADXL354's LCC (§4) |
| Via process | Tenting vias | the board's own setting; the form notes "For Gerber files this choice will not affect anything" |
| **Additional options: "All vias filled with resin and capped"** | **Yes. A requirement, not a preference.** | §1.1 |
| Additional options: "Via in pad" | **No**: the form makes it exclusive with "All vias filled with resin and capped", and the fill is the one to keep | §1.1: the fill covers every via, the 78 in SMD pads included ("If a customer wants all through-holes resin-filled, the surface-mount vias are also treated as via-in-pad", PCBWay's "PCB Via in Pad" page). Say so in the special-request note |
| Additional options: "Paper between PCBs" | Yes, if the price is small | keeps the ENIG surfaces of the 4 spare boards from scuffing in transit |
| Every other additional option | **No** | none applies: no castellations, edge plating, press-fit or countersunk holes (M2 pan-head screws), Z-axis milling or cavities; no controlled-impedance nets (the signals are low-frequency analog), so no impedance control or custom stack-up; halogen-free, carbon ink, black core, embedded copper, semi-flex, hybrid, back drill and hard gold are not needed |
| Remove product No. | **"Yes (extra+$ 1.5)"** | the owner: no fabricator's mark (fab-prep design spec, 2026-12-06); the back carries the lab's branding (§4a) |
| Quantity | **5 boards** | |
| Assembly | **Turnkey, top side, 1 board** | §1.2: confirm that 1 of 5 is accepted |
| Assembly type | SMT and through-hole | 137 SMD parts and 22 through-hole parts, all on the top (§5) |
| Unique parts / SMD / through-hole | **69 lines** (59 SMD, 10 through-hole); **137** SMD and **22** through-hole parts placed; BGA 0 | derived, `shook-bom-pcbway.csv` |
| Surface finish thickness (ENIG gold) | **Default** (the thinnest) | the gold only protects the pads until reflow; thicker gold is for wire bonding or contact surfaces, and this board has neither. PCBWay's Advanced table gives Au 1–8 µin over Ni 100–150 µin (§4) |
| Function test | **No** | it needs the owner's test procedure and fixture; for one board, `../bring-up.md` is the function test |
| Firmware loading | **No** | nothing on the board is programmable: no microcontroller, the design is analog (BOM, §5) |
| Depanel | **Yes**: single boards, rails removed | the rails PCBWay adds for assembly (§5.2) must come off for the board to fit the enclosure |
| Press-fit assembly | **No** | every through-hole part is soldered; none is press-fit |
| Cable / wire harness assembly | **No** (the owner makes J1's lead) | the J1 battery lead (JST PHR-2 plug, 2 × SPH-002T-P0.5S, §1.4) is the only harness. PCBWay could make it, but its length and far-end termination at the NP-F plate are not specified here |
| Flying probe test | **Yes**, on the bare boards, if offered | an open/short test of a 4-layer board with filled vias; check the price PCBWay shows |
| X-ray inspection | **1** | the ADXL354 (U5, LCC-14) is the only part with joints hidden under its body, on the one assembled board; every other part has visible leads (SOIC, MSOP, VSSOP, SOT, SOD, SMA) |
| Conformal coating | **No** | it hinders probing and rework of the first board, and must be kept off JP1/JP2, RV1, SW1/SW2, J1 and J2. Revisit for later builds that will see humidity: it protects the hold capacitor and the high-impedance sense nodes from surface leakage, among them `RMSIN_X/Y/Z` (each LTC1966's input, pins 1–3 of U7–U9 and the input-coupling capacitors' `RMSIN_` pads: about 8 MΩ, typical, 1966fb p.3, with `AGND` on pin 1 0.25 mm from pin 2; added by the 2026-12-08 layout review, W3) and `SUMV_AVG` (U10 pin 12, the three R_sum's common node), about 0.69 MΩ since the 2026-12-08 value change: 1 nA of leakage there lifts the resting output by about 11.5 mV at 1.0 g FS and 46 mV at 0.25 g FS (derived; about 1.3 mV at the old 200 k). Flux residue around U10 and R28–R30, and round U7–U9's pins 1–3 and their coupling capacitors, is the near-term risk; `../bring-up.md` §8 says what to do if the resting output reads high |
| Box build | **No** | the enclosure is printed by the owner (`enclosure/`, Form 4B) |

Uploads: `shook-gerber.zip` (Gerbers and the one drill file), `shook-bom-pcbway.csv` (the
BOM), `shook-cpl-pcbway.csv` (the centroid) and `shook-assembly-top.pdf` (the assembly
drawing, §5.1).

**Order note, the owner's choice: the two jumper shunts.** JP1 and JP2 are 3-pin headers, and
neither has a usable setting without a shunt on it (`../non-bom-items.csv`). The shunts are not
placed symbols, so they are on no BOM PCBWay receives (§1.4). If the owner wants the assembled
board to arrive ready to power, add to the order notes: *"Please supply and fit two 2.54 mm
shunts (Würth 60900213421 or equivalent) on the assembled board: JP1 on pins 1–2, JP2 on pins
1–2."* Those are the design's defaults (`hardware/gen/gen_shook_frontend.py`,
`gen_shook_detector.py`; the symbol draws pins 1–2 bridged): **JP1 1–2** ties the ADXL354's
RANGE pin to `AGND`, **±2 g**; **JP2 1–2** sets **1.0 g full scale**. Otherwise the owner fits
them from the separate buy (§1.4), and `../bring-up.md` sets them before power.

### 1.1 Vias in pads: filled and capped, board-wide

**78 vias remain in SMD pads** (`VIAS_LEFT_IN_SMD_PADS` in `hardware/gen/shook_router.py`;
derived, `routing.md`), none of them in the ADXL354's; 68 on the board of the 2026-12-08
reroute, before round 2 of that review moved each op-amp's own bypass beside it. Six are in
the gauge ladder's three top resistors, which round 2 turned 180° (three on `+3V0REF`, three
on the taps). An open via in a pad wicks solder away from the joint during reflow.

So the order **requires filled-and-capped vias** (IPC-4761 Type VII). It is a board-wide
process, not a per-via choice. What PCBWay's pages say, all read 2026-12-07:

- **The quote form**, "Customized Services and Advanced Options", offers "Via in pad" and
  "All vias filled with resin and capped". The via-process note reads "*If you want to do
  filled vias with resin, please select in Additional Options!*", and the options carry
  "We may add extra cost for these special options which will be confirmed after review."
  **No figure is published.** The cost is PCBWay's to quote.
- **"PCB Via in Pad"** (pcbway.com/pcb_service/PCB_Via_in_Pad.html, no date on the page)
  calls it "Via-in-Pad" or VIPPO: resin fill with an electroplated cap. It says "If a
  customer wants all through-holes resin-filled, the surface-mount vias are also treated as
  via-in-pad", and that the process "may be more expensive". No figure.
- **"PCB Via Covering"** (pcbway.com/pcb_service/PCB_Via_Covering.html, no date) sets out
  tented, plugged and filled vias, and names IPC-4761 Type VII "Filled & Capped". It says
  tenting is usually done on vias of 0.3 mm or less. No cost.
- **The capabilities page** (pcbway.com/capabilities.html, "© 2024", no other date) gives
  plugged vias as 0.20–0.40 mm holes at 70 % fullness (Advanced table, row 23). The board's
  vias are all 0.3 mm holes on 0.6 mm pads (§4), inside that range.

**Special-request note** (the order's notes field; the last clause is the 2026-12-08 layout
review's N6): *"All vias filled with resin and capped (IPC-4761 Type VII), board-wide,
including the vias in SMD pads; vias partially overlapping SMD pads to be filled and capped
like via-in-pad; please confirm cap planarity on the 0603 and SOT-23-8 pads."* A via whose
ring only overlaps a pad's edge is still inside that pad's mask opening, so it needs the same
fill; and a cap that is not flat under an 0603 or the SOT-23-8 switch (U13) can tilt the part
at reflow.

If PCBWay will not fill and cap at a price the owner accepts, the fallback is the 68 open
vias, and bring-up then inspects `C51.2` after reflow (`../bring-up.md`, step 6).

### 1.2 Quantity: assembling 1 of 5 is to be confirmed, not assumed

PCBWay's pages disagree on its least assembly quantity:

- "Our minimum is as low as 5 pieces" (pcbway.com/assembly-capabilities.html, read
  2026-12-06 and again 2026-12-07). The page does not say whether that counts bare or
  assembled boards.
- "Assembly MOQ is 1 piece" (help centre, "What's the min quantity of assembly?", last
  updated 12/05/2020, read 2026-12-07).

**Confirm on the quote form, or with PCBWay, that 5 boards with 1 assembled is accepted.** If
it is not, the next choice is the owner's: 5 assembled, or 5 bare boards with the parts kitted
for hand assembly.

**Parts overage on a 1-board order** (assembly FAQ Q6, pcbway.com/assembly-faq.html, read
2026-12-07). For consigned and kitted parts PCBWay asks for at least 50 pieces, and 30 over the
quantity used, of each 0603–2225, SOT, SOD and MELF part; and "1-5" spares of expensive parts.
For turnkey it buys the extra itself. Either way the parts cost of one board is well above one
board's worth. The same answer says "Unused and excessive parts supplied by you or purchased
by us will not be returned by default": ask for them with the boards if they are wanted.

### 1.3 The drill origin departs from PCBWay's screenshot, on purpose

PCBWay's KiCad 9.0 guide ("How to Export Gerber, Drill Files, BOM, and Pick-and-Place Files in
KiCad 9.0", last updated 11/09/2025, read 2026-12-07) plots the Gerbers from the drill/place
origin but shows **"Absolute"** for the drill file. This board sets its drill/place origin at
its own lower-left corner, (0, 66) in KiCad's frame, because PCBWay's centroid pages ask for
the origin there ("How to create a Centroid File", last updated 26/02/2024; "Generate Position
File Centroid File in Kicad", last updated 16/07/2024; both read 2026-12-07). Once an origin is
set, a drill file plotted from Absolute would sit 66 mm away from the Gerbers. So the drill
file is plotted from the place origin too (`--drill-origin plot`), and every file shares one
frame. `export_fab.py` refuses a board whose origin is anywhere else
(`check_place_origin()`), and `tests/test_export_fab.py` checks the holes against the board in
that frame. **Say so in the order notes**, so that PCBWay's CAM does not "correct" it.

### 1.4 What PCBWay's BOM does not carry

`../non-bom-items.csv` lists four items that are no placed symbol, so they reach no generated
BOM. For **5 boards** (quantities from its "Qty per board" column; derived):

| Item | Per board | For 5 boards | Note |
|---|---|---|---|
| 2.54 mm open shunt, Würth **60900213421** | 2 | **10** (one strip) | One on JP1, one on JP2. Würth ships them on a breakable strip; order a strip. Harwin M7566-05 is the CSV's alternate |
| J1 mating housing, JST **PHR-2** | 1 | **5** | The battery-cable side of J1 (S2B-PH-K-S). Also the bench lead for bring-up |
| J1 crimp terminal, JST **SPH-002T-P0.5S** | 2 | **10**, plus spares for practice | One per PHR-2 position |
| **JST PH crimp tool** | | **1** | The CSV: "hand-crimping with generic pliers risks an intermittent battery connection" |
| Solder-paste stencil | 1 | **moot for the assembled board** | PCBWay makes its own for assembly: its assembly FAQ Q10 prices "the cost of PCBA which include the tooling, laser cut steel stencil, and labor" (pcbway.com/assembly-faq.html, read 2026-12-07). Order one only if the four bare boards are to be pasted by hand |

The CSV's stock and price cells are empty for all but the shunt, which means unchecked, not
fine. Check them on the day of the order.

## 2. The files, and how to make them again

All of them are generated. None is edited by hand.

```
python3 hardware/gen/export_fab.py      # everything in this folder but the three below
python3 hardware/gen/print_sheet.py     # ../first-article/shook-print-1to1-top.pdf (not a fab output)
python3 hardware/gen/dfm_check.py       # the DFM check of §4, on a scratch copy of the board
```

`export_fab.py` never refills the zones: it plots the committed, filled board as it is. Two
runs give the same bytes; `tests/test_export_fab.py` holds every file current with the board.

| File | What it is |
|---|---|
| `gerber/shook-*.gbr`, `gerber/shook-job.gbrjob` | F/B copper, In1/In2 copper, F/B mask, F/B paste, F/B silkscreen, Edge.Cuts; KiCad 10.0.5, PCBWay's 9.0 settings (`export_fab.py`'s docstring lists them) |
| `gerber/shook.drl` | **one** Excellon file, plated and unplated together, as PCBWay's screenshot asks; the only unplated holes are the four 2.2 mm M2 holes |
| `shook-gerber.zip` | the `gerber/` folder, zipped, with fixed stamps |
| `shook-pos.csv` | KiCad's position file, every footprint, from the place origin |
| `shook-bom-pcbway.csv` | PCBWay's turnkey BOM: **69 lines, 159 parts** (§5) |
| `shook-cpl-pcbway.csv` | PCBWay's centroid: the **137 SMD parts** only (§5) |
| `shook-assembly-top.pdf` | the assembly drawing: Edge.Cuts and F.Fab, every assembled part's reference (§5.1) |
| `parts-map.csv` | the hand-kept map from each BOM line to a maker part, with stock and the checks behind it (fab-prep Task 5). Not uploaded |
| `fab-dfm.kicad_dru` | the DFM rules of §4. Not uploaded |
| `sources/` | the stack-up record (§3) and the parts evidence of 2026-12-07. Not uploaded |

The first-article print sheet (`../first-article/shook-print-1to1-top.pdf`) is the top copper,
paste, courtyards and fab layer at 1:1, centred on A3. Print it at 100 % on A3 landscape (or
centre the page), and measure the
outline: it must read 96 × 66 mm (`tests/test_print_sheet.py` reads it back at 96.000 ×
66.000 from the PDF).

## 3. The stack-up

The board's stack-up block records **JLCPCB's build `JLC041611-7628`**, the one JLCPCB's
stack-up choice offers as "No requirement" for 4 layers, 1.6 mm, 1 oz outer and 1 oz inner.
The figures are JLCPCB's own record, `sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json`,
copied unchanged from wl-sync, which fetched it from JLCPCB's impedance-template service on
2026-12-05. `tests/test_fab_stackup.py` reads the record and checks both the generator's
`STACKUP` text and the committed board against it, so no figure is restated by hand:

| Layer | Material | mm |
|---|---|---|
| F.Cu | copper, 1 oz | 0.035 |
| | prepreg 7628 × 1 | 0.203 |
| In1.Cu | copper, 1 oz (finished) | 0.030 |
| | core | 1.03 |
| In2.Cu | copper, 1 oz (finished) | 0.030 |
| | prepreg 7628 × 1 | 0.203 |
| B.Cu | copper, 1 oz | 0.035 |
| | pressed thickness | 1.566 |

**PCBWay builds its own stack-up** (controller ruling, fab-prep Task 2, and the wl-sync
precedent). That is harmless here: **nothing on this board is impedance-controlled.** The
stack-up block is the nominal build, kept because it is the one the lab's other 4-layer board
records and because it fixes the board's thickness and copper weights. The block also carries
the finish (ENIG), black mask and white silk.

## 4. DFM: the governing figure, its source, and the board's own figure

**Which figure governs** (controller ruling, fab-prep Task 3 fix round 1; restated in
`fab-dfm.kicad_dru`'s header):

1. PCBWay's **Standard** capability table governs where it states a figure.
2. Where it is silent, the **stricter** of JLCPCB's published figure and PCBWay's Advanced
   table, "normal process" column.
3. One exception, the **component-hole annular ring**: the check holds JLCPCB's 0.20 mm, and
   the two rings below PCBWay Advanced's 0.254 mm are a PCBWay engineering-review item, not a
   board change.

Sources, all read 2026-12-07:

- **PCBWay**: pcbway.com/capabilities.html ("© 2024", no other date). The Standard figures
  quoted are unchanged from the 2026-12-06 reading.
- **JLCPCB**: jlcpcb.com/capabilities/pcb-capabilities ("© 2026"; the page notes "LDI
  equipment upgraded in June 2025"). The figures used are unchanged from 2026-12-06.

The board's figures are **derived** on 2026-12-07: read from the committed board with pcbnew,
or from DRC on a scratch copy with the rules tightened past the board's figure until they
report. `python3 hardware/gen/dfm_check.py` runs the governing rules and reports only the
`H1`/`U5` pair (§4.1); `tests/test_placement.py::test_the_committed_board_passes_the_dfm_check`
asserts that.

| Item | Governing figure | Source | Board |
|---|---|---|---|
| Track width | 0.10 mm | PCBWay Standard, "Min Trace 0.1mm/4mil" | **0.20 mm** least (0.20 and 0.40 mm tracks only) |
| Copper clearance | 0.10 mm | PCBWay Standard, "Min manufacturable spacing is 4mil(0.1mm)" | **0.1505 mm** least (the router keeps 0.15) |
| SMD pad to pad, different nets | 0.15 mm | JLCPCB (PCBWay silent) | **0.15 mm** least, at U12 and U13 (0.65 mm pitch) |
| Via hole | 0.15 mm | PCBWay Standard, "Drill Sizes (CNC) 0.15-6.0mm" | **0.30 mm**, all 484 vias |
| Via diameter | 0.25 mm | JLCPCB (PCBWay silent) | **0.60 mm**, all 484 |
| Via annular ring | 0.15 mm | PCBWay Standard, "Min Width of Annular Ring 0.15mm(6mil)" | **0.15 mm** (0.6 / 0.3), at the figure |
| Component-hole annular ring | 0.20 mm (held); PCBWay Advanced row 17 asks 0.254 | JLCPCB recommended; the exception above | **0.225 mm** J1 (JST PH), **0.250 mm** SW1 (EG1218), then 0.32 mm RV1. **J1 and SW1 are under 0.254: engineering-review item** |
| Plated holes | 0.15–6.0 mm | PCBWay Standard | 0.70, 0.75 ×2, 0.80 ×31, 0.90 ×3, 1.00 ×6, 1.10 ×4, 1.20 ×2, 1.27, 1.524 ×4 mm |
| Unplated holes | 0.50 mm least | JLCPCB (PCBWay's drill row names no NPTH figure) | **2.2 mm** ×4 (M2 bolts) |
| Hole tolerance | PTH ±0.08 mm, NPTH ±0.05 mm | PCBWay Standard | (for the bolts: 2.2 mm holes for M2) |
| Via hole to copper | 0.20 mm | JLCPCB (stricter than PCBWay Advanced row 13's 0.178) | **0.3005 mm** least |
| Plated hole to copper | 0.30 mm | JLCPCB inner-layer figure | **0.3755 mm** least, J1 pad 1's hole to the inner `AGND` planes (DRC on a scratch copy); to tracks and pads, **0.560 mm** least on the board before the 2026-12-08 reroute (SW1 pad 3's hole to a `VHOLD` track; next J1 pad 1 to an `HP_Z` track, 0.600 mm). After round 2 of the 2026-12-08 review a DRC probe on a scratch copy (plated-hole clearance raised to 0.8 mm) reads **0.560 mm** least, SW1 pad 3's hole to a `VHOLD` track again (derived); the same probe reads 0.710 mm on round 1's board (JP1 pad 2's hole to a `VBIAS_RAW` track). The 0.655 mm this row gave for round 1 came from an earlier probe run and is not reproduced by this one |
| Unplated hole to copper | 0.20 mm | JLCPCB | tracks and vias **1.55 mm** least (a `+5V5` track to H4, derived, round 2 of the 2026-12-08 review; 1.63 mm, a `GTRIM_FB` track to H3, on round 1's board; 0.30 mm, an `OUT_PROT` track, before the 2026-12-08 reroute's 2.5 mm keep-out round each hole's centre); the sensor's own pads round `H1` **0.80 mm** from its hole's edge (1.90 mm from the centre, the one named exception, `shook_router.hole_keepouts()`) |
| Via hole to via hole | 0.28 mm | PCBWay Advanced row 10, ≥ 11 mil (stricter than JLCPCB's 0.2) | **0.3374 mm** least |
| Pad hole to hole | 0.45 mm | JLCPCB (stricter than PCBWay Advanced row 10's 0.406) | **0.8106 mm** least (an `AGND` via to C43's `AGND` pad hole, round 2 of the 2026-12-08 review; 0.8591 mm, the same pair, on round 1's board; 0.6905 mm, H3 to a `MARK_V` via, before the 2026-12-08 reroute) |
| Copper to board edge | 0.25 mm | PCBWay Advanced row 19 (stricter than JLCPCB's 0.2) | **0.5005 mm** least (the `AGND` planes) |
| Solder mask bridge, black | 0.13 mm | JLCPCB, black or white mask (stricter than PCBWay Advanced row 23's 4.5 mil, 0.114) | **0.15 mm** least web: the least different-net SMD pad gap, U12 and U13, with no mask expansion. A check at 0.20 finds 12 bridges, all at U12 and U13 |
| Silk text height | 0.8 mm | PCBWay Standard, "Minimum Character Height (Legend) 0.8mm" | **0.8 mm** references; 1.2 mm back text |
| Silk line width | 0.15 mm | PCBWay Standard, "Minimum Character Width(Legend) 0.15mm" | **0.15 mm** references; 0.18 mm back text |
| Silk to pad | 0.15 mm | JLCPCB (PCBWay silent) | DRC at 0.15: clean |
| Silk to silk | none published | | 0.18 mm least |
| Same-net spacing, same layer | 0.25 mm | JLCPCB, "0.25mm" (PCBWay silent) | **23 pairs on 13 nets below it, least 0.05 mm** since round 2 of the 2026-12-08 review (28 on 14 after the reroute, 27 on 12 before it) (§4.2) |
| Board size | 3 × 3 mm least | PCBWay Standard | 96 × 66 mm |
| Finest pitch | | | **0.65 mm**: U12 (VSSOP-8), U13 (SOT-23-8), U7–U9 (MSOP-8); the ADXL354 is a 14-terminal LCC |
| Finish | ENIG, Ni 100–150 µin, Au 1–8 µin | PCBWay Advanced row 20 | ENIG, the flat finish the 0.65 mm parts and the LCC want |

### 4.1 The one DRC exception: the captive bolt under the sensor

`H1` (an M2 hole) and `U5` (the ADXL354) are concentric at (24.00, 18.00) on purpose: the bolt
that clamps the sensor to the enclosure passes under it (design-review, enclosure README). DRC
and the DFM check each report it as `courtyards_overlap` 1 and `npth_inside_courtyard` 1, and
nothing else. `tests/test_placement.py` allows exactly that pair. Both planes are cut back
0.4 mm around all four bolt holes (fab-prep Task 3).

### 4.2 Same-net gaps

JLCPCB publishes 0.25 mm as the least spacing between copper of the same net; PCBWay states no
figure. An approximate scan (derived, 2026-12-07: pairs of track segments on one net and layer
that share no end and lie at least 3 mm apart along the copper; pads are not counted as joins)
finds **27 pairs on 12 nets below 0.25 mm, the least 0.05 mm**: `HOLD_TH` 6, `AGND` 4,
`BANK_2` 3, `PACK_REF` 2, `BANK_1` 2, `PACK_F` 2, `MAXV` 2, `SUMV_FB` 2, and `GND_SW`, `SUMV`,
`TEST_BTN`, `ACC_1V8A` one each. **After the 2026-12-08 reroute** (derived, the same rule
re-implemented: it reads 26 pairs on 11 nets on the board before the reroute, one `SUMV` pair
short of the figure above): **28 pairs on 14 nets, the least 0.05 mm**: `+5V5` 7,
`GAUGE1_LED_A` 3, `BANK_2` 3, `PACK_F` 2, `PACK_REF` 2, `BANK_1` 2, `LDO_FB` 2, and
`ACC_1V8A`, `OUT_SUM`, `SUMV`, `MAXV`, `SHOOK_OUT`, `RMS_X`, `BANK_3` one each. **After round 2
of that review** (derived, the same re-implemented rule): **23 pairs on 13 nets, the least
0.05 mm**: `+5V5` 3, `BANK_2` 3, `AGND` 2, `PACK_F` 2, `MARK_V` 2, `PACK_REF` 2, `HOLD` 2,
`BANK_1` 2, and `HP_X`, `ACC_1V8A`, `MAXV`, `RMS_X`, `BANK_3` one each. They are the router's doglegs folding back beside themselves.
Same net, so no electrical fault is possible; the risk is a mask sliver or an etch trap in a
0.05 mm slot. **Listed, not changed** (no hand edits to the board). PCBWay's review may flag
them; `../fab-look.md` carries it.

## 4a. The lab's branding on the back

On `B.SilkS`, white on black: wl-style's one-colour avatar (`w` and italic `l` in the ring) at
0.15 mm per art unit, **24.0 mm** across (the owner asked for "about 25"; 0.1513 mm/unit is the
most that clears the through-hole pads), with "Westerberg Lab", "westerberglab.be" and
"wl-xshook" in 1.2 mm stroke text at 0.18 mm beside it (`hardware/gen/silk_art.py`, fab-prep
Task 4). It clears every pad, hole and keep-out; the board DRC and the DFM check both pass with
it.

**26 vias lay under the art, all tented** (28 whose pad touches a back-silk shape after round 2 of
the 2026-12-08 review, 27 after the reroute, derived; the same count reads 32 on the board before it, so it is not the
count that gave 26) (controller ruling, fab-prep Task 4: no via
keep-out, which left 8–15 nets unrouted). Over a tented 0.3 mm via the mask dips, and white
ink printed on it can show a **pinhole or an uneven patch**. That is cosmetic.
**Filling and capping every via (§1.1) should make it moot**: a capped via is flat under the
mask, so the ink prints on a level surface. That is the expected result of the process, not a
figure PCBWay publishes: confirm it with PCBWay when the fill is quoted.

There is no fabricator's mark: "Remove product No." is set to Yes (§1).

## 5. Assembly

- **Turnkey**: PCBWay buys every part by the maker part number in `shook-bom-pcbway.csv`. It
  offers "Surface Mount (SMT), Thru-Hole (THT) and hybrid" and fine pitch to 0.25 mm
  (assembly-capabilities.html, read 2026-12-07). Every part is on the top side.
- **The BOM**: 69 lines, 159 parts (67 lines until 2026-12-08, when the owner-approved value
  change gave Rf_a, `R35`, its own 121k line, `../design-review.md` row 27; 68 lines and 155
  parts until the same day's reroute added the 22 nF C0G line, three parts, and a 21st 0.1 µF,
  row 28): 59 SMD lines (137 parts) and 10 through-hole lines (22
  parts: the four supercapacitors, six 0.47 µF film capacitors, four 2.2 µF film capacitors,
  J1, J2, JP1, JP2, R5, RV1, SW1, SW2). `TP1` and `TP2` are copper only, with no part, and are
  left off. The Substitutes column says Yes or No on every line; 27 lines say No (26 before the 22 nF, whose MPN is locked): the parts
  with no substitute the design allows, among them most ICs, the connectors, the switches and
  the supercapacitors (`parts-map.csv` says why for each).
- **The centroid**: Designator, Mid X, Mid Y (mm), Layer, Rotation, for the 137 SMD parts
  only ("Only surface mounting parts are listed in the Centroid", PCBWay's centroid page). The
  through-hole parts are in the BOM only, and PCBWay places them from the drawing and the
  silk ("THT designators can be excluded", smt_ordering_guide.html, read 2026-12-07).
- **Rotation**: KiCad's own orientation, unchanged: degrees, anticlockwise seen from the top,
  zero at the footprint's library orientation. PCBWay publishes no zero orientation of its own
  and says that "If the direction is different from the PCBWay convention, it needs to be
  clarified with us" and that "Our sales will contact you for confirmation if we meet any
  questions" (smt_ordering_guide.html, the spec dated December 30, 2018, read 2026-12-07).

### 5.1 Hidden references and the assembly drawing

Thirteen silk references are hidden for want of a clear place: C45, C47, R23, R34, R44,
R47, R53, R57, R58, R59, R62, R65, and H1 (not assembled); fourteen after the 2026-12-08
reroute, with C20 as well, which shows again since round 2 of that review; thirteen before
the reroute, with D4 where R23 and R34 are now. PCBWay asks that the centroid's
designators "match the designators in silkscreen layer or assembly drawing file"
(smt_ordering_guide.html). So `shook-assembly-top.pdf` draws the outline and the fab layer with
**every assembled part's reference**, and is uploaded with the BOM. None of the thirteen is
polarized (D4, the one that was, shows again).

### 5.2 Rails, panels and fiducials

- **Size.** PCBWay assembles boards from 10 × 10 mm ("Boards smaller than this size need to
  be panelized") to 250 × 500 mm (assembly-capabilities.html, read 2026-12-07). The 70 × 70 mm
  minimum this repository's plan carried is not on any PCBWay page read; 96 × 66 mm is inside
  PCBWay's range.
- **Panelization.** Assembly FAQ Q13: "Panelization is needed when your PCB dimension is
  smaller than 50mmx100mm, or when your PCB is of any shapes". 96 × 66 mm is above 50 mm on
  both sides but under 100 mm on one, so the FAQ does not settle it: **ask**.
- **Rails.** Assembly FAQ Q14: "If the clearance between the board's edge and copper features
  is less than 3.5mm (138mil), or your boards need to be panelized for some reason, Break-away
  rails (Break-away tabs) must be added at the two longer paralleled edges of the boards to
  ensure that the boards can be assembled by the machine" (read 2026-12-07). Derived from the board, taken to
  the `Edge.Cuts` line itself: the nearest copper features are the `AGND` planes at
  **0.5005 mm**; the nearest pads are at **0.755 mm** (D8–D10, the gauge LEDs), and courtyards
  come to **0.455 mm** (D8–D10, J1). So
  **ask PCBWay to add rails on the two 96 mm edges**, or to supply the board as "Panel by
  Supplier" with rails. The rails and the tabs are PCBWay's to design ("Panel Requirements for
  Assembly": panels 50 × 50 to 330 × 530 mm, tab width at least 2 mm).
- **Fiducials.** The board has **none**. PCBWay's panel page says "usually there are 3 fiducial
  marks in each panel", 1.0 mm with a 1.7 mm mask opening, "placed in the middle of edge
  rails". **Ask for them on the rails** PCBWay adds.

### 5.3 What to check in PCBWay's placement confirmation

PCBWay confirms placement by hand, not with an online preview. When its engineers send the
confirmation (pictures or a question list), check one part of each family against the drawing
and the silk. Pin 1 or the cathode is the mark to look for:

| Family | Parts | Mark |
|---|---|---|
| ADXL354 LCC-14 | U5 | pin-1 chamfer on the silk; the part sits over the M2 bolt (§4.1) |
| SOIC-14 | U6, U10, U11, U15 | pin-1 triangle |
| SOIC-16 | U2 (rotated 90°) | pin-1 triangle |
| SOIC-8 | U3, Q1 | pin-1 triangle |
| MSOP-8 | U7, U8, U9 | pin-1 triangle |
| VSSOP-8 | U12 | pin-1 triangle |
| SOT-23-8 | U13 | pin-1 triangle |
| SOT-23-5, TSOT-23-6 | U14, U1 | pin-1 triangle |
| SOT-23 | U4, Q2, D6 | pin-1 triangle |
| SMA | D1 | cathode bracket |
| SOD-123 | D2, D3, D4, D5, D7 | cathode bracket |
| LED 1206 | D8, D9, D10 | cathode bracket |
| Supercapacitors, through-hole | C2–C5 | "+" on the silk; hatched negative half |
| JST PH | J1 | **unconfirmed** on the silk; the housing is keyed |
| Trimmer | RV1 | **no silk mark**; pin 1 is the square pad |
| Headers | JP1, JP2 | pin-1 outline |

`../fab-look.md` carries RV1, J1 and D4.

## 6. What still waits

- The quote itself: price, the fill-and-cap cost (§1.1), and the answer on 1 assembled of 5
  (§1.2), rails, panel and fiducials (§5.2).
- PCBWay's engineering review: the J1 and SW1 rings (§4), the 23 same-net gaps (§4.2), and
  the drill origin (§1.3).
- Parts stock at the moment of ordering: `../fab-look.md` lists every part that is
  unstocked, single-source or end-of-life. U12 is TLV7032QDGKRQ1 since 2026-12-23, because
  TLV7032DGKR had no stock; DigiKey is its only stock read.
- The owner's look (`../fab-look.md`). The design-review sign-off (`../design-review.md` §7)
  was given on 2026-12-23.
