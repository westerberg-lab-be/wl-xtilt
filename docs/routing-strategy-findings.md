# Which routing strategy actually works — measured, not assumed

> ## ⚠ Every number below was measured with a geometry bug present. Read this first.
>
> **Added 2026-08-15, after the fact.** At the time of this benchmark, `tilt_router.py` chose
> its connection points from a pad's **bounding box** rather than its copper. A circle fills
> only π/4 = 79% of its box, so on all 44 `circle` and 5 `oval` pads a track could terminate up
> to 0.4 mm outside the metal. That stranded **26 pads** — every through-hole part on the board
> — and no routing strategy could fix it, because it is geometric, not algorithmic.
>
> **What that means for this table.** The defect was a *constant* across all nine methods, so
> the **ranking is probably still sound** — an additive offset does not reorder a list. But:
>
> - Every `unconn` figure is inflated by roughly 26 pads' worth of items.
> - **The floor was never algorithmic.** Reading "the best method lands at 38" as *where
>   routers land on this board* was wrong. After fixing the pad model, the same greedy + HV +
>   rip-up configuration reaches **0 unrouted nets**.
> - The conclusion that best-of-N reordering "earns nothing" was measured under the same
>   defect, where the failures reordering could not help dominated. With the geometry fixed the
>   remaining failures were pure congestion, and **promotion fixed both of them in two extra
>   passes** — 3 → 1 → 0.
>
> **This is the second time on this project that a bug was mistaken for an algorithmic
> ceiling.** The first is recorded in `CHECKPOINT.md`: *"an earlier handoff said '20 unrouted,
> and that is this router's ceiling' … that was a statement about the algorithm, not the
> board."* The tell is identical both times — several different configurations landing on
> suspiciously similar numbers, which is the signature of a shared constant obstacle, not of a
> search running out of room. **Re-run the benchmark before trusting the absolute figures
> below; the harness is still re-runnable and nothing else about it was wrong.**

**2026-08-15.** Eight strategies, identical placement, one routing attempt each (no best-of-N,
because best-of-N is itself a strategy and confounds everything else). Every run written to its
own board, pour filled with KiCad's own filler, and scored by `kicad-cli pcb drc`.

Harness: `hardware/gen/router_bench.py`, strategies in `router_methods.py`, scoring in
`router_compare.py`. Re-runnable.

## Results

Ranked on **DRC unconnected items** — the independent checker, not the router's own count.

| method | unconn | electrical | vias | track mm | sec |
|---|---|---|---|---|---|
| **greedy + HV + rip-up** | **38** | 0 | 447 | 3879 | 43 |
| greedy + HV | 39 | 0 | 444 | 3834 | 52 |
| greedy + HV + fanout + rip-up | 55 | 0 | 430 | 3694 | 37 |
| greedy + rip-up | 80 | 0 | 279 | 4072 | 400 |
| **greedy** (baseline) | 83 | 0 | 266 | 4023 | 85 |
| greedy + fanout | 96 | 0 | 264 | 4107 | 77 |
| PathFinder + HV + resource grid | 111 | **262** | 295 | 3474 | 651 |
| PathFinder + HV | 108 | **305** | 315 | 3506 | 1356 |
| PathFinder | 110 | **633** | 202 | 3526 | 1091 |

## What to reach for, in order

**1. Preferred layer directions. Before anything else.** F.Cu prefers horizontal, B.Cu
vertical, as a *cost* not a ban. **83 → 39 unconnected — it halves the problem** — in about ten
lines, and it runs *faster* than the baseline because A* stops thrashing through congested
same-layer copper. Crossings become vias by construction instead of collisions to negotiate.
Everything else in this table is a rounding error beside it.

**2. Rip-up and reroute: cheap once HV is in, poor value without it.** With HV: 39 → 38. Without:
83 → 80 for **400 seconds**, five times the baseline. It was the first thing reached for here and
the most effort spent, for almost nothing.

**3. Fanout: made it worse, as implemented.** 83 → 96. The technique is standard and sound; the
minimal stub version here lays escape copper the later net route does not reliably join, so it
manufactures orphan copper. Disabled on the evidence. A real fanout takes each pin to a via on a
regular grid — worth revisiting properly, not worth keeping in this form.

**4. Best-of-N net orderings: worthless.** Attempt 1 was the best attempt in every single run;
later attempts landed 30–50% worse. Fourteen of them were run across earlier passes.

**5. PathFinder (negotiated congestion): not made to work here.** This is the algorithm real
routers use and the honest answer is that **this implementation does not converge**, so the table
says nothing about the method.

  - On the fine 0.125 mm geometry grid it plateaued at a constant 13224 over-used cells while
    the penalty factor ran to 225× with no effect.
  - Diagnosed one real cause: **no integer footprint radius can express the spacing rule.** Two
    0.2 mm tracks need 0.35 mm centre-to-centre; on a 0.125 mm grid one cell gives 0.25 mm (too
    loose) and two give 0.50 mm (43% too strict). It was searching for a solution its own
    conflict test forbade.
  - Re-gridding to 0.175 mm, where one cell *is* the rule, **halved the conflicts to 5221 — and
    it still plateaus, constant from iteration 7.** The residual cause is unidentified.

  The likely shape of the remaining problem is that PathFinder wants a *resource* model (one
  cell = one routing slot, congestion priced per resource) applied at a **global** level, with
  detailed geometry routed afterwards inside the global assignment. Applying it directly to a
  fine geometric grid with continuous clearance is a category error. That two-level scheme is
  the thing to build next; it is not what was built here.

## The methodological lesson, which cost more than any of the above

**Rank on the independent checker. Never on the tool's own report.**

This router announced **"0 of 82 nets unrouted"** on a board DRC then found **54 missing
connections** on — 28 of them ground. The cause: `drop_to_pour()` recorded its failures in
`pour_stats`, a different field from `router.failed`, and the summary only read the latter. A
whole category of failure was invisible to the thing reporting success.

Worse, the honest number was already in the benchmark table, in the `unconn` column, and the
wrong column was read — in a harness built *specifically* because DRC is the arbiter. Two
conclusions had to be reversed as a result: the best method (`greedy+hv`, not
`greedy+hv+fanout+ripup`) and the value of fanout (harmful, not helpful).

Corollaries worth keeping:

- **A plateau at a constant number is a signal, not a limit.** Three parameter variations landing
  on *exactly* 20 unrouted meant the algorithm was the constraint. It was read as a property of
  the board, and the remaining work was handed to a human on that basis. It was not a property of
  the board.
- **Separate "the geometry forbids this" from "my sequencing lost" early.** The diagnostic that
  broke this open — *can this pad escape on an empty board?* — takes seconds and should have run
  at the second pass, not the tenth. It found ten pads that could not escape at all, every one an
  inner pin of the three MSOP-8 packages, and the cause was a half-cell of over-conservatism in
  the clearance model consuming exactly the margin the finest-pitch part needed.
- **Test the invocation path you actually ship.** A smoke test that *imported* the module passed
  while running it as a script died on a `NameError`, because new code had been appended below
  the `if __name__ == "__main__"` guard. Twenty minutes of routing lost.
- **Any regex over a generated file is a latent bug the moment another tool touches it.** Three
  separate parsers here broke on the same difference: pcbnew's re-save drops the numeric net
  table and refers to nets by name. Each failed *silently*, returning zero rather than raising.

## Reproducing

```bash
for m in greedy greedy+hv greedy+fanout greedy+ripup greedy+hv+ripup \
         greedy+hv+fanout+ripup pathfinder pathfinder+hv pathfinder+hv+resgrid; do
  python3 -u hardware/gen/router_bench.py "$m" /tmp/routerbench &
done; wait
python3 hardware/gen/router_compare.py /tmp/routerbench
```

Each run regenerates the placement first, so every strategy starts from an identical board.
