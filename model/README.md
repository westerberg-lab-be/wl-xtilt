# 3D model

| File | Use |
|---|---|
| [`wl-xtilt.stl`](wl-xtilt.stl) | Click it: GitHub shows it in 3D. One color, in millimeters |
| [`wl-xtilt.glb`](wl-xtilt.glb) | The same device in color, for any glTF viewer, Blender or slides |

These are for looking at, **not for printing or measuring**. Small parts are simplified. To print
the box, generate its files as described in [Building one](../docs/building.md#2-print-the-box).
For CAD work, make a full STEP assembly (about 28 MB):

```bash
PYTHONPATH=. python3 enclosure/gen_assembly.py --step wl-xtilt.step
```

## Where each part comes from

| Part | Source |
|---|---|
| Base and lid | The enclosure generator's own solids |
| Circuit board and its parts | KiCad's export of the real board |
| BNC connector | Drawn here: the maker's height, a generic shape |
| Backup capacitors | Drawn here at their real size; KiCad's stock model is too short |
| Battery plate | A slab with the published size and holes; no drawing is published |
| Battery | A block the size of an NP-F550. The box is designed for packs up to NP-F970 size; that fit is unconfirmed |
| Battery lead, light pipes | Illustrative |

The copper foil lining and the chair screws are left out.
