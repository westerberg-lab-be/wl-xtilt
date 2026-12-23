"""Run the fab DFM check on a copy of the board -- the procedure the header of
hardware/shook/fab/fab-dfm.kicad_dru gives, as code (fab-prep Task 3, 2026-12-06).

The rules are a CHECK, never the board's own: the board's rules live in shook.kicad_pro, and
the rule file is never put beside the committed board. So: copy the board, its project, its
library tables and hardware/lib into a scratch tree; append the DFM rules to the copy's own
shook.kicad_dru (the board has none today, so the copy's is the rule file whole); set the
black mask's 0.13 mm bridge on the copy only (KiCad checks it from the board's
`solder_mask_min_width`, not from a custom rule); run `kicad-cli pcb drc --severity-all`.

    python3 hardware/gen/dfm_check.py            # prints the counts, writes nothing in-tree
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BOARD_DIR = REPO / "hardware" / "shook"
RULES = BOARD_DIR / "fab" / "fab-dfm.kicad_dru"
#: Black solder mask's least bridge, mm: JLCPCB "0.13 mm (black, white)" at 1 oz; PCBWay's
#: black is the looser 4.5 mil (0.114). See the rule file's header.
MASK_BRIDGE_MM = 0.13


def kicad_cli() -> str | None:
    return shutil.which("kicad-cli")


def run_drc(board: Path, out_json: Path) -> dict:
    """`kicad-cli pcb drc --severity-all` on `board`, the JSON report as a dict."""
    cli = kicad_cli()
    assert cli, "kicad-cli is not on PATH"
    subprocess.run([cli, "pcb", "drc", "--severity-all", "--format", "json",
                    "-o", str(out_json), str(board)], check=True, capture_output=True)
    return json.loads(out_json.read_text())


def run_board_drc(board_dir: Path = BOARD_DIR) -> dict:
    """The board's own DRC, run on a scratch copy so the report never lands in-tree."""
    with tempfile.TemporaryDirectory() as tmp:
        shook = _copy_tree(board_dir, Path(tmp))
        return run_drc(shook / "shook.kicad_pcb", Path(tmp) / "drc.json")


def run_dfm(board_dir: Path = BOARD_DIR, rules: Path = RULES) -> dict:
    """The DFM check: the board's own rules plus `rules`, on a scratch copy."""
    with tempfile.TemporaryDirectory() as tmp:
        shook = _copy_tree(board_dir, Path(tmp))
        dru = shook / "shook.kicad_dru"
        body = rules.read_text()
        if dru.exists():   # append everything but the `(version 1)` line
            body = dru.read_text() + "\n" + re.sub(r"^\(version \d+\)\n", "", body, flags=re.M)
        dru.write_text(body)
        pcb = shook / "shook.kicad_pcb"
        text = pcb.read_text()
        new, n = re.subn(r"^(\t\t\(pad_to_mask_clearance [^)]*\)\n)",
                         rf"\1\t\t(solder_mask_min_width {MASK_BRIDGE_MM})\n", text, count=1,
                         flags=re.M)
        assert n == 1, "no (pad_to_mask_clearance ...) line to put the mask bridge after"
        pcb.write_text(new)
        return run_drc(pcb, Path(tmp) / "drc.json")


def _copy_tree(board_dir: Path, tmp: Path) -> Path:
    shook = tmp / "shook"
    shook.mkdir()
    for name in ("shook.kicad_pcb", "shook.kicad_pro", "fp-lib-table", "sym-lib-table",
                 "shook.kicad_dru"):
        if (board_dir / name).exists():
            shutil.copy(board_dir / name, shook / name)
    # fp-lib-table finds wl-xshook.pretty at ${KIPRJMOD}/../lib; without it DRC reports the
    # three custom footprints as lib_footprint_issues
    shutil.copytree(board_dir.parent / "lib", tmp / "lib")
    return shook


def summary(report: dict) -> dict:
    out: dict[str, int] = {}
    for v in report["violations"]:
        out[v["type"]] = out.get(v["type"], 0) + 1
    out["unconnected_items"] = len(report["unconnected_items"])
    return dict(sorted(out.items()))


def main() -> int:
    if not kicad_cli():
        print("kicad-cli is not on PATH", file=sys.stderr)
        return 2
    print("board DRC:", summary(run_board_drc()))
    print("DFM check:", summary(run_dfm()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
