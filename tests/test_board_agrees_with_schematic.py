"""The board and the schematic must name the same part at every designator.

This file exists because nothing else could see a disagreement. tests/test_bom.py
parses only .kicad_sch, so a .kicad_pcb carrying a stale Value or Footprint was
invisible to every gate -- which is how 67 value and 15 footprint disagreements
accumulated, and how spec Sec.5.3 came to enumerate 15 of them, values only.

Compares BOTH properties. Value alone is not enough: Phase 2 moved C4/C5 from
1206 to 1210 in the schematic while the board kept 1206, and a value-only diff
reconciles every value and still leaves a 1206 land pattern under a 1210 part.
"""
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen.board_schematic_diff import compare, Disagreement  # noqa: E402
from hardware.gen.kicad_pcb import _find_balanced  # noqa: E402

BOARD = REPO_ROOT / "hardware" / "shook" / "shook.kicad_pcb"

#: Board-only footprints, excluded from the comparison BY DESIGN rather than by accident.
#: The four M2 captive-bolt clearance holes are mechanical: `gen_shook_pcb.py` places them
#: from `wl_xshook/geometry.py`'s `BOLT_XY_MM`, no symbol exists for them in any sheet, and
#: `hardware/shook/shook.net` contains no `H*` reference at all (checked, not assumed). A
#: comparison that did not exclude them would report four permanent
#: `missing-from-schematic` orphans and would therefore have to be asserted non-empty --
#: which is the same as not asserting it. Named individually, not matched by an `H` prefix:
#: a fifth mechanical hole is a real change to the mechanical design and should have to be
#: added here deliberately, and a future real component with an `H` prefix must not be
#: swept out of the comparison by a pattern.
BOARD_ONLY_REFS = frozenset({"H1", "H2", "H3", "H4"})


def board_parts() -> dict[str, tuple[str, str]]:
    """`{ref: (value, "lib:mod")}` for every placed footprint on the committed board.

    The footprint identity is the `(footprint "lib:mod"` HEAD TOKEN, not a
    `(property "Footprint" ...)` field: a `.kicad_pcb` footprint block carries no such
    property (verified against the regenerated board -- its properties are Reference, Value,
    Datasheet, Description), which is exactly the asymmetry that makes this comparison worth
    writing down once. The schematic side is the reverse: a symbol has a `Footprint` property
    and no head token.

    Balanced-paren scanning rather than a regex over the whole block, because a footprint
    contains nested `(property ...)` entries of its own -- on pads, on graphic items -- and a
    non-greedy match would stop at the wrong `)`.
    """
    text = BOARD.read_text()
    out: dict[str, tuple[str, str]] = {}
    i = 0
    while (i := text.find("\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 1)
        i += 1
        libmod = re.match(r'\(footprint "([^"]+)"', block)
        ref = re.search(r'\(property "Reference" "([^"]*)"', block)
        value = re.search(r'\(property "Value" "([^"]*)"', block)
        if not (libmod and ref and value):
            continue
        out[ref.group(1)] = (value.group(1), libmod.group(1))
    assert out, (
        f"parsed zero footprints out of {BOARD} -- a PARSER failure, not an empty board. "
        f"Fix the scan; do not weaken what depends on it."
    )
    return out


def schematic_parts() -> dict[str, tuple[str, str]]:
    """`{ref: (value, "lib:mod")}` for every component the schematic declares.

    Reuses `tests/test_bom.py`'s own `parse_placed_parts()` rather than writing a second
    schematic parser. That function already handles the two things a naive reader gets wrong
    -- multi-unit symbols (the quad op-amps and the DPDT switch are several `(symbol ...)`
    blocks carrying one Reference) and `#`-prefixed power symbols -- and this project has
    already been bitten once by two parsers of the same format where only one got fixed
    (`parse_segments()`'s own docstring carries that scar).
    """
    from tests.test_bom import parse_placed_parts
    return {p["ref"]: (p["value"], p["footprint"]) for p in parse_placed_parts()}


@pytest.mark.committed_board
def test_the_real_board_agrees_with_the_real_schematic():
    """THE ASSERTION THIS WHOLE FILE EXISTS FOR, against the artifact that gets fabricated.

    Everything above this line tests `compare()` on hand-written dicts. That is necessary --
    it is what makes each of the four branches testable, including the two one-sided ones --
    and it is not sufficient: a correct comparison function that nothing points at the real
    files is exactly the state this repository was in while 67 value and 15 footprint
    disagreements accumulated (`docs/CHECKPOINT.md`, Phase 3 entry criteria 2 and 3).

    DERIVED, NEVER ENUMERATED. `docs/CHECKPOINT.md` is explicit that a test hardcoding a
    designator list re-creates the defect it exists to catch -- which is how spec Sec.5.3's
    count of 15 became 67 without anyone noticing, because a reference cascade moves parts
    between designators faster than a list gets re-derived. Both sides here are read from the
    files on every run, and the only fixed list is `BOARD_ONLY_REFS`, which names mechanical
    holes that no schematic can ever declare.

    Compares VALUE AND FOOTPRINT, not value alone: Phase 2 moved `C4`/`C5` from 1206 to 1210
    in the schematic while the board kept 1206, and seven other references are through-hole
    <-> surface-mount flips. A value-only diff reconciles every value and still leaves a
    drilled hole where the schematic expects a land.
    """
    board = {r: v for r, v in board_parts().items() if r not in BOARD_ONLY_REFS}
    sch = schematic_parts()
    diffs = compare(board, sch)
    assert diffs == [], (
        f"{len(diffs)} disagreement(s) between {BOARD.name} and the schematic:\n  "
        + "\n  ".join(f"{d.ref}: {d.field} -- board {d.board!r} vs schematic {d.schematic!r}"
                      for d in diffs)
    )


@pytest.mark.committed_board
def test_the_board_only_refs_really_are_board_only():
    """`BOARD_ONLY_REFS` is an exclusion, and an exclusion that stops being true is a hole in
    the test above rather than a stale constant. If a mounting hole ever gains a schematic
    symbol, this fails and the exclusion must be removed -- rather than the comparison quietly
    skipping a reference that is now on both sides and could now disagree.
    """
    board = board_parts()
    sch = schematic_parts()
    assert BOARD_ONLY_REFS <= set(board), (
        f"BOARD_ONLY_REFS names {sorted(BOARD_ONLY_REFS - set(board))}, which is not on the "
        f"board -- the exclusion list has drifted from the mechanical design"
    )
    overlap = BOARD_ONLY_REFS & set(sch)
    assert not overlap, (
        f"{sorted(overlap)} is excluded from the board/schematic comparison as board-only, "
        f"but the schematic declares it now -- remove it from BOARD_ONLY_REFS so it is "
        f"actually compared"
    )


def test_reports_a_value_disagreement():
    board = {"C4": ("47uF", "Capacitor_SMD:C_1206_3216Metric")}
    sch   = {"C4": ("100uF", "Capacitor_SMD:C_1206_3216Metric")}
    assert compare(board, sch) == [Disagreement("C4", "value", "47uF", "100uF")]


def test_reports_a_footprint_disagreement_even_when_the_value_matches():
    board = {"C4": ("47uF", "Capacitor_SMD:C_1206_3216Metric")}
    sch   = {"C4": ("47uF", "Capacitor_SMD:C_1210_3225Metric")}
    assert compare(board, sch) == [
        Disagreement("C4", "footprint",
                     "Capacitor_SMD:C_1206_3216Metric",
                     "Capacitor_SMD:C_1210_3225Metric")
    ]


def test_reports_both_when_both_differ():
    board = {"D1": ("1N5817", "Diode_SMD:D_SOD-123")}
    sch   = {"D1": ("TVS 5.5V", "Diode_SMD:D_SMA")}
    assert len(compare(board, sch)) == 2


def test_silence_when_they_agree():
    same = {"R9": ("1.0", "Resistor_SMD:R_0603_1608Metric")}
    assert compare(same, same) == []


def test_a_designator_on_only_one_side_is_reported_not_skipped():
    """The failure mode this guards: a part in the netlist that never reached the
    board is exactly Task 1's defect, and a diff that quietly ignores one-sided
    designators would report the board clean while a component is missing."""
    board = {}
    sch   = {"TP2": ("SHIELD tie (foil liner)", "TestPoint:TestPoint_Pad_D2.5mm")}
    assert compare(board, sch) == [Disagreement("TP2", "missing-from-board", None,
                                                "SHIELD tie (foil liner)")]


def test_a_designator_on_only_the_board_is_reported_too():
    """The mirror of the missing-from-board case, and not hypothetical: a footprint
    the board still carries after the netlist dropped it is an orphan, and Task 9
    asserts on this helper's output against the real board. An untested branch here
    would let Task 9 report a board clean while it carries a stale part."""
    board = {"L9": ("100uH", "Inductor_SMD:L_Bourns_SRN6045TA")}
    sch   = {}
    assert compare(board, sch) == [
        Disagreement("L9", "missing-from-schematic", "100uH", None)
    ]
