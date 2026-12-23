"""Noise of the signal chain, in two parts (fab-prep Task 9, Step 3).

SIMULATED, NOT MEASURED.

    front_end() -> dict    the RMS converter's input, RMSIN_X - BIAS_X (one axis, X)
    post_rms()  -> dict    TILT_OUT, from the three converter outputs onward

The LTC1966 is nonlinear (it squares), so a small-signal noise analysis cannot pass through it:
the chain is split there. The front end's noise is what the converter measures at rest (its
output is the RMS of whatever reaches it); the post-RMS chain's noise is what rides on the DC.

Both start from the swap_step bench run.py generates from the netlist (every passive with its
own value), with the rails as DC at their simulated levels. The behavioural models are
noiseless, so the parts' own noise is added here, each from its data sheet, as a voltage in
series with the part and run through ngspice's AC transfer function from that point:

  ADXL354   22.5 ug/rtHz, white (ADXL354 Rev. B Table 1, +/-2 g), on the acceleration input
            itself (the data sheet refers it to the input), rolled off at the sensor's own
            1.9 kHz bandwidth (same table), which the behavioural model does not carry
  MCP6004   28 nV/rtHz at 1 kHz (DS20001733L, eni) with a 1/f corner at 107 Hz, fitted to the
            data sheet's Figure 2-12 (~290 nV/rtHz at 1 Hz, ~95 at 10 Hz) and consistent with
            its 6.1 uVp-p over 0.1-10 Hz
  REF3030E  0.51 uV/rtHz white, from 51 uVrms over 10 Hz-10 kHz (TI SBVS032K, revised December
            2025, p. 6, Section 6.5, REF3030E row; re-read 2026-12-07). U4 is the REF30E since
            fab-prep Task 5 fix round 1 (2026-12-07). Until fab-prep Task 7 this bench used the
            REF30's 94 uVrms (p. 8, Section 6.6, REF3030 row) and overstated the reference's
            share. The data sheet gives nothing below 10 Hz (its 24 uVpp over 0.1-10 Hz is a peak
            figure), so no 1/f is added -- an understatement there.

The resistors' thermal noise (and the diodes' shot noise) is ngspice's own `.noise`. The
LTC1966's own noise is not included: the data sheet gives none this bench could use.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from hardware.spice import run as R  # noqa: E402

NGSPICE = shutil.which("ngspice")
F_LO, F_HI, PTS = 0.01, 100e3, 40      # analysis span (Hz) and points per decade
ADXL354_EN_G = 22.5e-6                  # g/rtHz
ADXL354_BW_HZ = 1.9e3
MCP6004_EN_1K, MCP6004_FC_HZ = 28e-9, 107.0
REF3030_EN = 51e-6 / np.sqrt(10e3 - 10)    # the REF3030E (see the docstring)


def en_mcp6004(f):
    return MCP6004_EN_1K * np.sqrt(1 + MCP6004_FC_HZ / f)


def en_adxl354(f):
    return ADXL354_EN_G / np.sqrt(1 + (f / ADXL354_BW_HZ) ** 2)


def en_ref3030(f):
    return REF3030_EN + 0 * f


def _dc_bench() -> str:
    """swap_step's text, no motion, with the replayed rails as DC and no analysis."""
    text, _ = R.generate("swap_step", t_stop=1.0)
    text = text[:text.index(".control")]
    text = re.sub(r"(?m)^\.tran .*$\n", "", text)
    out = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^(V5|V3|Vswap) (\S+) 0 PWL\((\S+) (\S+)", lines[i])
        if m:
            out.append(f"{m.group(1)} {m.group(2)} 0 DC {m.group(4)}")
            i += 1
            while i < len(lines) and lines[i].startswith("+"):
                i += 1
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def _inject(text: str, inst: str, pin_index: int) -> tuple[str, str]:
    """Put `Vn_<inst>` (AC 0 for now) in series with node `pin_index` of instance `inst`."""
    m = re.search(rf"(?m)^(X{inst}) (.*)$", text)
    assert m, inst
    nodes = m.group(2).split()
    node = nodes[pin_index]
    nodes[pin_index] = f"{node}_n{inst}"
    src = f"Vn_{inst}"
    new = f"X{inst} {' '.join(nodes)}\n{src} {node}_n{inst} {node} DC 0 AC 0"
    if pin_index == 2 and "ADXL354_AXIS" in m.group(2):   # the sensor's output: source on its side
        new = f"X{inst} {' '.join(nodes)}\n{src} {node} {node}_n{inst} DC 0 AC 0"
    return text[:m.start()] + new + text[m.end():], src


def _run(text: str, out_expr: str, sources: list[str], noise_in: str) -> dict:
    if NGSPICE is None:
        raise RuntimeError("ngspice not found on PATH")
    with tempfile.TemporaryDirectory() as tmp:
        # the noise analysis first, so that its spectral plot is noise1 (ngspice numbers plots
        # by analysis count, ac runs included)
        ctl = [".control", "set filetype=ascii", "set wr_vecnames", "set wr_singlescale"]
        ctl += [f"alter @{t.lower()}[acmag] = 0" for t in sources]
        ctl += [f"noise {out_expr.replace(' ', '')} {noise_in} dec {PTS} {F_LO} {F_HI}",
                "setplot noise1", f"wrdata {tmp}/n.txt onoise_spectrum inoise_spectrum"]
        for k, s in enumerate(sources):
            for t in sources:
                ctl.append(f"alter @{t.lower()}[acmag] = {1 if t == s else 0}")
            ctl += [f"ac dec {PTS} {F_LO} {F_HI}", f"let h = mag({out_expr})",
                    f"wrdata {tmp}/h{k}.txt h"]
        ctl += ["quit", ".endc"]
        shutil.copyfile(R.MODELS, Path(tmp) / R.MODELS.name)
        cir = Path(tmp) / "noise.cir"
        cir.write_text(text + "\n" + "\n".join(ctl) + "\n.end\n")
        proc = subprocess.run([NGSPICE, "-b", str(cir)], capture_output=True, text=True, cwd=tmp)
        try:
            n = np.loadtxt(f"{tmp}/n.txt", skiprows=1)
            hs = [np.loadtxt(f"{tmp}/h{k}.txt", skiprows=1) for k in range(len(sources))]
        except OSError as e:
            raise RuntimeError(f"ngspice failed:\n{proc.stdout[-3000:]}\n{proc.stderr[-2000:]}") from e
    f = n[:, 0]
    res = {"f": f, "resistors": n[:, 1], "gain_in": n[:, 1] / np.maximum(n[:, 2], 1e-30)}
    for s, h in zip(sources, hs):
        assert np.allclose(h[:, 0], f, rtol=1e-6)
        res["H_" + s] = h[:, 1]
    return res


def _band(f, density, lo, hi) -> float:
    m = (f >= lo) & (f <= hi)
    return float(np.sqrt(np.trapezoid(density[m] ** 2, f[m])))


def _total(res: dict, ens: dict) -> np.ndarray:
    tot = res["resistors"] ** 2
    for s, en in ens.items():
        tot = tot + (res["H_" + s] * en(res["f"])) ** 2
    return np.sqrt(tot)


def front_end(axis: str = "X") -> dict:
    """Noise at the converter's input (RMSIN - BIAS) of one axis, and referred to the input
    in g through the bench's own gain from the acceleration source (in g) to that point."""
    text = _dc_bench()
    text = re.sub(rf"(?m)^(Vacc_{axis} accel_{axis} 0) 0 .*$", r"\1 DC 0 AC 1", text)
    d = R.Design.load()
    srcs = {}
    srcs[f"Vacc_{axis}"] = en_adxl354
    buf = next(r for r in d.by_mpn("MCP6004-I/SL") if f"HP_{axis}" in d.nets(r))
    unit = next(u for u, (o, _, _) in enumerate(R._OPAMP_UNITS) if d.pin(buf, o) == f"HP_{axis}")
    text, s = _inject(text, f"{buf}{'ABCD'[unit]}", 0)
    srcs[s] = en_mcp6004
    unit = next(u for u, (o, _, _) in enumerate(R._OPAMP_UNITS) if d.pin(buf, o) == "VBIAS")
    text, s = _inject(text, f"{buf}{'ABCD'[unit]}", 0)
    srcs[s] = en_mcp6004
    text = re.sub(r"(?m)^(V3 \S+ 0 DC \S+)$", r"\1 AC 0", text)
    srcs["V3"] = en_ref3030
    res = _run(text, f"v(RMSIN_{axis}, BIAS_{axis})", list(srcs), f"Vacc_{axis}")
    res["total"] = _total(res, srcs)
    res["sources"] = list(srcs)
    return res


def _op_value(text: str, node: str) -> float:
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(R.MODELS, Path(tmp) / R.MODELS.name)
        cir = Path(tmp) / "op.cir"
        cir.write_text(text + f"\n.control\nop\nprint v({node})\nquit\n.endc\n.end\n")
        out = subprocess.run([NGSPICE, "-b", str(cir)], capture_output=True, text=True, cwd=tmp).stdout
    return float(re.search(rf"(?mi)^v\({node}\) = (\S+)$", out).group(1))


def post_rms(v_rest: float) -> dict:
    """Noise at TILT_OUT with the three converter outputs held at `v_rest` (what the front
    end's noise makes them read at rest), referred to RMS_X."""
    text = _dc_bench()
    # each converter becomes its 8 Mohm input (which sets RMSIN's DC level) and, at the top
    # level, a source holding its output at v_rest
    text = re.sub(r"(?m)^X(\S+) (RMSIN_\w) (BIAS_\w) (RMS_\w) LTC1966 .*$",
                  rf"X\1 \2 \3 LTC1966_IN\nV\1 \4 0 DC {v_rest:.6g}", text)
    text += "\n.subckt LTC1966_IN in1 in2\nRin in1 in2 8Meg\n.ends LTC1966_IN\n"
    text = re.sub(r"(?m)^(VU\d+ RMS_X 0 DC \S+)$", r"\1 AC 0", text)
    noise_in = re.search(r"(?m)^(VU\d+) RMS_X 0", text).group(1)
    d = R.Design.load()
    srcs = {}
    for ref in d.by_mpn("MCP6004-I/SL"):
        for u, (o, _, _) in enumerate(R._OPAMP_UNITS):
            if re.search(rf"(?m)^X{ref}{'ABCD'[u]} ", text) and d.pin(ref, o) not in (
                    "HP_X", "HP_Y", "HP_Z", "VBIAS"):
                text, s = _inject(text, f"{ref}{'ABCD'[u]}", 0)
                srcs[s] = en_mcp6004
    text = re.sub(r"(?m)^(V3 \S+ 0 DC \S+)$", r"\1 AC 0", text)
    srcs["V3"] = en_ref3030
    res = _run(text, "v(TILT_OUT)", list(srcs), noise_in)
    res["tilt_out_dc"] = _op_value(text, "TILT_OUT")
    res["total"] = _total(res, srcs)
    res["sources"] = list(srcs)
    return res


def report() -> str:
    fe = front_end()
    f = fe["f"]
    g_pass = float(np.max(fe["gain_in"]))
    lines = ["SIMULATED, NOT MEASURED. Front end, X axis, at the LTC1966 input (RMSIN_X - BIAS_X):",
             f"  passband gain {g_pass * 1e3:.1f} mV/g (from the acceleration source)"]
    for lo, hi in ((2, 10), (0.1, 100e3)):
        tot = _band(f, fe["total"], lo, hi)
        lines.append(f"  {lo:g} Hz-{hi:g} Hz: {tot * 1e6:.2f} uV rms total "
                     f"(resistors {_band(f, fe['resistors'], lo, hi) * 1e6:.2f}; "
                     + ", ".join(f"{s} {_band(f, fe['H_' + s] * en(f), lo, hi) * 1e6:.2f}"
                                 for s, en in zip(fe['sources'], (en_adxl354, en_mcp6004, en_mcp6004, en_ref3030)))
                     + f") = {tot / g_pass * 1e6:.1f} ug rms at the passband gain")
    v_rest = _band(f, fe["total"], 0.1, 100e3)
    pr = post_rms(v_rest)
    f2 = pr["f"]
    lines.append(f"Post-RMS chain at TILT_OUT (converter outputs held at {v_rest * 1e6:.1f} uV; TILT_OUT "
                 f"{pr['tilt_out_dc'] * 1e3:.3f} mV DC): gain from RMS_X {pr['gain_in'][0]:.3f} V/V at {f2[0]:g} Hz")
    for lo, hi in ((0.1, 10), (0.01, 1e3)):
        ens = {src: (en_ref3030 if src == "V3" else en_mcp6004) for src in pr["sources"]}
        lines.append(f"  {lo:g} Hz-{hi:g} Hz: {_band(f2, pr['total'], lo, hi) * 1e6:.2f} uV rms "
                     f"(resistors {_band(f2, pr['resistors'], lo, hi) * 1e6:.2f}; "
                     + ", ".join(f"{src} {_band(f2, pr['H_' + src] * en(f2), lo, hi) * 1e6:.2f}"
                                 for src, en in ens.items()) + ")")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
