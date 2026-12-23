"""Generator for hardware/lib/wl-xshook.kicad_sym -- the custom symbols this design needs
that aren't in any KiCad stock library. Task 3 (docs/superpowers/plans/
2026-08-13-wl-shook.md) confirmed by grepping every .kicad_sym under the KiCad 10.0.5
install for "ADXL35" (zero matches) that the ADXL354 has no stock symbol, unlike the BNC
(Connector_Coaxial), USB-C receptacle (Connector), JST-PH cell connector, switches, LEDs
and every passive this design also uses -- so this file drew exactly one symbol at Task 3.

Task 4 (power sheet) added LM2660 (the doubler) the same way; it was REMOVED on 2026-12-06
when the NP-F power design took the doubler out (spec 2026-12-06 §4.1). The same date added
ALD810025, the holdover bank's SAB balancing array, which has no stock symbol either (see
its own block below). It reuses the stock SOIC-16 footprint. The swap marker (plan Task 4,
same date) added TLV7032 and TS12A12511, its comparator and switch, for the same reason.

Task 4 fix round 1 (2026-08-14) REMOVED the custom DIO5508 symbol this file previously
defined here: the charger IC changed to BQ21040DBV (TI), which -- unlike DIO5508 -- has a
real stock KiCad symbol (`Battery_Management:BQ21040DBV`, confirmed pin-for-pin against the
real datasheet: TS/OUT/CHRGb/ISET/GND/VIN on pins 1-6 exactly), so no custom symbol is
needed for it at all. The interlock's new P-FET (AO3401A) is likewise stock
(`Transistor_FET:AO3401A`, an `(extends "TP0610T")` symbol -- G/S/D on pins 1/2/3). See
gen_shook_power.py's own module docstring and task-4-report.md's Fix round 1 section for
the full reasoning (a BOM/reproducibility ruling, not a defect in DIO5508's own data).

Hand-designed from scratch (no stock symbol to extract from), following the same low-level
format hardware/gen/kicad_sch.py's extract_symbol()/unit_pins() expect to read back (see
hardware/README.md's gotchas 1-2): the symbol is written BARE (`(symbol "ADXL354" ...)`, no
library prefix -- extract_symbol() adds "wl-xshook:" at read time), with child unit
sub-symbols named "ADXL354_0_1" (graphics) and "ADXL354_1_1" (pins), also bare. Modelled
directly on ../wl-sync/hardware/gen/gen_wl_sync_lib.py's build_ic_symbol() (its TPS7A4901/
TPS7A3001 entries are the closest precedent: a real IC with a real per-pin electrical type,
not a generic connector) -- same PITCH/PAD/PIN_LEN constants, same two-column box layout,
same self_check() round-trip discipline before writing to disk.

PIN TABLE: taken verbatim from hardware/part-selection.md Sec.2.6 (itself transcribed from
the datasheet's own Table 8 / Figure 6, independently re-verified by a reviewer). Every pin
name below must match part-selection.md character for character -- Task 8's netlist
assertions read pin functions by name, and part-selection.md exists specifically because an
earlier plan draft got several of these names wrong (notably "STANDBY" for the real `STBY`).
Do not hand-edit a pin name here without re-checking it against part-selection.md first.

PIN ELECTRICAL TYPES (etype): not given verbatim by any source, so chosen here with
reasoning recorded once, per pin group, rather than asserted silently:
  - RANGE, ST1, ST2, STBY: digital level-select/strobe inputs to the part (tie to ground or
    VDDIO) -> "input".
  - TEMP, XOUT, YOUT, ZOUT: analog outputs the part drives -> "output".
  - VDDIO, VSS, VSUPPLY: per part-selection.md Sec.2.8, VSUPPLY is the real board supply
    (2.25-3.6V, enables the internal LDOs) and VDDIO/VSS are its digital-supply/ground
    counterparts -> "power_in" (something else on the sheet must drive them).
  - V1P8DIG, V1P8ANA: per part-selection.md Sec.2.6, "internally regulated from VSUPPLY, OR
    externally supplied if VSUPPLY is tied to VSS" -- genuinely bidirectional by board
    configuration. This design's own architecture (spec, wl-xshook design doc) uses VSUPPLY
    as the real input with the internal LDOs active (the simpler, default application), so
    these two act as regulated OUTPUTS in that mode -> "power_out". Task 5 (frontend sheet,
    which actually wires this part) should revisit this pairing if it ends up tying VSUPPLY
    to VSS instead (external-1.8V-supply mode), since that would make both "power_in".
  - VSSIO: digital ground counterpart to VDDIO -> "power_in", same reasoning as VDDIO/VSS.
None of this affects Task 3's own ERC pass/fail: the root sheet this task generates places
zero components (gen_shook.py's sheet symbols reference child sheets that don't exist yet),
so this symbol is defined but not yet instantiated in any real circuit. Recorded here so
Task 5 inherits reasoned choices instead of an unexplained etype table.

Symbol layout groups pins by function for schematic readability (left column: supplies/
grounds; right column: control inputs + analog outputs), NOT by physical package side --
schematic pin placement is a free readability choice; the physical package side each pin
sits on is fixed instead in hardware/gen/gen_wl_xshook_footprints.py's PIN_POSITIONS table
(the only place physical position matters).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_sch import unit_pins  # noqa: E402  -- self-check reuses this

OUT = Path(__file__).resolve().parent.parent / "lib" / "wl-xshook.kicad_sym"

PITCH = 2.54    # vertical pin spacing on the SCHEMATIC symbol -- unrelated to the
# FOOTPRINT's own 1.27mm land-pattern pitch (gen_wl_xshook_footprints.py); matches every
# stock connector/IC symbol inspected in wl-sync's own gen_wl_sync_lib.py.
PAD = 1.27      # margin from outermost pin to the body edge, ditto
PIN_LEN = 3.81  # pin stub length, ditto


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _prop(name: str, value: str, x: float, y: float, hide: bool = True) -> str:
    hide_txt = "\n\t\t\t(hide yes)" if hide else ""
    return (
        f'\t\t(property "{name}" "{_esc(value)}"\n'
        f"\t\t\t(at {x} {y} 0)\n"
        f"\t\t\t(show_name no)\n"
        f"\t\t\t(do_not_autoplace no){hide_txt}\n"
        f"\t\t\t(effects\n"
        f"\t\t\t\t(font\n"
        f"\t\t\t\t\t(size 1.27 1.27)\n"
        f"\t\t\t\t)\n"
        f"\t\t\t)\n"
        f"\t\t)"
    )


def _pin_typed(etype: str, number: str, name: str, x: float, y: float, rot: int) -> str:
    """A pin with a real electrical type (see module docstring) -- so ERC's rules (power
    pin driven, input pin driven, etc.) mean something once a later task wires this part
    into a real circuit, matching hardware/gen/kicad_sch.py's own extract_symbol() etypes
    for stock parts (e.g. Regulator_Linear:LD1117S33TR_SOT223's GND=power_in, VO=power_out)."""
    return (
        f"\t\t\t(pin {etype} line\n"
        f"\t\t\t\t(at {x} {y} {rot})\n"
        f"\t\t\t\t(length {PIN_LEN})\n"
        f'\t\t\t\t(name "{_esc(name)}"\n'
        f"\t\t\t\t\t(effects (font (size 1.27 1.27)))\n"
        f"\t\t\t\t)\n"
        f'\t\t\t\t(number "{_esc(number)}"\n'
        f"\t\t\t\t\t(effects (font (size 1.27 1.27)))\n"
        f"\t\t\t\t)\n"
        f"\t\t\t)"
    )


def _rows_y(n: int) -> list[float]:
    """Y (symbol-local, up-positive) for each of `n` pin rows, top row first, centred on
    Y=0 -- always a multiple of 1.27mm since PITCH=2.54=2x1.27."""
    top = (n - 1) * PITCH / 2
    return [top - i * PITCH for i in range(n)]


def build_ic_symbol(
    symname: str,
    ref_prefix: str,
    value: str,
    description: str,
    keywords: str,
    datasheet: str,
    footprint: str,
    left: list[tuple[str, str, str]],
    right: list[tuple[str, str, str]],
) -> str:
    """One IC symbol: `left`/`right` are [(number, name, etype), ...] top-to-bottom, drawn
    as a two-column box (matches ../wl-sync/hardware/gen/gen_wl_sync_lib.py's
    build_ic_symbol(), which this is a same-repo-local copy of rather than a cross-repo
    import -- see hardware/README.md's vendoring note for kicad_sch.py/kicad_pcb.py, same
    reasoning applies to hand-written generator code that isn't in either vendored file)."""
    n_rows = max(len(left), len(right))
    ys = _rows_y(n_rows)
    half_w = 10 * PITCH  # matches wl-sync's own proven-safe width for visible multi-
    # character pin names (this part's longest, "V1P8DIG"/"V1P8ANA"/"VSUPPLY", is 7 chars,
    # comfortably under the "GPIO14"/"NR/SS" names that width was validated against there).
    body_top = ys[0] + PAD
    body_bot = ys[n_rows - 1] - PAD

    pins_txt = [
        _pin_typed(etype, num, name, -(half_w + PIN_LEN), ys[i], 0)
        for i, (num, name, etype) in enumerate(left)
    ] + [
        _pin_typed(etype, num, name, half_w + PIN_LEN, ys[i], 180)
        for i, (num, name, etype) in enumerate(right)
    ]

    header = (
        f'(symbol "{symname}"\n'
        f"\t\t(pin_names\n"
        f"\t\t\t(offset 1.016)\n"
        f"\t\t)\n"
        f"\t\t(exclude_from_sim no)\n"
        f"\t\t(in_bom yes)\n"
        f"\t\t(on_board yes)\n"
        f"\t\t(in_pos_files yes)\n"
        f"\t\t(duplicate_pin_numbers_are_jumpers no)\n"
        f'{_prop("Reference", ref_prefix, -half_w, body_top + 2.54, hide=False)}\n'
        f'{_prop("Value", value, -half_w, body_bot - 2.54, hide=False)}\n'
        f'{_prop("Footprint", footprint, 0, 0)}\n'
        f'{_prop("Datasheet", datasheet, 0, 0)}\n'
        f'{_prop("Description", description, 0, 0)}\n'
        f'{_prop("ki_keywords", keywords, 0, 0)}'
    )
    body_rect = (
        f'\t\t(symbol "{symname}_0_1"\n'
        f"\t\t\t(rectangle\n"
        f"\t\t\t\t(start {-half_w} {body_top})\n"
        f"\t\t\t\t(end {half_w} {body_bot})\n"
        f"\t\t\t\t(stroke\n"
        f"\t\t\t\t\t(width 0.254)\n"
        f"\t\t\t\t\t(type default)\n"
        f"\t\t\t\t)\n"
        f"\t\t\t\t(fill\n"
        f"\t\t\t\t\t(type background)\n"
        f"\t\t\t\t)\n"
        f"\t\t\t)\n"
        f"\t\t)"
    )
    pins_block = f'\t\t(symbol "{symname}_1_1"\n' + "\n".join(pins_txt) + "\n\t\t)"
    return f"\t{header}\n{body_rect}\n{pins_block}\n\t\t(embedded_fonts no)\n\t)"


# ---------------------------------------------------------------------------
# ADXL354 -- 14-pin analog-output 3-axis MEMS accelerometer, E-14-1 (14-terminal ceramic
# LCC) package. Pin table verbatim from hardware/part-selection.md Sec.2.6 (datasheet
# Table 8 / Figure 6). Grouped left (supplies/grounds) / right (control inputs + analog
# outputs) for schematic readability -- see module docstring for why this differs from the
# footprint's physical pin-per-side layout, and for each etype's reasoning.
# ---------------------------------------------------------------------------
ADXL354_LEFT = [
    ("11", "VSUPPLY", "power_in"),
    ("5", "VDDIO", "power_in"),
    ("10", "V1P8ANA", "power_out"),
    ("8", "V1P8DIG", "power_out"),
    ("9", "VSS", "power_in"),
    ("6", "VSSIO", "power_in"),
]
ADXL354_RIGHT = [
    ("1", "RANGE", "input"),
    ("7", "STBY", "input"),
    ("2", "ST1", "input"),
    ("3", "ST2", "input"),
    ("4", "TEMP", "output"),
    ("12", "XOUT", "output"),
    ("13", "YOUT", "output"),
    ("14", "ZOUT", "output"),
]
_ALL_ADXL354_PINS = ADXL354_LEFT + ADXL354_RIGHT
assert len(_ALL_ADXL354_PINS) == 14
assert sorted((int(n) for n, _, _ in _ALL_ADXL354_PINS)) == list(range(1, 15)), (
    "ADXL354 pin table must cover pin numbers 1..14 exactly once each"
)
# Names must match hardware/part-selection.md Sec.2.6 character for character.
_EXPECTED_NAMES = {
    "1": "RANGE", "2": "ST1", "3": "ST2", "4": "TEMP", "5": "VDDIO", "6": "VSSIO",
    "7": "STBY", "8": "V1P8DIG", "9": "VSS", "10": "V1P8ANA", "11": "VSUPPLY",
    "12": "XOUT", "13": "YOUT", "14": "ZOUT",
}
for _num, _name, _etype in _ALL_ADXL354_PINS:
    assert _name == _EXPECTED_NAMES[_num], (
        f"pin {_num}: got {_name!r}, part-selection.md Sec.2.6 says {_EXPECTED_NAMES[_num]!r}"
    )

SYM_ADXL354 = build_ic_symbol(
    "ADXL354",
    "U",
    "ADXL354",
    "3-axis MEMS accelerometer, analog output, E-14-1 (14-terminal ceramic LCC, "
    "castellated). ADXL354B: +-2g/+-4g; ADXL354C: +-2g/+-8g, range selected by the RANGE "
    "pin (ground=lower range, VDDIO=upper range). Sensitivity 400mV/g typ at +-2g (Table "
    "1). VSUPPLY 2.25-3.6V enables internal LDOs generating V1P8DIG/V1P8ANA; tie VSUPPLY "
    "to VSS instead to supply 1.8V externally (part-selection.md Sec.2.6/2.8).",
    "accelerometer MEMS analog ADXL354 3-axis LCC castellated",
    "https://www.analog.com/media/en/technical-documentation/data-sheets/adxl354_adxl355.pdf",
    "wl-xshook:ADXL354_LCC14",
    ADXL354_LEFT, ADXL354_RIGHT,
)


# ---------------------------------------------------------------------------
# ALD810025 -- quad Supercapacitor Auto Balancing (SAB) MOSFET array, SOIC-16 (ALD810025SCLI),
# the holdover bank's balancer (NP-F power, 2026-12-06; npf_budget.PARTS["bank_balance"]).
# No stock KiCad symbol (`grep -l ALD8100 *.kicad_sym` over the KiCad 10.0.5 install: none).
# Pin table transcribed from the ALD810025/ALD910025 datasheet, Vers. 2.0 (c) 2014, page 1
# "PIN CONFIGURATIONS", SCL package:
#     1 IC*  2 DN1  3 GN1  4 SN1  5 V-  6 DN4  7 GN4  8 SN4
#     9 SN3 10 GN3 11 DN3 12 V+  13 SN2 14 GN2 15 DN2 16 IC*
#     "*IC pins are internally connected, connect to V-"
# and wired per that datasheet's page-2 "SCHEMATIC DIAGRAM OF A TYPICAL CONNECTION FOR A
# FOUR-SUPERCAP STACK" (each MOSFET drain+gate on its cell's top, source on its bottom; V+ on
# the stack top, V- and both IC pins on the stack bottom) -- see gen_shook_power.py.
# Etypes: the twelve D/G/S terminals are discrete MOSFET terminals -> "passive"; V+ and V-
# are the array's substrate/well bias connections -> "power_in"; IC -> "passive".
#
# LM2660 (the doubler's symbol, Task 4 of the 2026-08-13 plan) was REMOVED here on the same
# date: the doubler left the design (spec 2026-12-06 §4.1), and nothing places it any more.
# ---------------------------------------------------------------------------
ALD810025_LEFT = [
    ("12", "V+", "power_in"),
    ("2", "DN1", "passive"),
    ("3", "GN1", "passive"),
    ("4", "SN1", "passive"),
    ("15", "DN2", "passive"),
    ("14", "GN2", "passive"),
    ("13", "SN2", "passive"),
    ("1", "IC", "passive"),
]
ALD810025_RIGHT = [
    ("11", "DN3", "passive"),
    ("10", "GN3", "passive"),
    ("9", "SN3", "passive"),
    ("6", "DN4", "passive"),
    ("7", "GN4", "passive"),
    ("8", "SN4", "passive"),
    ("5", "V-", "power_in"),
    ("16", "IC", "passive"),
]
_ALL_ALD810025_PINS = ALD810025_LEFT + ALD810025_RIGHT
assert sorted((int(n) for n, _, _ in _ALL_ALD810025_PINS)) == list(range(1, 17)), (
    "ALD810025 pin table must cover pin numbers 1..16 exactly once each"
)
_EXPECTED_ALD810025_NAMES = {
    "1": "IC", "2": "DN1", "3": "GN1", "4": "SN1", "5": "V-", "6": "DN4", "7": "GN4",
    "8": "SN4", "9": "SN3", "10": "GN3", "11": "DN3", "12": "V+", "13": "SN2", "14": "GN2",
    "15": "DN2", "16": "IC",
}
for _num, _name, _etype in _ALL_ALD810025_PINS:
    assert _name == _EXPECTED_ALD810025_NAMES[_num], (
        f"ALD810025 pin {_num}: got {_name!r}, datasheet says {_EXPECTED_ALD810025_NAMES[_num]!r}"
    )

SYM_ALD810025 = build_ic_symbol(
    "ALD810025",
    "U",
    "ALD810025",
    "Quad supercapacitor auto balancing (SAB) MOSFET array, Vt 2.50V @ 1uA, SOIC-16 "
    "(ALD810025SCL/SCLI). Each MOSFET connected drain+gate to its cell's top, source to its "
    "bottom; V+ to the stack top, V- and IC to the stack bottom (ALD Vers. 2.0, 2014).",
    "supercapacitor balancing SAB MOSFET array ALD810025",
    "https://www.aldinc.com/pdf/ALD810025.pdf",
    "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
    ALD810025_LEFT, ALD810025_RIGHT,
)


# ---------------------------------------------------------------------------
# TLV7032 and TS12A12511 -- the swap marker's comparator and switch (NP-F power, 2026-12-06,
# plan Task 4; npf_budget.PARTS["marker_comparator"] / ["marker_switch"]). Neither has a stock
# symbol (`grep -l 'symbol "TLV7032\|symbol "TS12A12511' *.kicad_sym` over the KiCad 10.0.5
# install: none; Comparator has only the single TLV7031/TLV7041, Analog_Switch only TS5A*).
# Each is drawn as ONE unit holding every pin, so the netlist names each pad by the
# datasheet's own pin name and tests/test_netlist.py can find a pad by what it IS.
#
# TLV7032 (DGK, 8-pin VSSOP) -- TI SLVSE13J, §4.2 "Pin Functions: TLV7032/42 Dual", Table 4-2:
#     1 OUTA  2 INA-  3 INA+  4 VEE  5 INB+  6 INB-  7 OUTB  8 VCC
# (the datasheet's en-dash in "INA-" is written as an ASCII hyphen here). Push-pull outputs
# (§6.1 / §6.4: "TLV703x (push-pull)") -> "output"; inputs -> "input"; VCC and VEE -> "power_in".
# ---------------------------------------------------------------------------
TLV7032_LEFT = [
    ("8", "VCC", "power_in"),
    ("3", "INA+", "input"),
    ("2", "INA-", "input"),
    ("5", "INB+", "input"),
    ("6", "INB-", "input"),
    ("4", "VEE", "power_in"),
]
TLV7032_RIGHT = [
    ("1", "OUTA", "output"),
    ("7", "OUTB", "output"),
]
_EXPECTED_TLV7032_NAMES = {
    "1": "OUTA", "2": "INA-", "3": "INA+", "4": "VEE", "5": "INB+", "6": "INB-", "7": "OUTB",
    "8": "VCC",
}
for _num, _name, _etype in TLV7032_LEFT + TLV7032_RIGHT:
    assert _name == _EXPECTED_TLV7032_NAMES[_num], (
        f"TLV7032 pin {_num}: got {_name!r}, SLVSE13J Table 4-2 says {_EXPECTED_TLV7032_NAMES[_num]!r}"
    )
assert sorted(int(n) for n, _, _ in TLV7032_LEFT + TLV7032_RIGHT) == list(range(1, 9))

SYM_TLV7032 = build_ic_symbol(
    "TLV7032",
    "U",
    "TLV7032",
    "Dual nanopower comparator, push-pull outputs, rail-to-rail inputs to VCC+0.1V, internal "
    "hysteresis, 1.6-6.5V, 8-pin VSSOP (DGK). Inputs stay high-impedance to 7V with VCC = 0V "
    "(TI SLVSE13J §6.4.1).",
    "comparator dual nanopower push-pull TLV7032",
    "https://www.ti.com/lit/ds/symlink/tlv7032.pdf",
    "Package_SO:VSSOP-8_3x3mm_P0.65mm",
    TLV7032_LEFT, TLV7032_RIGHT,
)

# TS12A12511 (DCN, 8-pin SOT-23) -- TI SCDS248E, §5 Figure 5-2 and Table 5-1 "Pin Functions":
#     1 COM  2 NC  3 GND  4 VCC  5 N.C.  6 IN  7 V-  8 NO
# Table 5-1 names pin 7 "-VCC" and Figure 5-2 "V-"; the figure's name is used. Pin 5 "N.C." is
# "Not internally connected" -> "no_connect". COM/NC/NO are bidirectional analog I/O ("Can be
# an input or output") -> "passive"; IN is the logic control input -> "input"; VCC, GND and
# V- -> "power_in". Truth table (Table 8-1): IN low = NC to COM, IN high = NO to COM.
# ---------------------------------------------------------------------------
TS12A12511_LEFT = [
    ("4", "VCC", "power_in"),
    ("6", "IN", "input"),
    ("3", "GND", "power_in"),
    ("7", "V-", "power_in"),
]
TS12A12511_RIGHT = [
    ("2", "NC", "passive"),
    ("8", "NO", "passive"),
    ("1", "COM", "passive"),
    ("5", "N.C.", "no_connect"),
]
_EXPECTED_TS12A12511_NAMES = {
    "1": "COM", "2": "NC", "3": "GND", "4": "VCC", "5": "N.C.", "6": "IN", "7": "V-", "8": "NO",
}
for _num, _name, _etype in TS12A12511_LEFT + TS12A12511_RIGHT:
    assert _name == _EXPECTED_TS12A12511_NAMES[_num], (
        f"TS12A12511 pin {_num}: got {_name!r}, SCDS248E Table 5-1 says "
        f"{_EXPECTED_TS12A12511_NAMES[_num]!r}"
    )
assert sorted(int(n) for n, _, _ in TS12A12511_LEFT + TS12A12511_RIGHT) == list(range(1, 9))

SYM_TS12A12511 = build_ic_symbol(
    "TS12A12511",
    "U",
    "TS12A12511",
    "SPDT analog switch, single or dual supply, Ron 12.5 ohm max and OFF/ON leakage 50 nA max "
    "at VCC 5V (-40..85 C), ICC 1 uA max, break-before-make, 8-pin SOT-23 (DCN). IN low: "
    "NC-COM; IN high: NO-COM (TI SCDS248E Table 8-1).",
    "analog switch SPDT TS12A12511",
    "https://www.ti.com/lit/ds/symlink/ts12a12511.pdf",
    "Package_TO_SOT_SMD:SOT-23-8",
    TS12A12511_LEFT, TS12A12511_RIGHT,
)


def self_check() -> None:
    """Round-trip the symbol through kicad_sch.py's OWN parser (the same one sch.place()
    uses) before writing anything to disk -- same discipline as
    ../wl-sync/hardware/gen/gen_wl_sync_lib.py's self_check()."""
    assert SYM_ADXL354.startswith('\t(symbol "ADXL354"'), "ADXL354: malformed header"
    pins = unit_pins(SYM_ADXL354, "ADXL354", 1)
    assert len(pins) == 14, f"ADXL354: unit_pins() found {len(pins)} pins, expected 14"
    numbers = sorted(pins, key=int)
    assert numbers == [str(i) for i in range(1, 15)], (
        f"ADXL354: pin numbers {numbers} are not a contiguous 1..14 run"
    )
    for num, expected_name in _EXPECTED_NAMES.items():
        assert pins[num].name == expected_name, (
            f"ADXL354 pin {num}: round-tripped name {pins[num].name!r} != "
            f"{expected_name!r}"
        )

    assert SYM_ALD810025.startswith('\t(symbol "ALD810025"'), "ALD810025: malformed header"
    ald_pins = unit_pins(SYM_ALD810025, "ALD810025", 1)
    assert sorted(ald_pins, key=int) == [str(i) for i in range(1, 17)], (
        f"ALD810025: pin numbers {sorted(ald_pins, key=int)} are not a contiguous 1..16 run"
    )
    for num, expected_name in _EXPECTED_ALD810025_NAMES.items():
        assert ald_pins[num].name == expected_name, (
            f"ALD810025 pin {num}: round-tripped name {ald_pins[num].name!r} != "
            f"{expected_name!r}"
        )

    for sym, name, expected in ((SYM_TLV7032, "TLV7032", _EXPECTED_TLV7032_NAMES),
                                (SYM_TS12A12511, "TS12A12511", _EXPECTED_TS12A12511_NAMES)):
        assert sym.startswith(f'\t(symbol "{name}"'), f"{name}: malformed header"
        got = unit_pins(sym, name, 1)
        assert sorted(got, key=int) == [str(i) for i in range(1, 9)], (
            f"{name}: pin numbers {sorted(got, key=int)} are not a contiguous 1..8 run"
        )
        for num, expected_name in expected.items():
            assert got[num].name == expected_name, (
                f"{name} pin {num}: round-tripped name {got[num].name!r} != {expected_name!r}"
            )


def main() -> None:
    self_check()
    header = (
        "(kicad_symbol_lib\n"
        "\t(version 20251024)\n"
        '\t(generator "kicad_symbol_editor")\n'
        '\t(generator_version "10.0")\n'
    )
    text = f"{header}{SYM_ADXL354}\n{SYM_ALD810025}\n{SYM_TLV7032}\n{SYM_TS12A12511}\n)\n"
    OUT.write_text(text)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes), 4 symbols")
    print("  - ADXL354: 14 pins")
    print("  - ALD810025: 16 pins (holdover-bank SAB balancer, NP-F power 2026-12-06)")
    print("  - TLV7032: 8 pins (swap-marker comparator, plan Task 4)")
    print("  - TS12A12511: 8 pins (swap-marker SPDT, plan Task 4)")


if __name__ == "__main__":
    main()
