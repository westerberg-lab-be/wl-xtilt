"""Monte Carlo of the gauge cue and the marker thresholds (fab-prep Task 9, Step 3).

SIMULATED, NOT MEASURED.

    monte_carlo(n=1000, seed=1) -> {threshold name: numpy array of n samples}

One ngspice deck holds `n` copies of each threshold network. Every resistor is the netlist's
own (found by the nets it joins) with its value drawn uniformly inside the netlist's own
`Tolerance` field; +3V0REF is drawn per copy inside the REF3030E's 0.1 % initial accuracy plus
its 0-70 C drift box (15 ppm/C x 70 C = 0.105 %, both from npf_budget; the REF30's 0.2 % and
50 ppm/C until fab-prep Task 5 fix round 1). Comparator offsets,
hysteresis and input currents are drawn inside the datasheet bounds npf_budget carries. Each
network is linear in its swept input, so a two-point `.dc` finds each copy's threshold exactly.

Uniform draws inside the bounds are a choice, not a datasheet fact: the datasheets give
bounds, not distributions. The point of the run is to set the sampled spread beside
npf_budget's worst-case arithmetic, which every sample must stay inside.

Networks (per copy):
  gauge1      VBAT at which GAUGE1 goes dark: VBAT -> R57/R58 -> VBAT_SENSE against
              +3V0REF -> R59/R60 -> GAUGE1_REF; LM339 VIO, and the input current of EVERY
              comparator input on VBAT_SENSE (counted from the netlist) plus GAUGE1's IN+,
              each 0..IIB max with GAUGE1's own pair within IIO max (0-70 C bounds)
  rail_fail   VBAT at which the TLV7041 override asserts (falling): VBAT -> R55/R56 against
              +3V0REF; resistor TCR 25 ppm/C at a drawn ambient, VIO, hysteresis 0..25 mV
  mark_v      the marker level at SHOOK_OUT before the output's own divider: MARK_V from
              +3V0REF -> R53/R54, the switch's 50 nA leakage, the buffer's 4.5 mV offset
  pack_rise   PACK_F at which a seated pack reads present (comparator output high at a +5V5
              drawn over 5.245-5.509 V less 0..0.35 V VOH drop, through R49)
  pack_fall   PACK_F at which a leaving pack reads absent (output low, 0..0.35 V VOL)
  hold_ratio  HOLD_TH / +5V5 (R51/R52)
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from hardware.gen import npf_budget as B  # noqa: E402
from hardware.spice import run as R  # noqa: E402

NGSPICE = shutil.which("ngspice")
MCP6004_VOS_MAX_V = 0.0045     # Microchip DS20001733L, VOS +/-4.5 mV (the budget's marker band)
TS12A12511_ILEAK_MAX_A = 50e-9  # SCDS248E (run.py's model: ILEAK=50n)
TLV7032_VIO_MAX_V = B.CMP_VIO_MAX_V
TLV7032_VHYS_MAX_V = B.CMP_VHYS_MAX_V


def vbat_sense_inputs(d: R.Design) -> list[tuple[str, str]]:
    """Every comparator input on VBAT_SENSE, (ref, pin), from the netlist. npf_budget carries
    input currents for the LM339DR only, so anything else there is refused."""
    found = sorted((ref, pin) for ref, pins in d.pins.items() for pin, (_, net) in pins.items()
                   if net == "VBAT_SENSE" and d.part[ref][0] != "Device")
    for ref, pin in found:
        assert d.mpn(ref) == "LM339DR" and d.pins[ref][pin][0] in ("-", "+"), (ref, pin)
    return found


def _r(d: R.Design, a: str, b: str) -> tuple[float, float]:
    """(value, tolerance) of the one resistor between nets a and b."""
    refs = d.between(a, b)
    assert len(refs) == 1, (a, b, refs)
    tol = d.fields[refs[0]].get("Tolerance", "")
    assert tol.endswith("%"), f"{refs[0]}: no Tolerance field ({tol!r})"
    return R.parse_value(d.value[refs[0]]), float(tol[:-1]) / 100


def _draw(rng, value_tol: tuple[float, float], n: int) -> np.ndarray:
    v, t = value_tol
    return v * (1 + rng.uniform(-t, t, n))


def _ref(rng, n: int) -> np.ndarray:
    drift = B.REF30_DRIFT_PPM_C * (B.T_AMB_RANGE_C[1] - B.T_AMB_RANGE_C[0])
    return B.V_REF3V0 * (1 + rng.uniform(-B.REF30_INITIAL, B.REF30_INITIAL, n)
                         + rng.uniform(-drift, drift, n))


def deck(d: R.Design, n: int, seed: int) -> tuple[str, dict]:
    """The ngspice deck, and the per-copy offsets applied after the .dc (VIO, hysteresis...)."""
    rng = np.random.default_rng(seed)
    L = ["* wl-xshook threshold Monte Carlo (fab-prep Task 9) -- SIMULATED, NOT MEASURED",
         "Vs sweep 0 0"]
    post: dict[str, np.ndarray] = {}
    # gauge1
    n_in = len(vbat_sense_inputs(d))
    iib, iio = B.LM339_IIB_MAX_A["0-70C"], B.LM339_IIO_MAX_A["0-70C"]
    s_hi, s_lo = _draw(rng, _r(d, "VBAT", "VBAT_SENSE"), n), _draw(rng, _r(d, "VBAT_SENSE", "AGND"), n)
    t_hi, t_lo = _draw(rng, _r(d, "+3V0REF", "GAUGE1_REF"), n), _draw(rng, _r(d, "GAUGE1_REF", "AGND"), n)
    ref = _ref(rng, n)
    i_own = rng.uniform(0, iib, n)
    i_plus = rng.uniform(np.maximum(0, i_own - iio), np.minimum(iib, i_own + iio))
    i_sense = i_own + rng.uniform(0, iib, (n, n_in - 1)).sum(axis=1)
    post["gauge1_vio"] = rng.uniform(-B.LM339_VIO_MAX_V["0-70C"], B.LM339_VIO_MAX_V["0-70C"], n)
    for k in range(n):
        L += [f"Bg{k} gv{k} 0 V=V(sweep)*1+6",
              f"Rgh{k} gv{k} gs{k} {s_hi[k]:.9g}", f"Rgl{k} gs{k} 0 {s_lo[k]:.9g}",
              f"Igm{k} 0 gs{k} {i_sense[k]:.6g}",
              f"Vgr{k} gr{k} 0 {ref[k]:.9g}",
              f"Rth{k} gr{k} gt{k} {t_hi[k]:.9g}", f"Rtl{k} gt{k} 0 {t_lo[k]:.9g}",
              f"Igp{k} 0 gt{k} {i_plus[k]:.6g}"]
    # rail_fail
    dt = rng.uniform(*B.T_AMB_RANGE_C, n) - 25.0
    u_hi = _draw(rng, _r(d, "VBAT", "VBAT_UV"), n) * (1 + rng.uniform(-1, 1, n) * B.RAIL_FAIL_R_TCR * dt)
    u_lo = _draw(rng, _r(d, "VBAT_UV", "AGND"), n) * (1 + rng.uniform(-1, 1, n) * B.RAIL_FAIL_R_TCR * dt)
    post["rail_ref"] = _ref(rng, n)
    post["rail_off"] = (rng.uniform(-TLV7032_VIO_MAX_V, TLV7032_VIO_MAX_V, n)
                        - rng.uniform(0, TLV7032_VHYS_MAX_V, n) / 2)
    for k in range(n):
        L += [f"Bu{k} uv{k} 0 V=V(sweep)*1+5", f"Ruh{k} uv{k} us{k} {u_hi[k]:.9g}", f"Rul{k} us{k} 0 {u_lo[k]:.9g}"]
    # mark_v
    m_hi, m_lo = _draw(rng, _r(d, "+3V0REF", "MARK_V"), n), _draw(rng, _r(d, "MARK_V", "AGND"), n)
    m_ref, m_leak = _ref(rng, n), rng.uniform(-TS12A12511_ILEAK_MAX_A, TS12A12511_ILEAK_MAX_A, n)
    post["mark_vos"] = rng.uniform(-MCP6004_VOS_MAX_V, MCP6004_VOS_MAX_V, n)
    for k in range(n):
        L += [f"Vm{k} mr{k} 0 {m_ref[k]:.9g}", f"Rmh{k} mr{k} mv{k} {m_hi[k]:.9g}",
              f"Rml{k} mv{k} 0 {m_lo[k]:.9g}", f"Im{k} 0 mv{k} {m_leak[k]:.6g}"]
    # pack present, rising (output high) and falling (output low)
    for tag, v_out in (("r", rng.uniform(B.V5V5_MIN, B.V5V5_MAX, n) - rng.uniform(0, B.CMP_VOH_DROP_MAX_V, n)),
                       ("f", rng.uniform(0, B.CMP_VOL_MAX_V, n))):
        p_hi, p_lo = _draw(rng, _r(d, "PACK_F", "PACK_SENSE"), n), _draw(rng, _r(d, "PACK_SENSE", "AGND"), n)
        q_hi, q_lo = _draw(rng, _r(d, "+3V0REF", "PACK_REF"), n), _draw(rng, _r(d, "PACK_REF", "AGND"), n)
        q_fb, q_ref = _draw(rng, _r(d, "PACK_ABSENT", "PACK_REF"), n), _ref(rng, n)
        post[f"pack_{tag}_off"] = (rng.uniform(-TLV7032_VIO_MAX_V, TLV7032_VIO_MAX_V, n)
                                   + (1 if tag == "r" else -1) * rng.uniform(0, TLV7032_VHYS_MAX_V, n) / 2)
        for k in range(n):
            L += [f"Bp{tag}{k} p{tag}{k} 0 V=V(sweep)*1+4", f"Rp{tag}h{k} p{tag}{k} ps{tag}{k} {p_hi[k]:.9g}",
                  f"Rp{tag}l{k} ps{tag}{k} 0 {p_lo[k]:.9g}", f"Vq{tag}{k} qr{tag}{k} 0 {q_ref[k]:.9g}",
                  f"Rq{tag}h{k} qr{tag}{k} q{tag}{k} {q_hi[k]:.9g}", f"Rq{tag}l{k} q{tag}{k} 0 {q_lo[k]:.9g}",
                  f"Vo{tag}{k} qo{tag}{k} 0 {v_out[k]:.9g}", f"Rq{tag}f{k} qo{tag}{k} q{tag}{k} {q_fb[k]:.9g}"]
    # hold threshold ratio
    h_hi, h_lo = _draw(rng, _r(d, "+5V5", "HOLD_TH"), n), _draw(rng, _r(d, "HOLD_TH", "AGND"), n)
    for k in range(n):
        L += [f"Vh{k} hv{k} 0 1", f"Rhh{k} hv{k} ht{k} {h_hi[k]:.9g}", f"Rhl{k} ht{k} 0 {h_lo[k]:.9g}"]
    L += [".dc Vs 0 1 1", ".end"]
    post["n_sense_inputs"] = np.array(n_in)
    return "\n".join(L) + "\n", post


def monte_carlo(n: int = 1000, seed: int = 1, design: R.Design | None = None) -> dict[str, np.ndarray]:
    if NGSPICE is None:
        raise RuntimeError("ngspice not found on PATH")
    d = design or R.Design.load()
    text, post = deck(d, n, seed)
    nodes = ([f"gs{k}" for k in range(n)] + [f"gt{k}" for k in range(n)] + [f"us{k}" for k in range(n)]
             + [f"mv{k}" for k in range(n)] + [f"psr{k}" for k in range(n)] + [f"qr{k}" for k in range(n)]
             + [f"psf{k}" for k in range(n)] + [f"qf{k}" for k in range(n)] + [f"ht{k}" for k in range(n)])
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "mc.txt"
        ctl = [".control", "set filetype=ascii", "set wr_vecnames", "set wr_singlescale", "run"]
        for i in range(0, len(nodes), 200):
            ctl.append(f"wrdata {out}.{i // 200} " + " ".join(f"v({x})" for x in nodes[i:i + 200]))
        ctl += ["quit", ".endc"]
        cir = Path(tmp) / "mc.cir"
        cir.write_text(text.replace(".end\n", "\n".join(ctl) + "\n.end\n"))
        proc = subprocess.run([NGSPICE, "-b", str(cir)], capture_output=True, text=True, cwd=tmp)
        cols = []
        for i in range(math.ceil(len(nodes) / 200)):
            f = Path(f"{out}.{i}")
            if proc.returncode != 0 or not f.exists():
                raise RuntimeError(f"ngspice failed:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}")
            a = np.loadtxt(f, skiprows=1)
            cols.append(a[:, 1:])
    v = np.concatenate(cols, axis=1)            # rows: sweep 0 and 1; columns: nodes in order
    blk = {name: v[:, j * n:(j + 1) * n] for j, name in enumerate(
        ("gs", "gt", "us", "mv", "psr", "qr", "psf", "qf", "ht"))}

    def crossing(f0, f1, x0):                   # input where f (linear in the sweep) is zero
        return x0 - f0 / (f1 - f0)

    res = {}
    # GAUGE1 dark when IN- (VBAT_SENSE) falls to IN+ (tap) less VIO; VBAT = sweep + 6
    f = blk["gs"] - blk["gt"] + post["gauge1_vio"]
    res["gauge1"] = crossing(f[0], f[1], 6.0)
    f = blk["us"] - (post["rail_ref"] + post["rail_off"])
    res["rail_fail"] = crossing(f[0], f[1], 5.0)
    res["mark_v"] = blk["mv"][0] + post["mark_vos"]
    f = blk["psr"] - blk["qr"] - post["pack_r_off"]
    res["pack_rise"] = crossing(f[0], f[1], 4.0)
    f = blk["psf"] - blk["qf"] - post["pack_f_off"]
    res["pack_fall"] = crossing(f[0], f[1], 4.0)
    res["hold_ratio"] = blk["ht"][0]
    res["n_sense_inputs"] = post["n_sense_inputs"]
    return res


def summary(res: dict[str, np.ndarray]) -> str:
    n = int(res["n_sense_inputs"])
    lo, hi = B._hold_th_ratio_bounds()
    rows = [
        ("gauge1 (V)", res["gauge1"], f"budget worst-case low {B.gauge1_cue_min_v(n, '0-70C'):.4f}, nominal {B.v_start():.4f}"),
        ("rail_fail (V)", res["rail_fail"], f"budget {B.rail_fail_trip_v('min'):.4f} .. {B.rail_fail_trip_v('max'):.4f}"),
        ("mark_v (V)", res["mark_v"], f"budget nominal {B.mark_v():.5f}; 0.125 +/- 0.025 contract"),
        ("pack_rise (V)", res["pack_rise"], f"budget nominal {B.PACK_PRESENT_RISE_V:.4f} at +5V5 max"),
        ("pack_fall (V)", res["pack_fall"], f"budget nominal {B.PACK_PRESENT_FALL_V:.4f}"),
        ("hold_ratio", res["hold_ratio"], f"budget bounds {lo:.5f} .. {hi:.5f}"),
    ]
    out = []
    for name, x, ref in rows:
        out.append(f"{name:14s} min {x.min():.5f}  p0.1 {np.percentile(x, 0.1):.5f}  median {np.median(x):.5f}  "
                   f"p99.9 {np.percentile(x, 99.9):.5f}  max {x.max():.5f}   [{ref}]")
    return "\n".join(out)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    print(f"SIMULATED, NOT MEASURED: {n} copies, uniform draws inside each bound")
    print(summary(monte_carlo(n)))
