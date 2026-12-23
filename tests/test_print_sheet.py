"""The first-article print sheet (hardware/gen/print_sheet.py, fab-prep Task 7): the committed PDF
is what the generator writes from the committed board, and the settings it uses plot the board at
1:1, centred on the sheet.

Both need kicad-cli (KiCad 10.0.5) and are skipped without it, as tests/test_export_fab.py's are.
"""
from __future__ import annotations

import re
import shutil
import sys
import zlib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "hardware" / "gen"))
import print_sheet as ps  # noqa: E402

needs_cli = pytest.mark.skipif(shutil.which("kicad-cli") is None, reason="kicad-cli not on PATH")

PT_PER_MM = 72 / 25.4
A3_PT = (1190.52, 841.896)


def _outline_pt(pdf: Path) -> tuple[float, float, float, float]:
    """The bounding box, in points, of the one closed rectangle a plot of Edge.Cuts alone draws:
    the page stream's `a 0 0 d 0 0 cm` scale applied to its first `m ... l ... S` path."""
    data = pdf.read_bytes()
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        try:
            s = zlib.decompress(m.group(1)).decode("latin1")
        except zlib.error:
            continue
        cm = re.match(r"\s*([\d.]+) 0 0 ([\d.]+) 0 0 cm", s)
        path = re.search(r"([-\d. ]+ m(?: [-\d. ]+ l)+) S", s)
        if cm and path:
            k = float(cm.group(1))
            nums = [float(v) for v in re.findall(r"-?[\d.]+", path.group(1))]
            xs, ys = nums[0::2], nums[1::2]
            return (min(xs) * k, min(ys) * k, max(xs) * k, max(ys) * k)
    raise AssertionError(f"{pdf.name}: no outline path found")


@needs_cli
def test_the_print_settings_plot_the_board_at_one_to_one_and_centred(tmp_path):
    out = ps.print_sheet(out=tmp_path / "outline.pdf", layers=["Edge.Cuts"])
    x0, y0, x1, y1 = _outline_pt(out)
    w_mm, h_mm = (x1 - x0) / PT_PER_MM, (y1 - y0) / PT_PER_MM
    assert abs(w_mm - 96.0) < 0.01 and abs(h_mm - 66.0) < 0.01, (w_mm, h_mm)
    # centred, so no printer margin clips it (at --scale 1 exactly KiCad plots it in the corner)
    assert abs((x0 + x1) / 2 - A3_PT[0] / 2) < 1 and abs((y0 + y1) / 2 - A3_PT[1] / 2) < 1


@needs_cli
def test_the_corner_plot_at_exactly_one_is_what_the_scale_avoids(tmp_path):
    """Control: at exactly 1 the same outline is still 96 mm wide but sits against the sheet's
    edge, which is the reason SCALE is not 1."""
    out = tmp_path / "corner.pdf"
    ps.ef.kicad_cli("pcb", "export", "pdf", "--mode-single", "--output", str(out),
                    "--layers", "Edge.Cuts", "--black-and-white", "--scale", "1", str(ps.BOARD))
    x0, y0, x1, y1 = _outline_pt(out)
    assert abs((x1 - x0) / PT_PER_MM - 96.0) < 0.01
    assert x0 < 1 or A3_PT[1] - y1 < 1, (x0, y1)


@needs_cli
def test_the_committed_print_sheet_is_current(tmp_path):
    fresh = ps.print_sheet(out=tmp_path / ps.OUT.name)   # same name: the PDF's /Title is it
    again = ps.print_sheet(out=tmp_path / "again" / ps.OUT.name)
    assert fresh.read_bytes() == again.read_bytes(), "two runs differ: a stamp is not fixed"
    assert ps.OUT.read_bytes() == fresh.read_bytes(), (
        "hardware/tilt/first-article/tilt-print-1to1-top.pdf is stale: "
        "run python3 hardware/gen/print_sheet.py")
