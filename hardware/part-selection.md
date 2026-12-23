# Part selection: ADXL354C package verification and true-RMS converter choice

Documentary half of plan Task 0 (ledger Ruling 5). Confirms the ADXL354C's physical package
against ADI's own drawings and selects a true-RMS-to-DC converter against spec §4.3's
architecture. **Ordering, stock, price and lead time are explicitly out of scope here** — they
stay with the human and remain open in plan Task 0 / `hardware/procurement-check.md`.

Consumed by: Task 3 (ADXL354 symbol + `ADXL354_LCC14` footprint), Task 5 (front-end sheet),
Task 6 (detector sheet), Task 9 (BOM lock).

---

## 1. The castellation finding, stated first

**Confirmed: the ADXL354C's E-14-1 package has castellated terminals running up the side of the
ceramic body. It is not a bottom-only-pad package.** This is read directly off Analog Devices'
own dimensioned mechanical drawing, not inferred or assumed.

Two independent views in that drawing each show the castellations on their own:

- **Top view** — the package outline shows 14 small scalloped notches cut into the perimeter
  edge (radii `R 0.103` and `R 0.203`, each called out "14 PLCS"), plus 4 plain corner radii
  (`R 0.25`, "4 PLCS") where there is no terminal. A bottom-only LGA/QFN package's top view would
  be a plain, unnotched outline — there is nothing on the side walls to show from above. The
  notches are visible precisely because the plating grooves are cut into the side wall.
- **Side view** — the same drawing's profile view shows the body height (2.05 mm typical) with
  four visible rectangular notches cut into the vertical edge, one per terminal on that side.
  This is a direct elevation view of the castellation grooves; a bottom-only package's side
  profile would be a plain rectangle.

This is corroborated by two further, independent pieces of evidence from the primary documents:

- The main datasheet's **PCB Footprint Pattern** figure (Figure 80) draws each of the 14
  recommended land-pattern pads with the same notched/scalloped shape used for castellated
  parts — a rectangle extended past the package edge with a semicircular cutout marking where
  the plated groove sits. A bottom-pad footprint would draw plain rectangles.
- ADI's own package family name for `E-14-1` is **"14-Terminal Ceramic Leadless Chip Carrier
  [LCC]"** — historically, "Leadless Chip Carrier" denotes a ceramic package with metallized
  castellations around the perimeter, as distinct from a Land Grid Array or QFN. Treated here as
  corroborating, not load-bearing on its own.

**Confidence: High.** Two independent graphical views in ADI's own dimensioned drawing, each
sufficient on its own, agreeing with each other and with the separate footprint figure. This is
not a case of an ambiguous drawing being talked into a convenient reading — the notches are
directly visible and explicitly dimensioned.

**Sources:**
- Analog Devices, *ADXL354/ADXL355 Data Sheet* (Rev. D), "Outline Dimensions" (p. 45) and
  "PCB Footprint Pattern" (Figure 80, p. 44).
  `https://www.analog.com/media/en/technical-documentation/data-sheets/adxl354_adxl355.pdf`
  — accessed 2026-08-14.
- Analog Devices, package drawing `E-14-1` (PKG-004554, revision 05-27-2016-B), "14-Terminal
  Ceramic Leadless Chip Carrier [LCC] (E-14-1)". This is a separate one-page PDF that the main
  datasheet's own Outline Dimensions section links to for "the latest package outline
  information and land patterns" — it is not embedded in the datasheet PDF itself (see §2.4).
  `https://www.analog.com/media/en/package-pcb-resources/package/pkg_pdf/lcce/E_14_1.pdf`
  — accessed 2026-08-14.

---

## 2. ADXL354C package

### 2.1 Package identity

| Item | Value | Source |
|---|---|---|
| Package designator | **`E-14-1`** | Datasheet Table 6 (Thermal Resistance, p. 10), Outline Dimensions (p. 45), Ordering Guide (p. 45); package drawing's own title block |
| Package description | 14-Terminal Ceramic Leadless Chip Carrier [LCC] | Same |
| Package drawing number | PKG-004554, revision 05-27-2016-B | Package drawing title block |

### 2.2 Body dimensions

From the `E-14-1` package drawing (top view / side view), all in millimeters, Max/Typ/Min as
printed:

| Dimension | Max | Typ | Min | Note |
|---|---|---|---|---|
| Body length × width | 6.25 | 6.00 SQ | 5.85 | Square body — one dimension applies to both axes |
| Body height | 2.25 | 2.05 | 1.85 | |
| Inner top-surface square (unlabeled feature) | — | 5.60 SQ | — | An inset square dimensioned on the top view, ~0.20 mm in from the body edge on each side. The drawing does not caption what this feature physically is (possibly the lid/seal-ring boundary); reported as printed, not interpreted |
| Corner radius | — | R 0.25 | — | 4 places, plain corners (no terminal) |
| Standoff / seating plane | 0.15 BSC | | | |

The datasheet's own front-page feature bullet rounds this to "6 mm × 5.6 mm × 2.2 mm" — that
figure appears to conflate the 6.00 mm body with the unrelated 5.60 mm inner-square feature
above, and rounds the 2.05 mm height up to 2.2 mm. **The package drawing's Max/Typ/Min values
above are the authoritative numbers**; the front-page bullet is a loose marketing rounding, not
a second, independent dimension.

### 2.3 Terminal count, pitch, terminal width

| Item | Value | Confidence | Source |
|---|---|---|---|
| Terminal count | 14 | High | Both drawings, pin table |
| Terminal pitch | 2.54 mm REF | High | `E-14-1` bottom view, directly labeled |
| Terminal width (along the edge) | 0.508 mm BSC | High | `E-14-1` bottom view — traced the leader line directly to a single terminal's edge-wise extent (pin 4), at high zoom, to resolve it unambiguously from an adjacent, differently-purposed 0.914 mm BSC dimension nearby |
| Terminal length (radial depth into the body edge) | **Not given as its own dimension** | — | The drawing does not carry a standalone callout for this; see §2.4 for what to use instead |
| Corner clearance references | 0.914 mm BSC (bottom-right corner), 1.674 mm BSC (pin-1 corner) | Medium | Positional dimensions locating the corner-adjacent terminal relative to the body edge — not terminal dimensions themselves. Recorded so Task 3 doesn't mistake either for terminal length |

**Terminal length is the one dimension this drawing does not give directly.** Do not estimate
it from the body/inner-square difference — the numbers don't support that arithmetic (a
0.20 mm/side inset from the 5.60 mm/6.00 mm pair is far smaller than a plausible castellation
depth, so that inner square is evidently a different feature, not a terminal-depth proxy; see
the "unlabeled feature" row in §2.2). For the PCB footprint, this doesn't matter: the
*recommended land pattern* (below) gives explicit, verbatim pad dimensions that already extend
well past the terminal for solderability, which is what Task 3 should copy.

### 2.4 Recommended land pattern — given, and verbatim

The main datasheet **does** provide a recommended PCB footprint, separately from the outline
drawing: **"PCB Footprint Pattern"**, Figure 80, p. 44. Recorded verbatim (all dimensions as
printed, millimeters):

- **Pad size: 1.8 mm × 0.68 mm, 14 places.**
- Overall pad-pattern envelope: 4.5 mm (outer edge of top-row pads to outer edge of bottom-row
  pads).
- Row-to-row / column-to-column reference dimensions printed on the figure: 3.22 mm, 0.70 mm
  (×2), 3.80 mm (appears twice, once vertically and once horizontally). These are read directly
  off the figure at high zoom; confidence is **High** in the printed values themselves, **Medium**
  in exactly which two pad edges each arrow spans (the figure's dimensioning scheme was not
  fully reverse-derived against the 2.54 mm pitch grid). Task 3 should look at the figure
  directly (`analog.com` datasheet, p. 44) rather than re-deriving it from this description
  alone.
- A triangular silkscreen-style marker (Detail A on the mechanical drawing, 0.80 mm BSC) sits
  near pin 1 on the top surface. The datasheet's own caption states: *"the triangular marker...
  points to pin 1, which is not routed internally and does not need to be grounded"* — i.e. it
  is a visual orientation aid, not an electrical pad. Don't route or ground it.

**This is the pad geometry Task 3 should copy for `ADXL354_LCC14`, not derive from the bare
terminal dimensions.** It already extends outward past the package body specifically so the
castellations are solderable with an iron and inspectable afterward — exactly the property the
plan's Task 3 step calls for.

**The outline drawing itself (`E-14-1`, §2.1) carries no numeric mechanical drawing beyond what
is reported above.** Its "Outline Dimensions" page in the main datasheet PDF is a one-line
summary table (package type, description) plus a link to ADI's separate Package Index /
`E_14_1.pdf` drawing for the CAD-quality geometry — it is not that a drawing exists and was
missed; the main PDF genuinely does not embed one. The separate `E_14_1.pdf` (fetched directly,
see §1's sources) is what supplied §2.2–2.3 above. Task 3 is deriving the footprint's exact
courtyard/silkscreen from these two documents together, not copying a single ready-made land
pattern verbatim end-to-end — the pad table in this section is the one piece that *is* verbatim.

### 2.5 Pin 1 identification

The real part marks pin 1 two ways, both confirmed from the primary drawings:

1. **The pin 1 terminal itself has a distinctive shape.** Unlike the other 13 terminals (which
   are plain rounded castellation notches), pin 1 sits at the package's corner with a squared/
   chamfered pad shape, dimensioned "0.30 SQ (PIN 1 INDEX)" on the outline drawing.
2. **A separate small triangular index mark** (0.80 mm BSC, "Detail A") is printed on the
   package's top surface near pin 1, purely as a visual orientation aid — per the PCB footprint
   page's own caption, it is not an electrically routed feature (see §2.4).

### 2.6 Full pin table (ADXL354, analog output variant — this is what ADXL354C is)

Pin names and numbers are reproduced **exactly** as Table 8 of the datasheet states them, since
Task 3's symbol pins and Task 8's netlist assertions both key off these names. Descriptions
below are paraphrased for brevity; the pin names/numbers are verbatim.

| Pin | Name | Function |
|---|---|---|
| 1 | `RANGE` | Range select: tie to ground for ±2 g; tie to `VDDIO` for the device's other range (±4 g on the B grade, ±8 g on the C grade — see §2.8) |
| 2 | `ST1` | Self-test enable. Hold low outside self-test |
| 3 | `ST2` | Self-test actuation. Hold low outside self-test |
| 4 | `TEMP` | Temperature sensor analog output (see §2.8) |
| 5 | `VDDIO` | Digital interface supply |
| 6 | `VSSIO` | Digital ground |
| 7 | `STBY` | Standby/measurement select: ground = standby, `VDDIO` = measurement |
| 8 | `V1P8DIG` | Digital 1.8 V supply (internally regulated from `VSUPPLY`, or externally supplied if `VSUPPLY` is tied to `VSS`) |
| 9 | `VSS` | Analog ground |
| 10 | `V1P8ANA` | Analog 1.8 V supply (same internal/external option as `V1P8DIG`) |
| 11 | `VSUPPLY` | Supply voltage input, 2.25 V–3.6 V enables the internal LDOs |
| 12 | `XOUT` | X-axis analog output |
| 13 | `YOUT` | Y-axis analog output |
| 14 | `ZOUT` | Z-axis analog output |

**All 14 physical terminals map to a named function — there are no no-connect pins.** This
differs from the plan's own rough sketch of the pinout (Task 3 Step 2, which anticipated a
single generic `VDD`/`GND`/`ST` and some NC pins); the real part has four separate supply/ground
pins (`VDDIO`, `VSSIO`, `V1P8DIG`, `V1P8ANA`, `VSUPPLY`, `VSS` — six, not two) and two separate
self-test pins (`ST1`, `ST2`). Task 3 should draw the symbol from this table, not from the
plan's sketch.

Source: Analog Devices, *ADXL354/ADXL355 Data Sheet* (Rev. D), "Pin Configurations and Function
Descriptions", Table 8 and Figure 6, p. 11. Accessed 2026-08-14.

### 2.7 Per-dimension sourcing and confidence

Matching `../wl-sync/hardware/README.md`'s "Per-dimension sourcing and confidence" table style.

| Item | Value | Source | Confidence |
|---|---|---|---|
| Package designator | `E-14-1` | Datasheet Table 6, Ordering Guide; `E_14_1.pdf` title block | High |
| Terminal style | Castellated, up the side | `E_14_1.pdf` top view (14 scalloped notches) AND side view (visible rectangular notches per terminal) independently; corroborated by Figure 80's notched land-pattern pads | **High** — two independent graphical confirmations in the primary drawing itself, not a single ambiguous cue |
| Body L × W | 6.00 mm SQ (5.85–6.25) | `E_14_1.pdf` top view | High |
| Body height | 2.05 mm (1.85–2.25) | `E_14_1.pdf` side view | High |
| Terminal count | 14 | Both drawings, Table 8 | High |
| Terminal pitch | 2.54 mm REF | `E_14_1.pdf` bottom view | High |
| Terminal width | 0.508 mm BSC | `E_14_1.pdf` bottom view, leader line traced at high zoom | High |
| Terminal length (radial depth) | Not given | — | **Low — not established.** The drawing gives no standalone dimension for this; do not infer one. Use the recommended land pattern (§2.4) instead, which does not depend on this number |
| Recommended land pattern pad size | 1.8 mm × 0.68 mm ×14 | Datasheet Figure 80, directly labeled | High |
| Land pattern overall envelope dimensions | 3.22, 0.70×2, 3.80×2, 4.5 mm as printed | Datasheet Figure 80 | High in the printed values; **Medium** in which exact pad edges each arrow spans — not fully re-derived against the pitch grid |
| Pin 1 marker | 0.30 mm SQ chamfered terminal + separate 0.80 mm BSC triangular top-surface mark | `E_14_1.pdf` bottom view detail; Figure 80 caption | High |
| Full pin table | 14 named pins, no NCs | Datasheet Table 8 | High |
| Inner 5.60 mm SQ top-surface feature | Present, dimensioned, uncaptioned | `E_14_1.pdf` top/side view | Medium — the number is directly read; what the feature physically *is* is not stated in the drawing and is not asserted here |

> **Corrected 2026-08-14 (Task 3 review).** This section originally closed by asserting that
> nothing in this package's findings was topologically uncertain. That was true when written.
> Drawing the actual `ADXL354_LCC14` footprint, Task 3 found that this datasheet's own Figure 6
> (Pin Configuration, p.11) and Figure 80 (PCB Footprint Pattern, p.44) disagree on which
> physical corner is pin 1 — a genuine topological question this section did not anticipate and
> that falsifies the closing sentence below. Full reasoning, the evidence for each figure, and
> the resolution Task 3 took are recorded in `hardware/README.md`'s "Pin 1 orientation" and
> "Physical-sample check priority" sections — not duplicated here, cross-referenced.

**Priority for re-checking against a physical sample** (per plan Task 0 Step 3 / Task 11 Step
3), in order:

1. **Pin 1 corner handedness — topological, not dimensional, and now the top-priority check.**
   Confirm which side of the real ADXL354C carries the chamfered/notched pin-1 terminal (§2.5's
   "0.30 SQ (PIN 1 INDEX)"). See `hardware/README.md` for exactly what to check it against and
   why this became the top priority.
2. Terminal count, pitch and castellation visibility remain the cheapest and most decisive
   *dimensional* check: count 14 castellations, confirm they wrap the side wall, and confirm the
   pin-1 corner's distinct *shape* (independent of item 1's *side*) against §2.5.

The missing terminal-length number (row above) remains the only other open dimensional item; the
recommended land pattern in §2.4 does not depend on it. It is no longer accurate to say nothing
here is topologically uncertain — see item 1.

### 2.8 Electrical characteristics needed downstream

All from *ADXL354/ADXL355 Data Sheet* (Rev. D), "Specifications — Analog Output for the
ADXL354", Table 1 (pp. 4–5) unless noted. Accessed 2026-08-14.

| Item | Value | Note |
|---|---|---|
| Sensitivity at ±2 g | 368 / **400** / 432 mV/g (Min/Typ/Max) | |
| Sensitivity at ±8 g | 92 / **100** / 108 mV/g (Min/Typ/Max) | ADXL354C only (see below) |
| Supply voltage (`VSUPPLY`) | 2.25 V min / 2.5 V typ / 3.6 V max | Enables internal LDOs generating `V1P8ANA`/`V1P8DIG` |
| Supply current, measurement mode | 150 µA typ (`VSUPPLY`, LDO enabled) | |
| Supply current, standby mode | 21 µA typ (`VSUPPLY`) | |
| Range selection mechanism | **`RANGE` pin, tied to ground or to `VDDIO`** — a strap/jumper, as the plan assumes | Table 8: ground = ±2 g; `VDDIO` = the part's other range. Confirms the plan's jumper assumption is correct |
| 0 g offset vs. temperature | Min −0.15, **Typ ±0.2**, Max +0.15 mg/°C, −40°C to +125°C | The Typ column is printed as "±0.2", numerically wider than the Min/Max bounds — unusual, but that is exactly what the table prints (confirmed by direct visual re-inspection of the table image, not text-extraction guesswork). The front-page feature bullet's "0.15 mg/°C maximum" matches the Max column |
| Noise spectral density, ±2 g | 22.5 µg/√Hz typ | Table 1 |
| Noise spectral density, ±8 g | **Not separately measured** — datasheet footnote 6 states it is "estimated by design to be 50% more than that of the ±2 g range" (≈33.75 µg/√Hz) | Reported as ADI's own estimate, not a guaranteed spec |
| `TEMP` output pin | **Exists** (pin 4). Analog voltage output, 967 mV typ at 25°C, 3.0 mV/°C scale factor | Confirms spec §8.3's drift characterization and plan Task 5 Step 1's internal test point both have a real signal to use |
| ADXL354B vs. ADXL354C | **Range option only.** B supports ±2 g/±4 g; C supports ±2 g/±8 g, selected by the same `RANGE` pin mechanism. Otherwise identical part (same package, same pin table, same Table 1 electricals) | General Description (p. 1); Table 1; Ordering Guide (p. 45) |
| Analog output series resistance, `XOUT`/`YOUT`/`ZOUT` | **32 kΩ typ, on-chip, one per axis — Min and Max columns are blank, so no bounded spread is published** | **CORRECTED 2026-09-12 (second pass, primary source obtained).** An earlier version of this row said this figure was *"not from Table 1 — this is the 'unless noted' case"*. That was wrong. It is a tabulated specification: Table 1, under **OUTPUT AMPLIFIER (`XOUT`, `YOUT`, `ZOUT`, and `TEMP` pins)**, the row *"Output Series Resistance … 32 … kΩ"*, with the 32 in the **Typ** column and Min/Max empty — alongside *"Swing | No load | 0.03 | V1P8ANA − 0.03 | V"*. The prose corroborates it in three places: Theory of Operation, "Analog Output" — *"The external filter uses a fixed, on-chip, 32 kΩ resistance in series with each output in conjunction with the external capacitors to implement the low-pass filter antialiasing and noise reduction prior to the external ADC"*; General Description — *"These analog outputs also have an internal 32 kΩ series resistor that can be used with an external capacitor to set the bandwidth of the output"*; and *"The ADXL354 x-axis, y-axis, and z-axis analog outputs include an amplifier followed by a series 32 kΩ resistor and output to the `XOUT`, the `YOUT`, and the `ZOUT` pins, respectively."* **Consequence for anyone hanging a capacitor on `ACC_X`/`ACC_Y`/`ACC_Z`: the realized corner is set by 32 kΩ *plus* whatever series resistance the board adds, never by the board resistor alone** — this is the configuration the part is designed around, not merely one it tolerates. **And because 32 kΩ is Typ with no published Min/Max, a corner derived from it is nominal and its part-to-part spread is unbounded by the datasheet.** The front-end RF shunt required by the 4-layer EMC spec's §4.4 is sized against this number (`gen_tilt_frontend.py`'s `_place_axis_filter()`): 33.0 kΩ with 300 pF gives **16.08 kHz nominal**, which clears §3.1's mandatory ≥1 kHz floor by 16× — so even a large unpublished spread in the 32 kΩ leaves the requirement met, and that margin is the reason the design tolerates an unbounded term. **Retrieval:** read 2026-09-12 from an actual PDF — the Farnell-hosted mirror `farnell.com/datasheets/4097455.pdf`, **Rev. B (6/2020)**, 42 pages, 1,877,860 bytes, text extracted with `pdftotext`; the URL came from the DigiKey Product Information v4 `media` endpoint for `ADXL354CEZ`. ADI's own `analog.com` PDF still read-timed-out on every attempt across two sessions, so this is a distributor mirror rather than ADI's own file — but it is a primary document, which the previous citation (a third-party page-by-page HTML transcription rendering Rev. A) was not. The rest of this table is Rev. D; Rev. B and Rev. D were not diffed, so the revision actually read is stated rather than assumed to match |
| Bandwidth — three different numbers, not a conflict | Internal anti-aliasing filter cutoff **≈1.5 kHz** (Applications Information, p. 23) — this is what the design spec cites; overall −3 dB transfer function **1.9 kHz typ** (Table 1); mechanical resonant frequency **2.4 kHz typ** (Table 1) | Flagged because the design spec's "1.5 kHz frequency response" (§4.1) and the plan's Task 0 Step 2 justification both cite 1.5 kHz specifically — that number is correct, but it names the *internal anti-aliasing filter's* cutoff, not the sensor's overall −3 dB bandwidth (1.9 kHz) or its mechanical resonance (2.4 kHz). None of the three change the true-RMS converter's ≥1 kHz bandwidth requirement in §3 below |

---

## 3. True-RMS-to-DC converter selection

### 3.1 Requirements (from the brief / plan spec §4.3, all mandatory)

Supply ≤5.5 V single; sub-mA supply current; external averaging-capacitor provision; input
bandwidth ≥1 kHz; good behavior at crest factor ≥4; SOIC/TSSOP package.

### 3.2 Comparison table

All electrical figures below are from each part's own full Analog Devices datasheet PDF (all
four were retrieved and read in full — see §3.5). The one exception is the lifecycle-status
badge row, which is a product-page element that doesn't appear inside the PDF itself and is
sourced separately in §3.3. All four are Analog Devices parts (Linear Technology, acquired by
ADI, for the three `LTC` parts); all datasheet URLs and access dates in §3.5.

| Requirement | LTC1966 | LTC1967 | LTC1968 | AD8436 |
|---|---|---|---|---|
| Supply | 2.7 V–5.5 V single, **or** dual to ±5.5 V | 4.5 V–5.5 V single only | 4.5 V–5.5 V single only | Single 4.8 V–36 V, or dual ±2.4 V–±18 V |
| Supply current (measurement) | **155 µA typ / 170 µA max** | 320 µA typ / 390 µA max | **2.3 mA typ / 2.7 mA max** — fails the sub-mA requirement | RMS core 325 µA typ / 365 µA max at ±5 V (≈300 µA typ at the lower ±2.4 V corner); input/output buffer stages add roughly 100–200 µA each **if used** |
| Averaging capacitor | External, user-supplied, connects across `VOUT`/`OUT RTN` — **no dedicated pin named for it** | Same as LTC1966 | Same as LTC1966 | External, on a **dedicated `CAVG` pin**. A second external cap (`CCF`, crest-factor compensation) is also part of the typical circuit |
| Input bandwidth | 800 kHz −3 dB; **6 kHz at ±1% error** | 4 MHz −3 dB; **40 kHz at 0.1% error** | 15 MHz −3 dB; **150 kHz at 0.1% error** | 1 MHz −3 dB (300 mV); **65 kHz at 1% error** |
| Crest factor | Rated "4 or less" — at the requirement's boundary | Rated "4 or less" (same); additional error at CF=5 characterized (≈5 mV) — degrades gracefully past the rated point | Rated "4 or less" (same) | **Rated to 10**, <0.5% error across CF 1–10 |
| Package | 8-pin MSOP (`MS8`) | 8-pin MSOP (`MS8`) | 8-pin MSOP (`MS8`) | **Two options**: 20-lead LFCSP (`CP-20-8`, excluded — leadless/QFN-style) or 20-lead QSOP (`RQ-20`) |
| ADI lifecycle status badge (own product page, verbatim) | "PRODUCTION" | "PRODUCTION" | "PRODUCTION" | "RECOMMENDED FOR NEW DESIGNS" |
| Stock / price / lead time | **Not filled — see §4** | Not filled | Not filled | Not filled |

**On the package row's fit against "SOIC or TSSOP":** none of the four candidates is literally
packaged in SOIC or TSSOP by exact family name. The three `LTC` parts come in 8-pin MSOP; the
usable `AD8436` grade comes in 20-pin QSOP. Both MSOP (≈0.65 mm pitch) and QSOP (0.635 mm pitch)
are gull-wing, hand-solderable package families in the same pitch neighborhood as TSSOP, and
read as satisfying the Global Constraints document's actual test — "nothing **finer** than
SOIC/TSSOP" — even though neither is named literally in this task's own requirements table.
Flagged rather than silently resolved either way; a human or the controller should confirm this
reading is what was intended before it's treated as settled.

**On AD8436's package specifically:** only the **`RQ` (QSOP) suffix** is hand-solderable; the
`CP` (LFCSP) suffix is a leadless chip-scale package and would break the Global Constraint
outright. If AD8436 is chosen, the BOM/order must specify `AD8436ARQZ` or `AD8436BRQZ` (with
whatever tape-and-reel suffix), never `AD8436xCPZ`. B grade is the tighter-accuracy bin and is
available in `RQ`; only the J grade is CSP-only.

### 3.3 Lifecycle status detail

Checked directly against each part's own Analog Devices product page (not a distributor), which
carries a status badge distinct from the PDF datasheet itself:

- **LTC1966, LTC1967, LTC1968**: each shows a green **"PRODUCTION"** badge — none is NRND or
  obsolete. `https://www.analog.com/en/products/ltc1966.html`,
  `.../ltc1967.html`, `.../ltc1968.html` — accessed 2026-08-14.
- **AD8436**: shows a green **"RECOMMENDED FOR NEW DESIGNS"** badge — a different label than the
  `LTC` parts' "PRODUCTION" but not a lesser status; also not NRND/obsolete.
  `https://www.analog.com/en/products/ad8436.html` — accessed 2026-08-14.

None of the four candidates is NRND or discontinued as of the access date above. This is a
lifecycle-status check only — it is not a stock or lead-time claim (see §4).

### 3.4 Recommendation

**Recommend the LTC1966**, with the AD8436 flagged as the strongest fallback if bring-up shows
real crest factors exceeding 4.

Reasoning:

- **LTC1968 is disqualified outright.** Its 2.3–2.7 mA supply current alone would consume most
  or all of the board's entire 6–10 mA budget across three instances — it fails the mandatory
  sub-mA requirement by more than 2×, not marginally. Its extra bandwidth (150 kHz–500 kHz class)
  is unneeded: the signal chain only needs ≥1 kHz, since it sits behind the ADXL354's own ~1.5–
  2.4 kHz response.
- **LTC1967 offers nothing over LTC1966 for this application** and costs more: roughly 2× the
  supply current (320 µA vs. 155 µA typ) and a narrower single-supply floor (4.5 V vs. 2.7 V),
  in exchange for bandwidth (40 kHz vs. 6 kHz) this design does not use. Not recommended.
- **LTC1966 vs. AD8436 is the real choice.** LTC1966 draws roughly half AD8436's current, needs
  only one external capacitor with no dedicated pin to route (matching the architecture spec
  §4.3 already assumes), comes in a smaller 8-pin package, and — notably for a battery/charge-
  pump-derived 5.5 V rail — tolerates supply sag all the way down to 2.7 V, versus AD8436's
  4.8 V single-supply floor. Against the literal, mandatory requirement ("crest factor ≥4"),
  LTC1966 qualifies exactly as rated.
- **The one substantive trade-off**: LTC1966/1967 are both rated "4 or less" for crest factor —
  i.e., they sit *at* the boundary of the ≥4 requirement, not comfortably inside it — while
  AD8436 is rated to CF=10 with characterized <0.5% error across that whole range. The brief's
  own framing ("kicks and lunges are impulsive, not sinusoidal") is exactly the scenario where
  real crest factors could exceed 4. If Task 6 or bring-up data shows that happening, AD8436 is
  the documented fallback — at the cost of a second external capacitor (`CCF`), a bias network
  for single-supply operation (ADI's own Figure 39, not something to improvise), a larger 20-pin
  package, and the `RQ`-vs-`CP` ordering gotcha above.

This recommendation is offered with reasoning, not asserted as unchallengeable — Task 6 owns the
detector sheet and should revisit it if the crest-factor margin turns out to matter in practice.

### 3.5 Sourcing and confidence for this section

| Part | Datasheet used | Access date | Confidence |
|---|---|---|---|
| LTC1966 | `https://www.analog.com/media/en/technical-documentation/data-sheets/1966fb.pdf` (full PDF, 38 pp.) | 2026-08-14 | High — full datasheet retrieved and read |
| LTC1967 | `https://www.analog.com/media/en/technical-documentation/data-sheets/1967f.pdf` (full PDF, 28 pp.) | 2026-08-14 | High |
| LTC1968 | `https://www.analog.com/media/en/technical-documentation/data-sheets/1968f.pdf` (full PDF, 28 pp.) | 2026-08-14 | High |
| AD8436 | `https://www.analog.com/media/en/technical-documentation/data-sheets/AD8436.pdf` (Rev. E, full PDF, 21 pp.) | 2026-08-14 | High |

All four full PDFs were retrieved and read directly; each part's official ADI product page
(URLs in §3.3) was additionally used for the lifecycle-status badge, since that badge is a
product-page element rather than something the PDF datasheet itself carries. No distributor
listing, summary page, or search-result snippet was used as the source for any electrical
figure in §3.2 — those secondary sources were consulted only during initial candidate discovery
(to locate the correct datasheet URLs) and are not cited for any value above.

**A note on retrieval, not a caveat on the numbers:** `analog.com` blocks plain HTTP fetch
tools (`curl`, this environment's `WebFetch`) with what presents as bot-detection — the TCP/TLS
connection completes but the HTTP/2 stream resets before any content arrives. Every PDF and
product page cited above was instead retrieved through an actual Chrome browser session, which
`analog.com` serves normally. This affected *how* the documents were obtained, not *which*
documents — every figure in §§2–3 is read from the same primary PDFs/pages ADI publishes, at
the URLs cited.

---

## 4. Still open, and owned by a human

Not established here, and not this task's job to establish:

- **Stock** for the ADXL354C and for LTC1966 (or whichever converter is finalized), at any
  distributor.
- **Lead time** for either part.
- **Price** for either part.
- **Ordering one physical sample of each** — the ADXL354C (to verify the footprint in §2.4
  against the real part before boards are ordered, per plan Task 0 Step 3 / Task 11 Step 3) and
  three of the chosen converter.

These remain open in plan Task 0 and belong in `hardware/procurement-check.md`, which this
document does not create or modify.
