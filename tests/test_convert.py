import math

import pytest

from wl_xshook.convert import (
    ISOTROPY_UNCERTAINTY,
    Calibration,
    device_live,
    saturated,
    volts_to_g,
)


def test_pedestal_reads_zero_g():
    assert volts_to_g(0.250) == pytest.approx(0.0)


def test_full_scale_reads_full_scale_g():
    assert volts_to_g(5.000) == pytest.approx(1.0)


def test_midpoint_is_linear():
    assert volts_to_g(2.625) == pytest.approx(0.5)


def test_spin_calibration_point_under_reads_by_the_combiner_band():
    # Spinning about a horizontal axis puts the per-axis RMS vector on the combiner's
    # TWO-AXIS corner. Spec 4.4 places the error band's bottom at 0.929 -- but that is
    # the SINGLE-axis corner, and the two are not the same number once the ideal
    # coefficients are realized in E96 resistors. For the shipped Ra=100k/Rb=140k the
    # two-axis corner is 0.9306 (corrected 2026-08-15; 0.929 is a+b, which the gain trim
    # holds fixed by construction -- see gen_shook_detector.py's calibration annotation
    # for the full derivation). So a true 1.000 g vector RMS reads 4.670 V, and inverting
    # that with the nominal (isotropic) constant recovers 0.9306 g, not 1.000 g.
    # Expected, not a bug.
    assert volts_to_g(4.670) == pytest.approx(0.9306, abs=1e-3)


def test_quarter_g_range_scales():
    cal = Calibration(full_scale_g=0.25)
    assert volts_to_g(5.000, cal) == pytest.approx(0.25)
    assert volts_to_g(0.250, cal) == pytest.approx(0.0)


def test_below_pedestal_is_not_a_measurement():
    # 0 V means the device was off, unplugged, flat or broken (spec 9).
    assert math.isnan(volts_to_g(0.0))
    assert math.isnan(volts_to_g(0.10))


def test_device_live_discriminates_pedestal_from_zero():
    assert device_live(0.250) is True
    assert device_live(1.000) is True
    assert device_live(0.0) is False


def test_device_live_margin_tolerates_noise_below_the_pedestal():
    # A live device sitting exactly at the pedestal will dither below it.
    assert device_live(0.235) is True
    assert device_live(0.150) is False


def test_noise_just_below_the_pedestal_clamps_to_zero_g_rather_than_going_negative():
    """The margin band [pedestal - margin, pedestal) through the PUBLIC function.

    `volts_to_g()` treats this band asymmetrically on purpose: it is above the NaN
    threshold (the device is alive) but below the pedestal (the reading would be negative),
    so it clamps to exactly 0.0 g rather than returning either NaN or a negative
    acceleration. Negative RMS is not a physical quantity, and NaN here would discard a
    perfectly good "device is alive and completely still" sample.

    This band was previously untested through `volts_to_g()`. The one test that used 0.235
    -- directly above -- calls `device_live()`, which is a different function performing a
    different comparison; it happens to share the constant, which is exactly what made the
    gap easy to miss on a read-through. The `max(0.0, ...)` clamp could have been deleted
    and the whole suite would still have passed.
    """
    assert volts_to_g(0.235) == 0.0
    assert volts_to_g(0.200) == 0.0          # the exact NaN boundary, inclusive side
    assert not math.isnan(volts_to_g(0.235))  # alive, not discarded
    assert math.isnan(volts_to_g(0.199))      # just past it, genuinely not a measurement


def test_saturated_flags_full_scale():
    assert saturated(5.000) is True
    assert saturated(4.999) is False


def test_sequences_map_elementwise():
    out = volts_to_g([0.250, 2.625, 5.000])
    assert out == pytest.approx([0.0, 0.5, 1.0])


def test_isotropy_uncertainty_is_published():
    assert ISOTROPY_UNCERTAINTY == pytest.approx(0.074)
