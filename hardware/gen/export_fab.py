# Ported from wl-sync @ 6548c0a9dfd10be3a451718410f8aa048d45d576 (hardware/gen/export_fab.py,
# the last commit that changed it: "fab: J19 is Amphenol L717SDC37P1BCH4F (1B: 10.3 mm
# backset, 2.84 mm rows)"; wl-sync origin/main was a49ee29aa32b450192996dac60505ea4941e5253
# when it was copied, 2026-12-07, wl-xshook fab-prep Task 6). Do not change the shared parts
# here without back-porting: fixes found here belong upstream, and drift between the two
# copies is the failure mode this note exists to make visible.
#
#   diff <(git -C ../wl-sync show 6548c0a9dfd10be3a451718410f8aa048d45d576:hardware/gen/export_fab.py) \
#        hardware/gen/export_fab.py
#
# Unlike kicad_sch.py and silk_art.py this copy is not verbatim: wl-xshook orders from PCBWay
# alone (owner, 2026-12-06), so the diff above shows these local changes, each on purpose:
#   1. Names and paths: shook, hardware/shook/, fab/parts-map.csv.
#   2. JLCPCB's files are gone: bom_cpl() (its BOM, CPL and sourcing list), jlc_mpn() and the
#      "JLC MPN" column. The zip is shook-gerber.zip, not -jlc.
#   3. Gerber and drill settings are PCBWay's KiCad 9.0 guide's, not JLCPCB's KiCad 8 guide's
#      (the docstring lists them and every difference). Kept from wl-sync on purpose: the
#      no-refill rule and the fixed stamps.
#   4. The drill/place origin (fab-prep Task 6 fix round 1, controller ruling): the board sets
#      it at its lower-left corner (gen_shook_pcb.py), PCBWay's centroid frame, and every file
#      is plotted from it -- the drill file too (`--drill-origin plot`, where PCBWay's
#      screenshot shows Absolute), or it would not line up. check_place_origin() refuses a
#      board whose origin is anywhere else.
#   5. read_map(): the placement class `pcbway` stands where wl-sync's `jlc` stands (the parts
#      map's own class, fab-prep Task 5); `jlc` is refused. A PENDING marker in MPN or Status
#      is refused.
#   6. pcbway(): the map writes "NO MPN" where wl-sync leaves the cell empty (Task 5's map,
#      counted by tests/test_parts_map.py); it is read as an empty MPN, so the line keeps
#      wl-sync's "NO MPN in the sources" flag. Placement `pcbway` replaces `jlc`.
#   7. pcbway() refuses two map rows on one MPN line whose Spec differs (fab-prep Task 6 fix
#      round 2): wl-sync takes the first row's Spec as the line's Description and drops the
#      other silently. A BACK-PORT CANDIDATE for wl-sync.
#   8. KINDS gains JP "Jumper" and RV "Trimmer" (fab-prep Task 6 fix round 1, controller
#      ruling): wl-sync's table has neither, so JP1/JP2 and RV1 read "Part, ...". A BACK-PORT
#      CANDIDATE for wl-sync. The map's Description is checked against this exact table
#      (tests/test_parts_map.py EXPORT_KINDS mirrors it), so the two change together.
#   9. assembly(), has_back_parts() and fix_pdf_stamp(): a top assembly drawing,
#      shook-assembly-top.pdf, for the designators the silkscreen hides (fab-prep Task 6 fix
#      rounds 1-3): Edge.Cuts and F.Fab only, autoscaled and centred on the board's paper, with
#      no drawing sheet and no drill marks. A bottom one only if a part sits on
#      the back, which has_back_parts() reads from each footprint's own (layer ...) token. Its
#      one write-time stamp is fixed like the others.
#  10. main()'s summary line: wl-sync's names the JLCPCB BOM lines, the parts JLCPCB places and
#      the count by placement; this one names the PCBWay lines, parts and SMD count, then the
#      NO MPN count with its references, and the parts off the turnkey order. The file count
#      includes the bottom drawing when there is one.
"""Fabrication and assembly outputs for the shook board, for PCBWay (fab-prep Task 6; ported
from wl-sync's breakout exporter, see the header above).

    python3 hardware/gen/export_fab.py [--board BOARD] [--schematic SCH] [--out DIR] [--parts MAP]

Writes, from the routed board, its schematic and the parts map, into hardware/shook/fab/ by
default:

    gerber/shook-*.gbr           11 Gerbers: F.Cu, In1.Cu, In2.Cu, B.Cu, both pastes, both
                                 silkscreens, both masks, Edge.Cuts; and the job file
    gerber/shook.drl             Excellon, plated and unplated holes in one file
    shook-gerber.zip             gerber/ zipped, for PCBWay's upload
    shook-assembly-top.pdf       the top assembly drawing: the outline and F.Fab, every
                                 part's reference, autoscaled on the board's A3 sheet (and
                                 shook-assembly-bottom.pdf, only if a part sits on the back:
                                 none does)
    shook-pos.csv                KiCad's position file, every placed footprint (mm)
    shook-bom-pcbway.csv         PCBWay's turnkey BOM: Line#, Qty, Designator, MPN,
                                 Manufacturer, Description, Package, Type (SMD/THT),
                                 Substitutes (Yes/No); every fitted part, connectors and
                                 through-hole parts included, but the map's `PCBWay` "off" rows
    shook-cpl-pcbway.csv         PCBWay's centroid: Designator, Mid X, Mid Y, Layer,
                                 Rotation (mm), the BOM's SMD parts only

The settings follow PCBWay's own guide, "How to Export Gerber, Drill Files, BOM, and
Pick-and-Place Files in KiCad 9.0" (pcbway.com/helpcenter/generate_gerber/How_to_Export_Gerber__
BOM__and_Pick_and_Place_Files_in_KiCad_9_0.html, "Last updated on 11/09/2025", read 2026-12-07).
Its settings are in its screenshots only:
  - Plot: F.Cu, B.Cu, F/B.Paste, F/B.Silkscreen, F/B.Mask, Edge.Cuts (a two-layer demo; this
    board's In1.Cu and In2.Cu are added); drawing sheet off; soldermask NOT subtracted from
    silkscreen; drill/place file origin on; Protel extensions off; Gerber job file on;
    coordinate format 4.6, mm; extended X2 off; netlist attributes on; aperture macros on.
  - Drill: Excellon; mirror Y off; minimal header off; "PTH and NPTH in single file" on (the
    box the screenshot outlines in red); alternate drill mode for oval holes off (the board
    has no oval hole, so this changes nothing); millimetres; decimal zeros; map off. The
    screenshot's origin is Absolute; here it is the drill/place origin, as below.
  - Placement: CSV, millimetres, every footprint (neither "only SMD" nor "exclude through
    hole"), drill/place file origin on. The guide writes front and back to two files; this
    board places nothing on the back, and the position file here is one file of both sides,
    as wl-sync writes it.
Where this departs from wl-sync, which followed JLCPCB's KiCad 8 guide (jlcpcb.com/help, read
2026-12-05): Protel extensions (wl-sync on), soldermask subtracted from silkscreen (wl-sync on),
netlist attributes (wl-sync off), drill/place origin for the Gerbers and the position file
(wl-sync absolute), PTH and NPTH (wl-sync two files) and the drill map (wl-sync writes one).

One departure from PCBWay's guide, on purpose and kept from wl-sync: the guide ticks "Check
zone fills before plotting". The board's fills are the routing driver's; a refill rewrites them,
so this never refills and plots the fills as committed.

The origin. PCBWay puts the centroid's origin at the board's lower-left corner: "The board's
origin is defined as the (0, 0) value" and "Even the reverse side of the board uses the lower
left corner as the origin's reference point" (help center, "How to create a Centroid File
...", last updated 26/02/2024), and for KiCad, "place the origin at the bottom left corner of
the PCB board frame" (help center, "Generate Position File Centroid File in Kicad", last updated
16/07/2024); both read 2026-12-07. The board's drill/place origin is set there by its generator
(gen_shook_pcb.py, fab-prep Task 6 fix round 1), and the Gerbers, the position file and -- unlike
the guide's screenshot, which drills from Absolute -- the drill file are all plotted from it, so
every file shares one frame: x to the right and y up from the lower-left corner, the board
spanning (0, 0) to (96, 66). check_place_origin() refuses a board whose origin is not the lower-
left corner of its Edge.Cuts outline.

The assembly drawing. PCBWay: "designators in pick&place file should match the designators in
silkscreen layer or assembly drawing file" ("The Necessary Files & Info for Assembly Orders",
pcbway.com/smt_ordering_guide.html, read 2026-12-07). The silkscreen hides the references it
has no clear place for, so shook-assembly-top.pdf (kicad-cli pcb export pdf: Edge.Cuts and
F.Fab, black and white, no property pop-ups, autoscaled and centred on the board's A3 paper)
names every part from its F.Fab reference text, and only the parts PCBWay assembles: the board
generator gives the mounting holes and test pads no Fab reference
(gen_shook_pcb.fab_references()). F.SilkS is left out: it would print a second copy of each
visible reference, and the Task 6 review found those colliding (C27/D3, C31/D5, JP2/U9). So is
the drawing sheet: autoscale does not keep its title block clear, and it covered the board's
lower-right corner. So are the drill marks, which would print over the references of the
through-hole parts. Autoscale puts the outline at 3.49x on A3, and the generator raises every
Fab reference to at least 0.5 mm (gen_shook_pcb.FAB_REF_MIN_MM), so the smallest prints 1.75 mm
tall. A bottom drawing is written only when a part sits on the back. The PDF's one write-time
stamp, /CreationDate, is a fixed-width string in KiCad's PDF and is rewritten to STAMP's date
at the same width, so the cross-reference offsets stay valid and the bytes repeat.

The parts come from hardware/shook/fab/parts-map.csv (fab-prep Task 5), the hand-kept map from
each part (Value and Footprint, each an fnmatch pattern, first row that matches) to its maker
part and who places it: `pcbway` (PCBWay buys and places it), `hand-fit` (bought and fitted by
hand), `dnp`, or `no-part` (a bare pad: TP1, TP2). A part of the schematic that no row matches
stops the run, as does a part the schematic marks DNP that the map would place: the map never
decides population. The mounting holes H1-H4 are on the board alone, not in the schematic, so
they never reach either file.

PCBWay buys every part itself by its MPN (turnkey), so its BOM is every part the map places
(`pcbway` and `hand-fit`), DNP and `no-part` references left off, one line per MPN, from the
map's Manufacturer and MPN. A part with no MPN in the map ("NO MPN", or empty) keeps its line
with the MPN cell empty and its Description beginning "NO MPN", so PCBWay's quote flags it
rather than guessing; the run reports those references. Type is the footprint's own: SMD or
through hole (KiCad's footprint attribute; one with neither, by its pads). PCBWay's centroid
lists "only surface mounting parts" (its assembly file requirements page,
pcbway.com/assembly-file-requirements.html, read 2026-12-07; wl-sync read it 2026-12-06): the
through-hole parts are on the BOM and off the centroid.

PCBWay asks for "a column of substitutes (Yes or No) in BOM", with "detailed specification of
components" (its help page "Will you recommend substitutes when you quote?", wl-sync's citation
of 2026-12-06): `Substitutes` is that column, Yes or No on every row the BOM uses, and a Yes
row's `Spec` is the specification a substitute must meet, which becomes the line's
Description. A row with checked alternates is a Yes row whose Spec names them and ends "only"
(tests/test_parts_map.py). `PCBWay` "off" leaves a fitted part off the turnkey order.

The centroid carries KiCad's rotation unchanged, with no per-fab offset (wl-sync applies none for
PCBWay). PCBWay publishes only that rotation is "a 0 to 360 degree value" "referenced from a top
point of view" for both sides (help center, "How to create a Centroid File ...", last updated
26/02/2024, read 2026-12-07); its zero and sense are not published, so the rotations are checked
in PCBWay's placement preview.

The KiCad tools stamp each file with the time it was written; this rewrites those stamps to
a fixed one (STAMP), so the same board gives the same bytes and a stale output shows in a
diff. Needs kicad-cli on PATH (KiCad 10.0.5). Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHOOK = ROOT / "hardware" / "shook"
BOARD = SHOOK / "shook.kicad_pcb"
SCHEMATIC = SHOOK / "shook.kicad_sch"
OUT = SHOOK / "fab"
PARTS = SHOOK / "fab" / "parts-map.csv"
NAME = "shook"

LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu", "F.Paste", "B.Paste", "F.Silkscreen",
          "B.Silkscreen", "F.Mask", "B.Mask", "Edge.Cuts"]
# what kicad-cli names each layer's file, with KiCad's own extension (PCBWay: Protel off)
GERBERS = {layer: layer.replace(".", "_") + ".gbr" for layer in LAYERS}
DRILL_FILES = [f"{NAME}.drl"]    # PTH and NPTH in one file, as PCBWay's guide asks
ASSEMBLY_LAYERS = ["Edge.Cuts", "F.Fab"]
STAMP = "2000-01-01T00:00:00"    # what every write-time stamp is rewritten to
NO_MPN = "NO MPN"                # the parts map's marker for a part no source could fill

GERBER_FILES = [f"{NAME}-{g}" for g in GERBERS.values()] + [f"{NAME}-job.gbrjob"]
TOP_FILES = [f"{NAME}-gerber.zip", f"{NAME}-pos.csv", f"{NAME}-bom-pcbway.csv",
             f"{NAME}-cpl-pcbway.csv", f"{NAME}-assembly-top.pdf"]
BOTTOM_DRAWING = f"{NAME}-assembly-bottom.pdf"


def expected_files(back: bool = False) -> list[str]:
    """Every file this writes, relative to the output directory; `back` when a part sits on
    the back, which adds the bottom assembly drawing."""
    return sorted([f"gerber/{f}" for f in GERBER_FILES + DRILL_FILES] + TOP_FILES
                  + ([BOTTOM_DRAWING] if back else []))


class FabError(Exception):
    pass


def kicad_cli(*args: str) -> None:
    p = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise FabError(f"kicad-cli {' '.join(args[:3])} failed ({p.returncode}):\n"
                       f"{p.stdout[-2000:]}{p.stderr[-2000:]}")


# ---- fixed stamps ----------------------------------------------------------------------
_STAMPS = [
    # the Gerber comment and attribute, the drill-file header, the job file
    (re.compile(r"(G04 Created by KiCad \([^)]*\) date )[0-9-]+ [0-9:]+"),
     r"\g<1>" + STAMP.replace("T", " ")),
    (re.compile(r"(TF\.CreationDate,)[^*\n]*"), r"\g<1>" + STAMP),
    (re.compile(r"(; DRILL file .* date )\S+"), r"\g<1>" + STAMP),
    (re.compile(r'("CreationDate":\s*")[^"]*(")'), r"\g<1>" + STAMP + r"\g<2>"),
]
# KiCad's PDF: "/CreationDate (D:2026:12:07:18:00:32)", fixed width, so the same-width rewrite
# leaves every cross-reference offset where it was.
_PDF_STAMP = re.compile(rb"(/CreationDate \(D:)\d{4}:\d\d:\d\d:\d\d:\d\d:\d\d(\))")
PDF_STAMP = STAMP.replace("-", ":").replace("T", ":").encode()


def fix_stamps(path: Path) -> None:
    text = path.read_text()
    for pat, rep in _STAMPS:
        text = pat.sub(rep, text)
    path.write_text(text)


def fix_pdf_stamp(path: Path) -> None:
    data = path.read_bytes()
    fixed, n = _PDF_STAMP.subn(rb"\g<1>" + PDF_STAMP + rb"\g<2>", data)
    if n != 1 or len(fixed) != len(data):
        raise FabError(f"{path.name}: expected one fixed-width /CreationDate, found {n}")
    path.write_bytes(fixed)


# ---- the place origin ------------------------------------------------------------------
def place_origin(board_text: str) -> tuple[float, float]:
    """The board's drill/place (aux axis) origin; (0, 0) when the board sets none."""
    setup = re.search(r"\n\t\(setup\n(.*?)\n\t\)", board_text, re.S)
    m = re.search(r"\(aux_axis_origin (\S+) (\S+)\)", setup.group(1) if setup else "")
    return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)


def lower_left(board_text: str) -> tuple[float, float]:
    """The lower-left corner of the Edge.Cuts outline, in board coordinates (y down): the
    smallest x and the largest y of every board-level Edge.Cuts graphic's points."""
    pts = []
    for body in re.findall(r"^\t\(gr_\w+(.*?)^\t\)", board_text, re.M | re.S):
        if '(layer "Edge.Cuts")' in body:
            pts += [(float(x), float(y)) for x, y in
                    re.findall(r"\((?:start|end|xy|mid|center) (\S+) (\S+?)\)", body)]
    if not pts:
        raise FabError("the board has no Edge.Cuts outline")
    return (min(p[0] for p in pts), max(p[1] for p in pts))


def check_place_origin(board_text: str) -> None:
    """Every file is plotted from the drill/place origin, which must be the outline's lower-left
    corner: PCBWay's centroid frame (see the module docstring)."""
    o, want = place_origin(board_text), lower_left(board_text)
    if o != want:
        raise FabError(f"the board's drill/place origin is {o}, not the outline's lower-left "
                       f"corner {want}: PCBWay's centroid frame starts there")


_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[()]')
_LAYER = re.compile(r'\(layer\s+"([^"]+)"\s*\)')


def footprint_layers(board_text: str) -> list[str]:
    """Each footprint's own layer, in file order: the `(layer ...)` that is a direct child of
    its (footprint ...) list, wherever the file's layout puts it (a pad's, a graphic's or a
    property's layer is deeper and is not read). A footprint with none is refused."""
    out = []
    for m in re.finditer(r'\(footprint\s+"', board_text):
        depth, layer = 0, None
        for tok in _TOKEN.finditer(board_text, m.start()):
            if tok.group(0) == "(":
                if depth == 1 and layer is None:
                    lm = _LAYER.match(board_text, tok.start())
                    layer = lm.group(1) if lm else None
                depth += 1
            elif tok.group(0) == ")":
                depth -= 1
                if depth == 0:
                    break
        if layer is None:
            raise FabError(f"a footprint with no layer of its own, at offset {m.start()}")
        out.append(layer)
    return out


def has_back_parts(board_text: str) -> bool:
    """True when any footprint sits on the back (footprint_layers())."""
    return "B.Cu" in footprint_layers(board_text)


# ---- the steps -------------------------------------------------------------------------
def gerbers(board: Path, out: Path) -> None:
    kicad_cli("pcb", "export", "gerbers", "--output", str(out) + "/", "--layers",
              ",".join(LAYERS), "--no-x2", "--use-drill-file-origin", "--precision", "6",
              "--no-protel-ext", str(board))
    for f in GERBER_FILES:
        if not (out / f).exists():
            raise FabError(f"kicad-cli wrote no {f}")
        fix_stamps(out / f)


def drills(board: Path, out: Path) -> None:
    kicad_cli("pcb", "export", "drill", "--output", str(out) + "/", "--format", "excellon",
              "--drill-origin", "plot", "--excellon-zeros-format", "decimal",
              "--excellon-oval-format", "route", "--excellon-units", "mm", str(board))
    for f in DRILL_FILES:
        if not (out / f).exists():
            raise FabError(f"kicad-cli wrote no {f}")
        fix_stamps(out / f)


def zip_gerbers(gdir: Path, dest: Path) -> None:
    """The Gerbers and drill files, in a zip with fixed member times and order."""
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(GERBER_FILES + DRILL_FILES):
            info = zipfile.ZipInfo(f, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, (gdir / f).read_bytes())


def assembly(board: Path, out: Path, back: bool) -> None:
    """The assembly drawings (see the module docstring): the top always, the bottom only when a
    part sits on the back (mirrored, so it reads as seen from the back)."""
    sides = [("F", f"{NAME}-assembly-top.pdf", [])]
    if back:
        sides.append(("B", BOTTOM_DRAWING, ["--mirror"]))
    for side, name, extra in sides:
        layers = [layer if layer == "Edge.Cuts" else side + layer[1:] for layer in ASSEMBLY_LAYERS]
        kicad_cli("pcb", "export", "pdf", "--mode-single", "--output", str(out / name),
                  "--layers", ",".join(layers), "--black-and-white", "--no-property-popups",
                  "--scale", "0", "--drill-shape-opt", "0", *extra, str(board))
        if not (out / name).exists():
            raise FabError(f"kicad-cli wrote no {name}")
        fix_pdf_stamp(out / name)


def positions(board: Path, dest: Path) -> list[dict]:
    kicad_cli("pcb", "export", "pos", "--output", str(dest), "--format", "csv", "--units",
              "mm", "--side", "both", "--use-drill-file-origin", str(board))
    return list(csv.DictReader(io.StringIO(dest.read_text())))


def schematic_parts(sch: Path) -> list[dict]:
    """One row per placed symbol: Reference, Value, Footprint (lib:name), DNP."""
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "bom.csv"
        kicad_cli("sch", "export", "bom", "--output", str(f), "--fields",
                  "Reference,Value,Footprint,${DNP}", "--labels",
                  "Reference,Value,Footprint,DNP", "--group-by", "", str(sch))
        return list(csv.DictReader(io.StringIO(f.read_text())))


def read_map(path: Path) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    for r in rows:
        if r["Placement"] not in ("pcbway", "hand-fit", "dnp", "no-part"):
            raise FabError(f"{path.name}: placement {r['Placement']!r} for {r['Value']!r}")
        if r.get("PCBWay", "") not in ("", "off"):
            raise FabError(f"{path.name}: PCBWay {r['PCBWay']!r} for {r['Value']!r}")
        if r.get("Substitutes", "") not in ("", "Yes", "No"):
            raise FabError(f"{path.name}: Substitutes {r['Substitutes']!r} for {r['Value']!r}")
        if "PENDING" in r.get("MPN", "").upper() or r.get("Status", "").lower() == "pending":
            raise FabError(f"{path.name}: {r['Value']!r} is PENDING; write {NO_MPN!r} or a part")
    return rows


def _key(ref: str):
    m = re.match(r"([A-Za-z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, 0)


def assign(parts: list[dict], pmap: list[dict]) -> dict[str, dict]:
    """Each reference's map row; refuses a part no row matches."""
    out, missing = {}, []
    for p in parts:
        fp = p["Footprint"].split(":", 1)[-1]
        row = next((r for r in pmap if fnmatch.fnmatchcase(p["Value"], r["Value"])
                    and fnmatch.fnmatchcase(fp, r["Footprint"])), None)
        if row is None:
            missing.append(f"{p['Reference']} ({p['Value']!r}, {fp})")
            continue
        if row["Placement"] == "dnp" and not p["DNP"]:
            raise FabError(f"{p['Reference']}: the map says DNP, the schematic fits it")
        out[p["Reference"]] = row
    if missing:
        raise FabError("no row of parts-map.csv matches: " + "; ".join(missing))
    return out


def placement(part: dict, row: dict) -> str:
    return "dnp" if part["DNP"] else row["Placement"]


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    path.write_text(buf.getvalue())


# ---- PCBWay ------------------------------------------------------------------------------
KINDS = {"C": "Capacitor", "R": "Resistor", "L": "Inductor", "FB": "Ferrite bead",
         "D": "Diode", "F": "PTC resettable fuse", "U": "IC", "J": "Connector",
         "SW": "Switch", "Q": "Transistor",
         # local (fab-prep Task 6 fix round 1), a back-port candidate: see the header, item 7
         "JP": "Jumper", "RV": "Trimmer"}


def footprint_types(board_text: str) -> dict[str, str]:
    """Each footprint's mounting type, "SMD" or "THT", by reference: KiCad's footprint
    attribute (smd or through_hole), else by its pads (any plated or unplated hole: THT)."""
    out = {}
    starts = [m.start() for m in re.finditer(r"^\t\(footprint ", board_text, re.M)]
    for a, b in zip(starts, starts[1:] + [len(board_text)]):
        block = board_text[a:b]
        ref = re.search(r'\(property "Reference" "([^"]*)"', block).group(1)
        attr = re.search(r"\(attr ([^)]*)\)", block)
        words = attr.group(1).split() if attr else []
        if "smd" in words:
            out[ref] = "SMD"
        elif "through_hole" in words or re.search(r"\(pad \S+ (np_)?thru_hole", block):
            out[ref] = "THT"
        else:
            out[ref] = "SMD"
    return out


def _mpn(row: dict) -> str:
    """The row's MPN, or "" for none: an empty cell or the map's NO MPN marker."""
    mpn = row["MPN"]
    return "" if mpn in ("", NO_MPN) or (row["Value"] == "*" and not mpn) else mpn


def pcbway(parts: list[dict], pmap: list[dict], pos: list[dict], types: dict[str, str],
           out: Path) -> dict:
    """PCBWay's turnkey BOM and its centroid (see the module docstring)."""
    rows = assign(parts, pmap)
    by_ref = {p["Reference"]: p for p in parts}
    lines: dict = {}           # (MPN, Manufacturer) or (row, value, fp) -> [refs, values, fp, row]
    off = []                   # fitted, but left off the turnkey order (the map's `PCBWay`)
    for ref in sorted(rows, key=_key):
        p, r = by_ref[ref], rows[ref]
        if placement(p, r) not in ("pcbway", "hand-fit"):
            continue
        if r.get("PCBWay") == "off":
            off.append(ref)
            continue
        fp = p["Footprint"].split(":", 1)[-1]
        mpn = _mpn(r)
        k = (mpn, r["Manufacturer"]) if mpn else (pmap.index(r), p["Value"], fp)
        line = lines.setdefault(k, [[], [], fp, r])
        if line[2] != fp:
            raise FabError(f"{mpn}: one part on two footprints, {line[2]} and {fp}")
        if line[3].get("Substitutes") != r.get("Substitutes"):
            raise FabError(f"{mpn}: one part, Substitutes both Yes and No")
        if line[3].get("Spec", "") != r.get("Spec", ""):
            raise FabError(f"{mpn}: one part, two Specs: {line[3].get('Spec', '')!r} and "
                           f"{r.get('Spec', '')!r}")
        line[0].append(ref)
        if p["Value"] not in line[1]:
            line[1].append(p["Value"])
    bom, missing = [], []
    for refs, values, fp, r in sorted(lines.values(), key=lambda v: _key(v[0][0])):
        kinds = {types[x] for x in refs}
        if len(kinds) != 1:
            raise FabError(f"{refs}: SMD and THT on one line")
        prefix = re.match(r"[A-Za-z]+", refs[0]).group(0)
        sub, spec = r.get("Substitutes", ""), r.get("Spec", "")
        if sub not in ("Yes", "No"):
            raise FabError(f"{refs}: Substitutes must be Yes or No, not {sub!r}")
        if sub == "Yes" and not spec:
            raise FabError(f"{refs}: Substitutes Yes needs the Spec a substitute must meet")
        desc = f"{KINDS.get(prefix, 'Part')}, {spec or ' / '.join(values)}"
        mpn = _mpn(r)
        if not mpn:
            desc = f"NO MPN in the sources: {desc}. {r['Note']}"
            missing += refs
        bom.append([len(bom) + 1, len(refs), ",".join(refs), mpn, r["Manufacturer"], desc, fp,
                    kinds.pop(), sub])
    write_csv(out / f"{NAME}-bom-pcbway.csv", ["Line#", "Qty", "Designator", "MPN",
                                               "Manufacturer", "Description", "Package",
                                               "Type", "Substitutes"], bom)
    at = {p["Ref"]: p for p in pos}
    smd = sorted((x for row in bom if row[7] == "SMD" for x in row[2].split(",")), key=_key)
    lost = [x for x in smd if x not in at]
    if lost:
        raise FabError(f"in PCBWay's BOM but not in the position file: {lost}")
    cpl = [[x, f"{float(at[x]['PosX']):.4f}mm", f"{float(at[x]['PosY']):.4f}mm",
            "Top" if at[x]["Side"] == "top" else "Bottom", f"{float(at[x]['Rot']):g}"]
           for x in smd]
    write_csv(out / f"{NAME}-cpl-pcbway.csv", ["Designator", "Mid X", "Mid Y", "Layer",
                                               "Rotation"], cpl)
    return {"pcbway_lines": len(bom), "pcbway_parts": sum(r[1] for r in bom),
            "pcbway_smd": len(smd), "pcbway_no_mpn": missing, "pcbway_off": off}


def export(board: Path = BOARD, sch: Path = SCHEMATIC, out: Path = OUT,
           parts_map: Path = PARTS) -> dict:
    board_text = board.read_text()
    check_place_origin(board_text)
    out.mkdir(parents=True, exist_ok=True)
    gdir = out / "gerber"
    if gdir.exists():
        shutil.rmtree(gdir)
    gdir.mkdir()
    gerbers(board, gdir)
    drills(board, gdir)
    extra = sorted(set(f.name for f in gdir.iterdir()) - set(GERBER_FILES + DRILL_FILES))
    if extra:
        raise FabError(f"unexpected files from kicad-cli: {extra}")
    zip_gerbers(gdir, out / f"{NAME}-gerber.zip")
    back = has_back_parts(board_text)
    for stale in (out / f"{NAME}-assembly-top.pdf", out / BOTTOM_DRAWING):
        stale.unlink(missing_ok=True)
    assembly(board, out, back)
    pos = positions(board, out / f"{NAME}-pos.csv")
    parts, pmap = schematic_parts(sch), read_map(parts_map)
    return pcbway(parts, pmap, pos, footprint_types(board_text), out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--board", type=Path, default=BOARD)
    ap.add_argument("--schematic", type=Path, default=SCHEMATIC)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--parts", type=Path, default=PARTS)
    a = ap.parse_args(argv)
    try:
        s = export(a.board, a.schematic, a.out, a.parts)
    except FabError as e:
        print(f"FAILED: {e}")
        return 1
    print(f"wrote {len(expected_files(has_back_parts(a.board.read_text())))} files into {a.out}: PCBWay {s['pcbway_lines']} "
          f"lines, {s['pcbway_parts']} parts ({s['pcbway_smd']} SMD on the centroid); "
          f"NO MPN: {len(s['pcbway_no_mpn'])} ({','.join(s['pcbway_no_mpn']) or 'none'}); "
          f"off the turnkey order: {','.join(s['pcbway_off']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
