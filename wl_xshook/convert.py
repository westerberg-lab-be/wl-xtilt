"""Convert a recorded wl-xshook voltage back into acceleration.

The device emits `Vout = pedestal + span * f * (a_rms / FS)`, where `a_rms` is the
true vector RMS over the averaging window and `f` is the combiner's normalised
response -- nominally 1.0, ranging 0.929 to 1.077 with shake direction (spec 4.4).
Direction is unknown at analysis time, so this module inverts with `f = 1.0` and
publishes the resulting uncertainty as ISOTROPY_UNCERTAINTY.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, overload

#: Direction-dependent uncertainty of the analog L2 approximation (spec 4.4).
ISOTROPY_UNCERTAINTY = 0.074


@dataclass(frozen=True)
class Calibration:
    """Per-unit constants, from the Task 14 acceptance record."""

    pedestal_v: float = 0.250
    full_scale_v: float = 5.000
    full_scale_g: float = 1.0

    @property
    def span_v(self) -> float:
        return self.full_scale_v - self.pedestal_v


DEFAULT = Calibration()


def _one(volts: float, cal: Calibration, live_margin_v: float) -> float:
    if volts < cal.pedestal_v - live_margin_v:
        return math.nan
    return max(0.0, volts - cal.pedestal_v) / cal.span_v * cal.full_scale_g


@overload
def volts_to_g(volts: float, cal: Calibration = ..., *, live_margin_v: float = ...) -> float: ...
@overload
def volts_to_g(
    volts: Iterable[float], cal: Calibration = ..., *, live_margin_v: float = ...
) -> list[float]: ...


def volts_to_g(volts, cal: Calibration = DEFAULT, *, live_margin_v: float = 0.05):
    """Acceleration in g RMS, or NaN where the device was not alive.

    Accepts a scalar or any iterable of floats.
    """
    if isinstance(volts, (int, float)):
        return _one(float(volts), cal, live_margin_v)
    return [_one(float(v), cal, live_margin_v) for v in volts]


def device_live(volts: float, cal: Calibration = DEFAULT, *, margin_v: float = 0.05) -> bool:
    """False where the recorded voltage is too low to have come from a live device.

    A device switched off, unplugged, flat or broken emits 0 V, which is otherwise
    indistinguishable from perfect stillness. The pedestal is what separates them
    (spec 3, spec 9). This is a post-hoc check -- nothing detects it in real time.
    """
    return float(volts) >= cal.pedestal_v - margin_v


def saturated(volts: float, cal: Calibration = DEFAULT) -> bool:
    """True where the output has hit full scale and the real motion was larger."""
    return float(volts) >= cal.full_scale_v
