"""Draw the diagrams in docs/media/ in the lab style.

    PYTHONPATH=.:hardware/gen python3 docs/figures/gen_diagrams.py            # the SVGs
    PYTHONPATH=.:hardware/gen python3 docs/figures/gen_diagrams.py --callouts # + labelled renders

Numbers are read from the design (`npf_budget`, `gen_enclosure`, `wl_xtilt`), not typed, wherever
the design has them. Text is written as outlines, so the lab's typefaces look the same on GitHub
as here; each SVG carries its words again in <title> and <desc> for screen readers. A label that
does not fit its box, runs off the page or overlaps another label stops the script.

Needs fontTools and a checkout of wl-style beside this repository (WL_STYLE overrides the path).
--callouts also needs Pillow, rsvg-convert, and the renders from enclosure/render_assembly.py.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

import npf_budget as nb
from enclosure import gen_enclosure as enc
from wl_xtilt.convert import DEFAULT as CAL
from wl_xtilt.geometry import BOARD_THICKNESS_MM, WALL_MM

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "docs" / "media"
STYLE = Path(os.environ.get("WL_STYLE", Path.home() / "GitHub/wl-style"))

NAVY, MAGENTA, TEAL = "#030711", "#C9187B", "#0A6E6B"
PAPER, INK, QUIET, HAIR = "#FAF8F3", "#16202E", "#55606F", "#8894A6"
SKY, SLATE, WHITE = "#67B2EA", "#6F809A", "#FFFFFF"

FONTS = {
    "sans": "static/IBMPlexSans-Regular.ttf", "semi": "static/IBMPlexSans-SemiBold.ttf",
    "mono": "IBMPlexMono-Regular.ttf", "serif": "static/Newsreader_36pt-Regular.ttf",
    "ital": "static/Newsreader_14pt-Italic.ttf",
}
_cache: dict = {}


def _font(name):
    if name not in _cache:
        f = TTFont(STYLE / "03-type/fonts" / FONTS[name])
        _cache[name] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm)
    return _cache[name]


def text_width(s: str, size: float, font: str) -> float:
    _, gs, cmap, upm = _font(font)
    return sum(gs[cmap[ord(c)]].width for c in s) * size / upm


class Svg:
    def __init__(self, name, w, h, title, desc, ground=PAPER):
        self.name, self.w, self.h, self.boxes, self.out = name, w, h, [], []
        self.glyphs: dict = {}
        self.head = (f'<svg xmlns="http://www.w3.org/2000/svg" '
                     f'xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" '
                     f'width="{w}" height="{h}" role="img">\n<title>{escape(title)}</title>\n'
                     f'<desc>{escape(desc)}</desc>\n')
        if ground:
            self.rect(0, 0, w, h, fill=ground, r=10)

    def add(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1.5, r=6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def path(self, d, stroke=INK, sw=2.0, fill="none", dash=None, join="round"):
        x = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'stroke-linejoin="{join}" stroke-linecap="round"{x}/>')

    def circle(self, x, y, r, fill, stroke="none", sw=0):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"/>')

    def text(self, x, y, s, size=20, font="sans", fill=INK, anchor="start"):
        """`y` is the baseline. Returns the width."""
        _, gs, cmap, upm = _font(font)
        k, w = size / upm, text_width(s, size, font)
        x0 = x - {"start": 0, "middle": w / 2, "end": w}[anchor]
        box = (x0, y - 0.74 * size, x0 + w, y + 0.2 * size)
        assert box[0] >= 4 and box[2] <= self.w - 4 and box[1] >= 2 and box[3] <= self.h - 2, \
            f"{self.name}: {s!r} runs off the page {box}"
        for other, o in self.boxes:
            assert box[2] <= o[0] or o[2] <= box[0] or box[3] <= o[1] or o[3] <= box[1], \
                f"{self.name}: {s!r} overlaps {other!r}"
        self.boxes.append((s, box))
        uses, cx = [], 0
        for c in s:                              # each glyph is drawn once, then reused
            g, gid = gs[cmap[ord(c)]], f"{font}{ord(c):x}"
            if c != " ":
                if gid not in self.glyphs:
                    pen = SVGPathPen(gs, ntos=lambda v: str(round(v)))
                    g.draw(pen)
                    self.glyphs[gid] = pen.getCommands()
                uses.append(f'<use xlink:href="#{gid}" x="{cx:g}"/>')
            cx += g.width
        self.add(f'<g fill="{fill}" transform="translate({x0:.1f} {y:.1f}) '
                 f'scale({k:.5f} {-k:.5f})">{"".join(uses)}</g>')
        return w

    def lines(self, x, y, rows, size=20, font="sans", fill=INK, anchor="start", lead=1.32):
        for i, s in enumerate(rows):
            self.text(x, y + i * size * lead, s, size, font, fill, anchor)

    def arrow(self, pts, stroke=INK, sw=2.2, head=9):
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        n = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        ux, uy = (x1 - x0) / n, (y1 - y0) / n
        bx, by = x1 - ux * head, y1 - uy * head
        body = pts[:-1] + [(bx, by)]
        self.path("M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in body), stroke, sw)
        self.add(f'<path d="M{x1:.1f} {y1:.1f} L{bx - uy * head * .55:.1f} '
                 f'{by + ux * head * .55:.1f} L{bx + uy * head * .55:.1f} '
                 f'{by - ux * head * .55:.1f} Z" fill="{stroke}"/>')

    def block(self, x, y, w, h, title, rows=(), dark=False, size=21, sub=17, mono=False,
              accent=None):
        fill, fg, fg2 = (NAVY, PAPER, "#DCE1E8") if dark else (WHITE, INK, QUIET)
        self.rect(x, y, w, h, fill=fill, stroke=accent or (NAVY if dark else HAIR),
                  sw=2.4 if accent else 1.5)
        rows, titles = list(rows), title if isinstance(title, list) else [title]
        for s, f, z in [(t, "semi", size) for t in titles] + \
                       [(r, "mono" if mono else "sans", sub) for r in rows]:
            assert text_width(s, z, f) <= w - 12, f"{self.name}: {s!r} does not fit its box"
        total = len(titles) * size * 1.2 + len(rows) * sub * 1.32
        assert total <= h - 8, f"{self.name}: {title!r} is too tall for its box"
        cy = y + (h - total) / 2 + size * 0.92
        for t in titles:
            self.text(x + w / 2, cy, t, size, "semi", fg, "middle")
            cy += size * 1.2
        cy += (sub - size) * 0.6
        for r in rows:
            self.text(x + w / 2, cy, r, sub, "mono" if mono else "sans", fg2, "middle")
            cy += sub * 1.32

    def render(self) -> str:
        defs = "".join(f'<path id="{i}" d="{d}"/>' for i, d in self.glyphs.items())
        return f"{self.head}<defs>{defs}</defs>\n" + "\n".join(self.out) + "\n</svg>\n"

    def save(self):
        body = self.render()
        (MEDIA / f"{self.name}.svg").write_text(body)
        print(f"wrote docs/media/{self.name}.svg  {len(body) / 1024:.0f} KB")


# ------------------------------------------------------------------------------- system
def system():
    s = Svg("diagram-system", 1280, 400, "Where wl-xtilt sits in the recording rig",
            "wl-xtilt on the chair sends 0 to 5 volts over coax to wl-xmultitap, the booth's "
            "sensor hub. The hub samples it and sends it over fiber to wl-sync, which turns it "
            "back into a voltage for two uses: the recorded channel, and a comparator that can "
            "hold the task while the chair is shaking.")
    s.rect(24, 62, 634, 262, stroke=HAIR, dash="6 6", r=12)
    s.text(44, 46, "In the booth, on battery power", 19, "ital", QUIET)
    s.block(48, 122, 230, 142, "wl-xtilt", ["bolted to the chair,", "measures its shaking"],
            dark=True, size=26, sub=18)
    s.block(404, 122, 230, 142, "wl-xmultitap", ["sensor hub:", "samples the voltage"],
            size=24, sub=18)
    s.block(756, 122, 210, 142, "wl-sync", ["turns the samples", "back into a voltage"],
            size=24, sub=18)
    s.block(1040, 62, 216, 112, "Recording", ["one analog channel", "beside the neural data"],
            sub=17)
    s.block(1040, 212, 216, 112, "Task gate", ["comparator: holds the", "task during shaking"],
            sub=17)
    s.arrow([(278, 193), (404, 193)], MAGENTA, 3.2, 12)
    s.text(341, 176, "coax", 18, "sans", INK, "middle")
    s.text(341, 220, "0–5 V", 17, "mono", QUIET, "middle")
    s.arrow([(634, 193), (756, 193)])
    s.text(707, 176, "fiber", 18, "sans", INK, "middle")
    s.path("M966 193 H1002", INK, 2.2)
    s.arrow([(1002, 193), (1002, 118), (1040, 118)])
    s.arrow([(1002, 193), (1002, 268), (1040, 268)])
    s.text(640, 366, "wl-xtilt is this repository. The others are the lab's companion devices, "
           "read from their designs.", 18, "ital", QUIET, "middle")
    s.save()


# ------------------------------------------------------------------------- signal chain
def signal_chain():
    s = Svg("diagram-signal-chain", 1280, 470, "Signal chain, from chair motion to one voltage",
            "A three-axis accelerometer feeds three identical channels. Each is high-passed at "
            "2 hertz and converted to its true RMS over 187 milliseconds. The three RMS values "
            "are combined as 0.544 times the largest plus 0.385 times the sum, scaled onto a "
            "0.250 volt pedestal, low-passed at 10 hertz, switched to a 0.125 volt marker during "
            "battery swaps, and buffered to the BNC through 100 ohms.")
    top, rh, gap = 28, 76, 18
    ys = [top + i * (rh + gap) for i in range(3)]
    mid = ys[1] + rh / 2
    full = ys[2] + rh - top
    s.block(24, top, 138, full, ["Accel-", "erometer"], ["ADXL354C", "3 axes, ±2 g"], dark=True,
            size=22, sub=16)
    for y, ax in zip(ys, "XYZ"):
        c = y + rh / 2
        s.arrow([(162, c), (206, c)])
        s.text(182, c - 10, ax, 18, "semi", INK, "middle")
        s.block(206, y, 146, rh, "High-pass", ["2 Hz, 2nd order"], size=19, sub=15)
        s.arrow([(352, c), (384, c)])
        s.block(384, y, 146, rh, "True RMS", ["over 187 ms"], size=19, sub=15)
        s.arrow([(530, c), (562, c)])
    s.block(562, top, 172, full, "Combine", ["0.544 × largest", "+ 0.385 × sum"], size=22, sub=17,
            accent=MAGENTA)
    x, w, h = 758, 134, 112
    stages = [("Scale", ["1 g → 5 V, on a", f"{CAL.pedestal_v:.3f} V pedestal"]),
              ("Low-pass", ["10 Hz, 2-pole"]), ("Swap marker", ["0.125 V while the", "battery is out"])]
    prev = 734
    for name, rows in stages:
        s.arrow([(prev, mid), (x, mid)])
        s.block(x, mid - h / 2, w, h, name, rows, size=19, sub=15)
        prev, x = x + w, x + w + 20
    s.arrow([(prev, mid), (1256, mid)], MAGENTA, 3.2, 12)
    s.text(1256, mid - 16, "BNC", 18, "semi", INK, "end")
    s.text(1256, mid + 34, "100 \u2126", 15, "sans", QUIET, "end")
    y0 = top + full + 46
    s.path(f"M24 {y0 - 24} H1256", HAIR, 1)
    notes = [(24, ["Senses shaking", "in every direction"]),
             (206, ["Removes gravity", "and slow posture"]),
             (384, ["Motion energy,", "per direction"]),
             (562, ["Same reading for any", "direction, within ±7.4 %"]),
             (762, ["“Still” is never 0 V,", "so off looks different"]),
             (934, ["Smooth", "envelope"]),
             (1084, ["The record shows", "every swap"])]
    for x, rows in notes:
        s.lines(x, y0 + 6, rows, 16.5, "ital", QUIET)
    s.text(24, y0 + 84, "All analog: no microcontroller, no firmware, no clock.", 19, "semi", INK)
    s.save()


# ------------------------------------------------------------------------ output levels
def output_levels():
    s = Svg("diagram-output-levels", 1280, 590, "How to read the output voltage",
            "Levels on the output, not to scale: 5.000 volts is full scale, 1 g RMS. 0.250 volts "
            "is a still chair. 0.125 volts is a battery swap. 0 volts is off or not connected. "
            "Minus 5 volts is added by the hub when it could not measure. An example trace is "
            "drawn across the levels.")
    marks = [(-5.0, 500), (0.0, 410), (nb.mark_v(), 345), (0.25, 280), (5.0, 78)]

    def y(v):
        for (a, ya), (b, yb) in zip(marks, marks[1:]):
            if v <= b:
                return ya + (v - a) / (b - a) * (yb - ya)
        return marks[-1][1]

    rows = [(5.0, "5.000 V", "Full scale", "1 g RMS or more", INK),
            (0.25, "0.250 V", "Chair still", "alive, and reading", TEAL),
            (0.125, "0.125 V", "Battery swap", "alive, not reading", MAGENTA),
            (0.0, "0 V", "Not alive", "off, flat or unplugged", INK),
            (-5.0, "−5 V", "Not measured", "the hub could not read it", QUIET)]
    x0, x1 = 430, 1250
    for v, num, name, sub, col in rows:
        yy = y(nb.mark_v() if v == 0.125 else v)
        s.path(f"M{x0} {yy:.1f} H{x1}", HAIR, 1, dash="3 5")
        s.text(132, yy + 7, num, 22, "mono", col, "end")
        s.text(156, yy, name, 20, "semi", INK)
        s.text(156, yy + 22, sub, 16.5, "sans", QUIET)
    rest = 0.2595
    # (time, volts): off, switch on and settle, still, two bouts, a swap, still, a violent bout
    import math
    pts, bouts = [], [(200, 40, 1.4), (262, 26, 0.7), (640, 42, 7.5)]
    for t in range(60, 760, 3):
        g = sum(a * math.exp(-((t - c) / wd) ** 2) * (1 + 0.16 * math.sin(t / 5.1)
                                                      + 0.1 * math.sin(t / 2.3))
                for c, wd, a in bouts)
        settle = 2.2 * math.exp(-(t - 60) / 11)
        pts.append((t, min(CAL.full_scale_v, rest + g + settle)))
    sx = lambda t: x0 + 20 + t * (x1 - x0 - 30) / 780
    poly = lambda p: "M" + " L".join(f"{sx(t):.1f} {y(v):.1f}" for t, v in p)
    swap = (390, 480)
    s.path(poly([(0, 0.0), (60, 0.0)] + [p for p in pts if p[0] < swap[0]]
                + [(swap[0], rest)]), NAVY, 2.6)
    s.path(poly([(swap[0], rest), (swap[0], nb.mark_v()), (swap[1], nb.mark_v()),
                 (swap[1], rest)]), MAGENTA, 3.4)
    s.path(poly([(swap[1], rest)] + [p for p in pts if p[0] > swap[1]]
                + [(760, rest), (780, rest)]), NAVY, 2.6)
    for t, yy, rws in [(28, 446, ["switched", "off"]), (78, 52, ["settling after", "switch-on"]),
                       (232, 150, ["animal", "moves"]), (435, 372, ["battery out, plus about 2 s"]),
                       (640, 52, ["violent shaking"])]:
        s.lines(sx(t), yy if len(rws) == 1 else yy - 8, rws, 16.5, "ital", QUIET, "middle", 1.2)
    s.text(840, 556, "Example trace, drawn for illustration. Voltage axis not to scale.", 17, "ital",
           QUIET, "middle")
    s.save()


# -------------------------------------------------------------------------------- power
def power():
    lo, hi = nb.V5V5_MIN, nb.V5V5_MAX
    g = nb.gauge_thresholds_v()
    s = Svg("diagram-power", 1280, 470, "Power path and battery swap",
            "The battery pack feeds input protection, then an ideal diode that stops current "
            "flowing back, then a 0.25 farad supercapacitor bank, the power switch, a regulator "
            "for the 5.4 volt supply and a 3.000 volt reference for the sensor. A comparator "
            "watches for the pack leaving and switches the output to the 0.125 volt marker.")
    y, h = 70, 120
    boxes = [("Battery", ["Sony NP-F", "6.0–8.4 V"], 140), ("Protection", ["surge clamp,", "RF filter"], 140),
             ("Ideal diode", ["one way only,", "limited inrush"], 150),
             ("Backup", ["supercapacitors", "4 × 1 F in series"], 164), ("Switch", ["ON / OFF"], 112),
             ("Regulator", ["LP2951", f"{(lo + hi) / 2:.1f} V supply"], 146),
             ("Reference", ["REF3030", "3.000 V"], 126)]
    gap = (1280 - 48 - sum(b[2] for b in boxes)) / (len(boxes) - 1)
    x, at = 24, {}
    for i, (name, rows, w) in enumerate(boxes):
        s.block(x, y, w, h, name, rows, dark=name == "Battery", size=20, sub=16,
                accent=MAGENTA if name == "Backup" else None)
        at[name] = (x, w)
        if i:
            s.arrow([(x - gap, y + h / 2), (x, y + h / 2)])
        x += w + gap
    s.text(at["Backup"][0] + at["Backup"][1] / 2, y - 18, "keeps the box running during a swap", 17,
           "ital", MAGENTA, "middle")
    yb = 270
    px = at["Protection"][0] + at["Protection"][1] / 2
    s.block(px - 85, yb, 170, 92, "Pack sensor", ["is a pack fitted?"], size=19, sub=16)
    s.arrow([(px, y + h), (px, yb)])
    s.block(px + 141, yb, 190, 92, "Hold timer", ["about 2 s after it returns"], size=19, sub=14.5)
    s.arrow([(px + 85, yb + 46), (px + 141, yb + 46)])
    s.block(px + 387, yb, 200, 92, "Output marker", [f"{nb.mark_v() * 1000:.0f} mV on the BNC"],
            size=19, sub=16)
    s.arrow([(px + 331, yb + 46), (px + 387, yb + 46)])
    rx, rw = at["Regulator"]
    s.arrow([(rx + rw / 2, y + h), (rx + rw / 2, yb)])
    s.block(rx - 40, yb, 170, 92, "Signal chain", ["RMS converters,", "op-amps"], size=19, sub=16)
    fx, fw = at["Reference"]
    s.arrow([(fx + fw / 2, y + h), (fx + fw / 2, yb)])
    s.block(fx + fw - 132, yb, 132, 92, "Sensor", ["and pedestal"], size=19, sub=16)
    s.text(24, 412, "Battery gauge, lit only while TEST is held:", 18, "semi", INK)
    s.text(412, 412, f"1 bar above {g[0]:.2f} V      2 bars above {g[1]:.2f} V      "
           f"3 bars above {g[2]:.2f} V", 17, "mono", QUIET)
    s.text(24, 444, "At one bar, swap the pack between trials, with the switch left ON.", 18,
           "ital", QUIET)
    s.save()


# ---------------------------------------------------------------------------- load path
def load_path():
    s = Svg("diagram-load-path", 1280, 640, "Section through the sensor and its mounting bolt",
            "To scale. An M2 screw comes up through the chair bracket into a brass insert at the "
            "top of a resin boss. The circuit board sits on the boss with the accelerometer "
            "directly above the screw. A spring plunger in the lid presses the board down "
            "beside the sensor.")
    k, cx, base = 15.0, 560.0, 542.0
    X = lambda mm: cx + mm * k
    Y = lambda mm: base - mm * k
    half = 17.0

    def box(a, b, z0, z1, fill, stroke=INK, sw=1.2):
        s.rect(X(a), Y(z1), (b - a) * k, (z1 - z0) * k, fill, stroke, sw, r=0)

    resin, bracket, brass = "#D5D9DF", HAIR, "#C8A450"
    boss_top = WALL_MM + enc.BOSS_H_MM
    pcb_top = boss_top + BOARD_THICKNESS_MM
    lid = WALL_MM + enc.INNER_H_MM
    bush, boss = enc.BUSHING_D_MM / 2, enc.BOSS_D_MM / 2
    off = -(enc.sensor_clamp_centre()[1] - enc.boss_centres()[0][1])       # to the right here
    pad = off + enc.CLAMP_PAD_R_MM                                        # boss, stretched under the pin
    box(-half, half, -4.0, 0, bracket)
    for sgn in (-1, 1):
        a, b = sorted((sgn * bush, sgn * half))
        box(a, b, 0, WALL_MM, resin, "none", 0)
        a, b = sorted((sgn * bush, sgn * (boss if sgn < 0 else pad)))
        box(a, b, WALL_MM, boss_top, resin, "none", 0)
    s.path(f"M{X(-half)} {Y(WALL_MM)} H{X(-boss)} V{Y(boss_top)} H{X(-bush)} V{Y(0)} H{X(-half)}",
           INK, 1.2)
    s.path(f"M{X(half)} {Y(WALL_MM)} H{X(pad)} V{Y(boss_top)} H{X(bush)} V{Y(0)} H{X(half)}",
           INK, 1.2)
    box(-1.1, 1.1, -4.0, 0, PAPER, "none", 0)
    box(-bush, bush, boss_top - 3.10, boss_top, brass)
    box(-1.0, 1.0, -4.0, boss_top + 0.8, "#B4BAC3")                       # screw shank
    box(-1.9, 1.9, -5.5, -4.0, "#B4BAC3")                                 # head
    for sgn in (-1, 1):                                                   # board, 2.2 mm hole
        a, b = sorted((sgn * 1.1, sgn * half))
        box(a, b, boss_top, pcb_top, NAVY, NAVY)
    box(-enc.U5_BODY_HALFWIDTH_MM, enc.U5_BODY_HALFWIDTH_MM, pcb_top,
        pcb_top + enc.U5_BODY_MAX_HEIGHT_MM, MAGENTA, MAGENTA)
    nose = pcb_top + enc.PLUNGER_NOSE_H_MM
    seat, end = nose + enc.PLUNGER_L_MM, pcb_top + enc.PLUNGER_SOCKET_ABOVE_BOARD_MM[0]
    r, n = enc.PLUNGER_SOCKET_D_MM / 2, enc.PLUNGER_BORE_D_MM / 2
    cap = seat + enc.PLUNGER_CAP_MM
    s.path(f"M{X(-half)} {Y(lid)} H{X(off - r)} V{Y(end)} H{X(off - n)} V{Y(seat)} H{X(off + n)} "
           f"V{Y(end)} H{X(off + r)} V{Y(lid)} H{X(half)} V{Y(lid + WALL_MM)} H{X(off + r)} "
           f"V{Y(cap)} H{X(off - r)} V{Y(lid + WALL_MM)} H{X(-half)} Z", INK, 1.2, resin,
           join="miter")
    box(off - enc.PLUNGER_PIN_D_MM / 2, off + enc.PLUNGER_PIN_D_MM / 2, pcb_top, nose, PAPER)
    box(off - enc.PLUNGER_BODY_D_MM / 2, off + enc.PLUNGER_BODY_D_MM / 2, nose, seat, "#B4BAC3")
    # the load path itself
    s.arrow([(X(-4.3), Y(-2.0)), (X(-4.3), Y(pcb_top + 1.2)), (X(-3.05), Y(pcb_top + 1.2))],
            TEAL, 4, 13)

    def label(y_text, x_to, y_to, title, sub, side):
        x = 236 if side == "l" else 884
        a = "end" if side == "l" else "start"
        s.text(x, y_text, title, 20, "semi", INK, a)
        if sub:
            s.text(x, y_text + 22, sub, 16.5, "sans", QUIET, a)
        s.path(f"M{x + (12 if side == 'l' else -12)} {y_text - 6} L{x_to:.1f} {y_to:.1f}", QUIET, 1.2)
        s.circle(x_to, y_to, 3.4, INK)

    label(126, X(-14), Y(lid + 1.5), "Lid", "printed resin", "l")
    label(282, X(-2), Y(pcb_top + 1.4), "Accelerometer", "right above the bolt", "l")
    label(388, X(-14), Y(boss_top + 0.8), "Circuit board", "1.6 mm", "l")
    label(508, X(-14), Y(1.5), "Box floor", "3 mm resin", "l")
    label(200, X(off + 1.5), Y(17), "Spring plunger", "steel, with a plastic pin", "r")
    label(330, X(1.35), Y(boss_top - 0.6), "Brass insert", "M2, bonded in the boss", "r")
    label(442, X(7.6), Y(5.2), "Boss", "a few millimetres of resin, squeezed", "r")
    label(588, X(13), Y(-2.0), "Chair bracket", "supplied by the lab", "r")
    s.text(X(-4.9), Y(6.2), "motion", 18, "semi", TEAL, "end")
    s.path(f"M{X(-half)} 616 H{X(-half + 10)}", INK, 2)
    s.text(X(-half + 10) + 12, 622, "10 mm", 16, "mono", QUIET)
    s.text(1256, 40, "To scale. Bracket and screw are examples.", 17, "ital", QUIET, "end")
    s.save()


# ----------------------------------------------------------------------------- callouts
def _callouts(view, name, w, h, img, labels, title, desc):
    """`labels`: (feature, side, y, title, sub). `img`: x, y, width of the render on the page."""
    meta = json.loads((MEDIA / f"render-{view}.json").read_text())
    ix, iy, iw = img
    ih = iw * meta["size"][1] / meta["size"][0]
    s = Svg(name, w, h, title, desc)
    s.add(f'<image x="{ix}" y="{iy}" width="{iw}" height="{ih:.1f}" '
          f'xlink:href="{_soft_edges(view)}"/>')
    for feat, side, y, head, sub in labels:
        px, py = meta["points"][feat]
        tx, ty = ix + px * iw, iy + py * ih
        x, a = (24, "start") if side == "l" else (w - 24, "end")
        wide = max(text_width(head, 23, "semi"), text_width(sub, 18, "sans"))
        s.text(x, y, head, 23, "semi", INK, a)
        s.text(x, y + 25, sub, 18, "sans", QUIET, a)
        xe = x + (wide + 14) * (1 if side == "l" else -1)
        s.path(f"M{xe:.1f} {y + 4} L{tx:.1f} {ty:.1f}", MAGENTA, 1.7)
        s.circle(tx, ty, 5, MAGENTA, PAPER, 1.6)
    _raster(s, name, w)


def _soft_edges(view):
    """The render with its shadow faded out before the frame's edge, so no edge shows."""
    from PIL import Image, ImageChops
    im = Image.open(MEDIA / f"render-{view}.png").convert("RGBA")
    w, h = im.size
    ramp = lambda i, n: int(255 * min(1.0, i / (0.16 * n), (n - 1 - i) / (0.16 * n)))
    col = Image.new("L", (w, 1))
    col.putdata([ramp(i, w) for i in range(w)])
    row = Image.new("L", (1, h))
    row.putdata([ramp(i, h) for i in range(h)])
    fade = ImageChops.multiply(col.resize((w, h)), row.resize((w, h)))
    a = im.getchannel("A")
    solid = a.point(lambda v: 255 if v > 246 else 0)           # the device itself: untouched
    im.putalpha(Image.composite(a, ImageChops.multiply(a, fade), solid))
    im.save(MEDIA / f"_soft-{view}.png")
    return f"_soft-{view}.png"


def _raster(s, name, w, scale=1.5):
    from PIL import Image
    tmp = MEDIA / f"_{name}.svg"
    png = MEDIA / f"_{name}.png"
    tmp.write_text(s.render())
    subprocess.run(["rsvg-convert", "-w", str(int(w * scale)), "-o", png, tmp], check=True)
    Image.open(png).convert("RGBA").save(MEDIA / f"{name}.webp", quality=90, method=6)
    for f in (tmp, png, *MEDIA.glob("_soft-*.png")):
        f.unlink()
    print(f"wrote docs/media/{name}.webp  {(MEDIA / f'{name}.webp').stat().st_size / 1024:.0f} KB")


def callouts():
    _callouts("panel", "device-panel", 1280, 800, (190, 88, 1000), [
        ("bnc", "l", 60, "Output (BNC)", "to the sensor hub"),
        ("switch", "l", 640, "Power", "toward the ON mark"),
        ("gauge2", "l", 745, "Battery gauge", "three bars, lit by TEST"),
        ("test", "l", 330, "TEST", "hold to check"),
        ("trim", "r", 60, "Gain trim", "calibration only"),
        ("pack", "r", 745, "Battery", "swap it while running")],
        "The panel, from above",
        "Top view of the box with its controls labelled: BNC output, power switch, battery "
        "gauge, TEST button, gain trim and the battery on its plate.")
    _callouts("exploded", "device-exploded", 1280, 860, (90, 40, 1130), [
        ("lid", "l", 70, "Lid", "four springs clamp the board"),
        ("board", "l", 330, "Circuit board", "96 × 66 mm, four layers"),
        ("base", "l", 640, "Base", "printed in rigid resin"),
        ("insert", "r", 800, "Brass inserts", "the chair screws grip these"),
        ("plate", "r", 60, "Battery plate", "bolted to the base"),
        ("pack", "r", 640, "Battery", "Sony NP-F, no USB port")],
        "The parts", "Exploded view: lid, circuit board, base, battery plate and battery pack.")
    _callouts("board", "device-board", 1280, 880, (110, 30, 1080), [
        ("sensor", "l", 250, "Accelerometer", "three axes, analog"),
        ("test_button", "l", 820, "TEST button", "lights the gauge"),
        ("bnc", "l", 60, "Output (BNC)", "0–5 V"),
        ("trimmer", "r", 90, "Gain trim", "set once, by gravity"),
        ("bank", "r", 330, "Backup bank", "carries a battery swap"),
        ("j1", "r", 820, "Battery input", "pin 1 is positive")],
        "The circuit board", "The assembled board with its main parts labelled.")
    banner()


def banner():
    w, h = 1600, 760
    s = Svg("banner", w, h, "wl-xtilt", "wl-xtilt, a chair-motion sensor by the Westerberg Lab")
    meta = json.loads((MEDIA / "render-hero.json").read_text())
    iw = 1140
    s.add(f'<image x="{w - iw + 30}" y="-22" width="{iw}" '
          f'height="{iw * meta["size"][1] / meta["size"][0]:.0f}" xlink:href="{_soft_edges("hero")}"/>')
    s.text(72, 300, "wl-xtilt", 118, "serif", NAVY)
    s.rect(76, 334, 64, 5, fill=MAGENTA, r=0)
    s.lines(74, 396, ["Measures how much a", "primate chair is shaking,", "as one voltage."], 34,
            "sans", INK)
    s.text(74, 690, "Westerberg Lab", 24, "semi", INK)
    s.text(74 + text_width("Westerberg Lab", 24, "semi") + 16, 690, "design render", 20, "ital", QUIET)
    _raster(s, "banner", w, 1.25)


if __name__ == "__main__":
    MEDIA.mkdir(exist_ok=True)
    for draw in (system, signal_chain, output_levels, power, load_path):
        draw()
    if "--callouts" in sys.argv:
        callouts()
