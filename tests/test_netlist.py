"""Netlist contract tests for hardware/tilt/tilt.kicad_sch (Task 8).

ERC (`kicad-cli sch erc`) proves the schematic is well-formed. It does NOT prove the
schematic is correct -- a sheet can be ERC-clean and still not implement the spec. These
assertions are what catch that: they read the exported netlist and check that the specific
nets/nodes the design spec requires actually exist and are wired the way the spec demands.

FIX ROUND 1 (2026-08-15) -- task-8-brief.md's own Step 3b, added after a review found three
Important gaps, all in the ORIGINAL brief's own scoping, not the first implementer's
execution: (a) 10 of 28 contract nets -- the whole indicators sheet plus most of power --
had no assertion of any kind (see CONTRACT_NETS below); (b) nothing checked that the three
accelerometer axis chains stay disjoint end to end -- existence alone cannot tell "wired
right" from "two axes silently sharing one source, a third never measured" (see
test_axis_chains_are_disjoint_and_complete() below); (c) `_require_netlist()` used to skip
identically whether kicad-cli was missing or someone just forgot to export -- on a fresh
clone that is every test in this file reporting "skipped", pytest exiting 0, and a run that
checked nothing looking green (see `_ensure_netlist()` below, its replacement). Full
reasoning for all three lives in task-8-report.md's fix-round-1 entry.

FIX ROUND 2 (2026-08-15) -- a re-review of round 1's own fix (c) found that
`_ensure_netlist()` set its memoization flag True the moment an export was ATTEMPTED,
before its exit code was ever checked. A first test hitting a broken export still raised
correctly, but a SECOND test in the same pytest process found the flag already set, skipped
the retry, and fell through to `assert NETLIST.exists()` -- which a stale `.net` already on
disk (gitignored, never cleaned between runs) would satisfy, passing silently against a
known-broken export. Fixed by memoizing SUCCESS, not ATTEMPT: the flag is now set only after
`result.returncode == 0` is confirmed, and a genuine failure is cached and re-raised on every
later call in the same process instead of being able to fall through. Full reasoning in
task-8-report.md's fix-round-2 entry.

Regenerate the netlist this file reads via:
    kicad-cli sch export netlist --format kicadsexpr \\
        -o hardware/tilt/tilt.net hardware/tilt/tilt.kicad_sch

...though you should not normally need to run that yourself: `_ensure_netlist()` below does
it automatically whenever kicad-cli is installed. It stays a manual step only on a machine
with no kicad-cli at all, where every test in this file skips instead of running.
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen.check_tilt_netlist import (  # noqa: E402
    _NODE_RE,
    parse_component_fields,
    parse_component_values,
    parse_netlist,
)

NETLIST = REPO_ROOT / "hardware/tilt/tilt.net"
TILT_SCH = REPO_ROOT / "hardware/tilt/tilt.kicad_sch"
KICAD_CLI = shutil.which("kicad-cli")

_exported_this_session = False  # True ONLY once an export has SUCCEEDED this session --
# see _ensure_netlist()'s own docstring, "FIX ROUND 2", for why a merely-ATTEMPTED export
# must never set this.
_export_failure = None  # str, once an attempted export fails this session; re-raised on
# every later call so a broken export cannot be silently skipped past (see "FIX ROUND 2").
# Both flags are process-lifetime, not per-test, memoization -- see _ensure_netlist()'s own
# docstring for why.


def _ensure_netlist() -> None:
    """Fix (c): make hardware/tilt/tilt.net exist and reflect the CURRENT
    tilt.kicad_sch before any test reads it. Replaces the old `_require_netlist()`, which
    skipped identically whether kicad-cli was missing or someone just forgot the export
    step -- indistinguishable in a pytest summary, and indistinguishable from a run that
    actually checked something once every test in the file is skipping (module docstring,
    "FIX ROUND 1").

    Two genuinely different cases, deliberately handled differently:

    - kicad-cli not installed (`shutil.which` found nothing): skip. There is nothing this
      suite can do about that on this machine, and pytest's own summary line distinguishes
      "skipped" from "passed" (confirmed directly -- see task-8-report.md's own "Skip-not-
      vacuous-pass" section from the original round) -- so a CI consumer checking for
      "passed" in the output is not fooled the way a bare `exit 0` would fool it.
    - kicad-cli IS installed: export automatically, rather than skip OR fail-with-
      instructions (the brief's other offered option). Chosen because kicad-cli being
      present is exactly the condition under which this function CAN just do the export
      itself -- failing instead would only move the human-memory dependency one step
      later (from "remember to export" to "remember to read the failure message and go
      export"), not remove it. ALWAYS re-exports rather than trusting a file that merely
      happens to already exist: a stale .net left over from before the last schematic edit
      would make every test below quietly pass against yesterday's wiring -- the same
      false-green shape as skipping, just relocated from "missing" to "stale", and no
      better. Exported once per pytest PROCESS, not once per test (`_exported_this_session`
      module flag) purely so nine-odd tests don't each pay a fresh kicad-cli invocation;
      correctness does not depend on that granularity, since the schematic is not being
      edited while pytest is running.

    FIX ROUND 2 (2026-08-15): `_exported_this_session` used to be set True the moment an
    export was ATTEMPTED, before its exit code was even checked -- so a first call whose
    export genuinely failed would correctly raise, but a SECOND call in the same pytest
    process saw the flag already True, skipped the retry entirely, and fell through
    straight to `assert NETLIST.exists()`, which a stale `.net` already on disk (gitignored,
    never cleaned between runs -- see module docstring) would satisfy. Every test after the
    first would then quietly pass against yesterday's wiring -- exactly the false-green
    shape this function's own "ALWAYS re-exports" reasoning above was written to prevent,
    reintroduced one layer down by memoizing the ATTEMPT instead of the SUCCESS.

    Fixed by two changes, both required together: `_exported_this_session` is now set True
    only AFTER `result.returncode == 0` is confirmed, never before; and a failed attempt is
    recorded in `_export_failure` and re-raised verbatim on every later call in the same
    process, so a second (or ninth) test cannot silently skip past a known-broken export by
    finding the memoization flag already set. Re-raising the cached failure, rather than
    simply leaving the flag False and letting every remaining call retry the subprocess,
    also preserves this function's own "once per pytest PROCESS" performance intent on the
    failure path, not just the success path -- a broken schematic now costs one kicad-cli
    invocation across the whole suite, not up to nine. Reproduced first (isolated scratch
    paths, a stale fixture, a genuinely-broken export, two tests in one pytest process --
    exactly what round 1's own verification never exercised), then fixed, then re-verified;
    full evidence in task-8-report.md's fix-round-2 entry.
    """
    global _exported_this_session, _export_failure
    if KICAD_CLI is None:
        pytest.skip("kicad-cli not installed; cannot export or verify the netlist")
    if _export_failure is not None:
        # A prior call THIS SESSION already tried and genuinely failed. Re-raise the same
        # verdict rather than either falling through as if nothing happened (the round-2
        # bug) or re-running a possibly-slow subprocess for every remaining test -- the
        # schematic is not being edited mid-run (see above), so a retry cannot discover a
        # different outcome.
        raise AssertionError(_export_failure)
    if not _exported_this_session:
        # Export beside the real file, then swap it in whole: under `pytest -n` every worker
        # exports, and writing in place let one worker read another's half-written netlist.
        fresh = NETLIST.with_name(f"tilt-{os.getpid()}.net")
        result = subprocess.run(
            [
                KICAD_CLI, "sch", "export", "netlist", "--format", "kicadsexpr",
                "-o", str(fresh), str(TILT_SCH),
            ],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            os.replace(fresh, NETLIST)
        else:
            fresh.unlink(missing_ok=True)
        if result.returncode != 0:
            _export_failure = (
                f"kicad-cli is installed but exporting the netlist failed (exit "
                f"{result.returncode}) -- a real problem, not a reason to skip:\n"
                f"stdout: {result.stdout}\nstderr: {result.stderr}"
            )
            raise AssertionError(_export_failure)
        _exported_this_session = True  # only ever set True once success is confirmed
    assert NETLIST.exists(), (
        f"kicad-cli reported a successful netlist export earlier this session (this call "
        f"or an earlier one this process -- see _exported_this_session), but {NETLIST} "
        f"still does not exist -- investigate before trusting any test in this file"
    )


def nets() -> set[str]:
    _ensure_netlist()
    text = NETLIST.read_text()
    # KiCad 10.0.5 pretty-prints the netlist across multiple lines -- the net blocks
    # are NOT the single-line `(net (code "1") (name "FOO"))` form older tooling wrote.
    # \s+ rather than literal spaces is what makes this match both. Verified against a
    # real `kicad-cli sch export netlist --format kicadsexpr` run on 10.0.5: the literal
    # -space pattern finds ZERO nets on a file containing 25 of them.
    found = set(re.findall(r'\(net\s+\(code\s+"\d+"\)\s+\(name\s+"([^"]+)"\)', text))
    assert found, (
        "parsed zero nets from a netlist that exists -- the export format has changed "
        "again. Fix this regex, do not weaken the assertions below."
    )
    return found


def test_all_three_axes_survive_the_whole_chain():
    present = nets()
    for axis in ("X", "Y", "Z"):
        assert f"ACC_{axis}" in present, f"axis {axis} missing at the sensor"
        assert f"HP_{axis}" in present, f"axis {axis} missing after the high-pass"
        assert f"RMS_{axis}" in present, f"axis {axis} missing after the RMS converter"


def test_combiner_consumes_both_a_max_and_a_sum():
    # A plain sum is an L1 norm, direction-dependent by 1.73:1 (spec 4.4). The max
    # node existing is what proves the L2 approximation was actually built.
    present = nets()
    assert "MAXV" in present
    assert "SUMV" in present
    assert "COMB" in present


def test_output_chain_is_filtered_before_it_leaves():
    present = nets()
    assert "OUT_SUM" in present
    assert "OUT_FILT" in present, "output must pass the ~10 Hz filter, not bypass it"
    assert "TILT_OUT" in present


def test_shield_bond_pad_exists_and_is_the_only_one():
    # Spec Sec.4.1: the copper-foil liner gets ONE defined tie point, co-located with
    # the BNC shell bond. Two tie points recreate the loop inside the box that the
    # single-point bond exists to prevent (spec Sec.7.4, Sec.2.2).
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    tie_points = [ref for ref, m in pads.items()
                  if ref.startswith("TP") and "AGND" in m.values()]
    assert len(tie_points) == 1, (
        f"expected exactly one AGND shield tie point, found {tie_points}. "
        "A second one is a ground loop, not a redundancy."
    )


def test_accelerometer_runs_from_the_precision_reference_not_the_rail():
    # Sensitivity is ratiometric to supply; on a rail it would track state of charge
    # (spec Sec.4.1; see the "SUPPLY" annotation on frontend.kicad_sch). Net-name
    # membership alone (`"+3V0REF" in nets()`) would pass even if +3V0REF existed
    # somewhere unrelated to the sensor -- it does not prove the ACCELEROMETER is the
    # thing actually landed on it. This walks the parsed netlist to the ADXL354's own
    # component (identified by its Value, "ADXL354C" -- not a hardcoded reference
    # designator, since ref_start seeding from sibling sheets makes the exact "U#"
    # assigned to it a moving target across regenerations) and checks its three
    # supply-domain pads by pin NUMBER (VSUPPLY=11, VDDIO=5, STBY=7 -- from
    # hardware/gen/gen_wl_xtilt_lib.py's ADXL354_LEFT/ADXL354_RIGHT pin table) land on
    # +3V0REF specifically, not just that the net exists somewhere in the design.
    _ensure_netlist()
    values = parse_component_values(NETLIST)
    adxl_refs = [ref for ref, value in values.items() if value == "ADXL354C"]
    assert len(adxl_refs) == 1, (
        f"expected exactly one ADXL354C component in the netlist, found {adxl_refs}"
    )
    adxl_ref = adxl_refs[0]

    pads = parse_netlist(NETLIST)[adxl_ref]
    supply_pins = {"11": "VSUPPLY", "5": "VDDIO", "7": "STBY"}
    for pin, pin_name in supply_pins.items():
        assert pads.get(pin) == "+3V0REF", (
            f"{adxl_ref} pin {pin} ({pin_name}) is on {pads.get(pin)!r}, not '+3V0REF' -- "
            f"the accelerometer's sensitivity would track battery state of charge instead "
            f"of holding steady across a session"
        )


def test_each_sensor_supply_pin_carries_figure_58s_capacitor_pair():
    """ADXL354 data sheet Rev. B, p. 22, Figure 58 "ADXL354 Application Circuit" (read
    2026-12-06 from a local copy not kept in the repo): 0.1 uF in parallel with 1 uF from each
    of VSUPPLY, V1P8ANA, V1P8DIG and VDDIO to ground. Owner decision 2026-12-07 (fab-prep
    Task 8c): match it exactly. Until then each supply NET carried one 0.1 uF.

    V1P8ANA and V1P8DIG are the internal LDOs' outputs, nets of their own, so each carries
    exactly the pair. VSUPPLY and VDDIO share +3V0REF with the reference's other loads; there
    the frontend sheet's own +3V0REF capacitors are the two pairs plus one 0.1 uF per MCP6004
    package on the sheet (its supply bypass). Which pair stands at which pin is geometry:
    tests/test_placement.py::test_each_sensor_supply_pin_has_figure_58s_pair_beside_it.
    Parts by value, pin name and net, never by designator."""
    _ensure_netlist()
    values = parse_component_values(NETLIST)
    pads = parse_netlist(NETLIST)
    pinfn = _pin_functions()
    (adxl,) = [r for r, v in values.items() if v == "ADXL354C"]

    def net_of(name: str) -> str:
        (net,) = _pad_named(pads, pinfn, adxl, name)
        return net

    def caps_to_agnd(net: str, among=None) -> list[str]:
        return sorted(values[r] for r in _refs_on_net(pads, net, "C")
                      if (among is None or r in among) and _other_pad(pads, r, net) == "AGND")

    for name in ("V1P8ANA", "V1P8DIG"):
        assert caps_to_agnd(net_of(name)) == ["0.1uF", "1uF"], (
            f"{name} ({net_of(name)}) carries {caps_to_agnd(net_of(name))}, Figure 58 draws "
            "0.1 uF in parallel with 1 uF")
    assert net_of("VSUPPLY") == net_of("VDDIO") == "+3V0REF"
    frontend = _sheet_refs("/frontend/")
    opamps = [r for r in frontend if values[r].startswith("MCP6004")]
    assert len(opamps) == 1, f"MCP6004 packages on the frontend sheet: {opamps}"
    expected = sorted(["0.1uF"] * (2 + len(opamps)) + ["1uF"] * 2)
    assert caps_to_agnd("+3V0REF", frontend) == expected, (
        f"the frontend's +3V0REF capacitors are {caps_to_agnd('+3V0REF', frontend)}; Figure 58's "
        f"pairs at VSUPPLY and VDDIO plus the op-amp's bypass are {expected}")


def test_temperature_test_point_exists():
    # Spec 8.3's drift characterisation is the whole reason decision 2 is safe to defer.
    assert "ACC_TEMP" in nets()


def test_no_digital_or_mcu_nets_crept_in():
    # Global constraint: no MCU, no firmware, no digital output.
    forbidden = {"SCL", "SDA", "SWDIO", "SWCLK", "MISO", "MOSI", "SCK", "UART_TX", "UART_RX"}
    assert not (forbidden & nets())


# ---------------------------------------------------------------------------------------
# Fix (a): every contract net, not just the 18 the original test set touched by name.
# ---------------------------------------------------------------------------------------
# Sourced from each sheet generator's OWN CONTRACT_NETS list (hardware/gen/gen_tilt_
# power.py, gen_tilt_frontend.py, gen_tilt_detector.py, gen_tilt_indicators.py) --
# cross-checked directly against that source, not trusted from the brief's own prose
# (task-8-brief.md's own instruction: "verify that list against the four generators
# before trusting it -- if a name here disagrees with what a sheet actually builds, say
# so rather than making the test match a name I gave you").
#
# One net named in the brief's own "full contract, by sheet" list does NOT appear below:
# VBUS_CHG, listed there under "power". Checked directly against gen_tilt_power.py:
# VBUS_CHG is a real net (Q1's drain -- the switched supply feeding the charger's own VIN
# pin, see that file's _place_charger()) but it is NOT part of the power sheet's own
# produced interface contract. gen_tilt_power.py's own CONTRACT_NETS asserts
# `len(...) == 8` and does not include it; VBUS_CHG never crosses a sheet boundary as a
# documented interface point the way the other 8 power nets do -- it stays local to
# power.kicad_sch, upstream and downstream of Q1 only. This also self-checks
# arithmetically: the brief's OWN "18 touched + 10 unguarded = 28 total" accounting (and
# its own list of the 10 unguarded names) only balances against the 8-net power contract,
# not a 9-net one with VBUS_CHG folded in -- the brief's summary and its own by-sheet list
# disagree with each other by exactly this one name, and the summary (28, matching every
# generator's own CONTRACT_NETS) is the one used here. Reported per this task's own
# instruction rather than silently resolved either direction.
CONTRACT_NETS = {
    # power (gen_tilt_power.py CONTRACT_NETS, 5). NP-F power (2026-12-06, plan Task 2)
    # removed VBUS, SW_CHG_INH, CHG_STAT and VBUS_DET with the USB charger, and added
    # PACK_SENSE, the pack-present divider tap the swap marker (Task 4) consumes.
    "VBAT", "+5V5", "+3V0REF", "AGND", "PACK_SENSE",
    # frontend (gen_tilt_frontend.py CONTRACT_NETS, 7)
    "ACC_X", "ACC_Y", "ACC_Z", "HP_X", "HP_Y", "HP_Z", "ACC_TEMP",
    # detector (gen_tilt_detector.py CONTRACT_NETS, 12). The swap marker (2026-12-06, plan
    # Task 4) added SWAP, MARK_V and BUF_IN.
    "RMS_X", "RMS_Y", "RMS_Z", "MAXV", "SUMV", "COMB", "OUT_SUM", "OUT_FILT", "TILT_OUT",
    "SWAP", "MARK_V", "BUF_IN",
    # indicators (gen_tilt_indicators.py CONTRACT_NETS, 4)
    "TEST_BTN", "GAUGE1", "GAUGE2", "GAUGE3",
}
assert len(CONTRACT_NETS) == 28


def test_every_contract_net_exists():
    """Fix (a). The original test set touched 18 of the then-28 contract nets by name and
    left the other 10 entirely unguarded: no test failed if any of them silently vanished
    from the design. Existence checks are cheap; this closes all of them at once (25 since
    the NP-F power change of 2026-12-06 removed four USB/charger nets and added PACK_SENSE; 28
    once the swap marker added SWAP, MARK_V and BUF_IN). See
    test_battery_gauge_nets_exist() below for why the indicators sheet specifically also
    gets its own, separately-named test rather than relying on this one alone.
    """
    present = nets()
    missing = CONTRACT_NETS - present
    assert not missing, f"contract nets missing from the exported netlist: {sorted(missing)}"


def test_battery_gauge_nets_exist():
    """Singled out from test_every_contract_net_exists() above because of what these four
    nets ARE, not merely to re-check them under a friendlier name. Spec decision 9
    declined a low-battery cutoff, so a cell that goes flat mid-session drops this board's
    own output to 0V, which a downstream comparator reads as stillness -- the task then
    runs ungated for the rest of the day with nothing else catching that failure in real
    time. gen_tilt_indicators.py:163-171 states plainly that this momentary gauge
    (TEST_BTN gates it; GAUGE1/2/3 are its three threshold LEDs) is the ONLY warning a
    session ever gets of that failure mode. A safety-relevant sheet with zero assertions
    of any kind was the single largest gap in the original test set -- this is that gap
    closed, named specifically enough that a future reader grepping test names finds it
    immediately, not just folded anonymously into a 28-item bulk check.
    """
    present = nets()
    for net in ("TEST_BTN", "GAUGE1", "GAUGE2", "GAUGE3"):
        assert net in present, f"{net} missing -- the battery gauge is not fully wired"


# ---------------------------------------------------------------------------------------
# Fix (b): the three axis chains are pairwise disjoint and cover all three axes.
# ---------------------------------------------------------------------------------------
# Sourced pin numbers, not guessed: ADXL354 XOUT/YOUT/ZOUT = pins 12/13/14
# (gen_tilt_frontend.py's own _place_sensor() u_map, cross-checked against
# gen_wl_xtilt_lib.py's ADXL354_LEFT/ADXL354_RIGHT pin table -- the same source the
# accelerometer test above already cites for VSUPPLY/VDDIO/STBY); LTC1966 VOUT = pin 5
# (gen_tilt_detector.py's own _place_rms_axis() u_map).
_ADXL354_AXIS_PINS = ("12", "13", "14")
_LTC1966_VOUT_PIN = "5"


def _refs_on_net(pads: dict, net: str, prefix: str) -> list[str]:
    """Every component reference starting with `prefix` (e.g. "C") that has at least one
    pad landing on `net`. Safe to scan the WHOLE parsed netlist rather than some local
    neighbourhood: net names are unique strings in a KiCad netlist, so two electrically
    unrelated components can never accidentally share one -- any ref this finds genuinely
    touches this exact net, wherever in the design it lives."""
    return [ref for ref, by_pad in pads.items() if ref.startswith(prefix) and net in by_pad.values()]


def _other_pad(pads: dict, ref: str, known_net: str) -> str:
    """For a 2-pin part `ref`, the net on whichever pad is NOT `known_net`. Asserts the
    part genuinely has exactly 2 pads first, rather than silently indexing past a part
    that turned out to have more or fewer -- that would itself be a surprise worth
    stopping on, not a case to paper over with a "first non-matching pad" guess."""
    by_pad = pads[ref]
    assert len(by_pad) == 2, f"{ref}: expected a 2-pin part, has pads {sorted(by_pad)}"
    others = [net for pad, net in by_pad.items() if net != known_net]
    assert len(others) == 1, f"{ref}: both pads land on {known_net!r}"
    return others[0]


def _walk_axis_chain(pads: dict, adxl_ref: str, sensor_pin: str) -> tuple[str, str, str]:
    """Walk ONE physical axis chain end to end, starting at one of the ADXL354's own
    three output pins, and return (acc_net, hp_net, rms_net) -- the three contract nets
    THIS SPECIFIC PHYSICAL CHAIN passes through. Ties each hop to the next via the SAME
    component reference, never by assuming a net-name suffix carries through, following
    gen_tilt_frontend.py's _place_axis_filter() topology (in_net --R_in--> filt_net
    --C1--> FA --R1--> out_net, with filt_net ALSO shunted to AGND by C_in -- Task 5,
    spec Sec.4.4/7.4's RF-susceptibility filter) and gen_tilt_detector.py's
    _place_rms_axis() (hp_net --Cc--> RMSIN --[same LTC1966, IN1 to VOUT]--> rms_net).
    This is the same "walk the real parts, don't trust the label" discipline
    task-8-brief.md cites from wl-sync's own check_mule_netlist.py::_walk_channel(),
    adapted to this board's actual topology rather than copied verbatim -- there is no
    74x541-style fixed pin-pairing invariant to check here, so the LTC1966's own
    IN1->VOUT relationship is instead asserted as a documented IC function, the same
    way this file's accelerometer test already trusts a sourced pin table rather than
    re-deriving one from first principles.

    Every `assert len(candidates) == 1` below IS the actual defect detector: 0 candidates
    means nothing downstream reads this net (an axis silently dropped); 2+ means something
    ELSE also reads it (two axes silently sharing one source). See
    test_axis_chain_duplication_is_caught() below for this observed firing, both
    directions, on a synthetic fixture built to reproduce exactly that failure.

    Task 5 put a series R and a shunt C (to AGND) between the sensor pin and the
    Sallen-Key's own C1, so the walk now makes TWO hops where it used to make one: a
    resistor hop onto the filtered node, then a capacitor hop off of it. That second
    hop cannot be "the one C reading this net" any more -- the filtered node carries
    BOTH the shunt cap (to AGND) and the signal-path cap (to FA) -- so it is
    disambiguated by where its far pad lands, not by net-name pattern-matching
    (AGND is a real, singular, well-known ground net referenced elsewhere in this
    same file by literal name, e.g. test_shield_bond_pad_exists_and_is_the_only_one
    -- this is not a guess about any axis-specific suffix).
    """
    acc_net = pads[adxl_ref][sensor_pin]

    rin_candidates = _refs_on_net(pads, acc_net, "R")
    assert len(rin_candidates) == 1, (
        f"{acc_net}: expected exactly 1 RF-susceptibility series resistor reading it, "
        f"found {rin_candidates}"
    )
    filt_net = _other_pad(pads, rin_candidates[0], acc_net)

    c1_candidates = [
        ref for ref in _refs_on_net(pads, filt_net, "C")
        if _other_pad(pads, ref, filt_net) != "AGND"
    ]
    assert len(c1_candidates) == 1, (
        f"{filt_net} (downstream of {acc_net} via {rin_candidates[0]}): expected "
        f"exactly 1 non-shunt filter cap continuing the signal path, found "
        f"{c1_candidates}"
    )
    fa_net = _other_pad(pads, c1_candidates[0], filt_net)

    r1_candidates = _refs_on_net(pads, fa_net, "R")
    assert len(r1_candidates) == 1, (
        f"{fa_net} (downstream of {acc_net} via {rin_candidates[0]}/{c1_candidates[0]}): "
        f"expected exactly 1 feedback resistor, found {r1_candidates}"
    )
    hp_net = _other_pad(pads, r1_candidates[0], fa_net)

    cc_candidates = _refs_on_net(pads, hp_net, "C")
    assert len(cc_candidates) == 1, (
        f"{hp_net}: expected exactly 1 RMS-converter coupling cap reading it, found "
        f"{cc_candidates} -- 0 means no RMS channel reads this high-pass output (an axis "
        f"silently dropped), 2+ means two RMS channels share the same source (one axis "
        f"measured twice while another is never measured)"
    )
    rmsin_net = _other_pad(pads, cc_candidates[0], hp_net)

    ltc_candidates = _refs_on_net(pads, rmsin_net, "U")
    assert len(ltc_candidates) == 1, (
        f"{rmsin_net}: expected exactly 1 LTC1966 reading it, found {ltc_candidates}"
    )
    rms_net = pads[ltc_candidates[0]][_LTC1966_VOUT_PIN]

    return acc_net, hp_net, rms_net


def test_axis_chains_are_disjoint_and_complete():
    """Fix (b). The existence checks above (and the original test set) prove ACC_X/HP_X/
    RMS_X etc. all appear SOMEWHERE in the design. They cannot tell a correctly-wired
    board from one where, say, RMS_X and RMS_Y are both fed from HP_Y: every one of those
    six net NAMES would still exist, `nets()` would still find all of them, and nothing
    above would notice that one axis is silently measured twice while another is never
    measured at all.

    This test deliberately does NOT require "X feeds HP_X feeds RMS_X" in that literal
    order. A pure permutation -- the physical X-axis output consistently ending up on the
    channel labelled HP_Y/RMS_Y instead -- is electrically harmless on this board: the
    combiner computes a*max(Rx,Ry,Rz) + b*(Rx+Ry+Rz) (spec Sec.4.4), and both max() and
    sum() are symmetric in their three arguments, so relabelling which physical axis
    drives which channel changes the computed output not at all. A test demanding a
    specific label assignment would fail on a board that works perfectly.

    What the circuit DOES require, and what this test actually checks: each of the three
    physical sensor outputs feeds exactly one high-pass stage, each high-pass stage feeds
    exactly one RMS converter, and -- walked end to end via _walk_axis_chain() -- the
    three resulting chains are pairwise disjoint and, together, cover all three of each
    stage's contract nets. Duplication or omission anywhere along that chain is exactly
    the failure class described above, and is exactly what this test exists to catch.
    """
    _ensure_netlist()
    values = parse_component_values(NETLIST)
    adxl_refs = [ref for ref, value in values.items() if value == "ADXL354C"]
    assert len(adxl_refs) == 1, f"expected exactly one ADXL354C component, found {adxl_refs}"
    adxl_ref = adxl_refs[0]

    pads = parse_netlist(NETLIST)
    chains = [_walk_axis_chain(pads, adxl_ref, pin) for pin in _ADXL354_AXIS_PINS]

    acc_nets = {chain[0] for chain in chains}
    hp_nets = {chain[1] for chain in chains}
    rms_nets = {chain[2] for chain in chains}

    assert len(acc_nets) == 3, (
        f"the 3 sensor pins do not land on 3 distinct nets: {[c[0] for c in chains]}"
    )
    assert acc_nets == {"ACC_X", "ACC_Y", "ACC_Z"}, acc_nets
    assert len(hp_nets) == 3, (
        f"the 3 axis chains do not reach 3 distinct high-pass nets: {[c[1] for c in chains]}"
    )
    assert hp_nets == {"HP_X", "HP_Y", "HP_Z"}, hp_nets
    assert len(rms_nets) == 3, (
        f"the 3 axis chains do not reach 3 distinct RMS nets: {[c[2] for c in chains]}"
    )
    assert rms_nets == {"RMS_X", "RMS_Y", "RMS_Z"}, rms_nets


def test_axis_chain_duplication_is_caught():
    """Negative control for test_axis_chains_are_disjoint_and_complete() above, built the
    way the accelerometer test's own strengthening was verified (task-8-report.md, "TDD
    evidence" #4): a synthetic netlist fixture run through the REAL parse_netlist(), not a
    claim that the logic above "would presumably" catch a problem. Unlike that precedent
    this one is committed, not scratch-only -- the walk above is multi-hop and meaningfully
    more complex than a single-pin check, so it is worth a permanent guard that runs every
    time this file runs rather than a one-time verification taken on faith afterwards (the
    same reasoning wl-sync's own check_mule_netlist.py::self_test() is built on, cited in
    task-8-brief.md as this fix's own precedent: "A test never observed failing is not
    known to work").

    Fixture: two miniature axis chains ("A" and "B", standing in for any two of X/Y/Z)
    that are individually well-formed EXCEPT that both of their RMS-converter coupling
    caps (CCA, CCB) were wired to chain B's own high-pass net (T_HP_B) instead of one
    each -- literally "RMS_X and RMS_Y both fed from HP_Y", the exact failure this fix's
    own brief names, with chain A/B standing in for X/Y and T_-prefixed names standing in
    for the real contract nets so this fixture can never be confused with real board data.
    Walking chain A must fail on the OMISSION side (T_HP_A: 0 coupling caps read it);
    walking chain B must fail on the DUPLICATION side (T_HP_B: 2 do). Both were observed
    to fail with exactly these reasons while this test was being written (see
    task-8-report.md) -- this is that observation, preserved as a real, running assertion
    rather than a claim about one.

    Task 5 fix round: each chain's own sensor pin now feeds a series resistor (RINA/
    RINB) onto a filtered node (T_ACC_A_F/T_ACC_B_F) that is ALSO shunted to AGND by a
    small cap (CINA/CINB), mirroring gen_tilt_frontend.py's real RF-susceptibility
    filter (spec Sec.4.4/7.4) -- exactly the two parts _walk_axis_chain() now hops over
    before it reaches C1A/C1B. Added so this fixture keeps exercising the CURRENT
    walker shape rather than the pre-Task-5 one; the defect under test (both CCA and
    CCB landing on T_HP_B) is unchanged.
    """
    fake_netlist = """
(export
  (nets
    (net (code "1") (name "T_ACC_A")
      (node (ref "U_SENS") (pin "1") (pinfunction "XOUT_1") (pintype "output"))
      (node (ref "RINA") (pin "1") (pintype "passive"))
    )
    (net (code "2") (name "T_ACC_A_F")
      (node (ref "RINA") (pin "2") (pintype "passive"))
      (node (ref "CINA") (pin "1") (pintype "passive"))
      (node (ref "C1A") (pin "1") (pintype "passive"))
    )
    (net (code "3") (name "T_FA_A")
      (node (ref "C1A") (pin "2") (pintype "passive"))
      (node (ref "R1A") (pin "1") (pintype "passive"))
    )
    (net (code "4") (name "T_HP_A")
      (node (ref "R1A") (pin "2") (pintype "passive"))
    )
    (net (code "5") (name "T_ACC_B")
      (node (ref "U_SENS") (pin "2") (pinfunction "YOUT_2") (pintype "output"))
      (node (ref "RINB") (pin "1") (pintype "passive"))
    )
    (net (code "6") (name "T_ACC_B_F")
      (node (ref "RINB") (pin "2") (pintype "passive"))
      (node (ref "CINB") (pin "1") (pintype "passive"))
      (node (ref "C1B") (pin "1") (pintype "passive"))
    )
    (net (code "7") (name "T_FA_B")
      (node (ref "C1B") (pin "2") (pintype "passive"))
      (node (ref "R1B") (pin "1") (pintype "passive"))
    )
    (net (code "8") (name "T_HP_B")
      (node (ref "R1B") (pin "2") (pintype "passive"))
      (node (ref "CCA") (pin "1") (pintype "passive"))
      (node (ref "CCB") (pin "1") (pintype "passive"))
    )
    (net (code "9") (name "T_RMSIN_A")
      (node (ref "CCA") (pin "2") (pintype "passive"))
      (node (ref "U_LTC_A") (pin "2") (pintype "input"))
    )
    (net (code "10") (name "T_RMS_A")
      (node (ref "U_LTC_A") (pin "5") (pintype "output"))
    )
    (net (code "11") (name "T_RMSIN_B")
      (node (ref "CCB") (pin "2") (pintype "passive"))
      (node (ref "U_LTC_B") (pin "2") (pintype "input"))
    )
    (net (code "12") (name "T_RMS_B")
      (node (ref "U_LTC_B") (pin "5") (pintype "output"))
    )
    (net (code "13") (name "AGND")
      (node (ref "CINA") (pin "2") (pintype "passive"))
      (node (ref "CINB") (pin "2") (pintype "passive"))
    )
  )
)
"""
    with tempfile.TemporaryDirectory() as tmpdir:
        fixture_path = Path(tmpdir) / "fixture_axis_share.net"
        fixture_path.write_text(fake_netlist)
        pads = parse_netlist(fixture_path)

        with pytest.raises(AssertionError, match="0 means no RMS channel reads"):
            _walk_axis_chain(pads, "U_SENS", "1")  # chain A: T_HP_A, nothing reads it

        with pytest.raises(AssertionError, match=r"found \['CCA', 'CCB'\]"):
            _walk_axis_chain(pads, "U_SENS", "2")  # chain B: T_HP_B, two caps read it


# ---------------------------------------------------------------------------
# Absolute electrical values
#
# Everything above this line asserts TOPOLOGY -- which pin reaches which net. That is
# genuinely the harder half, and it caught real defects. But it is only half, and the
# missing half was load-bearing: until these tests existed you could edit any resistor in
# any generator, regenerate, and every test in this repository would still pass. On a
# project whose own stated failure mode is wrong numbers, nothing asserted a number.
#
# The 4.663 V -> 4.670 V trim-target drift is the concrete case. `gen_tilt_detector.py`
# had already computed that the realized Ra/Rb move the two-axis corner 0.17%, and states
# the rule that the corner and the target voltage "are one derived pair, not two
# independent numbers" -- then kept the old target anyway. The arithmetic that would have
# caught it lived in a shell heredoc inside the plan, run once by hand. It is below now.
#
# Components are located BY NET, never by reference designator, for the reason
# `parse_component_values()`'s own docstring gives: the specific "R32"/"R33" a part
# receives depends on ref_start seeding from whichever sibling sheet generated first, so a
# hardcoded ref is not a stable identity across regenerations. The nets are.
# ---------------------------------------------------------------------------

_SI = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6}


def _si_value(text: str) -> float:
    """Parse a KiCad Value string ("100k", "0.47uF", "1.0M", "100") to a float.

    Deliberately strict: an unrecognised format raises rather than returning a default,
    because a silently-zero component value would make every assertion below pass
    vacuously -- the exact failure mode docs/CHECKPOINT.md's closing section is about.
    """
    s = text.strip().removesuffix("F").removesuffix("H").removesuffix("R").removesuffix("Ohm").strip()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([pnumkKM]?)", s)
    assert m, f"unparseable component value {text!r}"
    return float(m.group(1)) * _SI.get(m.group(2), 1.0)


def _part_between(pads: dict, values: dict, net_a: str, net_b: str, prefix: str) -> tuple[str, float]:
    """The single `prefix`-type 2-pin part bridging net_a and net_b, as (ref, value).

    Asserts there is exactly one. Two would mean a part was duplicated; zero would mean the
    topology moved out from under this test, and in either case the right response is to
    stop rather than to pick one and carry on.
    """
    hits = [
        ref for ref, by_pad in pads.items()
        if ref.startswith(prefix) and {net_a, net_b} <= set(by_pad.values())
    ]
    assert len(hits) == 1, (
        f"expected exactly one {prefix}-part between {net_a!r} and {net_b!r}, found {sorted(hits)}"
    )
    return hits[0], _si_value(values[hits[0]])


def test_si_value_parser_rejects_what_it_cannot_read():
    """Negative control for `_si_value()`. Every assertion in this section is only as
    good as this parser: if it quietly returned 0.0 for an unrecognised string, each
    ratio below would still 'pass' on garbage."""
    assert _si_value("100k") == 100_000.0
    assert _si_value("0.47uF") == pytest.approx(0.47e-6)
    assert _si_value("1.0M") == 1_000_000.0
    assert _si_value("100") == 100.0
    assert _si_value("100uH") == pytest.approx(100e-6)
    assert _si_value("10nF") == pytest.approx(10e-9)
    with pytest.raises(AssertionError):
        _si_value("600R@100MHz")   # the ferrite's value is not a scalar and must not parse
    for bad in ("", "DNP", "100kk", "abc", "1e3", "4u7"):
        with pytest.raises(AssertionError):
            _si_value(bad)


def test_combiner_ratio_resistors_and_the_trim_target_they_imply():
    """`Ra`/`Rb` set the combiner coefficients AND, through them, the single voltage
    Task 14 Step 2 trims the finished device against. This test asserts both ends and the
    derivation between them, so the pair cannot drift apart again -- which is exactly what
    happened once already (4.663 V was left behind when the realized ratio moved the
    two-axis corner off the ideal 0.929).
    """
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)

    ra_ref, ra = _part_between(pads, values, "MAXV", "COMB_AVG", "R")
    rb_ref, rb = _part_between(pads, values, "SUMV", "COMB_AVG", "R")
    assert ra == 100_000.0, f"Ra ({ra_ref}) is {ra}, not 100k"
    assert rb == 140_000.0, f"Rb ({rb_ref}) is {rb}, not 140k"

    # Any resistor average normalises to weights summing to 1, so the pair sets only the
    # RATIO; the trimmed op-amp gain supplies the scale, holding a+b at 0.929.
    a_plus_b = 0.929
    a = rb / (ra + rb) * a_plus_b      # coefficient on max()
    b = ra / (ra + rb) * a_plus_b      # coefficient on sum()
    assert a == pytest.approx(0.541917, abs=5e-7)
    assert b == pytest.approx(0.387083, abs=5e-7)
    # ...both within 1% of the ideal 0.544 / 0.385 (design-review row 5).
    assert abs(a - 0.544) / 0.544 < 0.01
    assert abs(b - 0.385) / 0.385 < 0.01

    # Corners of the combiner's response, for a unit-magnitude vector spread over n axes.
    def corner(n: int) -> float:
        return a / math.sqrt(n) + b * n / math.sqrt(n)

    assert corner(1) == pytest.approx(a_plus_b, abs=1e-9), (
        "the single-axis corner must be exactly a+b -- if it is not, the scaling "
        "assumption above is wrong and every number in this test is suspect"
    )
    two_axis = corner(2)
    assert two_axis == pytest.approx(0.930611, abs=5e-7)
    # The distinction that caused the drift: these differ, and only the SECOND one is the
    # spin-test geometry. For the ideal pair they agree to 0.015% and the difference is
    # invisible; the realized pair separates them by 0.17%.
    assert two_axis > corner(1)
    assert 0.0015 < (two_axis - corner(1)) / corner(1) < 0.0020

    pedestal_v, span_v = 0.250, 4.750
    target_v = pedestal_v + span_v * two_axis
    assert target_v == pytest.approx(4.670, abs=5e-4), (
        f"Task 14 Step 2's trim target recomputes to {target_v:.4f} V, not 4.670 V -- "
        f"Ra/Rb and the target voltage have drifted apart again. They are one derived "
        f"pair; move both or neither."
    )
    # And the old value must NOT be recoverable from the shipped resistors, or this test
    # would pass equally well before and after the correction it exists to lock in.
    assert abs(target_v - 4.663) > 5e-3


# ---------------------------------------------------------------------------
# The gain trim's reach, and the RMS nodes' loading (owner-approved value change 2026-12-08,
# design-review.md row 27; every figure derived, nothing measured).
#
# Both were found by an independent pre-order review, not by this suite. The trim range was
# centred on the sensor's nominal 400 mV/g reaching the RMS stage with an ideal chain gain,
# ignoring the sensor's own 32k output resistance (which the noise run had already put in the
# passband gain, 334.6 mV/g); and the SPICE benches fix RV1 at one nominal setting, so nothing
# ever asked whether RV1 can REACH the right gain across the sensor's sensitivity spread. The
# RMS converters' output impedance was treated as cancelling -- true of the averaged node
# SUMV_AVG, not of the RMS_n nodes U10's max selector reads directly. The two tests below
# compute the requirement from the netlist's own parts and the data-sheet figures, so a later
# value change is checked against the requirement, not against a pasted range.
# ---------------------------------------------------------------------------

#: ADXL354 sensitivity at +-2 g, mV/g, Min/Typ/Max: part-selection.md Sec.2.8 (ADXL354/ADXL355
#: data sheet Table 1).
ADXL354_SENS_MV_PER_G = (368.0, 400.0, 432.0)

#: LTC1966 output impedance Z_OUT, Min/Typ/Max (LTC1966 data sheet 1966fb, Electrical
#: Characteristics, p.3; also gen_tilt_detector.py STEP 2).
LTC1966_ZOUT = (75e3, 85e3, 95e3)

#: The 1.0 g two-axis spin test (spec Sec.8.1): a 1.0 g vector rotating in one plane puts a
#: 1.0 g-amplitude sinusoid on each of two axes, RMS 1/sqrt(2) g each, nothing on the third.
SPIN_G_RMS = 1.0 / math.sqrt(2)

#: The largest MAX-term pull an RMS node may carry: Z_OUT/(Z_OUT+R_sum) at Z_OUT max.
RMS_NODE_PULL_MAX = 0.05


def _gain_chain(pads, values):
    """Every part the trim requirement depends on, found by net, as a dict of ohms."""
    sens_r = {a: _part_between(pads, values, f"ACC_{a}", f"ACC_{a}_F", "R")[1] for a in "XYZ"}
    # The Sallen-Key high-pass's resistor from the op-amp's + input to VBIAS: in the passband
    # its capacitors are shorts and the other 169k carries no current (both its ends sit at the
    # follower's output), so the sensor's source resistance divides against this one alone.
    hp_r = {a: _part_between(pads, values, f"FB_{a}", "VBIAS", "R")[1] for a in "XYZ"}
    assert len(set(sens_r.values())) == 1 and len(set(hp_r.values())) == 1
    r_sum = [_part_between(pads, values, f"RMS_{a}", "SUMV_AVG", "R")[1] for a in "XYZ"]
    assert len(set(r_sum)) == 1, f"R_sum branches are not matched: {r_sum}"
    return {
        "r_series": sens_r["X"], "r_hp": hp_r["X"], "r_sum": r_sum[0],
        "ra": _part_between(pads, values, "MAXV", "COMB_AVG", "R")[1],
        "rb": _part_between(pads, values, "SUMV", "COMB_AVG", "R")[1],
        "rf_sum": _part_between(pads, values, "SUMV_FB", "SUMV", "R")[1],
        "rg_sum": _part_between(pads, values, "SUMV_FB", "AGND", "R")[1],
        "rf_a": _part_between(pads, values, "GTRIM_FB", "COMB", "R")[1],
        "r_fix": _part_between(pads, values, "GTRIM_FB", "GTRIM_MID", "R")[1],
        "rv": _part_between(pads, values, "GTRIM_MID", "AGND", "RV")[1],
        "r_fs": _part_between(pads, values, "GTRIM_FB", "GTRIM_FS_COM", "R")[1],
    }


def _required_gain(c, sens_v_per_g, zout, g_scale=1.0):
    """Stage 3a's G' that puts the two-axis spin of `g_scale` g on Task 14's trim target."""
    k = c["r_hp"] / (c["r_hp"] + ADXL354_OUTPUT_R + c["r_series"])   # sensor's own 32k divides
    v = sens_v_per_g * k * SPIN_G_RMS * g_scale                       # each driven RMS_n, unloaded
    rms = [v, v, 0.0]
    mean = sum(rms) / 3
    pull = zout / (zout + c["r_sum"])
    loaded = [x - pull * (x - mean) for x in rms]                     # what U10's max reads
    maxv = max(loaded)
    sumv = (1 + c["rf_sum"] / c["rg_sum"]) * mean                     # Millman: exact average
    alpha, beta = c["rb"] / (c["ra"] + c["rb"]), c["ra"] / (c["ra"] + c["rb"])
    comb_avg = alpha * maxv + beta * sumv
    a, b = alpha * 0.929, beta * 0.929                                # as in the test above
    two_axis = a / math.sqrt(2) + 2 * b / math.sqrt(2)
    return 4.750 * two_axis / comb_avg                                # COMB target, no pedestal


def _gain_range(c, rf_a=None, alt=False):
    rf = c["rf_a"] if rf_a is None else rf_a
    rg = [c["r_fix"], c["r_fix"] + c["rv"]]
    if alt:
        rg = [x * c["r_fs"] / (x + c["r_fs"]) for x in rg]
    return 1 + rf / max(rg), 1 + rf / min(rg)


def test_gain_trim_reaches_the_spin_target_across_the_sensor_sensitivity_spread():
    """RV1's whole travel must bracket the G' that the 1.0 g two-axis spin test needs, for
    every ADXL354 between 368 and 432 mV/g and every LTC1966 between Z_OUT min and max, with
    room to spare at both ends. Requirement computed here from the netlist's own parts."""
    _ensure_netlist()
    c = _gain_chain(parse_netlist(NETLIST), parse_component_values(NETLIST))
    k = c["r_hp"] / (c["r_hp"] + ADXL354_OUTPUT_R + c["r_series"])
    # Cross-check against the noise run's published passband gain (hardware/spice/results.md,
    # "passband gain 334.6 mV/g"): the same divider, simulated.
    assert 400.0 * k == pytest.approx(334.6, abs=0.1)

    need = [_required_gain(c, s / 1000, z) for s in ADXL354_SENS_MV_PER_G for z in LTC1966_ZOUT]
    lo, hi = _gain_range(c)
    margin = 1.05
    assert lo * margin <= min(need) and max(need) * margin <= hi, (
        f"G' range {lo:.2f}..{hi:.2f} does not bracket the required {min(need):.2f}.."
        f"{max(need):.2f} with 5 % to spare at each end"
    )
    nominal = _required_gain(c, 0.400, LTC1966_ZOUT[1])
    assert nominal == pytest.approx(13.26, abs=0.01)
    rv_nominal = c["rf_a"] / (nominal - 1) - c["r_fix"]
    assert 0.25 <= rv_nominal / c["rv"] <= 0.5, (
        f"a nominal part trims at RV1 = {rv_nominal:.0f} ohm, {rv_nominal / c['rv']:.0%} of travel")

    # Negative control: the value this replaced could not reach a 368 mV/g part (nor, with the
    # old 200k R_sum's loading, even a nominal one). If it could, this test would not
    # distinguish the fix from the defect.
    old_lo, old_hi = _gain_range(c, rf_a=100e3)
    assert max(need) > old_hi
    assert _required_gain({**c, "r_sum": 200e3}, 0.400, LTC1966_ZOUT[1]) > old_hi


def test_quarter_g_mode_centres_a_nominal_part_and_states_its_limit():
    """JP2's 0.25 g position (R_fs in parallel with Rg_a) needs 4x the 1.0 g gain. The
    parallel trim's range ratio is only ~1.11, so it centres a nominal part but leaves the
    sensitivity extremes just outside -- the known limitation the generator states (<= ~3 %
    full-scale error at those extremes, in this mode only). Pinned so it cannot grow unseen."""
    _ensure_netlist()
    c = _gain_chain(parse_netlist(NETLIST), parse_component_values(NETLIST))
    lo, hi = _gain_range(c, alt=True)
    z = LTC1966_ZOUT[1]
    need = {s: _required_gain(c, s / 1000, z, g_scale=0.25) for s in ADXL354_SENS_MV_PER_G}
    assert lo < need[400.0] < hi
    assert need[432.0] / lo > 1 - 0.03 and need[368.0] / hi < 1 + 0.03
    # Negative control: the R_fs = 2.8k a reviewer once proposed (computed with the old 200k
    # loading) does NOT bracket a nominal part with R_sum at its value here -- the reason 3.01k
    # stays (gen_tilt_detector.py, KNOWN LIMITATION).
    lo_28, hi_28 = _gain_range({**c, "r_fs": 2.8e3}, alt=True)
    assert not (lo_28 < need[400.0] < hi_28), (lo_28, need[400.0], hi_28)


def test_rms_nodes_are_not_pulled_toward_the_mean_by_the_sum_branches():
    """Millman makes SUMV_AVG exact whatever R_sum is; it does not make each RMS_n node exact.
    Through its LTC1966's Z_OUT every node is pulled toward the three-axis mean by
    Z_OUT/(Z_OUT+R_sum), and U10's max selector reads those nodes directly. At Z_OUT max the
    pull stays under 5 %."""
    _ensure_netlist()
    c = _gain_chain(parse_netlist(NETLIST), parse_component_values(NETLIST))
    pull = LTC1966_ZOUT[2] / (LTC1966_ZOUT[2] + c["r_sum"])
    assert pull < RMS_NODE_PULL_MAX, f"RMS node pull {pull:.1%} at Z_OUT max"
    # Negative control: the 200k this replaced pulled each node by about a third.
    assert LTC1966_ZOUT[2] / (LTC1966_ZOUT[2] + 200e3) > RMS_NODE_PULL_MAX
    # And the channel weighting SUMV gets from the Z_OUT spread stays under 0.5 %.
    assert (LTC1966_ZOUT[2] - LTC1966_ZOUT[1]) / (c["r_sum"] + LTC1966_ZOUT[1]) < 0.005


def test_pedestal_divider_really_is_one_twelfth_of_the_reference():
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    hi_ref, hi = _part_between(pads, values, "+3V0REF", "PEDREF", "R")
    lo_ref, lo = _part_between(pads, values, "PEDREF", "AGND", "R")
    assert hi == 11_000.0, f"{hi_ref} is {hi}, not 11.0k"
    assert lo == 1_000.0, f"{lo_ref} is {lo}, not 1.0k"
    assert lo / (hi + lo) == pytest.approx(1 / 12, rel=1e-12)
    assert 3.000 * lo / (hi + lo) == pytest.approx(0.250, abs=1e-9), (
        "the unloaded pedestal is no longer 0.250 V from a 3.000 V reference"
    )


def test_output_low_pass_really_lands_at_ten_hertz():
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    r1_ref, r1 = _part_between(pads, values, "OUT_SUM", "LPF_A", "R")
    r2_ref, r2 = _part_between(pads, values, "LPF_A", "LPF_B", "R")
    c1_ref, c1 = _part_between(pads, values, "LPF_A", "OUT_FILT", "C")
    c2_ref, c2 = _part_between(pads, values, "LPF_B", "AGND", "C")
    assert r1 == r2 == 158_000.0, f"{r1_ref}/{r2_ref} are {r1}/{r2}, not 158k each"
    assert c1 == c2 == pytest.approx(0.1e-6), f"{c1_ref}/{c2_ref} are {c1}/{c2}, not 0.1uF each"
    fc = 1 / (2 * math.pi * r1 * c1)
    assert fc == pytest.approx(10.07, abs=0.01), f"output filter corner is {fc:.3f} Hz"
    # Its whole job: two decades above the 200 ms (~5 Hz-equivalent) envelope it must pass,
    # and far below the doubler's ~80 kHz carrier it must reject.
    assert fc > 2 * 5.0
    assert fc < 80_000 / 1000


def test_high_pass_is_two_hertz_and_identical_on_all_three_axes():
    """Spec's 2 Hz corner, and the axis-matching requirement that makes the three channels
    comparable. Asserted from the netlist rather than from the generator's constants: the
    generator is what this is meant to catch a mistake in.

    Task 5 put a series R + shunt C (spec Sec.4.4/7.4) between ACC_{axis} and this
    stage's own C1, so C1's own input pad now lands on ACC_{axis}_F, not ACC_{axis}
    directly -- the lookup below follows that, but the value and corner asserted are
    the same frozen 169k/0.47uF pair this test has always checked, unmoved by the
    task that renamed the node feeding it (1.00k against 169k is 0.59%, inside the
    169k's own 1% tolerance -- see test_axis_input_has_an_rf_filter_that_does_not_
    touch_the_band)."""
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    per_axis = {}
    for axis in ("X", "Y", "Z"):
        r_ref, r = _part_between(pads, values, f"FA_{axis}", f"HP_{axis}", "R")
        c_ref, c = _part_between(pads, values, f"ACC_{axis}_F", f"FA_{axis}", "C")
        per_axis[axis] = (r, c)
        assert r == 169_000.0, f"{r_ref} ({axis}) is {r}, not 169k"
        assert c == pytest.approx(0.47e-6), f"{c_ref} ({axis}) is {c}, not 0.47uF"
    assert len(set(per_axis.values())) == 1, (
        f"the three axes' high-pass values are not identical: {per_axis} -- a per-axis "
        f"mismatch here is a channel-GAIN error, which the spin test surfaces as three "
        f"disagreeing readings rather than as anything ERC can see"
    )
    r, c = per_axis["X"]
    fc = 1 / (2 * math.pi * r * c)
    assert fc == pytest.approx(2.004, abs=0.005), f"high-pass corner is {fc:.4f} Hz"


#: The ADXL354 drives each of XOUT/YOUT/ZOUT through a fixed, on-chip series resistor.
#: Datasheet, Theory of Operation, "Analog Output" (Rev. B, 6/2020): "The external filter
#: uses a fixed, on-chip, 32 kOhm resistance in series with each output in conjunction with the
#: external capacitors to implement the low-pass filter antialiasing and noise reduction prior
#: to the external ADC." Also carried in part-selection.md Sec.2.8.
#: It is IN the RC whether or not anybody writes it down -- the shunt capacitor on ACC_x_F is
#: driven through it, not around it.
#:
#: HOW IT WAS READ, upgraded 2026-09-12 (second pass): from a real PDF, the Farnell mirror
#: farnell.com/datasheets/4097455.pdf, Rev. B (6/2020), text extracted with pdftotext; the URL
#: came from the DigiKey Product Information v4 media endpoint. ADI's own analog.com PDF still
#: read-timed-out on every attempt, so this is a distributor mirror, not ADI's own file.
#: That read also corrected an earlier claim: the figure is TABULATED, not prose-only --
#: Table 1, "OUTPUT AMPLIFIER (XOUT, YOUT, ZOUT, and TEMP pins)", row "Output Series
#: Resistance ... 32 ... kOhm", in the TYP column with Min and Max BLANK. The datasheet
#: publishes no bounded spread, so the corner asserted below is NOMINAL. The assertion is
#: still meaningful: it pins the DESIGNED corner, and the >=1kHz floor it protects is cleared
#: 16x over, so an unpublished spread in the 32k cannot breach the requirement.
ADXL354_OUTPUT_R = 32_000.0

#: part-selection.md Sec.3.1, verbatim and mandatory: "input bandwidth >=1 kHz". The whole
#: LTC1966-over-LTC1967/LTC1968 selection in Sec.3 rests on it, and Sec.2.8 states that none
#: of the sensor's three bandwidth figures change it. A front-end RC below this does not just
#: reject RF, it narrows what the instrument measures.
MANDATORY_INPUT_BW_HZ = 1_000.0


@pytest.mark.parametrize("axis", ["X", "Y", "Z"])
def test_axis_input_has_an_rf_filter_that_does_not_touch_the_band(axis):
    """Spec Sec.4.4 / Sec.7.4's second clause: the 169k/0.47uF high-pass is high-impedance
    by construction, so the rig's fields reach it. Series R plus a small shunt C, sized
    decades above 2 Hz AND above the ADXL354's own 1.5kHz response, so it removes nothing
    the sensor can actually report.

    RETARGETED (final whole-branch review, 2026-09-12) -- this used to assert the discrete
    R-C product, `1/(2*pi*1.00k*10nF) = 15.92kHz`, which is not a corner that exists anywhere
    in this circuit. The sensor's own 32k is in series ahead of the board resistor, so the
    REALIZED corner was `1/(2*pi*33.0k*10nF)` = 482 Hz -- below the sensor's 1.5kHz anti-alias
    cutoff and below the >=1kHz the true-RMS converter selection treats as mandatory. The
    plan derived it wrong and the test asserted the same wrong thing, so the test could not
    catch it: a check that re-states the specification's own arithmetic error agrees with it.
    What is asserted now is the corner the built circuit actually has, source resistance
    included, and the requirements it has to clear.
    """
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    values = parse_component_values(NETLIST)
    raw, filt = f"ACC_{axis}", f"ACC_{axis}_F"
    assert filt in nets(), f"{filt} must exist"

    r_ref, ohms = _part_between(pads, values, raw, filt, "R")
    assert ohms == pytest.approx(1000.0, rel=0.01), f"{raw} series R must be 1.00k"
    # 1.00k against the 169k filter resistor is 0.59% -- inside the 1% those
    # resistors already carry, so the 2.004 Hz corner cannot move.
    assert ohms / 169_000 < 0.01

    c_ref, farads = _part_between(pads, values, filt, "AGND", "C")

    # THE ASSERTION THAT MATTERS. Everything below is computed from the two parts actually
    # in the netlist plus the sensor's own published output resistance -- mis-size either
    # part and this moves. 32.0k + 1.00k = 33.0k against 300pF puts it at 16.08 kHz.
    r_total = ADXL354_OUTPUT_R + ohms
    fc = 1 / (2 * math.pi * r_total * farads)
    assert fc == pytest.approx(16_076.0, rel=0.01), (
        f"realized corner of {r_ref}/{c_ref} is {fc:.1f} Hz against {r_total/1e3:.1f}k "
        f"(= ADXL354's own {ADXL354_OUTPUT_R/1e3:.0f}k + the board's {ohms:.0f}R), not the "
        "16.08 kHz spec Sec.4.4 asks for. Size the shunt against the TOTAL series "
        "resistance -- the sensor's 32k is in this RC whether or not it is written down."
    )

    # ...and the two requirements that corner exists to stay clear of, asserted as
    # requirements rather than left implicit in the 16.08 kHz number above.
    assert fc > 10 * MANDATORY_INPUT_BW_HZ, (
        f"{fc:.1f} Hz is not comfortably above part-selection.md Sec.3.1's mandatory "
        f">={MANDATORY_INPUT_BW_HZ:.0f} Hz input bandwidth -- this filter would narrow what "
        "the instrument measures, not just reject RF"
    )
    assert fc > 5 * 1500.0, (
        f"{fc:.1f} Hz sits at or below the ADXL354's own ~1.5 kHz internal anti-alias "
        "cutoff (part-selection.md Sec.2.8) instead of decades above it"
    )

    # The capacitor's own value is pinned too, so a substitution that happens to land on the
    # same corner through a compensating resistor change still has to be deliberate.
    assert farads == pytest.approx(300e-12, rel=0.01), f"{filt} shunt C must be 300pF"


def test_axis_input_filters_are_matched_across_all_three_axes():
    # A per-axis mismatch here is a channel GAIN error, not a timing one -- the same
    # reason gen_tilt_frontend.py already requires this stage's own Sallen-Key R1/R2
    # and C1/C2 matched across axes (see that file's FILM_DIELECTRIC comment). Both
    # the series R and the shunt C are checked: a capacitor mismatch is exactly as
    # much a channel-gain error as a resistor mismatch is, for the same reason.
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    values = parse_component_values(NETLIST)
    series = [_part_between(pads, values, f"ACC_{a}", f"ACC_{a}_F", "R")[1]
              for a in ("X", "Y", "Z")]
    assert len(set(series)) == 1, f"axis series resistors must match, got {series}"

    shunt = [_part_between(pads, values, f"ACC_{a}_F", "AGND", "C")[1]
             for a in ("X", "Y", "Z")]
    assert len(set(shunt)) == 1, f"axis shunt capacitors must match, got {shunt}"


def test_output_series_resistor_is_the_specified_hundred_ohms():
    # The resistor's downstream node is OUT_PROT, not TILT_OUT, since Sec.4.3 added
    # a ferrite and a shunt cap between it and the connector (see
    # test_output_has_rf_ingress_filtering_at_the_connector) -- the resistor itself is
    # unchanged, still 100ohm, still the first thing off the buffer.
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    ref, r = _part_between(pads, values, "BUF_OUT", "OUT_PROT", "R")
    assert r == 100.0, f"{ref} is {r} ohms, not the specified 100R"


def test_output_has_rf_ingress_filtering_at_the_connector():
    # Spec Sec.4.3. The BNC is the one cable that leaves the box, so it is the one
    # path for rig RF to arrive. Sec.6's contract fixes output impedance at 100ohm
    # series with clamps at the connector, so the filter must sit OUTSIDE the 100ohm
    # and the clamps must stay at J3.
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    values = parse_component_values(NETLIST)
    present = nets()
    assert "OUT_PROT" in present, "the node between the 100ohm and the ferrite must exist"

    _ref, ohms = _part_between(pads, values, "BUF_OUT", "OUT_PROT", "R")
    assert ohms == pytest.approx(100.0, rel=0.01), (
        "the published 100ohm output impedance must stay between the buffer and "
        "everything capacitive -- it is also what keeps the buffer stable into the shunt"
    )

    # The ferrite's value ("600R@100MHz") is an impedance-at-frequency spec, not a
    # parseable scalar -- test_si_value_parser_rejects_what_it_cannot_read asserts
    # _si_value() keeps rejecting it -- so it is reached here by connectivity via
    # _refs_on_net(), never through a _part_between()-style value assertion, which
    # would call _si_value() on it and raise.
    fb_refs = set(_refs_on_net(pads, "OUT_PROT", "FB")) & set(_refs_on_net(pads, "TILT_OUT", "FB"))
    assert len(fb_refs) == 1, (
        f"expected exactly one ferrite bridging OUT_PROT and TILT_OUT, found {fb_refs}"
    )

    _cref, farads = _part_between(pads, values, "TILT_OUT", "AGND", "C")
    assert farads == pytest.approx(1e-9, rel=0.01), f"shunt must be 1nF, got {farads}"

    # The output clamp diode stays at the connector, not behind the ferrite. Identified by
    # net membership, not a hardcoded ref (Task 6 fix: this test used to hardcode "D5",
    # which Task 6's own new D-prefixed part on the power sheet -- upstream in generation
    # order -- shifted to "D6" via the documented find_max_refs() cascade. A ref is not a
    # stable identity across regenerations (parse_component_values()'s own docstring); "the
    # one D on TILT_OUT" is what this test actually means and survives the next addition).
    tilt_out_diodes = _refs_on_net(pads, "TILT_OUT", "D")
    assert len(tilt_out_diodes) == 1, (
        f"expected exactly one clamp diode directly on TILT_OUT, found {tilt_out_diodes}"
    )


def test_component_fields_parser_reads_the_mpn():
    """`parse_component_fields()` returns each component's `(fields ...)` block. Found by what
    the part IS (the LDO's SOIC-8 footprint and its LP2951 Value), not by its designator, which
    the generators renumber whenever a sheet's part list changes."""
    _ensure_netlist()  # tilt.net is git-ignored: export it here, never rely on test order
    fields = parse_component_fields(NETLIST)
    values = parse_component_values(NETLIST)
    ldo = [ref for ref, v in values.items() if v.startswith("LP2951")]
    assert len(ldo) == 1, f"expected exactly one LP2951 in the netlist, found {ldo}"
    f = fields[ldo[0]]
    assert f["MPN"] == "LP2951ACM/NOPB"
    assert f["Manufacturer"] == "Texas Instruments"
    assert f["Footprint"] == "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
    # A field KiCad exports with no value at all reads back as the empty string, not missing.
    assert f["Datasheet"] == ""


# ---------------------------------------------------------------------------------------
# NP-F power (spec 2026-12-06, plan Task 2): the pack entry and the holdover bank replace
# USB charging, the charger and the doubler. Every part below is found by the nets it
# bridges and by its MPN -- never by designator; removing the USB/charger/doubler parts
# renumbered almost every part on the power sheet.
# ---------------------------------------------------------------------------------------
from hardware.gen import npf_budget  # noqa: E402

REMOVED_NETS = {"VBUS", "VBUS_F", "VBUS_RTN", "VBUS_CHG", "VBUS_DET", "CHG_STAT",
                "SW_CHG_INH", "VCELL", "VDBL_RAW", "VDBL_FILT"}

#: The pack-side chain, upstream of SW1. PACK_ID is the ideal diode's output (its P-FET's
#: source and the controller's SENSE pin); ID_GATE is that FET's gate.
UPSTREAM_NETS = {"PACK_RAW", "PACK_F", "VHOLD"}
#: The series chain from the pack to the bank. VBAT is NOT on it: VBAT is downstream of SW1,
#: so a part bridging any of these to VBAT is a path the open switch does not interrupt.
_CHAIN_NETS = {"PACK_RAW", "PACK_F", "PACK_ID", "ID_GATE", "VHOLD"}


def _mpn_refs(fields: dict, mpn: str) -> list[str]:
    return sorted(ref for ref, f in fields.items() if f.get("MPN") == mpn)


def _one_by_mpn(fields: dict, role: str) -> str:
    mpn = npf_budget.PARTS[role].mpn
    refs = _mpn_refs(fields, mpn)
    assert len(refs) == 1, f"expected exactly one {role} ({mpn}), found {refs}"
    return refs[0]


def test_no_usb_charger_or_doubler_net_survives():
    """Spec 2026-12-06 §4.1: no USB, no charger, no doubler. A surviving net name is a
    surviving part -- or a label nothing drives, which ERC would not necessarily flag."""
    survivors = REMOVED_NETS & nets()
    assert not survivors, f"nets of the removed USB/charger/doubler survive: {sorted(survivors)}"


def test_pack_entry_runs_tvs_ferrite_ideal_diode_bank_switch_in_that_order():
    """J1 pin 1 -> PACK_RAW (TVS to AGND) -> ferrite -> PACK_F -> ideal diode (P-FET drain to
    source, controller VIN/SENSE across it) -> PACK_ID -> inrush resistor -> VHOLD (the bank)
    -> SW1 -> VBAT. The order is the design: the TVS clamps before anything else sees the
    pack, the ferrite sits outside the ideal diode, and the bank is upstream of the switch so
    a swap with SW1 ON never interrupts VBAT."""
    _ensure_netlist()
    pads, fields = parse_netlist(NETLIST), parse_component_fields(NETLIST)

    j1 = _one_by_mpn(fields, "pack_conn")
    assert pads[j1].get("1") == "PACK_RAW" and pads[j1].get("2") == "AGND", (
        f"{j1}: the pack connector must land pin 1 (+) on PACK_RAW and pin 2 (-) on AGND "
        f"(floating ground: NP-F - is AGND), got {pads[j1]}"
    )

    tvs = _one_by_mpn(fields, "tvs")
    assert set(pads[tvs].values()) == {"PACK_RAW", "AGND"}, (
        f"{tvs}: the TVS must sit across the raw pack entry, got {pads[tvs]}"
    )

    fb = _one_by_mpn(fields, "ferrite")
    assert fb.rstrip("0123456789") in ("L", "FB"), f"{fb} is not an inductor/ferrite"
    assert set(pads[fb].values()) == {"PACK_RAW", "PACK_F"}, (
        f"{fb}: the ferrite must run PACK_RAW -> PACK_F, got {pads[fb]}"
    )

    fet = _one_by_mpn(fields, "ideal_diode_fet")
    fet_pads = pads[fet]
    assert {fet_pads[p] for p in ("5", "6", "7", "8")} == {"PACK_F"}, (
        f"{fet}: the P-FET's drain (pins 5-8) must take the pack, so its body diode points "
        f"pack -> bank, got {fet_pads}"
    )
    assert {fet_pads[p] for p in ("1", "2", "3")} == {"PACK_ID"}, (
        f"{fet}: the P-FET's source (pins 1-3) must be the ideal diode's output, got {fet_pads}"
    )
    assert fet_pads["4"] == "ID_GATE"

    ctl = _one_by_mpn(fields, "ideal_diode")
    c = pads[ctl]
    assert (c["1"], c["6"], c["5"]) == ("PACK_F", "PACK_ID", "ID_GATE"), (
        f"{ctl}: LTC4412HV VIN (1) / SENSE (6) / GATE (5) must be PACK_F / PACK_ID / ID_GATE, "
        f"got {c}"
    )

    inrush = _one_by_mpn(fields, "inrush")
    assert set(pads[inrush].values()) == {"PACK_ID", "VHOLD"}, (
        f"{inrush}: the inrush resistor must run PACK_ID -> VHOLD, got {pads[inrush]}"
    )

    sw = _one_by_mpn(fields, "sw1")
    assert pads[sw].get("2") == "VHOLD" and pads[sw].get("1") == "VBAT", (
        f"{sw}: SW1's common (2) must be VHOLD and its ON throw (1) VBAT, got {pads[sw]}"
    )

    # Nothing bypasses the chain: no part other than the ones above bridges two of its
    # consecutive nodes.
    links = [("PACK_RAW", "PACK_F", {fb}), ("PACK_F", "PACK_ID", {fet, ctl}),
             ("PACK_ID", "VHOLD", {inrush}), ("VHOLD", "VBAT", {sw})]
    for a, b, allowed in links:
        bridging = {ref for ref, by_pad in pads.items() if {a, b} <= set(by_pad.values())}
        assert bridging == allowed, f"{a} -> {b} is bridged by {sorted(bridging)}, expected {sorted(allowed)}"


def test_holdover_bank_sits_upstream_of_the_power_switch():
    """Every capacitor of 0.01 F or more -- the holdover cells -- reaches VHOLD through the
    series string and has no pad on VBAT: the bank must be upstream of SW1, so OFF really
    disconnects the load, and a swap with SW1 ON is carried by the bank."""
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)

    def farads(ref):
        try:
            return _si_value(values[ref])
        except AssertionError:
            return 0.0

    bank = {ref for ref in pads if ref.startswith("C") and farads(ref) >= 0.01}
    assert len(bank) == 4, f"expected the four holdover cells, found {sorted(bank)}"
    for ref in bank:
        assert "VBAT" not in pads[ref].values(), f"{ref} is on VBAT, downstream of SW1"

    # Flood from VHOLD through bank cells only.
    reached, frontier = set(), {"VHOLD"}
    while frontier:
        net = frontier.pop()
        for ref in bank - reached:
            if net in pads[ref].values():
                reached.add(ref)
                frontier |= set(pads[ref].values()) - {"AGND", net}
    assert reached == bank, f"bank cells not reached from VHOLD: {sorted(bank - reached)}"
    bottom = [ref for ref in bank if "AGND" in pads[ref].values()]
    assert len(bottom) == 1, f"the string must end in exactly one cell on AGND, got {bottom}"


def test_ldo_runs_straight_from_vbat():
    """Spec 2026-12-06 §4.1: no doubler. The LP2951's IN (pin 8) is VBAT itself."""
    _ensure_netlist()
    pads, fields = parse_netlist(NETLIST), parse_component_fields(NETLIST)
    ldo = _mpn_refs(fields, "LP2951ACM/NOPB")
    assert len(ldo) == 1, f"expected exactly one LP2951, found {ldo}"
    assert pads[ldo[0]]["8"] == "VBAT", f"{ldo[0]} IN is on {pads[ldo[0]]['8']!r}, not VBAT"


def _pin_functions(path=None) -> dict[tuple[str, str], str]:
    """{(ref, pin): pin name} from the netlist's own `(pinfunction "NAME_PIN")`, so a pad is
    identified by what it IS (G, S, D, A, K, GND, CTL) rather than by a pin number that
    depends on which stock symbol drew the part."""
    out = {}
    for ref, pin, pinfunction, _pintype in _NODE_RE.findall(Path(path or NETLIST).read_text()):
        name = (pinfunction or "").rsplit("_", 1)[0]
        out[(ref, pin)] = name
    return out


def _pad_named(pads: dict, pinfn: dict, ref: str, name: str) -> list[str]:
    """Nets of every pad of `ref` whose pin name is `name`."""
    return [net for pin, net in pads[ref].items() if pinfn.get((ref, pin)) == name]


def _gated_controller_return(pads: dict, fields: dict, pinfn: dict) -> dict:
    """What makes npf_budget.OFF_DRAIN_UA["ideal_diode"] = 0.0 true, asserted from the netlist.

    The LTC4412HV draws 19-32 uA whenever it is powered. It is budgeted at zero OFF drain
    because its GND and CTL do not reach AGND while SW1 is OFF. That holds only if, on the
    controller's GND net:
      - GND and CTL share that net, and the net is not AGND;
      - the ONLY path to AGND is an N-FET with its drain there, source on AGND and gate on
        VBAT (downstream of SW1, so it is off while SW1 is OFF);
      - every resistor on it has its other end on PACK_F (the bleed: returned through the
        FET, so it too draws only while ON);
      - the GND clamp Schottky, anode on that net and cathode on PACK_ID: current through it
        charges the bank, it is not a path to ground;
      - the switch-off snubber (Task 5 ruling C4): a resistor whose other end is a private net
        holding nothing but one capacitor, whose other end is PACK_ID. A capacitor passes no
        DC, and it returns to PACK_ID, not AGND, so it is not a path the switch must open.
    Anything else on the net fails. Parts are resolved by MPN and pin NAME, never by designator.
    Returns {"net", "gate_fet", "bleed", "clamp", "snubber"}.
    """
    ctl = _one_by_mpn(fields, "ideal_diode")
    gnd = _pad_named(pads, pinfn, ctl, "GND")
    ctl_pin = _pad_named(pads, pinfn, ctl, "CTL")
    assert len(gnd) == 1 and len(ctl_pin) == 1, f"{ctl}: GND {gnd}, CTL {ctl_pin}"
    net = gnd[0]
    assert ctl_pin[0] == net, f"{ctl}: CTL is on {ctl_pin[0]!r}, not its own GND net {net!r}"
    assert net != "AGND", (
        f"{ctl}'s GND is AGND itself: its 19-32 uA quiescent then drains the pack with SW1 OFF, "
        f"and npf_budget.OFF_DRAIN_UA['ideal_diode'] = 0.0 is false"
    )
    gate_fets, bleed, clamp, snubber, other = [], [], [], [], []
    for ref in sorted(r for r, bp in pads.items() if r != ctl and net in bp.values()):
        prefix = ref.rstrip("0123456789")
        nets = set(pads[ref].values())
        if prefix == "Q":
            g = _pad_named(pads, pinfn, ref, "G")
            s = _pad_named(pads, pinfn, ref, "S")
            d = _pad_named(pads, pinfn, ref, "D")
            if g == ["VBAT"] and set(s) == {"AGND"} and set(d) == {net}:
                gate_fets.append(ref)
                continue
        elif prefix == "R" and nets - {net} == {"PACK_F"}:
            bleed.append(ref)
            continue
        elif prefix == "D" and _pad_named(pads, pinfn, ref, "A") == [net] \
                and _pad_named(pads, pinfn, ref, "K") == ["PACK_ID"]:
            clamp.append(ref)
            continue
        elif prefix == "R" and len(pads[ref]) == 2 and len(nets - {net}) == 1:
            mid = next(iter(nets - {net}))
            on_mid = [r for r, bp in pads.items() if r != ref and mid in bp.values()]
            if len(on_mid) == 1 and on_mid[0].rstrip("0123456789") == "C" \
                    and set(pads[on_mid[0]].values()) == {mid, "PACK_ID"}:
                snubber.append((ref, on_mid[0]))
                continue
        other.append(f"{ref} {pads[ref]}")
    assert not other, (
        f"parts on {ctl}'s GND net {net!r} that are not the VBAT-gated return, a PACK_F bleed "
        f"or the PACK_ID clamp -- each is a path the open switch may not interrupt: {other}"
    )
    assert len(gate_fets) == 1, (
        f"{net!r} must reach AGND through exactly one N-FET gated from VBAT, found {gate_fets}"
    )
    assert len(clamp) == 1 and fields[clamp[0]].get("MPN") == npf_budget.PARTS["gnd_clamp"].mpn, (
        f"{net!r} needs the {npf_budget.PARTS['gnd_clamp'].mpn} clamp to PACK_ID (the GATE "
        f"-0.3 V absolute maximum while SW1 is OFF), found {clamp}"
    )
    return {"net": net, "gate_fet": gate_fets[0], "bleed": set(bleed), "clamp": clamp[0],
            "snubber": snubber}


def test_the_ideal_diode_controller_returns_to_agnd_only_through_the_vbat_gated_fet():
    """Pins the gating OFF_DRAIN_UA["ideal_diode"] = 0.0 and the bleed's budget rest on;
    `_gated_controller_return` has the rules."""
    _ensure_netlist()
    _gated_controller_return(parse_netlist(NETLIST), parse_component_fields(NETLIST),
                             _pin_functions())


def test_gnd_sw_is_snubbed_to_pack_id_with_the_budgeted_values():
    """Task 5 ruling C4: when SW1 opens with a pack seated, the bleed lifts the controller's
    GND in microseconds while its GATE follows through 1.5 M into the FET's ~2 nF (~3 ms), so
    GATE sat up to 0.40 V below GND (simulated) -- past the LTC4412HV's -0.3 V absolute
    maximum. The fix is one series R-C from that GND net to PACK_ID. Pinned by function:
    exactly one, values from npf_budget, and the C rated for the full pack voltage."""
    _ensure_netlist()
    pads, fields = parse_netlist(NETLIST), parse_component_fields(NETLIST)
    values = parse_component_values(NETLIST)
    gated = _gated_controller_return(pads, fields, _pin_functions())
    assert len(gated["snubber"]) == 1, f"expected one GND_SW snubber, found {gated['snubber']}"
    r, c = gated["snubber"][0]
    assert _si_value(values[r]) == pytest.approx(npf_budget.GND_SW_SNUB_R, rel=1e-6), (r, values[r])
    assert _si_value(values[c]) == pytest.approx(npf_budget.GND_SW_SNUB_C, rel=1e-6), (c, values[c])
    assert fields[c].get("Voltage") == "50V", f"{c} sits across up to 8.4 V: {fields[c]}"
    # The BSS138 discharges it when SW1 closes: the 100 ohm bounds that pulse.
    assert npf_budget.gnd_sw_snub_peak_a() <= npf_budget.BSS138_ID_MAX_A


def _off_drain_unbudgeted(pads: dict, fields: dict, pinfn: dict) -> list[str]:
    """The body of the OFF-drain test, separate so a mutated netlist can be fed to it."""
    gated = _gated_controller_return(pads, fields, pinfn)
    role_by_mpn = {p.mpn: role for role, p in npf_budget.PARTS.items()}
    bank_mpn = npf_budget.PARTS["bank_cell"].mpn
    unbudgeted = []
    for ref, by_pad in sorted(pads.items()):
        on = set(by_pad.values())
        if not on & UPSTREAM_NETS:
            continue
        mpn = fields.get(ref, {}).get("MPN", "")
        prefix = ref.rstrip("0123456789")
        if prefix == "C" and mpn != bank_mpn:
            continue
        if mpn == npf_budget.PARTS["pack_conn"].mpn:
            continue
        if on <= _CHAIN_NETS:
            continue
        if prefix == "R" and not mpn:
            # Resistors carry no MPN. Mapped by what they are, not by a net name: the
            # pack-sense divider by its tap; the bleed only if _gated_controller_return
            # proved it returns through the VBAT-gated FET.
            if "PACK_SENSE" in on:
                role = "pack_sense"
            elif ref in gated["bleed"]:
                role = "power_gate"
            else:
                role = None
        else:
            role = role_by_mpn.get(mpn)
        if role not in npf_budget.OFF_DRAIN_UA:
            unbudgeted.append(f"{ref} (MPN {mpn!r}, role {role!r}, nets {sorted(on)})")
    return unbudgeted


def test_every_part_upstream_of_the_switch_is_in_the_off_drain_budget():
    """Spec §4.2: the OFF drain (pack seated, SW1 OFF) is budgeted part by part in
    npf_budget.OFF_DRAIN_UA. Every part with a pad on PACK_RAW, PACK_F or VHOLD must map
    to a role in that budget, so a part added later cannot drain the pack unaccounted.

    Exempt, and why:
      - capacitors other than the bank cells: no DC path (their insulation is counted as
        `entry_c` where it matters, the one ceramic across the full pack voltage);
      - series elements -- parts whose every pad is on the pack-to-bank chain (ferrite,
        P-FET, inrush resistor, gate-source resistor): current through them lands on a
        downstream node whose own drain is counted. VBAT is not on that chain: a part
        bridging the chain to VBAT is not exempt. SW1 itself is not exempt either -- it is
        budgeted, as `sw1` (its open-contact insulation);
      - the pack connector: it is the source's own terminal.
    The LTC4412HV's 0.0 and the bleed's mapping to `power_gate` hold only because
    `_gated_controller_return` passes first.
    """
    _ensure_netlist()
    unbudgeted = _off_drain_unbudgeted(parse_netlist(NETLIST), parse_component_fields(NETLIST),
                                       _pin_functions())
    assert not unbudgeted, "parts upstream of SW1 outside the OFF-drain budget:\n  " + "\n  ".join(unbudgeted)


#: NON_SWITCHING lists ICs. Its own comment exempts these roles: "Discrete FETs, passives
#: and the SAB array are not listed: they have no internal circuitry that could switch."
_DISCRETE_ROLES = {"ideal_diode_fet", "power_gate", "bank_balance", "gnd_clamp"}


def _sheet_refs(*sheets: str) -> set[str]:
    text = NETLIST.read_text()
    refs = set()
    for m in re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\)(.*?)\(sheetpath\s+\(names\s+"([^"]*)"\)', text, re.S):
        if any(sheet in m.group(3) for sheet in sheets):
            refs.add(m.group(1))
    assert refs, f"found no component on {sheets} -- the sheetpath parse is wrong"
    return refs


def test_every_power_sheet_ic_is_certified_non_switching():
    """The spec's anti-goal: no new part may carry an oscillator or a charge pump. Every
    U/Q part on the power sheet -- and, since the swap marker (plan Task 4), on the detector
    sheet, where its comparator and switch live -- whose MPN is one this design selected
    (npf_budget.PARTS) is either certified in NON_SWITCHING or is a discrete/array role that
    has no internal circuitry to switch. The marker's two ICs must be among those checked,
    so the detector half cannot pass vacuously."""
    _ensure_netlist()
    fields = parse_component_fields(NETLIST)
    role_by_mpn = {p.mpn: role for role, p in npf_budget.PARTS.items()}
    checked, offenders = [], []
    for ref in sorted(_sheet_refs("power", "detector")):
        if ref.rstrip("0123456789") not in ("U", "Q"):
            continue
        mpn = fields.get(ref, {}).get("MPN", "")
        role = role_by_mpn.get(mpn)
        if role is None or role in _DISCRETE_ROLES:
            continue
        checked.append(ref)
        if mpn not in npf_budget.NON_SWITCHING:
            offenders.append(f"{ref} ({mpn})")
    assert checked, "no power-sheet IC from npf_budget.PARTS was found -- the check is vacuous"
    checked_mpns = {fields[ref]["MPN"] for ref in checked}
    for role in ("marker_comparator", "marker_switch"):
        assert npf_budget.PARTS[role].mpn in checked_mpns, f"the {role} was not checked"
    assert not offenders, f"power-sheet ICs not certified non-switching: {offenders}"


# ---------------------------------------------------------------------------------------
# Battery gauge on the 2S pack (spec 2026-12-06 §4.3). Parts are resolved by the nets they
# bridge and by value, never by designator.
# ---------------------------------------------------------------------------------------
#: The single-cell design's own worst-case-bright LED current: (4.2 V - Vf 2.2 V typ -
#: Vsat 0.25 V typ) / 392 ohm, from gen_tilt_indicators.py's "GAUGE-LED SERIES RESISTOR".
_GAUGE_LED_VF_TYP_V = 2.2     # Kingbright APT3216SGC datasheet, VF typ @ IF=20 mA
_GAUGE_VSAT_TYP_V = 0.25      # LM339 VOL typ at ISINK<=4 mA (TI SNOSBJ3E)
_GAUGE_LED_I_AT_FULL_1S_A = (4.2 - _GAUGE_LED_VF_TYP_V - _GAUGE_VSAT_TYP_V) / 392.0


def test_gauge_reads_two_cell_thresholds_from_the_netlist():
    """Realized thresholds, from the netlist's own VBAT -> VBAT_SENSE -> AGND divider and the
    three +3V0REF ladder dividers, equal npf_budget.gauge_thresholds_v() within 0.5 %."""
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    _, r_hi = _part_between(pads, values, "VBAT", "VBAT_SENSE", "R")
    _, r_lo = _part_between(pads, values, "VBAT_SENSE", "AGND", "R")
    scale = (r_hi + r_lo) / r_lo
    realized = []
    for n in (1, 2, 3):
        tap = f"GAUGE{n}_REF"
        _, ladder_hi = _part_between(pads, values, "+3V0REF", tap, "R")
        _, ladder_lo = _part_between(pads, values, tap, "AGND", "R")
        realized.append(npf_budget.V_REF3V0 * ladder_lo / (ladder_lo + ladder_hi) * scale)
    expected = npf_budget.gauge_thresholds_v()
    for n, (got, want) in enumerate(zip(realized, expected), start=1):
        assert got == pytest.approx(want, rel=0.005), f"GAUGE{n}: realized {got:.3f} V, budget {want:.3f} V"
    assert realized == sorted(realized), "GAUGE1 must be the lowest threshold (the swap cue)"


def _symbol_libs(path) -> dict[str, str]:
    """{reference: symbol library} from each component's `(libsource (lib ...))`, e.g.
    {"R57": "Device", "U15": "Comparator"}: what a part is, not what its designator says."""
    text = Path(path).read_text()
    starts = list(re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\)', text))
    out = {}
    for i, m in enumerate(starts):
        block = text[m.end(): starts[i + 1].start() if i + 1 < len(starts) else len(text)]
        ls = re.search(r'\(libsource\s+\(lib\s+"([^"]*)"\)', block)
        out[m.group(1)] = ls.group(1) if ls else ""
    return out


def _vbat_sense_inputs(pads: dict, fields: dict, pinfn: dict, libs: dict) -> list[tuple[str, str]]:
    """Every comparator input on VBAT_SENSE, as (ref, pin): each pad on the net whose symbol is
    not from KiCad's `Device` library (the passives), as hardware/spice/tolerance.py decides it.
    npf_budget carries input currents for the LM339DR only, so any other active part there
    is an error here, not a silent zero."""
    found = sorted((ref, pin) for ref, by_pad in pads.items() for pin, net in by_pad.items()
                   if net == "VBAT_SENSE" and libs.get(ref) != "Device")
    for ref, pin in found:
        assert fields[ref].get("MPN") == "LM339DR", f"{ref}.{pin} on VBAT_SENSE: {fields[ref]}"
        assert pinfn.get((ref, pin)) in ("-", "+"), f"{ref}.{pin} is {pinfn.get((ref, pin))!r}, not an input"
    return found


def test_the_swap_cue_counts_every_comparator_input_on_vbat_sense():
    """Fab-prep Task 9b. GAUGE1's worst-case cue carries the input current of every comparator
    input on VBAT_SENSE, counted here from the netlist (it was one; the netlist has three: each
    gauge channel's IN-). With 69.8k/10.0k the corners are pinned (derived from datasheet
    bounds, not measured): 6.678 V at 25 C, 6.612 V over 0-70 C -- above the 6.516 V the owner
    accepted on 2026-12-06. From 6.612 V an end-of-life bank carries 10 mA for 13.20 s
    (11.63 s until 2026-12-12, when +5V5 came down to 5.434 V nominal and V_min_LDO with it).
    Fab-prep Task 5 fix round 1 (U4 is the REF30E, ruling 1, 2026-12-07) moved these from
    6.671 / 6.589 V and 11.26 s: the REF30E's 0.1 % / 15 ppm/C replace the REF30's 0.2 % /
    50 ppm/C. 11.26 s was the figure the owner accepted on 2026-12-07; both later figures are longer.
    At the datasheet-maximum load (sum of LOAD_MA) it is still >= 15 s."""
    _ensure_netlist()
    pads, fields, pinfn = parse_netlist(NETLIST), parse_component_fields(NETLIST), _pin_functions()
    libs = _symbol_libs(NETLIST)
    assert libs["R57"] == "Device" and libs["R58"] == "Device"
    inputs = _vbat_sense_inputs(pads, fields, pinfn, libs)
    n = len(inputs)
    assert n == 3, f"comparator inputs on VBAT_SENSE: {inputs}"
    cue_25 = npf_budget.gauge1_cue_min_v(n, "25C")
    cue = npf_budget.gauge1_cue_min_v(n, "0-70C")
    assert cue_25 == pytest.approx(6.6779, abs=0.0005)
    assert cue == pytest.approx(6.6118, abs=0.0005)
    assert cue > 6.516
    assert npf_budget.holdover_eol_s(cue, 0.010) == pytest.approx(13.20, abs=0.02)
    assert npf_budget.holdover_eol_s(cue, 0.00594) == pytest.approx(22.92, abs=0.02)
    i_ds = sum(npf_budget.LOAD_MA.values()) * 1e-3
    assert npf_budget.holdover_eol_s(cue, i_ds) >= npf_budget.T_HOLD_SWAP_S
    assert npf_budget.holdover_eol_s(npf_budget.v_start(), npf_budget.design_load_a()) >= npf_budget.T_HOLD_SWAP_S
    # Control: one more LM339 input on the net is counted, and a non-comparator part is refused.
    ref, _ = inputs[0]
    spare = next(p for p, net in pads[ref].items() if net != "VBAT_SENSE" and pinfn.get((ref, p)) in ("-", "+"))
    more = {r: dict(bp) for r, bp in pads.items()}
    more[ref][spare] = "VBAT_SENSE"
    assert len(_vbat_sense_inputs(more, fields, pinfn, libs)) == n + 1
    other = next(r for r in pads if fields.get(r, {}).get("MPN") == "MCP6004-I/SL")
    more = {r: dict(bp) for r, bp in pads.items()}
    more[other][next(iter(more[other]))] = "VBAT_SENSE"
    with pytest.raises(AssertionError):
        _vbat_sense_inputs(more, fields, pinfn, libs)


def test_gauge_led_current_stays_inside_the_leds_rating_at_a_full_pack():
    """Each gauge LED's series resistor (found as the R between TEST_BTN and the LED anode)
    gives, at a full 8.4 V pack, the current the single-cell design gave at 4.2 V -- no more
    (the comparator's tabulated sink point and the LED rating are the ceiling) and not
    meaningfully less (the bars must stay as bright as they were)."""
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    leds = [ref for ref, v in values.items() if v == "APT3216SGC"]
    assert len(leds) == 3, f"expected three gauge LEDs, found {sorted(leds)}"
    for led in leds:
        anode_net = next(net for pad, net in pads[led].items() if net.startswith("GAUGE") and net.endswith("_LED_A"))
        _, r = _part_between(pads, values, "TEST_BTN", anode_net, "R")
        i_full = (npf_budget.V_PACK_MAX - _GAUGE_LED_VF_TYP_V - _GAUGE_VSAT_TYP_V) / r
        assert i_full <= _GAUGE_LED_I_AT_FULL_1S_A * 1.01, (
            f"{anode_net}: {i_full*1e3:.2f} mA at 8.4 V exceeds the single-cell design's "
            f"{_GAUGE_LED_I_AT_FULL_1S_A*1e3:.2f} mA")
        assert i_full >= _GAUGE_LED_I_AT_FULL_1S_A * 0.95, f"{anode_net}: {i_full*1e3:.2f} mA is dimmer than before"


# ---------------------------------------------------------------------------------------
# The swap marker (spec 2026-12-06 §6, plan Task 4): 0.125 V on TILT_OUT while no pack is
# seated and for T_hold after one is. Every part is found by MPN (npf_budget.PARTS), by the
# nets it bridges and by its pin NAMES -- never by designator or pin number.
# ---------------------------------------------------------------------------------------
def _marker_parts():
    _ensure_netlist()
    pads, values = parse_netlist(NETLIST), parse_component_values(NETLIST)
    fields, pinfn = parse_component_fields(NETLIST), _pin_functions()
    cmp_ref = _one_by_mpn(fields, "marker_comparator")
    sw_ref = _one_by_mpn(fields, "marker_switch")
    return pads, values, fields, pinfn, cmp_ref, sw_ref


def _named(pads, pinfn, ref, name) -> str:
    nets_ = _pad_named(pads, pinfn, ref, name)
    assert len(nets_) == 1, f"{ref}: expected one pin named {name!r}, found nets {nets_}"
    return nets_[0]


def _output_buffer(pads, fields) -> str:
    """The MCP6004 whose output drives BUF_OUT (the unity buffer ahead of the 100 ohm)."""
    hits = [ref for ref in _mpn_refs(fields, "MCP6004-I/SL") if "BUF_OUT" in pads[ref].values()]
    assert len(hits) == 1, f"expected one MCP6004 on BUF_OUT, found {hits}"
    return hits[0]


def test_output_buffer_input_is_switched_between_out_filt_and_the_marker():
    """Spec §6.2 'output override': the marker reaches the BNC through the existing buffer,
    its 100 ohm and its clamps. The buffer's +in (MCP6004 unit 4, pin 12) is BUF_IN, the
    SPDT's common; the normally-closed throw is OUT_FILT (normal operation needs no drive on
    SWAP), the normally-open throw MARK_V, and SWAP is the select."""
    pads, _values, fields, pinfn, _cmp, sw = _marker_parts()
    buf = _output_buffer(pads, fields)
    assert pads[buf]["12"] == "BUF_IN", f"{buf} +in (pin 12) is on {pads[buf]['12']!r}, not BUF_IN"
    assert _named(pads, pinfn, sw, "COM") == "BUF_IN"
    assert _named(pads, pinfn, sw, "NC") == "OUT_FILT"
    assert _named(pads, pinfn, sw, "NO") == "MARK_V"
    assert _named(pads, pinfn, sw, "IN") == "SWAP"
    on_buf_in = sorted(ref for ref, by_pad in pads.items() if "BUF_IN" in by_pad.values())
    assert on_buf_in == sorted([buf, sw]), f"BUF_IN must join only the buffer and the switch, has {on_buf_in}"


def test_marker_level_divider_comes_from_the_reference():
    """The marker level is a +3V0REF divider (spec §6.1: derived from +3V0REF as the pedestal
    is), realizing 0.125 V within 5 mV, with npf_budget's MARK_R_HI / MARK_R_LO."""
    pads, values, *_ = _marker_parts()
    _, r_hi = _part_between(pads, values, "+3V0REF", "MARK_V", "R")
    _, r_lo = _part_between(pads, values, "MARK_V", "AGND", "R")
    assert (r_hi, r_lo) == (npf_budget.MARK_R_HI, npf_budget.MARK_R_LO)
    v = npf_budget.V_REF3V0 * r_lo / (r_hi + r_lo)
    assert v == pytest.approx(0.125, abs=0.005), f"marker divider realizes {v*1e3:.2f} mV"


def test_marker_logic_is_powered_from_the_held_up_rail():
    """Spec §6.2: powered from the held-up rail (downstream of SW1), so it works throughout
    a swap and is off when the device is off -- +5V5, never VBAT / VHOLD / PACK_F."""
    pads, _values, _fields, pinfn, cmp_ref, sw = _marker_parts()
    assert _named(pads, pinfn, cmp_ref, "VCC") == "+5V5"
    assert _named(pads, pinfn, cmp_ref, "VEE") == "AGND"
    assert _named(pads, pinfn, sw, "VCC") == "+5V5"
    assert _named(pads, pinfn, sw, "GND") == "AGND"
    assert _named(pads, pinfn, sw, "V-") == "AGND", "single supply: the switch's V- is ground"


def test_pack_present_comparator_matches_the_budget():
    """Channel A is npf_budget's pack-present comparator: inverting, PACK_SENSE on IN-, the
    +3V0REF reference node on IN+ with positive feedback from the output, so its output
    (PACK_ABSENT) is high while no pack is seated. Resistors equal npf_budget's."""
    pads, values, _fields, pinfn, cmp_ref, _sw = _marker_parts()
    assert _named(pads, pinfn, cmp_ref, "INA-") == "PACK_SENSE"
    ref_node = _named(pads, pinfn, cmp_ref, "INA+")
    assert _named(pads, pinfn, cmp_ref, "OUTA") == "PACK_ABSENT"
    _, r_hi = _part_between(pads, values, "+3V0REF", ref_node, "R")
    _, r_lo = _part_between(pads, values, ref_node, "AGND", "R")
    _, r_fb = _part_between(pads, values, "PACK_ABSENT", ref_node, "R")
    assert (r_hi, r_lo, r_fb) == (npf_budget.PACK_REF_R_HI, npf_budget.PACK_REF_R_LO,
                                  npf_budget.PACK_REF_R_FB)


def test_hold_timer_values_match_the_budget():
    """npf_budget's hold timer, as built: PACK_ABSENT charges HOLD through the set diode
    (anode PACK_ABSENT, cathode HOLD) and HOLD_R in parallel; HOLD_C from HOLD to AGND;
    channel B asserts SWAP while HOLD is above the 1.00M/249k divider of +5V5."""
    pads, values, fields, pinfn, cmp_ref, _sw = _marker_parts()
    _, r = _part_between(pads, values, "PACK_ABSENT", "HOLD", "R")
    assert r == npf_budget.HOLD_R
    _, c = _part_between(pads, values, "HOLD", "AGND", "C")
    assert c == pytest.approx(npf_budget.HOLD_C)
    diodes =[ref for ref, by_pad in pads.items()
              if ref.startswith("D") and set(by_pad.values()) == {"PACK_ABSENT", "HOLD"}]
    assert len(diodes) == 1, f"expected one set diode across PACK_ABSENT/HOLD, found {diodes}"
    d = diodes[0]
    assert fields[d]["MPN"] == npf_budget.PARTS["hold_diode"].mpn
    assert _named(pads, pinfn, d, "A") == "PACK_ABSENT", "the set diode must charge HOLD"
    assert _named(pads, pinfn, d, "K") == "HOLD", "the set diode must charge HOLD"

    assert _named(pads, pinfn, cmp_ref, "INB+") == "HOLD"
    th = _named(pads, pinfn, cmp_ref, "INB-")
    assert _named(pads, pinfn, cmp_ref, "OUTB") == "SWAP"
    _, th_hi = _part_between(pads, values, "+5V5", th, "R")
    _, th_lo = _part_between(pads, values, th, "AGND", "R")
    assert (th_hi, th_lo) == (npf_budget.HOLD_TH_R_HI, npf_budget.HOLD_TH_R_LO)
    assert th_lo / (th_hi + th_lo) == pytest.approx(npf_budget.HOLD_TH_RATIO)


#: SLVSE13J Table 4-1, SOT-23 (DBV) column: OUT is pin 1. The stock KiCad symbol leaves that
#: pin unnamed, so it alone is identified by number; every other pin is read by name.
_TLV7041_OUT_PIN = "1"


def test_rail_failure_override_reads_vbat_against_the_reference_and_sinks_the_marker():
    """Task 5 ruling C1: an exhausted holdover must read dead (< 50 mV), not as a swap. A
    TLV7041 open-drain comparator compares VBAT (through npf_budget's 0.1 % divider) with
    +3V0REF and, below the trip, sinks MARK_V -- the marker level -- to AGND. Pinned by
    function: the divider tap on IN+, the reference on IN-, the open drain on MARK_V (so the
    override acts only through the SPDT's NO throw, never on the normal signal), supplied
    from +5V5/AGND (downstream of SW1: nothing new draws from the pack while OFF), and the
    trip the netlist's own values realize inside npf_budget's window."""
    pads, values, fields, pinfn, _cmp, _sw = _marker_parts()
    u = _one_by_mpn(fields, "rail_fail_comparator")
    assert pads[u][_TLV7041_OUT_PIN] == "MARK_V", f"{u} OUT (pin 1) is on {pads[u]['1']!r}"
    assert _named(pads, pinfn, u, "-") == "+3V0REF"
    tap = _named(pads, pinfn, u, "+")
    assert _named(pads, pinfn, u, "V+") == "+5V5"
    assert _named(pads, pinfn, u, "V-") == "AGND"
    _, r_hi = _part_between(pads, values, "VBAT", tap, "R")
    _, r_lo = _part_between(pads, values, tap, "AGND", "R")
    assert (r_hi, r_lo) == (npf_budget.RAIL_FAIL_R_HI, npf_budget.RAIL_FAIL_R_LO)
    on_tap = sorted(r for r, bp in pads.items() if tap in bp.values())
    assert len(on_tap) == 3, f"{tap} must hold only the divider and IN+, has {on_tap}"
    for ref in on_tap:
        if ref != u:
            assert fields[ref].get("Tolerance") == "0.1%", f"{ref}: {fields[ref]}"
    trip = npf_budget.V_REF3V0 * (r_hi + r_lo) / r_lo
    assert npf_budget.rail_fail_trip_floor_v() < trip < npf_budget.v_min_ldo(), (
        f"nominal trip {trip:.4f} V outside the window "
        f"{npf_budget.rail_fail_trip_floor_v():.4f}..{npf_budget.v_min_ldo():.4f} V"
    )
    # MARK_V carries nothing new but this output: the override is the only sink added.
    on_mark = sorted(r for r, bp in pads.items() if "MARK_V" in bp.values())
    assert u in on_mark and len(on_mark) == 4, (
        f"MARK_V should hold the marker divider (2 R), the SPDT and the override: {on_mark}"
    )


#: LTC1966 ZIN(diff) = 8 Mohm TYPICAL (Electrical Characteristics, p.3, as cited in
#: gen_tilt_detector.py). No minimum is specified; this is the figure the ruling's in-band
#: gain condition is evaluated at.
_LTC1966_ZIN_TYP = 8e6


def _coupling_gain(c: float, f: float, zin: float = _LTC1966_ZIN_TYP) -> float:
    wt = 2 * math.pi * f * c * zin
    return wt / math.sqrt(1 + wt * wt)


def test_ltc1966_coupling_caps_are_0p1uf_and_keep_in_band_gain_within_one_percent():
    """Task 5 ruling C3: the three coupling caps went 1 uF -> 0.1 uF so a pack swap's +5V5
    step settles under 10 mV at both JP2 full-scale settings. Each LTC1966's IN1 carries
    exactly one capacitor, 0.1 uF; against ZIN 8 Mohm typ that is a 0.199 Hz corner, and the
    in-band gain at 2 Hz and 10 Hz moves by < 1 % from the 1 uF design -- at nominal Cc and at
    its -10 % tolerance."""
    _ensure_netlist()
    pads, values, fields = parse_netlist(NETLIST), parse_component_values(NETLIST), \
        parse_component_fields(NETLIST)
    pinfn = _pin_functions()
    ltcs = _mpn_refs(fields, "LTC1966CMS8#PBF")
    assert len(ltcs) == 3, f"expected three LTC1966, found {ltcs}"
    for u in ltcs:
        in1 = _named(pads, pinfn, u, "IN1")
        caps = _refs_on_net(pads, in1, "C")
        assert len(caps) == 1, f"{u} IN1 ({in1}) must be fed by one coupling cap, has {caps}"
        c = _si_value(values[caps[0]])
        assert c == pytest.approx(0.1e-6), f"{caps[0]} is {values[caps[0]]}, not 0.1uF"
        for f in (2.0, 10.0):
            for cc in (c, 0.9 * c):
                change = 1 - _coupling_gain(cc, f) / _coupling_gain(1e-6, f)
                assert abs(change) < 0.01, (
                    f"{caps[0]} at {cc*1e6:.2f} uF moves the {f:g} Hz gain {change*100:.2f} %"
                )
