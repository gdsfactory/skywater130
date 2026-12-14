"""Smoke tests for sky130.lvs.rules (skipped unless gflvs is installed)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

gflvs = pytest.importorskip("gflvs")

import gdsfactory as gf  # noqa: E402
import gdstk  # noqa: E402  (ships with gflvs)
from gflvs.geometry import geometry_computed_layer_leaf_layers  # noqa: E402

from sky130 import PDK, pcells  # noqa: E402
from sky130.layers import LAYER  # noqa: E402
from sky130.lvs import rules  # noqa: E402

GROUP_FLAGS = {
    "ENABLE_MOSFET_TEMPLATES": rules.MOSFET_TEMPLATES,
    "ENABLE_RESISTOR_TEMPLATES": rules.RESISTOR_TEMPLATES,
    "ENABLE_CAPACITOR_TEMPLATES": rules.CAPACITOR_TEMPLATES,
    "ENABLE_DIODE_TEMPLATES": rules.DIODE_TEMPLATES,
    "ENABLE_BJT_TEMPLATES": rules.BJT_TEMPLATES,
}


def _device_names(config: Any) -> list[str]:
    """The config's device (non-passthrough) template names."""
    return [
        t.device_name
        for t in config.device_templates
        if t.properties.get(gflvs.DEVICE_TEMPLATE_PASSTHROUGH_PROPERTY) != "true"
    ]


def _leaf_layers(templates: list[Any]) -> set[tuple[int, int]]:
    """Every layer the templates read, implants and markers included."""
    return {
        layer
        for t in templates
        for x in (*t.device_terminal_template, *t.device_parameter_template)
        for layer in geometry_computed_layer_leaf_layers(x.computed_layer)
    }


def _layout_to_netlist(library: gdstk.Library, topcell: str = "") -> Any:
    """The LayoutToNetlist gflvs extracts from *library* with the default config."""
    _, layout_to_netlist, report = gflvs.layout_to_netlist(
        library, replace(rules.DEFAULT_LVS_CONFIG, topcell=topcell)
    )
    assert report.summary.ok, [item.comment for item in report.items]
    return layout_to_netlist


def test_default_config_builds() -> None:
    assert isinstance(rules.DEFAULT_LVS_CONFIG, gflvs.LvsConfig)


def test_connectivity_symmetric() -> None:
    assert all(
        a in rules.LAYER_CONNECTIVITY[b]
        for a, bs in rules.LAYER_CONNECTIVITY.items()
        for b in bs
    )


def test_template_layers_in_pdk() -> None:
    pdk_layers = {(layer.layer, layer.datatype) for layer in LAYER}  # type: ignore[attr-defined]  # aenum LayerMap
    used = _leaf_layers(rules.DEVICE_TEMPLATES) | set(rules.LAYER_CONNECTIVITY)
    assert used <= pdk_layers


def test_terminals_use_markers() -> None:
    missing = [
        (t.device_name, term.terminal_name)
        for t in rules.DEVICE_TEMPLATES
        if t.device_name not in rules.NO_MARKER_TEMPLATES
        for term in t.device_terminal_template
        if not geometry_computed_layer_leaf_layers(term.computed_layer)
        & rules.MARKER_LAYERS
    ]
    assert not missing


def test_flags_toggle(monkeypatch: pytest.MonkeyPatch) -> None:
    default = rules.build_lvs_config()
    assert default.electrical_connectivity_policies.galvanic_layers
    assert default.run_mode == gflvs.LvsRunMode.LVS_RUN_MODE_HIERARCHICAL

    with monkeypatch.context() as m:
        m.setattr(rules, "ENABLE_ELECTRICAL_TRACING", False)
        policies = rules.build_lvs_config().electrical_connectivity_policies
        assert not policies.galvanic_layers
        assert not policies.pin_layers  # a pin row needs a traced layer of its number

    with monkeypatch.context() as m:
        m.setattr(rules, "ENABLE_DEVICE_EXTRACTION", False)
        assert _device_names(rules.build_lvs_config()) == []

    with monkeypatch.context() as m:
        m.setattr(rules, "ENABLE_PARAMETER_CHECK", False)
        names = {t.device_name for t in rules.DEVICE_TEMPLATES}
        templates = [
            t
            for t in rules.build_lvs_config().device_templates
            if t.device_name in names
        ]
        assert templates
        assert all(t.properties["blackbox"] == "true" for t in templates)
        assert all("blackbox" not in t.properties for t in rules.DEVICE_TEMPLATES)

    full = _device_names(default)
    for flag, group in GROUP_FLAGS.items():
        with monkeypatch.context() as m:
            m.setattr(rules, flag, False)
            removed = {t.device_name for t in group}
            kept = _device_names(rules.build_lvs_config())
            assert kept == [n for n in full if n not in removed], flag

    with monkeypatch.context() as m:
        m.setattr(rules, "HIERARCHICAL_RUN", False)
        assert rules.build_lvs_config().run_mode == gflvs.LvsRunMode.LVS_RUN_MODE_FLAT


# values from the swarm verification table (templates-sky130.md §3)
PCELL_ROWS = [
    (
        "nfet_01v8",
        dict(nf=3, gate_width=1, gate_length=0.5),
        4,
        dict(w=1.0, l=0.5, nf=3),
    ),
    ("nfet_01v8_lvt", dict(nf=5, gate_width=2), 4, dict(w=2.0, l=0.15, nf=5)),
    ("nfet_03v3_nvt", dict(nf=2), 4, dict(w=0.42, l=0.5, nf=2)),
    ("nfet_05v0_nvt", dict(nf=3), 4, dict(w=0.42, l=0.9, nf=3)),
    ("nfet_g5v0d10v5", dict(nf=2), 4, dict(w=0.42, l=0.5, nf=2)),
    ("esd_nfet_01v8", dict(nf=2, gate_width=5), 4, dict(w=5.0, l=0.15, nf=2)),
    (
        "pfet_01v8",
        dict(nf=2, gate_width=2, gate_length=0.25),
        4,
        dict(w=2.0, l=0.25, nf=2),
    ),
    ("pfet_01v8_lvt", dict(nf=3), 4, dict(w=0.42, l=0.35, nf=3)),
    (
        "pfet_01v8_hvt",
        dict(nf=2, gate_width=3, gate_length=1),
        4,
        dict(w=3.0, l=1.0, nf=2),
    ),
    ("pfet_g5v0d10v5", {}, 4, dict(w=0.42, l=0.5, nf=1)),
    ("res_generic_po", dict(res_width=1, res_length=5), 2, dict(w=1.0, l=5.0)),
    ("res_high_po_0p35", dict(res_length=2), 2, dict(w=0.35, l=2.0)),
    ("res_generic_nd", dict(res_width=0.5, res_length=4), 2, dict(w=0.5, l=4.0)),
    ("cap_mim_m3_1", dict(cap_width=5, cap_length=3), 2, dict(w=5.0, l=3.0)),
    # 3x5, not 4x6: TODO(https://github.com/gdsfactory/skywater130/issues/296) at 4x6 a via4 column ends on the cap2m edge and shorts the plates
    ("cap_mim_m3_2", dict(cap_width=3, cap_length=5), 2, dict(w=3.0, l=5.0)),
    ("diode_pw2nd_05v5", dict(diode_width=1, diode_length=2), 2, dict(w=1.0, l=2.0)),
    ("diode_pd2nw_05v5", dict(diode_width=2, diode_length=1), 2, dict(w=2.0, l=1.0)),
    pytest.param(
        "npn_05v5",
        dict(emitter_width=2, emitter_length=2),
        3,
        dict(w=2.0, l=2.0),
        # TODO(https://github.com/gdsfactory/skywater130/issues/296): the PCell npn has no collector tap, so COLLECTOR (the n+ tap) is empty
        marks=pytest.mark.xfail(
            strict=True, reason="PCell bug: npn collector has no tap"
        ),
    ),
    ("pnp_05v5", dict(emitter_width=3.4, emitter_length=3.4), 3, dict(w=3.4, l=3.4)),
]


@pytest.mark.parametrize("pcell, kwargs, n_terminals, params", PCELL_ROWS)
def test_pcell_extracts(
    pcell: str,
    kwargs: dict[str, float],
    n_terminals: int,
    params: dict[str, float],
    tmp_path: Path,
) -> None:
    device = f"sky130_fd_pr__{pcell}"
    PDK.activate()
    factory: Callable[..., Any] = getattr(pcells, device)
    component = factory(**kwargs)
    # placed in a portless top: the res/cap/bjt PCells register their metal ports with gdsfactory's default
    # port_type "optical", which gflvs reads as waveguide top ports when the PCell itself is the top cell
    # TODO: register those PCell ports as port_type="electrical" (as diodes.py and esd.py do)
    top = gf.Component()
    top.add_ref(component)
    layout_to_netlist = _layout_to_netlist(
        gflvs.layout_component_to_gdstk_library(top, tmp_path)
    )
    devices = list(layout_to_netlist.devices[1:])  # the top device left out
    assert [d.class_name for d in devices] == [device]
    (extracted,) = devices
    assert len(extracted.terminals) == n_terminals
    # "glue" only groups a MOS with its separate tap (rules.mos); it is no device parameter
    values = {p.name: p.value for p in extracted.parameters if p.name != "glue"}
    assert values == pytest.approx(params, rel=1e-3)
    # terminal names are the PCell's logical pins, its port names where it registers none
    pins = {p.name for p in component.pins} or {p.name for p in component.ports}
    assert {t.name for t in extracted.terminals} == pins


def test_terminals_bind_to_routes(tmp_path: Path) -> None:
    """li1 straps drawn in a parent on the S/D ports land the DRAIN/SOURCE terminals on traced nets."""
    PDK.activate()
    component = pcells.sky130_fd_pr__nfet_01v8()
    gds = component.write_gds(tmp_path / "nfet.gds")
    (device,) = [
        c
        for c in gdstk.read_gds(str(gds)).cells
        if isinstance(c, gdstk.Cell) and c.name == component.name
    ]
    top = gdstk.Cell("TOP")
    top.add(gdstk.Reference(device))
    li1 = LAYER.li1drawing
    for port in ("SOURCE", "DRAIN"):
        x, y = component.ports[port].center
        top.add(
            gdstk.rectangle(
                (x - 0.05, y - 0.05),
                (x + 0.05, y + 0.05),
                layer=li1[0],
                datatype=li1[1],
            )
        )
    library = gdstk.Library()
    library.add(top, device)

    layout_to_netlist = _layout_to_netlist(library, "TOP")

    nets = {net.name: net for net in layout_to_netlist.nets}
    (mos,) = layout_to_netlist.devices[1:]  # the top device left out
    net_of = {t.name: nets[t.parent_net.net_name] for t in mos.terminals}
    assert net_of["DRAIN"].connected_shapes and net_of["SOURCE"].connected_shapes
    assert net_of["DRAIN"].name != net_of["SOURCE"].name


# deck testcases from efabless/sky130_klayout_pdk@dace518 (Apache-2.0), expected values from its KLayout LVS
LVS_GDS = Path(__file__).parent / "lvs_gds"


def _extract(gds: Path) -> Any:
    library = gdstk.read_gds(str(gds))
    (top,) = library.top_level()
    return _layout_to_netlist(library, top.name)


def _nets(device: Any) -> dict[str, str]:
    return {t.name: t.parent_net.net_name for t in device.terminals}


def test_hd_inv_1_matches_klayout() -> None:
    """Dense std cell: per-finger W/L as KLayout, and A, Y, VGND, VPWR stay separate."""
    layout_to_netlist = _extract(LVS_GDS / "sky130_fd_sc_hd__inv_1.gds")
    devices = {d.class_name: d for d in layout_to_netlist.devices[1:]}
    n, p = devices["sky130_fd_pr__nfet_01v8"], devices["sky130_fd_pr__pfet_01v8_hvt"]
    assert {x.name: x.value for x in n.parameters if x.name != "glue"} == pytest.approx(
        dict(l=0.15, w=0.65, nf=1)
    )
    assert {x.name: x.value for x in p.parameters if x.name != "glue"} == pytest.approx(
        dict(l=0.15, w=1.0, nf=1)
    )
    n_nets, p_nets = _nets(n), _nets(p)
    assert n_nets["GATE"] == p_nets["GATE"]  # A
    n_sd = {n_nets["DRAIN"], n_nets["SOURCE"]}
    p_sd = {p_nets["DRAIN"], p_nets["SOURCE"]}
    assert len(n_sd) == len(p_sd) == 2
    assert len(n_sd & p_sd) == 1  # Y; VGND and VPWR stay apart
    assert n_nets["GATE"] not in n_sd | p_sd
    # the cell's labelled met1pin (VGND, VPWR) and li1pin (A, Y) boxes land on those nets
    pins = {
        t.name: t.parent_net.net_name for t in layout_to_netlist.devices[0].terminals
    }
    (y,) = n_sd & p_sd
    assert pins == {
        "A": n_nets["GATE"],
        "Y": y,
        "VGND": (n_sd - {y}).pop(),
        "VPWR": (p_sd - {y}).pop(),
    }


def test_deck_npn_terminals_distinct() -> None:
    """The collector anchors on its n+ tap ring, not on the emitter li1."""
    gds = LVS_GDS / "sky130_fd_pr__npn_05v5_W1p00L1p00.gds"
    library = gdstk.read_gds(str(gds))
    (top,) = library.top_level()
    # the deck cell's E label sits 0.065 above its met1pin box, so with pin rows that box is unlabelled
    _, _, report = gflvs.layout_to_netlist(
        library, replace(rules.DEFAULT_LVS_CONFIG, topcell=top.name)
    )
    assert [item.comment for item in report.items] == [
        "pin polygon (4062.0, 4058.0, 4612.0, 4588.0) on layer (68, 16) has no label on a layer of number 68"
    ]
    config = rules.DEFAULT_LVS_CONFIG
    no_pins = replace(
        config,
        topcell=top.name,
        electrical_connectivity_policies=replace(
            config.electrical_connectivity_policies, pin_layers=()
        ),
    )
    _, layout_to_netlist, report = gflvs.layout_to_netlist(library, no_pins)
    assert report.summary.ok, [item.comment for item in report.items]
    (npn,) = layout_to_netlist.devices[1:]
    nets = _nets(npn)
    assert sorted(nets) == ["BASE", "COLLECTOR", "EMITTER"]
    assert len(set(nets.values())) == 3


def component_schematic(component: gf.Component) -> Any:
    """Reference netlist of a single-device *component*: one instance of its pcell, each port on its pin."""
    wrapper = gf.Component()
    wrapper.add_ref(component, name="device")
    return gflvs.netlist_reference_from_component(
        wrapper,
        [
            gflvs.ReferenceDeviceMapping(
                component_name=component.function_name,
                device_name=component.function_name,
                parameter_names=("nf",),
            )
        ],
    )


@pytest.mark.parametrize("guard_ring", [False, True])
@pytest.mark.parametrize(
    "cell_name", ["sky130_fd_pr__nfet_01v8", "sky130_fd_pr__pfet_01v8"]
)
def test_single_fet_lvs_clean(cell_name: str, guard_ring: bool, tmp_path: Path) -> None:
    """An nfet/pfet, guard ring off (no BODY terminal) or on, is LVS clean against its one-device schematic.

    The one-instance schematic has no nets, so this checks the device class, nf and that no terminals short.
    """
    PDK.activate()
    component = getattr(pcells, cell_name)(guard_ring=guard_ring)
    library = gflvs.layout_component_to_gdstk_library(component, tmp_path)
    is_clean, _, _, _ = gflvs.run_lvs(
        component_schematic(component), library, rules.DEFAULT_LVS_CONFIG
    )
    assert is_clean


def _add_rectangle(
    component: gf.Component, layer: Any, x0: float, y0: float, x1: float, y1: float
) -> None:
    """Draw an axis-aligned rectangle (µm) on *layer*."""
    component.add_polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer=layer)


# the inverter tutorial's geometry: its FET widths, the PDK gate edge to poly-contact centre, and the
# 0.52 µm from that contact to the tap centre (PAD_TO_RAIL)
TUTORIAL_FETS = {
    "sky130_fd_pr__nfet_01v8": dict(gate_width=0.42, gate_pad_offset=0.275),
    "sky130_fd_pr__pfet_01v8": dict(gate_width=0.84, gate_pad_offset=0.32),
}
TUTORIAL_PAD_TO_TAP = 0.52


@pytest.mark.parametrize("cell_name", sorted(TUTORIAL_FETS))
def test_separate_tap_is_body(cell_name: str, tmp_path: Path) -> None:
    """A guard-ring-off FET with a separate one-contact tap below it at the inverter tutorial's spacing,
    strapped in metal 1 to its SOURCE, extracts a BODY terminal on the tap's net."""
    PDK.activate()
    gate_width = TUTORIAL_FETS[cell_name]["gate_width"]
    tap_center = -(
        gate_width / 2
        + TUTORIAL_FETS[cell_name]["gate_pad_offset"]
        + TUTORIAL_PAD_TO_TAP
    )
    layout = gf.Component()
    layout.add_ref(
        getattr(pcells, cell_name)(
            gate_width=gate_width, gate_length=0.15, guard_ring=False
        )
    )
    # tap as the tutorial's bulk_tap draws it (licon.7 0.12 around a 0.17 cut, li.5 0.08, nsd/psd.5a 0.125)
    is_pfet = "pfet" in cell_name
    tap_implant = LAYER.nsdmdrawing if is_pfet else LAYER.psdmdrawing
    for layer, half_width, half_height in (
        (LAYER.tapdrawing, 0.5, 0.205),
        (tap_implant, 0.625, 0.33),
        (LAYER.licon1drawing, 0.085, 0.085),
        (LAYER.li1drawing, 0.165, 0.165),
        (LAYER.mcondrawing, 0.085, 0.085),
    ):
        _add_rectangle(
            layout,
            layer,
            -half_width,
            tap_center - half_height,
            half_width,
            tap_center + half_height,
        )
    # metal 1 over the tap contact, up the SOURCE side clear of the gate-contact metal 1 (the tutorial's strap)
    _add_rectangle(
        layout, LAYER.met1drawing, -0.145, tap_center - 0.145, 0.53, tap_center + 0.145
    )
    _add_rectangle(layout, LAYER.met1drawing, 0.30, tap_center, 0.53, 0)
    layout.flatten()  # a device is extracted from one cell's own polygons
    layout_to_netlist = _layout_to_netlist(
        gflvs.layout_component_to_gdstk_library(layout, tmp_path), layout.name
    )
    (fet,) = layout_to_netlist.devices[1:]  # the top device left out
    assert fet.class_name == cell_name
    net_by_terminal = _nets(fet)
    assert "BODY" in net_by_terminal, sorted(net_by_terminal)
    # the strap is the tap's only connection
    assert net_by_terminal["BODY"] == net_by_terminal["SOURCE"]
    assert net_by_terminal["BODY"] not in {
        net_by_terminal["DRAIN"],
        net_by_terminal["GATE"],
    }


def test_met1pin_lands_on_met1() -> None:
    """A labelled met1pin shape is a logical top-level pin on the net of the metal 1 under it; the pin layer
    itself is not traced, so the net carries no met1pin geometry."""
    top = gdstk.Cell("TOP")
    for layer, corner, opposite in (
        (LAYER.met1drawing, (0, 0), (2, 0.5)),
        (LAYER.met1pin, (0.1, 0.1), (0.4, 0.4)),
    ):
        top.add(gdstk.rectangle(corner, opposite, layer=layer[0], datatype=layer[1]))
    top.add(
        gdstk.Label(
            "a",
            (0.25, 0.25),
            layer=LAYER.met1label[0],
            texttype=LAYER.met1label[1],
        )
    )
    library = gdstk.Library()
    library.add(top)
    layout_to_netlist = _layout_to_netlist(library, "TOP")
    (pin,) = layout_to_netlist.devices[0].terminals
    assert pin.name == "a"
    (net,) = [n for n in layout_to_netlist.nets if n.name == pin.parent_net.net_name]
    net_layers = {
        (shape.polygon.layer.layer, shape.polygon.layer.datatype)
        for shape in net.connected_shapes
    }
    assert net_layers == {tuple(LAYER.met1drawing)}
