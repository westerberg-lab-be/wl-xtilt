# wl-xtilt hardware

KiCad sources and generators for the wl-xtilt board: a battery-powered, chair-mounted box that
measures total motion energy and emits it as one analog voltage on a BNC.

Full design rationale — the signal chain, the combiner mathematics, the power and isolation
scheme, and the calibration procedure — lives in
[`docs/superpowers/specs/2026-08-13-wl-shook-design.md`](../docs/superpowers/specs/2026-08-13-wl-shook-design.md).
The implementation plan (task breakdown, net naming convention, file layout) is at
[`docs/superpowers/plans/2026-08-13-wl-shook.md`](../docs/superpowers/plans/2026-08-13-wl-shook.md).
This document states electrical facts and tooling instructions only, and links to the spec
rather than restating its reasoning.

## Layout

> **Everything below exists now.** Parts of this section were written during Task 3 and speak of
> files that did not exist then: the four sheet generators, `gen_tilt_pcb.py`, the board and `fab/`
> have all been finished since. For the current commands see
> [`docs/development.md`](../docs/development.md).

- **`hardware/gen/`** — Python generators emitting `.kicad_sch`/`.kicad_pcb` files. Holds the
  vendored framework (`kicad_sch.py`, `kicad_pcb.py`) plus, as of Task 3, `gen_wl_xtilt_lib.py`
  (the `ADXL354` symbol), `gen_wl_xtilt_footprints.py` (the `ADXL354_LCC14` footprint) and
  `gen_tilt.py` (the root sheet). Each child sheet's own generator (`gen_tilt_<sheet>.py` —
  see the plan) belongs to that sheet's own task (4-7) and doesn't exist yet, nor does
  `gen_tilt_pcb.py` (a later layout task).
- **`hardware/lib/`** — this project's own symbols and footprints for parts KiCad doesn't ship:
  `wl-xtilt.kicad_sym` (one symbol, `ADXL354`) and `wl-xtilt.pretty/` (one footprint,
  `ADXL354_LCC14`), both created by Task 3 — see "Custom symbol and footprint" below for the
  sourcing/derivation record.
- **`hardware/tilt/`** — the KiCad project. Holds `sym-lib-table`, `fp-lib-table`,
  `tilt.kicad_pro` and `tilt.kicad_sch` (Task 3's root sheet: four hierarchical sheet symbols
  — `power`, `frontend`, `detector`, `indicators` — each referencing a `sheets/<name>.kicad_sch`
  child that doesn't exist yet). `sheets/*.kicad_sch` (Tasks 4-7), `tilt.kicad_pcb` and `fab/`
  (later layout tasks) don't exist yet. *(As of Task 3. All of them exist now: `fab/` since fab-prep
  Task 6, 2026-12-07; see "Fab" below.)*

As of Task 3, `hardware/tilt/tilt.kicad_sch` is a real, ERC-clean schematic, but it places no
components — it's purely the four-sheet hierarchy every later hardware task hangs its own
circuit off of.

## Toolchain

- **KiCad 10.0.5 or later.** `kicad-cli version` prints the installed version.
- **`kicad-cli` on `PATH`.** On macOS this is a symlink to
  `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`.
- **`hardware/sym-lib-table`** — a project-scoped symbol library table registering the stock
  KiCad libraries this design draws parts from: `Device`, `Amplifier_Operational`, `Connector`,
  `Connector_Generic`, `Sensor_Motion`, `Diode`, `Switch`, `Regulator_Linear`, `power`. Extend
  it, don't replace it, if a later sheet needs a stock library not yet listed.
- **`hardware/tilt/sym-lib-table`** — the same nine libraries, plus a `wl-xtilt` entry (`uri`
  relative to `${KIPRJMOD}`, pointing back up to `hardware/lib/wl-xtilt.kicad_sym`) for this
  project's own custom symbols, drawn by Task 3.
- **`hardware/tilt/fp-lib-table`** — the footprint-side equivalent: `Resistor_SMD`,
  `Capacitor_SMD`, `Diode_SMD`, `Package_SO` (SOIC/TSSOP, the finest pitch the BOM allows),
  `Package_TO_SOT_SMD` (regulators and the precision reference), `Connector_Coaxial` (the BNC
  output), `Connector_USB` (the USB-C charge port, removed with NP-F power on 2026-12-06 — no
  footprint on the board uses it now), plus a `wl-xtilt` entry for this project's
  own footprints (the ADXL354C's castellated LCC, at minimum). Extend it the same way, as later
  sheets place parts in package families not yet listed here.
- **`hardware/lib/wl-xtilt.kicad_sym`** and **`hardware/lib/wl-xtilt.pretty/`** — this project's
  own symbols and footprints for parts KiCad doesn't ship. Task 3 created both, starting from
  nothing rather than a stub: one symbol (`ADXL354`, 14 pins) and one footprint
  (`ADXL354_LCC14`, 14 castellated-LCC land-pattern pads) — see "Custom symbol and footprint"
  below.
- **`hardware/gen/kicad_sch.py`** and **`kicad_pcb.py`** — a reusable Python framework for
  generating KiCad files programmatically, vendored from `wl-sync` (see "Gotchas" below).
  `kicad_sch.py` exposes `Sch` and `extract_symbol()`: pull a symbol's definition out of a stock
  KiCad library, place instances on a grid, and attach a global label at each pin's connection
  point so connectivity is by label name rather than wire geometry. `kicad_pcb.py` exposes
  `Board` and `extract_footprint()`, the same idea applied to layout: pull a footprint out of a
  stock `.pretty` library, place instances at floorplan coordinates, and assign each pad's net
  from an exported netlist. Neither file has a `__main__` entry point — they are a library later
  generators import, not something that emits a file on its own. Every later schematic-capture
  and layout task imports one or both directly rather than re-deriving the technique.

## Custom symbol and footprint: ADXL354 / ADXL354_LCC14

One symbol (`ADXL354`, `hardware/gen/gen_wl_xtilt_lib.py`) and one footprint
(`ADXL354_LCC14`, `hardware/gen/gen_wl_xtilt_footprints.py`), both in `hardware/lib/wl-xtilt.*`.
**`hardware/part-selection.md` §2 is the authoritative source for every ADXL354 body/pin
dimension** — package identity, body size, terminal count/pitch/width, the full 14-pin name
table, and Figure 80's raw pad size/envelope numbers — and is not duplicated here. This section
records only what part-selection.md doesn't already cover: the land-pattern geometry Task 3
derived from those raw numbers, and a pin-orientation discrepancy found while doing so.

### Land pattern derivation (new — not in part-selection.md)

part-selection.md §2.4 gives Figure 80's numbers verbatim (pad size 1.8×0.68mm; envelope/gap
dimensions 3.22mm, 0.70mm ×2, 3.80mm ×2, 4.5mm) but explicitly defers the exact pad layout to
Task 3: *"Task 3 should look at the figure directly... rather than re-deriving it from this
description alone."* Task 3 did that — viewed Figure 80 (PCB Footprint Pattern, p.44) and
Figure 6 (Pin Configuration, p.11) directly from the datasheet PDF via a real browser session
(`analog.com` blocks plain HTTP fetch tools the same way part-selection.md's own retrieval note
describes; the PDF was fetched from inside an actual Chrome tab instead, matching how
part-selection.md itself was sourced) — and derived the full 14-pad layout from there: **3 pads
each on the top/bottom edges, 4 pads each on the left/right edges**, matching Figure 6's own
by-side pin count exactly (RANGE/ST1/ST2/TEMP on one 4-pin side, VDDIO/VSSIO/STBY on one 3-pin
side, V1P8DIG/VSS/V1P8ANA/VSUPPLY on the other 4-pin side, XOUT/YOUT/ZOUT on the other 3-pin
side).

| Value | Formula | Result | Cross-check |
|---|---|---|---|
| `SUBPITCH` — adjacent same-side pad pitch | (3.22mm row envelope − 0.68mm pad width) / 2 | 1.27mm exactly | 3×1.27+0.68 = 4.49mm, rounds to the datasheet's printed 4.5mm column envelope |
| `INNER` — pad inner-edge distance from package centre | 3.80mm inner-gap ÷ 2 | 1.90mm | — |
| `CENTER_OFF` — pad-centre distance from centre, along its radial axis | `INNER` + 1.8mm/2 | 2.80mm | — |
| Outward extension past the 6.00mm body edge | (`INNER`+1.8mm) − 3.00mm body half-width | 0.70mm | **Matches Figure 80's own separate 0.70mm dimension exactly** |

**Confidence: High.** Three independent numbers printed on the same figure (3.22mm, 4.5mm,
0.70mm) are all reproduced exactly, or to the datasheet's own 1-decimal rounding, by one
consistent `SUBPITCH`/`INNER` pair — that's what makes this a derivation rather than a fit to
one number with the others left unchecked. Full working (with pixel/figure cross-references) is
in `gen_wl_xtilt_footprints.py`'s own module docstring; `PIN_POSITIONS` in that file is the
resulting pin-number-to-physical-position table, checked by that generator's own `self_check()`
against every placed pad's parsed position before the file is written.

### Pin 1 orientation: RESOLVED 2026-08-15 — Figure 6 is correct, no mirror required

**Status: closed.** This footprint's handedness is confirmed against ADI's own published
artifacts and is now asserted on every regeneration and in the test suite. Design review row 11
is clearable on this evidence. What follows is the record; nothing here is outstanding.

#### The disagreement

Figure 6 ("ADXL354 Pin Configuration") marks pin 1 (`RANGE`) at the corner adjacent to the 4-pin
**left** side, confirmed two independent ways within that one figure: a standard pin-1 index
dot printed next to the "RANGE 1" label, and the full 14-pin numbering sequence tracing one
continuous counterclockwise loop starting there. Figure 80 ("PCB Footprint Pattern")'s own small
triangular "Detail A" pin-1 marker instead sits in the quadrant nearest the package's **top-right**
corner — the opposite (4-pin right) side.

Because the 4/3/4/3 land pattern is symmetric under `x`-negation, a wrong answer here is a
**topology error that no check in this repository could see**: `self_check()` compares the
footprint only against its own `PIN_POSITIONS`, and neither `kicad-cli sch erc` nor `pcb drc`
ever compares a footprint against a datasheet. A mirrored board is internally consistent — every
terminal simply lands on the wrong pad, and it is found once, on an assembled board.

#### How it was settled

Not by weighing which figure looked more authoritative, and **not by buying a sample** — an
earlier revision of this document made a physical part the only thing that could clear it, which
put routing, fab and assembly behind a purchase order unnecessarily. A mainstream part from a
major manufacturer is exhaustively documented, and ADI publishes its own resolution of its own
ambiguity. Four artifacts, three agreeing with Figure 6:

| # | Artifact | What it says | Independent of |
|---|---|---|---|
| 1 | **EVAL-ADXL354Z**, ADI drawing `301-735` Rev.2 (2015-09-21) — `301-735.ipc`, the IPC-D-356A netlist inside ADI's published Gerber package | Pin 1 at the **top of the LEFT 4-pad column**, (−116.1, +75.0) mils from package centre; full table in `ADI_EVAL_PIN_XY_MILS` | — |
| 2 | **EVAL-ADXL355Z**, ADI drawing `301-736` Rev.2 — a **separate board design**, same E-14-1 package | Identical to (1) on all 14 pins, to the last digit | (1) |
| 3 | **Datasheet Figure 5** (Rev.A/Rev.0 numbering = "Figure 6" in the Rev.D copy this project originally read) | Labelled **"TOP VIEW (Not to Scale)" in the figure itself**; pin-1 index dot at the upper **left** | (1), (2) |
| 4 | **Figure 76** (Rev.A/0 = "Figure 80" in Rev.D), "PCB Footprint Pattern" | The lone dissenter — see below | — |

(1) and (2) are not drawings anyone has to interpret. They are machine-readable pad coordinates
exported from ADI's own Allegro board database — ADI laying out ADI's part in copper.

#### Why Figure 80 disagrees — the mechanism, not just the verdict

Figure 80's pin-1 triangle was **copied from the package outline drawing (Figure 77 Rev.A /
Figure 79 Rev.D), where that same 0.30 mm SQ "PIN 1 INDEX" triangle is drawn on the BOTTOM
VIEW** — and a bottom view is mirrored by construction. Pasting it into a top-view land pattern
without mirroring it back is what produced the contradiction.

This vindicates the hypothesis the previous revision of this section raised and could not then
confirm: *"the ordinary top-view-vs-bottom-view mirroring convention common to leadless-package
datasheets could equally explain the disagreement."* That was right. It was also right that
Figure 80's notched corner-lead glyph is a generic drafting artifact — Figure 6 draws the same
glyph at pin 11, nowhere near pin 1 — and that glyph is unrelated to the triangle.

**Figure 80's dimensions are unaffected and remain in force.** The error is one decorative
glyph, not the metrology: the pad size (1.8 × 0.68 mm), the 0.70 mm overhang past the body edge,
and the 3.22/3.80/4.5 mm envelopes this footprint is built from all still come from Figure 80,
and (1) independently confirms its 1.27 mm pitch exactly.

#### One genuine difference from ADI's eval boards, deliberately not adopted

ADI's own eval boards use a **2.235 mm** pad where Figure 80 specifies **1.8 mm** (pad centres at
±2.949 mm rather than our ±2.800 mm; inner edge 1.831 mm vs our 1.900 mm). Both are legitimate
land patterns for the same package — ADI's is simply more generous, giving more outboard fillet
room. This footprint keeps Figure 80's published 1.8 mm because that is the vendor's *specified* land
pattern. Recorded because it is a real option if hand-soldering the castellations at bring-up
proves fiddly — but **it is not free here, and the margin is zero**: `PAD_LONG` feeds
`_OUTER = INNER + PAD_LONG` and hence the courtyard, so 1.8 → 2.235 mm grows U5's courtyard
half-extent 4.20 → 4.635 mm, 0.435 mm on every side. Measured on the committed board, U5's
courtyard is **already exactly tangent to H1's (0.000 mm gap)** — H1 is the mounting bolt
deliberately placed directly under the sensor (`test_a_bolt_lands_directly_under_the_accelerometer`),
so they touch by design. Growing the pads would turn that tangency into a 0.435 mm courtyard
**overlap** and a DRC violation. The next-nearest neighbours, C15 and C16, sit 2.800 mm clear and
would absorb it comfortably. (**Those two designators are the BOARD's** — every measurement in this
paragraph is read off `tilt.kicad_pcb`, which Phase 2 deliberately did not regenerate. Phase 2's
thirteen new components shifted the schematic's own `C` counter, so schematic `C15`/`C16` are
different parts; see `docs/CHECKPOINT.md`'s Phase 3 entry criteria. The clearance figure is correct
as stated and is **not** renumbered here, because renumbering it would make it disagree with the
file it was measured from.) So this change is possible but not a one-constant edit: it requires
moving H1 or accepting a courtyard waiver at the one place the mechanical design is least willing
to move, and it must be re-run through `kicad-cli pcb drc` and `tests/test_enclosure.py`.

#### It is now enforced, not just documented

`check_against_adi_eval_boards()` in `gen_wl_xtilt_footprints.py` asserts `PIN_POSITIONS` against
(1)'s coordinates on every regeneration, and `tests/test_footprint.py` asserts it in the suite
with five committed negative controls — including the full mirror and the specific *wrong*
partial mirror described below. Before this, nothing in the project could have caught either.

**If this ever needs redoing**, a genuine left-right mirror means **negating `x` on all 14
`PIN_POSITIONS` entries** — `"col"` pins (1–4, 8–11) *and* `"row"` pins (5–7, 12–14) alike.
Flipping only the `"col"` entries is wrong: `"col"`/`"row"` is a pad-*orientation* tag (which
axis a pad's long side lies along, purely for sizing its `(w, h)`) and has nothing to do with
which pins move under a mirror. A `"col"`-only flip leaves the six `"row"` pads where they were
and breaks physical adjacency between consecutive pin numbers at all four corners — every real
corner transition is 1.7725 mm, but that flip opens 4→5 (and 7→8, 11→12, 14→1) out to
4.1672 mm, which is not a valid layout for any perimeter-numbered LCC. `test_footprint.py`
carries that exact mistake as a committed negative control.

### Physical-sample check priority (part-selection.md §2.7)

With pin 1 closed above, the physical-sample list reverts to part-selection.md §2.7's own
original content — terminal count, pitch, and castellation visibility, all dimensional
confirmations rather than topological risks, and none of them blocking layout or fab.

## Gotchas found the hard way

### Regenerating the root sheet silently orphans every child sheet (found 2026-08-15)

**`gen_tilt.py` mints a fresh UUID for `tilt.kicad_sch` on every run**, and each child sheet
embeds that UUID in the `(path "/<root-uuid>/<sheet-uuid>" ...)` of every symbol instance it
places. So running `gen_tilt.py` on its own invalidates the instance data in all four
children at once — and the children are not regenerated by it.

**What that looks like when it happens: nothing.** `kicad-cli sch erc` reported 0 violations,
`sch export netlist` exported all 129 components with correct references, `gen_tilt_pcb.py`
placed all 133 footprints, and every test passed — with two of the four sheets pointing at a
root UUID that no longer existed. It was found only by reading a `git diff` and asking why
`power.kicad_sch` had changed when only comments in its generator had.

**So: regenerate all four child sheets whenever the root is regenerated**, in the plan's own
order (power → frontend → detector → indicators), then re-export the netlist:

```bash
python3 hardware/gen/gen_tilt.py            # root -- NEW uuid every run
for s in power frontend detector indicators; do python3 hardware/gen/gen_tilt_$s.py; done
kicad-cli sch export netlist --format kicadsexpr \
  -o hardware/tilt/tilt.net hardware/tilt/tilt.kicad_sch
```

Verified safe: doing this produces a netlist whose `reference → value` map and whose every
`reference/pad → net` mapping are **identical** to before, so the ref-seeding between sibling
sheets is stable and nothing is renumbered. Only UUIDs move.

Regenerating a *child* alone is fine — it reads the current root UUID.

### The rest

These cost real debugging time to find (here, or in `wl-sync`, where a fix is one `cd` away from
mattering here too). Recorded so later tasks don't rediscover them.

- **The vendored generators are copied, not imported, and that's a deliberate trade — it costs
  drift.** `wl-sync`'s generators (`hardware/gen/kicad_sch.py`, `kicad_pcb.py`) live under its
  own `hardware/gen/`, not inside its installable `wl_sync` package, so there is nothing to
  depend on without restructuring that repo. Vendored from `wl-sync @ 5d9c16a` instead (header
  comment at the top of both files, above the module docstring) — copying is the cheaper trade,
  but it means a fix made in one copy does not reach the other on its own. The mitigation is
  recording the source commit and diffing on purpose:
  ```bash
  diff hardware/gen/kicad_sch.py ../wl-sync/hardware/gen/kicad_sch.py
  diff hardware/gen/kicad_pcb.py ../wl-sync/hardware/gen/kicad_pcb.py
  ```
  A fix found in either copy belongs upstream in `wl-sync` first, back-ported here second — not
  the other way around, or the two copies diverge on which one is correct.
- **A project's `sym-lib-table` (and `fp-lib-table`) must sit next to its `.kicad_pro`, not just
  anywhere upstream.** KiCad does not search parent directories for either table. `wl-sync`
  confirmed this empirically (identical schematic, identical stock symbol, ERC clean one
  directory level and not the next — see its own README) after losing real time to it; applied
  here pre-emptively rather than rediscovered. `hardware/sym-lib-table` alone would satisfy a
  project whose `.kicad_pro` lived directly in `hardware/`, but `hardware/tilt/tilt.kicad_pro`
  (Task 3) needs its own copy in `hardware/tilt/` — hence `hardware/tilt/sym-lib-table` and
  `hardware/tilt/fp-lib-table` both exist already, ready for that file to land beside them,
  rather than being added after an ERC run comes back with every stock symbol unresolved.

## Electrical facts (output contract)

The settled interface every later hardware task designs to. Derivation, the combiner
mathematics, and the calibration procedure are in spec §3, §4 and §8 — not restated here.

| Property | Value |
|---|---|
| Connector | BNC, single-ended, shield is signal return |
| Full-scale output | 5.000 V |
| Resting output (pedestal) | 0.250 V |
| Full-scale acceleration `FS` | 1.0 g vector RMS default; 0.25 g by internal jumper |
| Averaging time constant | 187 ms typical (165-209 ms part-to-part); 47.6 ms / 1.02 s by internal solder-selectable bank. The bank positions are *named* 50 ms / 200 ms / 1 s -- see spec §3 |
| High-pass corner | 2 Hz, 2nd order, solder-selectable |
| Output bandwidth | ~10 Hz, 2-pole |
| Output impedance | 100 Ω series, protected |
| Polarity | Non-inverted |
| Grounding | Floating — battery only, no supply drawn from the rig |
| Swap marker (added 2026-12-06) | 0.125 V nominal (≈124 mV realized) ± 25 mV while no NP-F pack is seated and for ~2 s (1.5–3.0 s worst case) after one is — `docs/interface-note.md`; NP-F spec §6 |

## Regenerating

```bash
# Custom symbol, custom footprint, root sheet (in this order -- gen_tilt.py doesn't depend on
# the other two, but this is the order the plan's Task 3 brief specifies)
python3 hardware/gen/gen_wl_xtilt_lib.py
python3 hardware/gen/gen_wl_xtilt_footprints.py
python3 hardware/gen/gen_tilt.py

# Bring the generated schematic to the current file format, then check it
kicad-cli sch upgrade hardware/tilt/tilt.kicad_sch
kicad-cli sch erc --exit-code-violations -o hardware/tilt/erc.rpt hardware/tilt/tilt.kicad_sch
```

Each `gen_*.py` above is deterministic and idempotent (safe to re-run after any edit to the
generator itself). **The board is byte-reproducible end to end** — place, route, fill, fill
writes the same file every time — because `kicad_pcb.uid(key)` keys each board UUID on content;
pcbnew sorts by UUID on save, so random UUIDs used to reshuffle the file on every run. (The
schematic side still mints random UUIDs in `kicad_sch.uid()`; that was not changed.) The
schematic generators are NOT idempotent across a `kicad-cli sch upgrade` in between: upgrade
rewrites the file in place (bumping its version string, reformatting some whitespace, and
re-ordering sibling `(sheet ...)` blocks arbitrarily) — re-running `gen_tilt.py` after upgrading
overwrites that rewrite with fresh generator output again, which is fine, just not a no-op diff.

Each child sheet's own task (4-7) adds its own `gen_tilt_<sheet>.py` alongside these three, and
its own `sheets/<name>.kicad_sch` output; ERC treats a `(sheet ...)` referencing a not-yet-created
child file as empty (zero violations), so this sequence stays green as later tasks land one sheet
at a time. Once a board exists, the remaining standard `kicad-cli` invocations are:

```bash
# Design rules check
kicad-cli pcb drc --exit-code-violations -o hardware/tilt/drc.rpt hardware/tilt/tilt.kicad_pcb

# Fab outputs (fab-prep Tasks 6-7, 2026-12-07): NOT bare `kicad-cli pcb export gerbers/drill`.
# export_fab.py plots PCBWay's KiCad 9.0 settings from the lower-left place origin (the drill
# file too, so the holes line up), writes PCBWay's BOM and centroid from fab/parts-map.csv and
# the assembly drawing, fixes every write-time stamp, and never refills the zones. See
# hardware/tilt/fab/README.md for the quote form and the DFM table.
python3 hardware/gen/export_fab.py
# The 1:1 first-article print sheet (not a fab output; print at 100 %, measure 96 x 66 mm)
python3 hardware/gen/print_sheet.py

# Bill of materials -- NOT the bare `kicad-cli sch export bom -o ... schook.kicad_sch` form.
# Task 9 found two real defects in that naive command: (1) it emits no Tolerance column at
# all, even though every fixed resistor and film capacitor on this board carries a real,
# structured Tolerance property (see gen_tilt_*.py's own two_pin() helpers and the
# FILM_DIELECTRIC dicts) -- ordering from the naive BOM would silently accept 5% parts
# wherever 1%/5% is required; (2) the field name "Qty" is not a real kicad-cli field --
# only "QUANTITY" is -- so a BOM asking for "Qty" gets a silently EMPTY quantity column,
# not an error. Both are load-bearing; see hardware/tilt/design-review.md Sec.1 for the
# full explanation.
#
# UPDATED 2026-09-12 (final whole-branch review). The seven-field, --group-by Value form
# this block carried until now is ALSO defective, in the same species as the two above,
# and it survived here after being fixed everywhere else:
#   (3) --fields omitted Voltage and Dielectric, so re-running it dropped exactly the
#       ratings Phase 2 Tasks 2 and 4 exist to put on the BOM. C4/C5's 25V and the RFI
#       caps' C0G are not decoration: a 16V X5R at VDBL_RAW's ~8.4V bias is not a 47uF
#       reservoir, and an X7R in an RF corner-frequency network moves the corner.
#   (4) --group-by Value alone MERGES parts that share a Value string but not a
#       footprint -- a 1210 and an 0603 both marked "10uF" become one row with one
#       rating cell. --group-by Value,Footprint is what keeps them apart.
#   (5) DCR_max and I_rated_min never reached the BOM at all. Three Phase 2 parts are
#       chosen on a parameter that is NOT their headline value -- L2 and FB1 on DCR
#       (the +5V5 headroom budget and the published 100ohm output impedance), L1 on DC
#       current rating (its return winding carries the full ~500mA charge current).
#       [2026-12-06: NP-F power removed L1, L2 and the USB charge path; the columns stay
#       because FB1 (current rating, impedance) and FB2 (DCR) still use them.]
#       tests/test_bom.py asserts those properties exist on the SCHEMATIC; without these
#       two fields the artifact a purchaser actually reads carried no limit at all.
#   (6) NP-F power (2026-12-06) added parts chosen on parameters the eleven columns did not
#       carry: the holdover cells on DC ESR and leakage (the hold time and the OFF drain are
#       derived from them; their 2.7 V rating goes in Voltage), the entry TVS on standoff
#       and clamp voltage, the entry ferrite on its impedance floor. ESR_max, I_leak_max,
#       V_standoff, V_clamp_max and Z_min carry them; tests/test_bom.py reads them back out
#       of the CSV and compares them to hardware/gen/npf_budget.py.
#   (7) --group-by Value,Footprint merges parts that share both but not a part number. NP-F
#       power Task 6 gave the three LTC1966 averaging caps the WIMA MKS 2 2.2uF body the swap
#       marker's hold cap already used; grouped on Value,Footprint the four became one row
#       carrying the hold cap's MPN, 63V rating and both Dielectric notes -- a purchasing row
#       claiming a part number for three parts that have none. MPN joins the grouping key.
# The command below is the one that produced the committed tilt-bom.csv (sixteen columns).
# Re-run it after ANY schematic regeneration; do not reach for a shorter form.
kicad-cli sch export bom \
  --fields "Reference,Value,Tolerance,Voltage,Dielectric,DCR_max,I_rated_min,ESR_max,I_leak_max,V_standoff,V_clamp_max,Z_min,Footprint,MPN,Manufacturer,QUANTITY" \
  --labels "Reference,Value,Tolerance,Voltage,Dielectric,DCR_max,I_rated_min,ESR_max,I_leak_max,V_standoff,V_clamp_max,Z_min,Footprint,MPN,Manufacturer,Qty" \
  --group-by Value,Footprint,MPN \
  -o hardware/tilt/tilt-bom.csv hardware/tilt/tilt.kicad_sch
```

All of these are deterministic from the checked-in source files once they exist, and fab
outputs (`fab/`, the BOM CSV) are committed alongside them so a board can be re-ordered without
re-running layout. `hardware/.gitignore` excludes only KiCad's own transient files — backups,
lock files, the footprint-info cache — not fab outputs.

## Fab (fab-prep, 2026-12-07)

The board is ordered from **PCBWay alone** (owner, 2026-12-06: 5 boards, 1 assembled,
turnkey). Read in this order:

1. **`hardware/tilt/fab-look.md`**, the owner's one look before ordering: flagged parts, board
   items, silk audit, and Phase 3 Task 11's visual checks.
2. **`hardware/tilt/fab/README.md`**: the PCBWay quote form (filled-and-capped vias required;
   1 assembled of 5 to be confirmed; rails and fiducials to ask for), the files and how to
   regenerate them, the stack-up, the DFM table (each row the governing figure, its source and
   the board's figure), branding and assembly.
3. **`hardware/tilt/bring-up.md`**: the first unit, section by section from a current-limited
   supply.

`python3 hardware/gen/export_fab.py` regenerates `hardware/tilt/fab/` byte for byte, and
`tests/test_export_fab.py` fails if a committed file is stale. `python3 hardware/gen/dfm_check.py`
runs the DFM rules in `fab/fab-dfm.kicad_dru` (PCBWay Standard governing; where it is silent,
the stricter of JLCPCB and PCBWay Advanced) on a scratch copy of the board.

## Routing (Task 11 Step 4)

**The order matters** — each step's output is the next one's input, and skipping a fill makes
the DRC report meaningless rather than merely incomplete.

> **Do NOT run `kicad-cli pcb upgrade` between placement and routing.** The "Regenerating"
> section above and `gen_tilt_pcb.py`'s own prerequisite list both end with an upgrade, and
> both are right about a **placement-only** workflow. Concatenating them with this sequence is
> not, and it cost Phase 3 Task 9 a complete route. An upgrade (like a pcbnew re-save) deletes
> the board's numeric `(net <code> "<name>")` table — measured: 97 rows before, 0 after — and
> gives every footprint its own `(embedded_fonts no)` line. The router writes net references as
> *codes* and injects copper before that same marker, so on an upgraded board it would write
> invented codes and inject the copper **inside the first footprint**. Both are now asserted
> against (`assert_freshly_generated()` before the route; `inject_copper()`'s line-anchored,
> uniqueness-checked marker), so this fails loudly instead of producing a plausible wrong board
> — but the fix is to route the file `gen_tilt_pcb.py` writes. `fill_zones.py` brings the board
> to the current format afterwards anyway.

```bash
python3 hardware/gen/gen_tilt_pcb.py          # placement (wipes any existing copper)
python3 -u hardware/gen/tilt_router.py        # tracks, vias, the two AGND plane outlines
#            ^^ -u matters: without it Python buffers stdout when redirected to a log,
#               so the whole run shows nothing at all until it finishes

# fill both planes with KiCad's OWN filler -- note the interpreter
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
    hardware/gen/fill_zones.py

# NO STITCH PASS on the 4-layer board -- see below. The second fill still runs: it keeps the
# documented order, it is cheap, and a no-op fill proves the board is stable under one.
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
    hardware/gen/fill_zones.py

kicad-cli pcb drc --severity-all --format json -o /tmp/drc.json hardware/tilt/tilt.kicad_pcb
python3 -c "import sys; sys.path.insert(0,'hardware/gen'); \
  from pathlib import Path; import tilt_router as r; \
  print(r.write_routing_report(drc_json=Path('/tmp/drc.json')))"
```

Then the zero-violation check, both runs (fab-prep Task 3): `python3 hardware/gen/dfm_check.py`
runs the board's own DRC and the fab DFM check (`hardware/tilt/fab/fab-dfm.kicad_dru`, appended
on a scratch copy) and prints the counts; `tests/test_placement.py::
test_the_committed_board_passes_its_own_drc` and `::test_the_committed_board_passes_the_dfm_check`
assert both clean bar the `H1`/`U5` captive-bolt pair.

**Why there is no stitch pass any more, and what replaced believing it.** *(Retired 2026-12-06, fab-prep Task 1: `stitch_ground_islands.py` is deleted. Measured on the committed board with `zone_fill_summary()`: `In1.Cu` AGND 1 polygon, `In2.Cu` AGND 1 polygon, 5634.2 mm² each; 5629.3 since fab-prep Task 3 cut both planes back 0.4 mm from the four captive-bolt holes (`NPTH_PLANE_CLEARANCE`); **5612.3 mm² each, still 1 polygon per plane, on the committed board as read with pcbnew on 2026-12-07** (fab-prep Task 7), after the later fab-prep regenerations. What follows is history.)* On the two-layer board
a pour was not a plane — it was whatever copper survived between the bottom-layer tracks, and
those tracks cut it into eight pieces: one body of ~4656 mm² and seven fragments of 0.6–24.6 mm².
A ground via left on a 10 mm² island was an **open circuit on a ground pad** that every rendering
showed as connected, and `stitch_ground_islands.py` (since deleted) repaired it from the polygons KiCad *actually*
filled. *(Pointing the new `zone_fill_summary()` at the committed Phase 1 board reports **7**
polygons — one body of 4678.9 mm² and six fragments of 0.6–24.6 mm² — because that board is the
POST-stitch state. The eight-piece count above is what the pass was handed. Recorded because it
is also the proof that the new parser can see fragmentation at all: a "1 polygon per plane" result
below is a measurement, not a function that can only ever answer one.)*

Task 6 moved the planes to `In1.Cu`/`In2.Cu`, which the router never routes on (spec §5.1), so
nothing cuts them. Two things follow. First, the stitcher has nothing to repair. Second — and
this is why it is skipped rather than merely redundant — **it is layer-blind**: its
`filled_islands()` pools every `filled_polygon` from the first `(zone` to end-of-file and
discards the layer, so with two zones it calls the smaller *plane* a fragment of the larger one
and tries to stitch two layers that were never disconnected. The same applies to the router's own
`repair_pour_islands()`, now gated off behind `REPAIR_POUR_ISLANDS = False`.

**Neither was taken on trust.** `routing.md`'s *"Ground planes as filled"* table is generated on
every routing change by `zone_fill_summary()` — layer-aware, per zone — and states how many
polygons each plane filled as. One polygon per plane means continuous copper and nothing to
stitch; more than one would falsify the argument above and is a stop-and-investigate, not a
thing to run a layer-blind tool at. Read that table rather than this paragraph.

**Why the fills are not optional.** They are load-bearing for *connectivity*: `AGND` is a pour
net, not a tracked one. Each SMD ground pad gets only a short stub and a via down to the planes,
so **without a filled plane every SMD ground pad is open** — never plot gerbers from an unfilled
board. (This paragraph used to say the opposite — that every net including `AGND` was tracked and
the board was complete without the planes. It was never true of this router.) They are also
load-bearing for *verification*. `tilt_router.py` emits both zones as outlines with no fill
polygons on purpose — computing a fill is a polygon boolean against every pad, track and via on
the layer, and a hand-rolled version silently produces almost-right copper, the worst possible
outcome for a ground plane. KiCad ships `pcbnew` as an importable module, so `fill_zones.py`
runs the same filler the GUI's *Edit ▸ Fill All Zones* does.

`kicad-cli pcb drc` does **not** fill zones. Run it on an unfilled board and it reports every
ground via as dangling and every ground pad as unconnected — a report structurally incapable of
telling a good board from a bad one in the net that matters most.

**Design rules live in `tilt.kicad_pro`, not in the board.** A `(rules ...)` block inside the
`.kicad_pcb`'s `(setup)` makes KiCad refuse to load the file outright. And within the project
file, `board.design_settings.rules.min_clearance` is a *floor the checker enforces*, not the
clearance DRC applies between two nets — that comes from the **net class**. Setting only the
former leaves DRC silently checking its own 0.2 mm default. `write_design_rules()` sets both.

`hardware/tilt/routing.md` is generated from the finished board and a real DRC report, never
from the router's own tallies — the two can disagree, and did.

## BOM lock and pre-layout design review (Task 9)

`hardware/tilt/tilt-bom.csv` and `hardware/tilt/design-review.md` are the pre-layout gate —
**do not proceed to Task 10 (layout) without design-review.md's own Sign-off section
completed by a person**, per the plan. The review carries forward every still-open item from
Tasks 0a/3–8 that bears on ordering or layout (the MSOP-8-vs-"SOIC/TSSOP" reading, the
unverified switch throw-pairing — moot since NP-F power replaced the switch on 2026-12-06 — the
still-provisional gauge thresholds) rather than treating a
clean ERC/test run as the whole story — see that file directly rather than a summary here.
**ADXL354 pin-1 handedness was on that list and is now closed** (row 11, resolved 2026-08-15
against ADI's own eval-board design files; see "Pin 1 orientation" above) — it was the only
item on it that blocked layout outright.
