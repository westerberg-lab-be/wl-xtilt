"""Generate and run the ngspice benches for the NP-F hot-swap and the swap marker (spec §8.4).

SIMULATED, NOT MEASURED.

    simulate(bench, **scenario) -> {node name: numpy array, ..., "time": array}

`bench` is "power_path" or "swap_step". The bench is GENERATED on every call from three sources,
so no value can go stale:

  * the exported netlist (hardware/shook/shook.net): every resistor, capacitor, diode, ferrite,
    jumper and trimmer on the bench's nets is emitted with its own value; every IC is found by
    its MPN and wired by its pin FUNCTION (reference designators appear only as comments);
  * hardware/gen/npf_budget.py: corners (bank tolerance and ageing, inrush tolerance), the design
    load, the LP2951 dropout, the back-feed bound -- and a cross-check that the netlist still
    carries the values the budget was closed on (a mismatch raises, rather than simulating a
    design nobody budgeted);
  * hardware/spice/models.lib: the behavioural models, each labelled with its source.

The filled bench is written to hardware/spice/out/<bench>-<hash>.cir (git-ignored) and run with
`ngspice -b`; results are cached on disk under the same hash, so an unchanged design re-runs
nothing and a changed one cannot hit a stale result.

Scenario keywords (all optional):
  pack_out_at_s, pack_in_at_s   pack removed / seated at these times (s)
  v_out_pack, v_in_pack         the outgoing pack's voltage / the incoming pack's voltage (V)
  bounce                        [(t_s, connected), ...] extra contact edges
  sw1_off_at_s                  SW1 opened at this time
  bank_v0                       bank voltage at t = 0 (pack then starts absent unless removed)
  bank                          "eol" (default: -10 % tolerance, -30 % ageing, 4x ESR),
                                "nom" (1.0 F, initial ESR), or set by corner="inrush"
  corner                        "inrush": bank C +30 % and ESR 0, inrush R at -5 %, entry
                                ferrite DCR 0 -- every uncertain series term at its low end
  out_filt_sine                 (amplitude_V, f_Hz): OUT_FILT = rest + A (1 - cos 2 pi f t)
  override                      "switch" (default) or "wire" (COM tied to NC, for comparison)
  motion_g                      (amplitude_g, f_Hz) sine on all three axes (swap_step only)
  jp2                           "default" (1.0 g FS) or "alt" (0.25 g FS)    (swap_step only)
  rail_fail                     False: leave the TLV7041 rail-failure override out (comparison)
  snubber                       False: leave the GND_SW snubber's 1 uF out (comparison)
  gate_junction                 False: LTC4412HV without the assumed GND-GATE junction
  cc_f                          the three LTC1966 coupling caps at this value (F) instead of the
                                netlist's (comparison; swap_step only)
  t_stop, tmax                  analysis length and maximum step (s)
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from hardware.gen import npf_budget as B  # noqa: E402
from hardware.gen.check_shook_netlist import (  # noqa: E402
    _NET_RE,
    _NODE_RE,
    DEFAULT_NET_PATH,
    parse_component_fields,
    parse_component_values,
)

SPICE_DIR = Path(__file__).resolve().parent
MODELS = SPICE_DIR / "models.lib"
OUT_DIR = SPICE_DIR / "out"
NGSPICE = shutil.which("ngspice")

# ---------------------------------------------------------------------------------------------
# Bench assumptions that are not in the netlist or npf_budget. Each is stated, and each is set
# in the direction that makes its test harder to pass.
# ---------------------------------------------------------------------------------------------
# Pack internal resistance (cells + protection FETs + plate + lead). No Sony figure was found.
# 20 mohm is below any protected 2S Li-ion pack's DC resistance (cells alone are tens of mohm
# each), so it OVERSTATES inrush; elsewhere it is immaterial at 10 mA.
R_PACK_OHM = 0.020
# BLM18KG221SN1D DCR 0.050 ohm max initial (npf_budget PARTS["ferrite"]); the netlist field
# DCR_max is used where a ferrite carries one.
FERRITE_DCR_FALLBACK = {"BLM18KG221SN1D": 0.050}
# The receiver on the BNC: not specified in this repository (npf_budget LOAD_MA note). 1 Mohm, a
# DAQ-like load; the 100 ohm output resistor drops < 1 mV into it.
R_RECEIVER_OHM = 1.0e6
# RV1 gain trim at the 1.0 g design's nominal: Rg_a = R_gtrim_fixed + RV1 = 9.87 k for G' = 13.26
# with Rf_a = 121 k (gen_shook_detector.py, STEP 3, "F1"; derived 2026-12-08: the spin target
# needs G' = 13.26 for a 400 mV/g part once the sensor's own 32k output resistance is counted).
# Until 2026-12-08 this was 10.0 k for G' = 11.0 with Rf_a = 100 k. ONE setting, so no bench here
# asks whether RV1 can REACH the gain a part needs: tests/test_netlist.py::
# test_gain_trim_reaches_the_spin_target_across_the_sensor_sensitivity_spread asks that.
RG_A_NOMINAL = 9.87e3
# LP2951 (SNVS764R §6.6, LP2951AC column): Vref 1.235 V typ; line regulation 0.2 % max over
# (VONOM + 1 V)..30 V, -40..125 C, spread linearly over that span.
LP2951_VREF = 1.235
LP2951_LINE_FRAC = 0.002
LP2951_VIN_MAX = 30.0
# Ripple-rejection envelope (models.lib LP2951 comment): 22 dB floor above 5 kHz.
LP2951_KHF = 10 ** (-22 / 20)
LP2951_FHF = 5e3
LP2951_KNEE = 0.02
# Comparator internal hysteresis and offset used in the (nominal) runs: SLVSE13J §5.9 typ.
TLV7032_VHYS = 0.010
TLV7032_VIO = 0.0
# The rail-failure override (Task 5 ruling C1): SLVSE13J §5.7 single-channel VHYS 7 mV typ.
TLV7041_VHYS = 0.007
TLV7041_VIO = 0.0
#: SLVSE13J Table 4-1, SOT-23 column: OUT is pin 1 (the stock symbol leaves it unnamed).
TLV7041_OUT_PIN = "1"
# ADXL354: 0 g output = V1P8ANA / 2 = 0.9 V, taken as a fraction of +3V0REF (models.lib);
# sensitivity 400 mV/g at +/-2 g (Table 1 typ).
ADXL354_K0 = 0.9 / B.V_REF3V0
ADXL354_SENS = 0.400

RAILS = ("+5V5", "+3V0REF", "AGND")
_PASSIVE_PARTS = {
    ("Device", "R"), ("Device", "C"), ("Device", "C_Polarized"), ("Device", "FerriteBead"),
    ("Device", "R_Potentiometer_Trim"), ("Jumper", "Jumper_3_Bridged12"),
    ("Diode", "1N4148"), ("Device", "D_Schottky"), ("Diode", "BAT54S"), ("Diode", "SMAJ11A"),
    ("Connector", "Conn_Coaxial"),
}


# ---------------------------------------------------------------------------------------------
# Netlist access
# ---------------------------------------------------------------------------------------------
_LIBSOURCE_RE = re.compile(r'\(libsource\s+\(lib\s+"([^"]*)"\)\s+\(part\s+"([^"]*)"\)')
_COMP_RE = re.compile(r'\(comp\s+\(ref\s+"([^"]+)"\)')
_VALUE_RE = re.compile(r"^\s*([0-9]*\.?[0-9]+)\s*([pnuµmkKMG]?)")
_MULT = {"": 1.0, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3,
         "M": 1e6, "G": 1e9}


def parse_value(text: str) -> float:
    """'3.01M' -> 3.01e6, '0.1uF' -> 1e-7, '1F' -> 1.0, '4.7' -> 4.7, '0.5ohm' -> 0.5."""
    m = _VALUE_RE.match(text)
    if not m:
        raise ValueError(f"cannot read a component value from {text!r}")
    return float(m.group(1)) * _MULT[m.group(2)]


@dataclass
class Design:
    pins: dict[str, dict[str, tuple[str, str]]]   # ref -> pin -> (function, net)
    value: dict[str, str]
    fields: dict[str, dict[str, str]]
    part: dict[str, tuple[str, str]]               # ref -> (lib, symbol)

    @classmethod
    def load(cls, path: Path = DEFAULT_NET_PATH) -> "Design":
        text = Path(path).read_text()
        body = text[text.find("(nets"):]
        nets = list(_NET_RE.finditer(body))
        assert nets, f"{path}: no nets parsed"
        pins: dict[str, dict[str, tuple[str, str]]] = {}
        for i, m in enumerate(nets):
            block = body[m.end(): nets[i + 1].start() if i + 1 < len(nets) else len(body)]
            for ref, pin, func, _ in _NODE_RE.findall(block):
                func = re.sub(rf"_{re.escape(pin)}$", "", func or "")
                pins.setdefault(ref, {})[pin] = (func, m.group(2))
        part = {}
        comps = list(_COMP_RE.finditer(text))
        for i, m in enumerate(comps):
            block = text[m.end(): comps[i + 1].start() if i + 1 < len(comps) else len(text)]
            ls = _LIBSOURCE_RE.search(block)
            part[m.group(1)] = (ls.group(1), ls.group(2)) if ls else ("", "")
        return cls(pins, parse_component_values(path), parse_component_fields(path), part)

    def nets(self, ref: str) -> list[str]:
        return [net for _, net in self.pins[ref].values()]

    def fn(self, ref: str, func: str) -> str:
        found = {net for f, net in self.pins[ref].values() if f == func}
        assert len(found) == 1, f"{ref}: pin function {func!r} -> {found}"
        return found.pop()

    def pin(self, ref: str, number: str) -> str:
        return self.pins[ref][number][1]

    def mpn(self, ref: str) -> str:
        return self.fields.get(ref, {}).get("MPN", "")

    def by_mpn(self, mpn: str) -> list[str]:
        return sorted(r for r in self.pins if self.mpn(r) == mpn)

    def one(self, mpn: str) -> str:
        refs = self.by_mpn(mpn)
        assert len(refs) == 1, f"expected exactly one {mpn}, found {refs}"
        return refs[0]

    def between(self, a: str, b: str, kind: str = "R") -> list[str]:
        sym = {"R": ("Device", "R"), "C": ("Device", "C")}[kind]
        return sorted(r for r, p in self.part.items()
                      if p == sym and r in self.pins and set(self.nets(r)) == {a, b})

    def value_between(self, a: str, b: str, kind: str = "R") -> float:
        refs = self.between(a, b, kind)
        assert len(refs) == 1, f"expected one {kind} between {a} and {b}, found {refs}"
        return parse_value(self.value[refs[0]])

    def averaging_cap(self, out: str) -> str:
        """The LTC1966 averaging capacitor C_AVE on the converter output `out`: the largest
        capacitor from `out` to AGND. Since the 2026-12-08 reroute each output also carries a
        22 nF C0G, C_AVE / 100, the high-frequency companion 1966fb asks for when C_AVE's self
        resonance is at or below 1 MHz (design-review row 28). Neither LTC1966 model here sees
        it: the behavioural one drives the RMS node from an ideal source after its square root,
        and the companion acts at the delta-sigma's MHz-range output ripple, which neither model
        produces; in the averaging time constant it is 1 % of C_AVE. So it is left out of every
        bench, on purpose (derived, not simulated). Fails unless every other capacitor there is
        under a fiftieth of C_AVE, so a second averaging capacitor would not pass unseen."""
        refs = self.between(out, "AGND", "C")
        assert refs, f"no capacitor from {out} to AGND"
        refs.sort(key=lambda r: parse_value(self.value[r]))
        c_ave = parse_value(self.value[refs[-1]])
        assert all(parse_value(self.value[r]) < c_ave / 50 for r in refs[:-1]), refs
        return refs[-1]


def safe(net: str) -> str:
    """A node name ngspice accepts: '+5V5' -> 'P5V5'; AGND is node 0."""
    if net == "AGND":
        return "0"
    return re.sub(r"[^A-Za-z0-9_]", "_", net.replace("+", "P"))


def _check_against_budget(d: Design) -> None:
    """The netlist must still carry the values npf_budget closed its budgets on."""
    checks = [
        (d.value_between("PACK_F", "PACK_SENSE"), B.PACK_SENSE_R_HI),
        (d.value_between("PACK_SENSE", "AGND"), B.PACK_SENSE_R_LO),
        (d.value_between("PACK_F", "GND_SW"), B.PACK_BLEED_R),
        (d.value_between("+3V0REF", "PACK_REF"), B.PACK_REF_R_HI),
        (d.value_between("PACK_REF", "AGND"), B.PACK_REF_R_LO),
        (d.value_between("PACK_ABSENT", "PACK_REF"), B.PACK_REF_R_FB),
        (d.value_between("PACK_ABSENT", "HOLD"), B.HOLD_R),
        (d.value_between("HOLD", "AGND", "C"), B.HOLD_C),
        (d.value_between("+5V5", "HOLD_TH"), B.HOLD_TH_R_HI),
        (d.value_between("HOLD_TH", "AGND"), B.HOLD_TH_R_LO),
        (d.value_between("+3V0REF", "MARK_V"), B.MARK_R_HI),
        (d.value_between("MARK_V", "AGND"), B.MARK_R_LO),
        (d.value_between("PACK_ID", "VHOLD"), B.INRUSH_R_OHM),
        (d.value_between("PACK_F", "AGND", "C"), B.ENTRY_C_F),
        (d.value_between("VBAT", "VBAT_SENSE"), B.VBAT_SENSE_R_HI),
        (d.value_between("VBAT_SENSE", "AGND"), B.VBAT_SENSE_R_LO),
        (d.value_between("VBAT", "VBAT_UV"), B.RAIL_FAIL_R_HI),
        (d.value_between("VBAT_UV", "AGND"), B.RAIL_FAIL_R_LO),
        (d.value_between("GND_SW", "GND_SW_RC"), B.GND_SW_SNUB_R),
        (d.value_between("GND_SW_RC", "PACK_ID", "C"), B.GND_SW_SNUB_C),
    ]
    cells = d.by_mpn(B.PARTS["bank_cell"].mpn)
    assert len(cells) == B.BANK_CELLS_IN_SERIES, cells
    checks += [(parse_value(d.value[c]), B.BANK_CELL_C_F) for c in cells]
    for got, want in checks:
        assert math.isclose(got, want, rel_tol=1e-6), (
            f"netlist value {got} != npf_budget {want}: the schematic and the budget disagree; "
            f"fix one of them before simulating")


# ---------------------------------------------------------------------------------------------
# Element emission
# ---------------------------------------------------------------------------------------------
def _closure(d: Design, seeds: set[str], stops: set[str]) -> set[str]:
    """Nets reachable from `seeds` through passive parts, not expanding through `stops`."""
    found, todo = set(seeds), list(seeds)
    while todo:
        net = todo.pop()
        if net in stops:
            continue
        for ref, p in d.part.items():
            if p not in _PASSIVE_PARTS or ref not in d.pins:
                continue
            ns = set(d.nets(ref))
            if net in ns:
                for n in ns - found:
                    found.add(n)
                    todo.append(n)
    return found


def _bank_cell(c_nom: float, esr_max: float, leak_a: float, bank: str) -> tuple[float, float, float]:
    r_leak = B.BANK_CELL_V_RATED / leak_a
    if bank == "eol":
        return c_nom * (1 - B.BANK_C_TOL) * (1 - B.BANK_AGEING), esr_max * B.BANK_CELL_ESR_EOL_FACTOR, r_leak
    if bank == "nom":
        return c_nom, esr_max, r_leak
    if bank == "inrush":
        return c_nom * 1.30, 1e-6, r_leak      # +30 % (DGH Q tolerance), ESR at its unknown floor
    raise ValueError(f"bank must be 'eol', 'nom' or 'inrush', not {bank!r}")


def _passives(d: Design, nets: set[str], allowed: set[str], sc: dict, skip: set[str]) -> list[str]:
    lines = []
    for ref in sorted(d.part, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
        p = d.part[ref]
        if p not in _PASSIVE_PARTS or ref not in d.pins or ref in skip:
            continue
        ns = set(d.nets(ref))
        if not ns <= allowed or not ns & nets:
            continue
        sym, mpn = p[1], d.mpn(ref)
        n = {f: safe(net) for f, net in d.pins[ref].values()}
        pads = [safe(d.pin(ref, k)) for k in sorted(d.pins[ref], key=int)]
        if sym == "R":
            val = parse_value(d.value[ref])
            if set(d.nets(ref)) == {"PACK_ID", "VHOLD"} and sc["corner"] == "inrush":
                val *= 1 - B.INRUSH_R_TOL
            lines.append(f"R{ref} {pads[0]} {pads[1]} {val:.6g}  ; {d.value[ref]}")
        elif sym == "C":
            val = parse_value(d.value[ref])
            lines.append(f"C{ref} {pads[0]} {pads[1]} {val:.6g}  ; {d.value[ref]}")
            if ns == {"HOLD", "AGND"}:   # film insulation resistance, in the hold budget
                lines.append(f"R{ref}_ins {pads[0]} {pads[1]} {B.HOLD_C_LEAK_OHM * 1e6:.6g}")
        elif sym == "C_Polarized" and mpn == B.PARTS["bank_cell"].mpn:
            f = d.fields[ref]
            c, esr, rl = _bank_cell(parse_value(d.value[ref]), parse_value(f["ESR_max"]),
                                    parse_value(f["I_leak_max"]), sc["bank"])
            top, bot = safe(d.pin(ref, "1")), safe(d.pin(ref, "2"))
            lines.append(f"X{ref} {top} {bot} DGH_CELL PARAMS: C={c:.6g} ESR={esr:.6g} RLEAK={rl:.6g}"
                         f"  ; {mpn} corner={sc['bank']}")
        elif sym == "FerriteBead":
            f = d.fields.get(ref, {})
            dcr = parse_value(f["DCR_max"]) if "DCR_max" in f else FERRITE_DCR_FALLBACK[mpn]
            if sc["corner"] == "inrush":
                dcr = 1e-6
            lines.append(f"R{ref} {pads[0]} {pads[1]} {max(dcr, 1e-6):.6g}  ; ferrite {mpn} DCR")
        elif sym == "R_Potentiometer_Trim":
            # wiper tied to one end: a rheostat between that net and the far end
            ends = (d.pin(ref, "1"), d.pin(ref, "3"))
            assert d.pin(ref, "2") == ends[0], f"{ref}: wiper not tied to pin 1"
            fixed = d.value_between("GTRIM_FB", ends[0])
            setting = RG_A_NOMINAL - fixed
            lines.append(f"R{ref} {safe(ends[0])} {safe(ends[1])} {setting:.6g}  ; trim at Rg_a = {RG_A_NOMINAL:g}")
        elif sym == "Jumper_3_Bridged12":
            bridge = "C" if sc.get("jp2", "default") == "default" else "B"
            lines.append(f"R{ref} {n['C']} {n['A'] if bridge == 'C' else n['B']} 1m  ; {ref} bridged {'1-2' if bridge == 'C' else '2-3'}")
        elif sym == "1N4148":
            lines.append(f"D{ref} {n['A']} {n['K']} D1N4148W")
        elif sym == "D_Schottky":
            lines.append(f"D{ref} {n['A']} {n['K']} BAT54  ; {mpn}")
        elif sym == "BAT54S":
            lines.append(f"D{ref}a {n['A']} {n['COM']} BAT54")
            lines.append(f"D{ref}b {n['COM']} {n['K']} BAT54")
        elif sym == "SMAJ11A":
            k = [net for net in ns if net != "AGND"]
            assert len(k) == 1
            lines.append(f"D{ref} 0 {safe(k[0])} SMAJ11A  ; unidirectional, cathode on the entry")
        elif sym == "Conn_Coaxial":
            lines.append(f"R{ref}_load {n['In']} {n['Ext']} {R_RECEIVER_OHM:.6g}  ; receiver (assumed)")
    return lines


_OPAMP_UNITS = (("1", "2", "3"), ("7", "6", "5"), ("8", "9", "10"), ("14", "13", "12"))  # out, -, +


def _opamp(d: Design, ref: str, unit: int, tag: str = "") -> str:
    o, m, p = (safe(d.pin(ref, k)) for k in _OPAMP_UNITS[unit])
    return (f"X{ref}{'ABCD'[unit]}{tag} {p} {m} {o} {safe(d.fn(ref, 'V+'))} {safe(d.fn(ref, 'V-'))} "
            f"MCP6004_U")


def _opamp_unit_with_input(d: Design, ref: str, net: str) -> int:
    for u, (_, _, p) in enumerate(_OPAMP_UNITS):
        if d.pin(ref, p) == net:
            return u
    raise AssertionError(f"{ref}: no unit with + input on {net}")


def _ldo_params(d: Design) -> dict:
    u = d.one("LP2951ACM/NOPB")
    out, fb = d.fn(u, "OUT"), d.fn(u, "FEEDBACK")
    r_top, r_bot = d.value_between(out, fb), d.value_between(fb, "AGND")
    vset = LP2951_VREF * (1 + r_top / r_bot)
    vdo = B.lp2951_dropout_v(B.design_load_a())
    # VSAT so that the smooth minimum is exactly 100 mV low at VIN - VOUT = VDO (dropout's
    # own definition, SNVS764R note 9): s ln(1 + exp((a - b)/s)) = 0.1 with b = VIN - VSAT.
    s = LP2951_KNEE
    gap = s * math.log(math.exp(0.1 / s) - 1)          # a - b at that point
    vsat = vdo - 0.1 + gap
    kline = LP2951_LINE_FRAC * vset / (LP2951_VIN_MAX - (vset + 1.0))
    return dict(ref=u, vin=d.fn(u, "IN"), vout=out, VSET=vset, KLINE=kline, VLREF=vset + 1.0,
                KHF=LP2951_KHF, FHF=LP2951_FHF, VSAT=vsat, IGND=B.LOAD_MA["LP2951ACM/NOPB"] * 1e-3)


def _pwl(points: list[tuple[float, float]]) -> str:
    pts, last_t = [], -1.0
    for t, v in points:
        if t <= last_t:          # wrdata repeats breakpoints; PWL times must increase
            continue
        pts.append(f"{t:.12g} {v:.9g}")
        last_t = t
    body = " ".join(pts)
    # wrap long PWLs onto continuation lines (six points per line)
    words, lines, cur = body.split(" "), [], []
    for i in range(0, len(words), 2):
        cur.append(words[i] + " " + words[i + 1])
        if len(cur) == 6:
            lines.append(" ".join(cur))
            cur = []
    if cur:
        lines.append(" ".join(cur))
    return "PWL(" + "\n+ ".join(lines) + ")"


# ---------------------------------------------------------------------------------------------
# power_path
# ---------------------------------------------------------------------------------------------
def _pack_schedule(sc: dict) -> tuple[bool, list[tuple[float, bool]]]:
    events = []
    if sc["pack_out_at_s"] is not None:
        events.append((sc["pack_out_at_s"], False))
    if sc["pack_in_at_s"] is not None:
        events.append((sc["pack_in_at_s"], True))
    events += [(float(t), bool(c)) for t, c in sc["bounce"]]
    events.sort()
    initial = True
    if sc["bank_v0"] is not None and sc["pack_out_at_s"] is None:
        initial = False
    elif events and events[0][1] and sc["pack_out_at_s"] is None:
        initial = False
    return initial, events


def _power_path(d: Design, sc: dict) -> tuple:
    _check_against_budget(d)
    tlv, sw, ldo_ref = d.one("TLV7032QDGKRQ1"), d.one("TS12A12511DCNR"), d.one("LP2951ACM/NOPB")
    ref30 = d.one("REF3030EAIDBZR")
    uv = d.one(B.PARTS["rail_fail_comparator"].mpn)
    ideal, fet, gate = d.one(B.PARTS["ideal_diode"].mpn), d.one(B.PARTS["ideal_diode_fet"].mpn), d.one(B.PARTS["power_gate"].mpn)
    sw1, pack_j = d.one(B.PARTS["sw1"].mpn), d.one(B.PARTS["pack_conn"].mpn)
    buf_u = [r for r in d.by_mpn("MCP6004-I/SL") if "BUF_IN" in d.nets(r)]
    assert len(buf_u) == 1
    buf = buf_u[0]
    com, nc, no, sw_in = (d.fn(sw, k) for k in ("COM", "NC", "NO", "IN"))
    out_filt = nc

    seeds = set()
    for r in (ideal, fet, gate, sw1, tlv, uv):
        seeds |= set(d.nets(r))
    for r in d.by_mpn(B.PARTS["bank_cell"].mpn):
        seeds |= set(d.nets(r))
    seeds |= {d.fn(ldo_ref, "IN"), d.fn(ldo_ref, "OUT"), d.fn(ldo_ref, "FEEDBACK"),
              d.fn(ref30, "IN"), d.fn(ref30, "OUT"), com, no, sw_in, d.fn(pack_j, "Pin_1")}
    bu = _opamp_unit_with_input(d, buf, com)
    seeds |= {d.pin(buf, k) for k in _OPAMP_UNITS[bu]}
    seeds = {s for s in seeds if not s.startswith("unconnected")}
    stops = set(RAILS) | {out_filt, "VBAT_SENSE"}
    nets = _closure(d, seeds - set(RAILS), stops) | set(RAILS)
    nets.discard("unconnected")
    allowed = nets | {out_filt}
    skip = set()
    if not sc["snubber"]:   # comparison run: the GND_SW snubber's capacitor left out
        skip = set(d.between("GND_SW_RC", "PACK_ID", "C"))
        assert len(skip) == 1, skip
    passives = _passives(d, nets - {"AGND"}, allowed, sc, skip=skip)

    lp = _ldo_params(d)
    ldo = (f"X{lp['ref']} {safe(lp['vin'])} {safe(lp['vout'])} LP2951 PARAMS: VSET={lp['VSET']:.6g} "
           f"KLINE={lp['KLINE']:.6g} VLREF={lp['VLREF']:.6g} KHF={lp['KHF']:.6g} FHF={lp['FHF']:.6g} "
           f"VSAT={lp['VSAT']:.6g} IGND={lp['IGND']:.6g}")
    i_sink = (B.design_load_a() - lp["IGND"] - B.LOAD_MA["REF3030EAIDBZR"] * 1e-3
              - B.LOAD_MA["LTC4412HVIS6#TRMPBF"] * 1e-3)
    p5 = safe(d.fn(ref30, "IN"))
    actives = [
        f"X{ideal} {safe(d.fn(ideal, 'VIN'))} {safe(d.fn(ideal, 'SENSE'))} {safe(d.fn(ideal, 'GATE'))} "
        f"{safe(d.fn(ideal, 'GND'))} {'LTC4412HV' if sc['gate_junction'] else 'LTC4412HV_NOJ'}",
        f"* {fet}: AO4407A, drain on the pack side, source on the bank side (body diode charges the bank)",
        f"X{fet} {safe(d.fn(fet, 'D'))} {safe(d.fn(fet, 'G'))} {safe(d.fn(fet, 'S'))} AO4407A",
        "* back-feed that can hold the pack side up once the pack leaves: LTC4412HV ILEAK (3 uA) +",
        "* AO4407A IDSS (1 uA) = npf_budget.PACK_F_BACKFEED_A, while the bank side is the higher",
        f"Bbackfeed {safe(d.fn(fet, 'S'))} {safe(d.fn(fet, 'D'))} I = {B.PACK_F_BACKFEED_A:.6g}*"
        f"min(max((V({safe(d.fn(fet, 'S'))})-V({safe(d.fn(fet, 'D'))}))/0.1,0),1)",
        f"M{gate} {safe(d.fn(gate, 'D'))} {safe(d.fn(gate, 'G'))} {safe(d.fn(gate, 'S'))} "
        f"{safe(d.fn(gate, 'S'))} BSS138_MOS W=1 L=1",
        f"S{sw1} {safe(d.fn(sw1, 'B'))} {safe(d.fn(sw1, 'A'))} sw1ctl 0 SW1MOD  ; EG1218",
        f".model SW1MOD SW (VT=0.5 VH=0.1 RON={B.SW1_CONTACT_OHM} ROFF=100Meg)  ; 50 mohm max, 100 Mohm min (P040040 notes 8, 10)",
        ldo,
        f"X{ref30} {p5} {safe(d.fn(ref30, 'OUT'))} REF3030",
        "* rest of the design load (npf_budget.design_load_a() less the modelled LP2951 ground,",
        "* REF3030 and LTC4412HV currents), constant above ~1 V and falling to zero with the rail",
        f"Bload {p5} 0 I = {i_sink:.6g}*tanh(max(V({p5}),0)/1.0)",
        f"X{tlv}A {safe(d.fn(tlv, 'INA+'))} {safe(d.fn(tlv, 'INA-'))} {safe(d.fn(tlv, 'OUTA'))} "
        f"{safe(d.fn(tlv, 'VCC'))} {safe(d.fn(tlv, 'VEE'))} TLV7032_CH PARAMS: VHYS={TLV7032_VHYS} VIO={TLV7032_VIO}",
        f"X{tlv}B {safe(d.fn(tlv, 'INB+'))} {safe(d.fn(tlv, 'INB-'))} {safe(d.fn(tlv, 'OUTB'))} "
        f"{safe(d.fn(tlv, 'VCC'))} {safe(d.fn(tlv, 'VEE'))} TLV7032_CH PARAMS: VHYS={TLV7032_VHYS} VIO={TLV7032_VIO}",
        _opamp(d, buf, bu),
    ]
    if sc["rail_fail"]:
        actives.append(
            f"X{uv} {safe(d.fn(uv, '+'))} {safe(d.fn(uv, '-'))} {safe(d.pin(uv, TLV7041_OUT_PIN))} "
            f"{safe(d.fn(uv, 'V+'))} {safe(d.fn(uv, 'V-'))} TLV7041_CH PARAMS: "
            f"VHYS={TLV7041_VHYS} VIO={TLV7041_VIO}")
    else:
        actives.append(f"* {uv} (rail-failure override) omitted: comparison run")
    if sc["override"] == "switch":
        actives.append(f"X{sw} {safe(com)} {safe(nc)} {safe(no)} {safe(sw_in)} TS12A12511")
    elif sc["override"] == "wire":
        actives.append(f"Rwire {safe(com)} {safe(nc)} 1m  ; switch replaced by a wire (comparison run)")
        actives.append(f"Rin_term {safe(sw_in)} 0 1Meg")
    else:
        raise ValueError(sc["override"])

    # OUT_FILT: the resting level is the pedestal divider's ratio of +3V0REF
    r_ped_hi, r_ped_lo = d.value_between("+3V0REF", "PEDREF"), d.value_between("PEDREF", "AGND")
    ratio = r_ped_lo / (r_ped_hi + r_ped_lo)
    p3 = safe(d.fn(ref30, "OUT"))
    if sc["out_filt_sine"]:
        a, f = sc["out_filt_sine"]
        of = f"Bof {safe(out_filt)} 0 V = {ratio:.6g}*V({p3}) + {a}*(1-cos(2*3.14159265*{f}*time))"
    else:
        of = f"Bof {safe(out_filt)} 0 V = {ratio:.6g}*V({p3})  ; resting level = pedestal ratio x +3V0REF"

    initial, events = _pack_schedule(sc)
    ctl = [(0.0, 1.0 if initial else 0.0)]
    vpk = [(0.0, sc["v_out_pack"] if initial else sc["v_in_pack"])]
    state = initial
    for t, c in events:
        if c != state:
            ctl += [(t, 1.0 if state else 0.0), (t + 1e-6, 1.0 if c else 0.0)]
            if not c and state and len(vpk) == 1 and initial:
                vpk += [(t + 1e-6, sc["v_out_pack"]), (t + 2e-6, sc["v_in_pack"])]
            state = c
    sw1c = [(0.0, 1.0)]
    if sc["sw1_off_at_s"] is not None:
        sw1c += [(sc["sw1_off_at_s"], 1.0), (sc["sw1_off_at_s"] + 1e-6, 0.0)]
    pj = safe(d.fn(pack_j, "Pin_1"))
    sources = [
        f"* pack: EMF + {R_PACK_OHM*1e3:g} mohm internal resistance (assumed low: see run.py) + presence switch",
        f"Vpack pk_e 0 {_pwl(vpk)}",
        f"Rpack pk_e pk_s {R_PACK_OHM - 1e-3:.6g}",
        f"Spack pk_s {pj} pkctl 0 PACKSW",
        ".model PACKSW SW (VT=0.5 VH=0.1 RON=1m ROFF=1G)",
        f"Vpkctl pkctl 0 {_pwl(ctl)}",
        f"Vsw1ctl sw1ctl 0 {_pwl(sw1c)}",
        of,
    ]
    uic = ""
    if sc["bank_v0"] is not None:
        cells = d.by_mpn(B.PARTS["bank_cell"].mpn)
        per = sc["bank_v0"] / len(cells)
        ics = []
        for c in cells:
            top, bot = d.pin(c, "1"), d.pin(c, "2")
            depth = _bank_depth(d, cells, bot)
            ics.append(f"V(X{c}.mid)={per * (depth + 1):.6g}")
            ics.append(f"V({safe(top)})={per * (depth + 1):.6g}")
        sources.append(".ic " + " ".join(ics))
        uic = "uic"
    elif initial and sc["_prerun"]:
        sources.append(_steady_state_ic(d, sc, lp, ideal, ldo_ref, ref30))
    elif initial:
        sources.append(_settled_ic(d, sc, nets | {out_filt}))

    save = sorted((nets | {out_filt}) - {"AGND"})
    return "\n".join(passives), actives, sources, save, uic


def _steady_state_ic(d: Design, sc: dict, lp: dict, ideal: str, ldo_ref: str, ref30: str) -> str:
    """`.ic` for a pack that has been seated for a long time: the bank and the rails at their
    steady state, so t = 0 is already settled. ngspice's plain DC operating point does not
    converge on this bench (the ideal diode's gate loop and the LDO interact); with these node
    voltages held for the operating point it does, and they are released at t = 0+. The values
    are computed from the same parts: a few-mV estimate error settles through the inrush R into
    the bank (tau ~ 1 s at end of life) and is the same before and after any event."""
    vset = lp["VSET"]
    i_out = B.design_load_a()   # the sink plus the modelled LP2951 / REF3030 currents
    p5, p3, vbat = lp["vout"], d.fn(ref30, "OUT"), lp["vin"]
    fb = d.fn(ldo_ref, "FEEDBACK")
    r_fb = d.value_between(p5, fb) + d.value_between(fb, "AGND")
    i_vbat = (i_out + vset / r_fb + vset / (B.HOLD_TH_R_HI + B.HOLD_TH_R_LO)
              + B.V_REF3V0 / (B.MARK_R_HI + B.MARK_R_LO) + B.V_REF3V0 / (B.PACK_REF_R_HI + B.PACK_REF_R_LO)
              + sc["v_out_pack"] / (B.VBAT_SENSE_R_HI + B.VBAT_SENSE_R_LO)
              + sc["v_out_pack"] / (B.RAIL_FAIL_R_HI + B.RAIL_FAIL_R_LO))
    v0 = sc["v_out_pack"]
    cells = d.by_mpn(B.PARTS["bank_cell"].mpn)
    _, _, r_leak = _bank_cell(1.0, 0.4, parse_value(d.fields[cells[0]]["I_leak_max"]), "nom")
    vf = d.fn(ideal, "VIN")
    pack_side = v0 / B.PACK_BLEED_R + v0 / (B.PACK_SENSE_R_HI + B.PACK_SENSE_R_LO) + B.LTC4412_IQ_MAX_A
    i_bank = v0 / (len(cells) * r_leak)
    i_pack = i_vbat + i_bank + pack_side
    dcr = 0.0 if sc["corner"] == "inrush" else FERRITE_DCR_FALLBACK[B.PARTS["ferrite"].mpn]
    v_raw = v0 - R_PACK_OHM * i_pack
    v_f = v_raw - dcr * i_pack
    v_id = v_f - 0.020
    v_hold = v_id - B.INRUSH_R_OHM * (i_vbat + i_bank)
    v_bat = v_hold - B.SW1_CONTACT_OHM * i_vbat
    v5 = vset - i_vbat / 10.0
    ic = {d.fn(d.one(B.PARTS["pack_conn"].mpn), "Pin_1"): v_raw, vf: v_f,
          d.fn(ideal, "SENSE"): v_id, d.fn(ideal, "GATE"): v_id - 2.33,   # AO4407A VTO + overdrive at ~10 mA, 20 mV
          vbat: v_bat, p5: v5, fb: v5 * d.value_between(fb, "AGND") / r_fb,
          p3: B.V_REF3V0, "HOLD": 0.0}
    parts = [f"V({safe(n)})={v:.7g}" for n, v in ic.items()]
    for c in cells:
        k = _bank_depth(d, cells, d.pin(c, "2")) + 1
        v = v_hold * k / len(cells)
        parts.append(f"V({safe(d.pin(c, '1'))})={v:.7g}")
        parts.append(f"V(X{c}.mid)={v:.7g}")
    return ".ic " + " ".join(parts)


def _settled_ic(d: Design, sc: dict, nets: set[str]) -> str:
    """`.ic` from the end of a 3 s pre-run with the same pack seated and nothing happening
    (itself started from _steady_state_ic). So t = 0 of the real run is settled to well under
    a microvolt on the rails, and a slow node downstream (the LTC1966's 0.8 s input recovery in
    swap_step) does not carry a start-up artifact into the 'before' half of a comparison."""
    keep = ("v_out_pack", "bank", "corner")
    pre = simulate("power_path", **{k: sc[k] for k in keep}, t_stop=3.0, _prerun=True)
    parts = []
    cells = set(d.by_mpn(B.PARTS["bank_cell"].mpn))
    for n in sorted(nets - {"AGND"}):
        if n in pre:
            parts.append(f"V({safe(n)})={pre[n][-1]:.9g}")
    for c in sorted(cells):
        parts.append(f"V(X{c}.mid)={pre[d.pin(c, '1')][-1]:.9g}")
    return ".ic " + " ".join(parts)


def _bank_depth(d: Design, cells: list[str], bot: str) -> int:
    depth = 0
    while bot != "AGND":
        below = [c for c in cells if d.pin(c, "1") == bot]
        assert len(below) == 1
        bot = d.pin(below[0], "2")
        depth += 1
    return depth


# ---------------------------------------------------------------------------------------------
# swap_step
# ---------------------------------------------------------------------------------------------
def _decimate(t: np.ndarray, v: np.ndarray, tol: float, dt_max: float) -> list[tuple[float, float]]:
    keep = [0]
    for i in range(1, len(t) - 1):
        if abs(v[i] - v[keep[-1]]) > tol or t[i] - t[keep[-1]] > dt_max:
            if i - 1 != keep[-1]:
                keep.append(i - 1)
            keep.append(i)
    keep.append(len(t) - 1)
    return [(float(t[i]), float(v[i])) for i in keep]


def _swap_step(d: Design, sc: dict) -> tuple:
    pp_sc = {k: sc[k] for k in ("pack_out_at_s", "pack_in_at_s", "v_out_pack", "v_in_pack",
                                "bounce", "sw1_off_at_s", "bank_v0", "bank", "corner", "t_stop",
                                "tmax")}
    pp = simulate("power_path", **pp_sc)

    adxl = d.one("ADXL354CEZ")
    rms = d.by_mpn("LTC1966CMS8#PBF")
    amps = d.by_mpn("MCP6004-I/SL")
    sw = d.one("TS12A12511DCNR")
    p5, p3 = "+5V5", d.fn(adxl, "VSUPPLY")
    swap_net = d.fn(sw, "IN")
    seeds = {d.fn(adxl, k) for k in ("XOUT", "YOUT", "ZOUT")}
    for r in rms + amps:
        seeds |= {n for n in d.nets(r) if n not in RAILS}
    seeds |= {d.fn(sw, k) for k in ("COM", "NC", "NO")}
    stops = set(RAILS) | {swap_net}
    nets = _closure(d, seeds, stops)
    allowed = nets | set(RAILS)
    cave_refs = set()
    for r in rms:
        out = d.fn(r, "V_{OUT}")
        cave_refs |= set(d.between(out, "AGND", "C"))
    cc_lines = []
    if sc["cc_f"] is not None:   # comparison run: the LTC1966 coupling caps at another value
        for r in rms:
            in1 = d.fn(r, "IN1")
            cc = [ref for ref in d.part if d.part[ref] == ("Device", "C") and ref in d.pins
                  and in1 in d.nets(ref)]
            assert len(cc) == 1, (r, cc)
            a_, b_ = d.nets(cc[0])
            cave_refs.add(cc[0])
            cc_lines.append(f"C{cc[0]} {safe(a_)} {safe(b_)} {sc['cc_f']:.6g}  ; {d.value[cc[0]]} "
                            f"replaced (comparison run)")
    passives = _passives(d, nets, allowed, sc, skip=cave_refs) + cc_lines
    # bypass capacitors across the replayed (ideal) rails do nothing; skip them
    passives = [p for p in passives if not (p.startswith("C") and
                set(p.split()[1:3]) <= {safe(n) for n in RAILS})]

    actives = []
    for axis in ("X", "Y", "Z"):
        actives.append(f"X{adxl}{axis} {safe(p3)} accel_{axis} {safe(d.fn(adxl, axis + 'OUT'))} "
                       f"ADXL354_AXIS PARAMS: K0={ADXL354_K0:.6g} SENS={ADXL354_SENS}")
    for r in rms:
        out = d.fn(r, "V_{OUT}")
        cave = parse_value(d.value[d.averaging_cap(out)])
        actives.append(f"X{r} {safe(d.fn(r, 'IN1'))} {safe(d.fn(r, 'IN2'))} {safe(out)} LTC1966 "
                       f"PARAMS: CAVE={cave:.6g}")
    for r in amps:
        for u in range(4):
            if d.pin(r, _OPAMP_UNITS[u][0]).startswith("unconnected"):
                continue
            actives.append(_opamp(d, r, u))
    actives.append(f"X{sw} {safe(d.fn(sw, 'COM'))} {safe(d.fn(sw, 'NC'))} {safe(d.fn(sw, 'NO'))} "
                   f"{safe(swap_net)} TS12A12511")

    t = pp["time"]
    sources = [
        "* +5V5, +3V0REF and SWAP: power_path's own simulated waveforms for this scenario",
        f"V5 {safe(p5)} 0 {_pwl(_decimate(t, pp['+5V5'], 2e-6, 0.02))}",
        f"V3 {safe(p3)} 0 {_pwl(_decimate(t, pp['+3V0REF'], 0.2e-6, 0.02))}",
        f"Vswap {safe(swap_net)} 0 {_pwl(_decimate(t, pp['SWAP'], 0.05, 0.05))}",
    ]
    for axis in ("X", "Y", "Z"):
        if sc["motion_g"]:
            a, f = sc["motion_g"]
            sources.append(f"Vacc_{axis} accel_{axis} 0 SIN(0 {a} {f})")
        else:
            sources.append(f"Vacc_{axis} accel_{axis} 0 0  ; no motion")
    save = sorted((nets | {"+5V5", "+3V0REF", swap_net}) - {"AGND"})
    return "\n".join(passives), actives, sources, save, ""


# ---------------------------------------------------------------------------------------------
# Running
# ---------------------------------------------------------------------------------------------
_DEFAULTS = dict(pack_out_at_s=None, pack_in_at_s=None, v_out_pack=B.V_PACK_MAX,
                 v_in_pack=B.V_PACK_MAX, bounce=(), sw1_off_at_s=None, bank_v0=None, bank=None,
                 corner="nom", out_filt_sine=None, override="switch", motion_g=None, jp2="default",
                 t_stop=None, tmax=1e-3, _prerun=False, rail_fail=True, snubber=True,
                 gate_junction=True, cc_f=None)
_MEMO: dict[str, dict[str, np.ndarray]] = {}


def _scenario(scenario: dict) -> dict:
    unknown = set(scenario) - set(_DEFAULTS)
    if unknown:
        raise TypeError(f"unknown scenario keyword(s): {sorted(unknown)}")
    sc = {**_DEFAULTS, **scenario}
    sc["bounce"] = tuple(tuple(e) for e in sc["bounce"])
    if sc["bank"] is None:
        sc["bank"] = "inrush" if sc["corner"] == "inrush" else "eol"
    if sc["t_stop"] is None:
        times = [t for t in (sc["pack_out_at_s"], sc["pack_in_at_s"], sc["sw1_off_at_s"]) if t is not None]
        times += [t for t, _ in sc["bounce"]]
        sc["t_stop"] = (max(times) if times else 0.0) + 4.0
    return sc


def generate(bench: str, design: Design | None = None, **scenario) -> tuple[str, list[str]]:
    """Return (bench text, [saved net names]) for `bench` under `scenario`."""
    sc = _scenario(scenario)
    d = design or Design.load()
    if bench == "power_path":
        passives, actives, sources, save, uic = _power_path(d, sc)
        template = SPICE_DIR / "power_path.cir"
    elif bench == "swap_step":
        passives, actives, sources, save, uic = _swap_step(d, sc)
        template = SPICE_DIR / "swap_step.cir"
    else:
        raise ValueError(f"unknown bench {bench!r}")
    vectors = [f"v({safe(n)})" for n in save]
    if bench == "power_path":
        vectors.append("i(vpack)")
    text = template.read_text().format(
        scenario=json.dumps({k: v for k, v in sc.items()}, default=str),
        models=MODELS.name, passives=passives, actives="\n".join(actives),
        sources="\n".join(sources), tstep=f"{min(sc['tmax'], 1e-3):.3g}",
        tstop=f"{sc['t_stop']:.6g}", tmax=f"{sc['tmax']:.3g}", uic=uic,
        outfile="{outfile}", vectors=" ".join(vectors))
    return text, save


def simulate(bench: str, **scenario) -> dict[str, np.ndarray]:
    """Generate `bench` for `scenario`, run `ngspice -b`, return {net: array, 'time': array}.
    power_path also returns 'I(pack)', the current the pack delivers (A)."""
    if NGSPICE is None:
        raise RuntimeError("ngspice not found on PATH")
    text, save = generate(bench, **scenario)
    key = hashlib.sha256((text + MODELS.read_text()).encode()).hexdigest()[:16]
    if key in _MEMO:
        return _MEMO[key]
    OUT_DIR.mkdir(exist_ok=True)
    cir, dat = OUT_DIR / f"{bench}-{key}.cir", OUT_DIR / f"{bench}-{key}.dat"
    if not dat.exists():
        shutil.copyfile(MODELS, OUT_DIR / MODELS.name)
        tmp = dat.with_suffix(".part")
        cir.write_text(text.replace("{outfile}", tmp.name))
        proc = subprocess.run([NGSPICE, "-b", cir.name], cwd=OUT_DIR, capture_output=True, text=True)
        if proc.returncode != 0 or not tmp.exists():
            raise RuntimeError(f"ngspice failed on {cir}:\n{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}")
        tmp.rename(dat)
        cir.write_text(text.replace("{outfile}", dat.name))
    raw = np.loadtxt(dat, skiprows=1)
    names = ["time"] + list(save) + (["I(pack)"] if bench == "power_path" else [])
    assert raw.shape[1] == len(names), (raw.shape, len(names))
    out = {n: raw[:, i] for i, n in enumerate(names)}
    if "I(pack)" in out:
        out["I(pack)"] = -out["I(pack)"]
    _MEMO[key] = out
    return out


def window(r: dict[str, np.ndarray], t0: float, t1: float) -> dict[str, np.ndarray]:
    """`r` sliced to t0 <= time <= t1."""
    m = (r["time"] >= t0) & (r["time"] <= t1)
    return {k: v[m] for k, v in r.items()}


def first_crossing(t: np.ndarray, cond: np.ndarray, after: float) -> float | None:
    """First time >= `after` at which `cond` is true, or None."""
    idx = np.nonzero((t >= after) & cond)[0]
    return float(t[idx[0]]) if idx.size else None


def results() -> dict[str, float]:
    """Every number results.md quotes, recomputed from the benches (python3 run.py --results)."""
    out: dict[str, float] = {}
    rm, ab, vin = 1.0, 15.0, 8.4
    vout = B.v_start()
    r = simulate("power_path", pack_out_at_s=rm, pack_in_at_s=rm + ab, v_out_pack=vout, v_in_pack=vin)
    w = window(r, rm, rm + ab)
    mark = np.abs(r["SHOOK_OUT"] - 0.125) <= 0.025
    t_abs = first_crossing(r["time"], r["PACK_ABSENT"] > 2.5, rm)
    t_mark = first_crossing(r["time"], mark, rm)
    t_rel = first_crossing(r["time"], ~mark, rm + ab)
    wm = window(r, rm + 0.1, rm + ab)
    out.update({
        "swap.vbat_at_removal": float(np.interp(rm, r["time"], r["VBAT"])),
        "swap.vbat_min": float(w["VBAT"].min()),
        "swap.p5v5_min": float(w["+5V5"].min()), "swap.p5v5_max": float(w["+5V5"].max()),
        "swap.p5v5_ptp_mV": float(np.ptp(w["+5V5"]) * 1e3),
        "swap.p3v0_ptp_uV": float(np.ptp(w["+3V0REF"]) * 1e6),
        "swap.pack_absent_after_ms": (t_abs - rm) * 1e3,
        "swap.marker_after_ms": (t_mark - rm) * 1e3,
        "swap.marker_mean_mV": float(np.mean(wm["SHOOK_OUT"]) * 1e3),
        "swap.marker_min_mV": float(wm["SHOOK_OUT"].min() * 1e3),
        "swap.marker_max_mV": float(wm["SHOOK_OUT"].max() * 1e3),
        "swap.release_after_s": t_rel - (rm + ab),
        "swap.swap_rising_edges": float(np.count_nonzero(np.diff((r["SWAP"] > 2.5).astype(int)) == 1)),
        "swap.reseat_peak_A": float(window(r, rm + ab + 10e-6, rm + ab + 1)["I(pack)"].max()),
        "swap.pack_raw_at_1s_V": float(np.interp(rm + 1.0, r["time"], r["PACK_RAW"])),
        "swap.pack_raw_max_after_1s_V": float(window(r, rm + 1.0, rm + ab)["PACK_RAW"].max()),
        "swap.pack_raw_lt_0V5_after_ms": (first_crossing(r["time"], r["PACK_RAW"] < 0.5, rm) - rm) * 1e3,
    })
    for jp in ("default", "alt"):
        s_ = simulate("swap_step", pack_out_at_s=rm, pack_in_at_s=rm + ab, v_out_pack=vout,
                      v_in_pack=vin, jp2=jp)
        rest = float(np.mean(window(s_, 0.5, rm)["SHOOK_OUT"]))
        tr = first_crossing(s_["time"], s_["SWAP"] < 2.5, rm + ab)
        a = window(s_, tr + 0.010, s_["time"][-1])
        dev = a["SHOOK_OUT"] - rest
        out[f"step.{jp}.rest_mV"] = rest * 1e3
        out[f"step.{jp}.max_dev_after_release_mV"] = float(np.max(np.abs(dev)) * 1e3)
        out[f"step.{jp}.dev_at_end_mV"] = float(dev[-1] * 1e3)
    kw = dict(out_filt_sine=(2.375, 2.0), t_stop=1.0)
    sw, wire = simulate("power_path", override="switch", **kw), simulate("power_path", override="wire", **kw)
    t = np.linspace(0.05, 1.0, 4000)
    out["override.max_diff_uV"] = float(np.max(np.abs(np.interp(t, sw["time"], sw["SHOOK_OUT"])
                                                     - np.interp(t, wire["time"], wire["SHOOK_OUT"]))) * 1e6)
    edges = [(6.0 + 0.005 * k, k % 2 == 0) for k in range(5)]
    b = simulate("power_path", pack_out_at_s=rm, v_out_pack=vout, v_in_pack=vin, bounce=edges, t_stop=10.0)
    bm = np.abs(b["SHOOK_OUT"] - 0.125) <= 0.025
    out["bounce.swap_rising_edges"] = float(np.count_nonzero(np.diff((b["SWAP"] > 2.5).astype(int)) == 1))
    out["bounce.release_after_last_edge_s"] = first_crossing(b["time"], ~bm, edges[-1][0]) - edges[-1][0]
    t_in = 0.010
    i = simulate("power_path", pack_in_at_s=t_in, v_in_pack=vin, bank_v0=0.0, corner="inrush", t_stop=3.0)
    over = i["time"][(i["time"] >= t_in) & (i["I(pack)"] > B.inrush_peak_a())]
    out.update({
        "inrush.peak_after_2us_A": float(window(i, t_in + 2e-6, 3.0)["I(pack)"].max()),
        "inrush.entry_c_spike_peak_A": float(i["I(pack)"].max()),
        "inrush.over_bound_for_us": float((over.max() - t_in) * 1e6) if over.size else 0.0,
        "inrush.gate_minus_gndsw_min_V": float(np.min(i["ID_GATE"] - i["GND_SW"])),
        "inrush.p5v5_in_regulation_after_s": first_crossing(i["time"], i["+5V5"] >= B.V5V5_MIN, t_in) - t_in,
        "inrush.swap_max_V": float(i["SWAP"].max()),
    })
    # C3: in-band gain with the 0.1 uF coupling caps against 1 uF (0.25 g sine on all axes)
    ts = 12.0
    rest = float(np.mean(window(simulate("swap_step", t_stop=ts), ts - 2, ts)["SHOOK_OUT"]))
    for fz in (2.0, 10.0):
        above = {}
        for cc in (None, 1e-6):
            s_ = simulate("swap_step", motion_g=(0.25, fz), t_stop=ts, cc_f=cc)
            above[cc] = float(np.mean(window(s_, ts - 2, ts)["SHOOK_OUT"])) - rest
        out[f"cc.{fz:g}Hz.above_rest_0u1_mV"] = above[None] * 1e3
        out[f"cc.{fz:g}Hz.above_rest_1u_mV"] = above[1e-6] * 1e3
        out[f"cc.{fz:g}Hz.change_pct"] = (above[None] / above[1e-6] - 1) * 100
    for bank in ("eol", "nom"):
        o = simulate("power_path", pack_out_at_s=rm, v_out_pack=vout, bank=bank, t_stop=301.0, tmax=10e-3)
        out[f"overlong.{bank}.trip_after_s"] = first_crossing(
            o["time"], o["MARK_V"] < 0.05, rm) - rm   # the override sinks the marker level
        t_lv = first_crossing(o["time"], o["+5V5"] < B.V5V5_MIN, rm)
        lo = window(o, t_lv + 2.0, rm + 60.0)["SHOOK_OUT"]
        out[f"overlong.{bank}.out_max_leave_plus_2s_to_60s_mV"] = float(lo.max() * 1e3)
        tail = window(o, t_lv + 2.0, o["time"][-1])
        hi = tail["time"][tail["SHOOK_OUT"] >= 0.05]
        out[f"overlong.{bank}.tail_out_max_mV"] = float(tail["SHOOK_OUT"].max() * 1e3)
        out[f"overlong.{bank}.tail_ge_50mV_from_s"] = float(hi[0] - rm) if hi.size else float("nan")
        out[f"overlong.{bank}.tail_ge_50mV_to_s"] = float(hi[-1] - rm) if hi.size else float("nan")
        out[f"overlong.{bank}.out_at_60s_mV"] = float(np.interp(rm + 60, o["time"], o["SHOOK_OUT"]) * 1e3)
        out[f"overlong.{bank}.vbat_at_60s"] = float(np.interp(rm + 60, o["time"], o["VBAT"]))
        out[f"overlong.{bank}.p5v5_below_min_after_s"] = first_crossing(o["time"], o["+5V5"] < B.V5V5_MIN, rm) - rm
        out[f"overlong.{bank}.p3v0_below_2V994_after_s"] = first_crossing(o["time"], o["+3V0REF"] < 2.994, rm) - rm
        out[f"overlong.{bank}.out_below_50mV_after_s"] = first_crossing(o["time"], o["SHOOK_OUT"] < 0.05, rm) - rm
    t_off = 1.0
    f = simulate("power_path", sw1_off_at_s=t_off, t_stop=t_off + 1.5)
    out["off.out_below_50mV_after_ms"] = (first_crossing(f["time"], f["SHOOK_OUT"] < 0.05, t_off) - t_off) * 1e3
    out["off.out_max_after_1s_mV"] = float(window(f, t_off + 1.0, t_off + 1.5)["SHOOK_OUT"].max() * 1e3)
    out["off.gate_minus_gndsw_min_V"] = float(np.min(f["ID_GATE"] - f["GND_SW"]))
    out["off.swap_max_V"] = float(f["SWAP"].max())
    for tag, kw_ in (("nojunction", dict(gate_junction=False)), ("nosnubber", dict(snubber=False)),
                     ("nosnubber_nojunction", dict(snubber=False, gate_junction=False))):
        g = simulate("power_path", sw1_off_at_s=t_off, t_stop=t_off + 1.5, **kw_)
        dg = g["ID_GATE"] - g["GND_SW"]
        below = g["time"][dg < B.LTC4412_GATE_MIN_V]
        out[f"off.{tag}.gate_minus_gndsw_min_V"] = float(dg.min())
        out[f"off.{tag}.below_abs_max_for_ms"] = float((below.max() - below.min()) * 1e3) if below.size else 0.0
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("bench", nargs="?", default="power_path", choices=("power_path", "swap_step"))
    ap.add_argument("--print", action="store_true", help="print the generated bench and exit")
    ap.add_argument("--results", action="store_true", help="every number results.md quotes")
    args = ap.parse_args()
    if args.results:
        for k, v in results().items():
            print(f"{k:48s} {v:.6g}")
    elif args.print:
        print(generate(args.bench)[0])
    else:
        r = simulate(args.bench)
        print({k: (float(v.min()), float(v.max())) for k, v in r.items()})
