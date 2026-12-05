"""Bridges between gdsfactory tools that do not exchange data directly yet.

Used by `inverter_design_tutorial.ipynb`. Each function converts one tool's output into the next tool's input:

- `circulax_netlist`: an oxymorph testbench → a circulax netlist dictionary.
"""

from __future__ import annotations

import oxymorph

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
