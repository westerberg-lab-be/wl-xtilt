"""Contract tests for wl_xshook/geometry.py -- the shared board/enclosure coordinate
module (Task 10 Step 1). See that module's own docstring for why this coupling exists:
a captive-bolt boss in Task 12's 3D-printed enclosure has to land directly under the
ADXL354 so the mechanical load path (chair -> bolt -> bushing -> resin -> PCB -> sensor)
stays short and stiff despite the shell itself being low-modulus resin, not die-cast
aluminium (spec Sec.7.2). These tests are what makes that invariant loud instead of
silent -- see each test's own docstring for exactly what it protects against.
"""
from wl_xshook.geometry import ACC_XY_MM, BOARD_OUTLINE_MM, BOLT_XY_MM


def test_a_bolt_lands_directly_under_the_accelerometer():
    # Spec 7.2: this is what makes a resin enclosure acceptable. If it ever stops
    # being true, the rigid-coupling argument collapses silently.
    assert ACC_XY_MM in BOLT_XY_MM


def test_every_bolt_is_inside_the_board():
    w, h = BOARD_OUTLINE_MM
    for x, y in BOLT_XY_MM:
        assert 0 < x < w, f"bolt x={x} outside board width {w}"
        assert 0 < y < h, f"bolt y={y} outside board height {h}"


def test_bolts_are_distinct():
    assert len(set(BOLT_XY_MM)) == len(BOLT_XY_MM)
