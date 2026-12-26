# User guide

> [!NOTE]
> No unit has been built yet, so these instructions come from the design. Timings and voltages
> are calculated or simulated, not measured.

![Top view with the controls labelled](media/device-panel.webp)

## Before a session

1. **Check the battery is on its plate** and the BNC cable runs to the sensor hub.
2. **Slide the power switch to ON.** It sits below the lid, so use a fingernail or a pen. ON is
   toward the engraved mark, away from the battery. Do this
   before the session: the output swings for a second or two while the circuit settles.
3. **Hold TEST and look for green.** At least one bar must light. No light means the box is off
   or the battery is flat, so stop and fix that first.

The panel has no "on" light, because a lit LED could distract an animal doing a visual task.
**Pressing TEST is the only check at the box.**

> [!WARNING]
> **Nothing warns you during a session** if the box is off or its battery dies. A comparator sees
> 0 V as a still chair, so the task keeps running without its motion gate.

## Swapping the battery

| Bars while TEST is held | Battery voltage | Do |
|---|---|---|
| 3 | above 7.72 V | nothing |
| 2 | above 7.34 V | nothing |
| 1 | above 6.98 V | **swap it, between trials** |
| 0 | below 6.98 V, or off | check the switch, then swap at once; the backup may not last 15 s |

1. Leave the switch **ON**.
2. Take the old pack off and put a charged one on. The box is designed to run for 15 seconds
   without a pack, but **be quicker than that**: with aged backup capacitors the calculated time
   is about 13 seconds, and as little as 7 in the worst case.
3. The recording shows 0.125 V during the swap and for about 2 seconds after it.

If the swap took too long, the output drops to 0 V. After more than a minute without a pack it may
drift up again to about 0.13 V as the circuit dies, which looks like a swap but is not one. Treat the next few seconds as unsettled, as
after switching on.

> [!CAUTION]
> **Use only NP-F packs that have no USB port or other socket.** The battery's negative side is
> the signal ground, and the sensor hub shares it, so this goes for the hub's packs too. A cable plugged into a pack on the box can tie the recording to mains earth.

## Reading the data

| Recorded voltage | Meaning |
|---|---|
| −4.90 V or lower | The hub could not measure. This says nothing about wl-xtilt |
| about 0 V | wl-xtilt was off, flat or unplugged |
| about 0.125 V (±0.025 V) | Battery swap; the box is alive but not reporting motion. If it starts more than a minute after the pack left, the box was dying |
| 0.250 V and up | A live reading |
| 5.000 V | Full scale; the real motion was at least this large |

A still chair is expected to read slightly above 0.250 V, about 0.259 V, because the sensor's own
noise counts as a little motion. On the 0.25 g setting it is about 0.288 V.

### In Python

```python
from wl_xtilt.convert import Calibration, device_live, saturated, volts_to_g

g = volts_to_g(samples)            # g RMS; NaN where the box was off or swapping

unit = Calibration(pedestal_v=0.251, full_scale_v=4.98, full_scale_g=1.0)
g = volts_to_g(samples, unit)      # with one box's own calibration

gentle = Calibration(full_scale_g=0.25)
g = volts_to_g(samples, gentle)    # a box set to 0.25 g full scale
```

- `volts_to_g` returns NaN for a swap, for a dead box and for −5 V. To tell them apart, check the
  voltage against the table above.
- **A box set to 0.25 g needs `full_scale_g=0.25`.** With the default, readings come out four times
  too large.
- `saturated(volts)` is true only at 5.000 V or above. The path to the recording may lose a few
  millivolts, so also treat readings above about 4.99 V as full scale.
- The reading depends slightly on direction, by up to ±7.4 %. `ISOTROPY_UNCERTAINTY` carries that
  figure.

### What the signal is not

- **Not raw acceleration.** It is an envelope averaged over 187 ms. You cannot recover the
  waveform, the direction or the sign.
- **Not posture or tilt.** Everything slower than about 2 Hz is filtered out, gravity included.
- **Not the animal.** The box feels only what the chair passes on.

## Mounting

- **Mount it so the battery slides on downward,** and gravity holds it there. Never mount it so the
  pack could drop off.
- **There is no alignment step.** The box reports total motion, so its angle does not change the
  reading.
- **Screw it hard against a rigid part of the chair.** No foam, tape, rubber or long brackets: on
  a soft mount the box measures its own wobble.
- **Keep it below 50 °C,** and never hot-wash it. The plastic pins that hold the board are not rated
  for more.
- **Keep the lid side reachable,** and keep the box, its battery and its cable out of the animal's
  reach.
- **Do not add a ground strap** or a second receiver on a BNC tee. The box must float, and only a
  1 MΩ load has been checked.

## If something looks wrong

| You see | Likely cause | Try |
|---|---|---|
| No bars when TEST is held | Off, or flat battery | Check the switch, then swap the pack |
| 0 V, but bars light | Cable or hub | Reseat the BNC at both ends |
| 0.125 V that does not end | Pack not seated | Push the pack home; check the lead |
| −5 V | The hub or its fiber | Check the hub; wl-xtilt may be fine |
| Resting level well above 0.26 V (0.29 V at the 0.25 g setting) | Vibration, or leakage on the board | Compare on a heavy, still surface |
| Readings differ after remounting | Loose or soft mount | Tighten all four screws |
