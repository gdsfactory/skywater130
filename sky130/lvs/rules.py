"""gflvs LVS rules for the sky130 PDK.

Usage::

    import gflvs
    from sky130.lvs import DEFAULT_LVS_CONFIG

    gflvs.lvs(netlist, lib, DEFAULT_LVS_CONFIG, topcell=component.name)

An empty topcell picks gdsfactory's `$$$CONTEXT_INFO$$$` cell (doplaydo/gflvs#137), so pass it.

Flip the flags below and call `build_lvs_config()` for a variant config.

Targets the gflvs `dev` API (`gflvs.gflvs_refactor`: `LvsConfig`, `NetlistTracerConfig`,
`ElectricalDeviceExtractionConfig`) with protos from `gflvs.gflvs_schema`.

gflvs extracts devices from each cell's own polygons only (depth 0), so device PCells must be
flat: the BJT PCells call `c.flatten()` for this reason.
"""

from __future__ import annotations

from collections.abc import Sequence

from gflvs import (
    ElectricalDeviceExtractionConfig,
    LvsConfig,
    NetlistTracerConfig,
    bjt,
    capacitor,
    diode,
    electrical_pin,
    grow,
    layer,
    layer_connectivity,
    mosfet,
    on_routing_layer,
    resistor,
    template_layers,
)
from gflvs.gflvs_schema import DeviceTemplate, LayerOperation, LayerRef, LvsRunMode

from sky130.layers import LAYER

# ── Flags ───────────────────────────────────────────────────────────
ENABLE_ELECTRICAL_TRACING = (
    True  # trace metal/via nets; False → tracer galvanic layers empty
)
ENABLE_DEVICE_EXTRACTION = True  # use DEVICE_TEMPLATES; False → connectivity-only LVS
ENABLE_MOSFET_TEMPLATES = True  # nfet/pfet flavours and the ESD nfet
ENABLE_RESISTOR_TEMPLATES = True  # poly and diffusion resistors
ENABLE_CAPACITOR_TEMPLATES = True  # MIM caps
ENABLE_DIODE_TEMPLATES = True  # pw2nd / pd2nw diodes
ENABLE_BJT_TEMPLATES = True  # vertical npn / pnp
ENABLE_PARAMETER_CHECK = True  # False → every template blackboxed (topology only)
HIERARCHICAL_RUN = False  # True → LVS_RUN_MODE_HIERARCHICAL, else FLAT
VERBOSE = False  # True → LvsConfig.verbose=1
PARAMETER_RELATIVE_TOLERANCE = 1e-3  # relative tolerance for parameter comparison

# ── Helpers ─────────────────────────────────────────────────────────
LayerKey = tuple[int, int]
Region = LayerRef | LayerOperation


# ── Layers ──────────────────────────────────────────────────────────
NWELL, DIFF, TAP, POLY = (
    layer(LAYER.nwelldrawing),
    layer(LAYER.diffdrawing),
    layer(LAYER.tapdrawing),
    layer(LAYER.polydrawing),
)
DIFFRES, POLYRES = layer(LAYER.diffres), layer(LAYER.polyres)
LICON1, LI1, MET1 = (
    layer(LAYER.licon1drawing),
    layer(LAYER.li1drawing),
    layer(LAYER.met1drawing),
)
MET3, MET4, MET5 = (
    layer(LAYER.met3drawing),
    layer(LAYER.met4drawing),
    layer(LAYER.met5drawing),
)
CAPM, CAP2M = layer(LAYER.capm), layer(LAYER.cap2m)
NSDM, PSDM, LVTN = (
    layer(LAYER.nsdmdrawing),
    layer(LAYER.psdmdrawing),
    layer(LAYER.lvtndrawing),
)
HVTP, HVI, RPM = (
    layer(LAYER.hvtpdrawing),
    layer(LAYER.hvidrawing),
    layer(LAYER.rpmdrawing),
)
AREAID_ESD, AREAID_DIODE, AREAID_NATIVE = (
    layer(LAYER.areaidesd),
    layer(LAYER.areaiddiode),
    layer(LAYER.areaidlvNative),
)
NPN, PNP = layer(LAYER.npndrawing), layer(LAYER.pnpdrawing)

MARKER_LAYERS: frozenset[LayerKey] = frozenset(
    (marker[0], marker[1])
    for marker in (
        LAYER.areaidesd,
        LAYER.areaiddiode,
        LAYER.areaidlvNative,
        LAYER.npndrawing,
        LAYER.pnpdrawing,
        LAYER.polyres,
        LAYER.diffres,
        LAYER.capm,
        LAYER.cap2m,
    )
)  # the PCells draw no pin layers (port labels are text only)

# ponytail: tuned on PCell geometry; re-measure if PCell rules change
# S/D diffusion and guard ring lie within this of the channel (max seen 1.155)
MOS_REACH = 1.2
# own poly contact from its channel (max seen 0.24); in hd nand2 the other gate's is 0.52 away
GATE_REACH = 0.35
# grows S/D licons into one piece per strap (licon gap <= 0.19; other-net li1 >= 0.17 away)
LICON_MERGE = 0.12
RES_REACH = 2.5  # farthest met1 head point from the resistor body (max seen 2.13)
RES_LINK = 0.1  # head strip: the conductor this far past the body; met1 heads start up to 0.025 from it
CAP_REACH = 3.5  # farthest bottom-plate metal from the dielectric (max seen 3.09, m3_2)
DIODE_REACH = (
    0.8  # guard-ring tap distance from the diode diffusion (seen 0.51 PCell, 0.34 deck)
)

LAYER_CONNECTIVITY: dict[LayerKey, list[LayerKey]] = layer_connectivity(
    [
        # poly conducts outside resistor bodies only (CONDUCTING_LAYER_OPERATIONS), so a gate joins its
        # neighbours through poly and a poly resistor's heads stay apart
        (LAYER.poly, LAYER.licon1, LAYER.li1, LAYER.mcon),
        # added mcon-met1: the PDK chain stops at mcon, cutting li1 off from met1
        (LAYER.li1, LAYER.mcon, LAYER.met1),
        (LAYER.met1, LAYER.via, LAYER.met2),
        (LAYER.met2, LAYER.via2, LAYER.met3),
        # via3 inside capm and via4 inside cap2m conduct only outside the MIM (CONDUCTING_LAYER_OPERATIONS),
        # so they don't short its plates
        (LAYER.met3, LAYER.via3, LAYER.met4),
        (LAYER.met4, LAYER.via4, LAYER.met5),
        # well/implant pairs (nwell-dnwell/nsdm, pwell/hvtp-pwbm, hvi/ldntm/hvntm-poly) dropped:
        # not conductors, and hvi-poly would merge every gate under HVI
    ]
)

# a traced layer that is also a device body conducts only outside that body, as the deck's derived layers
CONDUCTING_LAYER_OPERATIONS = {
    (LAYER.poly[0], LAYER.poly[1]): POLY - POLYRES,
    (LAYER.via3[0], LAYER.via3[1]): layer(LAYER.via3) - CAPM,
    (LAYER.via4[0], LAYER.via4[1]): layer(LAYER.via4) - CAP2M,
}

# ── Templates ───────────────────────────────────────────────────────
# Leaf PCells are not traced inside, and gflvs binds a terminal only to parent nets on its leftmost
# layer, so every terminal starts with the li1/met1/met3-5 its route lands on (rule 2).
# Terminal names are the PCell logical pin names (port names where a PCell registers no pins).


def mos(
    name: str,
    implant: LayerRef,
    body_implant: LayerRef,
    require: Sequence[LayerRef] = (),
    exclude: Sequence[LayerRef] = (),
) -> DeviceTemplate:
    """MOSFET: gate = poly & diff & implant, S/D and body tap bound to the gate by MOS_REACH."""
    gate = POLY & DIFF & implant
    for required in require:
        gate = gate & required
    for excluded in exclude:
        gate = gate - excluded
    near_gate = grow(gate, MOS_REACH)
    # the S/D diffusion beside the gate: its facing edges give W, their gap L; the implant keeps the
    # other-type diffusion of dense cells out
    source_drain = (DIFF & implant & near_gate) - POLY
    contacted_li1 = LI1 & grow(source_drain & LICON1, LICON_MERGE)

    # PEX prices a licon by the implant under it (sky130/pex/rules.py contacts)
    landing, body_landing = ("nsdm", "psdm") if implant == NSDM else ("psdm", "nsdm")

    return mosfet(
        name,
        gate,
        # nets ordered by x: leftmost is the drain (the DRAIN port), matching the D0/S1/D2... labels.
        # keyed on li1 over the S/D contacts, the layer its routes land on
        electrical_pin(
            "DRAIN/SOURCE",
            on_routing_layer(contacted_li1, source_drain),
            landing,
            # only li1 on the S/D contacts connects: li1 crossing uncontacted diffusion is not a terminal
            bound_through=contacted_li1,
        ),
        # li1 on this gate's own poly contacts: not an S/D strap over a poly edge, not a
        # neighbouring gate's contact
        electrical_pin("GATE", LI1 & POLY & LICON1 & grow(gate, GATE_REACH), "poly"),
        # TODO(gflvs): no shared body net: taps can't be traced through well/substrate, so each
        # tap ring is its own net and a MOS without a local tap has no b (std cells)
        electrical_pin(
            "BODY",
            LI1 & TAP & body_implant & near_gate,
            body_landing,
        ),
        reach_um=MOS_REACH,
        # sky130's SPICE w is per finger
        sizes=(("w", "width"), ("l", "length"), ("nf", "count")),
    )


def res(
    name: str,
    conductor: LayerRef,
    marker: LayerRef,
    require: Sequence[LayerRef] = (),
    exclude: Sequence[LayerRef] = (),
) -> DeviceTemplate:
    """Resistor: body = conductor & marker; its heads are the conductor just past the body, keyed on their met1."""
    body = conductor & marker
    for required in require:
        body = body & required
    for excluded in exclude:
        body = body - excluded
    # head strips abut the body, so their facing edges give w and their gap l
    head_strips = (conductor & grow(body, RES_LINK)) - body
    return resistor(
        name,
        body,
        # lower head first: MINUS sits at -y, PLUS at +y in every resistor pcell
        electrical_pin(
            "MINUS/PLUS", on_routing_layer(MET1 & grow(body, RES_REACH), head_strips)
        ),
    )


def cap(
    name: str, dielectric: LayerRef, bottom: LayerRef, top: LayerRef
) -> DeviceTemplate:
    """MIM cap: TOP = top plate over the dielectric, BOTTOM = bottom plate near it."""
    return capacitor(
        name,
        dielectric,
        electrical_pin("TOP", top & dielectric),
        electrical_pin("BOTTOM", bottom & grow(dielectric, CAP_REACH)),
    )


def junction_diode(
    name: str,
    implant: LayerRef,
    ring_implant: LayerRef,
    terminal: str,
    ring_terminal: str,
) -> DeviceTemplate:
    """Diode: junction = diff & areaiddiode & implant, w/l its extent; the ring tap is bound by DIODE_REACH,
    whose reach region overlaps the ring-tap li1 pieces, so an open ring (separate li1 sides, as in the deck)
    stays one device."""
    junction = DIFF & AREAID_DIODE & implant
    return diode(
        name,
        junction,
        electrical_pin(terminal, MET1 & junction),
        electrical_pin(
            ring_terminal, LI1 & TAP & ring_implant & grow(junction, DIODE_REACH)
        ),
        reach_um=DIODE_REACH,
        sizes=(("w", "bounding_box_width"), ("l", "bounding_box_length")),
    )


# TODO(https://github.com/gdsfactory/skywater130/issues/296): MOS/ESD BODY port sits on the gate poly-contact pad, not the guard ring
# TODO(https://github.com/gdsfactory/skywater130/issues/296): for even nf the SOURCE port sits on a drain diffusion
MOSFET_TEMPLATES = [
    mos(
        "sky130_fd_pr__nfet_01v8", NSDM, PSDM, exclude=(LVTN, HVI, AREAID_ESD)
    ),  # CONFIDENCE: HIGH
    mos(
        "sky130_fd_pr__nfet_01v8_lvt",
        NSDM,
        PSDM,
        require=(LVTN,),
        exclude=(HVI, AREAID_ESD),
    ),  # CONFIDENCE: HIGH
    # TODO(https://github.com/gdsfactory/skywater130/issues/296): nfet_20v0 draws the same layers as g5v0d10v5, so it extracts as g5v0d10v5
    mos(
        "sky130_fd_pr__nfet_g5v0d10v5", NSDM, PSDM, require=(HVI,), exclude=(LVTN,)
    ),  # CONFIDENCE: MEDIUM
    mos(
        "sky130_fd_pr__nfet_03v3_nvt", NSDM, PSDM, require=(HVI, LVTN, AREAID_NATIVE)
    ),  # CONFIDENCE: HIGH
    mos(
        "sky130_fd_pr__nfet_05v0_nvt",
        NSDM,
        PSDM,
        require=(HVI, LVTN),
        exclude=(AREAID_NATIVE,),
    ),  # CONFIDENCE: MEDIUM
    mos(
        "sky130_fd_pr__esd_nfet_01v8", NSDM, PSDM, require=(AREAID_ESD,), exclude=(HVI,)
    ),  # CONFIDENCE: HIGH
    mos(
        "sky130_fd_pr__pfet_01v8", PSDM, NSDM, exclude=(LVTN, HVTP, HVI)
    ),  # CONFIDENCE: HIGH
    mos(
        "sky130_fd_pr__pfet_01v8_lvt", PSDM, NSDM, require=(LVTN,), exclude=(HVI,)
    ),  # CONFIDENCE: HIGH
    mos(
        "sky130_fd_pr__pfet_01v8_hvt", PSDM, NSDM, require=(HVTP,), exclude=(HVI,)
    ),  # CONFIDENCE: HIGH
    # TODO(https://github.com/gdsfactory/skywater130/issues/296): pfet_20v0 draws the same layers as g5v0d10v5, so it extracts as g5v0d10v5
    mos(
        "sky130_fd_pr__pfet_g5v0d10v5", PSDM, NSDM, require=(HVI,)
    ),  # CONFIDENCE: MEDIUM
]
RESISTOR_TEMPLATES = [
    res(
        "sky130_fd_pr__res_generic_po", POLY, POLYRES, exclude=(RPM,)
    ),  # CONFIDENCE: HIGH
    res(
        "sky130_fd_pr__res_high_po_0p35", POLY, POLYRES, require=(RPM,)
    ),  # CONFIDENCE: HIGH
    res("sky130_fd_pr__res_generic_nd", DIFF, DIFFRES),  # CONFIDENCE: HIGH
]
# TODO(https://github.com/gdsfactory/skywater130/issues/296): via3 inside capm (via4 inside cap2m) shorts the plates in the tracer
CAPACITOR_TEMPLATES = [
    cap("sky130_fd_pr__cap_mim_m3_1", CAPM, MET3, MET4),  # CONFIDENCE: MEDIUM
    cap("sky130_fd_pr__cap_mim_m3_2", CAP2M, MET4, MET5),  # CONFIDENCE: MEDIUM
]
DIODE_TEMPLATES = [
    junction_diode(
        "sky130_fd_pr__diode_pw2nd_05v5", NSDM, PSDM, "CATHODE", "ANODE"
    ),  # CONFIDENCE: MEDIUM
    junction_diode(
        "sky130_fd_pr__diode_pd2nw_05v5", PSDM, NSDM, "ANODE", "CATHODE"
    ),  # CONFIDENCE: MEDIUM
]
# TODO: LOW — real BJT models are fixed-size (…_W1p00L1p00); w/l only check the emitter box
BJT_TEMPLATES = [
    # CONFIDENCE: LOW
    # TODO(https://github.com/gdsfactory/skywater130/issues/296): npn collector li1 is merged with the base ring and has no tap, so the
    # PCell's npn extracts no COLLECTOR
    bjt(
        "sky130_fd_pr__npn_05v5",
        DIFF & NSDM & NPN,
        electrical_pin("EMITTER", LI1 & DIFF & NSDM & NPN),
        electrical_pin("BASE", LI1 & TAP & PSDM & NPN),
        # the n+ collector tap ring in the nwell
        electrical_pin("COLLECTOR", LI1 & TAP & NSDM & NPN),
    ),
    # CONFIDENCE: LOW
    bjt(
        "sky130_fd_pr__pnp_05v5",
        DIFF & PSDM & PNP,
        electrical_pin("EMITTER", LI1 & DIFF & PSDM & PNP),
        electrical_pin("BASE", LI1 & TAP & NSDM & PNP),
        electrical_pin("COLLECTOR", LI1 & TAP & PSDM & PNP),
    ),
]
DEVICE_TEMPLATES: list[DeviceTemplate] = [
    *MOSFET_TEMPLATES,
    *RESISTOR_TEMPLATES,
    *CAPACITOR_TEMPLATES,
    *DIODE_TEMPLATES,
    *BJT_TEMPLATES,
]

# sky130 draws no recognition layer on plain MOSFETs: the gate implant/Vt set identifies them and
# the S/D/body terminals are bound to that gate by MOS_REACH. (nfet_01v8 and nfet_05v0_nvt only
# subtract a marker, which is not a gate, so they are listed too.)
NO_MARKER_TEMPLATES: frozenset[str] = frozenset(
    {
        "sky130_fd_pr__nfet_01v8",
        "sky130_fd_pr__nfet_01v8_lvt",
        "sky130_fd_pr__nfet_g5v0d10v5",
        "sky130_fd_pr__nfet_05v0_nvt",
        "sky130_fd_pr__pfet_01v8",
        "sky130_fd_pr__pfet_01v8_lvt",
        "sky130_fd_pr__pfet_01v8_hvt",
        "sky130_fd_pr__pfet_g5v0d10v5",
    }
)


# TODO(https://github.com/gdsfactory/skywater130/issues/296): via_m1_m2 is not exported from sky130.pcells ("via" covers it anyway)
PASSTHROUGH_DEVICE_CLASS_NAMES: tuple[str, ...] = ("via", "contact_array")


# ── Config ──────────────────────────────────────────────────────────
def _blackbox(template: DeviceTemplate) -> DeviceTemplate:
    copy = DeviceTemplate()
    copy.CopyFrom(template)
    copy.properties["blackbox"] = "true"
    return copy


def build_lvs_config() -> LvsConfig:
    """Build an LvsConfig from the module flags, read at call time."""
    groups = [
        (ENABLE_MOSFET_TEMPLATES, MOSFET_TEMPLATES),
        (ENABLE_RESISTOR_TEMPLATES, RESISTOR_TEMPLATES),
        (ENABLE_CAPACITOR_TEMPLATES, CAPACITOR_TEMPLATES),
        (ENABLE_DIODE_TEMPLATES, DIODE_TEMPLATES),
        (ENABLE_BJT_TEMPLATES, BJT_TEMPLATES),
    ]
    templates = (
        [t for on, group in groups if on for t in group]
        if ENABLE_DEVICE_EXTRACTION
        else []
    )
    if not ENABLE_PARAMETER_CHECK:
        templates = [_blackbox(t) for t in templates]
    return LvsConfig(
        device_templates=templates,
        netlist_tracer_config=NetlistTracerConfig(
            layer_connectivity=LAYER_CONNECTIVITY,
            # routing metals and contacts only: diff/poly/tap stay out or they short S/D and resistor heads
            galvanic_drawing_layers=frozenset(LAYER_CONNECTIVITY)
            if ENABLE_ELECTRICAL_TRACING
            else frozenset(),
            passthrough_device_class_names=PASSTHROUGH_DEVICE_CLASS_NAMES,
            conducting_layer_operations=CONDUCTING_LAYER_OPERATIONS,
        ),
        electrical_device_extraction_config=ElectricalDeviceExtractionConfig(
            galvanic_drawing_layers=template_layers(templates),
        ),
        parameter_relative_tolerance=PARAMETER_RELATIVE_TOLERANCE,
        run_mode=LvsRunMode.LVS_RUN_MODE_HIERARCHICAL
        if HIERARCHICAL_RUN
        else LvsRunMode.LVS_RUN_MODE_FLAT,
        verbose=1 if VERBOSE else 0,
    )


DEFAULT_LVS_CONFIG = build_lvs_config()
