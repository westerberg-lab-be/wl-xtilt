"""Where each part's silkscreen reference goes -- the silkscreen pass of fab-prep Task 3.

Board.place() puts every Reference 0.8 mm above the part's courtyard. On a board packed by
shelf_fill(), 1.2 mm between courtyards, that lands most labels on the next row's pads or its
outline: the board's own DRC read 194 silk_overlap and 110 silk_over_copper items, and the
JLCPCB DFM check 199 silk-to-pad findings, all of them a reference (Task 2 report, Sec.5).

This module reads a rendered board and picks, for each footprint, a label position that
clears every pad, every hole, every footprint's silkscreen and every label already placed,
by at least the fab's pad-to-silkscreen gap plus a margin. It moves text only: no copper and
no part moves, so the route does not change. A part with no clear place is returned as None
and its reference is written hidden; gen_tilt_pcb.py prints the list.

The label box is the ink of KiCad's stroke font at `size` with stroke `stroke`, taken
conservatively: each character as wide as the text is high (KiCad 10.0.5's widest reference
glyphs, `W` and `M`, are 0.94 and 1.06 x height; digits and the other capitals 0.84 to 0.90),
and 0.55 x height plus half the stroke above and below the anchor. DRC measures the real
strokes, so the box only ever errs on the safe side; kicad-cli's DRC is what is asserted
(tests/test_placement.py).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from kicad_pcb import _child_tag, _find_balanced, _split_children, place_point

#: Clearance from a label's ink to any pad's copper or to another silkscreen item, mm:
#: the fabs' pad-to-silkscreen 0.15 (JLCPCB, hardware/tilt/fab/fab-dfm.kicad_dru; PCBWay
#: publishes none) plus 0.05.
LABEL_CLEARANCE = 0.20
#: From a label's ink to a hole's wall, mm.
HOLE_CLEARANCE = 0.30
#: From a label's ink to the board outline, mm: the DFM check's routed-edge 0.25 plus 0.25.
EDGE_CLEARANCE = 0.50
#: Candidate positions are tried on this grid, mm.
STEP = 0.05
#: The farthest a label's ink may stand from its own part's courtyard, mm.
MAX_REACH = 1.0

_AT = re.compile(r"\(at\s+(-?[\d.]+)\s+(-?[\d.]+)(?:\s+(-?[\d.]+))?\)")
_SIZE = re.compile(r"\(size\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
_DRILL = re.compile(r"\(drill\s+(?:oval\s+)?(-?[\d.]+)")
_REF = re.compile(r'\(property\s+"Reference"\s+"([^"]*)"')
_PT = re.compile(r"\((start|mid|end|center|xy)\s+(-?[\d.]+)\s+(-?[\d.]+)\)")
_WIDTH = re.compile(r"\(width\s+(-?[\d.]+)\)")


def label_half(text: str, size: float, stroke: float) -> tuple[float, float]:
    """(half width, half height) of a horizontal label's ink box -- see the module docstring."""
    return len(text) * size / 2 + stroke / 2, 0.55 * size + stroke / 2


@dataclass
class Part:
    ref: str
    lib_id: str
    courtyard: tuple[float, float, float, float]
    pads: list[tuple[float, float, float, float]] = field(default_factory=list)


@dataclass
class Geometry:
    parts: dict[str, Part]
    pads: list[tuple[float, float, float, float, str]]        # box, owner
    holes: list[tuple[float, float, float]]                   # x, y, radius
    silk: list[tuple[float, float, float, float, float]]      # segment, half width
    silk_fill: list[tuple[float, float, float, float]]        # filled shapes' boxes
    outline: tuple[float, float, float, float]


def _arc_points(cx, cy, r, a0, a1, n=24):
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n))
            for k in range(n + 1)]


def read_geometry(board_text: str, courtyards: dict[str, tuple[float, float, float, float]],
                  outline: tuple[float, float, float, float]) -> Geometry:
    """Pads, holes and footprint silkscreen of a board as Board.render() writes it, in board
    coordinates. `courtyards` is each part's placed courtyard box (gen_tilt_pcb.real_bbox()).
    Pad and silk angles are multiples of 90 on this board; anything else is refused."""
    parts: dict[str, Part] = {}
    pads, holes, silk, silk_fill = [], [], [], []
    i = 0
    while (i := board_text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(board_text, i + 1)
        i += 1
        lib_id = re.match(r'\(footprint "([^"]+)"', block).group(1)
        ref = _REF.search(block).group(1)
        kids = _split_children(block)
        at = next(c for c in kids if c.startswith("(at "))
        fx, fy, frot = _AT.match(at).groups()
        fx, fy, frot = float(fx), float(fy), float(frot or 0)
        part = Part(ref, lib_id, courtyards[ref])
        parts[ref] = part

        def tr(lx, ly):
            return place_point(fx, fy, frot, lx, ly)
        for c in kids:
            tag = _child_tag(c)
            if tag == "pad":
                ptype = re.match(r'\(pad\s+"[^"]*"\s+(\w+)', c).group(1)
                px, py, pang = _AT.search(c).groups()
                w, h = (float(v) for v in _SIZE.search(c).groups())
                pang = float(pang or 0)
                assert pang % 90 == 0, f"{ref}: pad angle {pang}"
                if pang % 180 == 90:
                    w, h = h, w
                ax, ay = tr(float(px), float(py))
                dm = _DRILL.search(c)
                if dm:
                    holes.append((ax, ay, float(dm.group(1)) / 2))
                if ptype == "np_thru_hole" and dm and max(w, h) <= float(dm.group(1)) + 1e-9:
                    continue  # no copper: the hole above is all of it
                layers = re.search(r"\(layers([^)]*)\)", c).group(1)
                if "F.Cu" not in layers and "*.Cu" not in layers and "F.Mask" not in layers:
                    continue
                box = (ax - w / 2, ay - h / 2, ax + w / 2, ay + h / 2)
                pads.append((*box, ref))
                part.pads.append(box)
            elif tag in ("fp_line", "fp_rect", "fp_circle", "fp_arc", "fp_poly") \
                    and '"F.SilkS"' in c:
                hw = float(_WIDTH.search(c).group(1)) / 2
                pts = {k: (float(x), float(y)) for k, x, y in _PT.findall(c) if k != "xy"}
                if tag == "fp_line":
                    poly = [tr(*pts["start"]), tr(*pts["end"])]
                elif tag == "fp_rect":
                    (x0, y0), (x1, y1) = pts["start"], pts["end"]
                    poly = [tr(x0, y0), tr(x1, y0), tr(x1, y1), tr(x0, y1), tr(x0, y0)]
                elif tag == "fp_circle":
                    (cx, cy), (ex, ey) = pts["center"], pts["end"]
                    poly = [tr(x, y) for x, y in
                            _arc_points(cx, cy, math.dist((cx, cy), (ex, ey)), 0, 2 * math.pi, 48)]
                elif tag == "fp_arc":
                    poly = [tr(x, y) for x, y in _arc_through(pts["start"], pts["mid"], pts["end"])]
                else:
                    xy = [(float(x), float(y)) for k, x, y in _PT.findall(c) if k == "xy"]
                    poly = [tr(x, y) for x, y in xy] + [tr(*xy[0])]
                for (x1, y1), (x2, y2) in zip(poly, poly[1:]):
                    silk.append((x1, y1, x2, y2, hw))
                if re.search(r"\(fill\s+(yes|solid)\)", c):
                    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
                    silk_fill.append((min(xs), min(ys), max(xs), max(ys)))
    return Geometry(parts, pads, holes, silk, silk_fill, outline)


def _arc_through(p0, p1, p2):
    (ax, ay), (bx, by), (cx, cy) = p0, p1, p2
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay)
          + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx)
          + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.dist((ux, uy), p0)
    a0, am, a1 = (math.atan2(p[1] - uy, p[0] - ux) for p in (p0, p1, p2))

    def ccw(a, b):
        return (b - a) % (2 * math.pi)
    if ccw(a0, am) <= ccw(a0, a1):
        return _arc_points(ux, uy, r, a0, a0 + ccw(a0, a1))
    return _arc_points(ux, uy, r, a0, a0 - ccw(a1, a0))


def _box_gap(a, b) -> float:
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def _overlaps(a, b) -> bool:
    """Do two boxes share area (touching edges do not count)?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _seg_box_gap(x1, y1, x2, y2, b) -> float:
    """Distance from segment to axis-aligned box (0 if they meet)."""
    bx0, by0, bx1, by1 = b
    # Liang-Barsky clip: does the segment enter the box?
    t0, t1, dx, dy = 0.0, 1.0, x2 - x1, y2 - y1
    for p, q in ((-dx, x1 - bx0), (dx, bx1 - x1), (-dy, y1 - by0), (dy, by1 - y1)):
        if p == 0:
            if q < 0:
                break
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    else:
        if t0 <= t1:
            return 0.0

    def pt_box(x, y):
        return math.hypot(max(bx0 - x, 0.0, x - bx1), max(by0 - y, 0.0, y - by1))

    def pt_seg(px, py):
        L = dx * dx + dy * dy
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
        return math.hypot(x1 + t * dx - px, y1 + t * dy - py)
    return min(pt_box(x1, y1), pt_box(x2, y2),
               *(pt_seg(cx, cy) for cx in (bx0, bx1) for cy in (by0, by1)))


class _Grid:
    """Bucketed obstacles, so a candidate is tested only against its neighbours."""
    CELL = 2.0

    def __init__(self):
        self.cells: dict[tuple[int, int], list] = {}

    def add(self, box, item):
        c = self.CELL
        for gx in range(int(box[0] // c), int(box[2] // c) + 1):
            for gy in range(int(box[1] // c), int(box[3] // c) + 1):
                self.cells.setdefault((gx, gy), []).append(item)

    def near(self, box):
        c, seen = self.CELL, set()
        for gx in range(int(box[0] // c), int(box[2] // c) + 1):
            for gy in range(int(box[1] // c), int(box[3] // c) + 1):
                for it in self.cells.get((gx, gy), ()):
                    if id(it) not in seen:
                        seen.add(id(it))
                        yield it


def place_labels(geo: Geometry, size: float, stroke: float, order: list[str] | None = None
                 ) -> dict[str, tuple[float, float, float] | None]:
    """{ref: (x, y, angle) or None}. Greedy, in `order` (default: parts with the least room
    first -- the smallest courtyards -- then by position). For each part, candidate anchors
    round its courtyard are ranked by how far the label's ink stands from the courtyard, then
    by how far its centre sits from the courtyard's middle along that side (so a label stays
    centred on its own part where it can), horizontal before vertical; the first that clears
    everything is taken.

    A label is also kept OFF every other part's body -- its courtyard shrunk by 0.25 mm, the
    stock libraries' courtyard margin -- and must be nearer its own courtyard than any other,
    so that it reads as its own part's label and not a neighbour's."""
    grid = _Grid()
    for x0, y0, x1, y1, owner in geo.pads:
        item = ("box", (x0, y0, x1, y1), LABEL_CLEARANCE)
        grid.add(item[1], item)
    for hx, hy, r in geo.holes:
        item = ("box", (hx - r, hy - r, hx + r, hy + r), HOLE_CLEARANCE)
        grid.add(item[1], item)
    for x1, y1, x2, y2, hw in geo.silk:
        item = ("seg", (x1, y1, x2, y2), LABEL_CLEARANCE + hw)
        grid.add((min(x1, x2) - hw, min(y1, y2) - hw, max(x1, x2) + hw, max(y1, y2) + hw), item)
    for b in geo.silk_fill:
        item = ("box", b, LABEL_CLEARANCE)
        grid.add(b, item)
    bodies = _Grid()
    for p in geo.parts.values():
        cx0, cy0, cx1, cy1 = p.courtyard
        body = (cx0 + 0.25, cy0 + 0.25, cx1 - 0.25, cy1 - 0.25)
        bodies.add(p.courtyard, ("part", p.ref, p.courtyard, body))

    ox0, oy0, ox1, oy1 = geo.outline
    inner = (ox0 + EDGE_CLEARANCE, oy0 + EDGE_CLEARANCE, ox1 - EDGE_CLEARANCE, oy1 - EDGE_CLEARANCE)

    def clear(box, ref) -> bool:
        if not (inner[0] <= box[0] and inner[1] <= box[1] and box[2] <= inner[2] and box[3] <= inner[3]):
            return False
        for kind, g, need in grid.near((box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1)):
            d = _box_gap(box, g) if kind == "box" else _seg_box_gap(*g, box)
            if d < need:
                return False
        own = _box_gap(box, geo.parts[ref].courtyard)
        for _k, other, crt, body in bodies.near((box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3)):
            if other == ref:
                continue
            if body[0] < body[2] and body[1] < body[3] and _overlaps(box, body):
                return False
            if _box_gap(box, crt) < own + 1e-9 and own > 0:
                return False
        return True

    if order is None:
        order = sorted(geo.parts, key=lambda r: (
            (geo.parts[r].courtyard[2] - geo.parts[r].courtyard[0])
            * (geo.parts[r].courtyard[3] - geo.parts[r].courtyard[1]),
            geo.parts[r].courtyard[1], geo.parts[r].courtyard[0], r))

    out: dict[str, tuple[float, float, float] | None] = {}
    for ref in order:
        p = geo.parts[ref]
        x0, y0, x1, y1 = p.courtyard
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        hw0, hh0 = label_half(ref, size, stroke)
        cands = []
        for ang, hw, hh, pen in ((0, hw0, hh0, 0.0), (90, hh0, hw0, 0.35)):
            n_out = int(round(MAX_REACH / STEP))
            # inward too: a label may overlap its own courtyard's margin, never its own pads
            n_in = int(round(min(1.0, (y1 - y0) / 2, (x1 - x0) / 2) / STEP))
            for k in range(-n_in, n_out + 1):
                g = k * STEP
                span_x = int(round(((x1 - x0) / 2 + hw) / STEP))
                span_y = int(round(((y1 - y0) / 2 + hh) / STEP))
                for j in range(-span_x, span_x + 1):
                    sx = mx + j * STEP
                    for cy, side in ((y0 - g - hh, 0.0), (y1 + g + hh, 0.1)):
                        cands.append((max(g, 0) + pen + side + 0.6 * abs(j * STEP)
                                      + (0.5 * -g if g < 0 else 0), sx, cy, ang, hw, hh))
                for j in range(-span_y, span_y + 1):
                    sy = my + j * STEP
                    for cx, side in ((x1 + g + hw, 0.2), (x0 - g - hw, 0.3)):
                        cands.append((max(g, 0) + pen + side + 0.6 * abs(j * STEP)
                                      + (0.5 * -g if g < 0 else 0), cx, sy, ang, hw, hh))
        cands.sort(key=lambda c: (round(c[0], 6), round(c[1], 4), round(c[2], 4), c[3]))
        choice = None
        for _s, cx, cy, ang, hw, hh in cands:
            box = (cx - hw, cy - hh, cx + hw, cy + hh)
            if clear(box, ref):
                choice = (round(cx, 4), round(cy, 4), ang, box)
                break
        if choice is None:
            out[ref] = None
            continue
        cx, cy, ang, box = choice
        out[ref] = (cx, cy, ang)
        item = ("box", box, LABEL_CLEARANCE)
        grid.add(box, item)
    return out
