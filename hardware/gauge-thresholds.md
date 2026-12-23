# Battery gauge thresholds — what can be settled now, and what cannot

**Written 2026-08-15.** `design-review.md` §6 item 5 carries the three gauge thresholds
(3.90 / 3.70 / 3.50 V) as **explicitly provisional** until a real cell is chosen, and books
recomputing them against that cell's discharge curve as a Task 13 follow-up.

**This file does not close that item, and says so up front.** No cell has been ordered, and I
could not obtain a citable low-rate discharge curve for any specific candidate — the
distributor listings for the obvious 2000 mAh JST-PH pouch cells carry no datasheet, and the
published OCV-vs-SoC literature is chemistry-general rather than part-specific. This project's own
rule applies: *say a number is unsourced rather than guess it.*

What this file does instead is three things that are worth more than a guessed percentage:

1. **A finding that changes how any curve must be read** — and that makes the current thresholds
   fire *later* than intended, in a design that has no low-battery cutoff to catch it.
2. **The recompute machinery**, verified against the shipped values, so retargeting is one
   resistor and one lookup.
3. **A way to get the real answer for free**, folded into a measurement Task 14 already requires.

---

## 1. The thresholds must be read off an open-circuit curve, not a datasheet discharge curve

This device draws **6–10 mA** (spec §5.1). From a 2000 mAh cell that is **C/200 to C/333**.

Every published discharge curve is plotted at **0.2C or 1C**, because that is what standardised
capacity testing uses. At those rates a cell's terminal voltage sits meaningfully below its
open-circuit voltage, by I × R<sub>internal</sub>:

| Load | Rate | IR sag at 120 mΩ |
|---|---|---|
| Datasheet 0.2C | C/5 | **48 mV** |
| **This device, 10 mA** | **C/200** | **1.2 mV** |

So at this load the cell essentially *is* its OCV curve, and a 0.2C curve sits roughly 50 mV
below it at every state of charge.

**The direction of the error matters, and it is the unfavourable one.** At any given state of
charge, OCV is *higher* than the 0.2C terminal voltage. So under this device's negligible load
the cell has to be depleted **further** before it falls to 3.70 V than a 0.2C curve suggests.
Reading the thresholds off a 0.2C curve therefore **overstates the charge remaining when the
gauge trips** — the warning arrives later in the discharge than intended.

That is not an abstract concern here. Spec decision 9 declined a low-battery cutoff: a cell that
goes flat mid-session drops this board's output to 0 V, which the downstream comparator reads as
*stillness*, and the task runs ungated for the rest of the day. `gen_tilt_indicators.py` says it
plainly — **this gauge is the only warning that failure ever gets.** A warning calibrated ~50 mV
optimistically is a warning that fires with less reserve than the design intends.

**50 mV is not small on this curve.** Between 3.9 V and 3.7 V — where the ruling says most of the
usable charge sits, because the curve is flat there — 50 mV is a quarter of that entire span.

---

## 2. Recompute machinery

Each channel compares `VBAT_SENSE` against its own tap off `+3V0REF`:

```
VBAT_SENSE = VBAT × 100k/(100k + 301k)      = VBAT × 0.249377
tap        = 3.000 V × 100k/(100k + R_hi)
trip when  VBAT × 0.249377 = 3.000 × 100k/(100k + R_hi)

  =>  R_hi = 100k × ( 3.000 / (V_target × 0.249377) − 1 )
```

Verified against the shipped resistors: 243k → 3.507 V, 226k → 3.690 V, 210k → 3.881 V, matching
`gen_tilt_indicators.py` exactly.

| Target | Ideal R<sub>hi</sub> | Nearest E96 | Realized | Error |
|---|---|---|---|---|
| 3.50 V | 243.7 kΩ | **243 k** | 3.507 V | +7 mV |
| 3.60 V | 234.2 kΩ | 232 k | 3.623 V | +24 mV |
| 3.70 V | 225.1 kΩ | **226 k** | 3.690 V | −10 mV |
| 3.75 V | 220.8 kΩ | 221 k | 3.748 V | **−2 mV** |
| 3.80 V | 216.6 kΩ | 215 k | 3.819 V | +19 mV |
| 3.85 V | 212.5 kΩ | 210 k | 3.881 V | +31 mV |
| 3.90 V | 208.5 kΩ | **210 k** | 3.881 V | −19 mV |
| 3.95 V | 204.6 kΩ | 205 k | 3.944 V | −6 mV |
| 4.00 V | 200.7 kΩ | 200 k | 4.010 V | +10 mV |

**E96 quantisation is not uniform across this range, and it is worth choosing targets that land
well.** 3.75 V realizes to within 2 mV; 3.85 V is 31 mV off. Retargeting a channel is a single
resistor (`R_hi` on that channel's own divider) — the three dividers were deliberately made
independent so that stays a one-line change.

Bear in mind the comparator's own offset and the ±1 % resistors sit on top of these figures, so
sub-10 mV precision in the target is not meaningful. The table is for choosing *which* E96 value,
not for claiming millivolt accuracy.

---

## 3. How to get the real answer, at no extra cost

**Do not fit these to a datasheet curve.** Measure the cell you actually buy, at the load it
actually sees — and Task 14 acceptance check 7 already requires exactly that experiment.

Check 7 is *"runtime: measured current converted to hours"*. Doing it properly means running the
finished device off a full cell until it stops, which at 6–10 mA is **8–12 days**. If you log
`VBAT` during that run — a cheap datalogger on the cell, or periodic readings — you get the
device's own OCV-vs-time curve under its own real load, on its own cell. That is strictly better
than any datasheet curve, and it costs one extra instrument on a test you are already running.

From that log, pick the three thresholds by *remaining runtime*, which is what the gauge is
actually for, rather than by voltage:

- **GAUGE3 (first to go dark)** — the ruling's intent is a full week of sessions still in
  reserve, ≈320 mAh, ≈16 % of a 2000 mAh cell.
- **GAUGE2** — the ruling puts this at roughly a quarter of the charge remaining.
- **GAUGE1 (last lit)** — the "change it now" point.

Then read the voltages off the log and use the table above. Until that run exists, **the shipped
3.881 / 3.690 / 3.507 V remain a chemistry-informed default and nothing more** — which is what
`gen_tilt_indicators.py` and `design-review.md` §6 item 5 already say, and this file does not
upgrade that claim.

## When choosing the cell, prefer one that makes this checkable

Two selection criteria that follow from the above, neither of which is about capacity:

- **A published datasheet with a low-rate (≤0.05C) curve**, or at minimum a stated internal
  resistance so the 0.2C curve can be corrected back toward OCV.
- **A protection circuit whose own cutoff is below 3.0 V**, since Task 4 established 3.0–4.2 V as
  the operating window and a protection IC that cuts at 3.2 V would truncate it.

Most 2000 mAh JST-PH pouch cells sold through general distribution publish neither. An 18650 in a
holder from a manufacturer that does publish full datasheets (Panasonic, Samsung SDI, Murata/Sony)
is the easier path to a checkable answer — at the cost of the JST-PH pouch form factor the
enclosure currently assumes. **That is a real trade and it belongs to whoever picks the cell**,
not to this file.
