# For `wl-sync`: the panel-mount BNC footprint will drill through your board

**Written 2026-08-15 from `wl-xshook`, where this defect was found in an already-committed
placement.** It is written to be handed over as-is. Nothing in `wl-sync` has been changed.

**Urgency:** `wl-sync`'s breakout board has **no `.kicad_pcb` yet**, so it has not been bitten.
That is exactly why this is worth reading now — the cost of knowing before layout is a
one-constant change, and after layout it is a respin.

---

## The defect

`Connector_Coaxial:BNC_PanelMountable_Vertical` has two pads, which is what everyone expects
from an isolated BNC. But **pad 2 is a 15.24 mm annular ring around a 9.65 mm drill** — the
clearance hole a panel-mounted BNC's body passes through — and it sits at local **(−12.7, 0)**.
Half an inch away from the signal pin.

**Its courtyard is (−4.75, −4.5) to (4.5, 4.5).** Pad 2 lies completely outside it.

On `wl-xshook` that hole landed on top of two MCP6004 quad op-amps — the entire detector output
stage. Seven pins fell **inside the drill diameter**; 30 pads overlapped the ring. A fabricated
board would have had a 9.65 mm hole where its output stage should be.

## Why no check caught it, and why yours won't either

`wl-xshook`'s placement `self_check()` compares **courtyards**, and reported "0 unexpected
collisions". That is not a bug in the check — it is the check being handed a footprint whose
courtyard is not its extent, so it compared the wrong rectangle. Everything else was equally
blind:

- ERC never reads placement.
- DRC had never been run, because the board was unrouted.
- No test read pad geometry.
- The floorplan recorded the connector at its *reference* position, which was correct and looked
  entirely reasonable. The damage was 12.7 mm away, in a different region, attributed to a part
  the floorplan lists somewhere else.

It surfaced only because an autorouter could not connect two **adjacent pins on one package**.

`wl-sync`'s own placement tooling is courtyard-based too (`gen_mule_pcb.py`, `kicad_pcb.py`), so
the same blind spot applies.

## Your exposure

**62 instances** of this footprint in `hardware/breakout/breakout.net`, referenced from **five**
generators:

| File | |
|---|---|
| `hardware/gen/gen_breakout_analog_frontend.py` | `FOOTPRINT_BNC` |
| `hardware/gen/gen_breakout_mux_intan.py` | `FOOTPRINT_BNC` |
| `hardware/gen/gen_breakout_opto_intan.py` | `FOOTPRINT_BNC` |
| `hardware/gen/gen_breakout_pi_interface.py` | `FOOTPRINT_BNC` |
| `hardware/gen/gen_breakout_taskpc_digital.py` | `FOOTPRINT_BNC` |

**And one test asserts the old footprint by name**, so it will fail on a fix rather than protect
you: `hardware/gen/check_taskpc_digital_netlist.py:806` requires
`footprints.get(ref) == "Connector_Coaxial:BNC_PanelMountable_Vertical"`. Change it in the same
commit or the fix looks like a regression.

62 of these on one board is not the same problem `wl-xshook` had with one. It is **62 × 15.24 mm
rings, each 12.7 mm off-centre**, on a board that has to fit a lot of panel connectors.

## What to decide, before layout

Two legitimate readings, and they are genuinely different designs:

1. **The footprint is wrong for the intent.** If those BNCs are meant to stand *on the PCB*, use
   a PCB-mount part. `wl-xshook` moved to
   `Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical` — pin 1 centre signal, pin 2 four
   ground posts, courtyard enclosing every pad, furthest pad centre 3.17 mm out. Same
   `Connector:Conn_Coaxial` symbol and the same pin numbering, so the schematic, the netlist and
   the interface contract are unchanged. **Orderable as Amphenol RF `112404`** — land-pattern
   verified pad-for-pad against this exact footprint. **Not** TE `1-1478204-0`: that was
   `wl-xshook`'s own original recommendation for this footprint and has since gone **Obsolete
   with 0 stock at DigiKey** (absent from Newark and LCSC too, checked 2026-08-17). Don't
   re-derive the TE part number from this document — `wl-xshook`'s own BOM has already moved to
   `112404`.

2. **The footprint is right and the floorplan has to account for it.** If those BNCs really are
   bulkhead-mounted with the PCB slotting past their bodies, then that 9.65 mm hole is a real
   mechanical feature — and it needs to be *in the floorplan*, 12.7 mm from each connector's
   reference, with nothing placed in it. That is a placement constraint nobody has written down.

Either is defensible. What is not defensible is the current state, where the constraint exists in
the geometry and in no document.

## The check worth stealing

Independent of which reading you take, this is the assertion that would have caught it on the day
the footprint was chosen — `wl-xshook` has it as `tests/test_placement.py`:

```python
def test_every_footprints_courtyard_encloses_its_own_pads():
    """The precondition every courtyard-based collision check silently depends on.

    When a courtyard does not enclose its own pads, every check downstream is comparing a
    rectangle that is not the part.
    """
```

Plus two more in the same file: no pad of one component may overlap another's, and nothing may
sit inside another part's hole. All three failed on `wl-xshook`'s committed board and pass now.

A stock KiCad footprint whose courtyard understates its extent is not necessarily *wrong* for its
own purposes — a bulkhead connector's body hole is arguably not "courtyard". But it is wrong as
an **input to a courtyard-based collision check**, and that is the thing worth asserting.

---

## Two smaller findings, verified in your tree the same day

Both checked read-only against the current `wl-sync` working copy.

1. **The netlist-regex defect is already fixed.** `tests/hardware/test_netlist.py` has one regex
   and it is unrelated to nets (it reads a JSON contract). The two net-parsing regexes that do
   exist — `check_mule_netlist._NET_RE` and `gen_breakout_netlist_contract._NET_BLOCK_RE` — use
   `\s*`/`\s+` and parse **119** and **703** nets against the real files. The literal-space
   variant would parse zero, so the defect was real when reported; the code has moved on. No
   action needed.

2. **The legacy `fp_text` defect is still live, and latent in a specific way.**
   `gen_wl_sync_footprints.py` still emits `(fp_text reference "REF**")` — confirmed by building
   the footprints in memory, not inferred from reading the source — and `kicad_pcb.py`'s
   `_DROP_TAGS` still has no `fp_text` entry. But the **committed** `.kicad_mod` files carry the
   modern `(property ...)` form. So the footprints and their generator have diverged: nothing is
   broken today, and **re-running the generator would regress them**, after which
   `kicad-cli pcb upgrade` promotes the stale `REF**` over the correct reference. On that board
   this hits the MDR68, the mini-XLRs and the mini-DIN, whose panel is machined to match them.

   `wl-xshook` fixed the same thing in its own footprint generator by emitting `property` at the
   root; the reasoning is in `hardware/gen/gen_wl_xshook_footprints.py`'s `fp_property_ref()`.

**And a note on the vendored files**, since a previous handoff described them as byte-identical
apart from headers: `kicad_pcb.py` differs on 6 lines, all comments. `kicad_sch.py` differs on 41
substantive lines — but they are **upstream additions** (`dnp` support in `Sch.place()`, and
`merge_max_refs()`), not edits made in `wl-xshook`. The vendoring constraint held; the description
was just imprecise once `wl-sync` moved on.
