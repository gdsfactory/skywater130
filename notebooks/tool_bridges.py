"""Bridges between gdsfactory tools that do not exchange data directly yet.

Used by `inverter_design_tutorial.ipynb`. Each function converts one tool's output into the next tool's input:

- `circulax_netlist`: an oxymorph testbench → a circulax netlist dictionary.
- `gfpex_layout_to_netlist`: a gflvs layout-to-netlist record → a gfpex `LayoutToNetlist`.
- `without_contacts`, `split_shared_pins`: workarounds for two gaps between gflvs and gfpex
  (see the inverter tutorial issues report); remove them once the tools handle these cases.
"""

from __future__ import annotations

import gfpex
import numpy as np
import oxymorph
from gflvs.gflvs_refactor import geometry_reference_transform_matrix

CIRCULAX_PORT_NAMES = {
    "p": "p1",
    "n": "p2",
    "drain": "d",
    "gate": "g",
    "source": "s",
}


def circulax_netlist(
    testbench: oxymorph.Circuit, device_settings: dict[str, dict]
) -> dict:
    """Flatten an oxymorph testbench (one DUT level) into circulax's {instances, connections, ports} dictionary.

    Transistors get `device_settings[model]`; their bulk (or body) terminal is dropped (circulax's MOSFETs have none).
    """
    modules = {module.name: module for module in testbench.modules}
    top = modules[testbench.top_module]
    instances = {"GND": {"component": "ground"}}
    endpoints_by_net: dict[str, set[str]] = {}

    def connect(net: str, instance: str, port: str) -> None:
        if port not in ("bulk", "body"):
            endpoints_by_net.setdefault(net, set()).add(
                f"{instance},{CIRCULAX_PORT_NAMES[port]}"
            )

    for reference in top.module_references:
        if (
            reference.module_name in modules
        ):  # the DUT: copy its devices, prefixed by its instance name
            outer_net = {
                end.port_name: connection.name
                for connection in top.connections
                for end in (connection.source, connection.target)
                if end.instance_name == reference.name
            }
            for device in modules[reference.module_name].module_references:
                instances[f"{reference.name}_{device.name}"] = {
                    "component": device.module_name,
                    "settings": device_settings[device.module_name],
                }
            for connection in modules[reference.module_name].connections:
                net = outer_net.get(
                    connection.name, f"{reference.name}_{connection.name}"
                )
                for end in (connection.source, connection.target):
                    if end.instance_name:
                        connect(
                            net,
                            f"{reference.name}_{end.instance_name}",
                            end.port_name,
                        )
        else:
            value = reference.parameters[
                0
            ].default_value.prefixed_value.double_value
            setting = "V" if reference.module_name == "vsource" else "C"
            instances[reference.name] = {
                "component": reference.module_name,
                "settings": {setting: value},
            }
    for connection in top.connections:
        for end in (connection.source, connection.target):
            if end.instance_name in instances:
                connect(connection.name, end.instance_name, end.port_name)
    connections = {"GND,p1": tuple(sorted(endpoints_by_net.pop("0")))}
    for endpoints in endpoints_by_net.values():
        first, *others = sorted(endpoints)
        connections[first] = tuple(others)
    return {
        "instances": instances,
        "connections": connections,
        "ports": {"in": "VIN,p1", "out": "CLOAD,p1"},
    }


def gfpex_polygon(polygon, points=None) -> gfpex.Shape:
    points = (
        [(point.x, point.y) for point in polygon.points]
        if points is None
        else points
    )
    return gfpex.Shape(
        shape_kind=gfpex.ShapeKind.POLYGON,
        shape=gfpex.GdsPolygon(
            layer=gfpex.LayerGds(polygon.layer.layer, polygon.layer.datatype),
            points=[gfpex.GdsPoint(int(x), int(y)) for x, y in points],
        ),
    )


def pin_square(
    x_um: float,
    y_um: float,
    pin_layer: tuple[int, int],
    half_width_um: float = 0.1,
) -> gfpex.Shape:
    corners = (
        x_um - half_width_um,
        y_um - half_width_um,
        x_um + half_width_um,
        y_um + half_width_um,
    )
    x0, y0, x1, y1 = (round(1000 * value) for value in corners)
    points = [
        gfpex.GdsPoint(x, y)
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    ]
    polygon = gfpex.GdsPolygon(layer=gfpex.LayerGds(*pin_layer), points=points)
    return gfpex.Shape(shape_kind=gfpex.ShapeKind.POLYGON, shape=polygon)


def gfpex_layout_to_netlist(
    record, net_names: dict[str, str], ports, pin_layer: tuple[int, int]
) -> gfpex.LayoutToNetlist:
    """Copy a gflvs record into gfpex's types (same schema, other classes), renaming nets and adding port pins.

    `ports` are the layout cell's ports; each becomes a small pin square on `pin_layer` at its center.
    """
    cell_by_name = {cell.name: cell for cell in record.cells}
    nets = []
    for net in record.nets:
        shapes = [
            gfpex_polygon(s.polygon)
            for s in net.connected_shapes
            if s.WhichOneof("shape") == "polygon"
        ]
        for placement in (
            net.connected_passthrough_devices
        ):  # vias drawn in their own cells
            transform = geometry_reference_transform_matrix(
                placement.transform
            )
            for polygon in cell_by_name[placement.cell_name].polygons:
                placed = (
                    np.array([(p.x, p.y, 1.0) for p in polygon.points])
                    @ transform.T
                )
                shapes.append(gfpex_polygon(polygon, np.round(placed[:, :2])))
        terminals = [
            gfpex.DeviceTerminalReference(
                t.device_instance_name, t.device_terminal_name
            )
            for t in net.connected_terminals
        ]
        nets.append(
            gfpex.Net(
                name=net_names[net.name],
                connected_shapes=shapes,
                connected_terminals=terminals,
                net_type=gfpex.NetType(net.net_type),
            )
        )
    top = next(
        device for device in record.devices if device.name == record.top_level
    )
    references = [
        gfpex.DeviceReference(
            name=reference.name,
            class_name=reference.class_name,
            terminals=[
                gfpex.DeviceTerminal(
                    name=terminal.name,
                    parent_net=gfpex.NetReference(
                        net_names[terminal.parent_net.net_name]
                    ),
                    terminal_type=gfpex.DeviceTerminalType(
                        terminal.terminal_type
                    ),
                    shapes=[
                        gfpex_polygon(s.polygon)
                        for s in terminal.shapes
                        if s.WhichOneof("shape") == "polygon"
                    ],
                )
                for terminal in reference.terminals
            ],
        )
        for reference in top.device_references
    ]
    port_terminals = [
        gfpex.DeviceTerminal(
            name=port.name,
            parent_net=gfpex.NetReference(port.name),
            terminal_type=gfpex.DeviceTerminalType.PORT,
            shapes=[pin_square(*port.dcenter, pin_layer)],
        )
        for port in ports
    ]
    device = gfpex.Device(
        name=top.name, terminals=port_terminals, device_references=references
    )
    return gfpex.LayoutToNetlist(
        top_level=record.top_level, devices=[device], nets=nets
    )


def without_contacts(
    pex_layout: gfpex.LayoutToNetlist, contact_layer: tuple[int, int]
) -> gfpex.LayoutToNetlist:
    """Keep the wires, leave out the contacts.

    The PEX rules price a contact through derived layers (contact on N+, on P+, on poly) that a gflvs record does
    not carry, so gfpex cannot resolve them. Each contact is a few ohms, small next to the transistors.
    """
    # ponytail: contact and poly resistance left out; restore when gfpex resolves contacts from gflvs records
    for net in pex_layout.nets:
        net.connected_shapes = [
            shape
            for shape in net.connected_shapes
            if (shape.shape.layer.layer, shape.shape.layer.datatype)
            != tuple(contact_layer)
        ]
    return pex_layout


def split_shared_pins(
    pex_layout: gfpex.LayoutToNetlist,
) -> gfpex.LayoutToNetlist:
    """Terminals sharing one pin shape (both gates on the input contact) each get a horizontal slice of it.

    gfpex keeps one terminal per pin, so without this all but one of them float.
    """
    # ponytail: slices in device order; needs a raster finer than one slice (the tutorial uses 0.02 um)
    shapes_by_pin: dict[tuple, list] = {}
    for device in pex_layout.devices[0].device_references:
        for terminal in device.terminals:
            for shape in terminal.shapes:
                shapes_by_pin.setdefault(
                    tuple((p.x, p.y) for p in shape.shape.points), []
                ).append(shape)
    for points, shapes in shapes_by_pin.items():
        x0, x1 = min(x for x, _ in points), max(x for x, _ in points)
        y0, y1 = min(y for _, y in points), max(y for _, y in points)
        step = (y1 - y0) // len(shapes)
        for index, shape in enumerate(shapes):
            low, high = y0 + index * step, y0 + (index + 1) * step
            shape.shape.points = [
                gfpex.GdsPoint(x, y)
                for x, y in ((x0, low), (x1, low), (x1, high), (x0, high))
            ]
    return pex_layout
