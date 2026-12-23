"""Generator for hardware/shook/shook.kicad_sch -- the root sheet of the wl-xshook board
(docs/superpowers/plans/2026-08-13-wl-shook.md, Task 3). Places the four hierarchical sheet
symbols the plan's file-structure table names (hardware/shook/sheets/<name>.kicad_sch, one
per functional block) and nothing else: no components, no nets, no lib_symbols. Tasks 4-7
each own filling in one child sheet file -- modelled directly on
../wl-sync/hardware/gen/gen_breakout.py, which does the identical job for wl-sync's own
ten-sheet root (see that file's own docstring for why this generator does not pre-create
empty placeholder child files: `kicad-cli sch erc` treats a `(sheet ...)` referencing a
not-yet-existing child file as an empty sheet, zero violations, confirmed empirically there
and restated in this task's own brief).

Sheet order (left to right) matches the actual analog signal chain (design spec Sec.3-4):
power feeds frontend, frontend feeds detector, detector feeds indicators.

Uses kicad_sch.py's Sch.sheet() the same way gen_breakout.py/gen_mule.py do: compute grid
coordinates, call the helper, let it emit the real s-expression shape.
"""
from pathlib import Path

from kicad_sch import Sch, write_project_stub

OUT = Path(__file__).resolve().parent.parent / "shook"

SHEET_NAMES = ["power", "frontend", "detector", "indicators"]
assert len(SHEET_NAMES) == 4

BOX_W, BOX_H = 76.2, 38.1
X0, Y0 = 20.32, 20.32
COL_PITCH = 88.9
N_COLS = 4  # single row -- left to right matches the signal chain's own order


def build() -> Sch:
    sch = Sch(project="shook")
    for i, name in enumerate(SHEET_NAMES):
        col, row = i % N_COLS, i // N_COLS
        x = X0 + col * COL_PITCH
        y = Y0 + row * BOX_H
        sch.sheet(name, f"sheets/{name}.kicad_sch", x, y, BOX_W, BOX_H)
    return sch


def main():
    sch = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "shook.kicad_sch"
    sch_path.write_text(sch.render(paper="A3"))
    write_project_stub(OUT / "shook.kicad_pro")
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"{len(SHEET_NAMES)} sheet symbols placed: {SHEET_NAMES}")


if __name__ == "__main__":
    main()
