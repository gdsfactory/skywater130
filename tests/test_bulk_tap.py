"""Tests for the bulk_tap PCell: geometry follows the DRC rules it is built from."""

import json
import os
import subprocess
from pathlib import Path

import gdsfactory as gf
import klayout.db as kdb
import pytest

from sky130.layers import LAYER
from sky130.pcells.bulk_tap import SKY130_BULK_TAP_RULES, bulk_tap

DRCTESTING = Path(
    os.environ.get(
        "DRCTESTING_PROJECT", Path.home() / "Documents/GF_Software/drctesting"
    )
)
RUN_DRCGEN = Path(__file__).parents[1] / "notebooks" / "run_drcgen.py"


def region(c: gf.Component, layer: tuple[int, int]) -> kdb.Region:
    return kdb.Region(c.begin_shapes_rec(c.kcl.layer(*layer))).merged()


def enclosed(inner: kdb.Region, outer: kdb.Region, enclosure_um: float) -> bool:
    return (inner.sized(round(enclosure_um * 1000)) - outer).is_empty()


def test_bulk_tap_has_bulk_port() -> None:
    port = bulk_tap()["BULK"]
    assert port.port_type == "electrical"
    assert port.layer == gf.get_layer(LAYER.met1drawing)


@pytest.mark.parametrize("doping", ["n", "p"])
def test_bulk_tap_enclosures(doping: str) -> None:
    rules = SKY130_BULK_TAP_RULES
    c = bulk_tap(doping=doping, width=1.0)
    licon, mcon = region(c, LAYER.licon1drawing), region(c, LAYER.mcondrawing)
    tap, li1, met1 = (
        region(c, LAYER.tapdrawing),
        region(c, LAYER.li1drawing),
        region(c, LAYER.met1drawing),
    )
    implant = region(c, LAYER.nsdmdrawing if doping == "n" else LAYER.psdmdrawing)
    size = round(rules["contact_size"] * 1000)

    assert licon.count() >= 1
    assert mcon.count() == licon.count()
    for cuts in (licon, mcon):
        assert all(p.bbox().width() == p.bbox().height() == size for p in cuts.each())
    assert licon.space_check(round(rules["licon_space"] * 1000)).is_empty()
    assert mcon.space_check(round(rules["mcon_space"] * 1000)).is_empty()
    assert enclosed(licon, tap, rules["tap_enclosure_of_licon"])
    assert enclosed(licon, li1, rules["li1_enclosure_of_licon"])
    assert enclosed(mcon, li1, 0)
    assert enclosed(mcon, met1, rules["met1_enclosure_of_mcon"])
    assert enclosed(tap, implant, rules["implant_enclosure_of_tap"])
    assert min(implant.bbox().width(), implant.bbox().height()) >= round(
        rules["implant_min_width"] * 1000
    )
    assert met1.area() >= rules["met1_min_area"] * 1e6
    if doping == "n":
        nwell = region(c, LAYER.nwelldrawing)
        assert enclosed(tap, nwell, rules["nwell_enclosure_of_tap"])
        assert min(nwell.bbox().width(), nwell.bbox().height()) >= round(
            rules["nwell_min_width"] * 1000
        )
    else:
        assert region(c, LAYER.nwelldrawing).is_empty()


@pytest.mark.skipif(
    not DRCTESTING.exists(),
    reason="needs a doplaydo/drctesting checkout (DRCTESTING_PROJECT)",
)
@pytest.mark.parametrize("doping", ["n", "p"])
def test_bulk_tap_drc_clean(doping: str, tmp_path: Path) -> None:
    gds = tmp_path / f"bulk_tap_{doping}.gds"
    bulk_tap(doping=doping, width=1.0).write_gds(gds)
    result = subprocess.run(
        [
            "uv",
            "run",
            "--project",
            str(DRCTESTING),
            "python",
            str(RUN_DRCGEN),
            "sky130",
            str(gds),
            str(tmp_path / "drc.lyrdb"),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(result.stdout.splitlines()[-1]) == {}
