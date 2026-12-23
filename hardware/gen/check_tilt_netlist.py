"""Parse hardware/tilt/tilt.net and expose its connectivity as {reference: {pad: net}} --
a COMPONENT-keyed view, deliberately NOT wl-sync's own check_mule_netlist.py::parse_netlist()
NET-keyed shape ({net_name: [Node, ...]}). Said up front, not two paragraphs in: the parsing
TECHNIQUE below mirrors wl-sync's (same regexes, same reasoning -- see "PARSING TECHNIQUE"
below), but the RETURN SHAPE is a considered divergence, not an inconsistency -- see "RETURN
SHAPE" below for why a PCB generator specifically wants this project's own shape instead.

Why this exists at all, not just the regex inline in tests/test_netlist.py: `tests/
test_netlist.py`'s own `nets()` helper only proves a net NAME appears somewhere in the
design -- it cannot tell "+3V0REF exists" from "+3V0REF exists and the accelerometer is
actually on it". Answering that needs node-level connectivity (which reference's which pad
lands on which net), which is what `parse_netlist()` below provides. Task 10's PCB generator
imports this module directly rather than re-implementing the parse, so the ratsnest it
builds matches the schematic exactly and a change to the netlist export format only needs
fixing in one place.

PARSING TECHNIQUE -- mirrors `../wl-sync/hardware/gen/check_mule_netlist.py` (read first,
per this task's own brief): same `\\s+`-tolerant regexes, for the same reason: KiCad 10.0.5
pretty-prints a netlist's `(nets ...)` section across many lines, not the single-line
`(net (code "1") (name "FOO"))` form older tooling (and a naive literal-space regex) expects.
Confirmed against a real `kicad-cli sch export netlist --format kicadsexpr` run on this
project's own hardware/tilt/tilt.kicad_sch: the literal-space pattern parses zero nets from
a file containing 89 of them.

RETURN SHAPE -- deliberately differs from wl-sync's own `parse_netlist()` (which returns
`{net_name: [Node, ...]}`, a net-keyed view): this one returns `{reference: {pad: net}}`, a
component-keyed view, because that's what a PCB generator (Task 10) actually consumes -- for
each footprint it places, and each of that footprint's own numbered pads, which net must that
pad be assigned. A net-keyed view would make Task 10 re-invert this same data itself; a
component-keyed one does not.

**Gotcha (this task's brief, confirmed empirically):** `kicad-cli sch export netlist` writes
each node's `pinfunction` as `"{pin name}_{pin number}"`, never the bare pin name -- e.g. the
ADXL354's `TEMP` pin, at pin number `4`, exports `(pinfunction "TEMP_4")`. `parse_netlist()`
below keys its inner dict by PIN NUMBER (the `pad` key, matching a PCB footprint's own pad
numbering), not by pin name or pinfunction, which sidesteps this gotcha entirely for callers of
`parse_netlist()` itself -- but anything that greps the raw netlist text for a bare pin name (as
opposed to using this module) will still hit it.

Usage:
    from check_tilt_netlist import parse_netlist, parse_component_values
    pads = parse_netlist("hardware/tilt/tilt.net")   # {"U5": {"11": "+3V0REF", ...}, ...}
    values = parse_component_values("hardware/tilt/tilt.net")  # {"U5": "ADXL354C", ...}
    fields = parse_component_fields("hardware/tilt/tilt.net")  # {"U3": {"MPN": ...}, ...}

Regenerate the netlist this reads via:
    kicad-cli sch export netlist --format kicadsexpr -o hardware/tilt/tilt.net \\
        hardware/tilt/tilt.kicad_sch
"""
from __future__ import annotations

import re
from pathlib import Path

DEFAULT_NET_PATH = Path(__file__).resolve().parent.parent / "tilt" / "tilt.net"

# Same shape as wl-sync's check_mule_netlist.py's own _NET_RE/_NODE_RE -- \s+ (not a literal
# space) between every s-expression token, which is what survives KiCad 10.0.5's multi-line
# pretty-printing. Do not "simplify" these back to literal spaces; see module docstring.
_NET_RE = re.compile(r'\(net\s+\(code\s+"(\d+)"\)\s+\(name\s+"([^"]*)"\)')
_NODE_RE = re.compile(
    r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)'
    r'(?:\s+\(pinfunction\s+"([^"]*)"\))?\s+\(pintype\s+"([^"]+)"\)\s*\)'
)
# A component's top-level Value sits immediately after its own (ref ...) -- and ONLY there.
# A (comp ...) block also contains OTHER (property (name "Sheetname") (value "...")) /
# (name "Sheetfile") / (name "ki_keywords") entries later in the same block, each of which is
# also, textually, a "(value "...")" occurrence; anchoring to "(ref ...) immediately followed by
# (value ...)" selects only the real top-level Value (mirrors wl-sync's own
# parse_component_values() docstring, which hit this the hard way first).
_COMP_REF_VALUE_RE = re.compile(r'\(ref\s+"([^"]+)"\)\s*\(value\s+"([^"]*)"\)')


def parse_netlist(path: str | Path) -> dict[str, dict[str, str]]:
    """Parse a `kicad-cli sch export netlist --format kicadsexpr` file into
    {reference: {pad_number: net_name}} -- for every component reference in the design, which
    net each of its numbered pads lands on. This is the connectivity source of truth Task 10's
    PCB generator imports rather than re-deriving.

    Raises AssertionError (not a silent empty result) if:
      - the file has no `(nets ...)` section at all,
      - a `(nets ...)` section exists but zero `(net ...)` blocks are found in it (the export
        format changed again -- see module docstring), or
      - the same (reference, pad) pair is claimed by two different net names (a real pad can
        only be on one net; this would mean either a parsing bug or a genuinely shorted design,
        and either way should fail loudly rather than silently pick one).
    """
    text = Path(path).read_text()
    nets_start = text.find("(nets")
    assert nets_start != -1, f"{path}: no (nets ...) section in netlist"
    body = text[nets_start:]

    net_matches = list(_NET_RE.finditer(body))
    assert net_matches, (
        f"{path}: parsed zero (net ...) blocks from a (nets ...) section that exists -- the "
        f"export format has changed again. Fix the regex, do not weaken callers of this "
        f"function to compensate."
    )

    result: dict[str, dict[str, str]] = {}
    for idx, m in enumerate(net_matches):
        net_name = m.group(2)
        block_start = m.end()
        block_end = net_matches[idx + 1].start() if idx + 1 < len(net_matches) else len(body)
        block = body[block_start:block_end]
        for ref, pin, _pinfunction, _pintype in _NODE_RE.findall(block):
            pads = result.setdefault(ref, {})
            assert pin not in pads or pads[pin] == net_name, (
                f"{path}: {ref} pad {pin} is claimed by two different nets "
                f"({pads.get(pin)!r} and {net_name!r})"
            )
            pads[pin] = net_name
    return result


def parse_component_values(path: str | Path) -> dict[str, str]:
    """Return {reference: Value field text}, e.g. {"U5": "ADXL354C", "R12": "10.0k"}, from
    each component's own top-level `(comp (ref "X") (value "Y") ...)` in the exported netlist.

    Exists so callers can identify a component by what it IS (its Value) rather than by a
    hardcoded reference designator -- the exact "U#"/"R#"/... a given part receives depends on
    `ref_start` seeding from whichever sibling sheets were generated first (see kicad_sch.py's
    own `find_max_refs()` and its module-level comment), so it is not a stable identity to hang
    a test on across regenerations.
    """
    text = Path(path).read_text()
    out: dict[str, str] = {}
    for ref, value in _COMP_REF_VALUE_RE.findall(text):
        assert ref not in out, f"{path}: duplicate component reference in netlist: {ref!r}"
        out[ref] = value
    return out


# One `(field (name "X") "value")` entry, or `(field (name "X"))` with no value at all -- KiCad
# 10 writes an empty field that way (e.g. a blank Datasheet), and it must read back as "" rather
# than vanish, so a caller can tell "field present but blank" from "field absent".
_FIELD_RE = re.compile(r'\(field\s+\(name\s+"([^"]*)"\)\s*(?:"((?:[^"\\]|\\.)*)")?\s*\)')
_COMP_START_RE = re.compile(r'\(comp\s+\(ref\s+"([^"]+)"\)')


def parse_component_fields(path: str | Path) -> dict[str, dict[str, str]]:
    """Return {reference: {field name: value}} from each component's own `(fields ...)` block,
    e.g. {"U3": {"MPN": "LP2951ACM/NOPB", "Manufacturer": "Texas Instruments", ...}}.

    The `(fields ...)` block is where KiCad exports a symbol's user fields -- MPN,
    Manufacturer, and the hidden parameters (Tolerance, Voltage, ...) the BOM reads -- as
    opposed to the `(property ...)` entries later in the same `(comp ...)` block, which
    duplicate some of them and add sheet bookkeeping (Sheetname, ki_keywords). Only the
    `(fields ...)` block is read. Each block is bounded by the next `(comp (ref ...` so a
    component with no `(fields ...)` cannot borrow its neighbour's.
    """
    text = Path(path).read_text()
    starts = list(_COMP_START_RE.finditer(text))
    out: dict[str, dict[str, str]] = {}
    for i, m in enumerate(starts):
        ref = m.group(1)
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        block = text[m.end():end]
        fields_at = block.find("(fields")
        props_at = block.find("(libsource")
        assert ref not in out, f"{path}: duplicate component reference in netlist: {ref!r}"
        if fields_at < 0:
            out[ref] = {}
            continue
        fields_text = block[fields_at:props_at if props_at > fields_at else len(block)]
        out[ref] = {name: (value or "") for name, value in _FIELD_RE.findall(fields_text)}
    return out


def main() -> int:
    import sys

    net_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NET_PATH
    if not net_path.exists():
        print(f"error: {net_path} does not exist. Regenerate with:")
        print(
            "  kicad-cli sch export netlist --format kicadsexpr -o hardware/tilt/tilt.net "
            "hardware/tilt/tilt.kicad_sch"
        )
        return 1
    pads = parse_netlist(net_path)
    values = parse_component_values(net_path)
    all_nets = {net for by_pad in pads.values() for net in by_pad.values()}
    print(f"parsed {len(pads)} component references, {len(all_nets)} distinct nets from {net_path}")
    print(f"parsed {len(values)} component values")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
