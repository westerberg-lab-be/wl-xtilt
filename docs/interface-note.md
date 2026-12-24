# wl-xtilt → wl-xmultitap → wl-sync interface note

**Written 2026-08-15.** `wl-sync`'s own breakout-board design has carried an open question since
it was written: §12 open item 5, blocked — per that project's own implementation plan
(`docs/superpowers/plans/2026-08-13-breakout-pcb.md`, §12.5) — on "ask whoever is building the
custom device." `wl-xtilt` is that device. **This note is the answer**, and together with a
BNC–BNC coax it is the whole of what this project owes `wl-sync`. (Since 2026-12-14 the coax goes to
`wl-xmultitap`, not to `wl-sync`; see the 2026-12-23 amendment.)

Every figure below is checked directly against this project's own schematic generators
(`hardware/gen/gen_tilt_power.py`, `gen_tilt_frontend.py`, `gen_tilt_detector.py`) and the
`wl_xtilt.convert.Calibration` defaults (`wl_xtilt/convert.py`), not read off the design spec and
trusted on its word — see "Status," at the foot of this note, for what that checking does and
does not mean given that no physical unit exists yet. Full derivation — the signal chain, the
combiner mathematics — lives in
[`docs/superpowers/specs/2026-08-13-wl-shook-design.md`](superpowers/specs/2026-08-13-wl-shook-design.md)
§3–§4, §9; the power design and the swap marker in
[`docs/superpowers/specs/2026-12-06-wl-shook-npf-power-design.md`](superpowers/specs/2026-12-06-wl-shook-npf-power-design.md),
which replaced that spec's §5 on 2026-12-06. This note restates the settled contract only.

> **Amended 2026-12-06 (NP-F power).** The device now runs from a hot-swappable Sony NP-F pack
> and has no USB port, no charger and no on-device charging of any kind. The contract gains
> one level, the **swap marker** (table row and "What the pedestal is for," below). Every other
> value in the table is unchanged. The checklist line handed to `wl-works` for the USB port is
> replaced here by the swap rule.

> **Amended 2026-12-23 (the booth sensor hub).** The BNC no longer runs to `wl-sync`. On
> 2026-12-14 the PI ruled that every signal crossing the booth wall goes on fiber, so the coax now
> ends inside the booth at `wl-xmultitap`, a battery-powered hub that digitizes this output and sends it
> to `wl-sync`'s board. **Nothing about this device changed**: every value in the table below is as
> it was. What changed is the receiver, and what the NI record can show. See "The path from the BNC
> to the record," next.

> **Renamed 2026-12-23:** `wl-shook` became `wl-xshook` that morning and `wl-xtilt` later the same
> day, and its output signal, "Shook", became **"Tilt"** (net `SHOOK_OUT` is now `TILT_OUT`). Same
> device, same contract. Dated specs, plans and other repositories may still use the old names.

---

## The path from the BNC to the record

`wl-xtilt` BNC → coax → `wl-xmultitap` (samples it) → fiber → `wl-sync`'s board (a DAC turns it back into
a voltage) → the NI and the motion comparator.

The hub's side below is its **design**, read on 2026-12-23 in its own repository
(`wl-xmultitap`, `docs/superpowers/specs/2026-12-19-wl-xmultitap-design.md` §3, §5.2, §11, §13). Neither the
hub nor this device has been built, so none of it has been measured.

- **The load this output sees is 1 MΩ.** The hub has a unity-gain buffer behind its BNC, so its
  1 MΩ pull-down is the only DC load. That matches the 1 MΩ receiver every simulation of this
  output assumed. No heavier load has been checked, so do not add a second receiver on a tee.
- **An unplugged or broken coax reads 0 V, not alive.** The pull-down does that. Without it an open
  input would float and could look like a live reading.
- **The three levels below have to survive the trip.** 0 V, 0.125 V and 0.250 V are 125 mV apart and
  the marker is allowed ±25 mV. The hub's targets are an error of at most 2 mV at the link and 5 mV
  at the NI (its test A3).
- **The record gains a fourth level: −5.0 V, not measured.** See "How to read a sample," below.
- **The hub's ground is this device's ground.** The two join through the BNC shell, so the pack rule
  in "Grounding with an NP-F pack," below, covers the hub's packs as well as this one's. The hub's
  case also has a stud for an optional strap to the booth's grounding, open by default. **Fitting
  that strap would tie this device's analog ground to the booth**, and it would no longer float.

---

## The contract

| Property | Value |
|---|---|
| Connector | BNC, single-ended. **Shield is signal return** — a direct bond, not through a series resistor |
| Full-scale output | **5.000 V** |
| Resting output (pedestal) | **0.250 V** — see "What the pedestal is for," below. With the sensor fitted, its own noise lifts the resting reading by about **+9.5 mV** at 1 g FS and **+38 mV** at 0.25 g FS (derived and simulated, not measured; see that section; +7.9 / +32 mV before the 2026-12-08 gain change) |
| Transfer function | `Vout = 0.250 V + 4.750 V × (a_rms / FS)`, saturating at 5.000 V |
| Full-scale acceleration `FS` | **1.0 g** vector RMS by default; **0.25 g** by internal jumper |
| Output bandwidth | **~10 Hz**, 2-pole low-pass (10.07 Hz as realized) |
| Averaging time constant | **187 ms** typical, **165–209 ms** part to part — see note below[^tau] |
| High-pass corner | **2 Hz**, 2nd order (2.004 Hz as realized) |
| Output impedance | **100 Ω series**, with clamp diodes to the rails at the connector |
| Polarity | **Non-inverted** — more motion is more volts |
| Grounding | **Floating.** Battery only — no supply drawn from the rig, and no mains reference while the device is running. **Qualified 2026-12-06:** only with a **port-less** NP-F pack, and never with a cable in a seated pack's port — see "Grounding with an NP-F pack," below. The owner's ruling for `wl-xtilt`, 2026-12-06 |
| Swap marker *(added 2026-12-06)* | **0.125 V nominal (≈124 mV realized) ± 25 mV** while no pack is seated and for **~2 s (1.5–3.0 s worst-case window)** after one is, for any absence of ~70 ms or more — see "What the pedestal is for," below, for the shorter absences |

No scaling is needed anywhere on the path: the hub buffers this 0–5 V output at unity gain, and
`wl-sync`'s board puts it back out as the same voltage on its own ±5 V convention.

> **The averaging time constant was added to this table on 2026-08-15, and it belongs here.**
> This note opens by calling itself "the whole of what this project owes `wl-sync`", and it was
> not: the time constant is part of the output contract in the design spec §3, and it is the
> number that sets how fast this device's envelope responds. `wl-sync` §6.5 runs this signal
> into a comparator whose threshold is a *behavioural parameter* — so how long the envelope
> takes to cross that threshold is a behavioural property of the task, not an internal detail
> of this box.
>
> Two things about it that a scaling-free interface does not make harmless:
>
> - It is **187 ms**, not the 200 ms the bank position is named after
>   (τ = Z<sub>OUT</sub> × C<sub>AVE</sub> = 85 kΩ × 2.2 µF).
> - **It varies 165–209 ms unit to unit** — the LTC1966's Z<sub>OUT</sub> is specified
>   75/85/95 kΩ, and no capacitor tolerance addresses that. Anything on the `wl-sync` side
>   that needs the envelope timing to better than ±12% must measure it per unit rather than
>   read it here.[^tau]

[^tau]: *Added 2026-12-08 (derived, not measured or simulated; `hardware/tilt/design-review.md`
    row 27).* The 187 ms and 165–209 ms are Z<sub>OUT</sub> × C<sub>AVE</sub> alone. With one
    axis driven and the others at rest, each RMS node also sees R_sum's path to the other two
    converters in parallel with Z<sub>OUT</sub> (R_sum plus the other two branches,
    2.00 M + (2.00 M + Z<sub>OUT</sub>)/2 ≈ 3.04 M), which shortens the time constant to about
    **161–203 ms** (182 ms typical). With the 200 k R_sum the board carried until 2026-12-08 it
    was about 150 ms typical (85 k ∥ 342.5 k × 2.2 µF). With all three axes moving equally no
    current flows in R_sum and the time constant is the unloaded one.

> **Grounding with an NP-F pack (added 2026-12-06, final review).** The USB port that once bonded
> this box to mains is gone, but the same bond can come back through the pack. The pack's −
> terminal is the board's `AGND` (`J1` pin 2), so anything conductive attached to a seated pack is
> attached to the analog ground. Some NP-F packs carry their own USB port (a charge input, an
> output, or both). A cable left in such a port bonds `AGND` to whatever is at the cable's other
> end — a charger, and through it possibly mains earth — the instant it mates, whether or not
> anything charges; and a pack charging through its port puts that charger, a switcher, on the
> box's supply. Nothing on the board can see either. **Use port-less NP-F packs only, and never
> leave a cable in a seated pack's port.** This is the rule `wl-juicer` set for its own NP-F
> packs (its local, unpushed `wl-juicer-build` branch, design spec §7.3, owner ruling R-L56 4),
> which cites this note for the hazard. For `wl-xtilt` the owner ruled the same on 2026-12-06:
> **port-less NP-F packs only.** Since 2026-12-23 this covers the packs in `wl-xmultitap` too: its ground
> is this device's ground while the coax is connected.

> **One part in the signal path changed on 2026-12-06, and no figure in the table did.** The
> LTC1966 input-coupling capacitors went from 1 µF to 0.1 µF so that the output returns to rest
> within ±10 mV after a pack swap at the 0.25 g setting too. That adds a first-order pole near
> 0.2 Hz, a decade below the 2 Hz high-pass. **Simulated, not measured** (ngspice,
> `hardware/spice/results.md`): the in-band output changes by −0.49 % at 2 Hz and −0.02 % at
> 10 Hz. Those figures rest on the LTC1966's *typical* 8 MΩ input impedance — no minimum is
> published — and stay under 1 % while it is at least 6.2 MΩ. That is a check on the first built
> unit, not a settled fact.

## What the pedestal is for

This is the one number above whose purpose is not obvious, so it is stated plainly rather than
left implicit. **Without it, 0 V and "the chair is perfectly still" would be the same reading**,
and there would be no way to tell a working, motionless device apart from one that is off,
unplugged, out of battery, or broken. With a 0.250 V floor under every live reading, any recorded
sample *below* the pedestal is not a live motion reading, and which level it sits at says why
("How to read a sample," below) — so the NI
record proves liveness sample by sample, after the fact, from the same channel that already
records motion.

**The resting reading sits a little above 0.250 V once the sensor is fitted** (derived and
simulated, fab-prep Task 9; not measured). The RMS converter's input bandwidth of at least 1 kHz
is a mandatory requirement (`hardware/part-selection.md` §3.1), so nothing filters the sensor's
own noise away before the converter. The converter therefore reads that noise as motion:
about 393 µV rms per axis at its input, or 1.2 mg. At rest the output then reads about
**+9.5 mV** above the pedestal at 1 g FS and about **+38 mV** at 0.25 g FS, where the
post-converter gain is four times higher (`hardware/spice/results.md`, "Task 9, continued";
re-run 2026-12-08 at the corrected gain trim, Rf_a 121 k, which the simulation now sets to the gain
a nominal sensor trims to: it was +7.9 / +32 mV at the old trim's nominal, which would not have
met the spin target with a real sensor; `hardware/tilt/design-review.md` row 27).
Two assumptions carry that figure. The sensor's response above its 1.9 kHz bandwidth is taken
as a single pole, and 254 µV rms of the 393 µV comes from above 2 kHz (re-run 2026-12-07, fab-prep Task 7, with the fitted REF30E's noise, which left the 2026-12-07 figures, +7.9 mV and +32 mV, unchanged; the current figures, +9.5 mV and +38 mV, are the 2026-12-08 re-run at the corrected gain trim). The LTC1966 is also
assumed to track a noise input that small as it would a tone, which its data sheet does not
characterize. The offset is part of the resting baseline that design decision 2 accepts. The
design spec's acceptance test, "Noise floor at rest" (§8.2), measures it on the built unit. It
does not change the reading of the record below: a sample below 0.250 V is still not a live motion
reading.

### How to read a sample

This device puts out three levels (since 2026-12-06), and the fiber path adds a fourth
(2026-12-23):

- **−5.0 V — not measured.** `wl-xmultitap` or its link could not measure this channel: the hub is dead,
  a fiber is out, or its converter failed. Read anything at or below −4.90 V this way. It says
  **nothing about this device**, which may be running normally, and it must never be read as 0 V.
  This device cannot produce it. In `wl_xtilt.convert`, `volts_to_g()` returns NaN here as it does at
  0 V, and `device_live()` returns False for both, so check for −4.90 V first to tell them apart.
- **0 V — not alive.** Off, unplugged, broken, or out of battery. A swap that outlasts the
  holdover also reads here, deliberately: a rail-failure comparator pulls the marker to ground
  before `+5V5` leaves regulation, so an overlong swap reads as dead rather than as a swap
  (simulated: 13.5 mV at most, from 19–32 s after the pack leaves depending on the holdover
  bank's age; the bank is sized for 15 s from the lowest gauge bar). **One open edge:** the
  simulation holds that only to 60 s. Past ~80 s, once `+5V5` has fallen below ~1.6 V, the model
  reads up to 131 mV, in a region below every op-amp's minimum supply where the model rather
  than the parts decides. Until the first built unit is measured, treat a marker-level stretch
  that begins more than a minute into an absence as suspect; its duration tells it apart from a
  real swap.
- **0.125 V — alive, pack being swapped.** The device is running on its on-board holdover with
  no pack seated, or a pack was seated within the last ~2 s (1.5–3.0 s worst case; the hold
  masks the seating jolt and the fresh pack's supply step). The marker appears within ~60 ms of
  the pack leaving (derived worst case; 33 ms simulated); an absence shorter than that is not
  marked, which is what keeps contact bounce out of the record. **The detection-edge exception
  (added 2026-12-06):** the 1.5–3.0 s hold is for an absence of ~70 ms or more. An absence that
  only just outlasts detection — between the ~60 ms edge and ~70 ms — is marked, but the hold
  timer is barely set, so its hold can be shorter: under 1.5 s below ~68.5 ms, under 1.0 s below
  ~65.6 ms, and 0 s at the edge itself (derived worst case, `npf_budget.knockout_hold_edge_s()`;
  pinned by `tests/test_npf_budget.py`). Such a reading is a knock, not a swap. Switching the device on with a
  pack already seated shows no marker.
- **≥ 0.250 V — alive, live reading.** The pedestal and everything above it, as before.

**To a comparator thresholded above the pedestal, −5.0 V, 0 V and the marker all read as
stillness.** `wl-sync`'s board still drives its motion comparator from this channel, so while the
hub cannot measure, the comparator reports a still chair and does not gate the task. The level is in
the record, and the hub's design asks `wl-xcon` to show a "not measured" channel on its console
during the session; the comparator alone cannot tell the difference. `wl-sync`'s own design spec places the accelerometer's gate band at 0.49–1.68 V (its
decisions register, row 10, re-resolved 2026-08-16), so a swap can neither gate a trial nor
reach that comparator as motion. **The marker is a record, not a real-time signal.** Acting on a
swap while a session runs would need a level detector on `wl-sync`'s side; that is a request to
`wl-sync`, recorded here and in `docs/CHECKPOINT.md`, not a change made by this repository.

**This is a post-hoc proof, not a real-time one.** Nothing in this device's design detects a dead or
absent device while a session is running — a deliberate choice, not an oversight, and it covers
two distinct failures the same way: a device that was simply never switched on, and a battery
that goes flat mid-session (this design has no low-battery cutoff). Neither trips anything in
real time. The only defence that operates *before* a session starts, rather than being discovered
afterward in the data, is the `wl-works` checklist item below.

## Setting the comparator threshold is not a bench activity

The electrical facts above are everything `wl-sync` needs to build its own front end, but they
are not enough on their own to set the comparator threshold that gates task progression
(`wl-sync` design spec §6.5) — that number cannot be derived from this note, or from a bench
measurement, or from anything in this repository.

Set it empirically, from behaviour: record this analog channel across real sessions, compare the
distribution of readings during quiet periods against the distribution during genuine shaking,
and set the `MCP4728` channel that drives that comparator from where those two distributions
actually separate for the animal in question. `wl-sync` §6.5 already treats this threshold as a
behavioural parameter, not a hardware constant — recording it, and re-recording it whenever it
moves, belongs in the session record for the same reason any other task-gating parameter does: one
that is not recorded is a reproducibility hazard.

This also follows directly from this project's own accepted trade-off (design spec decision 2,
§8.3): the resting baseline drifts with temperature, because this all-analog design accepts that
rather than closing it with a microcontroller and a fixed digital reference. A threshold set once,
on one bench, on one day, is not guaranteed correct on a different day at a different room
temperature — one more reason the threshold belongs in the session record rather than in firmware
or in this note.

---

## For `wl-works`: two checklist items

`wl-works`' own checklist design
(`docs/superpowers/specs/2026-08-08-row-26-checklists-design.md` §2.1) uses challenge-response
items — an item and its expected state, e.g. `Ignition Switch … OFF` — deliberately in place of
full sentences, because that form is what stays readable "at three in the morning with an animal
in the chair." These two lines are written in that same form, ready to carry into whichever
`wl-works` checklist covers rig preparation and running. The first is a mitigation this design
chose *deliberately, in place of hardware* that could have closed it electrically — see
decisions 8 and 9 of the design spec. The second is the operating rule for the NP-F pack.

```
wl-xtilt … ON, green
wl-xtilt pack … SWAP AT 1 BAR, BETWEEN TRIALS
```

> **Changed 2026-12-06.** The second line used to be `wl-shook USB … DISCONNECTED`. The USB port
> it guarded no longer exists, so that line is obsolete. It was handed over here but, as of
> 2026-12-06, has not been carried into any `wl-works` branch (`git grep -i -w wl-shook` over
> every local and remote ref of `wl-works` finds nothing), so there is nothing there to retire.
> When a pre-session checklist that covers this device is written in `wl-works`, it should carry
> the swap line above, not the USB line. Nothing in `wl-works` has been changed from here.

**`wl-xtilt … ON, green`.** A device that was never switched on emits 0 V, and the downstream
comparator reads 0 V as perfect stillness — the task then runs ungated for the entire session,
with nothing else complaining (design spec §9, decision 8). A flat battery fails exactly the same
silent way, since this design has no low-battery cutoff (decision 9) — which is why one checklist
line covers both failures with one action. Checked by pressing the `TEST` button and confirming at
least the lowest-threshold gauge LED lights green: this design has no continuously-lit "power on"
indicator at all — every panel LED is one of the three momentary gauge LEDs, deliberately, so
that nothing on the panel is a light source in front of an animal performing visual
psychophysics (design spec §6, decision 11) — so the momentary gauge is the only way to check
"on" that exists. No green light means stop, whether the cause is the switch or a flat pack;
this line is not asking the checker to tell those two failures apart. This same line also covers the power-on transient: switch
`wl-xtilt` on **before** the session, never during — the high-pass capacitors and the RMS
converters take a second or two to settle at power-up, and the comparator reads that settling as
motion (design spec §6).

**`wl-xtilt pack … SWAP AT 1 BAR, BETWEEN TRIALS`.** Swap the NP-F pack, with the device left
ON, **between trials, while at least the lowest gauge bar still lights** (press `TEST`). The
lowest bar is the swap cue: the on-board holdover is sized to carry the device for 15 s from
that threshold with no pack seated, so the signal chain keeps its state and there is no
power-on settling transient after the swap. (15 s is at the threshold's nominal 6.98 V. At its
worst-case low, 6.612 V over 0–70 °C (6.678 V at 25 °C), an end-of-life bank holds 15 s only
if the real load is below the 10 mA design floor, as the datasheet maxima say it is: derived,
13.20 s at 10 mA and 22.64 s at the datasheet-maximum load, the 6.01 mA sum of the parts'
data-sheet maxima (`hardware/gen/npf_budget.py`: `gauge1_cue_min_v()`, `holdover_eol_s()`,
`LOAD_MA`). The 13.20 s (11.63 s until `+5V5` came down to 5.434 V, 2026-12-12) rests on the LP2951's *typical* dropout. At its data-sheet bound,
taken one temperature span at a time, it is 10.31 s with everything at 25 °C, and at least
6.90 s over 0–70 °C (the only bound the data sheet gives for that span is the −40 to 125 °C
one, so this is conservative). The owner accepted the holdover on 2026-12-07, against the
11.26 s derived then with the REF30 reference, to be checked on unit 1 by a timed 15 s swap
from the low-battery cue. A quick swap is the margin.) **Port-less packs only,
and no cable in a seated pack's port** (added 2026-12-06; "Grounding with an NP-F pack," above;
owner's ruling, 2026-12-06). Every swap appears in the NI record at 0.125 V (see
"What the pedestal is for," above) with no action from anyone. Waiting until no bar lights
risks the pack running flat mid-trial. A swap that outlasts the holdover reads as dead (above);
what the output does when a pack is seated after that has not been simulated, so treat the next
few seconds of the record as unsettled, as at power-on.

**The first line is a pre-session check; the second is a rule for during one.** Nothing catches
a device that was never switched on in real time once the session has started — see "What the
pedestal is for," above, for what that looks like afterward in the recorded data.

---

## Status

Every figure in "The contract," above, is checked directly against this project's own schematic
generators and the `wl_xtilt.convert.Calibration` defaults, not merely read off the design spec —
verified while writing this note. They agree exactly; there is no open disagreement between what
this project designed and what it has actually generated.

**The swap-marker row (2026-12-06) is checked the same way.** 124 mV is
`hardware/gen/npf_budget.py`'s `mark_v()`: the 23.2 k / 1.00 k divider from `+3V0REF`, which
`hardware/spice/run.py` refuses to simulate unless the netlist still carries it. The hold window
is `npf_budget.t_hold_s()`'s worst-case corners, 1.60–2.69 s for any absence from 0.1 s to a
15 s swap (1.60 s at 70 ms), inside the row's 1.5–3.0 s; below ~70 ms see the detection-edge
exception above. The
onset and overlong-swap figures are ngspice results in `hardware/spice/results.md`, labelled
simulated there and here.

**No physical unit exists.** The schematic is ERC-clean and the board is routed on four layers,
with 0 unconnected items in DRC of the filled board, and the fabrication outputs are in
`hardware/tilt/fab/`. Nothing has been bench-measured. Every number above is derived, sourced or
simulated, none of it measured — read this note as the designed contract, not as a
calibration certificate.

> *Until 2026-12-06 this section said routing had not started and was held behind the pin-1
> handedness check. That check closed on 2026-08-15 (`hardware/tilt/design-review.md` row 11)
> and the board has since been routed.*
