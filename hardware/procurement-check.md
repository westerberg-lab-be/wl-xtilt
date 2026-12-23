# wl-xshook procurement check

**Created 2026-08-15.** The plan's Task 0 Step 4 called for this file and it was never produced;
`design-review.md` §4 named its absence as "the single largest open item this sign-off carries
forward", with **56 of 56 BOM lines** having no manufacturer part number, no stock, no price and
no lead time. This closes the part-number half of that.

**What this file does:** names a specific, orderable part for every line, with the grade, package
and tape/reel suffix, and flags the places where ordering from `shook-bom.csv` literally would buy
the wrong thing.

**What it deliberately does not do:** lead time and the battery/cell choice are still a human's
job with a distributor and a datasheet open, exactly as `part-selection.md` says, and those cells
stay empty on purpose.

**Updated 2026-08-17.** Stock, price and lifecycle for all 23 named MPNs below were closed against
the DigiKey Product Information V4 API — a distributor being open programmatically closes those
three columns, but it is not the same act as a person confirming a part is right for the circuit.
The `Checked` column says so directly: rows closed this way read `2026-08-17 (API)`, never a
person's initials, so the two kinds of verification stay visually distinct. **An empty cell here
still means nobody has checked, not that it is fine — it is now a smaller set of cells: lead time,
the cell/battery choice, and the two open decisions flagged near the end of this file.**

**Updated 2026-09-12 (Phase 2, EMC/shielding).** Sec.4 of the Phase 2 plan placed five new
components this file's 2026-08-17 pass could not have seen: the USB-input TVS (`D1`), the
doubler's own filter inductor (`L2`), the output ferrite (`FB1`), the USB common-mode choke
(`L1`), and a bare shield tie-point pad (`TP2`, no part to order — same class as `TP1`). All
four orderable ones are added below with the same DigiKey-API evidence columns as the rest of
this file, dated `2026-09-12 (API)` to keep the two check passes visually distinct exactly as
the paragraph above already does for the original 23. **Three of the five are chosen on a
parameter that is not their headline value** — `L2` on DCR (the +5V5 headroom budget closes on
paper at 174mV; a substitution on inductance alone could spend it silently), `FB1` on DCR (the
published 100Ω output impedance in `docs/interface-note.md` depends on it), and `L1` on DC
current rating (winding {2,3} now carries the full ~500mA USB charge current as its return
path, not just leakage) — each row below names the datasheet document and revision the DCR or
current figure was actually read from, not the distributor's parametric summary field.
Reference designators also moved throughout this pass — Sec.4's thirteen new components shift
every downstream `next_ref()` counter — so **every designator this file names below was
re-verified directly against the regenerated `shook-bom.csv` on 2026-09-12, not assumed to have
held from the 2026-08-17 pass.** Three rows changed part as a result (see "5. Reference
designators moved" below); none of the other twenty were affected.

**Updated 2026-09-12 (Phase 3 Task 1).** `L2`'s own row below is re-selected. The
`SRR1210A-101M` named above was never checked against the region it had to physically fit
in on the board, because Phase 2 is schematic-only and `gen_shook_pcb.py` did not yet know
`L2` existed at all — exactly the gap the Magnetics section's own "what this check did not
look at" paragraph, below, already named as open. Phase 3 Task 1 closed that gap and found
the part failed it: a 12×12×10mm inductor does not fit in `REGION_POWER` (34×23mm) alongside
this rail's own doubler IC, its own reservoir/pump caps, the charger, LDO and reference —
needing roughly 12mm more region width than any adjacent region has to spare, confirmed
empirically, not estimated. Re-selected to `SRN6045TA-101M`: DCR 0.456 Ω, still inside the
2.0 Ω ceiling this part was always supposed to be chosen against, in a 6.0×6.0×4.5mm package
instead of 12×12×10mm. `FB1` and `L1` — the other two parts this same "what this check did
not look at" gap named — were also checked against the board in Phase 3 Task 1 and do fit
their assigned regions without issue; only `L2` needed re-selection. The Magnetics row and
the API cross-check section below are both updated to the new part.

---

## Read this first: four things that are wrong in the BOM as it stands

### 1. Two diodes are through-hole part numbers on surface-mount footprints

**Ref cells updated 2026-09-12 — see finding 5.** This finding's own designators shifted in the
same Phase 2 ref-cascade finding 5 records elsewhere in this file; unlike finding 3 (a package
correction whose historical "1206" framing is harmless to leave as prose), leaving `D1`/`D2`–`D4`
here would be actively dangerous — `D1` now names the USB-input TVS (a `D_SMA` package, see the
Semiconductors table), a completely different physical part from the bootstrap Schottky this
finding is about. Silently misreading this table's `D1` as "the Schottky" and ordering a
SOD-123 against the TVS's footprint is exactly the class of defect this file exists to prevent,
so the Ref cells below are corrected in place, not merely footnoted.

| Ref | BOM says | That part is | Footprint on the board | Order instead |
|---|---|---|---|---|
| `D2` (was `D1`) | `1N5817` | **DO-41, axial through-hole** | `Diode_SMD:D_SOD-123` | **`B5817W`** (Good-Ark Semiconductor) — 20 V, 1 A Schottky, SOD-123 |
| `D3`–`D5` (was `D2`–`D4`) | `1N4148` | **DO-35, axial through-hole** | `Diode_SMD:D_SOD-123` | **`1N4148W-7-F`** (Diodes Inc) — 100 V switching, SOD-123 |

Both are the industry-standard *generic* numbers for their function, and both name glass axial
parts. The SMD versions carry a different suffix — `W` for SOD-123 — and are different order
codes. Ordering the values in `shook-bom.csv` verbatim delivers parts that physically do not fit
the land pattern. Nothing in this project would have caught it: the footprints are correct, the
netlist is correct, and ERC/DRC never compare a value string to a package.

**`D2` (the bootstrap Schottky, named `D1` when this history was first written) carries a second
layer of history worth stating plainly, not just correcting silently.** `B5817W-7-F` (Diodes Inc)
— named above until this correction — was this file's own original recommendation for fixing the
through-hole/SMD mismatch: right on package, wrong on availability. It was later found to return
zero results at DigiKey, genuinely unstocked, not a live-count fluctuation. The part actually
verified and committed to the schematic and `shook-bom.csv` is a *different manufacturer's*
SOD-123 Schottky at the same 20 V/1 A rating: **`B5817W`, Good-Ark Semiconductor** — no `-7-F`
suffix, not a shortened form of the Diodes Inc code but a genuinely different order code from a
different maker. The table above and the Semiconductors table below both now name the Good-Ark
part under its current reference, `D2`; a reader going by an older revision of this file, or by
memory of the first recommendation, would reach for the wrong part number *and* the wrong ref.

### 2. The two jumpers have no shunts on the BOM at all — CLOSED 2026-08-17

`JP1` (RANGE) and `JP2` (FS gain) are 3-pin headers whose whole purpose is a *movable link*.
`shook-bom.csv` lists the headers and **not the shunts**, so a build ordered from it arrives with
no way to select either option — and both default positions depend on a link being fitted
(`gen_shook_detector.py` documents JP2's default as "pins 1-2 bridged"). Order **2 minimum**, and
realistically a strip: 2.54 mm open shunt, e.g. Würth **`60900213421`** or Harwin **`M7566-05`**.

**Closed 2026-08-17.** A shunt is not a placed symbol and never appears in the netlist, so it
cannot be fixed the way findings 1 and 4 are — there is no schematic part for `sch.place` to
touch, which is exactly why this survived a locked BOM and a passing `test_bom.py`. It is now
tracked as a non-BOM item in `hardware/shook/non-bom-items.csv`, seeded with Würth `60900213421`,
verified **Active, 144,168 in stock, $0.30 at DigiKey on 2026-08-17 (API)** — quantity 2 minimum
per board, realistically a strip. That file also carries `J1`'s mating cell lead (`PHR-2` housing
plus `SPH-002T-P0.5S` crimps — named in this file since it was first written, ordered by nothing
until now) and a stencil. **`shook-bom.csv` itself is unchanged and still structurally cannot
carry an accessory like this** — closing this finding means the omission now has a tracked home
that a person doing procurement will actually see, not that the BOM grew a way to represent it.

### 3. `C4`/`C5` — 47 µF/1206 for the charge pump needs a DC-bias check, not just a value

47 µF in 1206 is only available as X5R at 6.3–16 V (e.g. Yageo `CC1206MKX5R7BB476`, 16 V). `C5`
sits on `VDBL_RAW`, which the doubler drives to roughly **8.4 V** from a full cell. A 16 V X5R
1206 at 8.4 V typically loses **50–70 % of its capacitance to DC bias** — so a nominal 47 µF
reservoir may behave as 15–25 µF, directly raising pump ripple into the LDO.

This is not a reason to change the design; it is a reason to **choose the part on its bias curve
rather than its printed value**, and to consider a 1210 or 25 V part if the footprint allows.
`gen_shook_power.py` sized these as 47 µF; nothing in this project models bias derating.

**PARTIALLY ADDRESSED — downgraded from CLOSED on 2026-09-12 (final whole-branch review).**
`C4`/`C5` did move to `Capacitor_SMD:C_1210_3225Metric`/25V/X5R during this project's Phase 2
work, and the heading above still reads "1206" because that is this finding's original,
historical framing — the Passives table below reflects where the part actually landed (a 1210
row, not a 1206 one). **But what was adopted is this finding's parenthetical, not its primary
instruction.** The finding asks for the part to be chosen *on its bias curve*; the closure
changed the package and the voltage rating and stopped there. **No bias curve has been read for
any candidate**, and the two 47 µF/25 V/1210 X5R parts the Passives table names are explicitly
recorded there as "generic passives, no specific MPN chosen for either" — so there is no
specific part whose derating could be quoted even if someone wanted to.

**Why the gap is real and not pedantry.** A 25 V X5R in 1210 at 8.4 V bias still derates
materially — larger case size and higher rating reduce the loss, they do not remove it.
Going from a 50–70 % loss to a smaller, unmeasured loss is not the same as making the 47 µF
marking honest at 8.4 V. The Phase 2 plan (Task 2) asserted that 1210/25 V "keeps the 47 µF
marking honest at 8.4 V bias"; that assertion is unsupported, and it is a defect in the plan
rather than in the execution that followed it.

**Practical impact is bounded, which is why this is a downgrade and not a reopening.** `C5` sets
the pump's ripple *amplitude*, not the LC corner — Sec.4.2's 100 µH/10 µF filter sits behind it
and still delivers its ~48 dB at the 80 kHz carrier regardless of how much of `C5`'s marked
capacitance survives the bias. Nothing in the +5V5 headroom budget or the output contract
depends on the reservoir's exact value.

**To close this properly** someone must pick one of the two candidates, read *that* part's own
C-vs-DC-bias curve from its manufacturer's data, and record the derated capacitance at 8.4 V
here — the same "read the document, quote the number" standard every `L1`/`L2`/`FB1` row below
already meets. It was not done on this pass because it needs a specific MPN chosen first and a
manufacturer curve read rather than inferred, and inventing a derating figure would be worse
than leaving the finding honestly open.

### 4. `D7`–`D10` (was `D6`–`D9`) — `APTL3216SGC` is real and correctly documented, and still not buyable

**Ref cells updated 2026-09-12 — see finding 5.** Same reasoning as finding 1 above: `D6` now
names the `BAT54S-7-F` output clamp pair (see the Semiconductors table), not one of the four
gauge/charge LEDs this finding is about, so the Ref cells are corrected in place rather than left
to misdirect a reader who trusts this table over the regenerated BOM.

| Ref | BOM says | That part is | Order instead |
|---|---|---|---|
| `D7`–`D10` (was `D6`–`D9`) | `APTL3216SGC` | A genuine Kingbright part with a real datasheet — zero stock at every distributor checked | **`APT3216SGC`** (Kingbright) |

Findings 1–3 were found by reading — the schematic, a footprint, a datasheet. This one was found
by querying the DigiKey Product Information V4 API on 2026-08-17 and getting zero hits for
`APTL3216SGC`, corroborated at LCSC and Newark/element14 (not independently re-queried for this
file — hedge accordingly).

By every check short of placing an order, `APTL3216SGC` looks right, and that is what makes it
worth recording carefully rather than just fixing quietly. Kingbright's own datasheet for it
exists (Spec No. DSAH7934/1203004620, Rev V.3B, dated 06/30/2021) and describes exactly the part
this project's own pre-fix docstring was already reading: "Super Bright Green (GaP)", Water Clear,
V_F 2.2 V typ / 2.5 V max @ 20 mA, I_V 8 mcd min / 18 mcd typ, 80° viewing angle. None of those
figures were invented and none were wrong — the original design was reading a real datasheet and
sizing the gauge-LED series resistors against it correctly.

**The actual defect is narrower than "this part doesn't exist," and more interesting:** a real,
correctly-documented part that mainstream distributors simply do not stock. Ordering `APTL3216SGC`
from this BOM would not fail because the part is fictitious — it would fail because nobody sells
it. The fix, **`APT3216SGC`** (no `L`), is a different, distributor-stocked Kingbright series,
chosen because its own datasheet (Spec No. DSAC0900/1203001968, Rev V.18B, dated 12/14/2024) gives
an identical V_F — 2.2 V typ / 2.5 V max — not because `APTL3216SGC` was ever fictitious. See
`hardware/gen/gen_shook_indicators.py` (around lines 219–252) for the full correction and both
datasheet citations; `shook-bom.csv` and the schematic already carry `APT3216SGC`, and the row
below records it too.

Same species as finding 1: a part number that reads as plausible and is not orderable. Unlike
finding 1, this one is not even wrong on paper — reading the schematic, the datasheet, or the
netlist would not have caught it. Only asking a distributor would.

### 5. Reference designators moved, and one of them changed VALUE, not just number

`kicad_sch.py` assigns reference designators via `next_ref()`, seeded across every sheet in
generation order. Adding a component anywhere upstream shifts every same-prefix designator
downstream of it — Phase 2 Sec.4 added thirteen new components (see the "Updated 2026-09-12"
note above), so almost every `D`, `L`, `R` and `C` designator this file named before that phase
now points at a different physical part than it did when this file was written.

**The dangerous case: `C23` used to be 2.2 µF (an averaging capacitor) and now is 0.47 µF (a
high-pass capacitor).** A procurement document that still named `C23` as 2.2 µF would tell
whoever orders parts against it to buy the wrong value for the designator silkscreened on the
board — exactly the class of defect this file exists to catch, reintroduced by the same
mechanism (part addition) that makes this file necessary in the first place. Every designator
in this file was re-verified against the regenerated `shook-bom.csv` and the exported netlist on
2026-09-12, not assumed to have held; the table below shows only what changed.

| Old designator (this file, through 2026-08-17) | Old value/role | New designator (verified 2026-09-12) | New value/role |
|---|---|---|---|
| `D1` | `1N5817` → `B5817W` bootstrap Schottky | **`D2`** | same part, same role |
| `D2`–`D4` | `1N4148` → `1N4148W-7-F` per-axis clamps | **`D3`–`D5`** | same part, same role |
| `D5` | `BAT54S-7-F` output clamp pair | **`D6`** | same part, same role |
| `D6`–`D9` | `APTL3216SGC`/`APT3216SGC` gauge+charge LEDs | **`D7`–`D10`** | same part, same role |
| `D10` | `WP7113ID` USB-CONNECTED indicator | **`D11`** | same part, same role |
| — | *(did not exist)* | **`D1`** | **NEW** — USB-input TVS, see the Semiconductors table |
| `R14`–`R19` with `C15`–`C20` | the six 169 kΩ/0.47 µF pairs forming the 2 Hz high-pass | **`R15,R16,R18,R19,R21,R22`** with **`C17,C18,C20,C21,C23,C24`** | same six pairs, same function, non-contiguous now |
| `C23`,`C27`,`C31` | the three 2.2 µF averaging capacitors | **`C27,C31,C35`** | same three parts, same function — **`C23` is no longer one of them; it is now a 0.47 µF high-pass cap, see above** |
| `R32` = 100 k / `R33` = 140 k | the combiner ratio (`Ra`/`Rb`, MAXV→COMB_AVG / SUMV→COMB_AVG) | **`R35`** = 100 k / **`R36`** = 140 k | same function — `R32` and `R33` now name unrelated 200 k / 20.0 k resistors elsewhere in the summation stage |
| `R37` = 11.0 k / `R38` = 1.0 k | the 1/12 pedestal divider (+3V0REF→PEDREF→AGND) | **`R40`** = 11.0 k / **`R41`** = 1.0 k | same function — `R37`/`R38` now name unrelated parts (100 k combiner-adjacent, 8.06 k gain-trim) |

The bootstrap/clamp/LED/indicator diodes did not change VALUE, only number — the shift is
cosmetic for those rows and this file's Semiconductors table below is updated to match, but
ordering the OLD designator for the OLD value would still buy the right part under the wrong
silkscreen reference. The high-pass/averaging/combiner/pedestal rows are the ones where reading
a stale designator and a stale value together would compound into ordering the wrong PART, not
just mislabeling the right one — which is why `tests/test_netlist.py` resolves all four of those
pairs by NET TOPOLOGY (`_part_between()`), never by designator, and why this file now names them
by value-and-function first, designator second, matching `parse_component_values()`'s own
docstring: a designator "is not a stable identity to hang a test on across regenerations." The
same is true of a procurement document.

---

## Semiconductors and ICs

| Ref | Value on BOM | MPN | Mfr | Notes | Stock | Price | Lead time | Checked |
|---|---|---|---|---|---|---|---|---|
| `U1` | BQ21040DBVR | **`BQ21040DBVR`** | TI | SOT-23-6, tape & reel. **Confirm the charge-voltage option** — the BQ2104x family is suffixed by regulation voltage; this design assumes a standard 4.2 V Li-ion cell. **DigiKey itself shows 0 units in stock on 2026-08-17 — LCSC carries 12,723; recheck DigiKey before ordering, or source from LCSC** | 0 @ DigiKey; 12,723 @ LCSC | $0.99 (DigiKey) / $0.32 (LCSC) | | 2026-08-17 (API) |
| `U2` | LM2660 | **`LM2660M/NOPB`** | TI | SOIC-8. `LM2660MX/NOPB` is the same part on tape & reel | 1,222 | $2.24 | | 2026-08-17 (API) |
| `U3` | LP2951ACM/NOPB | **`LP2951ACM/NOPB`** | TI | SOIC-8. Already a real order code. **The Legacy-vs-New die question is not resolvable from this number** — see `gen_shook_power.py`'s `R_esr` comment; the ESR resistor is fitted unconditionally because of it | 3,967 | $1.60 | | 2026-08-17 (API) |
| `U4` | REF3030EAIDBZR | **`REF3030EAIDBZR`** — *resolved 2026-12-07 (controller ruling 1): the REF30E; see "Open decisions". The note that follows is the 2026-08-17 record* | TI | SOT-23-3, 3.000 V. TI ships **two families**: `REF30` (`REF3030AIDBZR`, confirmed orderable) and the newer `REF30E`. The BOM's `REF3030EAIDBZR` reads as the REF30E part. Both are 3.0 V SOT-23-3 and either would work; they are *different order codes* and the BOM should name one. **See "Open decisions" near the end of this file** | 5,586 (`REF3030AIDBZR` only — `REF3030EAIDBZR` not queried) | $1.29 (`REF3030AIDBZR`) | | 2026-08-17 (API) |
| `U5` | ADXL354C | **`ADXL354CEZ`** | Analog Devices | 14-terminal LCC (E-14-1), ±2 g/±8 g. From the datasheet's own ordering guide, read directly. `-RL`/`-RL7` are reel options. **`ADXL354BEZ` is the ±2 g/±4 g part — not this design** | 127 | $64.40 | | 2026-08-17 (API) |
| `U6`,`U10`,`U11` | MCP6004-I/SL | **`MCP6004-I/SL`** | Microchip | SOIC-14, industrial (−40…+85 °C). `-E/SL` is the extended-temp grade | 4,834 | $0.44 | | 2026-08-17 (API) |
| `U7`–`U9` | LTC1966 | **`LTC1966CMS8#PBF`** (comm.) or **`LTC1966IMS8#PBF`** (ind.) | Analog Devices (Linear) | **`MS8` is the MSOP-8 suffix — this is the package `design-review.md` §3 flags as not literally "SOIC or TSSOP".** Signing that review is confirming this package is acceptable. Do not substitute a leadless variant. **Grade resolved 2026-12-07: the C grade (controller ruling 2). Was an open decision — see "Open decisions" near the end of this file** | 3,812 (`LTC1966CMS8#PBF` only) | $10.43 | | 2026-08-17 (API) |
| `U12` | LM339DR | **`LM339DR`** | TI | SOIC-14, tape & reel. `LM339N` is DIP — wrong package | 32,349 | $0.29 | | 2026-08-17 (API) |
| `Q1` | AO3401A | **`AO3401A`** | Alpha & Omega | SOT-23 P-channel. The charge-inhibit interlock FET | 207,072 | $0.52 | | 2026-08-17 (API) |
| `Q2` | MMBT3904-7-F | **`MMBT3904-7-F`** | Diodes Inc | SOT-23 NPN | 329,862 | $0.16 | | 2026-08-17 (API) |
| `D1` | TVS 5.5V | **`SMAJ6.0A-13-F`** | Diodes Incorporated | **NEW, Phase 2 Sec.4.5.** Unidirectional SMA TVS at the USB-C input, clamping VBUS→VBUS_RTN ahead of the CM choke. Chosen on a window, not "5V TVS" alone: standoff (6.0V) must clear USB-PD vSafe5V's 5.5V upper bound (USB-IF spec Table 7.4.3), and clamping voltage (10.3V @ 38.8A, 8/20µs) must sit below `U1`'s (BQ21040DBVR) 30V absolute-maximum IN rating (TI SLUSCE2D §7.1) — verified against Diodes Inc's own datasheet (DS19005 Rev. 19-2, October 2021), Electrical Characteristics table, SMAJ6.0(C)A row, not the search-result summary. Re-verified (not replaced) 2026-09-12: same stock count as the original check, still Active | 203,874 | $0.53 (qty-1, cut tape) | | 2026-09-12 (API) |
| `D2` | 1N5817 | **`B5817W`** | Good-Ark Semiconductor | **SOD-123 — see finding 1 above. `B5817W-7-F` (Diodes Inc) was finding 1's original recommendation and was itself later found unstocked; `B5817W` (no `-7-F`, a different manufacturer) is the part actually verified and committed. Designator moved from `D1` — see finding 5** | 4,544 | $0.23 | | 2026-08-17 (API) |
| `D3`–`D5` | 1N4148 | **`1N4148W-7-F`** | Diodes Inc | **SOD-123 — see finding 1 above. Designator moved from `D2`–`D4` — see finding 5** | 1,672,040 | $0.18 | | 2026-08-17 (API) |
| `D6` | BAT54S-7-F | **`BAT54S-7-F`** | Diodes Inc | SOT-23 dual series Schottky — the output clamp pair. **Designator moved from `D5` — see finding 5** | 92,092 | $0.24 | | 2026-08-17 (API) |
| `D7`–`D10` | APTL3216SGC | **`APT3216SGC`** | Kingbright | **`APTL3216SGC` (with the `L`) is a real, correctly-documented part with zero stock at every distributor checked — see finding 4 above. `APT3216SGC` (no `L`) is a different, distributor-stocked Kingbright series with an identical V_F, 2.2 V typ / 2.5 V max. Designator moved from `D6`–`D9` — see finding 5** | 64,760 | $0.22 | | 2026-08-17 (API) |
| `D11` | WP7113ID | **`WP7113ID`** | Kingbright | 5 mm red THT, the USB-CONNECTED indicator. Already a real order code. **Designator moved from `D10` — see finding 5** | 156,750 | $0.21 | | 2026-08-17 (API) |

**Not on this BOM, but record it here so a substitution cannot go wrong:** if bring-up shows real
crest factors above 4 and the AD8436 fallback is taken (`part-selection.md` §3.2), only
**`AD8436ARQZ`** (QSOP-20) is hand-solderable. **`AD8436ACPZ` is LFCSP and violates this
project's Global Constraint outright.** Never pattern-match on the base number.

---

## Magnetics — Phase 2, chosen on a parameter that is not the headline value

**NEW section, 2026-09-12.** All three parts below were added by Phase 2 Sec.4 and are absent
from the 2026-08-17 pass. Each is selected on a specific electrical figure, not on inductance or
impedance-at-frequency alone — the headline value a lazier substitution would match on. Every
figure below was read from the manufacturer's own datasheet (document number and revision
named), not from a distributor's parametric summary field, per this file's own standing rule.

**What this section's check did NOT look at, matching this file's own finding-2 lesson:**
none of the three parts below had been checked against the routed PCB when this section was
first written, because none of them was on it yet — Phase 2 is schematic-only by its own
constraints, and `gen_shook_pcb.py`'s `role_refs` dictionaries did not yet know these
references existed (carried to Phase 3 as an entry criterion). A schematic-correct,
datasheet-verified MPN is not the same claim as "this footprint is clear on the board," the
exact gap finding 2 and finding 4 both name for earlier parts.

**Phase 3 Task 1 ran that check for all three, 2026-09-12.** `FB1` and `L1` fit their
assigned regions without issue (confirmed via the regenerated board's own `self_check()`,
zero unexpected collisions). `L2` did not: the original `SRR1210A-101M` (12×12×10mm) does not
fit in `REGION_POWER` (34×23mm) alongside this rail's own doubler IC, reservoir/pump caps, the
charger, LDO and reference, once actually checked — needing roughly 12mm more region width
than any adjacent region has to spare. `L2`'s row below reflects the part that replaced it.

| Ref | Value on BOM | MPN | Mfr | Notes | Stock | Price | Lead time | Checked |
|---|---|---|---|---|---|---|---|---|
| `L2` | 100uH | **`SRN6045TA-101M`** | Bourns | **Chosen on DCR ≤ 2.0 Ω (spec Sec.4.2), not on 100 µH alone** — the doubler's +5V5 headroom budget closes on paper at 174 mV and this inductor's DCR is a direct line item in it. **Re-selected 2026-09-12 (Phase 3 Task 1), replacing `SRR1210A-101M`**: that part met the DCR ceiling (0.135 Ω) but its 12×12×10mm footprint does not fit `REGION_POWER` on the board once actually checked (see the section note above) — a floorplan-region check the original 2026-09-12 (Phase 2) pass could not run, because the board did not know `L2` existed yet. Verified against DigiKey's own listing for `SRN6045TA-101M` (2026-09-12, read in full): DCR 0.456 Ω max (still comfortably inside the 2.0 Ω ceiling), Tol ±20% (matches the BOM's own Tolerance field), Irms 920 mA / Isat 1.33 A, package 6.0×6.0×4.5mm — a quarter the footprint area of `SRR1210A-101M` and under half its height. The original small-chip-footprint correction from the first 2026-09-12 pass (`Inductor_SMD:L_1210_3225Metric`, 3.2×2.5mm — no 100 µH part there meets 2.0 Ω DCR) still stands; only the *second* choice, the 12×12mm genuine-1210 part, is what changed here | 39,634 | $0.47 (qty-1, cut tape) | | 2026-09-12 (API) |
| `FB1` | 600R@100MHz | **`742792040`** | Würth Elektronik | **Chosen on DCR ≤ 0.5 Ω (spec Sec.4.3), not on 600 Ω @ 100 MHz alone** — this ferrite sits in series with the published 100 Ω output impedance (`docs/interface-note.md`) and a high-DCR substitution would silently move that figure. Verified against Würth's own datasheet ("WE-CBF SMT EMI Suppression Ferrite Bead", order code 742792040, Rev 003.010, 2020-09-30), Electrical Properties table: R_DC @ 20°C = 0.15 Ω max (comfortably inside the 0.5 Ω ceiling), Z @ 100MHz = 600 Ω ±25%, Rated Current 1500mA (ΔT=20K). 0805, matches the schematic's own footprint exactly | 353,205 | $0.23 (qty-1) | | 2026-09-12 (API) |
| `L1` | CM choke (USB) | **`744224`** | Würth Elektronik | **Chosen on DC current rating (spec Sec.4.5), not on inductance or impedance alone** — after the Task 6 fix round threaded the USB return through this part's second winding, that winding carries the full ~500mA USB charge current as its return path, not just leakage. Verified against Würth's own datasheet ("WE-SL2 SMT Common Mode Line Filter", order code 744224, Rev 007.003, 2023-04-12): Rated Current I_R = 1200mA max (ΔT=40K), clearing 500mA with margin; DCR 0.13 Ω max; Rated Voltage 80V; Filter Type "Power, Signal Line" (this specific SKU, not just the series, is rated for a power line). AEC-Q200 Grade 1. **Reading this datasheet also found a real wiring defect, now fixed in `gen_shook_power.py` — see below** | 14,185 | $2.63 (qty-1, cut tape) | | 2026-09-12 (API) |

**`L1`'s datasheet read caught a wiring defect the abstract schematic symbol could not.**
`Device:L_Coupled`'s own drawn topology pairs pins {1,2} and {3,4}; the real WE-SL2 744224
(confirmed against its own datasheet schematic AND the installed
`L_CommonMode_Wuerth_WE-SL2.kicad_mod` footprint's pad geometry, which agree with each other)
actually pairs {1,4} and {2,3}. Wired to the symbol's own assumption, VBUS and AGND would have
shared one real winding — a ~0.13 Ω near-short from raw USB power to the board's ground
reference on every cable insertion — while VBUS_F would never have been reached from VBUS at
all. This was not discoverable before a real MPN existed to read a real datasheet from, which is
this task's job; it is fixed in `gen_shook_power.py`'s CM choke placement, re-verified against
`kicad-cli sch erc` (0 violations) and the full test suite (107 passed, after a coordinator fix
round added `test_cm_choke_real_winding_pairs_carry_the_intended_nets` in `tests/test_netlist.py`
— it asserts the real {1,4}/{2,3} pin pairing directly, confirmed to fail under the old wiring
before being accepted passing) after the fix. The real pairing is also called out on-sheet next
to `L1`'s own placement in `power.kicad_sch` (`gen_shook_power.py`'s `_place_annotations`), not
left only in a code comment.

---

## Connectors, switches, mechanical

| Ref | Value on BOM | MPN | Mfr | Notes | Stock | Price | Lead time | Checked |
|---|---|---|---|---|---|---|---|---|
| `J1` | Battery cell (JST-PH) | **`S2B-PH-K-S(LF)(SN)`** | JST | 2-pin, 2.00 mm, side entry. The mating cell lead needs a `PHR-2` housing + `SPH-002T-P0.5S` crimps — **now tracked in `hardware/shook/non-bom-items.csv`, still unpriced there** | 666,500 | $0.11 | | 2026-08-17 (API) |
| `J2` | USB-C (power only) | **`USB4125-GF-A`** | GCT | 6-pin power-only receptacle, top-mount horizontal — matches the footprint exactly | 18,060 | $0.61 | | 2026-08-17 (API) |
| `J3` | SHOOK_OUT (BNC) | **`112404`** | Amphenol RF | Vertical PCB-mount BNC. **Changed 2026-08-15** from a panel-mount part whose body hole was drilled through `U10`/`U11` — see `design-review.md` row 13. The part named at that time, TE **`1-1478204-0`**, has since **gone Obsolete with 0 stock** (absent from Newark and LCSC too) and was replaced 2026-08-17 with **`112404`**, land-pattern verified pad-for-pad against the footprint's exact geometry | 14,548 | $3.72 | | 2026-08-17 (API) |
| `JP1`,`JP2` | pin headers | **`61300311121`** (Würth) | Würth | 1×03, 2.54 mm vertical. **Plus shunts — see finding 2, closed** | 189,007 | $0.13 | | 2026-08-17 (API) |
| — | *(missing from `shook-bom.csv`, and always will be — see finding 2)* | **`60900213421`** | Würth | 2.54 mm shunt, **quantity 2 minimum**, realistically a strip. **Recorded in full in `hardware/shook/non-bom-items.csv`, not just here** | 144,168 | $0.30 | | 2026-08-17 (API) |
| `RV1` | 5.00k | **`3296W-1-502LF`** | Bourns | 25-turn top-adjust trimmer, 5 kΩ. **No tolerance is specified and that is deliberate** — it is trimmed to a measured target at Task 14 | 2,523 | $2.34 | | 2026-08-17 (API) |
| `SW1` | Power (DPDT) | **`JS202011CQN`** | C&K | **This is the part whose throw-to-pole pairing `design-review.md` row 1 could not verify against any document** (its datasheet 403s on every automated fetch). Gated by Task 14 acceptance check 8. Order it, but do not assume the interlock polarity until that bench measurement exists | 63,344 | $0.84 | | 2026-08-17 (API) |
| `SW2` | TEST (momentary) | **`PTS645SM43-2 LFS`** | C&K | 6 mm through-hole tact switch, any 6 mm 4-leg tact on a 4.5×6.5 mm grid fits. **This row previously named `PTS645SM43SMTR92 LFS` — a surface-mount part (DigiKey: Mounting Type Surface Mount, Termination Gull Wing) sitting on this through-hole footprint, procurement-check.md finding 1 in mirror image, introduced by this project's own BOM-closure phase.** Confirmed through-hole directly from C&K/Littelfuse's own PTS645 Series datasheet, not from the suffix or a distributor attribute page alone: the "Ordering Number" key (p.8) defines Insertion Type "`2`" as Thru hole against "`SMTR92`" as surface mount, for an otherwise identical Straight/160 gf/4.3 mm prefix — same body, same actuator height and force as the rejected part, differing only in mounting. PCB layout (p.2) is a 4× 1 mm hole pattern on a 6.5×4.5 mm grid, matching `SW_PUSH_6mm` exactly | 5,301 | $0.27 | | 2026-08-17 (API) |
| `TP1` | ACC_TEMP | *(no part)* | — | A bare plated pad. Nothing to order | | | | |
| `TP2` | SHIELD tie (foil liner) | *(no part)* | — | **NEW, Phase 2 Task 1.** Same class as `TP1` — a bare plated pad, this one the foil liner's single solder tie point, co-located with `J3`'s BNC shell bond (spec Sec.4.1/7.4). Nothing to order | | | | |

---

## Passives — choose a series, not 101 individual parts

**Counts updated 2026-09-12** (Phase 2 Sec.4 added 3 resistors and 5 capacitors, all generic):
104 of the 142 components are generic R/C (62 R + 42 C), and `part-selection.md` deliberately
never chose part numbers for them. They do not need individual research; they need one series
decision each, plus attention to the places where the value is doing real work.

| Class | Qty | Series | Requirement | Stock | Price | Lead time | Checked |
|---|---|---|---|---|---|---|---|
| Resistors, 0603, **1 %** | 62 | Yageo **`RC0603FR-07<value>L`** or Panasonic **`ERJ-3EK<value>V`** | **1 % everywhere** — the project applies a single tolerance across the board (`design-review.md` §2). All values are E96/E24. **+3 at 2026-09-12**: `R14,R17,R20` = 1.00 kΩ, Phase 2 Sec.4.4's RF-susceptibility resistors (one per axis, ahead of each Sallen-Key stage) — same 1 % series, nothing distinct about them | | | | |
| Ceramics, 0603, bypass/decoupling | 24 | Murata **`GRM188`** X7R, ≥16 V | Tolerance is genuinely not critical here — the review says so explicitly rather than inventing a number | | | | |
| Ceramics, 0603, **50 V / C0G / 5 %** | 4 | Murata **`GRM1885C1H<value>JA01D`**-class (C0G/NP0), or equivalent | **NEW, 2026-09-12.** `C40` = 1 nF (Sec.4.3, the output RF shunt) and `C16,C19,C22` = **300 pF** (Sec.4.4, one per axis, the RF-susceptibility shunt paired with `R14`/`R17`/`R20` above). Distinct from the bypass row above: C0G/NP0 specifically (not X7R) because these sit in an RF corner-frequency calculation, where X7R's voltage- and temperature-dependent capacitance would move the corner. **Generic passive, no specific MPN chosen** — the 1 nF value was confirmed as a real, multi-manufacturer, distributor-stocked combination (DigiKey, 2026-09-12: e.g. Murata `GRM1885C1H102JA01D`), not sourced to one datasheet the way `L1`/`L2`/`FB1` above are. **`C16,C19,C22` CHANGED VALUE 10 nF → 300 pF later the same day** (final whole-branch review): the corner had been sized against the 1.00 kΩ board resistor alone, omitting the ADXL354's own on-chip 32 kΩ output resistance, which realized 482 Hz instead of ~16 kHz — below the sensor's 1.5 kHz anti-alias cutoff and below `part-selection.md` §3.1's mandatory ≥1 kHz. 300 pF against 33.0 kΩ restores 16.08 kHz; see `gen_shook_frontend.py`'s `_place_axis_filter()` and `part-selection.md` §2.8's new output-impedance row. **SOURCED 2026-09-12, and the first template named was a bad one.** `GRM1885C1H301JA01D` — the Murata part this row originally reached for — matches on every parameter (300 pF, 50 V, C0G/NP0, ±5 %, 0603) and carries 15 320 in stock at $0.16, but DigiKey reports its lifecycle as **"Not For New Designs"**. So does the ±2 % sibling `GRM1885C1H301GA01D`. Neither should go on a BOM for a board not yet built. **This is the same shape as finding 1 above** — a part that looks fine because stock and price are healthy, while the status field says not to use it — which is why this file records lifecycle at all. **Order instead: KYOCERA AVX `06035A301JAT2A`** — Active, 300 pF, 50 V, C0G/NP0, ±5 %, 0603, 68 804 in stock, $0.14 qty-1. Second source: YAGEO `CC0603JRNPO9BN301`, Active, identical spec, 27 108 in stock, $0.15 — same vendor whose `RC0603FR-07` series this project already uses for its 1 % resistors. Both were returned by a live DigiKey query filtered to in-stock, non-marketplace parts, and both were checked against the same five parameters rather than on part-number similarity. No MPN is placed on the schematic for this line: it stays a generic passive by this project's own convention (`PASSIVE_PREFIXES` in `tests/test_bom.py`), sourced by class here rather than pinned in the BOM. The 1 nF C0G part this row also names (`GRM1885C1H102JA01D`) **was** re-checked and is **Active** — 1 182 357 in stock, $0.10 — so that one stands as written | | | | |
| Ceramics, 1206, 10 µF | 2 | Samsung **`CL31B106K`**-class X7R, ≥16 V, or equivalent | `C2` (charger OUT bypass) and `C8` (LDO output, `R9`'s ESR-zero partner). **Generic, no specific MPN** | | | | |
| Ceramics, 1210, **25 V** | 3 | see below | **`C4`/`C5` 47 µF X5R — read finding 3 above.** **`C6` 10 µF X7R — NEW, 2026-09-12, Phase 2 Sec.4.2's doubler-filter shunt cap (`VDBL_FILT`↔AGND).** Both values confirmed as real, multi-manufacturer, distributor-stocked 1210/25V combinations (DigiKey, 2026-09-12: 47µF/X5R — Taiyo Yuden `TMK325ABJ476MM-P`, KYOCERA AVX `KGM32LR51E476MU`; 10µF/X7R — Samsung `CL32B106KAJNNNE`, KEMET `C1210C106M3RACTU` — both Active, high stock); **generic passives, no specific MPN chosen for either.** Corrects this table's earlier "Ceramics, 1206" framing for `C4`/`C5` — Task 2 moved their footprint to 1210 (see `design-review.md`/Phase 2 carry-forward note); this row and the 1206 row above now match what the schematic actually places | | | | |
| Film, box, **5 %** | 9 | WIMA **`MKS2`** (or FKS2/MKP2 — the footprint takes the family) | **The six 169 kΩ/0.47 µF pairs forming the 2 Hz high-pass** (designators `R15,R16,R18,R19,R21,R22` with `C17,C18,C20,C21,C23,C24` — see finding 5 above; **not** `C15`–`C20`, which this row said until 2026-09-12) and **the three 2.2 µF averaging capacitors** (`C27,C31,C35` — **not** `C23,C27,C31`, ditto). **5 %, and from the same reel across all three axes** — a per-axis mismatch is a channel *gain* error that only shows up as three disagreeing spin-test readings | | | | |

**The values that are not interchangeable** (designators re-verified 2026-09-12 against the
regenerated `shook-bom.csv` — see finding 5 above for what moved and why a designator alone is
not a safe identity to order against):

- **2026-12-08 (owner-approved value change; `shook/design-review.md` row 27).** Two more values
  that are not interchangeable, resolved by net: **Rf_a = 121 k** (`GTRIM_FB`→`COMB`; 100 k until
  this date), which sets the gain trim's reach — a 100 k part here leaves a low-sensitivity
  ADXL354 out of RV1's range; and **R_sum = 2.00 M ×3** (`RMS_X`/`RMS_Y`/`RMS_Z`→`SUMV_AVG`; 200 k
  until this date), which keeps the max selector's inputs from being pulled toward the mean.
  Ordered as YAGEO `RC0603FR-07121KL` and `RC0603FR-072ML` (`shook/fab/parts-map.csv`). The
  designators in the bullets below are this file's 2026-09-12 record and have moved since (NP-F
  power renumbered the sheet: on the current netlist `R35` **is** Rf_a, and the combiner ratio pair
  is `R33`/`R34`) — order against the nets, never the designators.
- **`R35` = 100 k and `R36` = 140 k** (was named `R32`/`R33` before Phase 2's ref shift) — the
  combiner ratio, resolved by net topology (`MAXV`→`COMB_AVG` / `SUMV`→`COMB_AVG`), not by
  designator. These set the 4.670 V trim target; `tests/test_netlist.py` asserts both and
  recomputes the target from them. **`R32` and `R33` are now different, unrelated resistors**
  (200 kΩ and 20.0 kΩ, in the summation stage) — do not order against those designators for this
  function.
- **`R40` = 11.0 k / `R41` = 1.0 k** (was named `R37`/`R38`) — the 1/12 pedestal divider
  (`+3V0REF`→`PEDREF`→`AGND`) that puts the resting output at 0.250 V, the whole liveness
  mechanism (spec §9). **`R37` and `R38` now name unrelated parts** (100 kΩ combiner-adjacent,
  8.06 kΩ gain-trim).
- **The six 169 kΩ / 0.47 µF pairs forming the 2 Hz high-pass** (was named `R14`–`R19` with
  `C15`–`C20`; now `R15,R16,R18,R19,R21,R22` with `C17,C18,C20,C21,C23,C24`, non-contiguous) —
  must match across all three axes.
- **`R9` = 1.0 Ω** (unaffected by the ref shift) — not a decoration. It is the LP2951's
  output-capacitor ESR fix (`design-review.md` row 12). A 0 Ω link here would remove the loop's
  ESR zero.

---

## What is still open

| | |
|---|---|
| **Stock** | Checked 2026-08-17 for the original 23 named MPNs; **checked 2026-09-12 for the 4 Phase 2 MPNs** (`D1`/`L1`/`L2`/`FB1`), against the DigiKey Product Information V4 API |
| **Price** | Checked 2026-08-17 (original 23) and 2026-09-12 (Phase 2's 4), qty-1, same API passes as Stock |
| **Lead time** | **Still open.** Not returned by these queries — a different API call (or a person) would be needed, and nobody has made it |
| **Lifecycle as of today** | Checked 2026-08-17 for the original 23 named MPNs. One was not Active: `J3`'s originally-named part, TE `1-1478204-0`, is Obsolete with 0 stock and has been replaced with Amphenol RF `112404` (see the connectors table above) — every other named MPN, including the previously-unchecked LM2660 and LM339, came back Active. **Checked 2026-09-12 for the 4 Phase 2 MPNs** — all four Active, none Discontinued or EOL |
| **Cell** | **Still open, unchanged. No battery has been chosen.** This blocks more than procurement: the three gauge thresholds (3.90 / 3.70 / 3.50 V) are explicitly provisional until a real discharge curve exists (`design-review.md` §6 item 5), and the runtime estimate of 200–300 h assumes a capacity nobody has picked |

The `Checked` column now holds two different kinds of entry, and they are deliberately not
written the same way. A date with a person's initials means a person looked at the part and
judged it right for the circuit. A date marked `(API)` means a distributor's stock system was
queried programmatically on that date — real evidence, but evidence of a narrower fact (something
can currently be bought) than a person's sign-off (this is the correct part to buy). Every
`Checked` cell in this file today is the `(API)` kind. **An empty `Checked` cell still means
nobody has checked, not that it is fine** — now true of lead time, the cell/battery choice, and
any row this file is silent about, rather than of all 56 lines at once.

### Cost, at qty-1

Summing every named semiconductor (`U`, `Q`, `D` prefixes) and the three board connectors
(`J1`–`J3`) — excluding `JP1`/`JP2`'s headers, `RV1`, `SW1`/`SW2`, the jumper shunt, and every
passive — came to **≈ $111/board ($110.64) at qty-1** as of 2026-08-17. **Updated 2026-09-12:**
Phase 2 added one new `D`-prefix part to this same sum, the USB-input TVS `D1`
(`SMAJ6.0A-13-F`, $0.53 qty-1 cut tape) — the running total is now **≈ $111/board ($111.17) at
qty-1**. `L1`/`L2`/`FB1` (Phase 2's other three added parts) stay outside this sum on purpose,
matching the rule stated above: this rollup is semiconductors-and-connectors only, and this
project classifies `L`/`FB` as passives (see `tests/test_bom.py`'s `PASSIVE_PREFIXES`) even
though this file now names real MPNs for the three in the Magnetics section — their prices
($0.47 + $0.23 + $2.63 qty-1, $3.33 combined, `L2` re-selected 2026-09-12 Phase 3 Task 1) are
recorded there, not folded into this figure.
`U5` (`ADXL354CEZ`, $64.40) and the three `LTC1966CMS8#PBF` parts (3 × $10.43 = $31.29) together
are still **$95.69 of the $111.17 — about 86 %** — concentrated in two lines' worth of parts out
of nineteen. This is a qty-1 API price, not a quote, and it excludes passives, mechanical items,
the shunt, assembly and shipping entirely; it is useful for sizing the problem, not for
budgeting an order.

## Open decisions for the design-review signatory

Both were recorded as **questions with data attached, not as recommendations**, and both were
resolved by controller rulings on 2026-12-07 (fab-prep Task 5 fix round 1), with the reasons below.

### `U4` — RESOLVED 2026-12-07: the REF30E, `REF3030EAIDBZR`

**Resolved by controller ruling 1 (fab-prep Task 5 fix round 1, 2026-12-07).** `U4` is TI's
REF30E, ordered as `REF3030EAIDBZR`, the SOT-23 (DBZ) orderable; `Value` and `MPN` now agree
(`gen_shook_power.py`, `_place_reference`). The reasons, from TI SBVS032K:

- the REF30E's recommended input runs from VOUT + 0.2 V to 5.75 V (§6.3, p. 4); the REF30's
  stops at 5.5 V, and `+5V5` reached 5.609 V (5.509 V since 2026-12-12, when `R6` went to 34.0k: still over);
- it is the family `_place_reference`'s docstring already described (±0.1 % initial, p. 6;
  15 ppm/°C over 0–70 °C, p. 7), so the stale-accuracy hazard this section warned of is closed by
  choosing the part the claim was written for, not by rewriting the claim;
- it states an output-capacitor range (0.1–22 µF, ESR 10–500 mΩ, p. 7), which `design-review.md`
  row 25 checks; the ESR side stays a bring-up check there.

`npf_budget.py` now carries the REF30E's figures (initial 0.1 %, drift 15 ppm/°C, IQ 37 µA max)
in place of the REF30's (0.2 %, 50 ppm/°C, 59 µA); the trip, cue and holdover figures that moved
are listed in `.superpowers/sdd/2026-12-06-wl-shook-fab-prep/task-5-report.md`, "Fix round 1".
Same DBZ pinout for both families (p. 3: IN 1, OUT 2, GND 3), so the symbol and footprint stand.
Stock on 2026-12-07: DigiKey 2,099, 26-week lead (`hardware/shook/fab/parts-map.csv`).

The record of the question as it stood (2026-08-17) is in git history before this commit.

### `U7`–`U9` — RESOLVED 2026-12-07: the commercial (C) grade

**Resolved by controller ruling 2 (fab-prep Task 5 fix round 1, 2026-12-07): `LTC1966CMS8#PBF`,
the C grade, specified over 0–70 °C.** That range is the board's temperature span:
`npf_budget.py` takes 0–70 °C (`T_AMB_RANGE_C`) from it for the reference drift, the rail-failure
trip and the swap cue. Stock on 2026-12-07: C grade DigiKey 3,507, Farnell 1,256; I grade DigiKey
728, Farnell 0 (both Active, 36 weeks; `hardware/shook/fab/parts-map.csv`). The 2026-08-17 table
below is kept as it was.


| MPN | Grade | Stock | Price (qty-1) |
|---|---|---|---|
| `LTC1966CMS8#PBF` | Commercial | 3,812 @ DigiKey | $10.43 |
| `LTC1966IMS8#PBF` | Industrial | 0 @ DigiKey; 29 @ Newark; 179 @ LCSC | $15.81 (Newark) / $22.97 (LCSC) |

All figures 2026-08-17. The commercial grade is what `MPN` currently records. This is **a
temperature-range call for the design-review signatory, not an availability one** — the industrial
grade is real and buyable, just from a different distributor at a materially higher qty-1 price,
and three are needed per board either way. Recorded here as an open question with the data
attached; no recommendation is made.

---

## API cross-check of the Phase 2 parts — 2026-09-12

Every parametric figure this file states for the four sourced Phase 2 parts was re-queried against the
**DigiKey Product Information v4 API** and matched. Earlier passes could not do this — the sandbox denies
outbound network, which is why those attempts recorded timeouts rather than results. Run with that
restriction lifted, the API answered immediately.

| Part | This file claims | DigiKey returns | |
|---|---|---|---|
| `L2` `SRN6045TA-101M` | DCR 0.456 Ω max; ±20 %; Irms 920 mA / Isat 1.33 A; 100 µH | 456 mΩ max; ±20 %; 920 mA / 1.33 A; 100 µH | exact |
| `FB1` `742792040` | R_DC 0.15 Ω max; Z 600 Ω @ 100 MHz; 0805 | 150 mΩ max; 600 Ω @ 100 MHz; 0805 | exact |
| `L1` `744224` | I_R 1200 mA max; DCR 0.13 Ω max; 80 V | 1.2 A max; 130 mΩ max; 80 V DC | exact |
| `D1` `SMAJ6.0A-13-F` | standoff 6.0 V; clamp 10.3 V @ 38.8 A; $0.53 qty-1 | 6 V typ; 10.3 V max @ Ipp 38.8 A; 400 W; $0.53 | exact |

**`L2`'s row is the 2026-09-12 (Phase 3 Task 1) re-run**, against `SRN6045TA-101M` rather
than the `SRR1210A-101M` this cross-check originally ran against — see the Magnetics
section above for why. The other three rows are unchanged from the original pass.

All four are **Active**, none EOL or discontinued, all in stock at qty-1 (39 634 / 353 205 / 14 185 /
203 874). Unit prices qty-1: $0.47 / $0.23 / $2.63 / $0.53.

**One figure differs in basis, not in value.** This file records the ferrite's rated current as
1500 mA (ΔT = 20 K), read from Würth's own datasheet; DigiKey lists "Current Rating (Max) = 2 A". Würth
publishes both a ΔT = 20 K and a ΔT = 40 K figure and DigiKey carries the higher one. Not a conflict —
but the two numbers are not the same measurement, and either clears this design's requirement.

**Two consequences worth recording, both favourable:**

- **The `+5V5` headroom budget is more comfortable than it is written.** `gen_shook_power.py` costs the
  budget 20 mV against the *specified ceiling* of DCR ≤ 2.0 Ω. The part actually chosen
  (`SRN6045TA-101M`, re-selected 2026-09-12 Phase 3 Task 1) is 0.456 Ω, so the real cost at 10 mA is
  **4.56 mV** and the margin is ~169.4 mV rather than the recorded 154 mV. The annotation is
  deliberately written against the ceiling, which is the right direction to be wrong in: a compliant
  substitution cannot invalidate it.
- **The published 100 Ω output impedance is barely touched.** `FB1` at 0.15 Ω against a 0.5 Ω ceiling makes
  the series element 100.15 Ω nominal — inside the ±1 Ω the 1 % resistor already carries, which the ceiling
  alone did not guarantee.

The Middlebrook figure in `gen_shook_power.py` already uses the real 0.456 Ω rather than the ceiling
(Q ≈ 6.93, peak |Z_out| ≈ 21.9 Ω, margin ≈ 28.6 dB); this check confirms the DCR that figure rests
on. **Before the 2026-09-12 Phase 3 Task 1 re-selection**, this margin was ≈18 dB against
`SRR1210A-101M`'s 0.135 Ω — a lower-DCR part damps this LC less well, the inversion
`gen_shook_power.py`'s own comment records, and the re-selection improved this margin as an
unplanned side effect of a change made for board area alone.
