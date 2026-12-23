"""NP-F power: part selection and the one budget everything else is sized from.

Spec: docs/superpowers/specs/2026-12-06-wl-shook-npf-power-design.md (§4.2 chain, §4.3 headroom
and gauge, §5 holdover, §6 swap marker). Chain, pack inward:

    NP-F plate -> J1 -> TVS -> ferrite + entry C (PACK_F) -> ideal diode (LTC4412HV + P-FET)
               -> inrush R -> holdover bank (4 x 1 F, SAB-balanced) -> SW1 -> VBAT -> LP2951 ...

NOTHING HERE IS MEASURED. Every constant is a datasheet figure (document, revision, section or
table named beside it) or is derived from those, or is reused from the repository's own existing
budget (gen_shook_power.py's +5V5 headroom block) and says so. Where a datasheet publishes only a
typical, or tabulates a figure only at a condition other than ours, the comment says that and
says what was done with it. Where no datasheet could be read, the constant is marked UNVERIFIED.

Datasheets were read on 2026-12-06. Hosts: the vendor's own site for TI (TLV7032/TLV7041,
TS12A12511, LP2951, REF30), Microchip, ALD (aldinc.com), CDE, YAGEO, AOS, onsemi, Bourns, Murata,
JST, WIMA, E-Switch and Adafruit; Farnell's copy for the C&K JS series and the ADXL354; RS's copy
for the LTC4412HV. Several vendor hosts (analog.com, littelfuse.com, vishay.com) refused every
automated fetch, so some citations are to a distributor mirror of the vendor's own PDF -- named
where that is so.

Importable as `from hardware.gen import npf_budget as B`. Pure data + arithmetic; no I/O.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Part:
    role: str
    mpn: str
    manufacturer: str
    footprint: str
    datasheet: str  # document number + revision + section/table the figures below come from


# ---------------------------------------------------------------------------------------------
# Part selection (spec §9: every one of these is the builder's call).
# ---------------------------------------------------------------------------------------------
PARTS: dict[str, Part] = {
    # TVS across the pack entry. SMAJ11A, not SMAJ9.0A: both meet "standoff >= 9.0 V, clamp
    # <= 20 V at the rated pulse", but SMAJ9.0A's IR is 10 uA max -- half the whole 20 uA
    # OFF-drain budget -- where SMAJ11A's is 1.0 uA. Clamp 18.2 V at its rated 10/1000 us pulse,
    # 11.8 V under the LP2951's 30 V absolute maximum.
    "tvs": Part(
        "tvs", "SMAJ11A", "Bourns", "Diode_SMD:D_SMA",
        "Bourns SMAJ Series datasheet REV. 09/20, Electrical Characteristics table, SMAJ11A row: "
        "VRWM 11 V; VBR 12.2-13.5 V @ 1 mA; IR 1.0 uA max @ VRWM; VC 18.2 V @ IPP 22.0 A "
        "(10/1000 us), 23.7 V @ 110 A (8/20 us)."),
    # RF ferrite at the entry. BLM18KG221SN1, not a 120-ohm part: the 120-ohm BLM18KG/PG parts
    # are 120 ohm +/-25 %, i.e. 90 ohm at their low limit, under the 100-ohm floor. This one's low
    # limit is 165 ohm.
    "ferrite": Part(
        "ferrite", "BLM18KG221SN1D", "Murata", "Inductor_SMD:L_0603_1608Metric",
        "Murata Reference Specification JENF243A_0003AN-01, §3 Part Number and Rating, "
        "BLM18KG221SN1 row: 220 ohm +/-25 % @ 100 MHz; DCR 0.050 ohm max initial, 0.060 ohm "
        "after testing; rated 2200 mA @ 85 C (1500 mA @ 125 C)."),
    "entry_c": Part(
        "entry_c", "GRM21BR71H105KA12L", "Murata", "Capacitor_SMD:C_0805_2012Metric",
        "Murata reference sheet GRM21BR71H105KA12 (catalog as of 2016-03-07): 1 uF +/-10 % 50 V "
        "X7R 0805; Specifications and Test Methods item 5, Insulation Resistance > 500 ohm*F "
        "for C > 0.047 uF."),
    # Ideal-diode controller: drives an external P-FET with a LINEAR gate driver (no charge
    # pump -- the P-FET needs its gate pulled DOWN, which a ground-referenced amplifier does).
    # Its own quiescent (19-32 uA max) would bust the 20 uA OFF budget alone, so its GND is
    # returned through `power_gate`, gated from VBAT: it draws only while SW1 is ON. While OFF
    # the P-FET is held off by a gate-source resistor and its body diode still charges the bank
    # (pack -> bank) and still blocks back-feed (bank -> plate contacts).
    # Scope (final-review fix I2, 2026-12-06): the FET blocks, but with SW1 OFF and the pack
    # out the controller is still powered from SENSE (the charged bank), and with the BSS138
    # off its GND current can return only through the 100 k bleed into PACK_F and the 4.01 M
    # sense divider to AGND. PACK_RAW may then sit at a uA-limited voltage -- derived, not
    # simulated, anywhere from ~0.4 V to several volts. "Contacts dead" is shown for SW1 ON
    # only; the SW1-OFF case is open and is a bench item (original spec §8.2a).
    "ideal_diode": Part(
        "ideal_diode", "LTC4412HVIS6#TRMPBF", "Analog Devices (Linear Technology)",
        "Package_TO_SOT_SMD:TSOT-23-6",
        "LTC4412HV datasheet, LT document 4412hvfs (read from the RS mirror "
        "docs.rs-online.com 0900766b8139281e; analog.com unreachable), Electrical "
        "Characteristics: VIN/VSENSE 2.5-36 V; IQFL 11/19 uA typ/max @ VIN 3.6 V, IQFH 18/32 uA "
        "@ 36 V (forward regulation, full temp); VFR 10/20/32 mV; VRTO 10/20/32 mV; ILEAK "
        "-3..1 uA; VG(ON) clamp 6.3-7.7 V; IG(SNK) 25 uA min; block diagram: 'LINEAR GATE "
        "DRIVER AND VOLTAGE CLAMP'."),
    # The pass element. SO-8, not SOT-23: with the controller unpowered (SW1 OFF) a cold
    # insertion charges the whole bank through this FET's body diode -- ~1.9 A peak decaying
    # over ~1.6 s, ~2 W in the diode -- and SO-8's 40 C/W (t <= 10 s) keeps that to an ~80 C
    # rise, where a SOT-23 part would not.
    "ideal_diode_fet": Part(
        "ideal_diode_fet", "AO4407A", "Alpha & Omega Semiconductor",
        "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        "AOS AO4407A datasheet Rev.11.1 March 2024: VDS -30 V; VGS +/-25 V (gate clamp is "
        "7.7 V max); RDS(ON) < 17 mohm @ VGS -6 V; IDSS -1 uA max @ VDS -30 V; VSD 1 V max @ "
        "IS -1 A; IS 3 A max; RthJA 40 C/W max (t <= 10 s), 75 C/W steady state."),
    # Low-side switch that returns the ideal-diode controller's GND (and its CTL pin) and the
    # pack-present bleed only while SW1 is ON. Its IDSS bounds everything behind it when OFF.
    "power_gate": Part(
        "power_gate", "BSS138", "onsemi", "Package_TO_SOT_SMD:SOT-23",
        "onsemi BSS138/D Rev. 7 (April 2024), Electrical Characteristics: BVDSS 50 V min; "
        "IDSS 0.5 uA max @ VDS 50 V, 25 C; VGS(th) 0.8/1.3/1.5 V @ 1 mA."),
    # GND_SW clamp (Task 2 fix round 1, 2026-12-06). With SW1 OFF the BSS138 is off, the PACK_F
    # bleed pulls GND_SW -- the LTC4412HV's GND -- up toward PACK_F, while its GATE sits at
    # PACK_ID through the 1.50 M gate-source resistor: a body-diode drop BELOW its own GND.
    # 4412hvfs Absolute Maximum Ratings: GATE -0.3 V min, "All voltages are referenced to GND".
    # A body-diode drop (0.4-1 V) violates that. This Schottky, anode GND_SW and cathode PACK_ID,
    # holds GND_SW within one Schottky drop of PACK_ID; nothing in the unpowered controller can
    # pull GATE below its own GND, and the 1.50 M pulls it to PACK_ID, so GATE - GND >= -VF.
    # VF is bounded at gnd_clamp_current_max_a() by gnd_clamp_vf_max_v(), below 0.3 V.
    # Its current flows pack -> bleed -> clamp -> bank: charging, not OFF drain. While ON it is
    # reverse-biased by the bank (<= 8.4 V, IR 2 uA max @ 25 V): a load on the bank only.
    # The cathode is on PACK_ID, not on the gate: a clamp on GATE would be the "external
    # opposing leakage" 4412hvfs warns its few-uA IG(SRC) pull-up cannot overcome.
    "gnd_clamp": Part(
        "gnd_clamp", "BAT54T1G", "onsemi", "Diode_SMD:D_SOD-123",
        "onsemi BAT54T1/D Rev. 12 (November 2024), Electrical Characteristics (TA 25 C): VF 0.24 V "
        "max @ IF 0.1 mA, 0.32 V max @ 1.0 mA, 0.40 V max @ 10 mA; IR 2.0 uA max @ VR 25 V; "
        "V(BR)R 30 V min. SOD-123, pin 1 cathode."),
    # Inrush element: a plain resistor. Charging any capacitor from a voltage source dissipates
    # 1/2 C V^2 in the path whatever the mechanism, so the job is to bound the PEAK and to have a
    # part rated to absorb that energy. 4.7 ohm +/-5 % bounds a 0 V bank to 8.4/4.465 = 1.88 A
    # (bank ESR, ferrite DCR, pack and plate resistance all ignored -- they only lower it) and
    # drops 4.935 ohm x 10 mA = 49.4 mV <= 50 mV at the design load. No 1 % 4.7 ohm PNP300 is
    # stocked; the 5 % part meets both limits at its own worst corner.
    "inrush": Part(
        "inrush", "PNP300JR-73-4R7", "YAGEO",
        "Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal",
        "YAGEO PNP series Product specification April 3, 2024 V.4: PNP300 3 W @ 70 C, +/-5 %; "
        "Test and Requirements, Short Time Overload (IEC 60115-1 4.13) 10x rated power for 5 s; "
        "Dimensions PNP300 L 11.5+/-1.0, phiD 4.6+/-0.5, phid 0.8 mm."),
    # Holdover cells: four in series. Height 14 mm body + 1.5 mm (alpha) = 15.5 mm seated (Task 7
    # needs it); D 8 mm (8.5 mm with tolerance) on 3.5 mm lead spacing -> ~4 x 81 mm^2 = ~324 mm^2
    # for the four, ~384 mm^2 with the balancing IC, inside the ~600 mm^2 the plan's Task 1
    # stop condition allows (docs/superpowers/plans/2026-12-06-wl-shook-npf-power.md).
    "bank_cell": Part(
        "bank_cell", "DGH105Q2R7", "Cornell Dubilier (Knowles)", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
        "CDE DGH series catalog (Mar-24): ratings block -- 2.7 V @ +65 C / 2.3 V @ +85 C, "
        "Q tolerance -10 %/+30 % @ 20 C, Life Time 1500 h @ rated V and T: capacitance change "
        "< 30 %, ESR < 400 % of initial; DGH105Q2R7 rows: 1.0 F, ESR 200 mohm AC 1 kHz / "
        "400 mohm DC, LC 0.008 mA (72 h), D x L 8 x 14 mm, S 3.5 mm, alpha 1.5 mm (L1 = L + alpha)."),
    # Balancing: SAB MOSFETs (no quiescent current of their own). ALD810025, not -27: a cell
    # whose neighbours leak the DGH's full 8 uA climbs until its SAB sinks that 8 uA, i.e. to
    # 2.50 V + 0.9 decade x 100 mV = ~2.59 V with the -25 -- under the cell's 2.7 V -- but to
    # ~2.79 V with the -27, over it.
    "bank_balance": Part(
        "bank_balance", "ALD810025SCLI", "Advanced Linear Devices", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
        "ALD810025/ALD910025 datasheet Vers. 2.0 (c) 2014, Operating Electrical "
        "Characteristics (V+ = 5 V, 25 C): Vt 2.48/2.50/2.52 V @ IDS(ON) 1 uA; IOUT 0.0001 uA "
        "typ @ VIN 2.10 V, 10 uA typ @ 2.60 V; IDS(OFF) 400 pA max @ Vt - 1.0 V (4 nA @ 125 C); "
        "TCVt -2.2 mV/C; Absolute Maximum Ratings: V+ to V- 15.0 V, VDS 10.6 V."),
    # SW1. C&K's JS series is rated 6 VDC @ 0.3 A -- below the 8.4 V the switch now sees -- so
    # JS202011CQN is REPLACED (spec §4.2 item 6 pre-authorises this). EG1218: SPDT (pole 2 of the
    # old DPDT served only the charger interlock, which is gone), 0.2 A @ 30 VDC. Not in KiCad's
    # stock library (EG1271/EG1224 are, EG1218 is not): Task 2 generates its footprint in
    # gen_wl_xshook_footprints.py from the drawing below (3 x phi0.90 holes on a 2.50 mm pitch).
    "sw1": Part(
        "sw1", "EG1218", "E-Switch", "wl-xshook:SW_Slide_SPDT_E-Switch_EG1218",
        "E-Switch drawing P040040 Rev C (EG1218, 10/30/07), Notes 4 (electrical rating 0.2 A @ "
        "30 VDC), 8 (contact resistance 50 mohm max), 10 (insulation resistance 100 Mohm min). "
        "Replaces C&K JS202011CQN: C&K JS Series datasheet (Farnell-hosted copy 3296256, catalog "
        "p. I-49) Specifications, CONTACT RATING: 6 VDC @ 0.3A."),
    "marker_comparator": Part(
        "marker_comparator", "TLV7032QDGKRQ1", "Texas Instruments", "Package_SO:VSSOP-8_3x3mm_P0.65mm",
        "The -Q1 (AEC-Q100) version since 2026-12-23 (owner): TLV7032DGKR had no stock. TI SNOSDA5D "
        "(Feb 2023) gives it the same dual DGK pinout, §6.3 supply range, §6.9/§6.10 tables and "
        "§7.4.1 unpowered-input rating as SLVSE13J gives the TLV7032, whose sections are cited here "
        "and below. TI SLVSE13J (rev. Nov 2024): §5.3 VS 1.6-6.5 V; §5.9 (Dual) ICC 315/750 nA typ/max per "
        "channel @ VS 1.8 V, VIO +/-8 mV max, VHYS 3/10/25 mV, VCM VEE..VCC+0.1 V, IB 2 pA typ, "
        "VOH 4.65 V min and VOL 350 mV max @ VS 5 V, IO 3 mA; §6.1 push-pull TLV703x; §6.4.1 "
        "inputs stay high-impedance up to 7 V with VCC = 0 V."),
    # Rail-failure override (Task 5 controller ruling C1, 2026-12-06): the open-drain sibling of
    # the marker comparator, from the same datasheet. One channel; no oscillator or charge pump.
    "rail_fail_comparator": Part(
        "rail_fail_comparator", "TLV7041DBVR", "Texas Instruments", "Package_TO_SOT_SMD:SOT-23-5",
        "TI SLVSE13J (rev. Nov 2024): Table 4-1 TLV7041 SOT-23 pins OUT 1, V- 2, IN+ 3, IN- 4, V+ 5; "
        "§5.7 (Single) VIO +/-8 mV max (-40..125 C), VHYS 2/7/17 mV (25 C), VCM VEE..VCC+0.1 V, "
        "VOL 350 mV max @ VS 5 V, IO 3 mA, ILKG 100 pA typ (TLV7041), ICC 335/900 nA typ/max; "
        "§5.8 tPHL 3 us typ, tON 200 us; §6.4 'For the TLV704x, the POR circuit keeps the output "
        "high impedance (logical high)' while VS < 1.6 V."),
    "marker_switch": Part(
        "marker_switch", "TS12A12511DCNR", "Texas Instruments", "Package_TO_SOT_SMD:SOT-23-8",
        "TI SCDS248E (Sep 2022): §6.3 VCC 0-12 V; §6.7 (VCC 5 V +/-10 %) Ron 12.5 ohm max "
        "(-40..85 C), INC/INO(OFF) +/-50 nA max, VINH 2.4 V min, VINL 0.8 V max, ICC 1 uA max; "
        "§6.6 (12 V) Ron 8 ohm max."),
    # Hold-timer set diode (added in fix round 1; see the hold-timer block for why not a
    # Schottky). Same part as the detector's D2-D4, so KiCad's stock Diode:1N4148W symbol.
    "hold_diode": Part(
        "hold_diode", "1N4148W-7-F", "Diodes Incorporated", "Diode_SMD:D_SOD-123",
        "Diodes Inc. DS30086 Rev. 32-2 (BAV16W/1N4148W), Electrical Characteristics @ TA 25 C: "
        "VF 0.715 V max @ IF 1.0 mA; IRM 25 nA max @ VR 20 V, 30 uA max @ VR 25 V and TJ 150 C; "
        "V(BR)R 100 V min. Ordering Information: 1N4148W-7-F, SOD123."),
    # The plate. Passive: Adafruit's page says it is "just the plastic holder and cable
    # assembly" -- no converter, which matters: the SmallRig-class NP-F plates carry 12 V boost
    # converters and would bring a switcher back into the box. UNVERIFIED in two respects: no
    # contact/current rating is published, and the vendor names NP-F550/750/770/960 but not
    # F970 (same footprint as the F960, thicker).
    "npf_plate": Part(
        "npf_plate", "2089", "Adafruit Industries", "off-board (enclosure mount, Task 7)",
        "Adafruit product 2089 page (adafruit.com/products/2089, read 2026-12-06): holder + "
        "cable only; tested with NP-F750, stated to fit F550/F770/F960; 4 x phi4 mm holes on "
        "66 x 69 mm; 215 mm lead to a 2.1 mm barrel plug (cut and crimped to J1's housing). "
        "UNVERIFIED: no current rating published; F970 not named."),
    # Reuses J1's existing JST-PH footprint and part (gen_shook_power.py FOOTPRINT_CONN2).
    "pack_conn": Part(
        "pack_conn", "S2B-PH-K-S(LF)(SN)", "JST", "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
        "JST PH connector catalog (ePH.pdf): Current rating 2 A AC/DC (AWG #24); Voltage rating "
        "100 V AC/DC; Contact resistance 10 mohm max initial."),
}

# The spec's anti-goal: no new part may carry an internal oscillator or charge pump. MPN -> the
# datasheet passage that shows it. Discrete FETs, passives and the SAB array are not listed:
# they have no internal circuitry that could switch.
NON_SWITCHING: dict[str, str] = {
    "LTC4412HVIS6#TRMPBF": (
        "4412hvfs Block Diagram: the gate is driven by a 'LINEAR GATE DRIVER AND VOLTAGE CLAMP' "
        "from an 'internal analog controller' (Pin Functions, VIN); it drives a P-channel FET, "
        "whose gate needs pulling below the source, so no charge pump exists or is needed; "
        "quiescent 11 uA typ is independent of load."),
    "TLV7032QDGKRQ1": (
        "SLVSE13J §6.2 (the same diagram: SNOSDA5D §7.2) Functional Block Diagram: comparator, 'Bias' and 'Power-on-reset' only; "
        "§6.1: 'consuming only 315nA' -- no oscillator."),
    "TLV7041DBVR": (
        "SLVSE13J §6.2 Functional Block Diagram (shared by TLV703x/TLV704x): comparator, 'Bias' "
        "and 'Power-on-reset' only; open-drain output stage (§6.3); 'quiescent supply current of "
        "315nA' (§1) -- no oscillator, no charge pump."),
    "TS12A12511DCNR": (
        "SCDS248E §8.1/§8.2: a bidirectional SPDT switch whose 'maximum current consumption is "
        "< 1 uA' (§6.7 ICC 1 uA max); the functional block diagram is the switch and its IN "
        "control only -- no charge pump (single supply, rail-to-rail by CMOS pass gates)."),
}

# ---------------------------------------------------------------------------------------------
# Rails and the existing +5V5 headroom budget (reused, not re-derived).
# ---------------------------------------------------------------------------------------------
V_PACK_MAX = 8.4          # 2S Li-ion full charge (spec §4.2 item 2).
V_REF3V0 = 3.000          # +3V0REF nominal (REF3030).
# gen_shook_power.py lines_headroom: "+5V5 = Vref*4.40 = 5.245-5.509V across either die"
# (SLVS582L / SNVS764Q Vref min 1.192 V, max 1.252 V; R1 34.0k / R2 10.0k). The reference's
# spread only: the 1 % resistors' tolerance is not in it (5.165-5.595 V with it stacked on).
# R1 was 34.8k and the window 5.340-5.609 V until 2026-12-12 (LTC1966 operating maximum 5.5 V).
V5V5_MIN = 5.245
V5V5_MAX = 5.509

# LP2951 dropout: a TYPICAL curve (fab-prep Task 9b, 2026-12-07). TI SNVS764R (Dec 2026)
# Figure 6-12 "Dropout Voltage", TJ = 25 C, typical, read off the graph at 1 mA (~110 mV) and
# 10 mA (~200 mV, the design load; read to about +/-10 mV), and anchored at its ends on §6.6's
# tabulated typicals, 50 mV @ 100 uA and 380 mV @ 100 mA. Interpolated linearly in log(I), as
# the figure is drawn. SLVS582L Fig. 5-25 agrees at 10 mA.
#
# This replaces an R*I interpolation between the tabulated MAXIMA (80 mV @ 100 uA, 450 mV
# @ 100 mA), which gave 117 mV at 10 mA -- below even the typical curve, because dropout is
# not linear in current. So the budget now carries a typical, and says so; there is no
# tabulated maximum at 10 mA. The worst-case margin above it is bounded by the 100 mA maxima
# (dropout rises with current): lp2951_dropout_margin_v().
LP2951_DROPOUT_BASIS = "typical"
_LP2951_DROPOUT_TYP_PTS = ((100e-6, 0.050), (1e-3, 0.110), (10e-3, 0.200), (100e-3, 0.380))
LP2951_DROPOUT_MAX_100MA_V = {"25C": 0.450, "-40-125C": 0.600}   # SNVS764R §6.6


def lp2951_dropout_v(i_a: float) -> float:
    """Typical LP2951 dropout at load `i_a` (SNVS764R Fig. 6-12, TJ 25 C). Not a maximum."""
    pts = _LP2951_DROPOUT_TYP_PTS
    if not pts[0][0] <= i_a <= pts[-1][0]:
        raise ValueError(f"{i_a} A is outside Fig. 6-12's 100 uA..100 mA")
    for (i0, v0), (i1, v1) in zip(pts, pts[1:]):
        if i_a <= i1:
            return v0 + (v1 - v0) * math.log(i_a / i0) / math.log(i1 / i0)
    raise AssertionError("unreachable")


def lp2951_dropout_margin_v(span: str) -> float:
    """How far the real dropout at the design load can sit above the typical the budget uses:
    bounded by the tabulated 100 mA maximum ('25C' or '-40-125C'), since dropout rises with
    current. A bound, not an estimate; the datasheet gives nothing tighter at 10 mA."""
    if span not in LP2951_DROPOUT_MAX_100MA_V:
        raise ValueError(f"span must be one of {sorted(LP2951_DROPOUT_MAX_100MA_V)}, not {span!r}")
    return LP2951_DROPOUT_MAX_100MA_V[span] - lp2951_dropout_v(design_load_a())


# Battery-gauge divider VBAT -> VBAT_SENSE -> AGND (spec §4.3: halve the single-cell ratio).
# 698k/100k until 2026-12-07 (E96 nearest the ideal 702k: 2 x 4.01 = 8.02); then, by owner
# decision "10x lower divider" (fab-prep Task 9b), 69.8k/10.0k -- the same 7.98 ratio, both E96,
# both 1 %. Why: three LM339 inputs' bias currents flow out into this node, and at 87.5 k
# Thevenin they could pull GAUGE1's worst-case cue to 5.96 V; at 8.747 k they move it by
# millivolts. Cost: the divider draws 105 uA from VBAT at 8.4 V instead of 10.5 uA (only while
# the device is on: VBAT is downstream of SW1).
VBAT_SENSE_R_HI = 69.8e3
VBAT_SENSE_R_LO = 10.0e3

# SW1 contact resistance: EG1218 drawing P040040 Rev C note 8, 50 mohm max.
SW1_CONTACT_OHM = 0.050

# ---------------------------------------------------------------------------------------------
# Design load (spec §5.2): datasheet-max continuous current per IC on VBAT / +5V5 / +3V0REF,
# keyed by MPN (count included), plus every resistive divider's current at its rail's maximum
# (VBAT at 8.4 V). LM339 is off (its V+ is TEST_BTN, live only while TEST is held).
# ---------------------------------------------------------------------------------------------
LOAD_MA: dict[str, float] = {
    # 3x, 170 uA max each: LTC1966 datasheet as tabulated in hardware/part-selection.md §3
    # ("155 uA typ / 170 uA max").
    "LTC1966CMS8#PBF": 3 * 0.170,
    # 3 packages x 4 amplifiers x 170 uA: Microchip DS20001733L, DC Electrical
    # Specifications, IQ 50/100/170 uA @ VDD 5.5 V (+5V5 reaches 5.509 V, 9 mV past that test
    # condition and inside the part's 6.0 V operating range).
    "MCP6004-I/SL": 12 * 0.170,
    # ADXL354 Rev. B Table 1 (Farnell mirror 4097455), Supply current, measurement mode,
    # VSUPPLY: 150 uA TYP -- no maximum is published. Carried at the typical, the only figure
    # the datasheet gives (and the 10 mA floor, not this sum, sets the design load).
    "ADXL354CEZ": 0.150,
    # REF30E (controller ruling 1, fab-prep Task 5 fix round 1, 2026-12-07: U4 is
    # REF3030EAIDBZR): SBVS032K p. 7, REF30xxE Electrical Characteristics, Power supply,
    # IQ 27 uA typ / 37 uA max over -40..125 C. Was the REF30's 59 uA max.
    "REF3030EAIDBZR": 0.037,
    # Ground current at the design load, interpolated linearly between SLVS582L §5.5's two
    # tabulated Legacy-die maxima over temperature -- 140 uA @ IL 100 uA, 14 mA @ IL 100 mA --
    # at 10 mA (not tabulated at 10 mA; the linear interpolation is the larger of the two
    # readings a PNP pass device's beta allows).
    "LP2951ACM/NOPB": 0.140 + (14.0 - 0.140) * (10.0 - 0.1) / (100.0 - 0.1),
    # 2 channels x 750 nA (SLVSE13J §5.9; tabulated at VS 1.8 V only).
    "TLV7032QDGKRQ1": 2 * 0.00075,
    # SCDS248E §6.7 ICC 1 uA max.
    "TS12A12511DCNR": 0.001,
    # SLVSE13J §5.7 (Single) ICC 900 nA max (tabulated at VS 1.8 V only).
    "TLV7041DBVR": 0.0009,
    # Powered from SENSE (the bank) during a swap. 4412hvfs IQFH 32 uA max @ 36 V -- larger
    # than at 8.4 V, which is between the two tabulated points.
    "LTC4412HVIS6#TRMPBF": 0.032,
    # --- dividers (mA), each at its own rail's maximum ---
    "divider VBAT_SENSE 69.8k/10.0k @ 8.4 V": V_PACK_MAX / (VBAT_SENSE_R_HI + VBAT_SENSE_R_LO) * 1e3,
    "divider LDO feedback 34.0k/10.0k @ +5V5 max": V5V5_MAX / (34.0e3 + 10.0e3) * 1e3,
    "dividers LTC1966 input bias 3x 100k/100k @ +5V5 max": 3 * V5V5_MAX / 200e3 * 1e3,
    "divider VBIAS 10.0k/10.0k @ +3V0REF": V_REF3V0 / 20.0e3 * 1e3,
    "divider PEDREF 11.0k/1.0k @ +3V0REF": V_REF3V0 / 12.0e3 * 1e3,
    "dividers gauge ladder 243k/226k/210k over 100k @ +3V0REF":
        sum(V_REF3V0 / (r + 100e3) for r in (243e3, 226e3, 210e3)) * 1e3,
    "divider marker 23.2k/1.00k @ +3V0REF": V_REF3V0 / (23.2e3 + 1.00e3) * 1e3,
    "divider pack-present reference 237k/174k @ +3V0REF": V_REF3V0 / (237e3 + 174e3) * 1e3,
    "divider hold threshold 1.00M/249k @ +5V5 max": V5V5_MAX / 1.249e6 * 1e3,
    # Rail-failure divider on VBAT (downstream of SW1, so never an OFF drain).
    "divider rail-fail 909k/1.05M @ 8.4 V": V_PACK_MAX / (909e3 + 1.05e6) * 1e3,
    # Pack side: these draw from the pack, never from the bank during a swap (the ideal diode
    # blocks), but are counted anyway.
    "divider pack-sense 3.01M/1.00M @ 8.4 V": V_PACK_MAX / (3.01e6 + 1.00e6) * 1e3,
    "bleed PACK_F 100k @ 8.4 V": V_PACK_MAX / 100e3 * 1e3,
    # Op-amp output networks: every resistor on an MCP6004 or LTC1966 output in today's netlist,
    # each taken with the full 5.509 V across it (a bound, not an estimate): 0.757 mA. The BNC
    # load itself (the receiver's input impedance) is not specified anywhere in this repository;
    # the 10 mA floor below leaves room for it down to ~1.2 kohm at 5.0 V.
    "signal-chain resistor networks on op-amp outputs (bound)": 0.757,
}

DESIGN_LOAD_FLOOR_A = 0.010  # spec §5.2: the original spec's 10 mA upper estimate is a floor.


def design_load_a() -> float:
    return max(sum(LOAD_MA.values()) * 1e-3, DESIGN_LOAD_FLOOR_A)


def v_min_ldo() -> float:
    """Lowest bank voltage at which +5V5 still regulates: the existing worst-case-high +5V5
    target, plus the LP2951's worst-case dropout at the design load, plus SW1's contact drop.
    Nothing else sits between the bank and the LDO input."""
    i = design_load_a()
    return V5V5_MAX + lp2951_dropout_v(i) + SW1_CONTACT_OHM * i


# ---------------------------------------------------------------------------------------------
# Battery gauge (spec §4.3): halve the VBAT_SENSE ratio, keep the ladder.
# ---------------------------------------------------------------------------------------------
# VBAT_SENSE_R_HI / _LO are defined above LOAD_MA (the divider is a VBAT load).
GAUGE_LADDER_R_HI = (243e3, 226e3, 210e3)   # gen_shook_indicators.py GAUGE_CHANNELS, unchanged
GAUGE_LADDER_R_LO = 100e3


def gauge_thresholds_v() -> tuple[float, float, float]:
    scale = (VBAT_SENSE_R_HI + VBAT_SENSE_R_LO) / VBAT_SENSE_R_LO
    taps = [V_REF3V0 * GAUGE_LADDER_R_LO / (GAUGE_LADDER_R_LO + r) for r in GAUGE_LADDER_R_HI]
    return tuple(t * scale for t in taps)  # type: ignore[return-value]


def v_start() -> float:
    """The swap cue: GAUGE1, read on VBAT, i.e. on the bank itself (SW1's drop is in
    v_min_ldo). Upstream drops (ideal diode, inrush R) do not narrow the window; they only
    mean the pack is that much higher than 7.0 V when the cue fires."""
    return gauge_thresholds_v()[0]


# ---------------------------------------------------------------------------------------------
# Holdover bank (spec §5.3).
# ---------------------------------------------------------------------------------------------
T_HOLD_SWAP_S = 15.0
BANK_CELLS_IN_SERIES = 4
BANK_CELL_C_F = 1.0           # DGH105Q2R7, 1.0 F.
BANK_CELL_ESR_OHM = 0.400     # DGH105Q2R7 DC ESR 400 mohm (catalog column, 20 C).
BANK_CELL_ESR_EOL_FACTOR = 4.0  # DGH Life Time: "ESR < 400% of initially specified values".
BANK_CELL_V_RATED = 2.7       # DGH 2.7 V @ +65 C (2.3 V @ +85 C).
BANK_CELL_LEAKAGE_UA = 8.0    # DGH105Q2R7 LC 0.008 mA after 72 h.
BANK_C_TOL = 0.10             # DGH Q tolerance -10 % / +30 % (the low side is what matters).
BANK_AGEING = 0.30            # DGH Life Time: "Capacitance change < 30%" = end of life.


def bank_esr_eol_ohm() -> float:
    return BANK_CELLS_IN_SERIES * BANK_CELL_ESR_OHM * BANK_CELL_ESR_EOL_FACTOR


def required_bank_c_f() -> float:
    i = design_load_a()
    return i * T_HOLD_SWAP_S / (v_start() - v_min_ldo() - i * bank_esr_eol_ohm())


def bank_c_end_of_life_f() -> float:
    return BANK_CELL_C_F / BANK_CELLS_IN_SERIES * (1 - BANK_C_TOL) * (1 - BANK_AGEING)


def bank_series_v_rated() -> float:
    return BANK_CELLS_IN_SERIES * BANK_CELL_V_RATED


# ---------------------------------------------------------------------------------------------
# The swap cue at its worst-case low (final-review fix M2, 2026-12-06). Pure additions: nothing
# above reads them, and required_bank_c_f() still sizes the bank from the nominal v_start().
#
# GAUGE1 goes dark when VBAT_SENSE falls to its +3V0REF tap. Its realized threshold (6.98 V) is a
# nominal; the cue can fire lower. Error sources, each at its datasheet bound:
#   - REF3030E: 0.1 % initial; 0.205 % over 0-70 C with its 15 ppm/C drift (REF30_* below);
#   - every gauge resistor 1 % (gen_shook_indicators.py: one 1 % grade for every fixed
#     resistor), set in the direction that lowers the trip; TCR is not included;
#   - LM339DR (TI SLCS006Z, May 2025, §6.10 "Electrical Characteristics for LMx39 and LMx39A",
#     p. 10, LM339 column; LM339 "Full range" is 0-70 C, note 2): VIO 5 mV max at 25 C, 9 mV
#     over full range; IIB 250 / 400 nA max (out of the pins: PNP inputs); IIO 50 / 150 nA max.
#     The input currents flow out of the pins and raise each input above its divider's
#     open-circuit voltage by I x R_thevenin.
#   - EVERY comparator input on VBAT_SENSE adds its current there (fab-prep Task 9b: this
#     counted one; the netlist has three, each gauge channel's IN-). The count is the caller's,
#     taken from the netlist (tests/test_netlist.py::_vbat_sense_inputs); nothing here types it.
#     Worst case, as a small linear program: every input sources 0..IIB max; GAUGE1's own IN+
#     and IN- differ by at most IIO max; the other channels' IN- are free, so they sit at IIB
#     max. For GAUGE1's pair the minimum is at one of two vertices -- IN+ at IIB - IIO with IN-
#     at IIB (when VBAT_SENSE's Thevenin is the larger, as with 698k/100k: 87.5 k vs 70.8 k), or
#     IN+ at 0 with IN- at IIO (when the tap's is the larger, as with 69.8k/10.0k: 8.747 k).
#     The datasheet gives no minimum IIB, so 0 is admissible.
#   - IIB max is read as a bound on each pin. Read as a bound on the pair's average, one pin
#     could carry IIB + IIO/2 (475 nA at 0-70 C), which lowers the cue by about 10 mV, to
#     6.578 V (derived; fab-prep Task 9b fix round 1).
# The figures this yields are DERIVED from datasheet bounds; nothing here is measured.
GAUGE_R_TOL = 0.01
LM339_VIO_MAX_V = {"25C": 0.005, "0-70C": 0.009}
LM339_IIB_MAX_A = {"25C": 250e-9, "0-70C": 400e-9}
LM339_IIO_MAX_A = {"25C": 50e-9, "0-70C": 150e-9}


def gauge1_cue_min_v(n_sense_inputs: int, span: str = "0-70C", bias: bool = True) -> float:
    """Lowest VBAT at which GAUGE1 can go dark. `n_sense_inputs`: how many comparator inputs
    sit on VBAT_SENSE, counted from the netlist by the caller. `span` '25C' or '0-70C'; `bias`
    False leaves out the LM339's input currents (offset voltage, reference and resistor
    tolerance only)."""
    if isinstance(n_sense_inputs, bool) or not isinstance(n_sense_inputs, int) or n_sense_inputs < 1:
        raise ValueError(f"n_sense_inputs must be a count >= 1 from the netlist, not {n_sense_inputs!r}")
    if span not in LM339_VIO_MAX_V:
        raise ValueError(f"span must be '25C' or '0-70C', not {span!r}")
    ref_err = REF30_INITIAL
    if span == "0-70C":
        ref_err += REF30_DRIFT_PPM_C * (T_AMB_RANGE_C[1] - T_AMB_RANGE_C[0])
    t = GAUGE_R_TOL
    tap_hi, tap_lo = GAUGE_LADDER_R_HI[0] * (1 + t), GAUGE_LADDER_R_LO * (1 - t)
    sense_hi, sense_lo = VBAT_SENSE_R_HI * (1 - t), VBAT_SENSE_R_LO * (1 + t)
    tap = V_REF3V0 * (1 - ref_err) * tap_lo / (tap_hi + tap_lo)
    scale = (sense_hi + sense_lo) / sense_lo
    shift = 0.0
    if bias:
        iib, iio = LM339_IIB_MAX_A[span], LM339_IIO_MAX_A[span]
        r_tap = tap_hi * tap_lo / (tap_hi + tap_lo)
        r_sense = sense_hi * sense_lo / (sense_hi + sense_lo)
        others = (n_sense_inputs - 1) * iib
        shift = min(i_plus * r_tap - (i_minus + others) * r_sense
                    for i_plus, i_minus in ((iib - iio, iib), (0.0, iio)))
    return (tap + shift - LM339_VIO_MAX_V[span]) * scale


def holdover_eol_s(v_from: float, i_a: float) -> float:
    """Seconds an end-of-life bank carries a constant `i_a` from `v_from` down to v_min_ldo().
    v_min_ldo() is taken at the design load, which over-states it at a lighter load (less LDO
    dropout), so below 10 mA this is a lower bound."""
    return bank_c_end_of_life_f() * (v_from - v_min_ldo() - i_a * bank_esr_eol_ohm()) / i_a


# Inrush (see PARTS["inrush"]).
INRUSH_R_OHM = 4.7
INRUSH_R_TOL = 0.05


def inrush_peak_a() -> float:
    return V_PACK_MAX / (INRUSH_R_OHM * (1 - INRUSH_R_TOL))


def inrush_drop_v() -> float:
    return INRUSH_R_OHM * (1 + INRUSH_R_TOL) * design_load_a()


# ---------------------------------------------------------------------------------------------
# Swap marker (spec §6).
# ---------------------------------------------------------------------------------------------
MARK_R_HI = 23.2e3
MARK_R_LO = 1.00e3


def mark_v() -> float:
    return V_REF3V0 * MARK_R_LO / (MARK_R_HI + MARK_R_LO)


# ---------------------------------------------------------------------------------------------
# Rail-failure override (Task 5 controller ruling C1, 2026-12-06). Requirement: in an overlong
# swap the output reads dead (SHOOK_OUT < 50 mV) within 2 s of +5V5 leaving regulation, not
# "swapping". Nothing in the swap-marker circuit did that: the marker is a ratio of +3V0REF,
# which regulates until VBAT is near 3.2 V, ~100-160 s after removal (simulated).
#
# Mechanism: an open-drain comparator (PARTS["rail_fail_comparator"]) on +5V5 compares
# VBAT through RAIL_FAIL_R_HI/RAIL_FAIL_R_LO (IN+) against +3V0REF itself (IN-). When VBAT falls
# below the trip its output sinks and pulls MARK_V -- the marker level -- to AGND, so the
# switched output reads ~0 V. In normal operation MARK_V is not connected to the output at all
# (the SPDT's NO throw is open), so the override adds no error there; its leakage (100 pA typ)
# into MARK_V's ~1 kohm moves the marker by ~0.1 uV.
#
# Why not the LP2951's ERROR output: it trips at a fixed fraction below the unit's OWN output
# (75 mV typ, 95 mV max at 25 C, 140 mV max over temperature, referred to Vref; SLVS582L §5.5
# note 4: "6% below nominal (typ) and 7.7% (max)"), i.e. at +5V5 ~5.20 V typ, 4.91 V worst.
# From the 5.340 V floor of the day (34.8k) that was >= 0.14 V more droop: 2.2 s at the end-of-life bank's
# 63 mV/s and 3.5 s at the nominal bank's 40 mV/s (10 mA) -- outside the 2 s requirement at
# the typical threshold already, and unbounded at lighter loads.
#
# The trip must fall inside a window set by two existing numbers:
#   - above rail_fail_trip_floor_v(): the VBAT at which the earliest unit's +5V5 can leave its
#     floor (V5V5_MIN, 5.245 V, + dropout + SW1). Trip at or above it and the override
#     always acts BEFORE +5V5 leaves regulation, at any load -- the 2 s allowance is not spent.
#     Since 2026-12-12 (+5V5 set by 34.0k, not 34.8k) the floor is 5.4455 V at the 10 mA design
#     load, 91 mV below the lowest trip (5.537 V), so the override acts first. Before that the
#     floor was 5.5405 V (fab-prep Task 9b: 200 mV typical dropout, not 117 mV) and the earliest
#     unit's override could trail the rail by up to 0.99 s. It still can above ~32 mA, where the
#     dropout is larger; rail_fail_late_s() bounds that over 0.1-100 mA (0.31 s), inside C1's 2 s;
#   - below v_min_ldo() (5.7095 V, 75 mV above the highest trip): the bank is sized so VBAT stays above it for 15 s from the swap cue at
#     end of life, so a trip below it never blanks the marker during a legitimate swap.
# Tolerances: REF30E (U4 is REF3030EAIDBZR, controller ruling 1, 2026-12-07) initial 0.1 %
# (SBVS032K p. 6, REF3030E row: 2.997-3.003 V) and its 0..70 C box drift 15 ppm/C max (p. 7,
# Temperature drift, REF30xxE; 20 ppm/C over -40..85 C, 15 ppm/C over -40..125 C) -- the 0..70 C
# span because the board's narrowest-rated active part, LTC1966C, is a 0..70 C part (controller
# ruling 2, 2026-12-07: the C grade is fitted). Were the REF30's 0.2 % and 50 ppm/C; 0.1 % resistors
# at 25 ppm/C over 25 +/- 45 C; comparator VIO +/-8 mV, internal hysteresis 0..CMP_VHYS_MAX_V
# centred on VIO (falling threshold = IN- + VIO - VHYS/2).
RAIL_FAIL_R_HI = 909e3     # VBAT -> VBAT_UV (E96; 909k and 1.05M are used nowhere else at 1 %,
RAIL_FAIL_R_LO = 1.05e6    # VBAT_UV -> AGND  so the 0.1 % pair gets its own BOM lines)
RAIL_FAIL_R_TOL = 0.001
RAIL_FAIL_R_TCR = 25e-6
REF30_INITIAL = 0.001          # SBVS032K p. 6, REF3030E: +/-0.1 %
REF30_DRIFT_PPM_C = 15e-6      # SBVS032K p. 7, REF30xxE: 15 ppm/C max, 0..70 C (box method)
T_AMB_RANGE_C = (0.0, 70.0)


def rail_fail_trip_floor_v(i_a: float | None = None) -> float:
    """VBAT at which the earliest unit's +5V5 leaves its floor (V5V5_MIN), at load `i_a` (default
    the design load), with the LP2951's typical dropout."""
    i = design_load_a() if i_a is None else i_a
    return V5V5_MIN + lp2951_dropout_v(i) + SW1_CONTACT_OHM * i


# DGH Q tolerance's high side (the same catalog line as BANK_C_TOL): a new bank can be +30 %.
BANK_C_TOL_HI = 0.30


def rail_fail_late_s() -> float:
    """Ruling C1 allows the output 2 s after +5V5 leaves regulation to read dead. With the
    typical dropout the lowest trip can, at high load, sit below rail_fail_trip_floor_v(),
    so the override can act after the rail leaves V5V5_MIN. The longest that lag can be: the
    gap (floor - lowest trip) crossed at the slowest droop, I / C for a new +30 % bank, searched
    over 0.1-100 mA (Fig. 6-12's range). A lag of zero means it acts first."""
    c_max = BANK_CELL_C_F / BANK_CELLS_IN_SERIES * (1 + BANK_C_TOL_HI)
    worst = 0.0
    for k in range(301):
        i = 100e-6 * 10 ** (k / 100)
        worst = max(worst, (rail_fail_trip_floor_v(i) - rail_fail_trip_v("min")) * c_max / i)
    return worst


def rail_fail_trip_v(worst: str) -> float:
    """VBAT at which the override asserts (falling): 'nom', 'min' or 'max'."""
    ratio = 1 + RAIL_FAIL_R_HI / RAIL_FAIL_R_LO
    if worst == "nom":
        return V_REF3V0 * ratio
    dt = max(abs(t - 25.0) for t in T_AMB_RANGE_C)
    ref_err = REF30_INITIAL + REF30_DRIFT_PPM_C * (T_AMB_RANGE_C[1] - T_AMB_RANGE_C[0])
    r_err = RAIL_FAIL_R_TOL + RAIL_FAIL_R_TCR * dt
    if worst == "max":
        vin = V_REF3V0 * (1 + ref_err) + CMP_VIO_MAX_V
        return vin * (1 + RAIL_FAIL_R_HI * (1 + r_err) / (RAIL_FAIL_R_LO * (1 - r_err)))
    if worst == "min":
        vin = V_REF3V0 * (1 - ref_err) - CMP_VIO_MAX_V - CMP_VHYS_MAX_V / 2
        return vin * (1 + RAIL_FAIL_R_HI * (1 - r_err) / (RAIL_FAIL_R_LO * (1 + r_err)))
    raise ValueError(worst)


# GND_SW snubber (Task 5 controller ruling C4, 2026-12-06). Simulated: when SW1 opens with a
# pack seated, VBAT collapses in ~1 ms, the BSS138 releases GND_SW and the 100k bleed lifts it in
# microseconds, while ID_GATE -- left ~2.3 V below PACK_ID by the regulating controller -- can
# only rise through the 1.50 M gate resistor into the AO4407A's ~2 nF (tau ~3 ms). GATE then sits
# up to ~2 V below the LTC4412HV's own GND (-0.40 V where a GND-GATE junction would clamp it):
# past the -0.3 V absolute maximum (4412hvfs, "referenced to GND"). A capacitor from GND_SW to
# PACK_ID makes GND_SW rise at the bleed's current into it (~84 uA / 1 uF = 84 V/s, ~0.1 s to
# the clamp level) instead -- slower than the gate by ~30x. PACK_ID, not AGND: in the OFF state
# GND_SW sits within a Schottky drop of PACK_ID, so there is ~0 V across it and no OFF drain; while
# ON it is a 17 nA load on the bank (500 ohm*F insulation). The 100 ohm in series bounds the
# BSS138's discharge current when SW1 closes to 8.4 V / 100 ohm = 84 mA, inside its 220 mA
# continuous rating (onsemi BSS138/D), and adds 100 ohm x 84 uA = 8.4 mV to GND_SW at most.
GND_SW_SNUB_R = 100.0
GND_SW_SNUB_C = 1.0e-6
BSS138_ID_MAX_A = 0.22


def gnd_sw_snub_peak_a() -> float:
    return V_PACK_MAX / GND_SW_SNUB_R


# Pack-present comparator (one TLV7032 channel), inverting with positive feedback on the
# reference side, so PACK_F's divider touches nothing but a comparator input (fault-tolerant to
# 7 V unpowered, SLVSE13J §6.4.1) and has no path into an unpowered output while OFF:
#   IN-  = PACK_F x R_LO/(R_HI+R_LO)
#   IN+  = REF node: +3V0REF -> PACK_REF_R_HI -> node -> PACK_REF_R_LO -> AGND, and
#          PACK_REF_R_FB from the output (high = pack ABSENT) to the node.
# Rising threshold: output high, node pulled up; falling: output low.
PACK_SENSE_R_HI = 3.01e6
PACK_SENSE_R_LO = 1.00e6
PACK_REF_R_HI = 237e3
PACK_REF_R_LO = 174e3
PACK_REF_R_FB = 4.22e6
# Bleed so PACK_F falls promptly once the pack is gone, returned through `power_gate` (draws
# only while SW1 is ON, so it is not OFF drain).
PACK_BLEED_R = 100e3

# The LTC4412HV's GATE limit and the GND_SW clamp that keeps it (PARTS["gnd_clamp"]).
LTC4412_GATE_MIN_V = -0.3      # 4412hvfs Absolute Maximum Ratings, GATE, referenced to GND.
# The full rating (4412hvfs p. 2, Absolute Maximum Ratings, all referenced to GND): GATE -0.3 V
# to the higher of VIN + 0.3 V or SENSE + 0.3 V; VIN and SENSE -14 V to 40 V. Checked in the
# four states (final-review fix M1, 2026-12-06; derived, not measured). VIN = PACK_F,
# SENSE = PACK_ID (the bank side), GND = GND_SW:
#   A  pack in, SW1 ON:  GND_SW = AGND through the BSS138; GATE 0..8.4 V, never above
#      max(VIN, SENSE). Inside.
#   B  pack in, SW1 OFF: GATE at PACK_ID through the 1.50 M, GND_SW clamped one BAT54 drop above
#      it: GATE - GND >= -gnd_clamp_vf_max_v() = -0.245 V (116 uA, 25 C). Inside by 55 mV;
#      cold VF unpublished (bench item).
#   C  pack out, SW1 ON, bank charged: GND_SW = AGND; the controller is in reverse turn-off,
#      GATE = SENSE - VG(OFF) (0.13 typ / 0.25 max, 4412hvfs p. 3), i.e. up to ~8.2 V above GND
#      but always below SENSE. Inside. (This is the "~8 V above GND" case once listed as unchecked.)
#   D  pack out, SW1 OFF: GATE ~ PACK_ID; GND_SW anywhere from ~0 to PACK_ID + VF; VIN - GND
#      >= 0 - (8.4 + 0.245) = -8.6 V against -14 V; SENSE - GND >= -VF. Inside.
LTC4412_IQ_MAX_A = 32e-6       # 4412hvfs IQFH 32 uA max @ 36 V (larger than at 8.4 V).
GND_CLAMP_VF_POINTS = ((0.1e-3, 0.24), (1.0e-3, 0.32))   # BAT54T1G VF max, (IF A, VF V), 25 C.


def gnd_clamp_current_max_a() -> float:
    """Worst clamp current, SW1 OFF: a pack seated onto an empty bank. The bleed carries the
    whole pack voltage (PACK_ID ~ 0) and the controller, now powered between PACK_F and a GND one
    Schottky drop above the bank, adds its quiescent. It falls as the bank charges."""
    return V_PACK_MAX / PACK_BLEED_R + LTC4412_IQ_MAX_A


def gnd_clamp_vf_max_v() -> float:
    """VF max at gnd_clamp_current_max_a(), log-interpolated between the datasheet's 0.1 mA and
    1 mA maxima (25 C; the datasheet tabulates no cold maximum)."""
    (i0, v0), (i1, v1) = GND_CLAMP_VF_POINTS
    i = gnd_clamp_current_max_a()
    return v0 + (v1 - v0) * math.log10(i / i0) / math.log10(i1 / i0)


# Hidden BOM limits the entry parts are chosen on (PARTS["tvs"], PARTS["ferrite"]).
TVS_V_STANDOFF_V = 11.0        # SMAJ11A VRWM.
TVS_V_CLAMP_MAX_V = 18.2       # SMAJ11A VC @ IPP 22.0 A (10/1000 us).
FERRITE_Z_MIN_OHM = 165.0      # BLM18KG221SN1: 220 ohm -25 % at 100 MHz.
ENTRY_C_F = 1.0e-6
ENTRY_C_TOL = 0.10
# Current that can hold PACK_F up after the pack leaves: the LTC4412HV's VIN-pin leakage when
# SENSE supplies power (4412hvfs ILEAK, -3 uA worst) plus the P-FET's IDSS (AO4407A, 1 uA).
PACK_F_BACKFEED_A = 3e-6 + 1e-6


def _pack_ref_v(v_out: float) -> float:
    g_hi, g_lo, g_fb = 1 / PACK_REF_R_HI, 1 / PACK_REF_R_LO, 1 / PACK_REF_R_FB
    return (V_REF3V0 * g_hi + v_out * g_fb) / (g_hi + g_lo + g_fb)


def _pack_div() -> float:
    return PACK_SENSE_R_LO / (PACK_SENSE_R_HI + PACK_SENSE_R_LO)


def pack_present_rise_v(v_oh: float) -> float:
    return _pack_ref_v(v_oh) / _pack_div()


def pack_present_fall_v() -> float:
    return _pack_ref_v(0.0) / _pack_div()


# The rising threshold grows with the comparator's output-high level (= +5V5 at uA loads), so
# it is stated at +5V5's worst-case high; the falling threshold does not depend on it.
PACK_PRESENT_RISE_V = pack_present_rise_v(V5V5_MAX)
PACK_PRESENT_FALL_V = pack_present_fall_v()


def pack_f_fall_time_s() -> float:
    """PACK_F from 8.4 V to the falling threshold after the pack leaves, worst case: entry C at
    +10 %, the bleed in parallel with the sense divider, back-feed holding the node up."""
    r = 1 / (1 / PACK_BLEED_R + 1 / (PACK_SENSE_R_HI + PACK_SENSE_R_LO))
    tau = r * ENTRY_C_F * (1 + ENTRY_C_TOL)
    v_inf = PACK_F_BACKFEED_A * r
    return tau * math.log((V_PACK_MAX - v_inf) / (PACK_PRESENT_FALL_V - v_inf))


# Hold timer (second TLV7032 channel). While the pack is absent the pack-present channel's
# output (PACK_ABSENT) is high and charges HOLD_C through the set diode (PARTS["hold_diode"])
# and, in parallel, through HOLD_R. Once the pack returns that output is low; the diode is
# reverse-biased and HOLD discharges through HOLD_R into it. The marker holds while HOLD is above
# HOLD_TH, a divider of +5V5 (so the ratio, not +5V5, sets the time).
#
# Setting is NOT complete in milliseconds (fix round 1, 2026-12-06, after review). Only the
# first part is fast: the diode closes the gap to within one forward drop quickly, but the last
# forward drop is closed by HOLD_R alone (the diode's own current falls away logarithmically and
# is not counted), with tau = HOLD_R x HOLD_C. So the level HOLD starts discharging from
# depends on how long the pack was out, and the hold after a short absence is shorter. Modelled,
# as a lower bound for the 'min' corner, in three phases from HOLD = 0 V:
#   1. detection: nothing happens until PACK_F has fallen to the pack-present falling threshold
#      (pack_f_fall_time_s(), worst case);
#   2. fast set: while the gap to V_OH exceeds HOLD_D_VF_MAX_V the diode carries at least
#      HOLD_D_VF_AT_A (the datasheet maximum Vf is stated at that current, and the comparator
#      sources 3 mA within its VOH spec), so HOLD rises at least HOLD_D_VF_AT_A / C;
#   3. residual: the remaining HOLD_D_VF_MAX_V decays through HOLD_R (and the film's insulation
#      resistance, which pulls the other way) with tau = R x C.
# During the hold the reverse-biased diode leaks HOLD_D_IR_MAX_A out of HOLD, in parallel with
# HOLD_R; at most 5.509 V is across it, under the 20 V the maximum is stated at.
#
# Diode: 1N4148W, a silicon switching diode, not a Schottky. A BAT54's lower Vf (320 mV max at
# 1 mA, Diodes DS11005 Rev. 35-2) would shrink the residual, but its reverse leakage (2.0 uA max
# at 25 V) through ~0.6 Mohm is ~1.2 V -- the timer's whole margin. The 1N4148W's 25 nA max is
# ~14 mV there. Both figures are at 25 C; with these values the 'min' corner at a 1 s absence
# stays >= 1.5 s up to ~400 nA, i.e. ~16x the 25 C maximum, which is the headroom for warm
# ambient.
#
# Values changed in the same fix round (were HOLD_R 1.30 Mohm, 1.00M/1.00M threshold): with the
# 1:1 divider no single HOLD_R met min >= 1.5 s at a 1 s absence AND nominal 2.0 +/- 0.2 s. A
# lower threshold makes the time less sensitive to the starting level (dT/dV_start = R C / V_start
# at any ratio, and R C shrinks as ln(1/ratio) grows).
#
# HOLD_C: TDK B32529D0225J000, 2.2 uF 63 VDC, tolerance code J = +/-5 % (fab-prep Task 5b,
# owner 2026-12-07; TDK B3252* data sheet, June 2026, p.6), insulation time constant
# tau = CR x Rins >= 1250 s for CR > 0.33 uF at VR <= 100 V DC, minimum as-delivered (p.19;
# >= 50 % of that after the biased-humidity test, failure below 50 s). The figure is the one
# the WIMA MKS2C042201K00JSSD it replaced gives (MKS 2 datasheet, General Data: 1250 s for
# C > 0.33 uF at 63 VDC), so nothing below moved.
HOLD_R = 576e3
HOLD_R_TOL = 0.01
HOLD_C = 2.2e-6
HOLD_C_TOL = 0.05
HOLD_C_LEAK_OHM = 1250.0 / 2.2   # Mohm: 1250 s / 2.2 uF
HOLD_TH_R_HI = 1.00e6            # +5V5 -> HOLD_TH
HOLD_TH_R_LO = 249e3             # HOLD_TH -> AGND
HOLD_TH_RATIO = HOLD_TH_R_LO / (HOLD_TH_R_HI + HOLD_TH_R_LO)
HOLD_TH_R_TOL = 0.01             # both 1 %
HOLD_D_VF_MAX_V = 0.715          # DS30086 Rev. 32-2, Electrical Characteristics: VF 0.715 V max @ 1 mA
HOLD_D_VF_AT_A = 1.0e-3
HOLD_D_IR_MAX_A = 25e-9          # DS30086 Rev. 32-2: IR 25 nA max @ VR 20 V (TA 25 C)
CMP_VIO_MAX_V = 0.008            # SLVSE13J §5.9
CMP_VHYS_MAX_V = 0.025           # SLVSE13J §5.9
CMP_VOH_DROP_MAX_V = 0.35        # SLVSE13J §5.9: VOH 4.65 V min @ 5 V, 3 mA (bound; load is uA)
CMP_VOL_MAX_V = 0.35             # SLVSE13J §5.9: VOL 350 mV max @ 3 mA (bound)
T_ABSENCE_SWAP_S = T_HOLD_SWAP_S  # a deliberate swap: the 15 s the bank is sized for


def hold_set_v(r: float, c: float, v_oh: float, t_set: float) -> float:
    """Lower bound on HOLD after the pack-present output has been high for `t_set` seconds,
    starting from 0 V (phases 2 and 3 of the model above). 0 V if it never went high."""
    if t_set <= 0.0:
        return 0.0
    v_knee = v_oh - HOLD_D_VF_MAX_V
    t_fast = c * v_knee / HOLD_D_VF_AT_A
    if t_set <= t_fast:
        return HOLD_D_VF_AT_A * t_set / c
    r_leak = HOLD_C_LEAK_OHM * 1e6
    r_eff = r * r_leak / (r + r_leak)
    v_inf = v_oh * r_leak / (r + r_leak)
    return v_inf - (v_inf - v_knee) * math.exp(-(t_set - t_fast) / (r_eff * c))


def _t_hold(r, c, vcc, v_oh_drop, v_ol, ratio, th_offset, v_start, i_leak) -> float:
    r_leak = HOLD_C_LEAK_OHM * 1e6
    r_eff = r * r_leak / (r + r_leak)
    v_final = r_eff * (v_ol / r - i_leak)
    v_th = ratio * vcc + th_offset
    if v_start <= v_th:
        return 0.0
    return r_eff * c * math.log((v_start - v_final) / (v_th - v_final))


def _hold_th_ratio_bounds() -> tuple[float, float]:
    t = HOLD_TH_R_TOL
    lo = HOLD_TH_R_LO * (1 - t) / (HOLD_TH_R_HI * (1 + t) + HOLD_TH_R_LO * (1 - t))
    hi = HOLD_TH_R_LO * (1 + t) / (HOLD_TH_R_HI * (1 - t) + HOLD_TH_R_LO * (1 + t))
    return lo, hi


def t_hold_s(worst: str, absence_s: float = T_ABSENCE_SWAP_S) -> float:
    """Marker hold after the pack returns from an absence of `absence_s` seconds, at the nominal
    point or at the worst corner across R, C, threshold-divider tolerance, comparator offset and
    hysteresis, output levels and +5V5 (V5V5_MIN-V5V5_MAX).

    'min' starts the discharge from hold_set_v()'s lower bound (worst-case detection delay,
    diode residual at its 1 mA maximum Vf, recovery through HOLD_R only) and adds the diode's
    reverse leakage. 'max' starts it from the full output-high level with no leakage: the diode
    residual can only shorten the hold. 'nom' uses the same residual model with nominal values
    (the datasheet tabulates no typical Vf at these currents, so its maximum is used there too);
    after a 15 s swap the residual is gone and 'nom' is the plain R C time. An absence shorter
    than the detection delay is not seen at all and gives 0."""
    t_det = pack_f_fall_time_s()
    if worst == "nom":
        vcc = 0.5 * (V5V5_MIN + V5V5_MAX)
        v_start = hold_set_v(HOLD_R, HOLD_C, vcc, absence_s - t_det)
        return _t_hold(HOLD_R, HOLD_C, vcc, 0.0, 0.0, HOLD_TH_RATIO, 0.0, v_start, 0.0)
    if worst not in ("min", "max"):
        raise ValueError(f"worst must be 'min', 'nom' or 'max', not {worst!r}")
    off = CMP_VIO_MAX_V + CMP_VHYS_MAX_V / 2
    ts = []
    for r, c, vcc, drop, v_ol, k, o in itertools.product(
        (HOLD_R * (1 - HOLD_R_TOL), HOLD_R * (1 + HOLD_R_TOL)),
        (HOLD_C * (1 - HOLD_C_TOL), HOLD_C * (1 + HOLD_C_TOL)),
        (V5V5_MIN, V5V5_MAX),
        (0.0, CMP_VOH_DROP_MAX_V),
        (0.0, CMP_VOL_MAX_V),
        _hold_th_ratio_bounds(),
        (-off, off),
    ):
        if worst == "min":
            v_start = hold_set_v(r, c, vcc - drop, absence_s - t_det)
            ts.append(_t_hold(r, c, vcc, drop, v_ol, k, o, v_start, HOLD_D_IR_MAX_A))
        else:
            ts.append(_t_hold(r, c, vcc, drop, v_ol, k, o, vcc - drop, 0.0))
    return min(ts) if worst == "min" else max(ts)


def knockout_hold_edge_s(min_hold_s: float = 1.0) -> float:
    """Shortest pack absence after which the worst-case ('min') marker hold reaches
    `min_hold_s` (final-review fix M3, 2026-12-06). An absence only just longer than the
    detection delay (pack_f_fall_time_s(), ~60 ms) leaves HOLD barely set, so its hold starts
    from 0 s at that edge; this finds where it crosses `min_hold_s`, by bisection (the 'min'
    hold rises monotonically with the absence). ~65.6 ms for 1.0 s, ~68.5 ms for 1.5 s."""
    lo, hi = pack_f_fall_time_s(), T_ABSENCE_SWAP_S
    if t_hold_s("min", hi) < min_hold_s:
        raise ValueError(f"the worst-case hold never reaches {min_hold_s} s")
    while hi - lo > 1e-7:
        mid = 0.5 * (lo + hi)
        if t_hold_s("min", mid) >= min_hold_s:
            hi = mid
        else:
            lo = mid
    return hi


# ---------------------------------------------------------------------------------------------
# OFF-state drain (spec §4.2): standing current from a seated pack with SW1 OFF, per role.
# ---------------------------------------------------------------------------------------------
OFF_DRAIN_UA: dict[str, float] = {
    # SMAJ11A IR 1.0 uA max at VRWM 11 V; at 8.4 V it can only be less.
    "tvs": 1.0,
    # 1 uF x 500 ohm*F insulation = 500 Mohm, at 8.4 V.
    "entry_c": V_PACK_MAX / 500e6 * 1e6,
    # The string passes one cell's leakage: DGH105Q2R7 LC 8 uA max after 72 h (at rated V).
    "bank_cell": BANK_CELL_LEAKAGE_UA,
    # ALD810025 at 2.1 V/cell: 0.0001 uA typ per device at VIN 2.10 V; no maximum is tabulated
    # there. Its own 100 mV/decade slope from Vt min 2.48 V, moved -2.2 mV/C up to 65 C, gives
    # ~1.3 nA per device; carried as 0.1 uA for the four (a ~20x margin), labelled a bound.
    "bank_balance": 0.1,
    # Unswitched divider into the comparator input.
    "pack_sense": V_PACK_MAX / (PACK_SENSE_R_HI + PACK_SENSE_R_LO) * 1e6,
    # BSS138 IDSS 0.5 uA max @ 50 V: bounds everything returned through it while OFF -- the
    # LTC4412HV's supply (its GND and CTL) and the PACK_F bleed.
    "power_gate": 0.5,
    # Returned through power_gate: counted there, not twice.
    "ideal_diode": 0.0,
    # SW1 open with the bank on one side: 8.4 V across 100 Mohm min insulation.
    "sw1": V_PACK_MAX / 100e6 * 1e6,
}

OFF_DRAIN_LIMIT_UA = 20.0


def off_drain_ua() -> float:
    return sum(OFF_DRAIN_UA.values())


if __name__ == "__main__":  # a readable dump of the whole budget
    print(f"design load        {design_load_a()*1e3:.3f} mA (sum {sum(LOAD_MA.values()):.3f} mA)")
    print(f"V_min_LDO          {v_min_ldo():.4f} V (LP2951 dropout {lp2951_dropout_v(design_load_a())*1e3:.0f} mV "
          f"{LP2951_DROPOUT_BASIS}; up to +{lp2951_dropout_margin_v('25C')*1e3:.0f} mV at 25 C, "
          f"+{lp2951_dropout_margin_v('-40-125C')*1e3:.0f} mV over -40..125 C)")
    print(f"gauge thresholds   {', '.join(f'{v:.4f}' for v in gauge_thresholds_v())} V")
    print(f"required bank C    {required_bank_c_f():.4f} F; end-of-life {bank_c_end_of_life_f():.4f} F")
    print(f"inrush peak        {inrush_peak_a():.3f} A; drop {inrush_drop_v()*1e3:.1f} mV")
    print(f"OFF drain          {off_drain_ua():.3f} uA")
    print(f"marker             {mark_v()*1e3:.2f} mV")
    print(f"rail-fail trip     {rail_fail_trip_v('min'):.4f} / {rail_fail_trip_v('nom'):.4f} / "
          f"{rail_fail_trip_v('max'):.4f} V; floor {rail_fail_trip_floor_v():.4f} V, ceiling {v_min_ldo():.4f} V; "
          f"late by <= {rail_fail_late_s():.2f} s")
    print(f"pack present       rise {PACK_PRESENT_RISE_V:.4f} V (at +5V5 min "
          f"{pack_present_rise_v(V5V5_MIN):.4f}), fall {PACK_PRESENT_FALL_V:.4f} V; "
          f"PACK_F fall {pack_f_fall_time_s()*1e3:.1f} ms")
    for a in (0.1, 1.0, T_ABSENCE_SWAP_S):
        print(f"hold after {a:4.1f} s  {t_hold_s('min', a):.3f} / {t_hold_s('nom', a):.3f} / "
              f"{t_hold_s('max', a):.3f} s")
