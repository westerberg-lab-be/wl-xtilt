"""The whole device as one 3D model: printed box, real board, battery plate and pack.

    PYTHONPATH=. python3 enclosure/gen_assembly.py --parts DIR     # what the renderer needs
    PYTHONPATH=. python3 enclosure/gen_assembly.py --step FILE     # one 28 MB STEP assembly

Nothing here is a second copy of the design. The base and lid are `gen_enclosure`'s own
solids, the board is KiCad's own 3D export of the committed `tilt.kicad_pcb`, and every
position comes from `wl_xtilt.geometry` or is read off that board. `--parts` writes one STL
per part and the board as a GLB with its copper, mask and silkscreen; `render_assembly.py`
(Blender) turns those into the pictures in `docs/media/` and the committed `model/`.

What is NOT the real part's drawing, and is labelled so in model/README.md:

- The BNC. KiCad ships no model for it. Its height is Amphenol 112404's own (13.70 mm); its
  shape is a plain BNC jack.
- The holdover cells. KiCad's stock can is 8 mm tall and the real one stands 15.5 mm, so the
  four cans are drawn here from PART_HEIGHTS_MM and BANK_CELL_D_MAX_MM.
- The battery plate. Adafruit publishes outline, thickness and hole spacing but no drawing,
  so it is a plain slab with those dimensions.
- The pack. An NP-F550-size block. The box also takes packs up to 60 mm deep.
- The pack lead, and the three light pipes (no part is chosen for them).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from build123d import (Align, Axis, Box, Color, Compound, Cylinder, Pos, Rot, Spline, Vector,
                       Plane, Circle, export_step, export_stl, fillet, import_step, sweep)

from enclosure import gen_enclosure as enc
from wl_xtilt.geometry import BOARD_THICKNESS_MM, BOLT_XY_MM, WALL_MM

ROOT = Path(__file__).parents[1]

#: Heights above the chair face, millimetres.
BOARD_Z = WALL_MM + enc.BOSS_H_MM
BOARD_TOP_Z = BOARD_Z + BOARD_THICKNESS_MM
LID_Z = WALL_MM + enc.INNER_H_MM

BNC = "Connector_Coaxial:BNC_TEConnectivity_1478204_Vertical"
#: NP-F550 class pack, L x W x H off the plate, millimetres: the PATONA 1052 on the order
#: list is this size class. Illustrative; the design envelope is PACK_ENVELOPE_MAX_MM.
PACK_MM = (70.8, 38.4, 20.5)
#: Tappex 002M2 insert length, millimetres (enclosure/README.md, "The bolted joint, resolved").
INSERT_L_MM = 3.10

NAVY, INK, SLATE = Color("#030711"), Color("#16202E"), Color("#6F809A")
RESIN, BRASS, STEEL = Color("#C9CDD3"), Color("#C2A25A"), Color("#B9BEC6")

BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)


def _refs_except(footprint_id: str) -> list[str]:
    """Every reference on the board except those on `footprint_id`."""
    text = enc.BOARD_PATH.read_text()
    out = []
    for block in re.split(r'\n\t(?=\(footprint ")', text)[1:]:
        fp = re.match(r'\(footprint "([^"]+)"', block).group(1)
        ref = re.search(r'\(property "Reference" "([^"]+)"', block).group(1)
        if fp != footprint_id:
            out.append(ref)
    return out


def _export_board(kind: str, out: Path, *extra: str) -> None:
    subprocess.run(
        ["kicad-cli", "pcb", "export", kind, "-f", "--subst-models",
         "--user-origin", "0x0mm", *extra,
         "--component-filter", ",".join(_refs_except(enc.BANK_CELL_FOOTPRINT)),
         "-o", str(out), str(enc.BOARD_PATH)],
        check=True, capture_output=True)


def board() -> Compound:
    """KiCad's 3D export of the committed board, moved into the enclosure's frame."""
    with tempfile.TemporaryDirectory() as tmp:
        step = Path(tmp) / "board.step"
        _export_board("step", step)
        part = import_step(step)
    ox, oy = enc.board_to_part(0.0, 0.0)
    # KiCad puts board (x, y) at (x, -y) with the board's bottom face at z = 0.
    return Pos(ox, oy, BOARD_Z) * part


def bnc():
    """A plain BNC jack to Amphenol 112404's height: base, barrel, two bayonet lugs."""
    h = enc.PART_HEIGHTS_MM[BNC][0]
    (x, y), = [enc.board_to_part(*p) for p in enc.board_xy_all(BNC, 1)]
    shell = Cylinder(7.0, 2.6, align=BOTTOM) + Cylinder(4.8, h, align=BOTTOM)
    shell -= Pos(0, 0, h - 8.6) * Cylinder(4.1, 9.0, align=BOTTOM)
    shell += Pos(0, 0, h - 4.8) * Rot(90, 0, 0) * (Cylinder(1.0, 11.2) - Cylinder(1.1, 8.4))
    pin = Pos(0, 0, h - 8.6) * (Cylinder(1.15, 6.2, align=BOTTOM)
                                - Pos(0, 0, 1.0) * Cylinder(0.55, 6.0, align=BOTTOM))
    return Pos(x, y, BOARD_TOP_Z) * shell, Pos(x, y, BOARD_TOP_Z) * pin


def bank_cells() -> list:
    h = enc.PART_HEIGHTS_MM[enc.BANK_CELL_FOOTPRINT][0]
    out = []
    for fx, fy, rot in enc.board_placements(enc.BANK_CELL_FOOTPRINT, enc.BANK_CELL_COUNT):
        x, y = enc.board_to_part(*enc._place_point(fx, fy, rot, *enc.BANK_CELL_CENTRE_LOCAL_MM))
        can = Cylinder(4.0, h - 0.3, align=BOTTOM)
        out.append(Pos(x, y, BOARD_TOP_Z + 0.3) * fillet(can.edges().sort_by(Axis.Z)[-1], 0.7))
    return out


def bushings() -> list:
    """The four press-in M2 inserts, flush with the top of each boss."""
    out = []
    for bx, by in BOLT_XY_MM:
        x, y = enc.board_to_part(bx, by)
        out.append(Pos(x, y, BOARD_Z - INSERT_L_MM)
                   * (Cylinder(enc.BUSHING_D_MM / 2, INSERT_L_MM, align=BOTTOM)
                                               - Cylinder(1.0, INSERT_L_MM, align=BOTTOM)))
    return out


def lid_inserts() -> list:
    """The six inserts under the lid screws' shoulders: the chair bosses' own part."""
    ring = (Cylinder(enc.BUSHING_D_MM / 2, INSERT_L_MM, align=BOTTOM)
            - Cylinder(1.0, INSERT_L_MM, align=BOTTOM))
    return [Pos(x, y, LID_Z - enc.LID_LUG_SHOULDER_MM - INSERT_L_MM) * ring
            for x, y in enc.LID_SCREWS]


def lid_screws() -> list:
    """M2 x 10 socket-head cap screws (ISO 4762 head: 3.8 mm across, 2.0 mm high)."""
    top = LID_Z + enc.LID_TAB_T_MM
    return [Pos(x, y, top) * (Cylinder(1.9, 2.0, align=BOTTOM)
                              - Pos(0, 0, 1.0) * Cylinder(0.85, 2.0, align=BOTTOM))
            + Pos(x, y, top - enc.LID_SCREW_L_MM) * Cylinder(1.0, enc.LID_SCREW_L_MM, align=BOTTOM)
            for x, y in enc.LID_SCREWS]


def plungers() -> list:
    """The four bought spring plungers, bonded into the lid's sockets."""
    return [Pos(0, 0, LID_Z) * p for p in enc.plungers()]


def light_pipes() -> list:
    out = []
    for opening, (bx, by, _) in enc.lid_opening_features():
        if "LED" in opening.footprint_id:
            x, y = enc.board_to_part(bx, by)
            z0 = BOARD_TOP_Z + 1.6
            out.append(Pos(x, y, z0) * Cylinder(1.45, LID_Z + WALL_MM + 0.4 - z0, align=BOTTOM))
    return out


def _wing_outer_x() -> float:
    return enc.CAVITY_MM[0] / 2 + WALL_MM + enc.PLATE_WING_T_MM


def plate():
    """The bought battery plate as a slab with its published outline and hole pattern, with
    a pair of slide rails so it reads as what it is."""
    x0, z = _wing_outer_x(), enc.PLATE_CENTRE_Z_MM
    slab = Pos(x0, 0, z) * Box(6.0, enc.PLATE_L_MM, enc.PLATE_W_MM,
                               align=(Align.MIN, Align.CENTER, Align.CENTER))
    slab = fillet(slab.edges().filter_by(Axis.X), 4.0)
    rail_h = enc.PLATE_T_MM - 6.0
    body = Pos(x0 + 6.0, 0, z) * Box(rail_h, 50.0, 78.0,
                                     align=(Align.MIN, Align.CENTER, Align.CENTER))
    slab += fillet(body.edges().filter_by(Axis.X), 2.5)
    for y, hz in enc.PLATE_HOLES:
        slab -= Pos(x0 - 1, y, hz) * Rot(0, 90, 0) * Cylinder(enc.PLATE_HOLE_D_MM / 2, 9.0,
                                                              align=BOTTOM)
    return slab


def plate_screws() -> list:
    x0 = _wing_outer_x() + 6.0
    return [Pos(x0, y, z) * Rot(0, 90, 0) * (Cylinder(2.75, 2.4, align=BOTTOM)
                                             - Pos(0, 0, 1.0) * Cylinder(1.25, 2.0, align=BOTTOM))
            for y, z in enc.PLATE_HOLES]


def pack():
    l, w, h = PACK_MM
    x0 = _wing_outer_x() + enc.PLATE_T_MM
    body = Pos(x0, 0, enc.PLATE_CENTRE_Z_MM) * Box(
        h, w, l, align=(Align.MIN, Align.CENTER, Align.CENTER))
    return fillet(body.edges(), 1.6)


def lead():
    """The pack lead, from the plate's lower edge round to the saddle in front of J1."""
    jx, jy = enc.board_to_part(*enc.pack_entry_board_xy())
    z = BOARD_TOP_Z + 2.2
    y_wall = -(enc.CAVITY_MM[1] / 2 + WALL_MM)
    wx = _wing_outer_x()
    edge = -enc.PLATE_ENVELOPE_MM / 2                       # round the wing's end
    foot = enc.PLATE_CENTRE_Z_MM - enc.PLATE_W_MM / 2       # up into the plate's lower edge
    pts = [Vector(jx, y_wall + 6.0, z), Vector(jx, y_wall - 11.0, z),
           Vector(jx + 22.0, edge - 7.0, z - 4.0), Vector(wx - 8.0, edge - 7.5, z - 5.0),
           Vector(wx + 9.0, edge + 14.0, foot + 3.0)]
    out = []
    for d in (-0.75, 0.75):        # side by side, splayed so they never cross
        path = Spline(*[p + Vector(d, d, 0) for p in pts], tangents=(Vector(0, -1, 0),
                                                                      Vector(0, 0.5, 1)))
        out.append(sweep(Plane(path @ 0, z_dir=path % 0) * Circle(0.72), path=path))
    return out


def assembly(with_board: bool = True) -> dict[str, tuple[list, Color]]:
    """Every part in place, by name, with its colour."""
    shell, pin = bnc()
    red, black = lead()
    parts = {
        "base": ([enc.build_base()], RESIN),
        "lid": ([Pos(0, 0, LID_Z) * enc.build_lid()], RESIN),
        "bnc": ([shell], STEEL),
        "bnc_pin": ([pin], BRASS),
        "bank": (bank_cells(), INK),
        "bushings": (bushings(), BRASS),
        "lid_inserts": (lid_inserts(), BRASS),
        "lid_screws": (lid_screws(), STEEL),
        "plungers": (plungers(), STEEL),
        "light_pipes": (light_pipes(), Color("#E8ECF1")),
        "plate": ([plate()], INK),
        "plate_screws": (plate_screws(), STEEL),
        "pack": ([pack()], SLATE),
        "lead_pos": ([red], Color("#8A1F1F")),
        "lead_neg": ([black], INK),
    }
    if with_board:
        parts["board"] = ([board()], NAVY)
    return parts


def _compound(name: str, shapes: list, colour: Color) -> Compound:
    c = Compound(children=[s if isinstance(s, Compound) else Compound([s]) for s in shapes])
    c.label = name
    if name != "board":        # the board keeps KiCad's own colours
        c.color = colour
    return c


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--parts", type=Path, help="write one STL per part, and board.glb, here")
    ap.add_argument("--step", type=Path, help="write the whole assembly as one STEP file")
    args = ap.parse_args()
    if not (args.parts or args.step):
        ap.error("give --parts DIR, --step FILE, or both")

    if args.parts:
        args.parts.mkdir(parents=True, exist_ok=True)
        for name, (shapes, colour) in assembly(with_board=False).items():
            export_stl(_compound(name, shapes, colour), str(args.parts / f"{name}.stl"),
                       tolerance=0.03, angular_tolerance=0.2)
        _export_board("glb", args.parts / "board.glb", "--include-tracks", "--include-pads",
                      "--include-zones", "--include-silkscreen", "--include-soldermask")
        print(f"wrote {len(list(args.parts.glob('*.stl')))} parts and board.glb to {args.parts}")
    if args.step:
        whole = Compound(label="wl-xtilt",
                         children=[_compound(n, s, c) for n, (s, c) in assembly().items()])
        export_step(whole, str(args.step))
        bb = whole.bounding_box()
        print(f"wrote {args.step}  {args.step.stat().st_size / 1e6:.1f} MB, "
              f"overall {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm")


if __name__ == "__main__":
    main()
