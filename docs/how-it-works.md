# How it works

The design has three jobs: turn motion into one honest number, keep running on a battery, and
stay rigidly attached to the chair. Figures here are calculated, simulated or from data sheets;
the [design spec](superpowers/specs/2026-08-13-wl-shook-design.md) has the full reasoning.

## The signal chain

![Signal chain from accelerometer to BNC](media/diagram-signal-chain.svg)

1. **Accelerometer.** An ADXL354C measures three axes as analog voltages, over ±2 g. It runs from a
   precise 3.000 V reference, so its scale does not change as the battery drains.
2. **High-pass, 2 Hz.** Removes gravity, which is why the mounting angle does not matter, and slow
   shifts of posture.
3. **True RMS, per axis.** An LTC1966 on each axis turns vibration into a steady voltage, averaged
   over 187 ms. Parts vary, so a given unit can be anywhere from 165 to 209 ms.
4. **Combine.** See below.
5. **Scale.** Gain sets 1 g RMS to 5.000 V, on a 0.250 V pedestal that marks the box as alive.
6. **Low-pass, 10 Hz.** Smooths the envelope.
7. **Swap marker and output.** A switch puts 0.125 V on the output during a battery swap. The
   signal then leaves through 100 Ω, with clamp diodes against static discharge.

### Why not just add the axes?

The true size of a vibration is √(X² + Y² + Z²). That is awkward to build from analog parts, and
the obvious shortcut is poor: adding the three values makes the same shake read up to 1.73 times
larger depending on its direction.

wl-xtilt uses a better approximation that costs a few op-amps:

```
0.544 × (largest of X, Y, Z)  +  0.385 × (X + Y + Z)
```

It stays within ±7.4 % of the true value in every direction.

### Why no microcontroller?

It removes firmware, and it removes a digital clock from beside a neural recording. The cost is
that the resting level drifts a little with temperature. That was accepted, and it will be
measured on the first unit.

## The power path

![Power path from the battery to the sensor, with the swap marker below](media/diagram-power.svg)

- **The battery** is a Sony NP-F camera pack, on a plate at the side of the box. Packs are charged
  elsewhere: the box has no charger and no USB port, so it cannot be tied to mains through one.
- **The ideal diode** lets current in but not back out, so the plate's contacts do not stay live
  when a pack is removed while the box is on.
- **The backup bank,** four supercapacitors in series (0.25 F), carries the box through a swap. It is
  sized for 15 seconds from the one-bar warning.
- **The regulator** is linear, so it adds no switching noise.
- **The swap marker** watches the pack side. When a pack leaves, the output goes to 0.125 V within
  about 60 ms, and it stays there for about 2 seconds after a new pack arrives. That hides the
  knock of seating it.

If a swap outlasts the backup bank, the marker switches off before the supply fails. A box that
ran out therefore reads as dead, not as swapping. That is simulated for the first minute only. Later,
as the last voltage drains away, the output may rise to about 0.13 V again.

## The mechanics

An accelerometer reports the motion of whatever it is fixed to. If the mount flexes, the box
measures its own wobble. The sensor therefore sits **directly above one of the four mounting
bolts**.

![Section through the sensor, board, boss and mounting bolt](media/diagram-load-path.svg)

- Motion travels from the bracket through a short column of resin and the board to the sensor.
  The rest of the box can flex without affecting it.
- The screw comes from the chair side and grips a brass insert at the top of that column.
- A spring plunger in the lid presses the board onto the column beside the sensor, so it cannot
  rattle. Three softer ones hold the other corners, and [six screws](building.md#the-lids-screws)
  hold the lid.
- The target is a first resonance above about 500 Hz, to be checked with a tap test.

The resin does not block interference, so the inside is lined with copper foil, joined to the
circuit's ground at one point only. The foil stays clear of the four bolts: touching them would
ground the box to the chair.

## Limits accepted on purpose

| Limit | Why |
|---|---|
| No warning when the box is off or flat | Found from the recording afterwards, and by the TEST check before |
| Resting level drifts with temperature | The price of having no microcontroller |
| Direction error of ±7.4 % | A more exact circuit gained little |
| No raw waveform or direction | One simple channel was the goal |
| Backup time shrinks with age | About 13 s instead of 15 s, and 7 s in the worst case; to be timed on the first unit |
