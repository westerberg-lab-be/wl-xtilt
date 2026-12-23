"""Routing strategies, implemented side by side so they can be measured against each other.

WHY THIS FILE EXISTS

`tilt_router.py` grew by accretion: greedy sequential routing, then best-of-N net orderings,
then rip-up-and-reroute. Each addition was judged by "did the unrouted count go down", which
is a weak test — the count also moves when nothing about the method changed, because a
best-of-N loop over net *orderings* means the result is partly a property of the permutation
rather than of the board.

This module implements the standard techniques as separable, individually switchable pieces
and runs them under identical conditions from the same placement, so the comparison says
something. Every method here is run with `attempts=1` — no best-of-N — because best-of-N is
itself a strategy and mixing it in confounds everything else.

THE METHODS

  greedy        Route nets one at a time, shortest first, each one permanently. The weakest
                approach and the baseline everything else is measured against.
  ripup         Greedy, then repeatedly: find what is in the way of a failed connection, rip
                those nets out, route the failed one first, put the others back. Ad-hoc, and
                fundamentally pairwise -- it can ask "who blocks THIS net" but never "which of
                these three nets should yield".
  hv            Preferred layer directions: F.Cu prefers horizontal, B.Cu vertical, enforced
                as a cost rather than a ban. Crossings become vias by construction instead of
                collisions to route around. The oldest trick in two-layer layout.
  fanout        Escape-route every fine-pitch pad outward to clear space FIRST, before any
                net-level routing, deterministically from package geometry. Removes the
                dependence of a pin's escape on what happened to be routed before it.
  pathfinder    Negotiated congestion (Nair 1995 / McMurchie & Ebeling 1995), the algorithm
                that replaced ad-hoc rip-up in real routers. Nets are ALLOWED to overlap;
                shared cells carry a cost that grows each iteration, and every net is
                re-routed every iteration. Nets with alternatives drift out of contested
                space, nets without keep it. No ordering luck at all: the result is a
                property of the board, not of the sequence.

WHAT IS BEING MEASURED

Unrouted nets is the headline, but on its own it is misleading — a router that ignores
clearance routes everything. So each run is written to its own board file, the pour is filled
with KiCad's own filler, and `kicad-cli pcb drc` is the arbiter. A method only counts if its
electrical violations are zero.
"""
from __future__ import annotations

import heapq
import math
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tilt_router as S  # noqa: E402


@dataclass(frozen=True)
class Strategy:
    name: str
    hv: bool = False            # preferred layer directions
    fanout: bool = False        # escape fine-pitch pads first
    ripup: bool = False         # ad-hoc rip-up and reroute after the main pass
    pathfinder: bool = False    # negotiated congestion instead of greedy
    pf_iters: int = 14
    pf_grid: float = 0.0        # if set, re-grid for PathFinder so radius 1 cell == the rule
    note: str = ""


METHODS = [
    Strategy("greedy", note="baseline: one net at a time, permanently"),
    Strategy("greedy+hv", hv=True, note="+ preferred layer directions"),
    Strategy("greedy+fanout", fanout=True, note="+ fine-pitch escapes routed first"),
    Strategy("greedy+ripup", ripup=True, note="+ ad-hoc rip-up and reroute"),
    Strategy("greedy+hv+fanout+ripup", hv=True, fanout=True, ripup=True,
             note="all of the classical heuristics together"),
    Strategy("pathfinder", pathfinder=True, note="negotiated congestion"),
    Strategy("pathfinder+hv", pathfinder=True, hv=True, note="negotiated congestion + HV"),
    Strategy("pathfinder+hv+fanout", pathfinder=True, hv=True, fanout=True,
             note="negotiated congestion + everything"),
    # A grid of exactly (W_SIGNAL + CLEARANCE)/2 makes a ONE-CELL footprint equal the real
    # spacing rule, which the 0.125mm grid cannot express at any integer radius: 1 cell is
    # 0.25mm (too loose), 2 cells 0.50mm (too strict), against a 0.35mm requirement. On the
    # fine grid PathFinder was therefore searching for a solution its own conflict test
    # forbade, and plateaued at a constant 13224 shared cells while the penalty factor ran
    # to 225 with no effect.
    Strategy("greedy+hv+ripup", hv=True, ripup=True,
             note="the two techniques that measured as helping, without fanout"),
    Strategy("pathfinder+hv+resgrid", pathfinder=True, hv=True, pf_grid=0.175,
             note="negotiated congestion on a RESOURCE grid (1 cell = 1 track slot)"),
]


# ---------------------------------------------------------------------------
# Fanout: escape the fine-pitch pads before anything else competes for the room
# ---------------------------------------------------------------------------
FINE_PITCH_PAD_MM = 0.5   # a pad narrower than this is on a fine-pitch part


def fanout_escapes(router, pads, verbose=False) -> int:
    """Route a short outward stub from every fine-pitch pad, before net routing starts.

    A pad on a 0.65mm-pitch MSOP-8 has exactly one way out: straight along its own long axis.
    Route the board net-by-net and whether that escape survives depends on what happened to
    be routed earlier -- which is why every unroutable pad on this board was an inner pin of
    the three LTC1966s. Doing the escapes first, from package geometry alone, removes the
    dependence entirely.

    This is deliberately minimal: a stub to just outside the pad, on the pad's own outward
    axis. Real fanout would take each pin to a via on a regular grid; that is a bigger idea
    and this is enough to test whether escape-ordering is what matters.
    """
    done = 0
    by_ref: dict[str, list] = {}
    for p in pads:
        by_ref.setdefault(p.ref, []).append(p)

    for ref, plist in by_ref.items():
        if not plist or min(min(p.w, p.h) for p in plist) > FINE_PITCH_PAD_MM:
            continue
        cx = sum(p.x for p in plist) / len(plist)
        cy = sum(p.y for p in plist) / len(plist)
        for pad in plist:
            if not pad.net or pad.net.startswith("unconnected-"):
                continue
            nid = router.net_ids.get(pad.net)
            if nid is None:
                continue
            # outward along the pad's LONG axis, away from the package centre
            if pad.w >= pad.h:
                dx, dy = (1.0 if pad.x >= cx else -1.0), 0.0
                reach = pad.w / 2 + 0.5
            else:
                dx, dy = 0.0, (1.0 if pad.y >= cy else -1.0)
                reach = pad.h / 2 + 0.5
            tx, ty = pad.x + dx * reach, pad.y + dy * reach
            gx, gy = router.g.cell(tx, ty)
            if not (0 <= gx < router.g.nx and 0 <= gy < router.g.ny):
                continue
            layer = S.F_CU if not pad.is_th and "F.Cu" in pad.layers else S.F_CU
            forb = router.g.forbidden_for(nid, S.W_SIGNAL)
            if forb[layer, gy, gx]:
                continue
            starts = router._cells_of(pad, nid)
            if not starts:
                continue
            path = router._search(pad.net, starts, {(layer, gx, gy)}, forb, forb)
            if path is not None:
                router._commit(pad.net, path, S.W_SIGNAL)
                done += 1
    if verbose:
        print(f"   fanout: {done} fine-pitch escapes pre-routed")
    return done


# ---------------------------------------------------------------------------
# PathFinder: negotiated congestion
# ---------------------------------------------------------------------------
class PathFinder:
    """Negotiated-congestion routing.

    The idea that makes it different from everything else here: **overlap is allowed during
    routing and priced afterwards.** Each iteration every net is ripped up and re-routed, and
    a cell's cost is

        cost = base_step * (1 + history[cell]) * (1 + present_factor * other_users[cell])

    `history` accumulates over iterations for cells that were ever contested, so a cell that
    keeps causing conflicts becomes permanently expensive and nets learn to avoid it.
    `present_factor` grows each iteration, so tolerance for sharing falls to zero and the
    solution is squeezed toward legality.

    The consequence is the one that matters for this comparison: **the answer does not depend
    on net order.** Every net is routed every iteration against the same cost field, so no net
    gets a permanent advantage from having gone first. A greedy router's result is partly a
    property of its permutation; this one's is a property of the board.
    """

    def __init__(self, router, pads, pads_by_net, hv: bool):
        self.r = router
        self.pads = pads
        self.pbn = pads_by_net
        self.hv = hv
        g = router.g
        self.occ = np.zeros((2, g.ny, g.nx), dtype=np.int32)
        self.hist = np.zeros((2, g.ny, g.nx), dtype=np.float32)
        self.claimed: dict[str, list] = {}
        self.pfac = 0.5
        self.no_path: set = set()

    # -- claiming ------------------------------------------------------
    def _footprint(self, path, width):
        """Cells a path claims, sized so that two nets overlapping is EXACTLY a clearance
        violation -- no stricter and no looser.

        The radius is (width + clearance)/2, NOT clearance + width/2. Both nets claim, so the
        rule the router actually enforces is 2r. Two tracks need centre-to-centre >= w + C,
        hence r = (w + C)/2. Using C + w/2 makes 2r = 2C + w, which demands an extra full
        clearance between every pair of nets -- 43% too strict on this board's numbers.
        That was enough to make PathFinder unable to converge at all: it spent fourteen
        iterations failing to satisfy a rule DRC never asked for, and reported 305-635
        violations that were mostly its own invention.
        """
        g = self.r.g
        rad = max(1, int(round(((width + S.CLEARANCE) / 2) / S.GRID)))
        cells = set()
        for (l, x, y) in path:
            for dy in range(-rad, rad + 1):
                yy = y + dy
                if not (0 <= yy < g.ny):
                    continue
                dx = int(math.sqrt(max(rad * rad - dy * dy, 0)))
                for xx in range(max(x - dx, 0), min(x + dx, g.nx - 1) + 1):
                    cells.add((l, xx, yy))
        return cells

    def _claim(self, net, cells, delta):
        for (l, x, y) in cells:
            self.occ[l, y, x] += delta

    # -- cost-aware search --------------------------------------------
    def _route(self, net, pads_of_net):
        """Dijkstra over the negotiated cost field. Hard blocks only for pads and board edge;
        every other net's copper is expensive, not forbidden."""
        g, R = self.r.g, self.r
        nid = R.net_ids[net]
        hard = g.hard
        pad_block = np.empty_like(hard)
        from scipy import ndimage
        rad = int(math.ceil((S.CLEARANCE + S.W_SIGNAL / 2) / S.GRID))
        yy, xx = np.ogrid[-rad:rad + 1, -rad:rad + 1]
        disc = (xx * xx + yy * yy) <= rad * rad
        for l in (S.F_CU, S.B_CU):
            foreign_pads = (R.pad_copper[l] != 0) & (R.pad_copper[l] != nid)
            pad_block[l] = ndimage.binary_dilation(foreign_pads, structure=disc) | hard[l]

        connected = [pads_of_net[0]]
        remaining = list(pads_of_net[1:])
        all_cells: set = set()
        paths = []
        while remaining:
            best_i, best_d = 0, float("inf")
            for i, p in enumerate(remaining):
                d = min((p.x - q.x) ** 2 + (p.y - q.y) ** 2 for q in connected)
                if d < best_d:
                    best_i, best_d = i, d
            target = remaining.pop(best_i)
            starts = [c for p in connected for c in R._cells_of(p, nid)]
            starts += [(l, x, y) for (l, x, y) in all_cells]
            goals = set(R._cells_of(target, nid))
            if not starts or not goals:
                connected.append(target)
                continue
            path = self._dijkstra(nid, starts, goals, pad_block)
            if path is not None:
                paths.append(path)
                all_cells |= set(path)
            else:
                self.no_path.add(net)
            connected.append(target)
        return paths

    def _dijkstra(self, nid, starts, goals, pad_block):
        g = self.r.g
        occ, hist, pfac = self.occ, self.hist, self.pfac
        nx, ny = g.nx, g.ny
        dist: dict = {}
        prev: dict = {}
        pq = []
        for s in starts:
            dist[s] = 0.0
            heapq.heappush(pq, (0.0, s))
        while pq:
            d, cur = heapq.heappop(pq)
            if d > dist.get(cur, 1e18):
                continue
            if cur in goals:
                path = [cur]
                while path[-1] in prev:
                    path.append(prev[path[-1]])
                return path[::-1]
            l, x, y = cur
            if self.hv:
                along = 1.0 if S.PREFERRED_AXIS[l] == "x" else float(S.OFF_DIRECTION_COST)
                across = float(S.OFF_DIRECTION_COST) if S.PREFERRED_AXIS[l] == "x" else 1.0
            else:
                along = across = 1.0
            for nl, nxx, nyy, base in ((l, x + 1, y, along), (l, x - 1, y, along),
                                       (l, x, y + 1, across), (l, x, y - 1, across),
                                       (1 - l, x, y, float(S.VIA_COST))):
                if not (0 <= nxx < nx and 0 <= nyy < ny) or pad_block[nl, nyy, nxx]:
                    continue
                others = int(occ[nl, nyy, nxx])
                cost = base * (1.0 + float(hist[nl, nyy, nxx])) * (1.0 + pfac * others)
                nd = d + cost
                key = (nl, nxx, nyy)
                if nd < dist.get(key, 1e18):
                    dist[key] = nd
                    prev[key] = cur
                    heapq.heappush(pq, (nd, key))
        return None

    # -- the loop ------------------------------------------------------
    def run(self, iters, verbose=True):
        order = S.net_order(self.pbn)
        for it in range(1, iters + 1):
            for net in order:
                if net in self.claimed:
                    self._claim(net, self.claimed[net], -1)
                    del self.claimed[net]
                w = S.W_POWER if net in S.POWER_NETS else S.W_SIGNAL
                paths = self._route(net, self.pbn[net])
                cells: set = set()
                for p in paths:
                    cells |= self._footprint(p, w)
                self.claimed[net] = cells
                self._claim(net, cells, +1)
                self._paths_of(net, paths, w)
            shared = int((self.occ > 1).sum())
            if verbose:
                print(f"   pf iter {it}: {shared} over-used cells, pfac={self.pfac:.2f}")
            if shared == 0:
                return True, it
            self.hist[self.occ > 1] += 1.0
            self.pfac *= 1.6
        return False, iters

    def _paths_of(self, net, paths, width):
        """Record the geometry so a board can be written at the end."""
        self.r.segments = [s for s in self.r.segments if s[6] != net]
        self.r.vias = [v for v in self.r.vias if v[2] != net]
        for path in paths:
            self.r._commit(net, path, width)
