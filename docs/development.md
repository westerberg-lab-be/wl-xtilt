# Development

The board, the box, the pictures and the fabrication files are all generated. **Change the
generator, never its output.**

## Set up

```bash
git clone https://github.com/westerberg-lab-be/wl-xtilt.git
cd wl-xtilt
pip install -e ".[dev]"
```

| Tool | Needed for |
|---|---|
| Python 3.13 or later | Everything |
| KiCad 10.0.5 | The board. Fabrication files are compared byte for byte with this version |
| ngspice | Simulation tests; they are skipped without it |
| Blender 4.5, fontTools, Pillow, librsvg, and a `wl-style` checkout | Redrawing the pictures only |

## Test

```bash
python3 -m pytest -q
```

The tests check that the schematic, board, box, parts list, fabrication files and documents agree
with one another. They cannot show that a real unit works.

## Regenerate

### Pictures and 3D model

```bash
PYTHONPATH=. python3 enclosure/gen_assembly.py --parts /tmp/tilt-parts
blender -b -P enclosure/render_assembly.py -- /tmp/tilt-parts
PYTHONPATH=.:hardware/gen python3 docs/figures/gen_diagrams.py --callouts
```

The first command collects the parts, the second renders them and writes `model/`, and the third
draws the diagrams and labels. Leave out `--callouts` to redraw only the diagrams, without Blender.

### The box

```bash
PYTHONPATH=. python3 enclosure/gen_enclosure.py
```

### The board

> [!WARNING]
> Regenerating the top schematic sheet gives it a new identity and silently disconnects the other
> four. Always regenerate all of them together, in the order the hardware guide gives.

The order for the schematic sheets is under
[gotchas](../hardware/README.md#gotchas-found-the-hard-way) in the hardware guide, and the board and
fabrication steps are under [regenerating](../hardware/README.md#regenerating). Read both first. KiCad's tools can rewrite
`tilt.kicad_pro`; restore it with git before you commit.

### Fabrication files

```bash
python3 hardware/gen/export_fab.py
```

## Rules that keep the design safe

- **A change to a circuit or a part needs the owner's approval,** and it reopens the
  [design review](../hardware/tilt/design-review.md).
- **Say where a number comes from:** calculated, simulated, from a data sheet, or measured.
  Nothing has been measured yet.
- **Shared coordinates live in one place,** `wl_xtilt/geometry.py`. The mounting bolt under the
  sensor depends on it.
- **Update `wl.yaml`** when the tools or the project's status change, and run `wl-check`.
