"""Trim one kicad-happy run folder to the part of it worth committing.

The raw analyzer outputs are 0.1-2 MB each and carry absolute paths to the machine
that ran them, so they stay ignored (`.gitignore` in this folder). What a reviewer
needs from them is the list of findings each analyzer raised, which is what
`kicad-happy-review.md` dispositions one by one. This writes exactly that:

    python3 hardware/tilt/analysis/trim_findings.py hardware/tilt/analysis/<run>

-> `<run>/../findings-<run>.json`: for each analyzer present, its schema version,
the KiCad / simulator version it reports, its own summary block, and every finding
reduced to rule, severity, summary, components and nets. Any absolute path is
rewritten relative to the repository root, and any other home path is replaced with
`<home>`, so the committed file names nothing about the machine.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ANALYZERS = ("schematic", "pcb", "cross_analysis", "emc", "emc_analytical", "thermal", "spice")
KEEP = ("rule_id", "severity", "summary", "components", "nets")


def _scrub(obj):
    if isinstance(obj, str):
        s = obj.replace(str(REPO) + "/", "").replace(str(REPO), ".")
        return re.sub(r"/(?:Users|home|private)/[^\s\"']*", "<home>", s)
    if isinstance(obj, list):
        return [_scrub(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _scrub(v) for k, v in obj.items()}
    return obj


def trim(run: Path) -> dict:
    out = {"run": run.name, "produced_by": "hardware/tilt/analysis/trim_findings.py"}
    for name in ANALYZERS:
        f = run / f"{name}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        entry = {
            "schema_version": d.get("schema_version"),
            "kicad_version": d.get("kicad_version"),
            "simulator": d.get("simulator"),
            "summary": d.get("summary"),
            "findings": [{k: x.get(k) for k in KEEP} | {"title": x.get("title")}
                         if name.startswith("emc") else {k: x.get(k) for k in KEEP}
                         for x in d.get("findings", [])],
        }
        if name == "spice":
            entry["results"] = [{k: r.get(k) for k in ("subcircuit_type", "components", "status")}
                                for r in d.get("simulation_results", [])]
        out[name] = {k: v for k, v in entry.items() if v is not None}
    return _scrub(out)


if __name__ == "__main__":
    run = Path(sys.argv[1]).resolve()
    dest = run.parent / f"findings-{run.name}.json"
    dest.write_text(json.dumps(trim(run), indent=1, sort_keys=False) + "\n")
    print(dest.relative_to(REPO))
