"""Run one routing strategy end to end and emit a measurable result.

    python3 -u hardware/gen/router_bench.py <method-name> [out_dir]

Each run starts from the SAME placement, routes with one strategy, writes its own board file,
fills the pour with KiCad's own filler, runs `kicad-cli pcb drc`, and writes a JSON result.

**Unrouted nets alone is not the score.** A router that ignores clearance routes everything;
one that ignores vias routes nothing. So the DRC report is the arbiter, and a method's
electrical violations must be zero before its net count means anything at all.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import router_methods as M  # noqa: E402
import shook_router as S  # noqa: E402

KICAD_PY = ("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/"
            "Versions/3.9/bin/python3")
ELECTRICAL = {"clearance", "shorting_items", "via_dangling", "hole_clearance",
              "copper_edge_clearance", "hole_to_hole", "solder_mask_bridge"}


def run(strategy: M.Strategy, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    board_path = out_dir / f"{strategy.name.replace('+', '_')}.kicad_pcb"

    # Regenerate the placement so every strategy starts from an IDENTICAL, generator-fresh
    # board. Reading whatever state the project board happens to be in is not experimental
    # hygiene -- and it broke outright once a previous run left the board in pcbnew's own
    # re-serialised format.
    subprocess.run([sys.executable, str(Path(__file__).parent / "gen_shook_pcb.py")],
                   capture_output=True, check=True)
    text = S._strip_existing_copper(S.BOARD_PATH.read_text())
    S.assert_axis_aligned(text)
    net_codes = S.read_board_nets(text)
    pads = S.read_pads(text)
    pbn = defaultdict(list)
    for p in pads:
        if p.net and not p.net.startswith("unconnected-"):
            pbn[p.net].append(p)
    pbn = {n: ps for n, ps in pbn.items() if len(ps) > 1}
    net_ids = {n: i + 1 for i, n in enumerate(sorted(pbn))}

    # The HV flag is read inside the search via the module constant, so set it per run.
    S.OFF_DIRECTION_COST = 3 if strategy.hv else 1
    if strategy.pf_grid:
        # Re-grid so one cell equals one routing slot. PathFinder's conflict model is
        # "two nets in one resource", and that only means what it should when the grid IS
        # the resource -- which is how the algorithm is normally deployed, and is not what a
        # fine geometric grid gives you.
        S.GRID = strategy.pf_grid

    t0 = time.time()
    grid = S.build_grid(pads, net_ids, 96.0, 66.0)
    router = S.Router(grid, net_ids)

    if strategy.fanout:
        M.fanout_escapes(router, pads, verbose=True)

    converged, iters, pour_stats = None, None, {}
    if strategy.pathfinder:
        pf = M.PathFinder(router, pads, pbn, hv=strategy.hv)
        converged, iters = pf.run(strategy.pf_iters, verbose=True)
        # PathFinder negotiates clearance itself; anything still shared is a real failure and
        # is reported as such rather than quietly written to the board.
        # Report only what actually failed. Marking every net unrouted whenever the loop
        # did not converge made PathFinder look like it routed nothing, when in fact it
        # routed almost everything and merely left some clearance conflicts unresolved --
        # two very different failures that the first version of this harness could not tell
        # apart, and that made the comparison meaningless.
        shared_nets = set()
        if not converged:
            for n, cells in pf.claimed.items():
                if any(pf.occ[l, y, x] > 1 for (l, x, y) in cells):
                    shared_nets.add(n)
        router.failed = [(n, ("pf", "unresolved"), ("pf", "unresolved"))
                         for n in sorted(pf.no_path | shared_nets)]
    else:
        for net in S.net_order(pbn):
            router.route_net(net, pbn[net], S.W_POWER if net in S.POWER_NETS else S.W_SIGNAL)
        pour_stats = {}
        for net in sorted(n for n in S.POUR_NETS if n in pbn):
            pour_stats[net] = router.drop_to_pour(net, pbn[net])
        if strategy.ripup:
            S.repair_failures(router, pads, pbn, 96.0, 66.0,
                              rounds=12, max_rip=7, verbose=True)

    elapsed = time.time() - t0
    unrouted = sorted({n for n, _a, _b in router.failed})
    # Count pour-drop failures too -- see shook_router.route_board. Without this the greedy
    # variants under-report, which is how `greedy+hv+fanout+ripup` came to be announced as
    # "0 unrouted" on a board with 55 unconnected items.
    if not strategy.pathfinder:
        for n, st in (pour_stats or {}).items():
            if st.get("failed"):
                unrouted = sorted(set(unrouted) | {n})

    out = S.inject_copper(text, router, net_codes, 96.0, 66.0)
    board_path.write_text(out)
    subprocess.run([KICAD_PY, str(Path(__file__).parent / "fill_zones.py")],
                   env={**__import__("os").environ, "WL_XSHOOK_BOARD": str(board_path)},
                   capture_output=True)

    # DRC reads its rules from the PROJECT file next to the board, and its footprint
    # libraries from the lib tables in the same directory. Without them KiCad silently falls
    # back to its own 0.2mm default net class -- which flagged the baseline for a 0.1984mm gap
    # against a rule this router never designed to, and reported 133 phantom
    # `lib_footprint_issues`. Copy the real ones in so every method is judged against the
    # rules it was actually routed to.
    import shutil
    proj = S.BOARD_PATH.parent
    shutil.copy(proj / "shook.kicad_pro", board_path.with_suffix(".kicad_pro"))
    for tbl in ("fp-lib-table", "sym-lib-table"):
        if (proj / tbl).exists() and not (out_dir / tbl).exists():
            shutil.copy(proj / tbl, out_dir / tbl)

    drc_path = out_dir / f"{strategy.name.replace('+', '_')}.drc.json"
    subprocess.run(["kicad-cli", "pcb", "drc", "--severity-all", "--format", "json",
                    "-o", str(drc_path), str(board_path)], capture_output=True)

    viol, elec, unconn = {}, 0, 0
    if drc_path.exists():
        d = json.loads(drc_path.read_text())
        for v in d.get("violations") or []:
            viol[v["type"]] = viol.get(v["type"], 0) + 1
        elec = sum(n for t, n in viol.items() if t in ELECTRICAL)
        unconn = len(d.get("unconnected_items") or [])

    length = sum(math.dist((s[0], s[1]), (s[2], s[3])) for s in router.segments)
    result = {
        "method": strategy.name, "note": strategy.note,
        "hv": strategy.hv, "fanout": strategy.fanout,
        "ripup": strategy.ripup, "pathfinder": strategy.pathfinder,
        "unrouted_nets": len(unrouted), "unrouted": unrouted,
        "segments": len(router.segments), "vias": len(router.vias),
        "track_mm": round(length, 1),
        "electrical_violations": elec, "unconnected_items": unconn,
        "violations": viol, "seconds": round(elapsed, 1),
        "pf_converged": converged, "pf_iters": iters,
        "board": str(board_path),
    }
    (out_dir / f"{strategy.name.replace('+', '_')}.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    name = sys.argv[1]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/routerbench")
    strat = next(s for s in M.METHODS if s.name == name)
    r = run(strat, out)
    print(json.dumps({k: v for k, v in r.items() if k != "unrouted"}, indent=2))
