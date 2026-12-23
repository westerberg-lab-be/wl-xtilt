"""Fill the board's copper zones using KiCad's own zone filler, then re-save.

**Run this with KiCad's bundled Python, not the system one:**

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 \
        hardware/gen/fill_zones.py

WHY THIS EXISTS

`shook_router.py` emits the `AGND` pour as a zone outline with no fill polygons, because
computing a fill means a polygon boolean against every pad, track and via on the layer, and a
hand-rolled version of that silently produces almost-right copper -- the worst possible
outcome for a ground plane.

Leaving it unfilled was fine for the board and useless for verification. `kicad-cli pcb drc`
does not fill zones, so with an empty pour it sees 71 ground vias connected to nothing and
reports them as dangling, plus every ground pad as unconnected. The DRC report was
**structurally incapable of telling a good board from a bad one** in the one net that matters
most, and a clean-looking run would have meant nothing.

KiCad ships `pcbnew` as an importable module, so the real filler -- the same code the GUI's
`Edit > Fill All Zones` runs -- is available. Using it is strictly better than approximating
it and strictly better than not filling.

This is a post-process, not part of the router: the router owns tracks and vias, KiCad owns
the pour.
"""
import sys
from pathlib import Path

import os

#: Defaults to the project board; `WL_XSHOOK_BOARD` overrides it so the strategy benchmark can
#: fill each candidate board without touching the committed one.
BOARD = Path(os.environ.get(
    "WL_XSHOOK_BOARD",
    Path(__file__).resolve().parent.parent / "shook" / "shook.kicad_pcb"))


def main() -> int:
    try:
        import pcbnew
    except ImportError:
        print(
            "error: pcbnew is not importable. Run this with KiCad's own Python:\n"
            "  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
            "Versions/3.9/bin/python3 hardware/gen/fill_zones.py",
            file=sys.stderr,
        )
        return 2

    board = pcbnew.LoadBoard(str(BOARD))
    # Copper zones only: a rule area (the chair-bonded holes' keep-outs, shook_router.py's
    # render_hole_keepouts()) is never filled and has no area to check.
    zones = [z for z in board.Zones() if not z.GetIsRuleArea()]
    if not zones:
        print("error: board has no zones to fill -- has the router run?", file=sys.stderr)
        return 1

    before = [(z.GetNetname(), z.IsFilled(), z.GetFilledArea()) for z in zones]
    filler = pcbnew.ZONE_FILLER(board)
    ok = filler.Fill(board.Zones())
    board.BuildConnectivity()
    pcbnew.SaveBoard(str(BOARD), board)

    print(f"filled {len(zones)} zone(s) with pcbnew {pcbnew.GetBuildVersion()}: ok={ok}")
    unfilled = []
    for z, (name, was_filled, was_area) in zip(zones, before):
        area_mm2 = z.GetFilledArea() / 1e12  # nm^2 -> mm^2
        print(f"   net {z.GetNetname()!r} on {board.GetLayerName(z.GetLayer())}: "
              f"filled={z.IsFilled()} area={area_mm2:.1f} mm^2 "
              f"(was filled={was_filled})")
        if not z.IsFilled() or area_mm2 <= 0:
            unfilled.append(z.GetNetname())

    # A filler that ran and produced nothing is the failure this whole file exists to avoid
    # being fooled by -- assert on the AREA, not on the return code.
    if unfilled:
        print(f"error: zone(s) {unfilled} report no filled area after filling", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
