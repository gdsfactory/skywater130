"""Default gfpex parasitic-extraction rules for SkyWater SKY130 (sky130A).

Usage::

    from sky130.pex.rules import DEFAULT_PEX_RULES_CONFIG  # a gfschema.Technology (gfpex >= 0.4)

Provenance: every layer, stack entry and coefficient here is carried over unchanged from gf-pex 0.4.0
``gfpexconfg/sky130A.py`` (``build_pex_config``), which derives from the KPEX sky130A technology definition and
Magic's sky130A.tech extraction defaults. Four deliberate departures from that source: the MiM plate over met4 is
named ``cap2m`` as in ``sky130.layers.LAYER``; the duplicate li1-over-nwell overlap entry is dropped; the ``iox``
sidewall dielectric has k = 3.9 (SiO2) instead of 0.39; and the dielectrics the source repeats after each metal
variant get unique names (``nild5_capm``, ``nild6_cap2m``, ``capild_met4``). Section comments carry the provenance tag:
    FOUNDRY <source>   value stated by a foundry document
    DERIVED <formula>  computed from foundry values (C = 8.854·k/t aF/µm², Rs = ρ/t, series t/k, ...)
    ASSUMED <source>   borrowed from the closest open PDK (gf-pex gfpexconfg/<pdk>.py:line) or literature
    PALACE-FIT         fitted with gf-pex benchmarks/palace_benchmark.py

Units (gfpex Technology): µm; sheet resistance mΩ/sq; contact/via resistance mΩ/cut; area, overlap and substrate
capacitance aF/µm²; perimeter and side-overlap aF/µm; sidewall in Magic form, `capacitance` aF/µm at a
1 µm reference spacing, C = capacitance·L/(s + offset) (a parallel plate gives 8.854·k·t with offset 0).
"""

#
# This creates a technology definition example for sky130A:
# https://skywater-pdk.readthedocs.io/en/main/_images/metal_stack.svg
#

from __future__ import annotations

from gfschema import (
    CapacitanceInfo,
    ComputedLayer,
    LayerGds,
    LayerInfo,
    LayerRef,
    ProcessStackInfo,
    ResistanceInfo,
    Technology,
)

__all__ = ["DEFAULT_PEX_RULES_CONFIG", "build_pex_rules_config"]

DNWELL = LayerInfo.PURPOSE_DNWELL
NWELL = LayerInfo.PURPOSE_NWELL
DIFF = LayerInfo.PURPOSE_DIFF
N_P_TAP = LayerInfo.PURPOSE_NTAP_OR_PTAP
NTAP = LayerInfo.PURPOSE_NTAP
PTAP = LayerInfo.PURPOSE_PTAP
PIMP = LayerInfo.PURPOSE_P_IMPLANT
NIMP = LayerInfo.PURPOSE_N_IMPLANT
CONT = LayerInfo.PURPOSE_CONTACT
METAL = LayerInfo.PURPOSE_METAL
VIA = LayerInfo.PURPOSE_VIA
MIM = LayerInfo.PURPOSE_MIM_CAP

# TODO: Replace the current tech.layers, tech.computed_layers and tech.process_stack with existing API on gdsfactory


def _build_layers(tech: Technology) -> None:
    # FOUNDRY SkyWater sky130 GDS layer map (drawing pairs match sky130.layers.LAYER)
    #                    purpose  name      drw_gds       pin_gds       label_gds     description
    tech.layers.append(
        LayerInfo(
            purpose=DNWELL,
            name="dnwell",
            drawing_gds_pair=LayerGds(layer=64, datatype=18),
            description="Deep N-well",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=NWELL,
            name="nwell",
            drawing_gds_pair=LayerGds(layer=64, datatype=20),
            pin_gds_pair=LayerGds(layer=64, datatype=16),
            label_gds_pair=LayerGds(layer=64, datatype=5),
            description="N-well region",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=DIFF,
            name="diff",
            drawing_gds_pair=LayerGds(layer=65, datatype=20),
            pin_gds_pair=LayerGds(layer=65, datatype=16),
            label_gds_pair=LayerGds(layer=65, datatype=5),
            description="Active (diffusion) area",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=N_P_TAP,
            name="tap",
            drawing_gds_pair=LayerGds(layer=65, datatype=44),
            description="Active (diffusion) area (type equal to the well/substrate underneath) (i.e., N+ and P+)",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=PIMP,
            name="psdm",
            drawing_gds_pair=LayerGds(layer=94, datatype=20),
            description="P+ source/drain implant",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=NIMP,
            name="nsdm",
            drawing_gds_pair=LayerGds(layer=93, datatype=44),
            description="N+ source/drain implant",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="poly",
            drawing_gds_pair=LayerGds(layer=66, datatype=20),
            pin_gds_pair=LayerGds(layer=66, datatype=16),
            label_gds_pair=LayerGds(layer=66, datatype=5),
            description="Polysilicon",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=CONT,
            name="licon1",
            drawing_gds_pair=LayerGds(layer=66, datatype=44),
            description="Contact to local interconnect",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="li1",
            drawing_gds_pair=LayerGds(layer=67, datatype=20),
            pin_gds_pair=LayerGds(layer=67, datatype=16),
            label_gds_pair=LayerGds(layer=67, datatype=5),
            description="Local interconnect",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=VIA,
            name="mcon",
            drawing_gds_pair=LayerGds(layer=67, datatype=44),
            description="Contact from local interconnect to met1",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="met1",
            drawing_gds_pair=LayerGds(layer=68, datatype=20),
            pin_gds_pair=LayerGds(layer=68, datatype=16),
            label_gds_pair=LayerGds(layer=68, datatype=5),
            description="Metal 1",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=VIA,
            name="via",
            drawing_gds_pair=LayerGds(layer=68, datatype=44),
            description="Contact from met1 to met2",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="met2",
            drawing_gds_pair=LayerGds(layer=69, datatype=20),
            pin_gds_pair=LayerGds(layer=69, datatype=16),
            label_gds_pair=LayerGds(layer=69, datatype=5),
            description="Metal 2",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=VIA,
            name="via2",
            drawing_gds_pair=LayerGds(layer=69, datatype=44),
            description="Contact from met2 to met3",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="met3",
            drawing_gds_pair=LayerGds(layer=70, datatype=20),
            pin_gds_pair=LayerGds(layer=70, datatype=16),
            label_gds_pair=LayerGds(layer=70, datatype=5),
            description="Metal 3",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=VIA,
            name="via3",
            drawing_gds_pair=LayerGds(layer=70, datatype=44),
            description="Contact from cap above met3 to met4",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=MIM,
            name="capm",
            drawing_gds_pair=LayerGds(layer=89, datatype=44),
            description="MiM capacitor plate over metal 3",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="met4",
            drawing_gds_pair=LayerGds(layer=71, datatype=20),
            pin_gds_pair=LayerGds(layer=71, datatype=16),
            label_gds_pair=LayerGds(layer=71, datatype=5),
            description="Metal 4",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=MIM,
            name="cap2m",
            drawing_gds_pair=LayerGds(layer=97, datatype=44),
            description="MiM capacitor plate over metal 4",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=VIA,
            name="via4",
            drawing_gds_pair=LayerGds(layer=71, datatype=44),
            description="Contact from met4 to met5 (no MiM cap)",
        )
    )
    tech.layers.append(
        LayerInfo(
            purpose=METAL,
            name="met5",
            drawing_gds_pair=LayerGds(layer=72, datatype=20),
            pin_gds_pair=LayerGds(layer=72, datatype=16),
            label_gds_pair=LayerGds(layer=72, datatype=5),
            description="Metal 5",
        )
    )


# ASSUMED KPEX sky130A LVS computed layers: (computed layer, the drawn layer it is computed from), each a named
# gfschema.ComputedLayer whose leftmost leaf is that drawn layer. The KPEX-internal GDS pairs (virtual datatypes such
# as 65/144), kinds and purposes are dropped: gfschema.ComputedLayer has no such fields.
COMPUTED_LAYERS = [
    # regular
    ("dnwell", "dnwell"),  # Deep NWell
    ("nwell", "nwell"),  # NWell
    ("nsd", "nsdm"),  # borrow from nsdm
    ("psd", "psdm"),  # borrow from psdm
    (
        "ntap_conn",
        "tap",
    ),  # Separate ntap, original tap is 65,44, we need separate ntap/ptap
    (
        "ptap_conn",
        "tap",
    ),  # Separate ptap, original tap is 65,44, we need separate ntap/ptap
    ("poly_con", "poly"),  # Computed layer for poly
    ("li_con", "li1"),  # Computed layer for li1
    ("met1_con", "met1"),  # Computed layer for met1
    ("met2_con", "met2"),  # Computed layer for met2
    ("met3_ncap", "met3"),  # Computed layer for met3 (no cap)
    ("met4_ncap", "met4"),  # Computed layer for met4 (no cap)
    ("met5_con", "met5"),  # Computed layer for met5
    ("licon_nsd_con", "licon1"),  # Computed layer for contact from nsdm to li1
    ("licon_psd_con", "licon1"),  # Computed layer for contact from psdm to li1
    ("licon_poly_con", "licon1"),  # Computed layer for contact from poly to li1
    ("mcon_con", "mcon"),  # Computed layer for contact between li1 and met1
    ("via1_con", "via"),  # Computed layer for contact between met1 and met2
    ("via2_con", "via2"),  # Computed layer for contact between met2 and met3
    ("via3_ncap", "via3"),  # Computed layer for via3 (no MIM cap)
    ("via4_ncap", "via4"),  # Computed layer for via4 (no MIM cap)
    # device capacitor
    ("via3_cap", "via3"),  # Computed layer for via3 (with MIM cap)
    ("via4_cap", "via4"),  # Computed layer for via4 (with MIM cap)
    ("met3_cap", "met3"),  # metal3 part of MiM cap
    ("met4_cap", "met4"),  # metal4 part of MiM cap
    ("capm", "capm"),  # MiM cap above metal3
    ("cap2m", "cap2m"),  # MiM cap above metal4
    ("poly_vpp", "poly"),  # Computed layer for poly (MOM cap)
    ("li_vpp", "li1"),  # Capacitor device metal (MOM cap)
    ("met1_vpp", "met1"),  # Capacitor device metal (MOM cap)
    ("met2_vpp", "met2"),  # Capacitor device metal (MOM cap)
    ("met3_vpp", "met3"),  # Capacitor device metal (MOM cap)
    ("met4_vpp", "met4"),  # Capacitor device metal (MOM cap)
    ("met5_vpp", "met5"),  # Capacitor device metal (MOM cap)
    ("licon_vpp", "licon1"),  # Capacitor device contact (MOM cap)
    ("mcon_vpp", "mcon"),  # Capacitor device contact (MOM cap)
    ("via1_vpp", "via"),  # Capacitor device contact (MOM cap)
    ("via2_vpp", "via2"),  # Capacitor device contact (MOM cap)
    ("via3_vpp", "via3"),  # Capacitor device contact (MOM cap)
    ("via4_vpp", "via4"),  # Capacitor device contact (MOM cap)
    # pin
    ("poly_pin_con", "poly.pin"),  # Poly pin
    ("li_pin_con", "li1.pin"),  # li1 pin
    ("met1_pin_con", "met1.pin"),  # met1 pin
    ("met2_pin_con", "met2.pin"),  # met2 pin
    ("met3_pin_con", "met3.pin"),  # met3 pin
    ("met4_pin_con", "met4.pin"),  # met4 pin
    ("met5_pin_con", "met5.pin"),  # met5 pin
    # label
    ("poly_label", "poly.label"),  # Poly label
    ("li_label", "li1.label"),  # li1 label
    ("met1_label", "met1.label"),  # met1 label
    ("met2_label", "met2.label"),  # met2 label
    ("met3_label", "met3.label"),  # met3 label
    ("met4_label", "met4.label"),  # met4 label
    ("met5_label", "met5.label"),  # met5 label
]


def _build_computed_layers(tech: Technology) -> None:
    for computed_layer_name, drawing_layer_name in COMPUTED_LAYERS:
        tech.computed_layers.append(
            ComputedLayer(
                name=computed_layer_name,
                layer_ref_left=LayerRef(name=drawing_layer_name),
            )
        )


def _build_process_stack(tech: Technology) -> None:
    psi = tech.process_stack

    capm_thickness = 0.1
    capild_k = 4.52
    capild_thickness = 0.02

    # FOUNDRY SkyWater sky130 metal stack (z, thickness, dielectric k; see the metal_stack.svg link above) via KPEX
    # SUBSTRATE
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="subs",
            layer_type=ProcessStackInfo.LAYER_TYPE_SUBSTRATE,
            substrate_layer=ProcessStackInfo.SubstrateLayer(
                height=0.1, thickness=0.33, reference="fox"
            ),
        )
    )

    # NWELL / DIFF
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nwell",
            layer_type=ProcessStackInfo.LAYER_TYPE_NWELL,
            nwell_layer=ProcessStackInfo.NWellLayer(
                z=0.1, reference="fox", contact_above=ProcessStackInfo.Contact()
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nsd",
            layer_type=ProcessStackInfo.LAYER_TYPE_DIFFUSION,
            diffusion_layer=ProcessStackInfo.DiffusionLayer(
                z=0.323,
                reference="fox",
                contact_above=ProcessStackInfo.Contact(
                    name="licon_nsd_con",
                    layer_below="nsdm",
                    metal_above="li1",
                    thickness=0.9361,
                    width=0.17,
                    spacing=0.17,
                    border=0.0,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="psd",
            layer_type=ProcessStackInfo.LAYER_TYPE_DIFFUSION,
            diffusion_layer=ProcessStackInfo.DiffusionLayer(
                z=0.323,
                reference="fox",
                contact_above=ProcessStackInfo.Contact(
                    name="licon_psd_con",
                    layer_below="psdm",
                    metal_above="li1",
                    thickness=0.9361,
                    width=0.17,
                    spacing=0.17,
                    border=0.0,
                ),
            ),
        )
    )

    # FOX
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="fox",
            layer_type=ProcessStackInfo.LAYER_TYPE_FIELD_OXIDE,
            field_oxide_layer=ProcessStackInfo.FieldOxideLayer(dielectric_k=4.632),
        )
    )

    # POLY
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="poly",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=0.3262,
                thickness=0.18,
                contact_above=ProcessStackInfo.Contact(
                    name="licon_poly_con",
                    layer_below="poly",
                    metal_above="li1",
                    thickness=0.4299,
                    width=0.17,
                    spacing=0.17,
                    border=0.0,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="iox",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIDEWALL_DIELECTRIC,
            sidewall_dielectric_layer=ProcessStackInfo.SidewallDielectricLayer(
                dielectric_k=3.9,  # SiO2; gf-pex/KPEX carry 0.39, a typo (k < 1 is below vacuum)
                height_above_metal=0.18,
                width_outside_sidewall=0.006,
                reference="poly",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="spnit",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIDEWALL_DIELECTRIC,
            sidewall_dielectric_layer=ProcessStackInfo.SidewallDielectricLayer(
                dielectric_k=7.5,
                height_above_metal=0.121,
                width_outside_sidewall=0.0431,
                reference="iox",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="psg",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=3.9, reference="fox"
            ),
        )
    )

    # LI1
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="li1",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=0.9361,
                thickness=0.1,
                contact_above=ProcessStackInfo.Contact(
                    name="mcon_con",
                    layer_below="li1",
                    metal_above="met1",
                    thickness=1.3761 - (0.9361 + 0.1),
                    width=0.17,
                    spacing=0.19,
                    border=0.0,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="lint",
            layer_type=ProcessStackInfo.LAYER_TYPE_CONFORMAL_DIELECTRIC,
            conformal_dielectric_layer=ProcessStackInfo.ConformalDielectricLayer(
                dielectric_k=7.3,
                thickness_over_metal=0.075,
                thickness_where_no_metal=0.075,
                thickness_sidewall=0.075,
                reference="li1",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild2",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.05, reference="lint"
            ),
        )
    )

    # MET1
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met1",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=1.3761,
                thickness=0.36,
                contact_above=ProcessStackInfo.Contact(
                    name="via1_con",
                    layer_below="met1",
                    metal_above="met2",
                    thickness=0.27,
                    width=0.15,
                    spacing=0.17,
                    border=0.055,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild3c",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIDEWALL_DIELECTRIC,
            sidewall_dielectric_layer=ProcessStackInfo.SidewallDielectricLayer(
                dielectric_k=3.5,
                height_above_metal=0.0,
                width_outside_sidewall=0.03,
                reference="met1",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild3",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.5, reference="nild2"
            ),
        )
    )

    # MET2
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met2",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=2.0061,
                thickness=0.36,
                contact_above=ProcessStackInfo.Contact(
                    name="via2_con",
                    layer_below="met2",
                    metal_above="met3",
                    thickness=0.42,
                    width=0.20,
                    spacing=0.20,
                    border=0.04,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild4c",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIDEWALL_DIELECTRIC,
            sidewall_dielectric_layer=ProcessStackInfo.SidewallDielectricLayer(
                dielectric_k=3.5,
                height_above_metal=0.0,
                width_outside_sidewall=0.03,
                reference="met2",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild4",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.2, reference="nild3"
            ),
        )
    )

    # MET3 (two variants: ncap and cap)
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met3_ncap",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=2.7861,
                thickness=0.845,
                contact_above=ProcessStackInfo.Contact(
                    name="via3_ncap",
                    layer_below="met3",
                    metal_above="met4",
                    thickness=0.39,
                    width=0.20,
                    spacing=0.20,
                    border=0.06,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met3_cap",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(z=2.7861, thickness=0.845),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="capild",
            layer_type=ProcessStackInfo.LAYER_TYPE_CONFORMAL_DIELECTRIC,
            conformal_dielectric_layer=ProcessStackInfo.ConformalDielectricLayer(
                dielectric_k=capild_k,
                thickness_over_metal=capild_thickness,
                thickness_where_no_metal=0.0,
                thickness_sidewall=0.0,
                reference="met3_cap",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild5",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.1, reference="nild4"
            ),
        )
    )

    # CAPM (MIM cap above met3)
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="capm",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=2.7861 + 0.845 + capild_thickness,
                thickness=capm_thickness,
                contact_above=ProcessStackInfo.Contact(
                    name="via3_cap",
                    layer_below="met3",
                    metal_above="met4",
                    thickness=0.29,
                    width=0.20,
                    spacing=0.20,
                    border=0.06,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild5_capm",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.1, reference="nild4"
            ),
        )
    )

    # MET4 (two variants: ncap and cap)
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met4_ncap",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=4.0211,
                thickness=0.845,
                contact_above=ProcessStackInfo.Contact(
                    name="via4_ncap",
                    layer_below="met4",
                    metal_above="met5",
                    thickness=0.505,
                    width=0.80,
                    spacing=0.80,
                    border=0.19,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="capild_met4",
            layer_type=ProcessStackInfo.LAYER_TYPE_CONFORMAL_DIELECTRIC,
            conformal_dielectric_layer=ProcessStackInfo.ConformalDielectricLayer(
                dielectric_k=capild_k,
                thickness_over_metal=capild_thickness,
                thickness_where_no_metal=0.0,
                thickness_sidewall=0.0,
                reference="met4_cap",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met4_cap",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(z=4.0211, thickness=0.845),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild6",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.0, reference="nild5"
            ),
        )
    )

    # CAPM2 (MIM cap above met4)
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="cap2m",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(
                z=4.0211 + 0.845 + capild_thickness,
                thickness=capm_thickness,
                contact_above=ProcessStackInfo.Contact(
                    name="via4_cap",
                    layer_below="met4",
                    metal_above="met5",
                    thickness=0.505 - 0.1,
                    width=0.80,
                    spacing=0.80,
                    border=0.19,
                ),
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="nild6_cap2m",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=4.0, reference="nild5"
            ),
        )
    )

    # MET5
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="met5",
            layer_type=ProcessStackInfo.LAYER_TYPE_METAL,
            metal_layer=ProcessStackInfo.MetalLayer(z=5.3711, thickness=1.26),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="topox",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIDEWALL_DIELECTRIC,
            sidewall_dielectric_layer=ProcessStackInfo.SidewallDielectricLayer(
                dielectric_k=3.9,
                height_above_metal=0.09,
                width_outside_sidewall=0.07,
                reference="met5",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="topnit",
            layer_type=ProcessStackInfo.LAYER_TYPE_CONFORMAL_DIELECTRIC,
            conformal_dielectric_layer=ProcessStackInfo.ConformalDielectricLayer(
                dielectric_k=7.5,
                thickness_over_metal=0.54,
                thickness_where_no_metal=0.4223,
                thickness_sidewall=0.3777,
                reference="topox",
            ),
        )
    )
    psi.layers.append(
        ProcessStackInfo.LayerInfo(
            name="air",
            layer_type=ProcessStackInfo.LAYER_TYPE_SIMPLE_DIELECTRIC,
            simple_dielectric_layer=ProcessStackInfo.SimpleDielectricLayer(
                dielectric_k=3.0, reference="topnit"
            ),
        )
    )


def _build_parasitics(tech: Technology) -> None:
    tech.process_parasitics.side_halo = 8.0
    ex = tech.process_parasitics
    ri = ex.resistance
    ci = ex.capacitance

    # ASSUMED Magic sky130A.tech extraction defaults via KPEX, for every resistance and capacitance below
    # sheet resistance (mΩ/sq)
    ri.layers.append(
        ResistanceInfo.LayerResistance(layer_name="poly", resistance=48200)
    )
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="li1", resistance=12800))
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="met1", resistance=125))
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="met2", resistance=125))
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="met3", resistance=47))
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="met4", resistance=47))
    ri.layers.append(ResistanceInfo.LayerResistance(layer_name="met5", resistance=29))

    # contact resistance (mΩ/CNT)
    ri.contacts.append(
        ResistanceInfo.ContactResistance(
            contact_name="licon_nsd_con",
            device_layer_name="nsdm",
            layer_above="li1",
            resistance=185000,
        )
    )
    ri.contacts.append(
        ResistanceInfo.ContactResistance(
            contact_name="licon_psd_con",
            device_layer_name="psdm",
            layer_above="li1",
            resistance=585000,
        )
    )
    ri.contacts.append(
        ResistanceInfo.ContactResistance(
            contact_name="licon_poly_con",
            device_layer_name="poly",
            layer_above="li1",
            resistance=152000,
        )
    )

    # via resistance (mΩ/via)
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="poly", resistance=152000))
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="mcon", resistance=9300))
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="via", resistance=4500))
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="via2", resistance=3410))
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="via3", resistance=3410))
    ri.vias.append(ResistanceInfo.ViaResistance(via_name="via4", resistance=380))

    # substrate capacitance, Magic's defaultareacap / defaultperimeter:
    # - area (aF/µm²): per µm² of the layer over the substrate, with no conductor in between (the plate term)
    # - perimeter (aF/µm): per µm of edge, the whole fringe of an isolated edge: no same-layer neighbour and no
    #   intervening conductor within side_halo (8 µm) of it. Magic keeps (2/π)·atan(0.02·area·s) of it when the
    #   nearest neighbour is at a spacing s
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="poly", area_capacitance=106.13, perimeter_capacitance=55.27
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="li1", area_capacitance=36.99, perimeter_capacitance=40.7
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="met1", area_capacitance=25.78, perimeter_capacitance=40.57
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="met2", area_capacitance=17.5, perimeter_capacitance=37.76
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="met3", area_capacitance=12.37, perimeter_capacitance=40.99
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="met4", area_capacitance=8.42, perimeter_capacitance=36.68
        )
    )
    ci.substrates.append(
        CapacitanceInfo.SubstrateCapacitance(
            layer_name="met5", area_capacitance=6.32, perimeter_capacitance=38.85
        )
    )

    diff_nonfet = "diff"
    poly_nonres = "poly"
    all_active = "diff"

    # overlap capacitance (aF/µm²), Magic's defaultoverlap: per µm² where the top layer covers the bottom one with no
    # conductor in between; no lateral reference distance (the vertical gap is in the value)
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="pwell", bottom_layer_name="dnwell", capacitance=120.0
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="poly", bottom_layer_name="nwell", capacitance=106.13
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="poly", bottom_layer_name="pwell", capacitance=106.13
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="li1", bottom_layer_name="pwell", capacitance=36.99
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="li1", bottom_layer_name="nwell", capacitance=36.99
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="li1", bottom_layer_name=diff_nonfet, capacitance=55.3
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="li1", bottom_layer_name="poly", capacitance=94.16
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met1", bottom_layer_name="pwell", capacitance=25.78
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met1", bottom_layer_name="nwell", capacitance=25.78
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met1", bottom_layer_name=diff_nonfet, capacitance=33.6
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met1", bottom_layer_name=poly_nonres, capacitance=44.81
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met1", bottom_layer_name="li1", capacitance=114.20
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name="nwell", capacitance=17.5
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name="pwell", capacitance=17.5
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name=diff_nonfet, capacitance=20.8
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name=poly_nonres, capacitance=24.50
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name="li1", capacitance=37.56
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met2", bottom_layer_name="met1", capacitance=133.86
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name="nwell", capacitance=12.37
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name="pwell", capacitance=12.37
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name=all_active, capacitance=14.2
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name=poly_nonres, capacitance=16.06
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name="li1", capacitance=20.79
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name="met1", capacitance=34.54
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met3", bottom_layer_name="met2", capacitance=86.19
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="nwell", capacitance=8.42
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="pwell", capacitance=8.42
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name=all_active, capacitance=9.41
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name=poly_nonres, capacitance=10.01
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="li1", capacitance=11.67
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="met1", capacitance=15.03
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="met2", capacitance=20.33
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met4", bottom_layer_name="met3", capacitance=84.03
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="nwell", capacitance=6.32
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="pwell", capacitance=6.32
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name=all_active, capacitance=6.88
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name=poly_nonres, capacitance=7.21
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="li1", capacitance=8.03
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="met1", capacitance=9.48
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="met2", capacitance=11.34
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="met3", capacitance=19.63
        )
    )
    ci.overlaps.append(
        CapacitanceInfo.OverlapCapacitance(
            top_layer_name="met5", bottom_layer_name="met4", capacitance=68.33
        )
    )

    # sidewall capacitance, Magic's defaultsidewall: C = capacitance · L · 1 µm / (s + offset) for facing edges of
    # length L at a spacing s, searched within side_halo (8 µm). `capacitance` (aF/µm) is the coupling per µm of
    # edge at the reference spacing s + offset = 1 µm (s = 1 µm - offset); `offset` (µm) bends the 1/s law near
    # the minimum spacing
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="poly", capacitance=16.0, offset=0.0
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="li1", capacitance=25.5, offset=0.14
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="met1", capacitance=44, offset=0.25
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="met2", capacitance=50, offset=0.3
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="met3", capacitance=74.0, offset=0.4
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="met4", capacitance=94.0, offset=0.57
        )
    )
    ci.sidewalls.append(
        CapacitanceInfo.SidewallCapacitance(
            layer_name="met5", capacitance=155, offset=0.5
        )
    )

    # sidewall-overlap capacitance (aF/µm), Magic's defaultsideoverlap: per µm of an in-layer edge, the whole fringe
    # to the out layer when that layer spans the full side_halo (8 µm) beside the edge, unshielded. A strip of it
    # from d_near to d_far keeps (2/π)·(atan(k·d_far) - atan(k·d_near)), with k = 0.02 · the pair's overlap
    # capacitance (per µm)
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="nwell", capacitance=55.27
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="pwell", capacitance=55.27
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="nwell", capacitance=40.70
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="pwell", capacitance=40.70
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name=diff_nonfet, capacitance=44.27
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name=poly_nonres, capacitance=51.85
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="li1", capacitance=25.14
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="nwell", capacitance=40.57
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="pwell", capacitance=40.57
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name=diff_nonfet, capacitance=43.10
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name=poly_nonres, capacitance=46.72
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="met1", capacitance=16.69
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="li1", capacitance=59.50
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="met1", capacitance=34.70
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="nwell", capacitance=37.76
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="pwell", capacitance=37.76
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name=diff_nonfet, capacitance=39.54
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name=poly_nonres, capacitance=41.22
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="met2", capacitance=11.17
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="li1", capacitance=46.28
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="met2", capacitance=21.74
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="met1", capacitance=67.05
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="met2", capacitance=48.19
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="nwell", capacitance=40.99
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="pwell", capacitance=40.99
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name=all_active, capacitance=42.25
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name=poly_nonres, capacitance=43.53
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="met3", capacitance=9.18
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="li1", capacitance=46.71
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="met3", capacitance=15.08
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="met1", capacitance=54.81
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="met3", capacitance=26.68
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="met2", capacitance=69.85
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="met3", capacitance=44.43
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="nwell", capacitance=36.68
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="pwell", capacitance=36.68
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name=diff_nonfet, capacitance=37.57
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name=poly_nonres, capacitance=38.11
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="met4", capacitance=6.35
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="li1", capacitance=39.71
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="met4", capacitance=10.14
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="met1", capacitance=42.56
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="met4", capacitance=16.42
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="met2", capacitance=46.38
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="met4", capacitance=22.33
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="met3", capacitance=70.52
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="met4", capacitance=42.64
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="nwell", capacitance=38.85
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="pwell", capacitance=38.85
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name=diff_nonfet, capacitance=39.52
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name=poly_nonres, capacitance=39.91
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="poly", out_layer_name="met5", capacitance=6.49
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="li1", capacitance=41.15
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="li1", out_layer_name="met5", capacitance=7.64
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="met1", capacitance=43.19
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met1", out_layer_name="met5", capacitance=12.02
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="met2", capacitance=45.59
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met2", out_layer_name="met5", capacitance=15.69
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="met3", capacitance=54.15
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met3", out_layer_name="met5", capacitance=27.84
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met5", out_layer_name="met4", capacitance=82.82
        )
    )
    ci.sideoverlaps.append(
        CapacitanceInfo.SideOverlapCapacitance(
            in_layer_name="met4", out_layer_name="met5", capacitance=46.98
        )
    )

    # BEGIN fitted capacitance factors: FasterCap Maxwell matrices of 3000 generated
    # designs (pind-gnn capacitance_fit, gfpex shielding terms); median
    # |log(gfpex / FasterCap)| coupling 0.253, substrate 0.140
    # TODO(gfpex 0.4): fitted on gfpex 0.3.1 box-level interfaces; refit for 0.4's coarse polygons (make benchmark-fit)
    ci.fitting_factors.CopyFrom(
        CapacitanceInfo.CapacitanceFittingFactors(
            sidewall_scaling_factor=0.768943,
            sidewall_fringing_exponent=1.0735,
            fringe_shielding_factor=2.63448,
            substrate_fringe_shielding_factor=2.8982,
            sidewall_total_factor=1.15576,
            sidewall_total_exponent=0.930156,
            sidewall_shielded_factor=-3.95088,
            sidewall_shielded_exponent=0.507725,
            sidewall_offset=-0.0662398,
            overlap_total_factor=1.0653,
            overlap_total_exponent=0.96654,
            overlap_shielded_factor=2.85105,
            overlap_shielded_exponent=0.583999,
            overlap_offset=0.00265508,
            halo_total_factor=0.323643,
            halo_total_exponent=1.43433,
            halo_shielded_factor=0.37563,
            halo_shielded_exponent=1.40393,
            halo_offset=0.806645,
            halo_length_total_factor=1.1166,
            halo_length_total_exponent=1.2045,
            halo_length_shielded_factor=1.00606,
            halo_length_shielded_exponent=1.09787,
            halo_length_offset=-0.0420991,
            substrate_overlap_total_factor=1.09958,
            substrate_overlap_total_exponent=1.00725,
            substrate_overlap_shielded_factor=0.983157,
            substrate_overlap_shielded_exponent=0.796452,
            substrate_overlap_offset=0.0120944,
            substrate_halo_total_factor=0.884331,
            substrate_halo_total_exponent=0.775624,
            substrate_halo_shielded_factor=0.683552,
            substrate_halo_shielded_exponent=0.822798,
            substrate_halo_offset=-0.060538,
            substrate_halo_length_total_factor=0.827995,
            substrate_halo_length_total_exponent=0.809053,
            substrate_halo_length_shielded_factor=0.706433,
            substrate_halo_length_shielded_exponent=0.813463,
            substrate_halo_length_offset=-0.0654708,
        )
    )
    # END fitted capacitance factors


def build_pex_rules_config() -> Technology:
    """Return a fresh sky130A gfpex Technology."""
    tech = Technology(name="sky130A")
    _build_layers(tech)
    _build_computed_layers(tech)
    _build_process_stack(tech)
    _build_parasitics(tech)
    return tech


DEFAULT_PEX_RULES_CONFIG = build_pex_rules_config()
