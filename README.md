![wl-xtilt: a small printed box with a battery on its side](docs/media/banner.webp)

# wl-xtilt

**A battery-powered box that bolts to a primate recording chair and reports how much the chair is
shaking, as one analog voltage.**

[![Manifest](https://github.com/westerberg-lab-be/wl-xtilt/actions/workflows/manifest.yml/badge.svg)](https://github.com/westerberg-lab-be/wl-xtilt/actions/workflows/manifest.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-030711)](LICENSE)

> [!IMPORTANT]
> **Designed, not built.** The circuit board and its fabrication files are finished, and the
> design review was signed on 23 December 2026. The first boards are planned for January 2027. The
> printed box still [needs a way to fasten its lid](docs/building.md#open-the-lid-has-no-fasteners).
> Every figure on this page is calculated, simulated or taken from a data sheet. **None has
> been measured on a real unit.**

## Why it exists

In a neurophysiology session, an animal that moves its chair also moves the recording equipment.
wl-xtilt gives that motion its own channel, for two uses:

- **In the recording:** you can check afterwards whether movement explains a result.
- **In the task:** a comparator on the same signal can hold the task while the animal is shaking.

It adds as little as it can to the rig. It has no microcontroller, no firmware and no clock, and
it runs on a camera battery with no connection to mains power.

![System diagram: wl-xtilt sends 0 to 5 V over coax to the wl-xmultitap hub, which sends it over fiber to wl-sync, for recording and for a task gate](docs/media/diagram-system.svg)

## At a glance

| | |
|---|---|
| **Measures** | Chair vibration above 2 Hz, all three axes combined into one RMS value |
| **Output** | 0–5 V on a BNC: `V = 0.250 + 4.750 × (a / 1 g)` |
| **Full scale** | 1.0 g RMS, or 0.25 g by an internal jumper |
| **Response** | 187 ms averaging, then a 10 Hz low-pass |
| **Direction error** | ±7.4 %, whichever way the chair shakes |
| **Battery** | Sony NP-F camera pack, swappable while it runs |
| **Runtime** | About 9 days on a 2200 mAh pack, at the 10 mA design load |
| **Board** | 96 × 66 mm, four layers, analog parts only |
| **Box** | Printed in Rigid 4000 resin on a Formlabs Form 4B |

The full electrical contract is in the [interface note](docs/interface-note.md).

## Reading the output

A still chair reads 0.250 V, never 0 V. That way the recording itself shows whether the box was
on, and marks every battery swap.

![Output levels: 5 V full scale, 0.250 V still, 0.125 V battery swap, 0 V not alive, minus 5 V not measured by the hub](docs/media/diagram-output-levels.svg)

The included Python package turns volts back into acceleration:

```python
from wl_xtilt.convert import device_live, volts_to_g

volts_to_g(2.625)                # 0.5   (g RMS)
volts_to_g([0.250, 0.125, 0.0])  # [0.0, nan, nan]   still, battery swap, off
device_live(0.0)                 # False
```

```bash
pip install git+https://github.com/westerberg-lab-be/wl-xtilt.git
```

## Inside

| The parts | The circuit board |
|---|---|
| ![Exploded view with labels: lid, circuit board, base, brass inserts, battery plate, battery](docs/media/device-exploded.webp) | ![Circuit board with labels: output, accelerometer, TEST button, gain trim, backup bank, battery input](docs/media/device-board.webp) |

**[Open the 3D model](model/wl-xtilt.stl)** to turn it around in your browser. A color version and
notes on what is simplified are in [`model/`](model/README.md).

## Documentation

| If you want to… | Read |
|---|---|
| use the box in a session, or read its data | [User guide](docs/user-guide.md) |
| understand the circuit and the mechanics | [How it works](docs/how-it-works.md) |
| order, print, assemble and calibrate one | [Building one](docs/building.md) |
| change the design or regenerate its files | [Development](docs/development.md) |
| connect something to its output | [Interface note](docs/interface-note.md) |
| find everything else | [Documentation index](docs/README.md) |

## Repository layout

| Path | Contents |
|---|---|
| [`hardware/`](hardware/README.md) | KiCad board, the Python that generates it, simulations and fabrication files |
| [`enclosure/`](enclosure/README.md) | The printed box, generated from Python |
| [`model/`](model/README.md) | 3D model of the complete device |
| `wl_xtilt/` | Python package: volts to g, and the shared geometry |
| [`docs/`](docs/README.md) | Guides, design specs and diagrams |
| `tests/` | Checks that the board, box, parts list and documents agree |

## About

wl-xtilt is made by the Westerberg Lab and released under the [Apache 2.0 license](LICENSE). It
was called `wl-shook` until 23 December 2026, so older documents use that name.
