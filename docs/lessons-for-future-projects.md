# Lessons for future hardware projects

**Written 2026-08-15, from `wl-xtilt`** — a battery-powered 3-axis accelerometer box: analog
signal chain, no MCU, custom LCC footprint, 129 components, 96×66 mm two-layer board,
generated-from-Python KiCad sources, printed enclosure.

> **Amended 2026-09-12** after the Phase 2 EMC/shielding revision, which added §2a and took the
> board to 142 components. The 129 above is left as written — it was true of the board this
> document was learned from. Nothing else in the original text was rewritten.

Written for an agent starting a comparable job: design a custom device, take it from spec to
schematic to board. Every claim here was paid for. Where a lesson is specific to this board's
shape, that is marked — **the failure mode of a lessons document is over-generalising, so each
section says where it stops applying.**

---

## 0. The one habit, if you read nothing else

**A check that cannot fail is not a check, and they are the default rather than the exception.**

This project accumulated **nineteen** distinct instances of a check reporting success while
measuring nothing or measuring the wrong thing. Not sloppiness — every one looked correct, exited
zero, and was written by someone trying to be careful:

| what it looked like | what it was doing |
|---|---|
| a netlist regex, clean run | matching **0 nets** in a file containing 89 |
| a test suite, exit 0 | skipping every test |
| a BOM with a `Qty` column | `Qty` is not a real field name; every cell blank |
| a footprint with a reference | silkscreening `REF**` onto the board |
| eight tests passing | on stale data, from a memoised *failure* |
| an interference dimension | doing nothing in half the printed units |
| a CAD boolean | unable to see a zero-thickness gap |
| a placement collision check | comparing courtyards for a part whose courtyard is not its extent |
| a router reporting 78/82 nets routed | emitting **zero** segments |
| a clearance halo owned by one net | which its neighbour was free to route into |
| a DRC run | checking KiCad's defaults, not the rules in the report's own header |
| a via-clearance unit test | passing identically before and after the bug it claimed to catch |
| a board-edge margin | blocking cell centres, ignoring track half-width |
| a segment regex | reading 0 tracks from a fully routed board after another tool re-saved it |
| a router reporting **"0 of 82 unrouted"** | on a board with 54 missing connections |
| a smoke test that passed | testing `import` while the product runs as a script |
| a procurement audit reading "matches the footprint exactly" | true, and it never asked whether the footprint suited where the part was *placed* |
| a connection rule fixed once for "endpoints outside the pad" | still using the pad's **bounding box**, so every round pad kept the bug |
| a test asserting a shell's recess is open | probing 4.7 mm outside the solid, in open air |

**Three of those are the same bug** — a regex over a generated file, broken silently when another
tool rewrote the format. It recurred *after* being written up as a lesson, in the same session.

**Two of the newest are worse than a broken check, because they are correct.** The procurement
line really did verify the MPN against the footprint. The earlier connection fix really did solve
the case it was written for. Both read, to a later reader, as *"this area has been checked"* —
and neither says what it did not look at. **A correct check with a narrow scope is
indistinguishable from a broad one unless it states its boundary.** Write the boundary down.

Practices that actually caught things:

- **Break the check on purpose and watch it fail.** Nothing else establishes that it works. Two
  of the above were caught only this way. Commit the negative control if the logic is non-trivial.
- **Open the output and read it.** Never infer success from an exit code. The zero-segment router
  was caught by one number in a summary line.
- **When a parser finds nothing, that is a parser failure until proven otherwise.** Assert it:
  `assert out or "(segment" not in text`. "Zero results" and "no such thing in the file" are
  different answers and must not share a code path.
- **Test the invocation path you ship.** `import module` and `python module.py` execute
  differently. A twenty-minute run died on a `NameError` a passing smoke test could not see.

*Generalises completely.* Nothing here is about hardware.

---

## 1. Rank on the independent checker, never on the tool's own report

The most expensive single error in this project.

The router announced **"0 of 82 nets unrouted."** DRC found **54 missing connections**, 28 of them
ground. Cause: ground pads were connected by a separate code path whose failures were recorded in
a *different field* from the one the summary read. An entire category of failure was invisible to
the thing reporting success.

Worse: a benchmark had been built *specifically* because DRC is the arbiter, its table had both
columns side by side, and the wrong one was read anyway. Two conclusions reversed on correction.

**Rules:**

- Decide the arbiter **before** you have results, and write down why. Here: `kicad-cli pcb drc`.
- The tool's self-report is a *hypothesis*. The arbiter is the *measurement*.
- When they disagree, the disagreement is the finding — do not reconcile it away.
- Beware conclusions that reduce your own work. "This needs a human" is a conclusion that
  deserves the same scrutiny as any other, and got less.

*Generalises completely,* and hardest to follow when the self-report agrees with what you hoped.

---

## 2. Sourcing: go to the vendor's own fabrication output, not their drawings

The blocking question here was pin-1 handedness on a ceramic LCC: two figures in the *same*
datasheet disagreed about which corner is pin 1. Getting it wrong mirrors the footprint, every
terminal lands on the wrong pad, and **ERC, DRC and every test are structurally blind to it**
because the pad pattern is symmetric — the board is internally consistent either way.

An earlier plan gated this on buying a physical sample, which put routing, fab and assembly behind
a purchase order. That was wrong, and the correction is the transferable part:

**A mainstream part from a major manufacturer is exhaustively documented, and the vendor publishes
their own resolution of their own ambiguity.** Specifically:

1. **Evaluation-board design files.** Inside the Gerber package is usually an **IPC-D-356A
   netlist** — machine-readable *pin number → XY coordinate*, exported from the vendor's own CAD.
   No figure to interpret, no drawing convention to misread. It settled in minutes what two
   sessions of reasoning about figures had not.
2. **A second, independent board** using the same package (here, the sibling part's eval board)
   — identical to the last digit.
3. **The datasheet figure that states its own viewpoint** ("TOP VIEW (Not to Scale)").

The dissenting figure was then *explained* rather than outvoted: its pin-1 marker came from the
package outline's **bottom view**, pasted into a top-view land pattern without being mirrored.

**Takeaways:**

- **When a vendor publishes fab outputs, read the IPC netlist first.** It is the one artifact in a
  design-file set that states pin-to-coordinate mapping unambiguously and in text.
- **Top-view vs bottom-view is the classic package-drawing trap.** When two figures disagree about
  handedness, check the viewpoint before anything else.
- **Prefer explaining a contradiction to outvoting it.** "Three sources beat one" is weak;
  "here is the mechanism that produced the wrong one" is durable.
- **Do not gate design work on a purchase when the answer is published.** Reserve "verify against
  a physical sample" for dimensions genuinely unsourceable from any primary document.
- **Check quotations against the source.** Two strings attributed to a sibling project's spec did
  not occur in it. Both were fair paraphrases — set in quotation marks, which makes them
  fabricated citations.

*Generalises to any part from a vendor with an eval board.* For a small vendor, a house part, or a
part with no eval hardware, you are back to figures and a sample — and then the physical-sample
gate is correct rather than lazy.

---

### 2a. The symbol is not the part, and your own specs table is not the datasheet

**Added 2026-09-12, from the Phase 2 EMC revision.** Two defects, one shape. Both survived
review passes that were rigorous about the artifact they examined, because in each case the
load-bearing fact lived in a layer nobody was looking at.

**A generic symbol's artwork carries no claim about any real part.** A common-mode choke was
drawn with `Device:L_Coupled`, whose artwork pairs its windings `{1,2}` and `{3,4}`. The part
actually selected — Würth `744224`, WE-SL2 — pairs them **`{1,4}` and `{2,3}`**. Wired to the
symbol, the real part would have put `VBUS` and `AGND` on the *same physical winding*: a
near-short from raw USB 5 V to the board's own ground reference through tens of milliohms,
bypassing the charge-inhibit interlock entirely, while the downstream supply node was fed by
nothing at all. ERC was 0/0 throughout. The review that checked that wiring derived the dot
convention from mutual-inductance flux linkage and was *correct* — about the symbol.

The arbiter was free and already installed: **the footprint's own pad geometry.**
`L_CommonMode_Wuerth_WE-SL2.kicad_mod` puts pads 1 and 4 on one row and pads 2 and 3 on the
other, windings running straight across the body. Symbol and footprint disagreed, and only the
footprint describes a real object.

**A gap in your own specs table is invisible in exactly the way a wrong number is not.** A shunt
capacitor was sized against the 1.00 kΩ series resistor beside it on the schematic: stated
corner 15.92 kHz. The ADXL354 has a fixed on-chip **32 kΩ** in series with each analog output —
which its datasheet describes as the resistor you are *meant* to pair with an external capacitor
to set bandwidth. Realized corner: **482 Hz**. Below the sensor's own 1.5 kHz anti-alias cutoff,
and in breach of this project's own mandatory ">=1 kHz input bandwidth" requirement — the
requirement the true-RMS converter selection rested on. Fixed by re-sizing 10 nF to 300 pF.

Five task reviews verified that arithmetic as written. None could catch it, because
`part-selection.md`'s ADXL354 electricals table **had no output-impedance row** — the term was
never available to reason with. A missing row does not look like a missing row; it looks like a
complete table.

**Simulation does not close this gap.** Running SPICE afterwards reported the front-end filter at
530 kHz — the corner of the two discrete parts — reproducing the error's shape exactly. A
netlist-derived testbench validates the circuit *as drawn*, and an impedance inside a part is not
drawn. Had it been run before the datasheet was read, it would have agreed with the wrong number
and been taken as confirmation.

**What to do:**

1. **Before designing against a part's behaviour, put the internal term in your own specs table,
   with the datasheet passage quoted.** Adding the 32 kΩ row was the durable half of that fix; the
   capacitor value was the disposable half.
2. **The moment an MPN exists, check the symbol's pin assignment against the real footprint's pad
   geometry.** They are two independent descriptions and they can disagree.
3. **Watch the phase ordering.** This project sized filters and wired topology in one phase and
   selected parts in the next — which *guarantees* a window where a verified-looking circuit was
   verified against a generic stand-in. Either select the part first, or make "re-verify topology
   against the real part's pinout" an explicit gate on part selection.
4. **Guard the fix with a test that asserts the pin pairing**, not net membership. The test written
   here asserts winding `{1,4}` carries the line pair and `{2,3}` the return pair, and was proven
   to fail under the symbol's pairing before being accepted — §0's rule, applied to the thing §0
   exists for.

*Related to §0, and adding to its tally:* Phase 2 also produced four netlist tests that read a
stale exported netlist without forcing re-export. A reviewer demonstrated the failure rather than
argued it — with the choke wiring deliberately broken, the test guarding that exact short reported
`1 passed`. Four missing lines. §0's count of nineteen predates these; recount it if you want a
current number.

*Where this stops applying:* a two-terminal passive has no internal structure to hide and no pin
pairing to get wrong. This bites on multi-winding magnetics, on any part with a defined internal
impedance in the signal path (sensors with output resistors, references, some converter inputs),
and anywhere a generic symbol stands in for a family whose members differ.

---

## 3. Footprints: a courtyard is not an extent, and that assumption is load-bearing

**The single worst defect found.** The BNC's footprint has two pads, as expected. Pad 2 is a
**15.24 mm ring around a 9.65 mm drill** — the hole the connector body passes through — at
**(−12.7, 0)**, half an inch from the signal pin and **entirely outside its own courtyard**.

Placed at the sensible position, that hole landed on two quad op-amps: **seven pins inside the
drill**, 30 pads overlapping the ring. A fabricated board would have had a 9.65 mm hole where its
output stage should be.

Nothing caught it. The placement check compared *courtyards*, and this footprint's courtyard is
not its extent, so it compared the wrong rectangle and passed. ERC never reads placement. DRC had
never run because the board was unrouted. No test read pad geometry. The floorplan recorded the
part at its reference position, which was correct and looked fine — **the damage was 12.7 mm away,
in a region the floorplan attributes to other parts.**

It surfaced only because an autorouter could not connect **two adjacent pins on one package**.

**Assert these on every board, from the start:**

```python
def test_every_footprints_courtyard_encloses_its_own_pads(): ...   # the root cause
def test_no_two_components_have_overlapping_pads(): ...
def test_nothing_is_placed_inside_another_parts_hole(): ...
```

The first is the important one: it is the *precondition* every courtyard-based check silently
depends on. A stock footprint whose courtyard understates its extent is not necessarily wrong for
its own purposes — a bulkhead connector's body hole is arguably not "courtyard" — but it is wrong
as an **input to a courtyard-based check**, and that is what to assert.

**Related, found in the same family:** the BOM named `1N4148` and `1N5817` — **through-hole part
numbers** — on SOD-123 SMD footprints. Ordering the value strings verbatim delivers parts that do
not fit. The footprints were right, the netlist was right, and nothing compares a value string to
a package. Check the package implied by every part number against the footprint actually placed.

### 3a. The same mistake one level down: `size` is a bounding box, not copper

The courtyard lesson above is a special case of a wider one, and the wider one bit later in
exactly the same way.

A pad's `size` field is a **bounding box**. A circle fills **π/4 = 79%** of it; an oval less. The
router picked connection points from cells "inside the pad **rectangle**" — correct for the 330
rect and roundrect pads, wrong for all 49 round ones — so tracks terminated up to **0.4 mm outside
the copper** on 26 pads, every through-hole part on the board. 40 unconnected items and 30 dangling
tracks.

**What makes it worth its own entry is why it survived.** That code already carried a long comment
about fixing this exact failure once before — *"cells whose centre is just outside the pad …
accounted for most of 104 unconnected items"* — and that earlier fix had tested the **rectangle**.
Identical symptom, one shape-class too shallow. To anyone reading later, including the person who
wrote it, the area looked solved. It then survived a complete DRC-checked routing run and a
written routing report.

**Rules:**

- **A shape has at least three different extents — copper, courtyard, bounding box — and they are
  not interchangeable.** Name which one each check uses, in the check.
- **Conservative in one direction is not conservative in the other.** Stamping a round pad as its
  bounding box is *correct* for clearance (it over-reserves) and *wrong* for choosing a connection
  point (it over-permits). The fix kept the rectangle for the first and used the true shape for the
  second. Ask which way a simplification errs, per use.
- **When you fix a bug, ask whether the fix covers the whole class or just the instance you had.**
  A fix that names its scope ("rectangle") would have made the gap visible; one that reads as
  general ("inside the pad") hides it.

*Generalises to any geometry code, and to any correction written up so confidently that the next
reader stops looking.*

*Generalises to every PCB project.* Weight scales with how many footprints come from stock
libraries you did not draw — which is most of them, and stock libraries are exactly where this
kind of surprise lives.

---

## 4. Numbers: the generator is usually right and the documents are usually stale

Four numbers in this project were **correct inside the code that computed them and wrong in every
document facing outward** — and the top-level README named those documents authoritative for every
electrical fact.

| stated | actual | why it drifted |
|---|---|---|
| 4.663 V trim target | **4.670 V** | two nearly-equal quantities conflated; the code even stated the rule that they "are one derived pair" and then did not apply it to itself |
| ~85 kHz carrier | **80 kHz** | reconciled when the part was chosen, never propagated |
| 200 ms averaging | **187 ms** | the *name of a component position*, not what the parts realize |
| 0.1 µF bypass | **0.33 µF** across six caps, on two sheets | 70% belonged to a sheet written later, by a task with no way to know the constraint existed |

**Patterns worth carrying:**

- **Nominal labels are not realized values.** "The 200 ms position" realized 187 ms. Say both.
- **Check whether part-to-part spread dwarfs your correction.** The 200 ms → 187 ms fix is 13 ms;
  the component's own spec spread makes it **165–209 ms unit to unit**. Correcting the label
  while omitting the spread would have been the smaller truth. *Ask "what is the honest error
  bar" before "what is the exact value".*
- **Cross-sheet seams are where numbers rot.** The bypass total was a *seam*, not an oversight
  inside one sheet: no file outside the sheet that defined the constraint even mentioned it. When
  a constraint lives in one module and the things that violate it live in others, write the
  constraint where the violators are.
- **Assert absolute values in tests, not just topology.** Every netlist test here checked *which
  pin reaches which net* — genuinely the harder half, and it caught real defects. But you could
  edit any resistor, regenerate, and all tests still passed, on a project whose stated failure
  mode is wrong numbers. Assert the values, and **recompute derived quantities from them** so a
  pair cannot drift apart.

*Generalises to any project with generated artifacts and prose documentation* — which is any
project where the reasoning lives somewhere other than the code.

---

## 5. Routing: what was measured, and what it means elsewhere

Eight strategies, identical placement, one attempt each, scored by DRC. Full study in
[`routing-strategy-findings.md`](routing-strategy-findings.md).

| method | DRC unconnected | electrical | sec |
|---|---|---|---|
| **greedy + preferred directions + rip-up** | **38** | 0 | 43 |
| greedy + preferred directions | 39 | 0 | 52 |
| greedy + rip-up | 80 | 0 | 400 |
| greedy (baseline) | 83 | 0 | 85 |
| greedy + fanout | 96 | 0 | 77 |
| PathFinder (3 variants) | 108–111 | 262–635 | 651–1397 |

**Preferred layer directions dominates everything** — one layer horizontal, one vertical, as a
*cost* not a ban. 83 → 39 unconnected, ~10 lines, and it runs *faster* than the baseline because
the search stops thrashing through congested same-layer copper. Crossings become vias by
construction instead of collisions to negotiate.

**When this transfers:** any board where routing layers are shared between signals — most
two-layer boards, and four-layer boards with only two signal layers. **When it does not:** boards
with dedicated plane layers and abundant routing space, where congestion is not the binding
constraint; and any board where a specific net needs a deliberate non-Manhattan path.

**Rip-up and reroute: cheap after preferred directions, poor value before it** (400 s to go
83 → 80). Value scales with congestion — on a sparse board it will do nothing, on a dense one it
is the difference between finishing and not.

**Fanout, as implemented here, made the board worse** (83 → 96): the stubs laid escape copper the
later net route did not reliably join, manufacturing orphan copper. The technique is standard and
correct; the ten-line version was not. **It matters in proportion to how much fine-pitch you
have** — with BGA or 0.4 mm QFN it is essential, and on an all-0805 board it is pointless.

**Best-of-N net orderings: worthless.** Attempt 1 won every run. If reordering changes your
outcome, the outcome is a property of the permutation, not the board — that is a signal to change
the algorithm, not to run more permutations.

**PathFinder (negotiated congestion) could not be made to converge here**, and that is a statement
about the implementation, not the algorithm — it is what real routers use. One genuine bug was
found and fixed: on a 0.125 mm grid **no integer conflict radius can express a 0.35 mm spacing
rule** (one cell too loose, two cells 43% too strict), so it was hunting a solution its own
conflict test forbade. Re-gridding halved the conflicts and it still plateaued. The likely shape
of the rest: PathFinder wants a **resource** model — one cell = one routing slot — applied at a
*global* level, with detailed geometry routed inside the global assignment. Applying it directly
to a fine geometric grid with continuous clearance is a category error.

**If you are writing a router: do preferred directions first, then measure before adding anything
else.** The techniques that felt most sophisticated were the worst value.

### 5a. Every number in that table was measured over a geometry bug

Added after the fact, and it is the most important qualification in this document.

At the time of that study, the router chose connection points from a pad's **bounding box**
instead of its copper. `size` is a bounding box; a circle fills **π/4 = 79%** of it. On 44 circle
and 5 oval pads a track could terminate up to **0.4 mm outside the metal** — 26 pads stranded,
every through-hole part on the board, and 2445 grid cells accepted as valid connection points that
were not on copper at all.

**What that does to a benchmark.** The defect was a *constant* across all nine methods, so the
ranking survives — an additive offset does not reorder a list. Everything else about the table is
compromised:

- Every `unconnected` figure is inflated by ~26 pads' worth of items.
- **"38 is the best achievable" was never an algorithmic result.** After fixing the pad model the
  same configuration reached **0 unrouted nets**.
- "Best-of-N reordering is worthless" was measured where the failures reordering *cannot* fix
  dominated. With the geometry fixed, promotion took the remaining failures 3 → 1 → 0 in two extra
  passes. The conclusion inverted.

**The transferable rule: a benchmark inherits every bug present when it ran.** Conclusions drawn
from it are conditional on a model nobody re-validated. When you fix something upstream of a
measurement, the measurement is stale — re-run it, or mark it. Ranking usually survives a constant
offset; absolute values and any conclusion of the form *"X earns nothing"* usually do not.

**And this was the second time on this project that a bug was mistaken for an algorithmic
ceiling.** §6 records the first. The tell was identical both times — several different
configurations landing on suspiciously similar numbers — which is exactly what §6 already said to
watch for, written up, in this same document, before it happened again.

**A search that changes layer before its goal leaves a dangling tail; prune after routing.**
*(fab-prep Task 5b, 2026-12-07.)* `drop_to_pour()` searches from a ground pad to any cell on the
bottom layer with room for a via. But its search may change layer anywhere on the way. When it
did so early, the via went where the layer changed, and that via already reached the planes. The
path then kept walking on `B.Cu` to the "goal" and stopped there, on nothing. That left a
10-segment `AGND` tail, which DRC reported as `track_dangling`. Twenty earlier routes never
produced one; a 0.6 mm placement change did. The fix is `prune_pour_tails()`. It runs after
routing, so no search ever sees a different grid. It repeatedly removes pour-net track that has
an end on no via, no pad of its layer and no other same-layer segment. The general rule: when a
goal is "any cell of kind X", the path can satisfy the real requirement (here, a via) before it
reaches the goal. Either stop the path at the first point that meets the requirement, or remove
the remainder afterwards. Then assert that zero dangling-track violations remain, rather than
trusting the search's own idea of where it ended.

---

## 6. Diagnosis: separate "the geometry forbids this" from "my search lost"

Eight routing passes were spent tuning parameters against a constraint that had nothing to do with
routing. The diagnostic that finally broke it open takes seconds:

> **Can this pad reach open space on a completely empty board?**

It found **ten pads that could not escape at all** — every one an inner pin of the three
finest-pitch packages. No amount of rip-up could ever have helped, because nothing was in the way.
The cause was **half a grid cell of over-conservatism** in the clearance model, added earlier to
chase violations that turned out to have a different cause entirely. Real geometry left 0.200 mm
of clearance for those escapes; the model left 0.0125 mm, which any off-grid placement erases.

**Transferable shape:** when an optimiser plateaus, ask whether the objective is *achievable*
before improving the search. Run the problem with all soft constraints removed. If it still fails,
the constraint is structural and no search improvement will help.

**A plateau at a constant number is a signal, not a limit.** Three parameter variations landing on
*exactly* the same value meant the algorithm was the constraint. It was read as a property of the
board, and remaining work was handed to a human on that basis. It was not a property of the board.

**And beware conservatism you added for a reason you have since fixed.** The half-cell margin was
compensation for a bug that was later fixed properly elsewhere. It stayed, silently consuming the
margin the tightest part on the board needed. *When you fix a root cause, go back and remove the
mitigations you added for the symptom.*

*Generalises to any constrained-search problem.*

### 6a. "Is the placement wrong?" is answerable with numbers — answer it before redesigning

When one connection would not route, the natural question was whether the board needed
re-laying-out. It did not, and the evidence took minutes:

| | |
|---|---|
| pad copper | 8.2% of the board |
| top-layer track copper | 7.9% |
| bottom-layer track copper | 6.1% |
| nets routed | 82 of 82, zero electrical violations |

**A board at 8% utilisation does not have a placement problem.** The decisive test, though, was
sharper than a density figure: remove each of the eight nets fencing the blocked region, one at a
time, and re-run the search. **Five of the eight opened a route.** That converts "maybe the layout
is wrong" into "one track needs to move", in one script, with no judgement involved.

*Ask what would have to be true for the placement to be the cause, then measure that.* Utilisation
bounds it; a single-obstacle ablation identifies it.

---

## 7. The ground pour is not a plane — on two layers

> **Scope, added 2026-09-13 after this board moved to four layers.** Everything in this section is
> true *of a two-layer stackup*, and it is the reason two separate repair mechanisms were built.
> On four layers with poured inner planes the premise is void — nothing routed can cut a layer
> nothing routes on — and both mechanisms become dead weight, one of them actively harmful. The
> bound is at the end of the section. **The lesson is not "this was wrong"; it is "check which
> stackup your lesson was learned on before carrying it forward."** Neither repair mechanism
> announced that it had stopped being necessary; both went on firing, and one went on reporting
> failures that were not failures.

On a two-layer board the pour is **whatever copper survives between the bottom-layer tracks**.
Here they cut it into **eight pieces**: one body of 4656 mm² and seven fragments of 0.6–24.6 mm².

The mechanism is a direct consequence of §5's headline result. **Preferred layer directions makes
every bottom-layer track prefer vertical. Parallel vertical tracks slice the pour into vertical
stripes.** The single change that made the board routable is the same one that fragments its
ground plane. Both effects are real; neither is a reason to drop the technique; you must expect
the second when you adopt the first.

**Why it is dangerous rather than merely untidy.** Ground vias are dropped *before* the signals —
correctly, because a via needs its own spot on both layers, and dropping them last left five pads
with no path to the plane. But dropping first means dropping onto an **empty** bottom layer. The
signals routed afterwards slice the plane out from under vias that were perfectly placed when they
were placed. A ground pad left connected to a 10 mm² island is an **open circuit**, and a pour
hides it completely: the board looks connected in every rendering, and DRC reports it only as one
unconnected item among many.

**The pass that fixes it must read the fill, not predict it.** A grid approximation of "where
copper can go" is not the polygon set the tool actually filled; a predicted version missed two of
the real cases. The fill is the only authority on which copper is joined to which — so the
workflow becomes `route → fill → repair → fill → check`, with the second fill mandatory because
the repair adds copper.

**Ordering that fixes one problem often creates another.** Do not treat "before" and "after" as
alternatives to choose between: drop early to get the layer space, then verify afterwards that
what you aimed at still exists.

*Generalises to any two-layer or plane-starved board, and to any pipeline where an early stage
commits to a resource a later stage consumes.*

---

## 8. Editing a file another tool has rewritten

Three separate traps in one additive pass, all with the same shape: **code that was correct for a
file the pipeline generates is wrong for the same file after another tool re-saves it.**

- **Anchors multiply.** An insert anchored on `(embedded_fonts no)` was safe when the generator
  wrote exactly one. After the layout tool re-saved the board there were **134** — one inside
  every footprint — and the first match was inside a connector. The assert passed, the write
  succeeded, and the file was unloadable.
- **And the worse variant of the same bug: an anchor that is a SUBSTRING of a longer form.** The
  fix for the above still matched on text. A footprint's own indented `\t\t(embedded_fonts no)`
  *contains* the board-level `\t(embedded_fonts no)`, so the "safe" anchor matched inside the
  first footprint anyway — and 1402 segments, 450 vias and both ground planes were written one
  level deep inside it. **This time nothing was unloadable.** The board opened, both zone fills
  succeeded, DRC ran and reported no new class of error, and the guard written specifically to
  catch this passed, because it too was a substring test. It was found only by someone reading
  the file. The general form: **anchor on a parse, or at minimum on a line-anchored pattern —
  never on a bare `in` against text you did not write.** A containment test cannot distinguish a
  thing from a thing nested inside another thing, and indentation is exactly that difference.
- **Identifier tables vanish.** Copper is written as `(net 66)` by the generator and
  `(net "SUMV_AVG")` by the tool. A re-saved board has **zero** top-level net declarations — the
  numeric table is gone — so an appended bare code resolves to whatever that number now means.
  This silently split an unrelated net into two halves and produced two dangling vias.
- **Same-net is not the same as safe.** A new via placed onto an existing one is legal *copper*
  and an illegal *hole*. Clearance logic keyed on nets will not stop it, because a via of the same
  net is not foreign copper. **A drill is not a net.**

The second one is the instructive one, because of how it presented: the symptom was *"the change I
just made produced two new errors on a net I never touched"*, which invites the conclusion that the
change was wrong. It was not. **Verify the thing you just changed is innocent before redesigning
around it** — a five-line diff of segment counts per net cleared it (16 → 0 on the intended net,
nothing else altered) and pointed at the real cause.

*Generalises to any format written by two programs — anchors, identifier tables and uniqueness
assumptions are all things the other program is free to change.*

---

## 9. Tooling gotchas (KiCad-specific, but the shapes are general)

- **Design rules do not live in the board file.** A `(rules ...)` block inside `.kicad_pcb` makes
  KiCad refuse to load it. They live in the `.kicad_pro`. And there, `min_clearance` is a *floor
  the checker enforces*, **not** the clearance applied between nets — that comes from the **net
  class**. Setting only the former leaves DRC silently checking its own defaults while your report
  claims otherwise.
- **`kicad-cli pcb drc` does not fill zones.** On a board where a plane carries a net, an unfilled
  pour makes DRC report every connection to it as missing — a report structurally incapable of
  distinguishing a good board from a bad one in the net that matters most. `pcbnew` is importable;
  use its own `ZONE_FILLER` rather than hand-rolling a polygon boolean.
- **Regenerating a root schematic can orphan its children.** Root UUID changes; children embed it
  in every symbol instance path. ERC, netlist export, board generation and the whole test suite
  passed with two of four sheets pointing at a root that no longer existed. Regenerate all, or none.
- **Another tool re-saving your file changes its format.** `pcbnew` drops the numeric net table
  and refers to nets by name. Three separate parsers broke on this, each returning *zero* rather
  than raising.
- **The CLI cannot do everything the GUI can** (no Specctra DSN export, so no freerouting
  round-trip from a script). Check what the CLI actually offers before designing a pipeline around
  a step that only exists in the GUI.

*The specifics are KiCad's. The shapes — "config lives somewhere non-obvious", "the checker needs
a preparation step", "another tool rewrites your format", "the CLI is a subset" — are universal.*

---

## 10. Judgment

- **Do not sign the human's sign-off.** This project's design review says it is signed by a human
  rather than generated as already-passed. An agent ticking its own boxes destroys the instrument.
  Clear the rows, present the evidence, leave the signature blank, and say plainly when work
  proceeded past an unsigned gate.
- **Record process irregularities rather than smoothing them.** Placement ran before its own
  review gate was signed. That is in the review, stated, rather than quietly reordered.
- **Distinguish "flagged and reasoned" from "silently resolved".** Where a source was ambiguous,
  the durable move was writing down the ambiguity, the choice, and what would settle it.
- **An unproven idea does not stay in because it sounds right.** Fanout is textbook. The measured
  version made the board worse and was removed on the evidence, with the reasoning recorded so
  nobody re-adds it from first principles.
- **Say what you did not do.** The gauge thresholds here were left provisional because no citable
  discharge curve exists; guessing one would have been the mistake the project kept undoing.
  Delivering the *reason it cannot be closed*, plus the machinery to close it later, is worth more
  than a plausible number.

---

## 10a. Fab preparation: nine things paid for on this board (2026-12-07)

Added in fab-prep Task 7. Each was found the expensive way, or nearly was.

- **Tests that share a mistake all pass.** The enclosure was mirrored in Y relative to the board
  from enclosure Task 12 until 2026-12-06. KiCad's board frame is y-down; the generator mapped
  board y to +y, and the bolt pattern is not symmetric, so the printed bosses would have missed
  the board's holes and the sensor's pillar would have landed 30 mm from the sensor. **Every
  existing test passed, because each read the board through the same mirrored map**
  (`enclosure/README.md`, "The enclosure was mirrored in Y"). The fix that holds is a check
  with nothing of the repository's own parsing in it: export the board with `kicad-cli pcb
  export step` and require each boss to fall in a drilled hole *and its mirror image not to*.
  When two artifacts must agree, check one against the other's own tool, not against your
  reading of it.
- **Decide which published figure governs before you apply any.** PCBWay's capabilities page
  has a Standard table and an Advanced one (with a "normal process" column), and JLCPCB fills
  gaps in both. Task 3 first took "the stricter wins" row by row, and applied it to some
  Advanced rows and not others without saying why; applied everywhere, it would have reported
  every 0.15 mm clearance the router keeps (511 findings against Advanced's 0.152) and two stock
  through-hole rings. The ruling that settled it: **PCBWay's Standard table governs where it
  states a figure; where it is silent, the stricter of JLCPCB and PCBWay Advanced "normal"; one
  named exception** (the component-hole ring, held at JLCPCB's 0.20 and sent to PCBWay's
  engineering review). Write the precedence at the top of the rule file and list every row it
  was applied to (`hardware/tilt/fab/fab-dfm.kicad_dru`).
- **An earthed probe can hide a floating-ground fault.** A battery box whose only connection is a
  BNC behaves differently once a scope ground, a bench supply's negative or a debug probe on an
  earthed computer touches its ground: that ties it to earth, and a fault that only exists while
  the box floats disappears. Test floating first (battery only, the signal cable only, a
  battery-powered or differential scope if any), then earth the ground on purpose as a control
  and require every reading to be unchanged. **Credit: `wl-juicer`**, whose firmware README warns
  that a probe on an earthed computer means "the floating-box rows of parent spec §12 are never
  run with the probe attached", and whose design spec's floating-box row runs on the battery
  alone and then earths `GND` as its control (local branch `wl-juicer-build`, read 2026-12-07).
  `hardware/tilt/bring-up.md` step 11 is this board's version.
- **Count every input on a shared node, from the netlist.** The swap cue's worst case
  (`npf_budget.gauge1_cue_min_v()`) counted one LM339 input's bias current flowing out of
  `VBAT_SENSE`. The netlist has three comparator inputs on that node, so the worst-case cue
  was 5.963 V, not 6.516 V, and the end-of-life holdover 2.7 s, not 11.4 s. It was found only
  when fab-prep Task 9 re-ran the benches with the makers' models. The fix took two parts: a
  10× stiffer divider (owner's decision), and the budget now takes the input count from the
  netlist, so a fourth input cannot be missed the same way. Any budget that sums currents into
  a node should read the node's loads from the netlist, not from the designer's memory of them.
- **Hidden silk references need an assembly drawing, and a test that can see one missing.**
  Twelve assembled parts' references had no clear place on the silk and are hidden. PCBWay
  asks that the centroid's designators "match the designators in silkscreen layer or assembly
  drawing file". So `export_fab.py` writes `tilt-assembly-top.pdf` from Edge.Cuts and F.Fab,
  every assembled part's reference on it. The test reads the drawing's text back, and its
  control plots the same board *without* F.Fab and must miss exactly the twelve hidden
  references. That control is what proves the test can fail.
- **A router worth knowing about, not adopted.** KiCadRoutingTools (MIT, v0.24.5, checked out at
  `~/GitHub/KiCadRoutingTools`) is a Rust-accelerated A* autorouter for KiCad 9 and 10, as a
  plugin and a command line, with plane and verification tools. This board's own router closed,
  so nothing here was changed; for a respin with a new placement, compare it against
  `tilt_router.py` on the same placement before choosing either.

Three more, paid for in Task 7's review (fix round 1, 2026-12-07):

- **Measure clearances to the line, not to its bounding box, and say which copper.** The quote
  notes first said the board's copper sat 0.83 mm from the edge and its courtyards 0.53 mm.
  Both came from the `Edge.Cuts` outline's bounding box, which includes the 0.15 mm line
  width; taken to the line itself the pads are at 0.755 mm and the courtyards at 0.455 mm.
  And the nearest copper was neither: it is the inner `AGND` planes, at 0.5005 mm. The same
  slip, the other way, put the least plated-hole-to-copper at 0.6435 mm, from tracks and vias
  only; the inner planes bring it to 0.3755 mm. A fab's "copper" includes every copper
  layer. Where KiCad's DRC can report the figure (a scratch copy with the rule tightened past
  the board until it reports), take it from DRC, which sees zones on inner layers.
- **Never pair figures from different temperature spans.** A holdover was quoted as 7.69 s by
  pairing the swap cue's 0–70 °C worst case with the LDO dropout's 25 °C bound. Consistent at
  25 °C it is 8.73 s; over 0–70 °C the data sheet tabulates only the −40 to 125 °C bound, so
  the honest figure is ≥ 5.33 s. Every worst case is quoted at one span, named.
- **A bench procedure must match the circuit the supply sits behind.** "Lower the supply until
  …" does nothing to a rail behind an ideal diode and a 0.25 F bank: the diode blocks, and the
  rail falls only as the load drains the bank (about 40 mV/s at 10 mA). The bring-up steps
  were rewritten as drains with a stop condition. Also: shunts and a connector's mating half
  are on no generated BOM; the bring-up page that assumes them must say where they come from.

Two more, paid for before the PCBWay order (2026-12-08, an independent pre-order review;
owner-approved value change, `hardware/tilt/design-review.md` row 27). Both are derived, not
measured, and both cost a value change at the last moment rather than a respin:

- **Centre a trim on what the chain actually delivers, and test that it can reach every part.**
  The gain trim was centred on the sensor's nominal 400 mV/g reaching the RMS stage with an ideal
  chain gain. It does not: the ADXL354's on-chip 32 kΩ output resistance divides against the
  169 kΩ high-pass, so 0.8366 of it arrives — and the repository's own noise run had already
  printed that as "passband gain 334.6 mV/g". Nobody connected the two, because the SPICE benches
  fixed the trim pot at one nominal setting, and a bench at one setting can only show that the
  circuit works *at that setting*, never that the setting is reachable. With 100 k the pot could
  not reach a 368 mV/g part, and even a nominal one sat 2 % from its end with the new 2.00 M
  R_sum; with the 200 k R_sum loading as built, a nominal part needed G' 13.75 against a
  maximum of 13.41 and was out of reach too (derived). For any trim: compute the
  required setting across the parts' full published spread (sensitivity min/typ/max, source
  impedances included), from the netlist, and assert it lies inside the pot's travel with margin
  (`tests/test_netlist.py::test_gain_trim_reaches_the_spin_target_across_the_sensor_sensitivity_spread`).
  And when a simulation prints a figure that differs from the design's assumption, chase it.
- **"It cancels" is true of one node; check every node that has a reader.** Three LTC1966
  outputs (Z_OUT 85 kΩ typ) feed a Millman average through equal resistors, and the average is
  exact whatever the resistor — so the 200 k branches were judged harmless. But the same RMS
  nodes are also read directly by the max selector, and each is pulled toward the three-axis
  mean by Z_OUT/(Z_OUT + R): 30 % at 200 k, a −20 % MAX term for single-axis motion. 2.00 M makes
  it 4 %. When a source impedance is argued away at one node, list every other consumer of the
  same net and check it there too
  (`::test_rms_nodes_are_not_pulled_toward_the_mean_by_the_sum_branches`).

Two more, paid for at the reroute before the PCBWay order (2026-12-08; found by an independent
layout review; owner-approved; `hardware/tilt/design-review.md` row 28). Figures derived from
the routed boards, not measured:

- **A router that minimises total length does not minimise a bypass loop.** This board's
  router joins each net's pads nearest-first and taps whatever copper the net already has.
  That is right for total length and wrong for a decoupling capacitor: U8's VDD bypass, 2.3 mm
  from its pin, was reached by 12.6 mm of track and two layer changes, because by the time the
  pin was joined the capacitor already hung off the trunk from another side; and the three
  averaging capacitors ended up 18.6, 21.1 and 58.1 mm of track from their converters. Every
  placement test passed, because they measured pad-to-pad *distance*, and nothing measured
  the *routed* loop. The fix is in the router, not by hand: each IC supply pin and its
  nearest capacitor to ground are laid first, on one layer, with no via
  (`tilt_router.bypass_pairs()`, `Router.route_pairs()`), and the rest of the net joins
  that pair as a unit; `tests/test_routing.py::test_each_ltc1966_vdd_bypass_is_routed_short_and_without_a_via`
  measures the copper path. For any board: test decoupling on the routed copper (track
  length between the two pads, vias counted), not on placement.
- **A mounting hole bonded to a chassis needs a copper keep-out on every face metal can
  touch.** The four captive-bolt holes' bushings are bolted to the primate chair; the router
  kept only its ordinary clearance from the hole, and signals ran 1.40 mm from two hole
  centres with only solder mask between them and chair potential. DRC was clean, because no
  rule said otherwise. The keep-out radius comes from the enclosure, face by face (here the
  2.5 mm of a DIN 125 M2 washer on the top face, the bushing inside it on the bottom), and it
  is enforced twice: as an obstacle in the router's grid, and as a KiCad rule area on the
  board, so DRC fails if anything is laid there by hand later. A part placed over a hole on
  purpose (the sensor over its bolt) is the named exception, argued from what metal can reach
  it (`tilt_router.hole_keepouts()`).

Also from the reroute, smaller: **a floor held by routing order is not held.** The 1.0 mm
floor between `PACK_SENSE` and the high-pass nodes was measured on the finished copper and
had passed only because the nets happened to route in that order; the reroute's first
closing route put `PACK_SENSE` 0.61 mm from `FA_Y`. The search now keeps the distance itself,
both ways round (`Router._keep_away()`). And: **a value and a dielectric are the requirement,
a case size is not.** No 22 nF C0G 0603 was found at DigiKey (the largest C0G 0603 found was
18 nF), so the part is an 0805; checking that the suggested part exists, before placing for
it, cost one placement iteration.

From round 2 of the same review (each op-amp's bypass beside its pin), two more. **A local
placement change can open a net on the far side of the board, and the fix can be just as far
away.** Moving the `+3V0REF` quad's own capacitor left `GAUGE1_REF`, on the Experimenter face,
unrouted on every one of about fifteen placements tried near the quad; turning the gauge
ladder's three top resistors 180 deg in place closed it. When routing is chaotic in placement,
look at the net that fails, not only at the parts that moved. **A placement test that ignores
rotation passes until something is turned.** The region test compared each part's unrotated
courtyard with its region; the first part placed at 90 deg near a region edge failed it for the
wrong reason. Turn the courtyard by the part's rotation before testing it. And: a length
is not reproducible unless its method travels with it. The round-1 bypass lengths were first
written down as "32.7-71.6 mm", with no method named, and could not be re-derived; the shortest
copper path reads 18.8-56.6 mm, so the documents now give that figure and name the method.

One more, from the week of the order (2026-12-12; owner-approved; `hardware/tilt/design-review.md`
row 29). **Check a supply rail against the operating maximum of every part on it, at the rail's
high end, when the rail is chosen.** `+5V5` was set from the headroom it had to give; its maximum
was then compared with each part that raised the question (the reference, the op-amps), never with
all of them, and the three RMS converters stop at 5.5 V while a nominal board ran at 5.533 V. One
resistor fixed it, but the value is boxed in from below by a comparator trip derived from the old
rail. And a window that names only the reference's spread is not a worst case: the two 1 %
feedback resistors add about 1.5 % more. Say what a tolerance window leaves out.

And from the enclosure's fit check the same day. **Check the board going in, and check under
it.** Thirty-four enclosure tests passed on a base the board could not drop into (the cavity was
the board's exact size) and could not sit flat in (leads of two parts stood over bosses). Every
test looked at the lid, or at features drawn from the board's own coordinates. Sweep the
oversize board from the opening to its seat, and every through-hole pad's lead down from the
board, against the produced solid (`tests/test_enclosure.py`).

---

## 11. Suggested order of operations for a new board

Ordered so the expensive-to-reverse checks come before the work that depends on them.

1. **Spec and decisions register first**, with rationale per decision. Half the later arguments
   are already settled there.
2. **Part selection with primary sources.** For anything custom-footprinted, resolve pin-1 and
   package handedness *now*, from vendor fab outputs. It is invisible to every downstream check.
3. **Footprint sanity before placement.** Courtyard-encloses-pads, package-implied-by-part-number
   matches footprint. Cheap, and both classes of failure survive to fabrication.
4. **Schematic, ERC, netlist contract tests** — topology *and* absolute values.
5. **Placement, then geometry tests**: pad overlap, holes, courtyards. **Do not wait for routing
   to find placement errors** — that is how a 9.65 mm hole through two op-amps survived to a
   routing attempt.
6. **Routing: preferred layer directions from the first attempt.** Measure against DRC. Add
   nothing else until you have measured.
7. **Fill the planes, check each plane filled as ONE region, fill again, then DRC.** On two
   layers a pour is not a plane — bottom-layer tracks cut it into islands, and a ground via on an
   island is an open circuit the pour hides, so a repair pass belongs between the fills. On four
   layers with poured, never-routed inner planes no *track* can cut them, so on this board it did
   not happen — but it is not impossible: anti-pads around a dense via field can merge into a
   slot that splits a plane. The repair pass should still be *removed* rather than left running
   (see §7's scope note), because the per-plane polygon count below is the real guard. Either way the **check** is the step that
   matters and it is cheap: count the filled polygons per zone, layer-aware, and make it an
   assertion. Generate the report *from the board*, never from the router's tallies.
8. **Procurement check with real part numbers** — it will find BOM defects nothing else can, such
   as through-hole part numbers on SMD footprints, or a jumper with no shunt on the BOM.
9. **Bring-up checks that name what has never been measured**, and be explicit that analysis is
   not measurement.
10. **Tests that regenerate a shared file must swap it in whole.** Under `pytest -n 4` each worker
    exported `tilt.net` in place, and one read another's half-written copy: a rare failure that
    looked like a board fault (reproduced: 2,802 of 26,929 reads were partial). Write to a file of
    your own, then `os.replace`. And never pipe a test run into `tail` without `pipefail`: the run
    that failed reported exit code 0.

11. **A clamp on a flexible lid tilts as it presses.** A printed pillar was sized through four review
    rounds with the lid taken as rigid. The lid bends, so the pillar's tip swung toward the sensor by
    as much as the whole clearance, and stiffening the lid did not help. Model the part that carries
    the clamp, let screws only pull (prying more than doubled their load), and prefer a bought spring
    with travel to a printed interference: it takes up the errors a stiff clamp turns into force.
    And ask what holds **every** corner: only one of the four was ever pressed down.

---

## 12. What this project still does not know

Included because a lessons document that only lists wins is itself a check that cannot fail.

- **Nothing has been fabricated, assembled or measured.** Every figure is derived or from a
  datasheet. Not one is a measurement.
- **PathFinder was not made to work** — right algorithm, unresolved implementation.
- **My fanout implementation is a known net negative.** (The 4-layer board's last unconnected
  item, `RMSIN_Y`, is closed — and how is a lesson of its own: it was diagnosed as congestion,
  correctly, on the evidence that every net routes alone on an empty board. That evidence rules
  out a router bug; it does not rule out *placement causing the congestion*. A shelf packer with
  no adjacency term had put the net's coupling cap 5.5 mm off its own pin. Moving the cap closed
  it. When one net fails in a dense region, measure its pads' distance before tuning the router.)
- **No battery cell has been chosen**, which keeps the gauge thresholds provisional and the runtime
  estimate unanchored.
- **One supply-stability question passes on analysis only.** Nothing has measured the loop.
- **Two documented gates remain unsigned**, deliberately.
