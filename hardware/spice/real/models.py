"""Where the manufacturers' SPICE models are, and how to get the ones that are not installed.

SIMULATED, NOT MEASURED. hardware/spice/vendor/models.toml is the inventory: for each model its
source, version and sha256. No model file is kept in the repository (none of the licences grants
redistribution); the benches find them at run time:

  * Analog Devices models ship inside LTspice: ltspice_lib_dir() / "sub" / <file>;
  * Texas Instruments models are downloaded by `python3 hardware/spice/real/models.py --fetch`
    into hardware/spice/vendor/downloads/<lit>/ (git-ignored).

locate(part) returns the file, or None and the reason, so a test can skip and say why.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import sys
import tomllib
import urllib.request
import zipfile
from pathlib import Path

SPICE_DIR = Path(__file__).resolve().parents[1]
MANIFEST = SPICE_DIR / "vendor" / "models.toml"
DOWNLOADS = SPICE_DIR / "vendor" / "downloads"

#: LTspice for macOS is a CrossOver (Wine) bundle. Override with WL_XSHOOK_LTSPICE_APP.
LTSPICE_APP = Path(os.environ.get("WL_XSHOOK_LTSPICE_APP", "/Applications/LTspice.app"))
#: The user's LTspice bottle (CrossOver copies the bundle's template here on first launch).
LTSPICE_BOTTLE = Path.home() / "Library" / "Application Support" / "LTspice" / "Bottles" / "ltspice"
_LIB_IN_BOTTLE = Path("drive_c/users/crossover/AppData/Local/LTspice/lib")


def manifest() -> list[dict]:
    return tomllib.loads(MANIFEST.read_text())["model"]


def entry(part: str) -> dict:
    found = [m for m in manifest() if m["part"].split()[0] == part]
    assert len(found) == 1, f"{part}: {len(found)} manifest entries"
    return found[0]


def wine() -> Path | None:
    w = LTSPICE_APP / "Contents" / "SharedSupport" / "ltspice" / "bin" / "wine"
    return w if w.exists() else None


def ltspice_lib_dir() -> Path | None:
    """The LTspice model library: the user's bottle if it has been created, else the bundle's
    own template copy."""
    for root in (LTSPICE_BOTTLE,
                 LTSPICE_APP / "Contents" / "SharedSupport" / "ltspice" / "support" / "ltspice"):
        lib = root / _LIB_IN_BOTTLE
        if (lib / "sub").is_dir():
            return lib
    return None


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locate(part: str) -> tuple[Path | None, str]:
    """(path, '') if the model for `part` is present and is the file the manifest records;
    (None, reason) otherwise."""
    m = entry(part)
    if m["where"] == "none":
        return None, f"{part}: no maker's model ({m['note'].splitlines()[0]})"
    if m["where"] == "ltspice-lib":
        lib = ltspice_lib_dir()
        if lib is None:
            return None, f"{part}: LTspice is not installed (looked in {LTSPICE_APP})"
        p = lib / "sub" / m["file"]
        if not p.exists():
            return None, f"{part}: {p} not found in the LTspice library"
    else:
        hits = sorted((DOWNLOADS / m["lit"]).rglob(m["file"])) if (DOWNLOADS / m["lit"]).is_dir() else []
        if not hits:
            return None, (f"{part}: TI model {m['lit']} not downloaded; run "
                          f"`python3 hardware/spice/real/models.py --fetch`")
        p = hits[0]
    got = sha256(p)
    if got != m["sha256"]:
        return None, (f"{part}: {p} has sha256 {got[:12]}..., not the {m['sha256'][:12]}... "
                      f"recorded in vendor/models.toml: re-check the model before trusting a result")
    return p, ""


def namespaced(part: str, out_dir: Path) -> Path:
    """A copy of a TI PSpice library whose internal subcircuits carry the part's name as a
    prefix. TI's comparator libraries reuse internal names (INPUTRANGE, HPA_COMPHYS, ...) with
    different bodies; loaded together, the simulator would silently keep the first file's
    definitions. Only names are changed; the copy goes to `out_dir` (git-ignored)."""
    p, why = locate(part)
    if p is None:
        raise FileNotFoundError(why)
    m = entry(part)
    top = m["subckt"].upper()
    tag = re.sub(r"\W", "", m["subckt"]).upper()
    text = p.read_bytes().decode("latin-1").replace("\r", "")
    names = {n.upper() for n in re.findall(r"(?im)^\s*\.subckt\s+(\S+)", text)} - {top}

    def fix(line: str) -> str:
        s = line.lstrip().lower()
        if not (s.startswith(".subckt") or s.startswith(".ends") or s.startswith("x")):
            return line
        return " ".join(f"{tag}_{t}" if t.upper() in names else t for t in line.split())

    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{tag.lower()}_ns.lib"
    body = "\n".join(fix(l) for l in text.splitlines()) + "\n"
    dst.write_text(f"* {m['part']}: {m['title']} ({m['lit']}), {m['version']}\n"
                   f"* sha256 of the original {sha256(p)}; internal subcircuits prefixed {tag}_\n"
                   + body)
    return dst


def fetch(lits: list[str] | None = None) -> None:
    """Download every TI model the manifest lists (or `lits`) into DOWNLOADS and check it."""
    for m in manifest():
        if m["where"] != "download" or (lits and m["lit"] not in lits):
            continue
        dst = DOWNLOADS / m["lit"]
        if locate(m["part"].split()[0])[0] is not None:
            print(f"{m['lit']}: present and verified, not fetched again")
            continue
        req = urllib.request.Request(m["url"], headers={"User-Agent": "Mozilla/5.0"})
        print(f"{m['lit']}: {m['url']}", flush=True)
        data = urllib.request.urlopen(req, timeout=60).read()
        z = hashlib.sha256(data).hexdigest()
        if z != m["zip_sha256"]:
            print(f"  zip sha256 {z} differs from the manifest's (TI may have re-packed it); "
                  f"checking the model file itself")
        dst.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(io.BytesIO(data)).extractall(dst)
        p, why = locate(m["part"].split()[0])
        print(f"  {'ok: ' + str(p) if p else 'FAILED: ' + why}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fetch", action="store_true", help="download the TI models")
    args = ap.parse_args()
    if args.fetch:
        fetch()
    for m in manifest():
        p, why = locate(m["part"].split()[0])
        print(f"{m['part']:26s} {str(p) if p else why}")
    print(f"LTspice: {wine() or 'not installed'}; library {ltspice_lib_dir()}")
    sys.exit(0)
