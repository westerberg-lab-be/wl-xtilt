"""The NP-F power budget (spec 2026-12-06 §4.2, §4.3, §5, §6), checked as numbers.

Every figure these tests exercise is derived in `hardware/gen/npf_budget.py` from a cited
datasheet value or from the repository's own existing budget -- nothing here is measured.
"""
import pytest

from hardware.gen import npf_budget as B


def test_gauge_thresholds_are_twice_todays_per_cell_thresholds():
    per_cell_today = [3.0 * 100 / (100 + r) / (100 / 401) for r in (243, 226, 210)]
    for got, cell in zip(B.gauge_thresholds_v(), per_cell_today):
        assert abs(got - 2 * cell) / (2 * cell) < 0.01


def test_v_min_ldo_is_built_on_the_existing_headroom_budget():
    # +5V5 max 5.509 V (34.0k since 2026-12-12; 5.609 V at 34.8k) + Fig. 6-12's typical 200 mV
    # + SW1's 0.5 mV.
    assert B.v_min_ldo() == pytest.approx(5.7095, abs=0.0005)


def test_the_rail_window_is_the_netlists_own_divider_and_a_nominal_board_is_inside_5v5():
    """2026-12-12: the LTC1966's operating maximum is 5.5 V. The window in npf_budget is
    Vref (1.192-1.252 V) times the gain of the feedback divider actually in the netlist, and a
    nominal board (Vref 1.235 V) sits below 5.5 V. The resistors' 1 % is NOT in the window;
    with it stacked on top an extreme unit reaches ~5.60 V, which is asserted so nobody reads
    the window as a guarantee."""
    from hardware.spice.run import Design, LP2951_VREF

    d = Design.load()
    hi, lo = d.value_between("+5V5", "LDO_FB"), d.value_between("LDO_FB", "AGND")
    gain = 1 + hi / lo
    assert B.V5V5_MIN == pytest.approx(1.192 * gain, abs=0.001)
    assert B.V5V5_MAX == pytest.approx(1.252 * gain, abs=0.001)
    assert LP2951_VREF * gain < 5.5
    assert LP2951_VREF * (1 + 34.8e3 / lo) > 5.5          # the value this replaced
    assert 1.252 * (1 + hi * 1.01 / (lo * 0.99)) == pytest.approx(5.595, abs=0.002)


def test_lp2951_dropout_at_the_design_load_is_figure_6_12s_typical():
    """Fab-prep Task 9b. SNVS764R Fig. 6-12 (TJ 25 C, a typical curve) reads ~200 mV at 10 mA.
    The R*I interpolation between the tabulated maxima that this replaced gave 117 mV there,
    below even the typical curve, so it was never a worst case. The curve is anchored on the
    electrical table's own typicals at its two tabulated currents, and rises with current."""
    assert B.LP2951_DROPOUT_BASIS == "typical"
    assert B.lp2951_dropout_v(0.010) == pytest.approx(0.200, abs=0.005)
    assert B.lp2951_dropout_v(100e-6) == pytest.approx(0.050, abs=1e-9)
    assert B.lp2951_dropout_v(0.100) == pytest.approx(0.380, abs=1e-9)
    curve = [B.lp2951_dropout_v(1e-4 * 10 ** (k / 10)) for k in range(31)]
    assert curve == sorted(curve)


def test_lp2951_worst_case_margin_above_the_typical_is_stated():
    """No maximum is tabulated at 10 mA. Dropout rises with load current (Fig. 6-12), so the
    100 mA maxima bound it from above: 450 mV at 25 C and 600 mV over -40..125 C (SNVS764R
    §6.6), i.e. at most 250 mV / 400 mV above the typical the budget uses."""
    assert B.lp2951_dropout_margin_v("25C") == pytest.approx(0.250, abs=0.005)
    assert B.lp2951_dropout_margin_v("-40-125C") == pytest.approx(0.400, abs=0.005)
    with pytest.raises(ValueError):
        B.lp2951_dropout_margin_v("0-70C")


def test_vbat_sense_divider_is_ten_times_stiffer_at_the_same_ratio():
    """Owner, 2026-12-07: "10x lower divider" (fab-prep Task 9b). 698k/100k becomes
    69.8k/10.0k, both E96, so the 7.98 ratio and every gauge threshold are unchanged; the
    load table carries the divider's larger draw from VBAT."""
    assert (B.VBAT_SENSE_R_HI, B.VBAT_SENSE_R_LO) == (69.8e3, 10.0e3)
    assert (B.VBAT_SENSE_R_HI + B.VBAT_SENSE_R_LO) / B.VBAT_SENSE_R_LO == pytest.approx(7.98)
    drawn = [v for k, v in B.LOAD_MA.items() if "VBAT_SENSE" in k]
    assert drawn == [pytest.approx(B.V_PACK_MAX / 79.8e3 * 1e3)]


def _cue_with(n: int, span: str, i_plus: float, i_minus_own: float, i_minus_other: float) -> float:
    """GAUGE1's trip for one explicit set of input currents, from the bias-free trip plus each
    current times its divider's Thevenin resistance (both dividers at the trip-lowering end
    of 1 %), referred to VBAT."""
    t = B.GAUGE_R_TOL
    th, tl = B.GAUGE_LADDER_R_HI[0] * (1 + t), B.GAUGE_LADDER_R_LO * (1 - t)
    sh, sl = B.VBAT_SENSE_R_HI * (1 - t), B.VBAT_SENSE_R_LO * (1 + t)
    shift = i_plus * th * tl / (th + tl) - (i_minus_own + (n - 1) * i_minus_other) * sh * sl / (sh + sl)
    return B.gauge1_cue_min_v(n, span, bias=False) + shift * (sh + sl) / sl


@pytest.mark.parametrize("span", ["25C", "0-70C"])
@pytest.mark.parametrize("n", [1, 3])
def test_the_cue_takes_the_worst_admissible_input_currents(span, n):
    """Fab-prep Task 9b. Each input sources 0..IIB max; GAUGE1's own pair differ by at most
    IIO max; the other channels' IN- are free. Searched over a grid, nothing admissible trips
    lower than gauge1_cue_min_v(), and the grid's lowest point comes within 0.1 mV of it.
    (With 69.8k/10.0k the worst case is GAUGE1's IN+ at zero, not at IIB - IIO: the tap's
    Thevenin is now the larger of the two.)"""
    iib, iio = B.LM339_IIB_MAX_A[span], B.LM339_IIO_MAX_A[span]
    steps = [iib * k / 40 for k in range(41)]
    grid = min(_cue_with(n, span, ip, im, iib) for ip in steps for im in steps if abs(ip - im) <= iio + 1e-15)
    got = B.gauge1_cue_min_v(n, span)
    assert got <= grid + 1e-9
    assert grid - got < 1e-4


def test_every_input_on_vbat_sense_lowers_the_cue():
    for span in ("25C", "0-70C"):
        assert B.gauge1_cue_min_v(3, span) < B.gauge1_cue_min_v(1, span) < B.gauge1_cue_min_v(1, span, bias=False)
    for bad in (0, -1, 1.5, "0-70C"):
        with pytest.raises((ValueError, TypeError)):
            B.gauge1_cue_min_v(bad)


def test_design_load_is_at_least_the_specs_ten_milliamps():
    assert B.design_load_a() >= 0.010


def test_bank_holds_fifteen_seconds_from_the_swap_cue_at_end_of_life():
    assert B.bank_c_end_of_life_f() >= B.required_bank_c_f()


def test_off_state_drain_is_within_twenty_microamps():
    assert B.off_drain_ua() <= 20.0


def test_marker_level_is_an_eighth_of_a_volt():
    assert abs(B.mark_v() - 0.125) <= 0.005   # divider alone; ±25 mV is the BNC budget


def test_pack_present_thresholds_have_hysteresis_and_clear_a_low_pack():
    assert B.PACK_PRESENT_FALL_V < B.PACK_PRESENT_RISE_V <= 5.5
    assert B.PACK_PRESENT_FALL_V >= 4.0


def test_hold_time_stays_inside_its_window_at_every_corner():
    assert B.t_hold_s("min") >= 1.5 and B.t_hold_s("max") <= 3.0
    assert abs(B.t_hold_s("nom") - 2.0) <= 0.2


def test_every_new_ic_is_certified_non_switching():
    ics = {"ideal_diode", "marker_comparator", "marker_switch", "rail_fail_comparator"}
    for role in ics & B.PARTS.keys():
        assert B.PARTS[role].mpn in B.NON_SWITCHING


def test_every_part_carries_a_datasheet_citation():
    for p in B.PARTS.values():
        assert p.mpn and p.manufacturer and p.datasheet


def test_hold_window_holds_for_a_deliberate_swap_of_one_second_or_more():
    for absence in (1.0, 15.0):
        assert B.t_hold_s("min", absence_s=absence) >= 1.5
        assert B.t_hold_s("max", absence_s=absence) <= 3.0


def test_hold_after_a_short_knock_out_is_still_at_least_a_second():
    assert B.t_hold_s("min", absence_s=0.1) >= 1.0


def test_the_knock_out_hold_is_at_least_a_second_from_seventy_milliseconds_up():
    """Ruling (2026-12-06, plan Task 1): a knock-out shorter than a deliberate swap may hold
    less than 1.5 s but at least 1.0 s. Detection-edge exception: an absence that only just
    outlasts the PACK_F fall (~60 ms) leaves HOLD barely set, so its worst-case hold runs from
    0 s at the edge. The edge is computed, not assumed: it must lie between the detection
    delay and 70 ms, and from 70 ms to a full 15 s swap the worst case holds >= 1.0 s (and in
    fact >= 1.5 s)."""
    edge = B.knockout_hold_edge_s(1.0)
    assert B.pack_f_fall_time_s() < edge < 0.070
    assert B.t_hold_s("min", absence_s=edge - 1e-4) < 1.0 <= B.t_hold_s("min", absence_s=edge)
    assert B.knockout_hold_edge_s(1.5) < 0.070
    absences = [ms / 1000 for ms in range(70, 1000, 5)] + [1.0, 2.0, 5.0, 10.0, 15.0]
    for a in absences:
        assert B.t_hold_s("min", absence_s=a) >= 1.5


def test_nominal_hold_after_a_fifteen_second_swap_is_two_seconds():
    assert abs(B.t_hold_s("nom", absence_s=15.0) - 2.0) <= 0.2


def test_the_gnd_clamp_keeps_ltc4412_gate_inside_its_absolute_maximum():
    """SW1 OFF: GATE sits at PACK_ID and the controller's GND is clamped one Schottky drop
    above it, so GATE - GND >= -VF. 4412hvfs: GATE -0.3 V min, referenced to GND. At 25 C
    (the datasheet tabulates no cold VF maximum)."""
    assert B.gnd_clamp_current_max_a() >= B.V_PACK_MAX / B.PACK_BLEED_R
    assert -B.gnd_clamp_vf_max_v() > B.LTC4412_GATE_MIN_V


def test_the_rail_failure_trip_sits_between_the_regulation_floor_and_the_swap_cue():
    """Task 5 ruling C1: TILT_OUT reads dead within 2 s of +5V5 leaving regulation; the
    worst-case high trip stays below v_min_ldo() (so a 15 s swap on an end-of-life bank never
    trips it).

    Since 2026-12-12 (+5V5 from 34.0k) the earliest unit's +5V5 leaves its 5.245 V floor at
    VBAT 5.4455 V at the 10 mA design load, 91 mV below the lowest trip (5.537 V), so the
    override acts first. At 34.8k the floor was 5.5405 V, 4 mV above that trip (fab-prep Task
    9b). Above ~32 mA the larger dropout still lifts the floor past the trip;
    rail_fail_late_s() is how long the override then lags, at the slowest droop (a new bank at
    +30 %), searched over 0.1-100 mA. That -- not trip > floor -- is what C1 requires."""
    assert B.rail_fail_trip_v("min") > B.rail_fail_trip_floor_v()     # at the design load
    assert B.rail_fail_trip_v("min") < B.rail_fail_trip_floor_v(0.050)  # not at every load
    assert 0.0 < B.rail_fail_late_s() <= 2.0
    assert B.rail_fail_trip_v("max") < B.v_min_ldo()
    assert B.rail_fail_trip_v("min") < B.rail_fail_trip_v("nom") < B.rail_fail_trip_v("max")
    assert "TLV7041DBVR" in B.NON_SWITCHING


def test_the_rail_failure_divider_does_not_draw_from_the_pack_while_off():
    """It hangs on VBAT, downstream of SW1: it is a load while ON, never OFF drain."""
    assert "rail_fail_comparator" not in B.OFF_DRAIN_UA
    assert B.design_load_a() >= 10e-3


def test_the_gnd_sw_snubber_discharge_stays_inside_the_bss138_rating():
    """Task 5 ruling C4: the BSS138 dumps the snubber cap when SW1 closes."""
    assert B.gnd_sw_snub_peak_a() <= B.BSS138_ID_MAX_A
