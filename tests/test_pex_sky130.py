"""Consistency checks for the gfpex default PEX rules of SkyWater SKY130."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest

gfpex = pytest.importorskip("gfpex")
gfschema = pytest.importorskip("gfschema")

from sky130.layers import LAYER  # noqa: E402
from sky130.pex.rules import DEFAULT_PEX_RULES_CONFIG as CFG  # noqa: E402

# Magic's implicit p-well (the substrate under everything without an nwell). The overlap and side-overlap tables
# carried over from gf-pex reference it, but no LayerInfo defines it.
MAGIC_IMPLICIT_LAYERS = {"pwell"}

# The layers the sky130/lvs/rules.py MOS templates name as their terminals' contact_landing_layer
LVS_CONTACT_LANDING_LAYERS = {"nsdm", "psdm", "poly"}


def test_default_rules_is_technology() -> None:
    assert isinstance(CFG, gfschema.Technology)


def test_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "sky130_pex.json"
    gfpex.techfile_save_json(CFG, path)
    assert gfpex.techfile_load_json(path) == CFG


def test_names_resolve() -> None:
    known = {layer.name for layer in CFG.layers}
    known |= {computed_layer.name for computed_layer in CFG.computed_layers}
    used = {
        stack_layer.name
        for stack_layer in CFG.process_stack.layers
        if stack_layer.WhichOneof("parameters") in ("metal_layer", "diffusion_layer")
    }
    for contact in gfpex.techfile_get_stack_contacts(CFG):
        used |= {contact.name, contact.layer_below, contact.metal_above}
    resistance = CFG.process_parasitics.resistance
    used |= {row.layer_name for row in resistance.layers}
    used |= {
        name
        for row in resistance.contacts
        for name in (row.contact_name, row.device_layer_name, row.layer_above)
    }
    used |= {row.via_name for row in resistance.vias}
    capacitance = CFG.process_parasitics.capacitance
    used |= {row.layer_name for row in capacitance.substrates}
    used |= {
        name
        for row in capacitance.overlaps
        for name in (row.top_layer_name, row.bottom_layer_name)
    }
    used |= {row.layer_name for row in capacitance.sidewalls}
    used |= {
        name
        for row in capacitance.sideoverlaps
        for name in (row.in_layer_name, row.out_layer_name)
    }
    assert used - known - MAGIC_IMPLICIT_LAYERS == set()


def test_drawing_gds_pairs_match_layer_map() -> None:
    for layer in CFG.layers:
        member = getattr(LAYER, f"{layer.name}drawing", None) or getattr(
            LAYER, layer.name
        )
        assert (layer.drawing_gds_pair.layer, layer.drawing_gds_pair.datatype) == (
            member.layer,
            member.datatype,
        ), layer.name


def test_metal_z_monotonic() -> None:
    metals = [
        stack_layer.metal_layer
        for stack_layer in CFG.process_stack.layers
        if stack_layer.HasField("metal_layer")
    ]
    assert len(metals) > 1
    for below, above in pairwise(metals):
        if above.z == below.z:  # ncap/cap variants of the same physical metal
            assert above.thickness == below.thickness
            continue
        assert above.z >= below.z + below.thickness


def test_z_lookup_covers_contacts() -> None:
    z_lookup = gfpex.techfile_build_layer_z_lookup(CFG)
    contacts = gfpex.techfile_get_stack_contacts(CFG)
    assert contacts
    missing = {contact.name for contact in contacts} - set(z_lookup)
    assert not missing


def test_stack_names_unique() -> None:
    # A stack entry is referenced by name; a repeated name makes the reference ambiguous.
    names = [stack_layer.name for stack_layer in CFG.process_stack.layers]
    assert len(names) == len(set(names))


def test_contacts_price_the_lvs_landing_layers() -> None:
    """gfpex prices each LVS contact_landing_layer with a contact resistance, and reaches the licon above it through
    the drawing layer of its computed layer (licon1)."""
    cache = gfpex.technology_build_extraction_cache(CFG)
    assert LVS_CONTACT_LANDING_LAYERS <= set(cache.contact_resistance_by_device_layer)
    for landing_layer in LVS_CONTACT_LANDING_LAYERS:
        contacts_above = cache.bottom_up_connectivity[landing_layer]
        assert {
            cache.drawing_layer_by_computed_layer[name] for name in contacts_above
        } == {"licon1"}
