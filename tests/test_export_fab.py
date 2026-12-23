"""fab-prep Task 6: hardware/gen/export_fab.py and the PCBWay fab outputs in hardware/shook/fab/.

Adapted from wl-sync tests/hardware/test_export_fab.py @ 6548c0a9dfd10be3a451718410f8aa048d45d576,
the tests of the file the exporter is ported from. The owner's ruling of 2026-12-06 (PCBWay only,
5 boards, 1 assembled, turnkey) drops every JLCPCB file, so the JLCPCB tests (its BOM, CPL,
sourcing list, LCSC numbers, `JLC MPN`, JLCPCB's pad hole-to-hole check) have no counterpart here,
and the breakout-specific ones (J19, J56, the headers, the locked ratings) are replaced by checks
against wl-xshook's own parts map (hardware/shook/fab/parts-map.csv), which tests/test_parts_map.py
already holds to the schematic and the BOM.

Two kinds of test, as in wl-sync. The first need no KiCad: they read the committed outputs and
check them against the parts map and the board file, each read independently of the exporter. The
second run the exporter into a scratch directory, so they need kicad-cli and are skipped without
it: what it writes must be byte for byte what is committed, so a fab output gone stale against the
board, the schematic or the map fails here; and a second run must give the same bytes again.

What PCBWay asks for is cited where it is checked; every page was read 2026-12-07.
"""
from __future__ import annotations

import csv
import io
import math
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from fnmatch import fnmatchcase
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hardware.gen import export_fab as ef  # noqa: E402
from test_parts_map import NO_MPN_ROWS, EXPORT_KINDS  # noqa: E402

SHOOK = ROOT / "hardware" / "shook"
FAB = SHOOK / "fab"
BOARD = SHOOK / "shook.kicad_pcb"
MAP = FAB / "parts-map.csv"
KICAD = pytest.mark.skipif(shutil.which("kicad-cli") is None,
                           reason="kicad-cli not on PATH: the fab outputs cannot be regenerated "
                                  "here, so their staleness is not checked")

#: Not written by the exporter: the hand-kept map, its evidence, the DFM rules (Task 2) and the
#: README Task 7 writes.
NOT_EXPORTED = {"parts-map.csv", "fab-dfm.kicad_dru", "README.md"}

#: PCBWay, "PCB Assembly File Requirements" (pcbway.com/assembly-file-requirements.html, read
#: 2026-12-07): a turnkey BOM "may include" Line#, Quantity, Reference Designator, Manufacturers
#: Name, Manufacturers Part Number, Part Description, Package and "Type (Surface mount, Thru-hole
#: or Hybrid)"; the centroid "includes the reference designator, X and Y position, rotation and
#: side of Board (Top or Bottom)". The Substitutes column is PCBWay's help page "Will you
#: recommend substitutes when you quote?" (cited by wl-sync, 2026-12-06). These are wl-sync's
#: headers, unchanged.
BOM_HEADER = "Line#,Qty,Designator,MPN,Manufacturer,Description,Package,Type,Substitutes"
CPL_HEADER = "Designator,Mid X,Mid Y,Layer,Rotation"

#: The board's outline, 96 x 66 mm from (0, 0) (gen_shook_pcb.BOARD_OUTLINE_MM), and the
#: drill/place origin every file is plotted from: its lower-left corner (fix round 1).
OUTLINE = (96.0, 66.0)
ORIGIN = (0.0, 66.0)


def to_board(x: float, y: float) -> tuple[float, float]:
    """A file coordinate (x right, y up from the origin) in board coordinates (y down)."""
    return (x + ORIGIN[0], ORIGIN[1] - y)


def rows(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text())))


def refs(cell: str) -> list[str]:
    return [r for r in cell.split(",") if r]


def ref_key(ref: str):
    m = re.match(r"([A-Za-z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2)))


def the_map() -> list[dict]:
    return rows(MAP)


def map_row_of() -> dict[str, dict]:
    """{designator: its parts-map row}, from the map's own Designators column (which
    test_parts_map holds to the schematic)."""
    return {x: r for r in the_map() for x in refs(r["Designators"])}


def bom() -> list[dict]:
    return rows(FAB / "shook-bom-pcbway.csv")


def bom_by_ref() -> dict[str, dict]:
    return {x: r for r in bom() for x in refs(r["Designator"])}


def board_footprints(text: str | None = None) -> dict[str, dict]:
    """{reference: {lib, at (x, y, rot), layer, attr}} read straight from the board file."""
    text = BOARD.read_text() if text is None else text
    out = {}
    starts = [m.start() for m in re.finditer(r"^\t\(footprint ", text, re.M)]
    for a, b in zip(starts, starts[1:] + [len(text)]):
        blk = text[a:b]
        ref = re.search(r'\(property "Reference" "([^"]*)"', blk).group(1)
        lib = re.match(r'\t\(footprint "([^"]+)"', blk).group(1)
        layer = re.search(r'\n\t\t\(layer "([^"]+)"\)', blk).group(1)
        at = re.search(r"\n\t\t\(at (\S+) (\S+?)(?: (\S+?))?\)", blk)
        attr = re.search(r"\n\t\t\(attr ([^)]*)\)", blk)
        out[ref] = {"lib": lib, "x": float(at.group(1)), "y": float(at.group(2)),
                    "rot": float(at.group(3) or 0), "layer": layer,
                    "attr": attr.group(1) if attr else "", "block": blk}
    return out


# ---- the file set ---------------------------------------------------------------------------
def test_expected_files_are_pcbways_only():
    """The owner's ruling (2026-12-06): Gerbers and drill, their zip, the position file, and
    PCBWay's BOM and centroid. No JLCPCB file."""
    want = sorted([f"gerber/shook-{g}.gbr" for g in (
        "F_Cu", "In1_Cu", "In2_Cu", "B_Cu", "F_Paste", "B_Paste", "F_Silkscreen",
        "B_Silkscreen", "F_Mask", "B_Mask", "Edge_Cuts")]
        + ["gerber/shook-job.gbrjob", "gerber/shook.drl", "shook-gerber.zip", "shook-pos.csv",
           "shook-bom-pcbway.csv", "shook-cpl-pcbway.csv", "shook-assembly-top.pdf"])
    assert ef.expected_files() == want
    assert ef.expected_files(back=True) == sorted(want + ["shook-assembly-bottom.pdf"])
    assert not [f for f in ef.expected_files(back=True) if "jlc" in f.lower()]


def test_committed_file_set():
    # Finder writes .DS_Store into any folder it opens (git-ignored); it is not a fab file.
    have = sorted(str(p.relative_to(FAB)) for p in FAB.rglob("*") if p.is_file()
                  and p.parent.name != "sources" and p.name not in NOT_EXPORTED
                  and p.name != ".DS_Store")
    assert not ef.has_back_parts(BOARD.read_text()), "a part on the back needs a bottom drawing"
    assert have == ef.expected_files(back=False)


def test_zip_is_the_gerber_directory_with_fixed_times():
    with zipfile.ZipFile(FAB / "shook-gerber.zip") as z:
        infos = z.infolist()
        assert [i.filename for i in infos] == sorted(
            f.removeprefix("gerber/") for f in ef.expected_files() if f.startswith("gerber/"))
        for i in infos:
            assert i.date_time == (2000, 1, 1, 0, 0, 0), i.filename
            assert z.read(i) == (FAB / "gerber" / i.filename).read_bytes(), i.filename


# ---- Gerber and drill settings: PCBWay's KiCad 9.0 guide -------------------------------------
GERBERS = sorted((FAB / "gerber").glob("*.gbr"))


def test_gerbers_follow_pcbways_kicad_guide():
    """PCBWay, "How to Export Gerber, Drill Files, BOM, and Pick-and-Place Files in KiCad 9.0"
    (pcbway.com/helpcenter/generate_gerber/, "Last updated on 11/09/2025", read 2026-12-07; the
    settings are in its Plot-dialog screenshot): coordinate format 4.6 in mm, extended X2 off
    (so the attributes are G04 comments), netlist attributes on, Protel extensions off (KiCad's
    .gbr), soldermask not subtracted from silkscreen, a Gerber job file. Four copper layers,
    where the guide's two-layer demo shows two."""
    assert len(GERBERS) == 11
    for g in GERBERS:
        text = g.read_text()
        assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text, g.name
        assert "\n%TF." not in text and "G04 #@! TF.FileFunction" in text, f"{g.name}: X2 on"
    copper = [g for g in GERBERS if g.name.endswith("_Cu.gbr")]
    assert len(copper) == 4
    for g in copper:
        assert "G04 #@! TO.N," in g.read_text(), f"{g.name}: no netlist attributes"
    assert (FAB / "gerber" / "shook-job.gbrjob").exists()


def test_the_place_origin_is_the_lower_left_corner():
    """PCBWay's centroid frame starts at the board's lower-left corner ("How to create a
    Centroid File ...", last updated 26/02/2024; "Generate Position File Centroid File in
    Kicad", last updated 16/07/2024; both read 2026-12-07). The generator sets the board's
    drill/place origin there (fix round 1), and the exporter refuses any other: the guard
    refuses an unset origin, the absolute origin, and the lower-right corner."""
    text = BOARD.read_text()
    setup = re.search(r"\n\t\(setup\n(.*?)\n\t\)", text, re.S).group(1)
    m = re.search(r"\(aux_axis_origin (\S+) (\S+)\)", setup)
    assert m and (float(m.group(1)), float(m.group(2))) == ORIGIN
    assert ef.place_origin(text) == ef.lower_left(text) == ORIGIN
    ef.check_place_origin(text)
    unset = re.sub(r"\n\t\t\(aux_axis_origin [^)]*\)", "", text, count=1)
    assert ef.place_origin(unset) == (0.0, 0.0)
    for bad in (unset, text.replace("(aux_axis_origin 0 66)", "(aux_axis_origin 96 66)", 1),
                text.replace("(aux_axis_origin 0 66)", "(aux_axis_origin 0 0)", 1)):
        assert bad != text
        with pytest.raises(ef.FabError, match="origin"):
            ef.check_place_origin(bad)


def test_every_file_is_in_pcbways_frame():
    """x to the right and y up from the lower-left corner: every centroid row, every position
    file row and every drill hit lies in (0, 0)-(96, 66), and the Edge.Cuts outline is exactly
    that rectangle."""
    for r in rows(FAB / "shook-cpl-pcbway.csv"):
        x, y = float(r["Mid X"][:-2]), float(r["Mid Y"][:-2])
        assert 0 < x < OUTLINE[0] and 0 < y < OUTLINE[1], r
    for r in rows(FAB / "shook-pos.csv"):
        assert 0 < float(r["PosX"]) < OUTLINE[0] and 0 < float(r["PosY"]) < OUTLINE[1], r
    for _, x, y in drill_hits((FAB / "gerber" / "shook.drl").read_text()):
        assert 0 < x < OUTLINE[0] and 0 < y < OUTLINE[1], (x, y)
    edge = gerber_points((FAB / "gerber" / "shook-Edge_Cuts.gbr").read_text())
    xs, ys = {round(p[0], 3) for p in edge}, {round(p[1], 3) for p in edge}
    assert xs == {0.0, OUTLINE[0]} and ys == {0.0, OUTLINE[1]}


def drill_tools(text: str) -> dict[str, tuple[str, float]]:
    """{tool: (plating, diameter)} from a KiCad Excellon header's TA.AperFunction comments."""
    tools, kind = {}, None
    for line in text.splitlines():
        if line.startswith("; #@! TA.AperFunction,"):
            kind = line.split(",")[1]
        m = re.fullmatch(r"T(\d+)C([0-9.]+)", line.strip())
        if m:
            tools[m.group(1)] = (kind, float(m.group(2)))
    return tools


def drill_hits(text: str) -> list[tuple[str, float, float]]:
    """(tool, x, y) for every hit; refuses a routed slot, which this board has none of."""
    out, tool = [], None
    body = text.split("\n%\n", 1)[1]
    for line in body.splitlines():
        assert not line.startswith(("G00", "G85", "M15")), f"a routed hole: {line}"
        if re.fullmatch(r"T\d+", line):
            tool = line[1:]
        m = re.fullmatch(r"X(-?[0-9.]+)Y(-?[0-9.]+)", line)
        if m:
            out.append((tool, float(m.group(1)), float(m.group(2))))
    return out


def test_drill_is_one_file_that_marks_plated_and_unplated_holes():
    """PCBWay's guide ticks "PTH and NPTH in single file" (the drill dialog's screenshot, the box
    it outlines in red), Excellon, millimetres, decimal zeros, no minimal header, no map; the
    origin is the drill/place origin, where the screenshot shows Absolute, so the holes share
    the Gerbers' frame (fix round 1). wl-sync writes them apart; the split survives here inside the one file, where KiCad
    marks each tool Plated or NonPlated: the board's four np_thru_hole pads (the M2 mounting holes)
    are exactly the unplated hits, at their own positions, and every via is plated."""
    text = (FAB / "gerber" / "shook.drl").read_text()
    assert "; #@! TF.FileFunction,MixedPlating,1,4" in text
    assert "; FORMAT={-:-/ absolute / metric / decimal}" in text and "METRIC" in text
    tools, hits = drill_tools(text), drill_hits(text)
    unplated = sorted(tuple(round(c, 3) for c in to_board(x, y)) for t, x, y in hits
                      if tools[t][0] == "NonPlated")
    fps = board_footprints()
    want = sorted((round(f["x"], 3), round(f["y"], 3)) for f in fps.values()
                  if "np_thru_hole" in f["block"])
    assert len(want) == 4 and unplated == want
    assert {tools[t] for t, *_ in hits if tools[t][0] == "NonPlated"} == {("NonPlated", 2.2)}
    vias = re.findall(r"^\t\(via\b", BOARD.read_text(), re.M)
    plated_via = [h for h in hits if tools[h[0]] == ("Plated", 0.3)]
    # a floor, so that an empty drill file and an empty board cannot agree: 481 vias since the
    # 2026-12-08 reroute (542 before it; the floor was 500)
    assert len(plated_via) == len(vias) > 400
    assert {k for k, _ in tools.values()} == {"Plated", "NonPlated"}


def test_no_write_time_left_in_any_output():
    """The KiCad tools stamp each file with the time it was written; the exporter rewrites every
    stamp to ef.STAMP (wl-sync's rule), so the same board gives the same bytes."""
    for f in ef.expected_files():
        p = FAB / f
        if p.suffix == ".pdf":
            data = p.read_bytes()
            assert re.findall(rb"/CreationDate \(([^)]*)\)", data) == [b"D:2000:01:01:00:00:00"], f
            assert b"/ModDate" not in data, f
            continue
        if p.suffix in (".zip", ".csv"):
            continue
        text = p.read_text()
        assert not re.search(r"20[0-9]{2}-[01][0-9]-[0-3][0-9][T ][0-9:]{8}(?<!00:00:00)", text), f
        assert "CreationDate" not in text or ef.STAMP in text, f


# ---- the back silkscreen: the art, and nothing else -----------------------------------------
_COORD = re.compile(r"^(?:G0[123])?X(-?\d+)Y(-?\d+)(?:I-?\d+J-?\d+)?D0([123])\*$", re.M)


def gerber_points(text: str) -> list[tuple[float, float]]:
    """Every coordinate of a KiCad Gerber (format 4.6, mm), in the file's own frame."""
    return [(int(x) / 1e6, int(y) / 1e6) for x, y, _ in _COORD.findall(text)]


def back_art_boxes(text: str | None = None) -> list[tuple[str, tuple[float, float, float, float]]]:
    """(what, (x0, y0, x1, y1)) for every board-level graphic on B.SilkS -- the Task 4 art --
    each box generous by the stroke and, for text, by a full character width per character
    either side of its anchor (the text is mirrored, so it runs left of it)."""
    text = BOARD.read_text() if text is None else text
    out = []
    for kind, body in re.findall(r"^\t\((gr_\w+)(.*?)^\t\)", text, re.M | re.S):
        if '(layer "B.SilkS")' not in body:
            continue
        nums = lambda key: [tuple(map(float, m)) for m in re.findall(rf"\({key} (\S+) (\S+)\)", body)]
        w = float((re.search(r"\(width (\S+)\)", body) or [0, 0])[1]) / 2 + 0.05
        if kind == "gr_poly":
            pts = nums("xy")
        elif kind == "gr_circle":
            (c,), (e,) = nums("center"), nums("end")
            r = ((c[0] - e[0]) ** 2 + (c[1] - e[1]) ** 2) ** 0.5
            pts = [(c[0] - r, c[1] - r), (c[0] + r, c[1] + r)]
        elif kind == "gr_rect":
            pts = nums("start") + nums("end")
        elif kind == "gr_text":
            s = re.match(r' "([^"]*)"', body).group(1)
            x, y = map(float, re.search(r"\(at (\S+) (\S+)", body).groups())
            size = float(re.search(r"\(size (\S+) \S+\)", body).group(1))
            pts = [(x - len(s) * size, y - size), (x + len(s) * size, y + 2 * size)]
            kind = f"text {s!r}"
        else:
            raise AssertionError(f"unexpected {kind} on B.SilkS")
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append((kind, (min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w)))
    return out


def outside_the_art(points, boxes) -> list[tuple[float, float]]:
    return [p for p in points if not any(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]
                                         for _, b in boxes)]


def test_back_silkscreen_is_the_art_and_nothing_else():
    """Task 4's branding is on B.Silkscreen: every graphic of the art leaves ink in the exported
    back legend, and nothing else does -- no fab mark, no stray footprint silk (no part sits on
    the back). The owner's decision "No fabricator's mark" (plan, Global Constraints) is the
    quote form's to carry (Task 7); this is the file's half of it."""
    boxes = back_art_boxes()
    texts = sorted(k for k, _ in boxes if k.startswith("text"))
    assert texts == ["text 'Westerberg Lab'", "text 'westerberglab.be'", "text 'wl-xshook'"]
    assert len(boxes) >= 10
    gbo = (FAB / "gerber" / "shook-B_Silkscreen.gbr").read_text()
    pts = [to_board(*p) for p in gerber_points(gbo)]
    assert len(pts) > 200 and gbo.count("G36*") >= 2
    for what, b in boxes:
        assert any(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] for p in pts), f"{what}: no ink"
    assert outside_the_art(pts, boxes) == []


def test_back_silk_check_sees_a_stray_mark():
    """Control: the committed back legend with one flash added at the board's corner is caught."""
    gbo = (FAB / "gerber" / "shook-B_Silkscreen.gbr").read_text()
    stray = gbo.replace("M02*", "X2000000Y64000000D03*\nM02*")
    pts = [to_board(*p) for p in gerber_points(stray)]
    assert outside_the_art(pts, back_art_boxes()) == [(2.0, 2.0)]


def test_no_fabricator_placeholder_on_any_silkscreen():
    """No order-number placeholder text (PCBWay's "WayWayWay", JLCPCB's "JLCJLCJLCJLC") on the
    board's silk: the owner chose no fabricator's mark."""
    for m in re.finditer(r'\((?:gr_text|fp_text \w+|property "[^"]+") "([^"]*)"',
                         BOARD.read_text()):
        assert not re.search(r"WayWay|JLCJLC", m.group(1), re.I), m.group(1)


# ---- the assembly drawing ---------------------------------------------------------------------
def fab_reference_missing(fps: dict[str, dict]) -> list[str]:
    """References whose footprint carries no `${REFERENCE}` text on its own side's Fab layer."""
    out = []
    for ref, f in fps.items():
        fab = "F.Fab" if f["layer"] == "F.Cu" else "B.Fab"
        if not re.search(r'\(fp_text user "\$\{REFERENCE\}"\s*\(at [^)]*\)\s*'
                         rf'(?:\(unlocked yes\)\s*)?\(layer "{fab}"\)', f["block"]):
            out.append(ref)
    return out


def test_every_bom_part_carries_its_reference_on_fab():
    """The drawing names parts from F.Fab. Every BOM part's footprint carries the
    `${REFERENCE}` text there -- the four project footprints by their generator,
    gen_wl_xshook_footprints.fp_fab_ref() (fix round 1), never by a hand edit. Control: the
    same footprint with its Fab reference taken out is caught."""
    fps = board_footprints()
    way = [x for r in bom() for x in refs(r["Designator"])]
    assert fab_reference_missing({x: fps[x] for x in way}) == []
    u5 = dict(fps["U5"])
    u5["block"] = u5["block"].replace('"${REFERENCE}"', '"${VALUE}"')
    assert fab_reference_missing({"U5": u5}) == ["U5"]
    for name in ("ADXL354_LCC14", "C_Rect_L7.8mm_W7.8mm_P5.00mm_TDK_B32529",
                 "R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal",
                 "SW_Slide_SPDT_E-Switch_EG1218"):
        lib = (ROOT / "hardware" / "lib" / "wl-xshook.pretty" / f"{name}.kicad_mod").read_text()
        assert '(fp_text user "${REFERENCE}"' in lib and '(layer "F.Fab")' in lib, name


def words_of(pdf: Path | None, layers: list[str]) -> tuple[str, set[str]]:
    """(how, the words) of a drawing: the PDF's text layer through pdftotext when that is on
    PATH and a PDF is given; otherwise `layers` through kicad-cli's SVG export, whose stroked
    text carries each string as a hidden <text> element."""
    if pdf is not None and shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", str(pdf), "-"],
                             capture_output=True, text=True, check=True).stdout
        return "pdftotext", set(out.split())
    if shutil.which("kicad-cli"):
        with tempfile.TemporaryDirectory() as t:
            svg = Path(t) / "top.svg"
            subprocess.run(["kicad-cli", "pcb", "export", "svg", "--mode-single", "--output",
                            str(svg), "--layers", ",".join(layers),
                            "--exclude-drawing-sheet", str(BOARD)],
                           capture_output=True, check=True)
            text = svg.read_text()
        return "svg", set(w.strip() for w in re.findall(r"<text[^>]*>([^<]*)</text>", text))
    pytest.skip("neither pdftotext nor kicad-cli is on PATH: the drawing's text is unread")


def drawing_words() -> tuple[str, set[str]]:
    """The committed top assembly drawing's words (see words_of)."""
    return words_of(FAB / "shook-assembly-top.pdf", ef.ASSEMBLY_LAYERS)


def hidden_on_silk() -> set[str]:
    """BOM parts whose silkscreen reference is hidden, read from the board: the Reference
    property on F.SilkS carries `(hide yes)`."""
    way = {x for r in bom() for x in refs(r["Designator"])}
    return {x for x, f in board_footprints().items() if x in way and re.search(
        r'\(property "Reference" "[^"]*"\s*\(at [^)]*\)\s*\(layer "F\.SilkS"\)\s*\(hide yes\)',
        f["block"])}


def test_assembly_drawing_names_every_bom_part():
    """PCBWay: "designators in pick&place file should match the designators in silkscreen layer
    or assembly drawing file" (SMT ordering guide, read 2026-12-07). The silkscreen hides some
    references; the top drawing names all 159 (155 until the 2026-12-08 reroute's four parts). It is the outline and F.Fab alone (fix round 2):
    silk would print a second copy of each reference, and the review found those colliding
    (C27/D3, C31/D5, JP2/U9). No part is on the back, so there is no bottom drawing."""
    assert ef.ASSEMBLY_LAYERS == ["Edge.Cuts", "F.Fab"]
    how, words = drawing_words()
    way = {x for r in bom() for x in refs(r["Designator"])}
    assert len(way) == 159
    missing = sorted(way - words, key=ref_key)
    assert not missing, f"{how}: not in the drawing: {missing}"
    assert hidden_on_silk(), "no reference is hidden on silk: the drawing would prove nothing extra"
    assert not (FAB / "shook-assembly-bottom.pdf").exists()


@KICAD
def test_without_fab_the_drawing_misses_exactly_the_references_hidden_on_silk(tmp_path):
    """Control (fix round 2): the same drawing plotted from the outline and the silkscreen,
    without F.Fab, misses exactly the BOM parts whose silk reference the board hides -- the set
    read from the board, not listed -- so F.Fab is what names them."""
    pdf = tmp_path / "silk.pdf"
    subprocess.run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--output", str(pdf),
                    "--layers", "Edge.Cuts,F.SilkS", "--black-and-white", "--no-property-popups",
                    "--scale", "0", str(BOARD)],
                   capture_output=True, check=True)
    how, words = words_of(pdf, ["Edge.Cuts", "F.SilkS"])
    way = {x for r in bom() for x in refs(r["Designator"])}
    assert sorted(way - words, key=ref_key) == sorted(hidden_on_silk(), key=ref_key), how


# ---- the drawing's scale, read from the PDF itself (standard library only) ---------------------
_NUM = r"-?\d+(?:\.\d+)?"
_PATH = re.compile(rf"({_NUM} {_NUM} m(?:\s+{_NUM} {_NUM} l)+)\s+[Ss]\b")


def page_stream(path: Path) -> str:
    """The page's content stream: KiCad writes one, flate-compressed, opening with its `cm`
    (the glyphs of its stroke font are streams of their own)."""
    data = path.read_bytes()
    streams = []
    for m in re.finditer(rb"stream\r?\n", data):
        end = data.find(b"endstream", m.end())
        try:
            streams.append(zlib.decompress(data[m.end():end]).decode("latin-1"))
        except zlib.error:
            continue
    page = [s for s in streams if re.match(rf"{_NUM} 0 0 {_NUM} 0 0 cm", s)]
    assert len(page) == 1, f"{len(page)} page streams"
    return page[0]


def filled_paths(stream: str) -> int:
    """How many paths the stream fills (`f`, `f*`, `b`, `b*`, `B`, `B*`)."""
    return len(re.findall(r"(?<=\s)(?:[fbB]\*?)(?=\s)", stream))


def pdf_page(path: Path) -> tuple[tuple[float, float], list[tuple[float, float, float, float]]]:
    """((width, height) of the page, every axis-aligned rectangle stroked on it as one closed
    path, (x0, y0, x1, y1)), all in mm with y up, as PDF has it, scaled by the page stream's
    `cm`."""
    data = path.read_bytes()
    box = [float(v) for v in re.search(rb"/MediaBox \[([^\]]*)\]", data).group(1).split()]
    pt = 25.4 / 72
    page = page_stream(path)
    k = float(page.split()[0]) * pt
    rects = []
    for p in _PATH.finditer(page):
        pts = [(float(x) * k, float(y) * k)
               for x, y in re.findall(rf"({_NUM}) ({_NUM}) [ml]", p.group(1))]
        xs, ys = {round(x, 3) for x, _ in pts}, {round(y, 3) for _, y in pts}
        if len(xs) == 2 and len(ys) == 2 and pts[0] == pts[-1] and len(set(pts)) == 4:
            rects.append((min(xs), min(ys), max(xs), max(ys)))
    return ((box[2] - box[0]) * pt, (box[3] - box[1]) * pt), rects


def fab_references(fps: dict[str, dict]) -> dict[str, tuple[float, float, float]]:
    """{reference: (x, y, size)} of each footprint's `${REFERENCE}` text on F.Fab, on the board
    (mm, y down): the footprint's position plus the text's offset turned by the footprint's
    rotation (KiCad: anticlockwise seen from the top, y down), and the text height."""
    out = {}
    for ref, f in fps.items():
        m = re.search(r'\(fp_text user "\$\{REFERENCE\}"\s*\(at (\S+) (\S+?)(?: \S+?)?\)'
                      r'\s*(?:\(unlocked yes\)\s*)?\(layer "F\.Fab"\)(.*?)\n\t\t\)', f["block"], re.S)
        if not m:
            continue
        dx, dy = float(m.group(1)), float(m.group(2))
        size = float(re.search(r"\(size (\S+) \S+\)", m.group(3)).group(1))
        a = math.radians(f["rot"])
        out[ref] = (f["x"] + dx * math.cos(a) + dy * math.sin(a),
                    f["y"] - dx * math.sin(a) + dy * math.cos(a), size)
    return out


def drawing_frame(pdf: Path):
    """(page size, the board outline, every other rectangle around it, the scale) of an
    assembly drawing. The outline is the one rectangle drawn in the board's own proportions; a
    drawing sheet's border or title block would be a rectangle enclosing it."""
    page, rects = pdf_page(pdf)
    w, h = OUTLINE
    outline = [r for r in rects if abs((r[2] - r[0]) / w - (r[3] - r[1]) / h) < 1e-3 * (r[2] - r[0]) / w]
    assert len(outline) == 1, outline
    outline = outline[0]
    around = [r for r in rects if r[0] < outline[0] and r[1] < outline[1]
              and r[2] > outline[2] and r[3] > outline[3]]
    return page, outline, around, (outline[2] - outline[0]) / w


#: The smallest reference the drawing may print, on its own paper (fix round 2, controller).
MIN_REFERENCE_MM = 1.5


def test_the_assembly_drawing_is_scaled_so_every_reference_reads():
    """Fix rounds 2 and 3: the drawing is autoscaled and centred on the board's paper (A3), with
    no drawing sheet (fix round 3: KiCad's autoscale does not keep the title block clear of the
    board, and it covered the lower-right corner), so the smallest BOM reference on F.Fab prints
    at least 1.5 mm tall. The scale is read from the PDF (the outline's width on paper over the
    board's 96 mm), the text heights from the board. No drill mark covers a reference."""
    page, outline, around, scale = drawing_frame(FAB / "shook-assembly-top.pdf")
    assert (round(page[0]), round(page[1])) == (420, 297), "not the board's A3 paper"
    assert around == [], f"a border or title block around the board: {around}"
    centre = ((outline[0] + outline[2]) / 2, (outline[1] + outline[3]) / 2)
    assert abs(centre[0] - page[0] / 2) < 0.5 and abs(centre[1] - page[1] / 2) < 0.5, centre
    fps = board_footprints()
    way = {x for r in bom() for x in refs(r["Designator"])}
    at = fab_references({x: fps[x] for x in way})
    assert set(at) == way
    ref, (_, _, smallest) = min(at.items(), key=lambda kv: kv[1][2])
    assert smallest * scale >= MIN_REFERENCE_MM, (
        f"{ref}: {smallest} mm on the board, {smallest * scale:.2f} mm at scale {scale:.4f}")
    # drill marks are the only fills KiCad would write here, and they print over the
    # references of the through-hole parts (JP1, JP2, RV1, SW1): the drawing carries none
    assert filled_paths(page_stream(FAB / "shook-assembly-top.pdf")) == 0


def test_the_frame_check_sees_a_border_and_a_drill_mark():
    """Controls: a rectangle around the outline is reported, as a drawing sheet's border would
    be; and the fill count sees a drill mark (KiCad's form: a closed curve, filled and
    stroked)."""
    k = 72 / 25.4 / 0.0072                   # mm -> the page stream's units, as KiCad scales it
    def rect(x0, y0, x1, y1):
        return (f"{x0 * k:.3f} {y0 * k:.3f} m\n{x1 * k:.3f} {y0 * k:.3f} l\n"
                f"{x1 * k:.3f} {y1 * k:.3f} l\n{x0 * k:.3f} {y1 * k:.3f} l\n"
                f"{x0 * k:.3f} {y0 * k:.3f} l\nS\n")
    stream = "0.0072 0 0 0.0072 0 0 cm\n" + rect(66, 50, 354, 248) + rect(10, 10, 410, 287)
    with tempfile.TemporaryDirectory() as d:
        pdf = Path(d) / "f.pdf"
        pdf.write_bytes(b"%PDF-1.5\n/MediaBox [0 0 1190.52 841.896]\n1 0 obj << >>\nstream\n"
                        + zlib.compress(stream.encode()) + b"\nendstream\n")
        _, outline, around, scale = drawing_frame(pdf)
    assert len(around) == 1 and abs(scale - 3.0) < 1e-3, (around, scale)
    assert filled_paths("q\n1 0 0 1 0 0 cm\n0 0 m 1 0 1 1 1 1 c b\nS\n") == 1


def reference_boxes(pdf: Path) -> list[tuple[str, float, float, float, float]]:
    """(word, xMin, yMin, xMax, yMax) of every word of a drawing, as `pdftotext -bbox` gives
    them: the box of each string as its font draws it, taller than the strokes, so a near miss
    counts too."""
    out = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True,
                         check=True).stdout
    return [(m.group(5), *map(float, m.group(1, 2, 3, 4))) for m in re.finditer(
        r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', out)]


def overlapping(boxes) -> list[tuple[str, str]]:
    """Every pair of boxes that overlap."""
    return [(a[0], b[0]) for i, a in enumerate(boxes) for b in boxes[i + 1:]
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]]


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext not on PATH")
def test_no_two_references_on_the_drawing_overlap():
    """Fix round 3: on the drawing every reference stands clear of every other (H1's, the
    captive bolt on U5, overstruck U5's), and its words are exactly the BOM's designators: every
    one present, and none of a part nobody assembles (H1-H4, TP1, TP2: the board generator gives
    them no Fab reference, gen_shook_pcb.fab_references())."""
    boxes = reference_boxes(FAB / "shook-assembly-top.pdf")
    way = {x for r in bom() for x in refs(r["Designator"])}
    words = [b[0] for b in boxes]
    assert len(words) == len(set(words)), "a reference printed twice"
    assert set(words) == way, (f"missing: {sorted(way - set(words))}; "
                               f"not a BOM designator: {sorted(set(words) - way)}")
    assert overlapping(boxes) == []


def test_overlap_check_sees_two_texts_on_one_place():
    """Control: two boxes that share a corner region are caught, two side by side are not."""
    boxes = [("U5", 10, 10, 20, 18), ("H1", 15, 14, 25, 22), ("C1", 30, 10, 40, 18),
             ("C2", 40, 10, 50, 18)]
    assert overlapping(boxes) == [("U5", "H1")]


# ---- PCBWay's turnkey BOM ---------------------------------------------------------------------
def test_pcbway_bom_header_and_lines():
    first = (FAB / "shook-bom-pcbway.csv").read_text().splitlines()[0]
    assert first == BOM_HEADER
    b = bom()
    assert [int(r["Line#"]) for r in b] == list(range(1, len(b) + 1))
    assert all(int(r["Qty"]) == len(refs(r["Designator"])) for r in b)
    assert {r["Type"] for r in b} == {"SMD", "THT"}
    assert {r["Substitutes"] for r in b} == {"Yes", "No"}, "Substitutes is never blank"
    first = (FAB / "shook-cpl-pcbway.csv").read_text().splitlines()[0]
    assert first == CPL_HEADER


def test_pcbway_bom_is_every_fitted_part_and_no_test_pad_or_hole():
    """Turnkey: every pcbway and hand-fit part once, through-hole parts included (the BNC, the
    film capacitors, the connectors, the switches, the trimmer); no-part rows (TP1, TP2, bare
    pads) and the board-only mounting holes H1-H4 never."""
    m = map_row_of()
    fitted = {x for x, r in m.items() if r["Placement"] in ("pcbway", "hand-fit")
              and r["PCBWay"] != "off"}
    way = [x for r in bom() for x in refs(r["Designator"])]
    assert len(way) == len(set(way))
    assert set(way) == fitted and len(way) == 159
    assert not set(way) & {"TP1", "TP2", "H1", "H2", "H3", "H4"}
    tht = {x for r in bom() if r["Type"] == "THT" for x in refs(r["Designator"])}
    fps = board_footprints()
    plated = {x for x in way if re.search(r'\(pad "[^"]*" thru_hole ', fps[x]["block"])}
    assert plated and tht == plated, "THT is every BOM part with a plated through-hole pad"


def test_pcbway_bom_agrees_with_the_parts_map_and_the_board():
    """Each line is the map's: MPN, Manufacturer, Package (the footprint), Substitutes, its
    Line number (the map numbers lines the way the exporter does), and the Type the board's own
    footprint attribute gives. The Description is wl-sync's derivation, kind by designator
    prefix then the Spec, else the Values joined, and it is the map's Description, exactly, on
    every row of the line (fix round 1: JP1 and JP2, one part, carry the merged line's)."""
    assert ef.KINDS == EXPORT_KINDS
    m, fps = map_row_of(), board_footprints()
    values = {x: r["Value"] for r in the_map() for x in refs(r["Designators"])}
    for line in bom():
        xs = refs(line["Designator"])
        first = m[xs[0]]
        for x in xs:
            r = m[x]
            assert (line["MPN"], line["Manufacturer"]) == (r["MPN"], r["Manufacturer"]), x
            assert line["Package"] == r["Package"] == r["Footprint"], x
            assert line["Substitutes"] == r["Substitutes"], x
            assert line["Line#"] == r["Line"], x
            assert line["Type"] == r["Type"] == {"smd": "SMD", "through_hole": "THT"}[fps[x]["attr"]], x
        prefix = re.match(r"[A-Za-z]+", xs[0]).group(0)
        vals = list(dict.fromkeys(values[x] for x in xs))
        assert line["Description"] == f"{EXPORT_KINDS.get(prefix, 'Part')}, " \
                                      f"{first['Spec'] or ' / '.join(vals)}", xs
        for x in xs:
            assert line["Description"] == m[x]["Description"], x
    mpns = [r["MPN"] for r in bom()]
    assert len(mpns) == len(set(mpns)), "one line per MPN"


def test_alternates_reach_pcbway_named_and_closed():
    """A row with checked alternates is Substitutes=Yes, and its Description -- the Spec -- names
    every alternate and ends "only", so PCBWay may use those parts and no other."""
    b = bom_by_ref()
    seen = 0
    for r in the_map():
        if not r["Alternate MPN"]:
            continue
        seen += 1
        line = b[refs(r["Designators"])[0]]
        assert line["Substitutes"] == "Yes" and line["Description"].endswith(" only"), r["MPN"]
        for alt in r["Alternate MPN"].split(" | "):
            assert alt in line["Description"], (r["MPN"], alt)
    assert seen > 0


def test_no_mpn_count_is_the_maps_and_none_is_hidden():
    """The map's NO MPN count (test_parts_map.NO_MPN_ROWS, 0 today) is the number of BOM lines
    with an empty MPN, each flagged in its Description; the marker itself never reaches PCBWay."""
    b = bom()
    assert sum(1 for r in b if not r["MPN"]) == NO_MPN_ROWS
    for r in b:
        assert (r["MPN"] == "") == r["Description"].startswith("NO MPN"), r
        assert (r["MPN"] == "") == (r["Manufacturer"] == ""), r
        assert r["MPN"] != "NO MPN" and "PENDING" not in r["MPN"].upper(), r


# ---- PCBWay's centroid -------------------------------------------------------------------------
def test_cpl_is_the_boms_smd_parts_only():
    """PCBWay: "Only surface mounting parts are listed in the Centroid" (assembly file
    requirements, read 2026-12-07); its SMT ordering guide: "THT designators can be excluded".
    wl-sync's rule, kept: the BOM's SMD parts, in designator order, and nothing else."""
    smd = sorted((x for r in bom() if r["Type"] == "SMD" for x in refs(r["Designator"])),
                 key=ref_key)
    cpl = [r["Designator"] for r in rows(FAB / "shook-cpl-pcbway.csv")]
    assert cpl == smd and len(cpl) == 137


def placement_mismatches(cpl: list[dict], fps: dict[str, dict]) -> list[str]:
    """Where a centroid row is not where, or not turned as, the board places the footprint."""
    out = []
    for r in cpl:
        f = fps[r["Designator"]]
        x, y = to_board(float(r["Mid X"].removesuffix("mm")), float(r["Mid Y"].removesuffix("mm")))
        if abs(x - f["x"]) > 1e-4 or abs(y - f["y"]) > 1e-4:
            out.append(f"{r['Designator']}: at {x}, {y} on the board; board {f['x']}, {f['y']}")
        if abs((float(r["Rotation"]) - f["rot"] + 180) % 360 - 180) > 1e-6:
            out.append(f"{r['Designator']}: rotation {r['Rotation']}; board {f['rot']:g}")
        if r["Layer"] != {"F.Cu": "Top", "B.Cu": "Bottom"}[f["layer"]]:
            out.append(f"{r['Designator']}: layer {r['Layer']}; board {f['layer']}")
    return out


#: The families plan Review Focus 2 names (diodes, LEDs, SOT-23, the ADXL354 LCC, the 0.65 mm
#: parts) and the other packages with a pin 1: every part here whose orientation matters.
POLARIZED = ("D_*", "LED_*", "SOT-23*", "TSOT-23*", "SOIC-*", "MSOP-*", "VSSOP-*",
             "ADXL354_LCC14")


def test_every_polarized_part_is_turned_as_the_board_turns_it():
    """Every centroid row -- the polarized parts among them -- carries the board's position,
    side and rotation, with no per-fab offset (wl-sync applies none for PCBWay). PCBWay's only
    published convention is that rotation is "a 0 to 360 degree value", "referenced from a top
    point of view" for both sides (help center, "How to create a Centroid File ...", "Last
    updated on 26/02/2024", read 2026-12-07); it states neither the zero nor the sense, and its
    SMT ordering guide says a direction "different from the PCBWay convention ... needs to be
    clarified with us". The file therefore carries KiCad's own orientation (degrees,
    anticlockwise seen from the top, zero at the footprint's library orientation), to be
    checked in PCBWay's placement preview (Task 7's README)."""
    cpl = rows(FAB / "shook-cpl-pcbway.csv")
    fps = board_footprints()
    pol = [r for r in cpl if any(fnmatchcase(fps[r["Designator"]]["lib"].split(":")[1], p)
                                 for p in POLARIZED)]
    names = {r["Designator"] for r in pol}
    smd = {x for r in bom() if r["Type"] == "SMD" for x in refs(r["Designator"])}
    on_board = {x for x in smd if any(fnmatchcase(fps[x]["lib"].split(":")[1], p)
                                      for p in POLARIZED)}
    assert names == on_board, "the centroid lacks a polarized SMD part the board has"
    diodes_ics_transistors = {x for x in smd if re.fullmatch(r"(?:D|U|Q)\d+", x)}
    assert diodes_ics_transistors and diodes_ics_transistors <= names, (
        f"POLARIZED misses: {sorted(diodes_ics_transistors - names, key=ref_key)}")
    assert {r["Rotation"] for r in pol} != {"0"}, "nothing turned: the check would be blind"
    assert placement_mismatches(cpl, fps) == []


def test_rotation_check_sees_a_turned_part():
    """Control: one polarized part turned 180 degrees, and one moved 0.01 mm, are caught."""
    cpl = rows(FAB / "shook-cpl-pcbway.csv")
    fps = board_footprints()
    d = next(i for i, r in enumerate(cpl) if r["Designator"] == "D1")
    turned = [dict(r) for r in cpl]
    turned[d]["Rotation"] = f"{(float(turned[d]['Rotation']) + 180) % 360:g}"
    assert [s.split(":")[0] for s in placement_mismatches(turned, fps)] == ["D1"]
    moved = [dict(r) for r in cpl]
    moved[d]["Mid X"] = f"{float(moved[d]['Mid X'][:-2]) + 0.01:.4f}mm"
    assert [s.split(":")[0] for s in placement_mismatches(moved, fps)] == ["D1"]


def test_position_file_is_kicads_for_every_placed_footprint():
    """shook-pos.csv is kicad-cli's own position file (CSV, mm, both sides, drill/place origin:
    PCBWay's KiCad 9.0 guide, Placement-dialog screenshot): every footprint the board does not
    keep out of position files, each where the board puts it."""
    first = (FAB / "shook-pos.csv").read_text().splitlines()[0]
    assert first == "Ref,Val,Package,PosX,PosY,Rot,Side"
    pos = {r["Ref"] for r in rows(FAB / "shook-pos.csv")}
    fps = board_footprints()
    assert pos == {x for x, f in fps.items() if "exclude_from_pos_files" not in f["attr"]}
    assert len(pos) == 159
    for r in rows(FAB / "shook-pos.csv"):
        x, y = to_board(float(r["PosX"]), float(r["PosY"]))
        f = fps[r["Ref"]]
        assert abs(x - f["x"]) < 1e-4 and abs(y - f["y"]) < 1e-4, r


# ---- the exporter's refusals, no KiCad ------------------------------------------------------
PART = [{"Reference": "R1", "Value": "10k", "Footprint": "L:R_0603_1608Metric", "DNP": ""}]
POS = [{"Ref": "R1", "PosX": "1", "PosY": "2", "Side": "top", "Rot": "0"}]
ROW = {"Value": "10k", "Footprint": "R_0603*", "Placement": "pcbway", "MPN": "X",
       "Manufacturer": "M", "Note": "", "PCBWay": "", "Substitutes": "No", "Spec": "",
       "Status": "Active"}


def test_assign_refuses_an_unmapped_part_and_a_map_that_would_fit_a_dnp_part():
    pmap = [{"Value": "10k", "Footprint": "R_0603*", "Placement": "pcbway"},
            {"Value": "X", "Footprint": "*", "Placement": "dnp"}]
    with pytest.raises(ef.FabError, match="no row"):
        ef.assign([{**PART[0], "Value": "22k"}], pmap)
    with pytest.raises(ef.FabError, match="DNP"):
        ef.assign([{**PART[0], "Reference": "R2", "Value": "X"}], pmap)
    got = ef.assign([{**PART[0], "Reference": "R3", "DNP": "DNP"}], pmap)
    assert ef.placement({"DNP": "DNP"}, got["R3"]) == "dnp"


def test_read_map_takes_pcbway_and_refuses_jlc_and_pending(tmp_path):
    """The local placement class is `pcbway` where wl-sync's is `jlc`; `jlc` is refused, as is
    any PENDING marker (an MPN not yet chosen must be NO MPN, counted, never a placeholder)."""
    def write(**kw):
        p = tmp_path / "map.csv"
        r = {**ROW, **kw}
        with p.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(r))
            w.writeheader()
            w.writerow(r)
        return p
    assert ef.read_map(write())[0]["Placement"] == "pcbway"
    with pytest.raises(ef.FabError, match="placement"):
        ef.read_map(write(Placement="jlc"))
    with pytest.raises(ef.FabError, match="PENDING"):
        ef.read_map(write(MPN="PENDING"))
    with pytest.raises(ef.FabError, match="PENDING"):
        ef.read_map(write(Status="pending"))
    assert len(ef.read_map(MAP)) == len(the_map())


def test_pcbway_refuses_a_line_without_substitutes_or_a_yes_without_spec(tmp_path):
    for sub, spec, msg in (("", "", "Yes or No"), ("Yes", "", "Spec")):
        with pytest.raises(ef.FabError, match=msg):
            ef.pcbway(PART, [dict(ROW, Substitutes=sub, Spec=spec)], POS, {"R1": "SMD"}, tmp_path)
    got = ef.pcbway(PART, [dict(ROW, Substitutes="Yes", Spec="10k, 1%")], POS, {"R1": "SMD"},
                    tmp_path)
    assert got["pcbway_parts"] == 1
    line = rows(tmp_path / "shook-bom-pcbway.csv")[0]
    assert (line["Description"], line["Substitutes"]) == ("Resistor, 10k, 1%", "Yes")
    got = ef.pcbway(PART, [dict(ROW, PCBWay="off")], POS, {"R1": "SMD"}, tmp_path)
    assert got["pcbway_off"] == ["R1"] and got["pcbway_parts"] == 0


def test_pcbway_refuses_one_mpn_under_two_specs(tmp_path):
    """Fix round 2: two map rows on one MPN line must state one Spec, or the line's Description
    would be whichever row came first. Control: the same Spec gives one line of two."""
    parts = PART + [{"Reference": "R2", "Value": "10.0k", "Footprint": "L:R_0603_1608Metric",
                     "DNP": ""}]
    pos = POS + [{"Ref": "R2", "PosX": "3", "PosY": "4", "Side": "top", "Rot": "0"}]
    first = dict(ROW, Substitutes="Yes", Spec="10k ohm 1 %")
    second = dict(first, Value="10.0k", Spec="10.0k ohm 1 %")
    with pytest.raises(ef.FabError, match="Spec"):
        ef.pcbway(parts, [first, second], pos, {"R1": "SMD", "R2": "SMD"}, tmp_path)
    got = ef.pcbway(parts, [first, dict(second, Spec=first["Spec"])], pos,
                    {"R1": "SMD", "R2": "SMD"}, tmp_path)
    assert (got["pcbway_lines"], got["pcbway_parts"]) == (1, 2)


def test_no_mpn_is_a_blank_mpn_flagged_and_counted(tmp_path):
    got = ef.pcbway(PART, [dict(ROW, MPN="NO MPN", Manufacturer="", Note="none listed")], POS,
                    {"R1": "SMD"}, tmp_path)
    assert got["pcbway_no_mpn"] == ["R1"]
    line = rows(tmp_path / "shook-bom-pcbway.csv")[0]
    assert line["MPN"] == "" and line["Manufacturer"] == ""
    assert line["Description"] == "NO MPN in the sources: Resistor, 10k. none listed"
    assert rows(tmp_path / "shook-cpl-pcbway.csv")[0]["Designator"] == "R1"


def test_cpl_leaves_out_tht_and_no_part(tmp_path):
    parts = PART + [{"Reference": "J1", "Value": "BNC", "Footprint": "L:BNC", "DNP": ""},
                    {"Reference": "TP1", "Value": "pad", "Footprint": "L:TP", "DNP": ""}]
    pmap = [ROW, dict(ROW, Value="BNC", Footprint="BNC", MPN="B"),
            dict(ROW, Value="pad", Footprint="TP", Placement="no-part", MPN="")]
    pos = POS + [{"Ref": "J1", "PosX": "5", "PosY": "6", "Side": "top", "Rot": "90"}]
    got = ef.pcbway(parts, pmap, pos, {"R1": "SMD", "J1": "THT", "TP1": "SMD"}, tmp_path)
    assert (got["pcbway_parts"], got["pcbway_smd"]) == (2, 1)
    assert [r["Designator"] for r in rows(tmp_path / "shook-cpl-pcbway.csv")] == ["R1"]
    assert {r["Designator"] for r in rows(tmp_path / "shook-bom-pcbway.csv")} == {"R1", "J1"}


def test_footprint_types_reads_the_attribute_then_the_pads():
    text = ("\t(footprint \"L:A\"\n\t\t(property \"Reference\" \"U1\")\n\t\t(attr smd)\n\t)\n"
            "\t(footprint \"L:B\"\n\t\t(property \"Reference\" \"J1\")\n\t\t(attr through_hole)\n\t)\n"
            "\t(footprint \"L:C\"\n\t\t(property \"Reference\" \"H1\")\n"
            "\t\t(attr exclude_from_pos_files exclude_from_bom)\n\t\t(pad \"\" np_thru_hole circle)\n\t)\n")
    assert ef.footprint_types(text) == {"U1": "SMD", "J1": "THT", "H1": "THT"}


def test_back_parts_are_read_from_each_footprints_own_layer():
    """Fix round 2: has_back_parts() reads each footprint's own `(layer ...)` token, wherever
    the file's layout puts it. Controls: a back footprint written on one line, or with another
    token before its layer, is found; a front footprint whose graphic or pad sits on B.Cu is
    not; and the board has none."""
    front = ('\t(footprint "L:F"\n\t\t(layer "F.Cu")\n\t\t(uuid "a")\n'
             '\t\t(fp_line (start 0 0) (end 1 1) (layer "B.Cu"))\n'
             '\t\t(pad "1" smd rect (at 0 0) (size 1 1) (layers "B.Cu"))\n\t)\n')
    assert not ef.has_back_parts(front)
    assert ef.has_back_parts(front + '\t(footprint "L:B" (layer "B.Cu") (at 1 2))\n')
    assert ef.has_back_parts(front + '\t(footprint "L:B"\n\t\t(uuid "b")\n'
                                     '\t\t(property "Reference" "R9" (layer "F.Cu"))\n'
                                     '\t\t(layer "B.Cu")\n\t)\n') is True
    assert ef.has_back_parts('(kicad_pcb (footprint "L:B"\n  (layer\n   "B.Cu")))')
    with pytest.raises(ef.FabError, match="layer"):
        ef.has_back_parts('\t(footprint "L:X"\n\t\t(at 0 0)\n\t)\n')
    assert not ef.has_back_parts(BOARD.read_text())


def test_the_exporter_never_refills_zones(monkeypatch, tmp_path):
    """wl-sync's rule, kept: the board's fills are the routing driver's, so the exporter plots
    them as committed. PCBWay's guide ticks "Check zone fills before plotting"; that one setting
    is not followed. Every kicad-cli call is recorded and none may refill."""
    calls = []
    monkeypatch.setattr(ef, "kicad_cli", lambda *a: calls.append(a))
    for step in (ef.gerbers, ef.drills):
        with pytest.raises(ef.FabError):          # the fake writes nothing
            step(BOARD, tmp_path)
    flags = [x for a in calls for x in a if x.startswith("--")]
    assert calls and not [x for x in flags if "zone" in x or "fill" in x], flags
    gerber_call = calls[0]
    assert "--subtract-soldermask" not in gerber_call and "--no-netlist" not in gerber_call
    assert {"--no-x2", "--no-protel-ext", "--use-drill-file-origin"} <= set(gerber_call)
    drill_call = calls[1]
    assert "--excellon-separate-th" not in drill_call and "--generate-map" not in drill_call
    i = drill_call.index("--drill-origin")
    assert drill_call[i + 1] == "plot", "the drill file must share the Gerbers' origin"


# ---- the exporter itself, with KiCad ------------------------------------------------------------
@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    board_before = BOARD.read_bytes()
    out = tmp_path_factory.mktemp("fab")
    summary = ef.export(out=out)
    again = tmp_path_factory.mktemp("fab2")
    ef.export(out=again)
    assert BOARD.read_bytes() == board_before, "the export changed the board"
    return out, again, summary


@KICAD
def test_export_writes_the_expected_files_and_reports(fresh):
    out, _, summary = fresh
    have = sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file())
    assert have == ef.expected_files()
    assert summary["pcbway_parts"] == 159 and summary["pcbway_smd"] == 137
    assert summary["pcbway_lines"] == len(rows(out / "shook-bom-pcbway.csv"))
    assert len(summary["pcbway_no_mpn"]) == NO_MPN_ROWS
    assert summary["pcbway_off"] == []


@KICAD
def test_two_runs_give_the_same_bytes(fresh):
    out, again, _ = fresh
    differ = [f for f in ef.expected_files() if (out / f).read_bytes() != (again / f).read_bytes()]
    assert not differ, differ


@KICAD
def test_committed_outputs_are_the_boards(fresh):
    """Regenerated from the committed board, schematic and map, every output is byte-identical to
    the committed one: no fab file is stale."""
    out, _, _ = fresh
    stale = [f for f in ef.expected_files() if (out / f).read_bytes() != (FAB / f).read_bytes()]
    assert not stale, f"stale fab outputs (run python3 hardware/gen/export_fab.py): {stale}"
