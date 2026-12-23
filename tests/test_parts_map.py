"""fab-prep Task 5: the parts map -- every BOM line gets a real maker part and a statement of
who places it, ahead of the PCBWay turnkey order (5 boards, 1 assembled).

`hardware/shook/fab/parts-map.csv` is hand-kept. Its columns follow wl-sync's
`hardware/breakout/fab/jlc-parts.csv` (Value, Footprint, Placement, MPN, Manufacturer, LCSC
Part #, Substitutes, Spec, PCBWay, Note) and add what wl-sync's PCBWay turnkey export writes
(Line, Qty, Designators, Description, Package, Type) plus each row's check evidence (Part data,
Status, Stock, Source, Checked, Open). The map is keyed on MPN plus Manufacturer; the LCSC
number is informational only.

Rows are matched the way wl-sync's `export_fab.assign` matches them: a part's Value and its
Footprint (library prefix dropped) fnmatch the row's. Nothing here resolves a part by its
designator; the two checks that need one particular part find it by the nets it bridges.

Every distributor figure is a read on the date in the evidence file its row's Checked cell names
(`hardware/shook/fab/sources/parts-evidence-<date>.json`: 2026-12-07 for the map as built, and
2026-12-08 for the two rows the owner-approved Rf_a / R_sum value change added, 2026-12-12 for the 34.0k row, 2026-12-23 for U12's), and every
datasheet figure carries its document and page. Nothing is measured.

Fix round 1 (2026-12-07) added two things. Checked second sources (controller ruling 3): a row
may carry alternates (Alternate MPN / Manufacturer / status / stock / data, several separated by
' | '), each held to the BOM line's ratings like the primary, named in the Spec, and released to
PCBWay only through Substitutes=Yes, the one channel wl-sync's PCBWay export has. And the chosen
dielectric (ruling 4): every MLCC row states its dielectric, and where the BOM states none the
lab's rule applies -- decoupling is X7R or better.
"""
import csv
import json
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hardware.gen.check_shook_netlist import parse_netlist  # noqa: E402
from hardware.gen import npf_budget as B  # noqa: E402
from test_bom import SCH_DIR, _bom_rows, _quantity, parse_placed_parts  # noqa: E402
from test_netlist import NETLIST, _ensure_netlist  # noqa: E402

MAP_CSV = SCH_DIR / "fab" / "parts-map.csv"
EVIDENCE = SCH_DIR / "fab" / "sources" / "parts-evidence-2026-12-07.json"
#: Every dated evidence file. A row's Checked cell names the one its figures were read into:
#: 2026-12-07 for the map as built, 2026-12-08 for the 121k and 2.00M rows (Rf_a / R_sum value
#: change, design-review.md row 27) and the 22 nF C0G row (the reroute's R1, row 28). A row is
#: never checked against a file of another date.
EVIDENCE_FILES = sorted((SCH_DIR / "fab" / "sources").glob("parts-evidence-*.json"))
BOARD = SCH_DIR / "shook.kicad_pcb"

COLUMNS = ["Value", "Footprint", "Placement", "MPN", "Manufacturer", "Description", "Package",
           "Type", "Substitutes", "Spec", "PCBWay", "Line", "Qty", "Designators", "LCSC Part #",
           "Part data", "Status", "Stock", "Source", "Checked", "Open", "Note", "Dielectric",
           "Dielectric basis", "Alternate MPN", "Alternate Manufacturer", "Alternate status",
           "Alternate stock", "Alternate data"]
PLACEMENTS = {"pcbway", "hand-fit", "dnp", "no-part"}

#: A commodity line no reachable source could fill (controller ruling 3). Counted, never
#: guessed. It was 1 (R56, 1.05M 0.1 % in 0603, which exists nowhere); the owner moved R56 to
#: 0805 on 2026-12-07, where the grade is catalogued and stocked, so it is 0.
NO_MPN = "NO MPN"
NO_MPN_ROWS = 0

#: Dielectric grades from best to worst for the lab's rule (fix round 1, controller ruling 4):
#: decoupling is X7R or better. C0G/NP0 is class 1; X8R and X7R hold +/-15 % (to 150 / 125 C);
#: X7S, X6S and X5R are worse in range or swing and fail the rule.
DIELECTRIC_RANK = {"C0G": 0, "NP0": 0, "X8R": 1, "X7R": 2, "X7S": 3, "X6S": 4, "X5R": 5, "Y5V": 6}
LAB_RULE_WORST = "X7R"

#: Parts kept though not Active, by controller ruling 3 (2026-12-07): AO4407A is Not For New
#: Designs with 29,836 at DigiKey, enough for this order. Keyed by MPN, never by designator.
KEPT_BY_RULING_3 = {"AO4407A": "Not For New Designs"}

#: The PCBWay exporter's kind table (hardware/gen/export_fab.py KINDS): wl-sync's verbatim
#: plus JP "Jumper" and RV "Trimmer", added locally in fab-prep Task 6 fix round 1 (controller
#: ruling; a back-port candidate). The writer derives each line's Description as
#: f"{KINDS.get(prefix, 'Part')}, {spec or ' / '.join(values)}" over the whole line -- every part
#: of one (MPN, Manufacturer) -- and the map's own Description must be that string, so what the
#: owner reads here is what PCBWay receives.
EXPORT_KINDS = {"C": "Capacitor", "R": "Resistor", "L": "Inductor", "FB": "Ferrite bead",
                "D": "Diode", "F": "PTC resettable fuse", "U": "IC", "J": "Connector",
                "SW": "Switch", "Q": "Transistor", "JP": "Jumper", "RV": "Trimmer"}

#: npf_budget's insulation figure for the 1 uF X7R entry capacitor (PARTS entry_c, the OFF-drain
#: and GND_SW snubber arithmetic): Murata's > 500 ohm*F. An alternate must state at least this.
ENTRY_C_IR_OHM_F = 500.0

#: BOM rating column -> (Part data keys that answer it, how the part must compare).
SPEC_KEYS = {
    "Tolerance": ("Tolerance", "Resistance Tolerance"),
    "Voltage": ("Voltage - Rated", "Voltage Rating - DC"),
    "Dielectric": ("Temperature Coefficient", "Dielectric Material"),
    "DCR_max": ("DC Resistance (DCR) (Max)",),
    "I_rated_min": ("Current Rating (Max)",),
    "ESR_max": ("ESR DC (Max)",),
    "I_leak_max": ("Leakage Current (Max)",),
    "V_standoff": ("Voltage - Reverse Standoff (Typ)",),
    "V_clamp_max": ("Voltage - Clamping (Max) @ Ipp",),
    "Z_min": ("Impedance @ Frequency",),
}
VALUE_KEYS = ("Capacitance", "Resistance", "Impedance @ Frequency")
_PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "M": 1e6}


def _map():
    with MAP_CSV.open(newline="") as fh:
        return list(csv.DictReader(fh))


def _evidence_by_read():
    """{read date: evidence file}, one file per date, the date matching the file's name."""
    out = {}
    for path in EVIDENCE_FILES:
        ev = json.loads(path.read_text())
        assert path.name == f"parts-evidence-{ev['read']}.json", path.name
        out[ev["read"]] = ev
    assert EVIDENCE in EVIDENCE_FILES
    return out


def _real(row):
    """True for a row naming one orderable part (not blank, not NO MPN)."""
    return bool(row["MPN"]) and row["MPN"] != NO_MPN


def _alternates(row):
    """[(mpn, manufacturer, status, stock cell, {key: (value, tag)})] for the row's alternates."""
    if not row["Alternate MPN"]:
        return []
    cols = [row[c].split(" | ") for c in ("Alternate MPN", "Alternate Manufacturer",
                                          "Alternate status", "Alternate stock", "Alternate data")]
    assert len({len(c) for c in cols}) == 1, f"{row['Value']}: alternate columns disagree in count"
    return [(m, mf, st, sk, _items(d, row["Value"])) for m, mf, st, sk, d in zip(*cols)]


def _stocked(stock_cell):
    return any(int(x.replace(",", "")) for x in re.findall(r"=([0-9][0-9,]*)", stock_cell))


def _assign():
    """{ref: (part, [matching rows])} -- wl-sync's match rule, every match kept."""
    rows = _map()
    out = {}
    for p in parse_placed_parts():
        fp = p["footprint"].split(":", 1)[-1]
        out[p["ref"]] = (p, [r for r in rows if fnmatchcase(p["value"], r["Value"])
                             and fnmatchcase(fp, r["Footprint"])])
    return out


def _ref_key(ref):
    m = re.match(r"([A-Za-z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2)))


def _board_attrs():
    """{footprint name without library: its (attr ...) text} from the board file."""
    out = {}
    for m in re.finditer(r'\(footprint "([^"]+)"(.*?)\n\t\)', BOARD.read_text(), re.S):
        a = re.search(r"\(attr ([^)]*)\)", m.group(2))
        out.setdefault(m.group(1).split(":", 1)[1], set()).add(a.group(1) if a else "")
    return out


def _items(text, tag):
    """{key: (value, source tag)} from 'key=value [tag]; ...'. The tag is the LAST bracket of
    an item, so a value may itself hold brackets ('0603 [1608 Metric]')."""
    out = {}
    if not text:
        return out
    for item in text.split("; "):
        m = re.fullmatch(r"(.+?)=(.*) \[([^\]]*)\]", item)
        assert m, f"{tag}: part data item without key=value [source]: {item!r}"
        out[m.group(1)] = (m.group(2), m.group(3))
    return out


def _part_data(row):
    return _items(row["Part data"], row["Value"])


def _source_ok(src):
    """A non-distributor figure names where it came from: a datasheet with its page, the
    repository file that already cites it, a maker web page with its read date, or a
    derivation (which says so)."""
    return bool(re.match(r"ds \S.* p\.\s?\d", src) or "cited in" in src
                or re.match(r"web \S.*read \d{4}-\d\d-\d\d", src) or src.startswith("derived "))


def _num(text):
    """Leading quantity of a distributor field ('0.1 µF', '10000 pF', '100 kOhms', '1 MOhms',
    '50mOhm', '2.2A', '2.7 V', '± 25ppm/°C'), scaled by its SI prefix."""
    m = re.search(r"([0-9]*\.?[0-9]+)\s*([pnuµmkM]?)", text.replace("±", ""))
    assert m, f"no quantity in {text!r}"
    return float(m.group(1)) * _PREFIX[m.group(2)]


def _tol(text):
    """(low %, high %) of '±10%', '10%', '-10%, +30%', '-10/+30%', '± 0.1%'."""
    nums = [float(x) for x in re.findall(r"[0-9]*\.?[0-9]+", text)]
    if len(nums) == 1:
        return (-nums[0], nums[0])
    assert len(nums) == 2 and "-" in text and "+" in text, f"tolerance {text!r}"
    return (-nums[0], nums[1])


def test_the_map_carries_what_the_pcbway_export_needs():
    """wl-sync's export_fab.read_map refuses any other Placement, PCBWay or Substitutes value,
    and its PCBWay writer refuses a blank Substitutes or a 'Yes' without the Spec a substitute
    must meet (wl-sync hardware/gen/export_fab.py, read_map and pcbway)."""
    with MAP_CSV.open(newline="") as fh:
        assert next(csv.reader(fh)) == COLUMNS
    for r in _map():
        tag = f"{r['Value']} ({r['Footprint']})"
        assert r["Placement"] in PLACEMENTS, tag
        assert r["PCBWay"] in ("", "off"), tag
        assert r["Substitutes"] in ("Yes", "No"), f"{tag}: Substitutes must never be blank"
        assert r["Substitutes"] == "No" or r["Spec"], f"{tag}: Substitutes Yes without a Spec"
        assert r["Description"] and r["Package"] == r["Footprint"], tag
        assert ":" not in r["Footprint"], f"{tag}: footprints are matched without the library"


def test_every_placed_part_matches_exactly_one_row_and_every_row_is_used():
    """wl-sync takes the FIRST row that matches; demanding exactly one makes row order
    irrelevant, so a row added later cannot silently capture another line's parts."""
    assigned = _assign()
    bad = {ref: [r["Value"] for r in rows] for ref, (_, rows) in assigned.items() if len(rows) != 1}
    assert not bad, f"parts matching other than one map row: {bad}"
    used = {id(rows[0]) for _, rows in assigned.values()}
    rows = _map()
    # _assign() reads its own copy; compare by (Value, Footprint), which is unique per row.
    keys = [(r["Value"], r["Footprint"]) for r in rows]
    assert len(set(keys)) == len(keys), "two rows share a Value and Footprint"
    hit = {(rs[0]["Value"], rs[0]["Footprint"]) for _, rs in assigned.values()}
    assert hit == set(keys), f"rows no part uses: {sorted(set(keys) - hit)}"
    assert len(used) == len(rows)
    assert len(assigned) == 161


def _export_description(first_row, refs, values):
    """The Description the exporter's pcbway() writes for one BOM line: `refs` are all the
    line's parts in designator order (every map row with that MPN and Manufacturer), `values`
    their Values, and `first_row` the map row of the first of them, whose Spec it uses."""
    prefix = re.match(r"[A-Za-z]+", refs[0]).group(0)
    distinct = list(dict.fromkeys(values))
    return f"{EXPORT_KINDS.get(prefix, 'Part')}, {first_row['Spec'] or ' / '.join(distinct)}"


def test_designators_quantities_lines_and_types_agree_with_the_design():
    """Line, Qty, Designators, Type and Description are written into the map for the PCBWay
    turnkey BOM. They are derived, so they are checked: Designators and Qty against the parts
    each row matches, Type against the board's own footprint attributes, Description as
    wl-sync's pcbway() derives it (kind from the designator prefix, then the Spec, else the
    parts' Values, over the whole line when several rows share one MPN -- fab-prep Task 6 fix
    round 1), and Line the way pcbway() numbers lines -- one per (MPN, Manufacturer), a
    row with no MPN on its own, ordered by first designator, fitted rows only."""
    by_row, values = {}, {}
    for ref, (part, rows) in _assign().items():
        by_row.setdefault((rows[0]["Value"], rows[0]["Footprint"]), []).append(ref)
        values[ref] = part["value"]
    attrs = _board_attrs()
    rows = _map()
    key_of = lambda i, r: (r["MPN"], r["Manufacturer"]) if r["MPN"] != NO_MPN else ("row", i)
    line_refs, row_of = {}, {}
    for i, r in enumerate(rows):
        if r["Placement"] == "no-part":
            continue
        for x in by_row[(r["Value"], r["Footprint"])]:
            line_refs.setdefault(key_of(i, r), []).append(x)
            row_of[x] = r
    lines = {}
    for i, r in enumerate(rows):
        refs = sorted(by_row[(r["Value"], r["Footprint"])], key=_ref_key)
        tag = f"{r['Value']} ({r['Footprint']})"
        assert r["Designators"] == ",".join(refs), tag
        assert int(r["Qty"]) == len(refs), tag
        (attr,) = attrs[r["Footprint"]]
        if r["Placement"] == "no-part":
            assert "exclude_from_bom" in attr and r["Line"] == "" and not r["MPN"], tag
            continue
        assert "exclude_from_bom" not in attr, f"{tag}: the board leaves it off the BOM"
        assert r["Type"] == {"smd": "SMD", "through_hole": "THT"}[attr], tag
        whole = sorted(line_refs[key_of(i, r)], key=_ref_key)
        want = _export_description(row_of[whole[0]], whole, [values[x] for x in whole])
        assert r["Description"] == want, f"{tag}: Description {r['Description']!r}, the export writes {want!r}"
        key = key_of(i, r)
        lines.setdefault(key, [set(), []])[0].add(r["Line"])
        lines[key][1].extend(refs)
    order = sorted(lines.values(), key=lambda v: _ref_key(min(v[1], key=_ref_key)))
    assert [v[0] for v in order] == [{str(n)} for n in range(1, len(order) + 1)]


def test_placement_classes_follow_their_rules():
    """pcbway is the default: the assembled board is a PCBWay turnkey order. hand-fit needs a
    stated reason in its Note (controller ruling 1); none is stated anywhere today, so no row is
    hand-fit. dnp must agree with the schematic, which marks no part DNP -- if one is marked
    later, this test must learn which row it is. no-part is a footprint the board itself keeps
    off the BOM (checked above)."""
    for r in _map():
        if r["Placement"] == "hand-fit":
            assert re.search(r"\bhand-fit because\b", r["Note"], re.I), (
                f"{r['Value']}: hand-fit without a stated reason")
    sheets = [SCH_DIR / "shook.kicad_sch"] + sorted((SCH_DIR / "sheets").glob("*.kicad_sch"))
    assert not any("(dnp yes)" in f.read_text() for f in sheets)
    assert not [r for r in _map() if r["Placement"] == "dnp"]


def test_the_bom_part_is_kept():
    """A BOM line that names an MPN keeps it, with its Manufacturer as written. There is no
    exception any more: U4's REF30/REF30E question was settled by controller ruling 1
    (2026-12-07), and the BOM now names REF3030EAIDBZR as Value and MPN alike."""
    bom = _bom_rows()
    for ref, (part, (row,)) in _assign().items():
        line = bom[ref]
        if line["MPN"]:
            assert (row["MPN"], row["Manufacturer"]) == (line["MPN"], line["Manufacturer"]), (
                f"{ref}: map names {row['MPN']} ({row['Manufacturer']}), BOM {line['MPN']}"
                f" ({line['Manufacturer']})")
        elif row["Placement"] != "no-part":
            assert row["MPN"], f"{ref}: a fitted part with a blank MPN -- write {NO_MPN!r}"
    assert not [r for r in _map() if "PENDING" in r["MPN"] or r["Status"] == "pending"]


def test_no_mpn_rows_are_counted_and_open():
    rows = [r for r in _map() if r["MPN"] == NO_MPN]
    assert len(rows) == NO_MPN_ROWS
    bom = _bom_rows()
    for ref, (_, (row,)) in _assign().items():
        if row["MPN"] == NO_MPN:
            assert not bom[ref]["MPN"], f"{ref}: NO MPN on a line whose BOM names one"
            assert not row["Manufacturer"] and not row["Part data"], ref


def test_part_data_and_stock_agree_with_the_evidence_record():
    """Every [dk] figure is the DigiKey parameter of the maker's record and every [e14] figure
    the element14 attribute, both as stored in the evidence file; Status is the DigiKey lifecycle
    status; the Stock cell is recomputed from the same file. Any other figure names its source
    (_source_ok). Alternates are held to the same, against their own records. Each row is read
    against the evidence file of its own Checked date."""
    evs = _evidence_by_read()

    def e14(hits):
        if isinstance(hits, dict):
            return "no answer"
        return f"{max(h['stock'] or 0 for h in hits):,}" if hits else "not listed"

    def stock(e):
        # The DigiKey figure: the product page read by hand (2026-12-07), else the API's own
        # QuantityAvailable where the API returned one (2026-12-08), else not read.
        api = (e.get("digikey") or {}).get("quantity_available")
        dkp = e.get("digikey_page", {}).get("stock", str(api) if api is not None else "not read")
        dkp = f"{int(dkp):,}" if dkp.isdigit() else dkp
        return f"DigiKey={dkp}; Newark={e14(e['newark'])}; Farnell={e14(e['farnell'])}"

    def figures(tag, e, pd):
        dk = e["digikey"]
        for key, (value, src) in pd.items():
            if src == "dk":
                assert dk["parameters"][key] == value, f"{tag}: {key}"
            elif src == "e14":
                assert e["element14_attributes"][key] == value, f"{tag}: {key}"
            else:
                assert _source_ok(src), f"{tag}: {src}"

    for r in _map():
        tag = f"{r['Value']} ({r['Footprint']})"
        assert r["Checked"] in evs, f"{tag}: Checked {r['Checked']!r} names no evidence file"
        parts = evs[r["Checked"]]["parts"]
        assert r["Source"], f"{tag}: no evidence source"
        assert r["LCSC Part #"] == "" or re.fullmatch(r"C\d+", r["LCSC Part #"]), tag
        if not _real(r):
            assert not r["Alternate MPN"], tag
            continue
        e = parts[r["MPN"]]
        dk = e["digikey"]
        assert r["Status"] == (dk["status"] if dk else "no DigiKey record; Farnell "
                               + e["farnell"][0]["status"]), tag
        figures(tag, e, _part_data(r))
        assert r["Stock"] == stock(e), tag
        for mpn, mfr, status, cell, pd in _alternates(r):
            a = parts[mpn]
            assert a["digikey"] and a["digikey"]["mpn"] == mpn, f"{tag}: {mpn} has no DigiKey record"
            assert status == a["digikey"]["status"], f"{tag}: {mpn}"
            assert cell == stock(a), f"{tag}: {mpn}"
            figures(f"{tag} alternate {mpn}", a, pd)


def _rating_failures(ref, line, pd, what):
    """Where `pd` (a Part data dict) fails the BOM line's value or a rating it states."""
    wrong = []
    prefix = ref.rstrip("0123456789")
    if prefix in ("R", "C", "FB", "RV"):
        vk = [k for k in VALUE_KEYS if k in pd]
        if not vk:
            return [f"{ref} {what}: no value in the part data"]
        got, want = _num(pd[vk[0]][0]), _quantity(line["Value"])
        if abs(got - want) > 1e-9 * want:
            wrong.append(f"{ref} {what}: value {pd[vk[0]][0]} for {line['Value']}")
    for col, keys in SPEC_KEYS.items():
        if not line[col]:
            continue
        have = [k for k in keys if k in pd]
        if not have:
            wrong.append(f"{ref} {what}: BOM states {col}={line[col]} and the part data does not answer it")
            continue
        val = pd[have[0]][0]
        if col == "Tolerance":
            lo, hi = _tol(val)
            blo, bhi = _tol(line[col])
            ok = lo >= blo and hi <= bhi
        elif col == "Dielectric":
            if line[col].startswith("Film"):
                ok = (("Polyester" in val or "Polypropylene" in val) and "Ceramic" not in val
                      and ("PET" in val if "PET" in line[col] else True))
            else:
                ok = line[col] in val.split(", ")
        elif col == "Z_min":
            ztol = _tol(pd["Impedance Tolerance"][0])[0] / 100
            ok = _num(val) * (1 + ztol) >= _quantity(line[col]) - 1e-9
        elif col in ("DCR_max", "ESR_max", "I_leak_max", "V_clamp_max"):
            ok = _num(val) <= _quantity(line[col]) + 1e-12
        else:
            ok = _num(val) >= _quantity(line[col]) - 1e-12
        if not ok:
            wrong.append(f"{ref} {what}: {col} {val!r} does not meet the BOM's {line[col]!r}")
    return wrong


def test_mapped_parts_meet_or_beat_the_bom_ratings():
    """Controller ruling 3: a mapped part meets or beats every rating its BOM line states --
    Tolerance, Voltage, Dielectric, DCR_max, I_rated_min, ESR_max, I_leak_max, V_standoff,
    V_clamp_max, Z_min -- and carries the same value. A rating the BOM states and the Part data
    does not answer fails: a silent skip is how a substitution on the headline alone gets in.
    Film lines map only to film parts; C0G and 0.1 % stay at their grade (the tolerance and
    dielectric comparisons below). Every checked alternate is held to the same line."""
    bom = _bom_rows()
    wrong = []
    for ref, (part, (row,)) in sorted(_assign().items(), key=lambda kv: _ref_key(kv[0])):
        if not _real(row):
            continue
        wrong += _rating_failures(ref, bom[ref], _part_data(row), row["MPN"])
        for mpn, *_, pd in _alternates(row):
            wrong += _rating_failures(ref, bom[ref], pd, f"alternate {mpn}")
    assert not wrong, "\n  ".join([""] + wrong)


def _alternate_spec_problems(row):
    """Why a row's checked alternates would not reach PCBWay as approved, or would open the
    door to more than them; [] when they are carried properly."""
    out = []
    alts = _alternates(row)
    if not alts:
        return out
    if row["Substitutes"] != "Yes":
        out.append("an alternate PCBWay is never told about (Substitutes is not Yes)")
    if not row["Spec"].endswith(" only"):
        out.append(f"Spec leaves substitution open: {row['Spec']!r}")
    own = _part_data(row).get("Package / Case")
    for mpn, mfr, status, _, pd in alts:
        if mpn not in row["Spec"]:
            out.append(f"Spec does not name {mpn}")
        if status != "Active":
            out.append(f"{mpn} is {status}")
        if own and "Package / Case" in pd and pd["Package / Case"][0] != own[0]:
            out.append(f"{mpn} package {pd['Package / Case'][0]!r}, primary {own[0]!r}")
    if not (_stocked(row["Stock"]) or any(_stocked(a[3]) for a in alts)):
        out.append("no part on the row, primary or alternate, is stocked anywhere it was read")
    return out


def test_substitutes_yes_only_on_generic_passives_or_checked_alternates():
    """wl-sync README section 1b: 'Yes' only for generic passives with a full Spec; never for a
    part chosen on a parameter that is not its value (a locked MPN, film, 0.1 %, the spec-bearing
    columns), ICs, diodes, connectors. Fix round 1 (controller ruling 3): wl-sync's PCBWay export
    has no alternate column, so a checked second source travels as Substitutes=Yes with a Spec
    that names it and closes the door to anything else ('... only'). Such a row must carry the
    alternate's record, the same package (DigiKey's Package / Case where both state it), and an
    Active lifecycle; and every row with alternates is a Yes row.

    An alternate need not itself be stocked (fix round 2, decided): Yes is a permission, not a
    promise of supply, and R56's two alternates are the parts the owner named, kept so PCBWay may
    use them if it can source them, though neither is stocked today. What Yes may not do is make
    a row look sourced when it is not: some part on the row, primary or alternate, must be
    stocked; a row with nothing stocked is an Open owner item instead (the procurement test)."""
    bom = _bom_rows()
    for ref, (part, (row,)) in _assign().items():
        if _alternates(row):
            assert not _alternate_spec_problems(row), (ref, _alternate_spec_problems(row))
            continue
        if row["Substitutes"] != "Yes":
            continue
        line = bom[ref]
        assert ref.rstrip("0123456789") in ("R", "C") and row["Type"] == "SMD", ref
        assert not line["MPN"], f"{ref}: its BOM line locks an MPN"
        assert not line["Dielectric"].startswith("Film"), ref
        assert line["Tolerance"] in ("", "1%", "5%", "10%"), ref
        assert not any(line[c] for c in SPEC_KEYS if c not in ("Tolerance", "Voltage", "Dielectric")), ref


def _dielectric_ok(stated, bom_dielectric):
    """The lab's rule (controller ruling 4): a stated MLCC dielectric meets the BOM's where the
    BOM states one, and X7R or better where it does not."""
    want = bom_dielectric or LAB_RULE_WORST
    return stated in DIELECTRIC_RANK and DIELECTRIC_RANK[stated] <= DIELECTRIC_RANK[want]


def test_every_mlcc_row_states_a_dielectric_that_meets_the_bom_or_the_lab_rule():
    """Controller ruling 4 (2026-12-07): the X7R-to-X5R gap. Where the BOM states no dielectric
    (the 0.1 uF bypass line among others), the map states the one chosen, and it must meet the
    lab's rule: decoupling is X7R or better. Where the BOM states one, the map meets or beats it
    (C0G stays C0G). The stated dielectric must be the primary's DigiKey Temperature Coefficient
    and every alternate's, and a Substitutes=Yes Spec must carry it so PCBWay sees it."""
    # A part may be read on more than one date (U12's two, 2026-12-23): the row's Checked date decides.
    evs = _evidence_by_read()
    bom = _bom_rows()
    checked = 0
    for ref, (part, (row,)) in _assign().items():
        if not re.match(r"C_(0402|0603|0805|1206|1210)_", row["Footprint"]):
            continue
        checked += 1
        d = row["Dielectric"]
        assert d in DIELECTRIC_RANK, f"{ref}: dielectric {d!r} not stated"
        assert _dielectric_ok(d, bom[ref]["Dielectric"]), f"{ref}: {d} for {bom[ref]['Dielectric'] or LAB_RULE_WORST}"
        if not bom[ref]["Dielectric"]:
            assert "lab rule, decoupling X7R or better" in row["Dielectric basis"], ref
        for mpn in [row["MPN"]] + [a[0] for a in _alternates(row)]:
            tc = evs[row["Checked"]]["parts"][mpn]["digikey"]["parameters"]["Temperature Coefficient"]
            assert d in tc.split(", "), f"{ref}: {mpn} is {tc}, the map says {d}"
        if row["Substitutes"] == "Yes":
            assert re.search(rf"\b{d}\b", row["Spec"]), f"{ref}: Spec {row['Spec']!r} omits {d}"
    assert checked > 0
    for r in _map():
        if not re.match(r"C_(0402|0603|0805|1206|1210)_", r["Footprint"]):
            assert not r["Dielectric"] and not r["Dielectric basis"], r["Value"]


def test_the_rail_failure_divider_meets_its_budget_or_is_open():
    """npf_budget's rail-failure trip assumes 0.1 % resistors at 25 ppm/C (RAIL_FAIL_R_TOL,
    RAIL_FAIL_R_TCR). Both resistors on VBAT_UV are found by net and must meet those figures,
    alternates included, or carry NO MPN with an open owner item -- never a 1 % part slipped in
    quietly."""
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    assigned = _assign()
    divider = sorted(r for r, by_pad in pads.items() if r.rstrip("0123456789") == "R"
                     and "VBAT_UV" in by_pad.values())
    assert len(divider) == 2, divider
    for ref in divider:
        (row,) = assigned[ref][1]
        if row["MPN"] == NO_MPN:
            assert row["Open"].startswith("OWNER"), ref
            continue
        for what, pd in [(row["MPN"], _part_data(row))] + [(a[0], a[4]) for a in _alternates(row)]:
            tol = _tol(pd.get("Tolerance", pd.get("Resistance Tolerance"))[0])[1] / 100
            tcr = float(re.search(r"[0-9]*\.?[0-9]+", pd["Temperature Coefficient"][0]).group()) * 1e-6
            assert tol <= B.RAIL_FAIL_R_TOL and tcr <= B.RAIL_FAIL_R_TCR, (ref, what, tol, tcr)


def _numbers(text):
    return [float(x) for x in re.findall(r"-?[0-9]*\.?[0-9]+", text)]


def _hold_tau_failures(pd):
    """Where `pd` (a Part data dict) fails the hold capacitor's insulation requirement: an
    "Insulation time constant" in seconds, at least npf_budget's HOLD_C_LEAK_OHM (Mohm) x
    HOLD_C (uF) -- 1250 s -- read from the maker's data sheet (a `ds` tag)."""
    need_s = B.HOLD_C_LEAK_OHM * B.HOLD_C * 1e6
    tau = pd.get("Insulation time constant")
    if tau is None:
        return ["no insulation time constant"]
    wrong = []
    if " s" not in tau[0]:
        wrong.append(f"{tau[0]!r} is not in seconds")
    elif _numbers(tau[0])[0] < need_s - 1e-9:
        wrong.append(f"{tau[0]!r} under {need_s:g} s")
    if not tau[1].startswith("ds "):
        wrong.append(f"source {tau[1]!r} is not a data sheet")
    return wrong


def test_alternates_hold_the_budget_figures_their_primaries_carry(monkeypatch):
    """Controller ruling 3: an alternate is checked against what the design leans on, not only
    against the BOM's columns. Each figure is read from the map's own Alternate data, so a
    weaker alternate fails here. Parts are found by the nets they bridge or the budget entry
    that names them, never by designator.
      - hold-timer diode (PACK_ABSENT -> HOLD): npf_budget's hold window, re-run with the
        alternate's VF bound and IR maximum;
      - LM339: VIO, IIB, IIO no worse than LM339_*_MAX at 25 C and 0-70 C, and the same pinout;
      - BAT54S: the same series configuration and pins;
      - 1 uF entry capacitor: insulation >= ENTRY_C_IR_OHM_F;
      - sensor-supply 1 uF: DC-bias loss at 3.0 V no worse than the BOM part's;
      - ALD810025: operating range covers npf_budget's T_AMB_RANGE_C;
      - hold capacitor (HOLD -> AGND): insulation time constant >= npf_budget's 1250 s."""
    _ensure_netlist()
    pads = parse_netlist(NETLIST)
    assigned = _assign()
    rows = {r["MPN"]: r for r in _map()}

    hold = [r for r, by in pads.items() if r.rstrip("0123456789") == "D"
            and set(by.values()) == {"PACK_ABSENT", "HOLD"}]
    assert len(hold) == 1, hold
    (row,) = assigned[hold[0]][1]
    alts = _alternates(row)
    assert alts, "the hold diode has no checked alternate"
    spec_vf = re.search(r"VF <= ([0-9.]+) V at 1 mA", row["Spec"])
    assert spec_vf, f"the hold diode's Spec states no VF bound: {row['Spec']!r}"
    spec_vf = float(spec_vf.group(1))
    for mpn, *_, pd in alts:
        vf, ir = _numbers(pd["VF"][0])[0], _numbers(pd["IR"][0])[0] * 1e-9
        assert vf <= spec_vf, (mpn, vf, spec_vf)
        vf = spec_vf          # the window is re-run at the bound the Spec states
        assert "20 V" in pd["IR"][0] and "nA" in pd["IR"][0], pd["IR"]
        monkeypatch.setattr(B, "HOLD_D_VF_MAX_V", max(vf, B.HOLD_D_VF_MAX_V))
        monkeypatch.setattr(B, "HOLD_D_IR_MAX_A", max(ir, B.HOLD_D_IR_MAX_A))
        assert B.t_hold_s("min") >= 1.5 and B.t_hold_s("max") <= 3.0, mpn
        assert abs(B.t_hold_s("nom") - 2.0) <= 0.2, mpn
        for absence in (1.0, 1.5, 2.0, 5.0):
            assert B.t_hold_s("min", absence_s=absence) >= 1.5, (mpn, absence)
        monkeypatch.undo()

    lm = rows["LM339DR"]
    own = _part_data(lm)
    for mpn, *_, pd in _alternates(lm):
        for key, limits in (("VIO", B.LM339_VIO_MAX_V), ("IIB", B.LM339_IIB_MAX_A), ("IIO", B.LM339_IIO_MAX_A)):
            scale = 1e-3 if "mV" in pd[key][0] else 1e-9
            got = [x * scale for x in _numbers(pd[key][0].split(",")[0])]
            assert got[0] <= limits["25C"] + 1e-12 and got[1] <= limits["0-70C"] + 1e-12, (mpn, key, got)
        assert pd["Pinout"][0] == own["Pinout"][0], mpn

    bat = rows["BAT54S-7-F"]
    for mpn, *_, pd in _alternates(bat):
        assert pd["Configuration"][0] == _part_data(bat)["Configuration"][0], mpn

    entry = rows[B.PARTS["entry_c"].mpn]
    for mpn, *_, pd in _alternates(entry):
        ir = pd["Insulation Resistance"][0]
        assert ir.startswith(">=") and _numbers(ir[2:])[0] >= ENTRY_C_IR_OHM_F and "ohm*F" in ir, (mpn, ir)

    sensor = rows["CL10B105KA8NNNC"]
    base = _numbers(_part_data(sensor)["DC bias at 3.0 V"][0])[0]
    for mpn, *_, pd in _alternates(sensor):
        assert _numbers(pd["DC bias at 3.0 V"][0])[0] >= base, (mpn, pd["DC bias at 3.0 V"])

    ald = rows[B.PARTS["bank_balance"].mpn]
    for mpn, *_, pd in _alternates(ald):
        lo, hi = _numbers(pd["Operating temperature"][0].replace(" to ", " "))[:2]
        assert lo <= B.T_AMB_RANGE_C[0] and hi >= B.T_AMB_RANGE_C[1], (mpn, lo, hi)

    # The hold capacitor (HOLD -> AGND, film): its insulation time constant is the leak in the
    # hold-time budget (npf_budget HOLD_C_LEAK_OHM, Mohm, x HOLD_C in uF = seconds); the part
    # and every alternate state at least that, from the maker's sheet (fab-prep Task 5b).
    hold_c = [r for r, by in pads.items() if r.rstrip("0123456789") == "C"
              and set(by.values()) == {"HOLD", "AGND"}]
    assert len(hold_c) == 1, hold_c
    (row,) = assigned[hold_c[0]][1]
    for mpn, pd in [(row["MPN"], _part_data(row))] + [(a[0], a[-1]) for a in _alternates(row)]:
        assert not _hold_tau_failures(pd), (mpn, _hold_tau_failures(pd))


def test_procurement_problems_are_open_owner_items():
    """A row that is not Active, has no MPN, or shows no stock anywhere it was read carries an
    Open entry for the owner -- unless a checked alternate covers it: an Active alternate with
    stock (controller ruling 3), or a part ruling 3 kept by name (KEPT_BY_RULING_3, with the
    ruling in its Note). Every Open entry is addressed to the owner."""
    for r in _map():
        tag = f"{r['Value']} ({r['Footprint']})"
        if r["Open"]:
            assert r["Open"].startswith("OWNER"), tag
        if r["Placement"] == "no-part":
            continue
        needs = (r["Status"] not in ("Active", "no DigiKey record; Farnell STOCKED")
                 or not _real(r) or not _stocked(r["Stock"]))
        covered = any(st == "Active" and _stocked(sk) for _, _, st, sk, _ in _alternates(r))
        kept = (KEPT_BY_RULING_3.get(r["MPN"]) == r["Status"] and "ruling 3" in r["Note"]
                and _stocked(r["Stock"]))
        assert r["Open"] or not needs or covered or kept, (
            f"{tag}: {r['Status']}, stock {r['Stock']!r}, no Open entry and no stocked alternate")


def test_the_comparators_refuse_known_bad_parts():
    """Controls, committed (fix round 2): each check above is called directly on a part it must
    refuse, so a comparator that has gone permissive fails here rather than passing every real
    row in silence. Lines are found by their nets or by what the BOM states, never by
    designator."""
    bom = _bom_rows()
    _ensure_netlist()
    pads = parse_netlist(NETLIST)

    # The rail-failure divider's high leg (VBAT -> VBAT_UV, 0.1 % on the BOM) given +/-1 % data.
    (hi,) = [r for r, by in pads.items() if r.rstrip("0123456789") == "R"
             and set(by.values()) == {"VBAT", "VBAT_UV"}]
    assert bom[hi]["Tolerance"] == "0.1%", bom[hi]
    one_pct = {"Resistance": (bom[hi]["Value"].replace("k", " kOhms"), "dk"),
               "Tolerance": ("±1%", "dk")}
    assert _rating_failures(hi, bom[hi], one_pct, "control"), "a 1 % part passed a 0.1 % line"
    assert not _rating_failures(hi, bom[hi], {**one_pct, "Tolerance": ("±0.1%", "dk")}, "control")

    # A C0G line given an X7R part; the same part with C0G passes.
    c0g = next(r for r, line in bom.items() if line["Dielectric"] == "C0G")
    cap = {"Capacitance": (bom[c0g]["Value"].replace("pF", " pF").replace("nF", " nF"), "dk"),
           "Tolerance": ("±5%", "dk"), "Voltage - Rated": ("50V", "dk")}
    assert _rating_failures(c0g, bom[c0g], {**cap, "Temperature Coefficient": ("X7R", "dk")}, "control")
    assert not _rating_failures(c0g, bom[c0g], {**cap, "Temperature Coefficient": ("C0G, NP0", "dk")}, "control")

    # A film line given a ceramic part.
    film = next(r for r, line in bom.items() if line["Dielectric"].startswith("Film") and line["Voltage"])
    ceramic = {"Capacitance": ("2.2 µF", "dk"), "Tolerance": ("±5%", "dk"),
               "Voltage - Rated": ("100V", "dk"), "Temperature Coefficient": ("X7R", "dk")}
    assert bom[film]["Value"] == "2.2uF", bom[film]
    assert _rating_failures(film, bom[film], ceramic, "control"), "a ceramic part passed a film line"
    # The positive counterpart: a metallized PET film part at 5 % and 63 V passes the same line,
    # and polypropylene does not pass a line that names PET.
    pet = {"Capacitance": ("2.2 µF", "dk"), "Tolerance": ("±5%", "dk"),
           "Voltage Rating - DC": ("63V", "dk"),
           "Dielectric Material": ("Polyester, Polyethylene Terephthalate (PET), Metallized - Stacked", "dk")}
    assert "PET" in bom[film]["Dielectric"], bom[film]
    assert not _rating_failures(film, bom[film], pet, "control"), "a PET film part failed a PET film line"
    pp = {**pet, "Dielectric Material": ("Polypropylene (PP), Metallized", "dk")}
    assert _rating_failures(film, bom[film], pp, "control"), "a polypropylene part passed a PET line"

    # The hold capacitor's insulation time constant (fab-prep Task 5b fix round 1): 1250 s from
    # a data sheet passes; 1000 s, a distributor tag, or a figure without seconds does not.
    ds = "ds TDK B3252* data sheet (June 2026) p.19"
    assert not _hold_tau_failures({"Insulation time constant": (">=1250 s (CR > 0.33 uF)", ds)})
    assert _hold_tau_failures({"Insulation time constant": (">=1000 s (CR > 0.33 uF)", ds)})
    assert _hold_tau_failures({"Insulation time constant": (">=1250 s (CR > 0.33 uF)", "dk")})
    assert _hold_tau_failures({"Insulation time constant": (">=1250 Mohm*uF", ds)})
    assert _hold_tau_failures({})

    # X5R ranks worse than the lab's floor and fails the rule where the BOM states nothing;
    # X7R and C0G pass it; X7R fails a C0G line.
    assert DIELECTRIC_RANK["X5R"] > DIELECTRIC_RANK[LAB_RULE_WORST]
    assert not _dielectric_ok("X5R", "") and not _dielectric_ok("X7S", "")
    assert _dielectric_ok("X7R", "") and _dielectric_ok("C0G", "")
    assert not _dielectric_ok("X7R", "C0G")

    # A Substitutes=Yes Spec without "only", and an alternate row left at No, are refused.
    lm = next(r for r in _map() if r["MPN"] == "LM339DR")
    assert not _alternate_spec_problems(lm)
    assert _alternate_spec_problems({**lm, "Spec": lm["Spec"][: -len(" only")]})
    assert _alternate_spec_problems({**lm, "Substitutes": "No"})
    nothing = {**lm, "Stock": "DigiKey=0; Newark=0; Farnell=0",
               "Alternate stock": "DigiKey=not kept in stock; Newark=not listed; Farnell=0"}
    assert _alternate_spec_problems(nothing), "a row with nothing stocked passed as sourced"

    # _stocked refuses a record with no stock and accepts one with some.
    assert not _stocked("DigiKey=0; Newark=0; Farnell=0")
    assert not _stocked("DigiKey=not kept in stock; Newark=not listed; Farnell=not listed")
    assert _stocked("DigiKey=0; Newark=0; Farnell=3,000")
