"""The first-article print sheet: the board's top side at 1:1, for laying the real parts on
paper before ordering (fab-prep Task 7).

    python3 hardware/gen/print_sheet.py [--board BOARD] [--out PDF]

Writes hardware/tilt/first-article/tilt-print-1to1-top.pdf: the outline (Edge.Cuts), the
top copper (F.Cu, holes drawn at their real size), the paste (F.Paste), the courtyards
(F.CrtYd) and the fabrication layer's outlines and references (F.Fab), black and white, at
1:1 (SCALE below), centred on the board's own A3 sheet, with no drawing sheet. Print it at
100 % on A3 landscape (or centre the page), "actual size", never "fit to page", and measure the outline with a ruler before trusting it: it must read
96 x 66 mm. Then stand each through-hole and mechanical part (the BNC, the switches, the film
capacitors, the supercapacitors, the pack connector, the trimmer, the jumpers, the
wirewound resistor) on its pads and courtyard. hardware/tilt/bring-up.md says when.

It is not a fab output: PCBWay gets nothing from it, and export_fab.py does not write it. The
PDF's one write-time stamp is fixed the way export_fab.py fixes its own (the same function),
so the same board gives the same bytes; tests/test_print_sheet.py holds that and the scale.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_fab as ef  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
BOARD = REPO / "hardware" / "tilt" / "tilt.kicad_pcb"
OUT = REPO / "hardware" / "tilt" / "first-article" / "tilt-print-1to1-top.pdf"
LAYERS = ["Edge.Cuts", "F.Cu", "F.Paste", "F.CrtYd", "F.Fab"]
#: Not 1, on purpose. KiCad 10.0.5 centres the board on the sheet only when the scale is not
#: exactly 1 (or autoscale); at exactly 1 it plots in the board's own coordinates, which puts
#: this board's outline against the paper's top-left corner, inside any printer's unprintable
#: margin (seen on the first render, 2026-12-07). 1.000001 centres it and is 1:1 to 0.1 um
#: over the 96 mm board; tests/test_print_sheet.py reads the outline back at 96.000 x 66.000.
SCALE = "1.000001"


def print_sheet(board: Path = BOARD, out: Path = OUT, layers: list[str] = LAYERS) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    ef.kicad_cli("pcb", "export", "pdf", "--mode-single", "--output", str(out),
                 "--layers", ",".join(layers), "--black-and-white", "--no-property-popups",
                 "--scale", SCALE, "--drill-shape-opt", "2", str(board))
    ef.fix_pdf_stamp(out)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--board", type=Path, default=BOARD)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    print(print_sheet(a.board, a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
