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
| Quantity | 5 boards, 1 assembled, turnkey |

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
| Brass insert, Tappex 002M2 | 4 | Pressed in and bonded with epoxy |
| M2 screws, from the chair side | 4 | Bracket thickness + 9.0 to 10.6 mm long |
| M3 screws and nuts, for the plate | 4 | Length depends on the plate's thickness |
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
| JP2 | pins 1–2 | 1.0 g full scale (pins 2–3: 0.25 g) |

> [!CAUTION]
> The backup bank stays charged with the switch off, and it can push several amps into a short.
> Check it with a meter before you touch the board.

## 5. Assemble

![Exploded view of the parts](media/device-exploded.webp)

1. Bond the four brass inserts at the **top** of their bores, from inside the box. Let the epoxy
   cure.
2. Line the base and lid with overlapping copper foil. Keep it clear of the four bolt columns, and
   solder one tab to the board's shield pad, `TP2`.
3. Bolt the battery plate to the base, so that packs slide on **downward**.
4. Lower the board onto the columns. Plug in the battery lead through the side opening and secure
   it to the saddle with a cable tie.
5. Fit the light pipes, then the lid. Its pillar must land beside the sensor, not on it.
6. Screw the box to its bracket from the chair side.

### Open: the lid has no fasteners

The pillar clamps the board only while something holds the lid down, and **the printed parts have no
screw holes, clips or posts for that**. The force is large: about 600 N by calculation, and up to
about 1040 N at the edge of the printer's tolerance
([enclosure notes](../enclosure/README.md)). **Settle this before printing a box for use.** It does
not affect the circuit board.

## 6. Calibrate

Gravity is the reference, so no shaker is needed.

1. Spin the box at about 5 turns per second around a **horizontal** axis, with the sensor close to
   that axis. Two axes then see exactly 1.000 g RMS between them.
2. Turn the gain trim until the output reads **4.670 V**. It is not 5.000 V: this motion lands on a
   direction where the combining circuit reads 7 % low, by design.
3. Repeat around the other two axes. All three readings should agree.
4. Record the resting voltage and the trim's position for that unit.

Then run the [acceptance tests](superpowers/specs/2026-08-13-wl-shook-design.md#82-acceptance-test),
including the tap test and a timed battery swap.
