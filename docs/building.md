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
| Brass insert, Tappex 002M2 | 10 | Four for the chair, six for the lid. Bonded with epoxy |
| M2 × 10 socket-head screws, stainless | 10 | Six hold the lid. Four centre the board while you close it, and can be reused. Use a long 1.5 mm hex key |
| Spring plunger, Ganter GN 616-M5-**KSN** | 1 | The strong one, with two lengthwise marks on its body. It goes beside the sensor |
| Spring plunger, Ganter GN 616-M5-**KN** | 3 | The other three corners |
| Epoxy, two-part | 1 | For the inserts and the plungers |
| M2 screws, from the chair side | 4 | Bracket thickness + 9.0 to 10.6 mm long |
| M3 screws and nuts, for the plate | 4 | Plate thickness at its holes + 4.4 to 6.6 mm. A longer screw bottoms out |
| JST PHR-2 housing and SPH-002T-P0.5S contacts | 1 and 2 | Needs the JST crimp tool |
| 2.54 mm jumper shunts | 2 | The board does not work without them |
| Copper foil tape, and two 80 mm insulated wires | 1 roll | For the shield |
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

1. Bond six inserts into the lid tabs on the base, **from below**, up against the shoulder.
   Bond the other four brass inserts at the **top** of their bores, from inside the box.
2. Bond the four spring plungers into the sockets inside the lid, pin outward. Put a thin film of
   epoxy in the socket, not on the pin, and push each one in **until it stops**. The strong one (KSN)
   goes in the socket **beside the two grooves** in the lid. Let all the epoxy cure, then press each
   pin: it must spring back.
3. Line the base and lid with overlapping copper foil. Keep it clear of the bolt columns, the
   plungers, the rim and the screw tabs. Leave one tab long enough to reach the board.
4. Solder two short **insulated** wires from the lid's foil to the foil on the base's wall, above the
   board. Put both on the same long side, so that the lid opens like a book. Check with a meter that
   the foils are joined. The closed rim is not a reliable contact.
5. Bolt the battery plate to the base so that a pack slides on **downward**, and gravity holds it.
6. **Centre the board:** put an M2 × 10 screw up through each of the four chair inserts from below,
   until its head just touches the box, finger-tight. About 1 mm of each now stands above its
   column. Lower the board onto them and solder the foil tab to its shield pad, `TP2`. This must be
   the foil's only connection to the circuit.
7. Plug in the battery lead through the side opening and secure it to the saddle with a cable tie.
8. Fit the light pipes, then the lid. It rides about 1 mm high on its springs: press it down by hand
   and start all six screws. Tighten them as described below.
9. Take out the four centring screws. The springs now hold the board. Screw the box to its bracket
   from the chair side.

> [!CAUTION]
> **Put the centring screws back in before you ever refit the lid off the chair.** Without them the
> board can sit 0.5 mm to one side, and the plunger could touch the sensor.

### The lid's screws

Tighten the six screws half a turn at a time, in turn, until every tab sits flat. Stop at **0.06 N·m**:
a light turn with two fingers on the short arm of the key. The lid may stand about 0.1 mm off the
walls between the tabs. That is normal. Check the screws again after a day: resin relaxes.

The springs press the board onto its four mounts, with about 30 N beside the sensor and 13 N at each
other corner. These figures are the maker's and calculated, not measured; the
[enclosure notes](../enclosure/README.md) have the details.

> [!IMPORTANT]
> **Sort the plungers before you open the glue.** Look for the two marks, and press the pins to
> compare: the strong one is clearly stiffer. A weak one beside the sensor could let it rattle at a
> hard knock.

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
