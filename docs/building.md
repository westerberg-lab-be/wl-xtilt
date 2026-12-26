# Building one

> [!NOTE]
> Nobody has built one yet. Expect the first unit to correct some details here.

## 1. Order the board

Everything PCBWay needs is in [`hardware/tilt/fab/`](../hardware/tilt/fab/), and
[its README](../hardware/tilt/fab/README.md) gives every setting on the order form.

| Setting | Value |
|---|---|
| Board | 96 × 66 mm, 4 layers, 1.6 mm, 1 oz copper |
| Finish | Black mask, white print, immersion gold |
| Vias | "All vias filled with resin and capped": **yes**. "Via in pad": **no** (the two exclude each other) |
| Quantity | 5 boards, 1 assembled, turnkey. Ask PCBWay to confirm it accepts assembling 1 of 5 |

**Check the stock of every part on the day you order.**

## 2. Print the box

```bash
pip install -e ".[cad]"
PYTHONPATH=. python3 enclosure/gen_enclosure.py
```

This writes `tilt-base` and `tilt-lid`, as STL and STEP, to `enclosure/out/`. Print both in **Rigid
4000** on a Form 4B. Do not swap in heat-set inserts: they crack this kind of resin.

## 3. Gather the other parts

| Part | Quantity | Note |
|---|---|---|
| Sony NP-F battery, **no USB port** | 1, plus a spare | Charge it off the box |
| Battery plate, Adafruit 2089 | 1 | Check its grip and thickness before buying more |
| Brass insert, Tappex 002M2 | 9 | Four for the chair, five for the lid. Bonded with epoxy |
| M2 × 10 socket-head screws, stainless | 5 | They hold the lid |
| M2 screws, from the chair side | 4 | Bracket thickness + 9.0 to 10.6 mm long |
| M3 screws and nuts, for the plate | 4 | Plate thickness at its holes + 4.4 to 6.6 mm. A longer screw bottoms out |
| JST PHR-2 housing and SPH-002T-P0.5S contacts | 1 and 2 | Needs the JST crimp tool |
| 2.54 mm jumper shunts | 2 | The board does not work without them |
| Copper foil tape | 1 roll | For the shield |
| 3 mm light pipes | 3 | No part has been chosen |

You supply the chair bracket: four holes for M2 screws, a flat face, and a way to stop a loose
screw falling into the chair.

## 4. Test the board before boxing it

Follow [bring-up](../hardware/tilt/bring-up.md) from a current-limited bench supply. It gives the
expected value and a stop condition for each step. Set the jumpers first:

| Jumper | Fit the shunt on | Selects |
|---|---|---|
| JP1 | pins 1–2 | ±2 g sensor range |
| JP2 | pins 1–2 | 1.0 g full scale (pins 2–3: 0.25 g, which needs its own calibration) |

> [!CAUTION]
> The backup bank stays charged with the switch off, and it can push several amps into a short.
> Check it with a meter before you touch the board.

## 5. Make the battery lead

> [!CAUTION]
> **Nothing stops you wiring this backwards, and that puts a near short across the battery.** The
> connector is keyed, but the wires you crimp into it are not marked, and Adafruit does not publish
> which is which.

1. Cut the barrel plug off the plate's lead.
2. Put a charged pack on the plate. With a meter, find the wire that reads **+7 to +8.4 V**
   against the other, and mark it. Take the pack off, and keep the bare ends apart.
3. Crimp the marked wire into **pin 1** of the JST housing (+) and the other into **pin 2** (−).
4. Put the pack back and meter the housing: pin 1 must be positive. **Only then plug it into the
   board.**

## 6. Assemble

![Exploded view of the parts](media/device-exploded.webp)

1. Bond five inserts into the lid tabs on the base, **from below**, up against the shoulder.
   Bond the other four brass inserts at the **top** of their bores, from inside the box. Let the epoxy
   cure.
2. Line the base and lid with overlapping copper foil. Keep it clear of the four bolt columns, and
   leave one tab long enough to reach the board. The lid's foil must touch the base's foil when
   closed; check that with a meter.
3. Bolt the battery plate to the base so that a pack slides on **downward**, and gravity holds it.
4. Lower the board onto the columns and solder the foil tab to its shield pad, `TP2`. This must be
   the foil's only connection to the circuit.
5. Plug in the battery lead through the side opening and secure it to the saddle with a cable tie.
6. Fit the light pipes, then the lid. Its pillar must land beside the sensor, not on it.
   Tighten the five screws a little at a time, in turn, until the lid meets the walls. Stop there.
7. Screw the box to its bracket from the chair side.

### The lid's screws

Five M2 × 10 screws hold the lid. The lid bends slightly as they tighten, and that spring presses
the board onto the sensor's mount with about 115 N (calculated; 38 to 190 N across the printer's
tolerance).

> [!IMPORTANT]
> **Measure the bare board's thickness before you print the lid.** Boards are normally only within
> 10 % of 1.6 mm, which is as large as the whole allowance. Put the measured value in
> `BOARD_THICKNESS_MM` in `wl_xtilt/geometry.py`, then generate the lid.

## 7. Calibrate

Gravity is the reference, so no shaker is needed. These steps are for the **1.0 g** setting (JP2 on
pins 1–2).

> [!CAUTION]
> **Do not spin the box with a battery simply sitting on its plate.** At this speed a pack 12 cm
> from the axis is pulled outward at about 12 g, and nobody has confirmed that the plate has a
> latch. Strap the pack down separately, tie down every cable, and put a guard around the spin.

1. Spin the box at about 5 turns per second around a **horizontal** axis, with the sensor close to
   that axis. Two axes then see exactly 1.000 g RMS between them.
2. Turn the gain trim until the output reads **4.670 V**. It is not 5.000 V: this motion lands on a
   direction where the combining circuit reads 7 % low, by design.
3. Repeat around the other two axes. All three readings should agree.
4. Record the resting voltage and the trim's position for that unit.

The 0.25 g setting cannot use this spin, because 1 g is off its scale. It needs a gentler motion and
a fresh trim, and it cannot be trimmed exactly for every sensor: see
[bring-up](../hardware/tilt/bring-up.md#after-bring-up).

Then run the [acceptance tests](superpowers/specs/2026-08-13-wl-shook-design.md#82-acceptance-test),
including the tap test and a timed battery swap.
