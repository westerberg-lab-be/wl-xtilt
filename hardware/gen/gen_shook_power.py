"""Generator for hardware/shook/sheets/power.kicad_sch -- the wl-xshook power sheet.

NP-F POWER (spec docs/superpowers/specs/2026-12-06-wl-shook-npf-power-design.md, plan Task 2,
2026-12-06). A Sony NP-F 2S Li-ion pack, charged off-board, replaces the single Li-ion cell,
its USB-C charger and the LM2660 doubler. Every value below that is a design number comes
from hardware/gen/npf_budget.py (Task 1), which derives it from a cited datasheet figure;
nothing on this sheet is measured. The previous design's history -- the BQ21040 charger and
its P-FET interlock, the doubler and its LC, the USB CM choke -- lives in git and in the
2026-08-13 plan's task reports, not here.

The chain, net by net (every net local to this sheet except VBAT, AGND and PACK_SENSE):

  PACK_RAW  J1 pin 1 (pack +; pack - is AGND -- the ground floats, as before). SMAJ11A TVS to
            AGND, the first thing the pack sees.
  PACK_F    behind the BLM18KG221SN1D ferrite. 1 uF entry capacitor; the 3.01M/1.00M pack-
            sense divider (PACK_SENSE, unswitched -- Task 4's swap marker reads it); a 100k
            bleed into GND_SW so PACK_F falls promptly once the pack leaves.
  PACK_ID   the ideal diode's output: AO4407A P-FET, drain on PACK_F and source here, so its
            body diode points pack -> bank; LTC4412HV VIN on PACK_F, SENSE here, GATE on
            ID_GATE; 1.50M gate-source resistor holds the FET off whenever the controller is
            unpowered.
  GND_SW    the LTC4412HV's GND and CTL, and the PACK_F bleed, return to AGND only through a
            BSS138 whose gate is VBAT -- i.e. only while SW1 is ON. While OFF the controller
            draws nothing (BSS138 IDSS bounds it) and the P-FET's body diode still charges the
            bank from a seated pack: expected, and budgeted (npf_budget.PARTS["ideal_diode"]).
            A BAT54T1G (anode GND_SW, cathode PACK_ID) holds GND_SW within one Schottky drop
            of PACK_ID while OFF, so the controller's GATE never sits more than 0.3 V below
            its own GND (4412hvfs Absolute Maximum Ratings; npf_budget.PARTS["gnd_clamp"]).
            A 100 ohm + 1 uF snubber (GND_SW -> GND_SW_RC -> PACK_ID, Task 5 ruling C4) slows
            GND_SW's rise when SW1 opens, so GATE does not drop past that -0.3 V while the
            FET's gate catches up (simulated: -0.40 V without it; npf_budget GND_SW_SNUB_R/C).
  VHOLD     behind the 4.7 ohm PNP300 inrush resistor: the holdover bank, four DGH105Q2R7
            1 F cells in series (BANK_3/BANK_2/BANK_1 the taps), balanced by an ALD810025
            SAB array. Upstream of SW1, so OFF disconnects the load and a pack swap with SW1
            ON is carried by the bank.
  VBAT      behind SW1 (EG1218 SPDT; pin 2 common on VHOLD, pin 1 VBAT, pin 3 open). The
            LP2951 runs straight from VBAT -- no doubler. The detector sheet's rail-failure
            override (TLV7041, Task 5 ruling C1) also reads VBAT, through its own divider.

Contract nets (CONTRACT_NETS): VBAT, +5V5, +3V0REF, AGND, PACK_SENSE.

Everything downstream of VBAT -- the LP2951 +5V5 regulator and the REF3030 +3V0REF
reference -- is unchanged except that the LDO's IN moved from the doubler's filtered output
to VBAT and gained a 1 uF input capacitor (see _place_ldo()).

Run directly: `python3 hardware/gen/gen_shook_power.py` (writes
hardware/shook/sheets/power.kicad_sch). Requires hardware/shook/shook.kicad_sch to already
exist -- build() reads it to compute this sheet's real root+sheet-symbol ancestor path.
"""
from pathlib import Path

from kicad_sch import Sch, find_root_uuid, find_sheet_instance_path, pin_pos, write_project_stub

import npf_budget as B

OUT = Path(__file__).resolve().parent.parent / "shook" / "sheets"
SHOOK_ROOT_SCH = OUT.parent / "shook.kicad_sch"
POWER_SHEETFILE = "sheets/power.kicad_sch"  # exactly as shook.kicad_sch's own (sheet ...)
# block spells its Sheetfile property (gen_shook.py's SHEET_NAMES / f"sheets/{name}.kicad_sch")
# -- find_sheet_instance_path() matches on this literal string.

# ---------------------------------------------------------------------------
# Contract nets. Other sheets consume these by re-emitting the same global-label text.
# NP-F power (2026-12-06) removed VBUS, SW_CHG_INH, CHG_STAT and VBUS_DET with the USB
# charger and added PACK_SENSE, which Task 4's swap marker consumes.
# ---------------------------------------------------------------------------
CONTRACT_NETS = ["VBAT", "+5V5", "+3V0REF", "AGND", "PACK_SENSE"]
assert len(CONTRACT_NETS) == 5

# ---------------------------------------------------------------------------
# Footprints. The NP-F parts take theirs from npf_budget.PARTS, the one place each was
# chosen and cited, except the inrush resistor (see FOOTPRINT_INRUSH).
# ---------------------------------------------------------------------------
FOOTPRINT_R = "Resistor_SMD:R_0603_1608Metric"
FOOTPRINT_C_SMALL = "Capacitor_SMD:C_0603_1608Metric"      # <=100nF class
FOOTPRINT_C_BULK = "Capacitor_SMD:C_1206_3216Metric"        # 10uF class (the LDO output cap)
FOOTPRINT_SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"    # LP2951ACM/NOPB
FOOTPRINT_SOT23_3 = "Package_TO_SOT_SMD:SOT-23"             # REF3030
#: The PNP300's body is up to L 12.5 x phiD 5.1 mm (YAGEO PNP spec V.4: 11.5+/-1.0, 4.6+/-0.5);
#: the stock DIN0414 footprint npf_budget.PARTS["inrush"] names has the right pads but a
#: 5.00 mm courtyard, so gen_wl_xshook_footprints.py draws one whose courtyard covers the
#: worst-case body, keeping the stock pads.
FOOTPRINT_INRUSH = "wl-xshook:R_Axial_PNP300_L12.5mm_D5.1mm_P15.24mm_Horizontal"

# ---------------------------------------------------------------------------
# Layout grid -- every coordinate an exact multiple of 1.27mm (KiCad's connection grid).
# ---------------------------------------------------------------------------
G = 1.27


def GRID(v: float) -> float:
    return round(round(v / G) * G, 2)


SAT_DX = GRID(38.1)   # satellite horizontal offset from its own stage anchor
SAT_DY = GRID(20.32)  # satellite vertical offset (row spacing for stacked satellites)

# Pack entry, row 1 (left to right in the order the pack current flows).
Y_ENTRY = GRID(20)
X_J1 = GRID(20)
X_TVS = GRID(60)
X_FB = GRID(100)
X_ENTRY_C = GRID(140)
X_SENSE = GRID(180)          # pack-sense divider, stacked
X_BLEED = GRID(220)          # PACK_F bleed into GND_SW
X_QGATE, Y_QGATE = GRID(220), GRID(60)   # BSS138 returning GND_SW to AGND
X_CLAMP = GRID(270)          # BAT54T1G holding GND_SW within a Schottky drop of PACK_ID
Y_SNUB = GRID(85)            # GND_SW snubber (100 ohm + 1 uF to PACK_ID), between rows 1 and 2
X_SNUB_R, X_SNUB_C = GRID(245), GRID(295)
# Ideal diode and inrush, row 2.
Y_ID = GRID(110)
X_U_ID = GRID(40)            # LTC4412HV
X_Q_ID = GRID(100)           # AO4407A
X_R_GS = GRID(140)           # gate-source resistor
X_INRUSH = GRID(180)
X_SW1 = GRID(260)
# Holdover bank, row 3.
Y_BANK = GRID(170)
X_BANK0 = GRID(40)           # first cell; the rest step SAT_DX right
X_U_BAL = GRID(220)          # ALD810025

X_U_LDO, Y_U_LDO = GRID(360), GRID(20)     # LP2951ACM/NOPB
X_U_REF, Y_U_REF = GRID(440), GRID(20)     # REF3030

# Text notes -- Sch.text() is centred, so X_NOTE is a centre point; the block sits right of
# the bank row and below the LDO/reference satellites.
X_NOTE, Y_NOTE0 = GRID(420), GRID(110)
NOTE_DY = GRID(3.81)

X_PWRFLAG0, Y_PWRFLAG = GRID(20), GRID(220)
PWRFLAG_DX = GRID(25.4)


def two_pin(sch, libname, symname, ref_prefix, value, x, y, net1, net2, footprint="", extra_props=None):
    """Place a 2-pin part between two labeled nets. Every Device:R gets a structured
    "Tolerance" of "1%" by default (the project-wide E96 discipline), which a caller's
    `extra_props["Tolerance"]` overrides -- the inrush resistor does, at 5 %. Capacitors get
    no default Tolerance; where one matters it is passed explicitly."""
    if libname == "Device" and symname == "R":
        extra_props = {"Tolerance": "1%", **(extra_props or {})}
    ref = sch.next_ref(ref_prefix)
    pins = sch.place(libname, symname, ref, value, x, y, footprint=footprint, extra_props=extra_props)
    x1, y1 = pin_pos(x, y, pins["1"])
    sch.label(net1, x1, y1)
    x2, y2 = pin_pos(x, y, pins["2"])
    sch.label(net2, x2, y2)
    return ref


def _part_props(role: str, **extra) -> dict:
    p = B.PARTS[role]
    return {"MPN": p.mpn, "Manufacturer": p.manufacturer, **extra}


def _label_pins(sch, x, y, pins, net_by_pin):
    for num, net in net_by_pin.items():
        px, py = pin_pos(x, y, pins[num])
        if net is None:
            sch.no_connect(px, py)
        else:
            sch.label(net, px, py)


def _ohms(r: float) -> str:
    """KiCad value text for an E96 resistor, three significant figures as the rest of the
    project writes them ("3.01M", "1.00M", "100k")."""
    for scale, suffix in ((1e6, "M"), (1e3, "k")):
        if r >= scale:
            v = r / scale
            return (f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 100 else f"{v:.0f}") + suffix
    return f"{r:g}"


def _place_pack_entry(sch, refs):
    """The pack entry, the ideal diode, the holdover bank and the power switch -- in that
    order along the current path (module docstring, "The chain"). Every value from
    npf_budget.py; every part from npf_budget.PARTS.

    Pin facts this relies on, each checked against the part's own document:
      - J1 pin 1 = pack + (JST PH, same housing as the old cell connector).
      - SMAJ11A (Diode:SMAJ11A, unidirectional): pin 1 = pad 1 of D_SMA = the cathode band,
        so pin 1 goes on PACK_RAW and pin 2 on AGND.
      - LTC4412HV (Power_Management:LTC4412xS6): 1 VIN, 2 GND, 3 CTL, 4 STAT, 5 GATE,
        6 SENSE (4412hvfs Pin Functions). CTL low = normal operation; an internal pull-down
        holds it low if open, and here it is tied to GND_SW, i.e. to the controller's own
        ground. STAT is an open-drain status output nothing reads: left open.
      - AO4407A (drawn with Transistor_FET:IRF7404, the stock SO-8 P-FET with the same
        pinout -- S 1-3, G 4, D 5-8, AOS AO4407A Rev.11.1 package outline): drain on PACK_F,
        source on PACK_ID, so the body diode conducts pack -> bank and blocks bank -> pack.
      - BSS138 (Transistor_FET:Q_NMOS_GSD: 1 G, 2 S, 3 D; onsemi BSS138/D SOT-23 pinout
        G-S-D): drain GND_SW, source AGND, gate VBAT. The stock BSS138 symbol is not used:
        it overrides ki_fp_filters in an `extends` chain kicad_sch.py cannot flatten.
      - EG1218 (Switch:SW_SPDT: 1 A, 2 B common, 3 C): E-Switch drawing P040040 Rev C,
        CIRCUIT -- terminal 2 common, 1 and 3 the throws.
      - ALD810025 (wl-xshook:ALD810025): wired per its datasheet's four-supercap stack
        diagram -- each MOSFET drain and gate on its cell's top, source on its bottom; V+ on
        the stack top, V- and both IC pins on the stack bottom.
    """
    # --- J1: the pack connector -----------------------------------------------------------
    j1 = sch.next_ref("J")
    pins = sch.place("Connector_Generic", "Conn_01x02", j1, "NP-F pack (JST-PH)", X_J1, Y_ENTRY,
                     footprint=B.PARTS["pack_conn"].footprint, extra_props=_part_props("pack_conn"))
    _label_pins(sch, X_J1, Y_ENTRY, pins, {"1": "PACK_RAW", "2": "AGND"})
    refs["pack_conn"] = [j1]

    # --- TVS ------------------------------------------------------------------------------
    refs["tvs"] = two_pin(
        sch, "Diode", "SMAJ11A", "D", "SMAJ11A", X_TVS, Y_ENTRY, "PACK_RAW", "AGND",
        footprint=B.PARTS["tvs"].footprint,
        # Hidden BOM parameters: the TVS is chosen on standoff (above 8.4 V) and clamp (under
        # the LP2951's 30 V absolute maximum), not on its part number alone.
        extra_props=_part_props("tvs", V_standoff=f"{B.TVS_V_STANDOFF_V:g}V",
                                V_clamp_max=f"{B.TVS_V_CLAMP_MAX_V:g}V"),
    )

    # --- ferrite --------------------------------------------------------------------------
    refs["ferrite"] = two_pin(
        sch, "Device", "FerriteBead", "FB", "220R@100MHz", X_FB, Y_ENTRY, "PACK_RAW", "PACK_F",
        footprint=B.PARTS["ferrite"].footprint,
        # Chosen on its impedance FLOOR (220 ohm -25 % = 165 ohm, over the 100 ohm the
        # spec asks for) and it carries the whole inrush peak, so both limits go on the BOM.
        extra_props=_part_props("ferrite", Z_min=f"{B.FERRITE_Z_MIN_OHM:g}ohm@100MHz",
                                I_rated_min=f"{B.inrush_peak_a():.2f}A"),
    )

    # --- entry capacitor ------------------------------------------------------------------
    refs["entry_c"] = two_pin(
        sch, "Device", "C", "C", "1uF", X_ENTRY_C, Y_ENTRY, "PACK_F", "AGND",
        footprint=B.PARTS["entry_c"].footprint,
        extra_props=_part_props("entry_c", Voltage="50V", Dielectric="X7R", Tolerance="10%"),
    )

    # --- pack-sense divider and bleed -----------------------------------------------------
    r_hi = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_SENSE_R_HI), X_SENSE, Y_ENTRY,
                   "PACK_F", "PACK_SENSE", footprint=FOOTPRINT_R)
    r_lo = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_SENSE_R_LO), X_SENSE, Y_ENTRY + SAT_DY,
                   "PACK_SENSE", "AGND", footprint=FOOTPRINT_R)
    r_bleed = two_pin(sch, "Device", "R", "R", _ohms(B.PACK_BLEED_R), X_BLEED, Y_ENTRY,
                      "PACK_F", "GND_SW", footprint=FOOTPRINT_R)
    refs["pack_sense_r"] = [r_hi, r_lo, r_bleed]

    # --- ideal diode: controller, pass FET, gate-source resistor, switched return -------------
    u_id = sch.next_ref("U")
    pins = sch.place("Power_Management", "LTC4412xS6", u_id, "LTC4412HV", X_U_ID, Y_ID,
                     footprint=B.PARTS["ideal_diode"].footprint,
                     extra_props=_part_props("ideal_diode"))
    _label_pins(sch, X_U_ID, Y_ID, pins, {
        "1": "PACK_F", "2": "GND_SW", "3": "GND_SW", "4": None, "5": "ID_GATE", "6": "PACK_ID",
    })

    q_id = sch.next_ref("Q")
    pins = sch.place("Transistor_FET", "IRF7404", q_id, "AO4407A", X_Q_ID, Y_ID,
                     footprint=B.PARTS["ideal_diode_fet"].footprint,
                     extra_props=_part_props("ideal_diode_fet"))
    _label_pins(sch, X_Q_ID, Y_ID, pins, {
        "1": "PACK_ID", "2": "PACK_ID", "3": "PACK_ID", "4": "ID_GATE",
        "5": "PACK_F", "6": "PACK_F", "7": "PACK_F", "8": "PACK_F",
    })

    # >= 1.5 Mohm: holds VGS ~ 0 (FET off) while the controller is unpowered, and costs the
    # gate driver at most 7.7 V (VG(ON) max) / 1.50 M = 5.1 uA -- a fifth of the 25 uA
    # IG(SNK) minimum the LTC4412HV pulls the gate down with (4412hvfs).
    r_gs = two_pin(sch, "Device", "R", "R", "1.50M", X_R_GS, Y_ID, "ID_GATE", "PACK_ID",
                   footprint=FOOTPRINT_R)

    q_gate = sch.next_ref("Q")
    pins = sch.place("Transistor_FET", "Q_NMOS_GSD", q_gate, "BSS138", X_QGATE, Y_QGATE,
                     footprint=B.PARTS["power_gate"].footprint,
                     extra_props=_part_props("power_gate"))
    _label_pins(sch, X_QGATE, Y_QGATE, pins, {"1": "VBAT", "2": "AGND", "3": "GND_SW"})
    refs["ideal_diode"] = [u_id, q_id, r_gs, q_gate]

    # GND_SW clamp: anode GND_SW, cathode PACK_ID (Device:D_Schottky 1 K, 2 A; D_SOD-123 pad 1
    # is the cathode band). With SW1 OFF the bleed lifts GND_SW toward PACK_F while GATE sits
    # at PACK_ID, a body-diode drop below it -- past the LTC4412HV's GATE -0.3 V absolute
    # maximum (4412hvfs, referenced to GND). The clamp bounds GATE - GND to -VF, VF <=
    # npf_budget.gnd_clamp_vf_max_v() (0.245 V at the 116 uA worst case). npf_budget.PARTS
    # ["gnd_clamp"] has the derivation.
    refs["gnd_clamp"] = [two_pin(
        sch, "Device", "D_Schottky", "D", "BAT54T1G", X_CLAMP, Y_QGATE, "PACK_ID", "GND_SW",
        footprint=B.PARTS["gnd_clamp"].footprint, extra_props=_part_props("gnd_clamp"),
    )]

    # --- inrush ---------------------------------------------------------------------------
    refs["inrush"] = [two_pin(
        sch, "Device", "R", "R", f"{B.INRUSH_R_OHM:g}", X_INRUSH, Y_ID, "PACK_ID", "VHOLD",
        footprint=FOOTPRINT_INRUSH,
        extra_props=_part_props("inrush", Tolerance=f"{B.INRUSH_R_TOL * 100:g}%"),
    )]

    # --- holdover bank: four cells in series, top to bottom ----------------------------------
    nodes = ["VHOLD", "BANK_3", "BANK_2", "BANK_1", "AGND"]
    refs["bank_c"] = []
    for i in range(B.BANK_CELLS_IN_SERIES):
        refs["bank_c"].append(two_pin(
            sch, "Device", "C_Polarized", "C", f"{B.BANK_CELL_C_F:g}F",
            X_BANK0 + i * SAT_DX, Y_BANK, nodes[i], nodes[i + 1],
            footprint=B.PARTS["bank_cell"].footprint,
            # Hidden BOM parameters (spec §5.3): rating, DC ESR and leakage are what the
            # hold time, the series-voltage margin and the OFF drain were derived from. The
            # rating goes in Voltage, the column every other capacitor's rating is in, not in
            # a second column of its own.
            extra_props=_part_props(
                "bank_cell", Voltage=f"{B.BANK_CELL_V_RATED:g}V",
                ESR_max=f"{B.BANK_CELL_ESR_OHM:g}ohm", I_leak_max=f"{B.BANK_CELL_LEAKAGE_UA:g}uA",
                Tolerance="-10/+30%"),
        ))

    u_bal = sch.next_ref("U")
    pins = sch.place("wl-xshook", "ALD810025", u_bal, "ALD810025", X_U_BAL, Y_BANK,
                     footprint=B.PARTS["bank_balance"].footprint,
                     extra_props=_part_props("bank_balance"))
    _label_pins(sch, X_U_BAL, Y_BANK, pins, {
        "12": "VHOLD", "2": "VHOLD", "3": "VHOLD",        # V+, M1 drain + gate: top of cell 1
        "4": "BANK_3", "15": "BANK_3", "14": "BANK_3",    # M1 source; M2 drain + gate
        "13": "BANK_2", "11": "BANK_2", "10": "BANK_2",   # M2 source; M3 drain + gate
        "9": "BANK_1", "6": "BANK_1", "7": "BANK_1",      # M3 source; M4 drain + gate
        "8": "AGND", "5": "AGND", "1": "AGND", "16": "AGND",  # M4 source; V-; both IC pins
    })
    refs["bank_bal"] = [u_bal]

    # --- SW1 ------------------------------------------------------------------------------
    sw1 = sch.next_ref("SW")
    pins = sch.place("Switch", "SW_SPDT", sw1, "Power (SPDT)", X_SW1, Y_ID,
                     footprint=B.PARTS["sw1"].footprint, extra_props=_part_props("sw1"))
    _label_pins(sch, X_SW1, Y_ID, pins, {"2": "VHOLD", "1": "VBAT", "3": None})
    refs["switch"] = [sw1]


def _place_ldo(sch, refs):
    """LP2951ACM/NOPB, adjustable, +5V5 -- IN straight from VBAT (NP-F power, 2026-12-06).

    INPUT SIDE, re-derived for design-review row 12 (not measured). The LDO's source is now
    the holdover bank through SW1: four DGH105Q2R7 cells at 0.400 ohm DC ESR each (CDE DGH
    catalog), 1.6 ohm new and up to 6.4 ohm at end of life (ESR < 400 % of initial), plus
    SW1's 50 mohm. LP2951 SLVS582L §7.1.2: "Use an input capacitor if the source impedance is
    more than 0.5 ohm" (and §7.2.1.1.2, new chip: "500nF or higher" between IN and GND), so
    the LDO gets a 1 uF X7R input capacitor at its own pin -- the same 50 V part as the pack
    entry capacitor, one BOM line. The doubler's 10 uF LC shunt used to do this job.

    OUTPUT SIDE unchanged: 10 uF behind a 1.0 ohm series resistor. Loop ESR = 1.0 ohm plus
    the ceramic's own few mohm, inside the legacy die's 30 mohm-5 ohm window and the new
    die's 0-2 ohm window (SLVS582L §5.3 COUT ESR rows) -- both dice, because the ordering code
    does not say which ships.
    """
    ldo_ref = sch.next_ref("U")
    ldo_pins = sch.place(
        # Stock symbol is named "LP2951-5.0_SOIC" (extends "LP2951-3.0_SOIC", auto-flattened
        # by kicad_sch.py's own extract_symbol() -- the same mechanism already proven for
        # AO3401A's (extends "TP0610T") chain, no special handling needed). The "-5.0" in the
        # stock symbol's own name is cosmetic: SENSE/VTAP (the internal fixed-output divider)
        # are left OPEN below, per the datasheet's own Fig.40 "Adjustable Regulator" circuit,
        # so no factory-trimmed fixed voltage is ever in the loop regardless of which -XX
        # symbol stands in for it. Value is overridden to the real ordered MPN, the same
        # convention wl-sync's own README documents for an extends-chain symbol standing in
        # for a specific ordered part ("Tasks 2 and 3 sidestepped this by naming the
        # extends-free root symbol instead and overriding its Value property").
        "Regulator_Linear", "LP2951-5.0_SOIC", ldo_ref, "LP2951ACM/NOPB",
        X_U_LDO, Y_U_LDO, footprint=FOOTPRINT_SOIC8,
        extra_props={"MPN": "LP2951ACM/NOPB", "Manufacturer": "Texas Instruments"},
    )
    ldo_map = {
        "8": "VBAT",      # IN -- straight from VBAT (NP-F power, 2026-12-06: no doubler,
        # no LC; npf_budget.v_min_ldo() puts nothing but SW1's contact between bank and IN)
        "1": "+5V5",      # OUT
        "7": "LDO_FB",    # FEEDBACK
        "4": "AGND",      # GROUND
        "3": "AGND",      # SHUTDOWN -- tied low = "regulator ON" always. Datasheet Fig.40's
        # own footnote: "*Drive with TTL-high to shut down. Ground or leave open if shutdown
        # feature is not to be used." Tied definitively to AGND rather than left floating,
        # same discipline as every other unused active pin on this sheet.
    }
    for num, net in ldo_map.items():
        x, y = pin_pos(X_U_LDO, Y_U_LDO, ldo_pins[num])
        sch.label(net, x, y)
    # SENSE(2) and VTAP(6): "Note: Pins 2 and 6 are left open" -- Fig.40's own instruction for
    # adjustable-mode operation; both belong only to the internal fixed-output divider, which
    # this circuit does not use. ERROR(5): open-drain status output, no contract net consumes
    # it and the datasheet itself says "The resistor is not required if this output is
    # unused" -- left genuinely unused.
    for num in ("2", "5", "6"):
        x, y = pin_pos(X_U_LDO, Y_U_LDO, ldo_pins[num])
        sch.no_connect(x, y)
    refs["u_ldo"] = ldo_ref

    # KNOWN COSMETIC DEFECT, NOT FIXED: The LDO's own body renders with its pin-name text
    # (SENSE/SHUTDOWN/FEEDBACK/VTAP -- considerably longer than AP1117-ADJ's own VI/VO/ADJ,
    # crowded against this generator's own global labels and the
    # symbol's Reference/Value text, to the point of real overlap, not just proximity --
    # confirmed by rendering this sheet to SVG and inspecting it. Root cause, worked out
    # rather than assumed: the stock symbol's own pin stubs are a fixed 2.54mm (checked
    # directly in Regulator_Linear.kicad_sym), kicad_sch.py's label() always left-justifies
    # text starting exactly at the pin's own tip regardless of which side of the body that
    # pin is on (correct for a right-side pin, where the text then runs away from the body;
    # backwards for a left-side one, where it runs back toward the body instead), and
    # place()'s own Reference/Value offset is a fixed (+2.032, +0/+2.54) from the placement
    # anchor -- landing inside this specific body regardless of where the whole symbol is
    # placed on the page. None of those three are within this round's reach: the first two
    # live in hardware/gen/kicad_sch.py, vendored and required to stay byte-identical to
    # wl-sync's this round; the third would mean hand-patching a stock library symbol, which
    # this project's own "extend, don't rewrite" library discipline reserves for genuinely
    # custom parts, not stock ones. Wiring correctness does not depend on this rendering --
    # confirmed independently via the exported netlist (task-4-report.md) -- so this is
    # named as a real, present, and understood limitation rather than fixed by a workaround
    # or hidden by not looking closely enough to find it. Same class of issue, more severe
    # instance, as fix round 0's own accepted AP1117-ADJ VI/VO note.

    # Vout = Vref*(1 + R1/R2). LP2951ACM/NOPB's own current TI datasheet (SLVS582L Rev L,
    # revised June 2026) discloses that this ordering code can ship with either of two
    # different internal die revisions -- "Legacy chip" or "New chip" -- distinguishable only
    # by a reel-label CSO code, not by part number (Table 8-1, "Device Nomenclature"). Both
    # dice's own Reference-voltage limits are used below, worst case taken across BOTH, not
    # assumed to be one or the other -- see task-4-report.md for the full table and for why a
    # newer "-ADJ" ordering suffix that pins down a single die was considered and rejected (a
    # real second-source/stocking concern for a brand-new suffix versus this decades-
    # established plain part number).
    #   Legacy chip, 25C: MIN 1.218  TYP 1.235  MAX 1.252 V
    #   New chip,    25C: MIN 1.192  TYP 1.200  MAX 1.208 V
    #   (SLVS582L Rev L Sec 5.5, "Reference voltage" row, VIN=VOUT(nominal)+1V / IL=100uA
    #   condition; independently corroborated by TI SNVS764Q Rev Q -- the Legacy-chip-only
    #   "-N" version of this same part -- which gives 1.220/1.235/1.250 V for the identical
    #   condition, within 2mV of SLVS582L's own Legacy-chip row.)
    # Combined worst case: Vref = 1.192 .. 1.252 V. R1=34.0k, R2=10.0k (both E96 1%;
    # 1+R1/R2=4.40): +5V5 = Vref*4.40 = 5.434V typical (Legacy chip), 5.245V (worst-case low)
    # .. 5.509V (worst-case high) across either die. R1 was 34.8k (5.533V typical, 5.340 ..
    # 5.609V) until 2026-12-12 (owner-approved): that put a NOMINAL board above the LTC1966's
    # 5.5V operating maximum (its absolute maximum is 7V). NOT INCLUDED in the window: the two
    # 1% resistors' own tolerance, which stacked on top gives 5.165 .. 5.595V, so an extreme
    # unit can still exceed 5.5V; bring-up.md measures the rail. Not lowered further: at 33.2k
    # v_min_ldo() (5.609V) falls below the rail-failure override's highest trip (5.635V).
    # FEEDBACK bias-current error (Legacy MAX 60nA over temp * R1=34.0k) is
    # <=2.1mV -- negligible next to the ~270mV Vref-driven spread, the same conclusion fix
    # round 1 reached for AP1117-ADJ's own equivalent term.
    # Satellite layout: every LDO satellite stays within a single SAT_DX of X_U_LDO, the
    # third left-side part (cff) in its own third row rather than a second column.
    r1 = two_pin(sch, "Device", "R", "R", "34.0k", X_U_LDO - SAT_DX, Y_U_LDO, "+5V5", "LDO_FB", footprint=FOOTPRINT_R)
    r2 = two_pin(sch, "Device", "R", "R", "10.0k", X_U_LDO - SAT_DX, Y_U_LDO + SAT_DY, "LDO_FB", "AGND", footprint=FOOTPRINT_R)
    cff = two_pin(sch, "Device", "C", "C", "10nF", X_U_LDO - SAT_DX, Y_U_LDO + 2 * SAT_DY, "+5V5", "LDO_FB", footprint=FOOTPRINT_C_SMALL)
    refs["ldo_r"] = [r1, r2]

    # Output-capacitor ESR fix -- required for this specific part, not carried over from
    # AP1117-ADJ. The Legacy chip's control loop needs a MINIMUM output-cap ESR (30mOhm to
    # 5ohm, SLVS582L Sec 7.2.1.1.1.1, "ESR Range (Legacy Chip)") for stability; a bare ceramic
    # capacitor's own ESR (5-10mOhm typ) sits BELOW that floor and can leave the loop
    # unstable. The datasheet's own fix is "add a series resistor between 0.1Ohm to 2Ohm" in
    # series with the output capacitor (SLVS582L Sec 7.2.1.1.1, "Recommended Capacitors for
    # the Legacy Chip"). The New chip has no such floor (ESR range 0-2ohm, no minimum) so this
    # resistor is harmless either way -- and since which die actually ships is not knowable
    # from the part number (see above), it is included unconditionally rather than gambled on.
    # R_esr sits between +5V5 and the capacitor's own node, NOT in the main power path, so it
    # carries only the capacitor's own ripple current, not the DC load current: no DC headroom
    # cost, and no Kelvin-sense compensation needed at the feedback divider (R1 still taps
    # +5V5 directly, unchanged from AP1117-ADJ's own equivalent connection above).
    #
    # >>> WHAT BYPASSES THIS RESISTOR -- first measured 2026-08-15, re-counted 2026-12-06 for
    # >>> the NP-F power change (which added and removed nothing on +5V5). Read this before
    # >>> adding any capacitor to +5V5, on ANY sheet.
    # >>>
    # >>> R_esr only supplies the ESR the loop needs for capacitance that sits BEHIND it. Every
    # >>> other capacitor hung directly +5V5 -> AGND is a near-zero-ESR ceramic in PARALLEL with
    # >>> the branch this resistor exists to stabilise, and shorts it out above the frequency
    # >>> where that capacitor's own impedance falls below 1.0 ohm.
    # >>>
    # >>> Behind R_esr:  C_ldo_out, 10uF (the one this resistor is for).
    # >>> Bypassing it:  SIX capacitors totalling 0.33uF, on TWO sheets (named by function, not
    # >>> designator -- the NP-F change renumbered this sheet's C prefix):
    # >>>     this sheet:  0.1uF     the REF3030 input bypass (_place_reference() below)
    # >>>     detector:    0.1uF x2  the two MCP6004 supply bypasses
    # >>>                  0.01uF x3 the three LTC1966 supply bypasses
    # >>>
    # >>> Corner where the bank's impedance equals R_esr: f = 1/(2*pi*1.0*0.33uF) = 482kHz.
    # >>>
    # >>> An earlier deferred note scoped this to REF3030's single 0.1uF and inferred a
    # >>> "multi-MHz" corner (1/(2*pi*1.0*0.1uF) = 1.59MHz). That was wrong by 3.3x, and wrong in
    # >>> the direction that matters: 70% of the bypassing capacitance belongs to the DETECTOR
    # >>> sheet, which was written later, by a task with no way to know R_esr existed. This is a
    # >>> SEAM between sheets, not an oversight inside one.
    # >>>
    # >>> Does it bite? Probably not: 482kHz is still well above any plausible LP2951 light-load
    # >>> loop crossover, so the ESR zero is intact where the loop actually needs it. But NOTHING
    # >>> IN THIS PROJECT HAS EVER MEASURED THE LOOP: design-review row 12, re-derived 2026-12-06
    # >>> for the NP-F input side (see _place_ldo()'s docstring), not measured.
    # >>>
    # >>> If more +5V5 bypassing is ever added, recompute the corner. At 3.3uF the corner falls to
    # >>> 48kHz, which is squarely inside where an LDO loop lives, and the ESR fix stops working.
    #
    # Column is X_U_LDO+SAT_DX, rows Y_U_LDO+SAT_DY / +2*SAT_DY -- NOT X_U_LDO itself (that
    # sits directly under GND/pin4's own stub, (0,-12.7) local i.e. straight down from the
    # placement anchor, and would land a satellite on top of that pin's own "AGND" label) and
    # NOT row Y_U_LDO (that collides with REF3030's own C_in satellite at (X_U_REF-SAT_DX,
    # Y_U_REF) = (401.9, 20), only 3.8mm from (X_U_LDO+SAT_DX, Y_U_LDO) = (398.1, 20)). Both
    # found and fixed the same rendering-based way as the r1/r2 move above.
    r_esr = two_pin(sch, "Device", "R", "R", "1.0", X_U_LDO + SAT_DX, Y_U_LDO + SAT_DY, "+5V5", "LDO_OUT_ESR", footprint=FOOTPRINT_R)
    c_ldo_out = two_pin(sch, "Device", "C", "C", "10uF", X_U_LDO + SAT_DX, Y_U_LDO + 2 * SAT_DY, "LDO_OUT_ESR", "AGND", footprint=FOOTPRINT_C_BULK)
    refs["ldo_esr_r"] = r_esr
    refs["ldo_c"] = [cff, c_ldo_out]

    c_in = two_pin(sch, "Device", "C", "C", "1uF", X_U_LDO, Y_U_LDO + 3 * SAT_DY, "VBAT", "AGND",
                   footprint=B.PARTS["entry_c"].footprint,
                   extra_props=_part_props("entry_c", Voltage="50V", Dielectric="X7R", Tolerance="10%"))
    refs["ldo_in_c"] = c_in


def _place_reference(sch, refs):
    """Step 4: REF3030 (TI, SOT-23-3), 3.000V precision reference, fed from +5V5 (see
    module docstring for why not VBAT directly). REF30E grade (REF3030EAIDBZR):
    +-0.1% initial accuracy, 15-20ppm/C drift, +-10mA max output -- comfortable margin
    over the ADXL354's own 150uA (part-selection.md Sec 2.8) plus whatever modest current
    Task 6's own pedestal divider draws once it exists (not built on this sheet -- see
    module docstring). Unchanged by the NP-F power change.

    Powering the ADXL354 from this reference rather than from a rail is the entire point
    of this part existing: the accelerometer's sensitivity is ratiometric to its own
    supply (design spec Sec 4.1), so a rail that sags with state of charge would make
    sensitivity itself drift across a session -- a slow, invisible gain error sitting
    underneath the same behavioural threshold the pedestal is meant to make trustworthy.
    """
    u_ref = sch.next_ref("U")
    u_pins = sch.place(
        "Reference_Voltage", "REF3030", u_ref, "REF3030EAIDBZR", X_U_REF, Y_U_REF, footprint=FOOTPRINT_SOT23_3,
        # REF30E, Value and MPN alike: controller ruling 1, fab-prep Task 5 fix round 1
        # (2026-12-07), closing the Value/MPN mismatch task-6-report.md left open. The REF30E is
        # the family this docstring's accuracy and drift describe and the one whose recommended
        # VIN (VOUT + 0.2 V to 5.75 V, SBVS032K p. 4) covers +5V5's 5.509 V high; the REF30's
        # stops at 5.5 V. REF3030EAIDBZR is TI's SOT-23 (DBZ) orderable (SBVS032K packaging
        # addendum: Active), on the same DBZ pinout as the REF30 (p. 3: IN 1, OUT 2, GND 3), so
        # the symbol and footprint stand. npf_budget carries its figures (initial 0.1 %, p. 6;
        # 15 ppm/C over 0..70 C and IQ 37 uA max, p. 7).
        extra_props={"MPN": "REF3030EAIDBZR", "Manufacturer": "Texas Instruments"},
    )
    u_map = {"1": "+5V5", "2": "+3V0REF", "3": "AGND"}  # IN, OUT, GND
    for num, net in u_map.items():
        x, y = pin_pos(X_U_REF, Y_U_REF, u_pins[num])
        sch.label(net, x, y)
    refs["u_ref"] = u_ref

    c_in = two_pin(sch, "Device", "C", "C", "0.1uF", X_U_REF - SAT_DX, Y_U_REF, "+5V5", "AGND", footprint=FOOTPRINT_C_SMALL)
    c_out = two_pin(sch, "Device", "C", "C", "1uF", X_U_REF + SAT_DX, Y_U_REF, "+3V0REF", "AGND", footprint=FOOTPRINT_C_SMALL)
    refs["ref_c"] = [c_in, c_out]


def _place_gnd_snubber(sch, refs):
    """Placed last on this sheet so no existing designator moves."""
    # GND_SW snubber (Task 5 controller ruling C4; npf_budget GND_SW_SNUB_R/C has the
    # derivation). Simulated: without it, when SW1 opens with a pack seated, the bleed lifts
    # GND_SW in microseconds while ID_GATE (left ~2.3 V below PACK_ID by the regulating
    # controller) rises through the 1.50 M into the FET's ~2 nF, tau ~3 ms -- so GATE sat up to
    # 0.40 V below the controller's own GND for ~0.5 ms, past the -0.3 V absolute maximum.
    # 1 uF from GND_SW to PACK_ID makes GND_SW rise at the bleed's ~84 uA into it (~0.1 s),
    # ~30x slower than the gate. Returned to PACK_ID, not AGND, so it is not a path the open
    # switch must interrupt (no OFF drain: ~0 V across it while OFF). The 100 ohm bounds the
    # BSS138's discharge of it when SW1 closes to 84 mA (BSS138 220 mA continuous). The
    # capacitor is the pack entry's own 50 V X7R part.
    refs["gnd_snub"] = [
        two_pin(sch, "Device", "R", "R", _ohms(B.GND_SW_SNUB_R), X_SNUB_R, Y_SNUB,
                "GND_SW", "GND_SW_RC", footprint=FOOTPRINT_R),
        two_pin(sch, "Device", "C", "C", "1uF", X_SNUB_C, Y_SNUB, "GND_SW_RC", "PACK_ID",
                footprint=B.PARTS["entry_c"].footprint,
                extra_props=_part_props("entry_c", Voltage="50V", Dielectric="X7R", Tolerance="10%")),
    ]


def _place_annotations(sch):
    """On-sheet notes. Sch.text() takes one line at a time (a raw newline in a (text ...)
    element makes KiCad refuse the file), so each note is pre-wrapped."""
    v_min = B.v_min_ldo()
    lines_chain = [
        "NP-F POWER (spec 2026-12-06): pack -> TVS -> ferrite -> ideal diode -> inrush R ->",
        "holdover bank (VHOLD) -> SW1 -> VBAT -> LP2951 -> +5V5. No USB, no charger, no",
        "doubler: the pack is charged off-board. Pack - is AGND; the ground still floats.",
        "Every number on this sheet is derived from a datasheet figure in npf_budget.py;",
        "none is measured.",
    ]
    lines_off = [
        "SW1 OFF: the LTC4412HV's GND/CTL and the PACK_F bleed return to AGND only through",
        "the BSS138, whose gate is VBAT, so with SW1 OFF they draw nothing. The 1.50M",
        "gate-source R holds the P-FET off, and its body diode still charges the bank from",
        "a seated pack -- expected. The BAT54T1G holds GND_SW within one Schottky drop of",
        f"PACK_ID, so GATE stays above the LTC4412HV's GND: GATE abs max {B.LTC4412_GATE_MIN_V:g} V",
        f"vs GND (4412hvfs); clamp VF <= {B.gnd_clamp_vf_max_v():.3f} V at "
        f"{B.gnd_clamp_current_max_a() * 1e6:.0f} uA (BAT54T1/D, 25 C).",
        "OFF drain, part by part (npf_budget.OFF_DRAIN_UA):",
        f"{B.off_drain_ua():.1f} uA against the spec's {B.OFF_DRAIN_LIMIT_UA:g} uA.",
    ]
    lines_inrush = [
        f"INRUSH: {B.INRUSH_R_OHM:g} ohm +/-{B.INRUSH_R_TOL * 100:g}% bounds a 0 V bank to "
        f"{B.V_PACK_MAX:g} V / {B.INRUSH_R_OHM * (1 - B.INRUSH_R_TOL):.3f} ohm = "
        f"{B.inrush_peak_a():.2f} A peak -- UNVERIFIED:",
        "bank ESR, ferrite DCR, pack and plate resistance are ignored (they only lower it),",
        "and nothing has been measured. Drop at the 10 mA design load: "
        f"{B.inrush_drop_v() * 1e3:.1f} mV.",
    ]
    lines_headroom = [
        f"+5V5 HEADROOM: VBAT {6.0:.1f}-{B.V_PACK_MAX:.1f} V (2S pack, 3.0-4.2 V per cell). "
        f"V_min_LDO = {v_min:.4f} V =",
        f"+5V5 worst-case high {B.V5V5_MAX:.3f} V + LP2951 dropout "
        f"{B.lp2951_dropout_v(B.design_load_a()) * 1e3:.1f} mV @ {B.design_load_a() * 1e3:.0f} mA",
        "(TYPICAL, SNVS764R Fig. 6-12; the 100 mA maxima bound it +250 mV higher) + SW1 contact",
        f"{B.SW1_CONTACT_OHM * B.design_load_a() * 1e3:.1f} mV. Nothing else sits between "
        f"bank and LDO. Margin at VBAT 6.0 V: {(6.0 - v_min) * 1e3:.0f} mV.",
        f"Swap cue (GAUGE1) {B.v_start():.2f} V; bank sized to hold +5V5 for "
        f"{B.T_HOLD_SWAP_S:g} s from there at end of life",
        f"({B.bank_c_end_of_life_f():.4f} F available, {B.required_bank_c_f():.4f} F required).",
        "R1=34.0k/R2=10.0k (E96): +5V5 = Vref*4.40 = 5.245-5.509V across either LP2951 die.",
        "Output cap behind a 1.0 ohm series R (LDO_OUT_ESR): the legacy die needs minimum",
        "output-cap ESR (SLVS582L Sec 7.2.1.1.1.1). 1 uF input cap on VBAT: the bank's",
        "1.6-6.4 ohm source impedance exceeds the 0.5 ohm SLVS582L Sec 7.1.2 names.",
    ]
    lines_bank = [
        "BANK: 4 x DGH105Q2R7 (1 F, 2.7 V) in series = 10.8 V rating over 8.4 V. ALD810025",
        "SAB array balances it with no quiescent current of its own: each MOSFET drain and",
        "gate on its cell's top, source on its bottom; V+ = VHOLD, V- and IC = AGND.",
    ]
    lines_ref = [
        "+3V0REF is not a rail: it supplies the ADXL354 directly and (via a divider on",
        "the detector sheet) the 0.250V pedestal. The ADXL354's sensitivity is",
        "ratiometric to its own supply, so it must not run from a battery-derived rail.",
        "Sourced from +5V5 for headroom.",
    ]
    lines_rail_fail = [
        "RAIL-FAILURE OVERRIDE (detector sheet): TLV7041 pulls MARK_V to AGND while VBAT is below "
        f"{B.rail_fail_trip_v('min'):.3f}-{B.rail_fail_trip_v('max'):.3f} V",
        f"(nominal {B.rail_fail_trip_v('nom'):.3f} V; 909k/1.05M 0.1 % against +3V0REF), so an "
        "exhausted holdover reads dead, not swapping.",
        f"+5V5 can leave its {B.V5V5_MIN:.3f} V floor at VBAT {B.rail_fail_trip_floor_v():.3f} V (typical dropout + SW1), "
        f"so the override can act up to {B.rail_fail_late_s():.1f} s after (C1 allows 2 s)",
        f"and below V_min_LDO {B.v_min_ldo():.3f} V (never during a 15 s swap). Normal operation: "
        "MARK_V is off the output (SPDT NO open).",
        "GND_SW SNUBBER: 100 ohm + 1 uF GND_SW->PACK_ID slows GND_SW at switch-off so GATE "
        "never falls >0.3 V below GND (simulated).",
    ]
    lines_switch = [
        "SW1: E-Switch EG1218 SPDT, 0.2 A @ 30 VDC (drawing P040040 Rev C). Pin 2 common",
        "(VHOLD), pin 1 VBAT, pin 3 open. Which slider position closes 2-1 sets only the",
        "panel legend -- there is no charger interlock any more for a reversal to invert.",
    ]
    y = Y_NOTE0
    for block in (lines_chain, lines_off, lines_inrush, lines_headroom, lines_bank, lines_ref,
                  lines_rail_fail, lines_switch):
        for line in block:
            sch.text(line, X_NOTE, y)
            y += NOTE_DY
        y += NOTE_DY


def build() -> tuple[Sch, dict]:
    """Returns (sch, refs) -- `refs` maps a role name to the reference designator(s) that
    play it. `sch` carries the real root+sheet-symbol instance path read off the committed
    shook.kicad_sch, since a child sheet's own default path would be self-referential."""
    shook_text = SHOOK_ROOT_SCH.read_text()
    shook_root_uuid = find_root_uuid(shook_text)
    instance_path = find_sheet_instance_path(shook_text, shook_root_uuid, POWER_SHEETFILE)

    sch = Sch(project="shook", instance_path_prefix=instance_path)
    refs: dict = {}

    _place_pack_entry(sch, refs)
    _place_ldo(sch, refs)
    _place_reference(sch, refs)
    _place_gnd_snubber(sch, refs)
    _place_annotations(sch)

    # PWR_FLAGs: only nets that carry a power_in pin and no power_out pin. VBAT (LP2951 IN,
    # behind a passive switch contact) and AGND (many power_in pins, no driver) as before.
    # PACK_F, VHOLD and GND_SW are flagged on ERC's own evidence, not by assumption: they
    # carry the LTC4412HV's VIN, the ALD810025's V+ and the LTC4412HV's GND respectively --
    # all power_in -- with only passive pins (ferrite, FET, resistor, switch, connector)
    # feeding them. See PWRFLAG_NETS.
    for i, net in enumerate(PWRFLAG_NETS):
        sch.power_flag(net, GRID(X_PWRFLAG0 + i * PWRFLAG_DX), GRID(Y_PWRFLAG))

    return sch, refs


PWRFLAG_NETS = ["VBAT", "AGND", "PACK_F", "VHOLD", "GND_SW"]


def main():
    sch, refs = build()
    OUT.mkdir(parents=True, exist_ok=True)
    sch_path = OUT / "power.kicad_sch"
    sch_path.write_text(sch.render(paper="A2"))
    write_project_stub(OUT.parent / "shook.kicad_pro")  # no-op if already written
    print(f"wrote {sch_path} ({sch_path.stat().st_size} bytes)")
    print(f"reference counters: {sch.ref_counters}")
    return refs


if __name__ == "__main__":
    main()
