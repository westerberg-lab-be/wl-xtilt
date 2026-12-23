"""The board's stack-up is JLCPCB's build for the order the owner chose (fab-prep Task 2).

The owner's decisions (docs/superpowers/specs/2026-12-06-wl-shook-fab-prep-design.md): 1.6 mm,
1 oz copper on all four layers, ENIG, black solder mask, white silkscreen. JLCPCB's build for
4 layers, 1.6 mm, 1 oz outer and 1 oz inner is `JLC041611-7628`, the one its stack-up choice
offers as "No requirement" (the default). Its layer figures are read here from JLCPCB's own
record, `hardware/tilt/fab/sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json` (copied
unchanged from wl-sync, which fetched it on 2026-12-05; see hardware/tilt/fab/README.md), and
never restated as literals: if the record and the board disagree, one of them is wrong.

Two boards are checked. The generator's own `STACKUP` text, which is cheap and does not need
the committed board, and the committed board, which is what is fabricated and which has been
through pcbnew's re-save (`fill_zones.py`), so its stack-up is in pcbnew's multi-line format.
"""
import json
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen import gen_tilt_pcb as gen  # noqa: E402
from hardware.gen.kicad_pcb import _find_balanced, _split_children  # noqa: E402

RECORD = REPO_ROOT / "hardware/tilt/fab/sources/jlc-stackup-4L-1.6mm-1oz-1oz-2026-12-05.json"
COMMITTED_BOARD = REPO_ROOT / "hardware/tilt/tilt.kicad_pcb"
TEMPLATE = "JLC041611-7628"


def _mm(s: str) -> float:
    assert s.endswith("mm"), s
    return float(s[:-2])


def jlc_layers() -> list[tuple[str, str, float]]:
    """`JLC041611-7628`'s copper and dielectric layers, top to bottom, as (KiCad layer name,
    KiCad type, mm). Taken from the template JLCPCB marks as its default ("No requirement"),
    which is the one an order with no stack-up preference gets."""
    data = json.loads(RECORD.read_text())["data"]
    (tpl,) = [t for t in data if t["templateName"] == TEMPLATE and t["defaultFlag"]]
    out: list[tuple[str, str, float]] = []
    copper = iter(["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"])
    n_diel = 0
    for item in sorted(tpl["iaminationList"], key=lambda i: i["sort"]):
        c = json.loads(item["content"])
        if item["iaminationType"] == 1:      # outer copper foil
            out.append((next(copper), "copper", _mm(c["LineThickness"])))
        elif item["iaminationType"] == 2:    # prepreg
            n_diel += 1
            out.append((f"dielectric {n_diel}", "prepreg", _mm(c["preThickness"])))
        elif item["iaminationType"] == 3:    # core, with its two inner copper layers
            n_diel += 1
            out.append((next(copper), "copper", _mm(c["coreBoardThickness1"])))
            out.append((f"dielectric {n_diel}", "core", _mm(c["coreBoardThickness2"])))
            out.append((next(copper), "copper", _mm(c["coreBoardThickness3"])))
        else:
            raise AssertionError(f"unknown lamination type {item['iaminationType']}")
    return out


def parse_stackup(text: str) -> dict:
    """The board's `(stackup ...)` block as {"layers": [(name, type, thickness|None, color|None)],
    "finish": str}. Works on both the generator's one-line layers and pcbnew's multi-line ones."""
    start = text.index("(stackup")
    block = _find_balanced(text, start)
    layers, finish = [], None
    for child in _split_children(block):
        if child.startswith("(layer "):
            name = re.match(r'\(layer "([^"]+)"', child).group(1)
            typ = re.search(r'\(type "([^"]+)"\)', child).group(1)
            t = re.search(r"\(thickness ([0-9.]+)\)", child)
            col = re.search(r'\(color "([^"]+)"\)', child)
            layers.append((name, typ, float(t.group(1)) if t else None,
                           col.group(1) if col else None))
        elif child.startswith("(copper_finish"):
            finish = re.search(r'"([^"]*)"', child).group(1)
    return {"layers": layers, "finish": finish}


def _check(stackup: dict) -> None:
    got = [(n, t, th) for n, t, th, _c in stackup["layers"]
           if t in ("copper", "prepreg", "core")]
    assert got == jlc_layers(), (
        f"the board's copper and dielectric layers are not {TEMPLATE}'s:\n"
        f"  board  {got}\n  record {jlc_layers()}")
    assert stackup["finish"] == "ENIG"
    by_name = {n: (t, th, c) for n, t, th, c in stackup["layers"]}
    for mask, typ in (("F.Mask", "Top Solder Mask"), ("B.Mask", "Bottom Solder Mask")):
        assert mask in by_name, f"{mask} missing from the stack-up"
        assert by_name[mask][0] == typ
        assert by_name[mask][2] == "Black", f"{mask} is {by_name[mask][2]!r}, the owner chose black"
    for silk in ("F.SilkS", "B.SilkS"):
        assert by_name[silk][2] == "White", f"{silk} is {by_name[silk][2]!r}, the owner chose white"


def test_the_record_holds_the_build_the_brief_names():
    """Guards the parser above, against the figures the plan states (F.Cu 0.035, prepreg
    0.203, In1.Cu 0.030, core 1.03, In2.Cu 0.030, prepreg 0.203, B.Cu 0.035) -- so a parser
    that read the wrong template, or the wrong field, cannot pass both tests by agreeing
    with itself."""
    assert [th for _n, _t, th in jlc_layers()] == [0.035, 0.203, 0.030, 1.03, 0.030, 0.203, 0.035]


def test_the_generator_writes_jlcpcbs_build():
    _check(parse_stackup(gen.STACKUP))


@pytest.mark.committed_board
def test_the_committed_board_carries_jlcpcbs_build():
    _check(parse_stackup(COMMITTED_BOARD.read_text()))
