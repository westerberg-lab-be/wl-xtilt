"""Run LTspice headless on macOS and read what it writes.

LTspice 26 for macOS is the Windows program inside a CrossOver (Wine) bundle. Batch mode works:

    <LTspice.app>/Contents/SharedSupport/ltspice/bin/wine --bottle=default --wait-children \
        'C:\\Program Files\\ADI\\LTspice\\LTspice.exe' -b 'Z:\\path\\to\\bench.net'

writes bench.log (UTF-8) and bench.raw (UTF-16LE header, then binary) beside the netlist and
opens no window. The Mac file system is drive Z: inside the bottle. Found 2026-12-07; the bundle's
own launcher (bin/run_ltspice) runs the same program with the GUI driver. A `-b` run takes ~3 s
of Wine start-up plus the simulation itself.

SIMULATED, NOT MEASURED.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

from hardware.spice.real.models import LTSPICE_APP, wine

EXE = r"C:\Program Files\ADI\LTspice\LTspice.exe"


def available() -> tuple[bool, str]:
    w = wine()
    if w is None:
        return False, (f"LTspice is not installed: no {LTSPICE_APP}/Contents/SharedSupport/ltspice/bin/wine "
                       f"(the app path is WL_XSHOOK_LTSPICE_APP if set, else /Applications/LTspice.app)")
    return True, ""


def win_path(p: Path) -> str:
    return "Z:" + str(Path(p).resolve()).replace("/", "\\")


def run(net: Path, timeout_s: float = 3600) -> tuple[dict[str, str], dict[str, np.ndarray], str]:
    """Run `net` in batch mode; return (raw header, {trace: array}, log text). Raises on an
    LTspice error (anything the log reports as an error, or no .raw written)."""
    w = wine()
    if w is None:
        raise RuntimeError(available()[1])
    net = Path(net)
    raw, log = net.with_suffix(".raw"), net.with_suffix(".log")
    for f in (raw, log):
        f.unlink(missing_ok=True)
    subprocess.run([str(w), "--bottle=default", "--wait-children", EXE, "-b", win_path(net)],
                   capture_output=True, timeout=timeout_s, check=False)
    text = log.read_bytes().decode("utf-8", "replace") if log.exists() else ""
    bad = [l for l in text.splitlines()
           if re.search(r"(?i)\berror\b|singular matrix|time step too small|not defined|"
                        r"does not match|unknown", l)]
    if bad or not raw.exists():
        raise RuntimeError(f"LTspice failed on {net}:\n" + "\n".join(bad or [text[-3000:]]))
    hdr, traces = read_raw(raw)
    return hdr, traces, text


def read_raw(path: Path) -> tuple[dict[str, str], dict[str, np.ndarray]]:
    """LTspice .raw (binary or ASCII values; real data). Trace names as LTspice writes them,
    e.g. 'time', 'V(p5v5)', 'I(Vpack)'. Times are made positive (LTspice flags some points with
    a negative sign in compressed files)."""
    b = Path(path).read_bytes()
    for marker in ("Binary:\n", "Values:\n"):
        i = b.find(marker.encode("utf-16-le"))
        if i >= 0:
            break
    else:
        raise ValueError(f"{path}: no Binary:/Values: section")
    header = b[:i].decode("utf-16-le")
    data = b[i + len(marker.encode("utf-16-le")):]
    h: dict[str, str] = {}
    names: list[str] = []
    in_vars = False
    for line in header.splitlines():
        if in_vars:
            parts = line.split()
            if len(parts) >= 3 and parts[0].isdigit():
                names.append(parts[1])
                continue
            in_vars = False
        if line.startswith("Variables:"):
            in_vars = True
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            h[k.strip()] = v.strip()
    nv, npt = int(h["No. Variables"]), int(h["No. Points"])
    assert len(names) == nv, (len(names), nv)
    if marker.startswith("Values"):
        raise ValueError(f"{path}: ASCII .raw is not read here; run without -ascii")
    if "complex" in h.get("Flags", ""):
        raise ValueError(f"{path}: complex (AC/noise) data is not read here")
    if "double" in h.get("Flags", ""):
        arr = np.frombuffer(data, dtype="<f8", count=nv * npt).reshape(npt, nv).copy()
    else:
        rec = np.dtype([("t", "<f8")] + [(f"v{k}", "<f4") for k in range(1, nv)])
        a = np.frombuffer(data, dtype=rec, count=npt)
        arr = np.empty((npt, nv))
        arr[:, 0] = a["t"]
        for k in range(1, nv):
            arr[:, k] = a[f"v{k}"]
    arr[:, 0] = np.abs(arr[:, 0])
    return h, {n: arr[:, k] for k, n in enumerate(names)}
