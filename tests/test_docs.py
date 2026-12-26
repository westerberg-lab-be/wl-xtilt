"""The public documents: links resolve, and their numbers are the design's numbers."""
import math
import re
import sys
from pathlib import Path

import pytest

from wl_xtilt.convert import DEFAULT, ISOTROPY_UNCERTAINTY, device_live, volts_to_g
from wl_xtilt.geometry import BOARD_OUTLINE_MM

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))
import npf_budget as nb  # noqa: E402

GUIDES = ["README.md", "docs/README.md", "docs/user-guide.md", "docs/how-it-works.md",
          "docs/building.md", "docs/development.md", "model/README.md"]


def _text(name):
    return (ROOT / name).read_text()


def _anchor(heading):
    h = re.sub(r"[`*]", "", heading.strip().lower())
    return re.sub(r"[^\w\- ]", "", h).replace(" ", "-")


@pytest.mark.parametrize("name", GUIDES)
def test_every_local_link_and_picture_resolves(name):
    links = re.findall(r"\]\(([^)\s]+)\)", _text(name))
    assert links
    for link in links:
        if link.startswith("http"):
            continue
        path, _, frag = link.partition("#")
        target = (ROOT / name).parent / path if path else ROOT / name
        assert target.exists(), f"{name} links to {link}, which does not exist"
        if frag:
            heads = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
            assert frag in {_anchor(h) for h in heads}, f"{name}: no heading for {link}"


def test_pictures_have_alt_text_and_the_model_fits_githubs_viewer():
    for name in GUIDES:
        for alt in re.findall(r"!\[([^\]]*)\]", _text(name)):
            assert alt.strip(), name
    assert (ROOT / "model/wl-xtilt.stl").stat().st_size < 10e6


def test_the_readmes_python_example_is_true():
    assert "volts_to_g(2.625)                # 0.5 " in _text("README.md")
    assert volts_to_g(2.625) == pytest.approx(0.5)
    still, swap, off = volts_to_g([0.250, 0.125, 0.0])
    assert still == 0.0 and math.isnan(swap) and math.isnan(off)
    assert device_live(0.0) is False
    assert math.isnan(volts_to_g(-5.0))


def test_the_documents_numbers_are_the_designs():
    readme, user, how, build = (_text(f) for f in (
        "README.md", "docs/user-guide.md", "docs/how-it-works.md", "docs/building.md"))
    assert f"V = {DEFAULT.pedestal_v:.3f} + {DEFAULT.span_v:.3f} × (a / 1 g)" in readme
    w, h = BOARD_OUTLINE_MM
    assert f"{w:.0f} × {h:.0f} mm" in readme and f"{w:.0f} × {h:.0f} mm" in build
    assert f"±{ISOTROPY_UNCERTAINTY * 100:.1f} %" in readme
    assert nb.mark_v() == pytest.approx(0.125, abs=0.025)
    for bars, v in enumerate(nb.gauge_thresholds_v(), 1):
        assert f"| {bars} | above {v:.2f} V |" in user
    hours = 2.2 / nb.design_load_a()
    assert f"Up to about {hours / 24:.0f} days on a 2200 mAh pack" in readme
    # three comparator inputs sit on VBAT_SENSE (tests/test_netlist.py counts them)
    aged = nb.holdover_eol_s(nb.gauge1_cue_min_v(3), nb.design_load_a())
    assert f"about {aged:.0f} seconds" in user, aged
    assert "4.670 V" in build and "0.544" in how and "0.385" in how


def test_the_documents_say_nothing_has_been_built():
    for name in ("README.md", "docs/user-guide.md", "docs/building.md"):
        assert re.search(r"not built|No unit has been built|Nobody has built", _text(name)), name


def test_the_committed_diagrams_are_what_the_generator_draws(tmp_path, monkeypatch):
    pytest.importorskip("fontTools")
    pytest.importorskip("build123d")
    sys.path.insert(0, str(ROOT / "docs" / "figures"))
    import gen_diagrams as gd
    if not (gd.STYLE / "03-type/fonts").is_dir():
        pytest.skip("needs a wl-style checkout for the lab's typefaces")
    committed = gd.MEDIA
    monkeypatch.setattr(gd, "MEDIA", tmp_path)
    for draw in (gd.system, gd.signal_chain, gd.output_levels, gd.power, gd.load_path):
        draw()
    drawn = sorted(tmp_path.glob("*.svg"))
    assert len(drawn) == 5
    for f in drawn:
        assert f.read_text() == (committed / f.name).read_text(), f"{f.name} is stale"
