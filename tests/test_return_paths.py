"""Every conductive path between this box's analog ground and the outside world, by construction.

fab-prep Task 8, from a lesson `wl-juicer` paid for: its BNC optocouplers' cable side sat on a
floating internal 0 V, and an earthed bench cable (scope, SWD) bonded that 0 V to earth during
commissioning, so the board would have passed every bench test with the fault in it. A bench
cannot see a floating-ground fault when the bench is what grounds it. So the topology is
asserted here, from the exported netlist and the committed board, and never measured.

What this design says, read 2026-12-06 from its own documents and schematic:

- `docs/interface-note.md`, the contract: BNC, single-ended, "**Shield is signal return** -- a
  direct bond, not through a series resistor"; grounding "**Floating.** Battery only"; and
  "The pack's − terminal is the board's `AGND`" (the NP-F pack connector), with the owner's
  ruling of 2026-12-06 that only port-less packs are used, so the pack is not a path onward.
- `docs/superpowers/specs/2026-08-17-wl-shook-4layer-emc-design.md` Sec.2.2 and Sec.4.1: the
  copper-foil liner gets ONE soldered tie to board ground, "co-located with the BNC shell bond,
  so ... no loop can form inside the box"; "**No chassis bond, no earth reference, no netted
  mounting holes.**"
- `hardware/gen/gen_shook_detector.py`: the BNC is `Connector:Conn_Coaxial`, pin `In` on the
  output net, pin `Ext` (shield) on `AGND` directly; the liner tie is a `Connector:TestPoint`
  valued "SHIELD tie (foil liner)" on `AGND`.
- `hardware/gen/gen_shook_pcb.py` `MOUNTING_HOLE_FP`: the four captive-bolt holes carry no pad
  and no net, because the bolts go to the chair.
- The schematic carries two 3-pin jumpers (`Jumper:Jumper_3_Bridged12`) with one pin on `AGND`:
  the accelerometer range and full-scale selects. They are configuration links inside the
  sealed box, shunted or solder-bridged, and nothing outside the box reaches them. They are
  modelled as bonds (pin 2 to pin 1, or pin 2 to pin 3) when `AGND`'s node is computed, so a
  jumper that carried `AGND` onto an external part would still be caught.

So the designed external connections of `AGND` are exactly three: the BNC shield, the pack's
- terminal, and the one liner tie. These tests assert exactly that, and nothing is identified
by designator: the BNC is the coaxial connector, its shield is the pin named `Ext`, the pack
connector is the part carrying `npf_budget.PARTS["pack_conn"]`'s MPN, the holes are the
board's footprints with no schematic symbol. Each check is a function that returns its
problems, and each has a positive control: the netlist or board text, mutated, must fail it.
"""
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hardware.gen import npf_budget  # noqa: E402
from hardware.gen.check_shook_netlist import (  # noqa: E402
    _NODE_RE,
    parse_component_fields,
    parse_netlist,
)
from hardware.gen.kicad_pcb import _find_balanced  # noqa: E402
from tests.test_netlist import NETLIST, _ensure_netlist  # noqa: E402
from wl_xshook.geometry import BOLT_XY_MM  # noqa: E402

BOARD = REPO_ROOT / "hardware/shook/shook.kicad_pcb"
GROUND = "AGND"

#: Symbol libraries whose parts put a conductor where something outside the board can touch
#: it: connectors and test points (wired or soldered to from outside), and switches (their
#: actuators are on the panel). Jumpers are not in this set -- see the module docstring.
EXTERNAL_LIBS = {"Connector", "Connector_Generic", "Switch"}


# ---------------------------------------------------------------------------
# Reading the netlist by function
# ---------------------------------------------------------------------------
def _libsources(text: str) -> dict[str, tuple[str, str, str]]:
    """{ref: (lib, part, value)} from each `(comp ...)` block's own `(libsource ...)`."""
    out = {}
    # KiCad 10 pretty-prints `(comp` and `(ref` on separate lines, hence \s, not a space.
    for m in re.finditer(r'\(comp\s', text):
        block = _find_balanced(text, m.start())
        ref = re.search(r'\(ref\s+"([^"]+)"\)', block).group(1)
        value = re.search(r'\(ref\s+"[^"]+"\)\s*\(value\s+"([^"]*)"\)', block).group(1)
        lib = re.search(r'\(libsource\s+\(lib\s+"([^"]*)"\)\s+\(part\s+"([^"]*)"\)', block)
        out[ref] = (lib.group(1), lib.group(2), value)
    assert out, "parsed no (comp ...) blocks -- the export format changed; fix the parser"
    return out


def _pin_names(text: str) -> dict[tuple[str, str], str]:
    """{(ref, pin): pin name}, from `(pinfunction "NAME_PIN")` (the number suffix dropped)."""
    return {(ref, pin): (fn or "").rsplit("_", 1)[0]
            for ref, pin, fn, _t in _NODE_RE.findall(text)}


def _pin_types(text: str) -> dict[tuple[str, str], str]:
    return {(ref, pin): t for ref, pin, _fn, t in _NODE_RE.findall(text)}


class Design:
    """One netlist, read once: pads, symbol sources, pin names, fields."""

    def __init__(self, path: Path):
        text = Path(path).read_text()
        self.pads = parse_netlist(path)            # {ref: {pin: net}}
        self.lib = _libsources(text)               # {ref: (lib, part, value)}
        self.pin_name = _pin_names(text)           # {(ref, pin): name}
        self.pin_type = _pin_types(text)           # {(ref, pin): pintype}
        self.fields = parse_component_fields(path)  # {ref: {field: value}}

    def by_part(self, part: str) -> list[str]:
        return sorted(r for r, (_l, p, _v) in self.lib.items() if p == part)

    def by_mpn(self, mpn: str) -> list[str]:
        return sorted(r for r, f in self.fields.items() if f.get("MPN") == mpn)

    def pins_named(self, ref: str, name: str) -> list[str]:
        return sorted(pin for pin in self.pads[ref] if self.pin_name.get((ref, pin)) == name)

    def bnc(self) -> str:
        refs = self.by_part("Conn_Coaxial")
        assert len(refs) == 1, f"expected exactly one coaxial connector, found {refs}"
        return refs[0]

    def pack_connector(self) -> str:
        refs = self.by_mpn(npf_budget.PARTS["pack_conn"].mpn)
        assert len(refs) == 1, f"expected exactly one NP-F pack connector, found {refs}"
        return refs[0]


def _design(path: Path | None = None) -> Design:
    if path is None:
        _ensure_netlist()
        path = NETLIST
    return Design(path)


def _mutated(tmp_path: Path, edit) -> Design:
    """The real netlist, passed through `edit(text) -> text`, written to a scratch file.
    `edit` must change the text: a control that mutates nothing proves nothing."""
    _ensure_netlist()
    original = NETLIST.read_text()
    text = edit(original)
    assert text != original, "the mutation changed nothing -- the control would be vacuous"
    out = tmp_path / "mutated.net"
    out.write_text(text)
    return Design(out)


def _rename_net(old: str, new: str):
    def edit(text: str) -> str:
        return re.sub(rf'\(name\s+"{re.escape(old)}"\)', f'(name "{new}")', text)
    return edit


def _node_span(text: str, ref: str, pin: str) -> tuple[int, int]:
    m = re.search(rf'\(node\s+\(ref\s+"{re.escape(ref)}"\)\s+\(pin\s+"{re.escape(pin)}"\)', text)
    assert m, f"no (node ...) for {ref} pin {pin}"
    return m.start(), m.start() + len(_find_balanced(text, m.start()))


def _move_node(ref: str, pin: str, to_net: str):
    """Take one pin off its net and put it on `to_net` (a new net if none has that name)."""
    def edit(text: str) -> str:
        a, b = _node_span(text, ref, pin)
        node = text[a:b]
        text = text[:a] + text[b:]
        m = re.search(rf'\(name\s+"{re.escape(to_net)}"\)', text)
        if m:
            return text[:m.end()] + "\n" + node + text[m.end():]
        at = text.find("(nets") + len("(nets")
        return (text[:at] + f'\n(net (code "99999") (name "{to_net}") (class "Default")\n'
                + node + ")" + text[at:])
    return edit


def _comp_block_span(text: str, ref: str) -> tuple[int, int]:
    m = re.search(rf'\(comp\s+\(ref\s+"{re.escape(ref)}"\)', text)
    assert m, f"no (comp ...) for {ref}"
    return m.start(), m.start() + len(_find_balanced(text, m.start()))


def _resymbol(ref: str, lib: str, part: str, value: str):
    """Give one component another symbol source and value -- e.g. a part failed short."""
    def edit(text: str) -> str:
        a, b = _comp_block_span(text, ref)
        block = re.sub(r'(\(libsource\s+\(lib\s+")[^"]*("\)\s+\(part\s+")[^"]*"',
                       rf'\g<1>{lib}\g<2>{part}"', text[a:b], count=1)
        block = re.sub(r'(\(ref\s+"[^"]+"\)\s*\(value\s+")[^"]*"', rf'\g<1>{value}"',
                       block, count=1)
        return text[:a] + block + text[b:]
    return edit


# ---------------------------------------------------------------------------
# Reading the board
# ---------------------------------------------------------------------------
_PAD_RE = re.compile(r'\(pad\s+"([^"]*)"\s+(\w+)\s+\w+')
_PAD_NET_RE = re.compile(r'\(net\s+(?:\d+\s+)?"([^"]*)"\)')


def board_footprints(text: str) -> list[dict]:
    """[{ref, lib, pads: [(number, type, net or None)]}] for every footprint on the board."""
    out = []
    i = 0
    while (i := text.find("\n\t(footprint ", i)) != -1:
        block = _find_balanced(text, i + 2)
        i += 1
        libmod = re.match(r'\(footprint\s+"([^"]+)"', block).group(1)
        ref = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block).group(1)
        pads = []
        j = 0
        while (j := block.find("(pad ", j)) != -1:
            pblock = _find_balanced(block, j)
            j += len(pblock)
            num, ptype = _PAD_RE.match(pblock).groups()
            net = _PAD_NET_RE.search(pblock)
            pads.append((num, ptype, net.group(1) if net else None))
        out.append({"ref": ref, "lib": libmod, "pads": pads})
    assert out, "parsed no footprints from the board -- a parser failure, not an empty board"
    return out


# ---------------------------------------------------------------------------
# 1. The BNC's shell is on the analog ground, and only there.
# ---------------------------------------------------------------------------
def bnc_shield_problems(d: Design, board_text: str | None = None) -> list[str]:
    bnc = d.bnc()
    ext, centre = d.pins_named(bnc, "Ext"), d.pins_named(bnc, "In")
    problems = []
    if not ext or not centre:
        return [f"{bnc}: no pin named Ext ({ext}) or In ({centre}) -- not the coaxial symbol"]
    for pin in ext:
        if d.pads[bnc][pin] != GROUND:
            problems.append(f"BNC shield (Ext, pin {pin}) is on {d.pads[bnc][pin]!r}, not {GROUND}")
    for pin in centre:
        if d.pads[bnc][pin] == GROUND:
            problems.append(f"BNC centre (In, pin {pin}) is on {GROUND}: the output is shorted")
    if board_text is not None:
        fps = [f for f in board_footprints(board_text) if f["ref"] == bnc]
        if len(fps) != 1:
            return problems + [f"the board carries {len(fps)} footprints for the BNC {bnc}"]
        shell_pads = [p for p in fps[0]["pads"] if p[0] in ext]
        if not shell_pads:
            problems.append(f"the board's BNC footprint has no pad numbered {ext} (the shell)")
        for num, _t, net in shell_pads:
            if net != GROUND:
                problems.append(f"board: a BNC shell pad (pad {num}) is on {net!r}, not {GROUND}")
        for num, _t, net in fps[0]["pads"]:
            if num in centre and net == GROUND:
                problems.append(f"board: the BNC centre pad {num} is on {GROUND}")
    return problems


def test_the_bnc_shell_is_on_the_analog_ground_only():
    assert bnc_shield_problems(_design(), BOARD.read_text()) == []


def test_bnc_control_shield_moved_to_another_net(tmp_path):
    d = _design()
    bnc = d.bnc()
    bad = bnc_shield_problems(_mutated(tmp_path, _move_node(bnc, d.pins_named(bnc, "Ext")[0],
                                                           "SHOOK_OUT")))
    assert any("BNC shield" in b for b in bad), bad


def test_bnc_control_board_shell_pad_on_another_net():
    text = BOARD.read_text()
    d = _design()
    bnc = d.bnc()
    m = re.search(rf'\(property\s+"Reference"\s+"{bnc}"', text)
    start = text.rfind("\n\t(footprint ", 0, m.start()) + 2
    block = _find_balanced(text, start)
    pad2 = re.search(r'\(pad\s+"2"\s+thru_hole', block)
    pblock = _find_balanced(block, pad2.start())
    mutated_pad = _PAD_NET_RE.sub('(net "SHOOK_OUT")', pblock, count=1)
    assert mutated_pad != pblock
    mutated = text[:start] + block.replace(pblock, mutated_pad, 1) + text[start + len(block):]
    bad = bnc_shield_problems(d, mutated)
    assert any("board: a BNC shell pad" in b for b in bad), bad


# ---------------------------------------------------------------------------
# 2. The mounting holes carry no net and no plating.
# ---------------------------------------------------------------------------
def mounting_hole_problems(board_text: str, schematic_refs: set[str]) -> list[str]:
    """Every footprint with no schematic symbol -- the captive-bolt holes and anything else
    placed on the board alone -- and every `MountingHole:` footprint, has only unplated,
    netless pads. Found by what a footprint is, never by its designator."""
    problems = []
    holes = [f for f in board_footprints(board_text)
             if f["ref"] not in schematic_refs or f["lib"].startswith("MountingHole:")]
    n_bolt = sum(f["lib"].startswith("MountingHole:") for f in holes)
    if n_bolt != len(BOLT_XY_MM):
        problems.append(f"found {n_bolt} MountingHole footprints, geometry has {len(BOLT_XY_MM)} bolts")
    for f in holes:
        for num, ptype, net in f["pads"]:
            if net:
                problems.append(f"{f['ref']} ({f['lib']}) pad {num!r} is on net {net!r}")
            if ptype != "np_thru_hole":
                problems.append(f"{f['ref']} ({f['lib']}) pad {num!r} is {ptype}, not unplated")
    return problems


def _schematic_refs() -> set[str]:
    return set(_design().pads)


def test_the_mounting_holes_are_unconnected():
    assert mounting_hole_problems(BOARD.read_text(), _schematic_refs()) == []


def _mutate_first_hole(text: str, old: str, new: str) -> str:
    i = text.find('(footprint "MountingHole:')
    block = _find_balanced(text, i)
    pad = re.search(r'\(pad\s+""\s+np_thru_hole', block)
    pblock = _find_balanced(block, pad.start())
    assert old in pblock, pblock
    mutated = block.replace(pblock, pblock.replace(old, new, 1), 1)
    return text[:i] + mutated + text[i + len(block):]


def test_mounting_hole_control_a_netted_hole():
    text = _mutate_first_hole(BOARD.read_text(), "np_thru_hole circle",
                              'thru_hole circle (net "AGND")')
    bad = mounting_hole_problems(text, _schematic_refs())
    assert any("on net 'AGND'" in b for b in bad) and any("not unplated" in b for b in bad), bad


def test_mounting_hole_control_a_plated_hole_with_no_net():
    text = _mutate_first_hole(BOARD.read_text(), "np_thru_hole", "thru_hole")
    bad = mounting_hole_problems(text, _schematic_refs())
    assert any("not unplated" in b for b in bad), bad


# ---------------------------------------------------------------------------
# 3. AGND's only external connections are the BNC shell, the pack's - terminal and the one
#    liner tie.
# ---------------------------------------------------------------------------
def _bond_groups(d: Design, ref: str) -> list[set[str]]:
    """Groups of nets one part joins with (near) zero ohms: a wire in all but name. Same net,
    resistors of 1 ohm or less, ferrites, inductors, every position of a jumper or switch, a
    FET's channel. A resistor above 1 ohm or a diode is a circuit element, not a bond: the
    battery's current flows through those by design."""
    lib, part, value = d.lib[ref]
    pads = d.pads[ref]
    if lib == "Jumper":
        common = pads.get("2")
        return [{common, pads[p]} for p in pads if p != "2" and common]
    if lib == "Switch" or part in ("FerriteBead", "L", "Ferrite_Bead"):
        return [set(pads.values())]
    if lib == "Device" and part == "R":
        try:
            ohms = _ohms(value)
        except ValueError:
            return []
        return [set(pads.values())] if ohms <= 1.0 else []
    if lib == "Transistor_FET":
        return [{pads[p] for p in pads if d.pin_name.get((ref, p)) in ("D", "S")}]
    return []


def _ohms(text: str) -> float:
    m = re.fullmatch(r"\s*([\d.]+)\s*([RkKM]?)([\d]*)\s*(?:ohms?|Ω)?\s*", text)
    if not m:
        raise ValueError(text)
    whole, mult, frac = m.groups()
    scale = {"": 1, "R": 1, "k": 1e3, "K": 1e3, "M": 1e6}[mult]
    return float(f"{whole}.{frac}" if frac else whole) * scale


def ground_node(d: Design) -> set[str]:
    node, frontier = {GROUND}, [GROUND]
    while frontier:
        net = frontier.pop()
        for ref in d.pads:
            for group in _bond_groups(d, ref):
                if net in group:
                    for other in group - node:
                        node.add(other)
                        frontier.append(other)
    return node


def designed_ground_terminals(d: Design) -> dict[tuple[str, str], str]:
    """{(ref, pin): what it is} -- the three the design deliberately adds."""
    bnc, pack = d.bnc(), d.pack_connector()
    out = {(bnc, p): "BNC shield" for p in d.pins_named(bnc, "Ext")}
    pack_minus = [p for p, n in d.pads[pack].items() if n == GROUND]
    out.update({(pack, p): "NP-F pack - terminal" for p in pack_minus})
    out.update({(r, p): "foil-liner shield tie" for r in _shield_ties(d)
                for p, n in d.pads[r].items() if n == GROUND})
    return out


def _shield_ties(d: Design) -> list[str]:
    """Test points on AGND that are the liner tie by what they say they are (gen_shook_detector
    values it "SHIELD tie (foil liner)"). Any other test point on AGND is not designed."""
    return [r for r in d.by_part("TestPoint")
            if GROUND in d.pads[r].values() and "SHIELD" in d.lib[r][2].upper()]


def agnd_external_problems(d: Design) -> list[str]:
    node = ground_node(d)
    designed = designed_ground_terminals(d)
    problems = []
    found = {}
    for ref, (lib, part, value) in d.lib.items():
        if lib not in EXTERNAL_LIBS:
            continue
        for pin, net in d.pads[ref].items():
            if net in node:
                found[(ref, pin)] = f"{lib}:{part} {value!r} pin {pin} on {net}"
    for key, what in sorted(found.items()):
        if key not in designed:
            problems.append(f"undesigned external connection to {GROUND}'s node: {what}")
    kinds = sorted(designed.values())
    if kinds.count("BNC shield") < 1 or kinds.count("NP-F pack - terminal") != 1:
        problems.append(f"the designed terminals are not all present: {kinds}")
    if kinds.count("foil-liner shield tie") != 1:
        problems.append(f"expected exactly one foil-liner shield tie, found {kinds.count('foil-liner shield tie')}")
    missing = set(designed) - set(found)
    if missing:
        problems.append(f"designed terminals not found among external parts: {sorted(missing)}")
    return problems


def test_agnd_reaches_outside_only_through_the_designed_three():
    d = _design()
    assert agnd_external_problems(d) == []
    # And the node is exactly this. `_bond_groups()` bonds a jumper's common pin to BOTH of
    # its throws, so each 3-pin jumper brings in its common net and its other throw: the
    # RANGE jumper adds ACC_RANGE and +3V0REF, the full-scale jumper GTRIM_FS_COM and
    # GTRIM_FB. GND_SW is the OFF-clamp BSS138's channel. None is on an external part (the
    # check above); if this set grows, read why before widening it.
    assert ground_node(d) == {GROUND, "ACC_RANGE", "+3V0REF", "GTRIM_FB", "GTRIM_FS_COM",
                              "GND_SW"}


def test_agnd_control_a_second_test_point_on_ground(tmp_path):
    d = _design()
    other_tp = [r for r in d.by_part("TestPoint") if GROUND not in d.pads[r].values()]
    assert other_tp, "the control needs a test point that is not on AGND"
    net = next(iter(d.pads[other_tp[0]].values()))
    bad = agnd_external_problems(_mutated(tmp_path, _rename_net(net, GROUND)))
    assert any("undesigned external connection" in b for b in bad), bad


def test_agnd_control_a_switch_contact_on_ground(tmp_path):
    d = _design()
    switches = [r for r, (lib, _p, _v) in d.lib.items() if lib == "Switch"]
    # A switch contact net that is not the battery rail, so renaming it hits only the switch side.
    target = next(n for r in switches for n in d.pads[r].values()
                  if not n.startswith("unconnected") and n not in ("VBAT",))
    bad = agnd_external_problems(_mutated(tmp_path, _rename_net(target, GROUND)))
    assert any("undesigned external connection" in b and "Switch:" in b for b in bad), bad


def test_agnd_control_the_entry_tvs_failed_short(tmp_path):
    """The bond walk, not only direct membership: the entry TVS (pack + to AGND) turned into a
    0 ohm part puts the pack's + terminal on AGND's node."""
    d = _design()
    tvs = d.by_mpn(npf_budget.PARTS["tvs"].mpn)
    assert len(tvs) == 1
    bad = agnd_external_problems(_mutated(tmp_path, _resymbol(tvs[0], "Device", "R", "0")))
    assert any("undesigned external connection" in b and "Conn_01x02" in b for b in bad), bad


def test_agnd_control_the_shield_tie_removed(tmp_path):
    d = _design()
    tie = [r for r in d.by_part("TestPoint") if GROUND in d.pads[r].values()]
    assert len(tie) == 1
    pin = next(iter(d.pads[tie[0]]))
    bad = agnd_external_problems(_mutated(tmp_path, _move_node(tie[0], pin, "unconnected-tie")))
    assert any("shield tie" in b for b in bad), bad


# ---------------------------------------------------------------------------
# 4. No battery-side net reaches the BNC except through the designed path.
# ---------------------------------------------------------------------------
def _conducting_groups(d: Design, ref: str) -> list[set[str]]:
    """Nets a part carries DC between, whatever its value or direction: every two-terminal
    passive but a capacitor, every diode and LED, every jumper and switch position, a FET's
    channel. An IC is a stop: what crosses one is the designed function, not a wire.

    Limitation: the swap marker's TS12A12511 SPDT is an IC here too, so the walk stops at it,
    although its closed channel (COM to NO or NC) conducts DC. That costs this check nothing
    today only because the switch's COM is `BUF_IN`, the output buffer's INPUT, behind an
    op-amp that is itself a stop; an analog switch on the BNC side of the buffer would hide a
    path from this walk."""
    lib, part, _v = d.lib[ref]
    pads = d.pads[ref]
    if lib == "Device" and part.startswith("C"):
        return []
    if lib in ("Device", "Diode", "Jumper", "Switch"):
        return [set(pads.values())]
    if lib == "Transistor_FET":
        return [{pads[p] for p in pads if d.pin_name.get((ref, p)) in ("D", "S")}]
    return []


def dc_closure(d: Design, start: set[str]) -> set[str]:
    """Every net reachable from `start` through conducting parts, never through AGND (the
    common return, the subject of the test above) and never through an IC."""
    seen, frontier = set(start), list(start)
    while frontier:
        net = frontier.pop()
        for ref in d.pads:
            for group in _conducting_groups(d, ref):
                if net in group:
                    for other in group - seen - {GROUND}:
                        seen.add(other)
                        frontier.append(other)
    return seen


def battery_to_bnc_problems(d: Design) -> list[str]:
    pack, bnc = d.pack_connector(), d.bnc()
    pack_plus = {n for n in d.pads[pack].values() if n != GROUND}
    centre = {d.pads[bnc][p] for p in d.pins_named(bnc, "In")}
    battery = dc_closure(d, pack_plus)
    output = dc_closure(d, centre)
    problems = []
    if "VBAT" not in battery:
        problems.append(f"the battery side never reached VBAT -- the walk is broken: {sorted(battery)}")
    shared = battery & output
    if shared:
        problems.append(f"battery-side nets reach the BNC centre through passives: {sorted(shared)}")
    for pin, net in d.pads[bnc].items():
        if net in battery:
            problems.append(f"BNC pin {pin} sits on battery-side net {net!r}")
    # The designed path, by function. Two IC pins drive the BNC's side: the output buffer
    # (an MCP6004 output, through the 100 ohm and the ferrite) and the LDO's output (+5V5, the
    # upper rail of the BAT54S clamp at the connector). The battery reaches the BNC only by
    # crossing that LDO: its input is on the battery side, its output on the BNC's.
    drivers = sorted((r, p) for r in d.pads for p, n in d.pads[r].items()
                     if n in output and d.pin_type.get((r, p), "").startswith(("output", "power_out")))
    kinds = sorted((d.lib[r][0], d.lib[r][1]) for r, _p in drivers)
    ldo = [r for r, (lib, _p, _v) in d.lib.items() if lib == "Regulator_Linear"]
    if len(ldo) != 1:
        return problems + [f"expected one linear regulator, found {ldo}"]
    expected = sorted([("Amplifier_Operational", "MCP6004"), d.lib[ldo[0]][:2]])
    if kinds != expected:
        problems.append(f"the BNC side is driven by {drivers} ({kinds}), not the output "
                        f"buffer and the LDO's output only")
    ldo_in = {n for p, n in d.pads[ldo[0]].items() if d.pin_name.get((ldo[0], p)) == "IN"}
    if not ldo_in or not ldo_in <= battery:
        problems.append(f"the LDO's input {ldo_in} is not on the battery side")
    return problems


def test_no_battery_net_reaches_the_bnc_except_through_the_designed_path():
    assert battery_to_bnc_problems(_design()) == []


def test_battery_control_the_ldo_replaced_by_a_link(tmp_path):
    """A 0 ohm link where the LDO stands joins VBAT to +5V5, and +5V5 reaches the BNC centre
    through the clamp diode."""
    d = _design()
    ldo = [r for r, (lib, _p, _v) in d.lib.items() if lib == "Regulator_Linear"]
    assert len(ldo) == 1
    bad = battery_to_bnc_problems(_mutated(tmp_path, _resymbol(ldo[0], "Device", "R", "0")))
    assert any("battery-side nets reach the BNC" in b for b in bad), bad


def test_battery_control_the_bnc_centre_on_vbat(tmp_path):
    d = _design()
    centre = d.pads[d.bnc()][d.pins_named(d.bnc(), "In")[0]]
    bad = battery_to_bnc_problems(_mutated(tmp_path, _rename_net(centre, "VBAT")))
    assert any("BNC pin" in b and "VBAT" in b for b in bad), bad
