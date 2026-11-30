"""Bulk (body) tap: met1 → mcon → li1 → licon → doped tap, sized from the DRC rules passed in."""

from __future__ import annotations

from math import ceil, floor
from typing import Literal, TypedDict

import gdsfactory as gf
from gdsfactory.add_pins import add_electrical_pins

from sky130.layers import LAYER

__all__ = ["SKY130_BULK_TAP_RULES", "BulkTapRules", "bulk_tap"]


class BulkTapRules(TypedDict):
    """DRC values (um, um²) a bulk tap is built from."""

    contact_size: float
    licon_space: float
    mcon_space: float
    tap_enclosure_of_licon: float
    li1_enclosure_of_licon: float
    met1_enclosure_of_mcon: float
    met1_min_area: float
    implant_enclosure_of_tap: float
    implant_min_width: float
    nwell_enclosure_of_tap: float
    nwell_min_width: float


# rule names from the sky130A KLayout deck (libs.tech/klayout/drc/sky130A.lydrc) and the SkyWater periphery rules
SKY130_BULK_TAP_RULES = BulkTapRules(
    contact_size=0.17,  # licon.1, ct.1
    licon_space=0.17,  # licon.2
    mcon_space=0.19,  # ct.2
    tap_enclosure_of_licon=0.12,  # licon.7 (one of 2 opposite edges, applied on all sides)
    li1_enclosure_of_licon=0.08,  # li.5 (2 opposite edges, applied on all sides)
    met1_enclosure_of_mcon=0.06,  # m1.5 (2 opposite edges, applied on all sides; m1.4 is 0.03)
    met1_min_area=0.083,  # m1.6
    implant_enclosure_of_tap=0.125,  # nsd.5a / psd.5a
    implant_min_width=0.38,  # nsdm.2 / psdm.2
    nwell_enclosure_of_tap=0.18,  # difftap.10
    nwell_min_width=0.84,  # nwell.1
)


@gf.cell
def bulk_tap(
    doping: Literal["n", "p"] = "p",
    width: float = 1.0,
    rules: BulkTapRules = SKY130_BULK_TAP_RULES,
) -> gf.Component:
    """Return a bulk tap: a row of licon + mcon stacks on an N+ (n-well, PMOS body) or P+ (substrate, NMOS body) tap.

    Args:
        doping: "n" for an N+ tap inside an n-well, "p" for a P+ substrate tap.
        width: tap length along x in um.
        rules: DRC values the geometry is derived from.
    """
    size = rules["contact_size"]
    pitch = size + max(
        rules["licon_space"], rules["mcon_space"]
    )  # licon and mcon stacked
    tap_enclosure = rules["tap_enclosure_of_licon"]
    columns = max(1, floor((width - 2 * tap_enclosure - size) / pitch + 1e-9) + 1)
    span = size + (columns - 1) * pitch
    width = max(width, span + 2 * tap_enclosure)
    height = size + 2 * tap_enclosure
    implant = rules["implant_enclosure_of_tap"]
    implant_height = max(height + 2 * implant, rules["implant_min_width"])

    c = gf.Component()

    def box(size_xy: tuple[float, float], layer: tuple[int, int]) -> None:
        c.add_ref(gf.c.rectangle(size_xy, layer=layer, centered=True))

    box((width, height), LAYER.tapdrawing)
    box(
        (width + 2 * implant, implant_height),
        LAYER.nsdmdrawing if doping == "n" else LAYER.psdmdrawing,
    )
    if doping == "n":
        nwell = max(
            rules["nwell_enclosure_of_tap"], (rules["nwell_min_width"] - height) / 2
        )
        box((width + 2 * nwell, height + 2 * nwell), LAYER.nwelldrawing)

    for i in range(columns):
        for cut in (LAYER.licon1drawing, LAYER.mcondrawing):
            ref = c.add_ref(gf.c.rectangle((size, size), layer=cut, centered=True))
            ref.dmove((-span / 2 + size / 2 + i * pitch, 0))

    li1 = rules["li1_enclosure_of_licon"]
    box((span + 2 * li1, size + 2 * li1), LAYER.li1drawing)
    metal = rules["met1_enclosure_of_mcon"]
    min_area_height = ceil(rules["met1_min_area"] / (span + 2 * metal) / 0.01) * 0.01
    metal_height = max(size + 2 * metal, min_area_height)
    box((span + 2 * metal, metal_height), LAYER.met1drawing)
    c.add_port(
        "BULK",
        center=(0, 0),
        width=span + 2 * metal,
        orientation=90,
        layer=LAYER.met1drawing,
        port_type="electrical",
    )
    c.flatten()
    add_electrical_pins(c, port_pin_mapping={"BULK": ["BULK"]})
    return c
