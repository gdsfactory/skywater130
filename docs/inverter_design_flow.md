# Inverter design flow: SKY130

This tutorial takes one inverter from schematic to signed-off layout, using only the gdsfactory tools.
It follows the classic full-custom flow: schematic, testbench, simulation, layout, DRC, LVS,
parasitic extraction and post-layout simulation.

| Step | Tool |
|---|---|
| Schematic and testbench | [oxymorph](https://github.com/gdsfactory/oxymorph) |
| Circuit simulation | ngspice and [circulax](https://github.com/gdsfactory/circulax) |
| Layout | gdsfactory, viewed with [kweb](https://github.com/gdsfactory/kweb) |
| Design rule check (DRC) | drcgen, run locally, plus a few front-end rules in `klayout.db` |
| Layout versus schematic (LVS) | gflvs |
| Parasitic extraction (PEX) | gfpex |

To run it: `uv sync --extra tutorial`, ngspice on the PATH, the sky130A models
(`ciel enable --pdk sky130 <version>`, or set `PDK_ROOT`), and a checkout of
[doplaydo/drctesting](https://github.com/doplaydo/drctesting) for DRC (set `DRCTESTING_PROJECT`).
The code on this page is `notebooks/inverter_design_tutorial.ipynb`, with its outputs as committed.

## 1. Process setup

Everything that depends on the process sits in this one cell.
The transistors are the 1.8 V devices at their minimum gate length; the PMOS is twice as wide as the NMOS
to balance its lower hole mobility. This repository ships no SPICE models, so they come from a sky130A install.


```python
import json
import os
import subprocess
from pathlib import Path

import gdsfactory as gf
import matplotlib.pyplot as plt
import numpy as np
import oxymorph
import pandas as pd
import sky130
from IPython.display import IFrame, display
from sky130.layers import LAYER
from sky130.pcells import bulk_tap
from sky130.pcells import sky130_fd_pr__nfet_01v8 as nfet
from sky130.pcells import sky130_fd_pr__pfet_01v8 as pfet

sky130.PDK.activate()

SUPPLY_VOLTAGE = 1.8  # V
GATE_LENGTH = 0.15  # um, minimum for 1.8 V devices
NMOS_WIDTH = 0.42  # um, minimum (difftap.2)
PMOS_WIDTH = 0.84  # um
LOAD_CAPACITANCE = 10e-15  # F, the tutorial's 0.01 pF output load
NMOS_MODEL, PMOS_MODEL = "sky130_fd_pr__nfet_01v8", "sky130_fd_pr__pfet_01v8"
PDK_ROOT = Path(os.environ.get("PDK_ROOT", Path.home() / ".ciel"))
MODEL_LIBRARY = PDK_ROOT / "sky130A/libs.tech/ngspice/sky130.lib.spice"
# sky130's model bins expect micrometres under .option scale, as its all.spice sets
SPICE_LIBRARY = f".option scale=1e-6\n.lib 'MODEL_LIBRARY' tt"
DRC_RULE_SET = "sky130"
DRCTESTING_PROJECT = Path(
    os.environ.get(
        "DRCTESTING_PROJECT", Path.home() / "Documents/GF_Software/drctesting"
    )
)

BUILD = Path("build/inverter_tutorial").resolve()
BUILD.mkdir(parents=True, exist_ok=True)
signoff = {}
```

## 2. Schematic

The inverter is one NMOS pull-down and one PMOS pull-up with shared gates and drains.
We describe it with oxymorph and wrap it as a subcircuit, the *device under test* (DUT).
The sky130 transistors are SPICE subcircuits (prefix `X`) sized in micrometres, as in the layout.


```python
MOS_TERMINALS = ["drain", "gate", "source", "body"]  # SPICE order d g s b


def inverter_schematic(nmos_width: float = NMOS_WIDTH) -> oxymorph.Circuit:
    inverter = oxymorph.module("inverter")
    inverter.ports.extend(
        oxymorph.port(name) for name in ("in", "out", "vdd", "gnd")
    )
    inverter.add(
        oxymorph.module_reference(
            "N1",
            NMOS_MODEL,
            w=nmos_width,
            l=GATE_LENGTH,
            nf=1,
        ),
        oxymorph.module_reference(
            "P1",
            PMOS_MODEL,
            w=PMOS_WIDTH,
            l=GATE_LENGTH,
            nf=1,
        ),
    )
    inverter.connect("in", ("", "in"), ("N1", "gate"), ("P1", "gate"))
    inverter.connect("out", ("", "out"), ("N1", "drain"), ("P1", "drain"))
    inverter.connect("vdd", ("", "vdd"), ("P1", "source"), ("P1", "body"))
    inverter.connect("gnd", ("", "gnd"), ("N1", "source"), ("N1", "body"))
    circuit = oxymorph.Circuit(name="inverter", top_module="inverter").add(
        inverter
    )
    for model in (NMOS_MODEL, PMOS_MODEL):
        terminals = [oxymorph.port(name) for name in MOS_TERMINALS]
        circuit.add_ext(
            oxymorph.ext_module(
                model, ports=terminals, properties={"spice_prefix": "X"}
            )
        )
    return circuit


schematic = inverter_schematic()
print(oxymorph.write_spice(schematic))
```

    * inverter
    .subckt inverter in out vdd gnd
    XN1 out in gnd gnd sky130_fd_pr__nfet_01v8 w=0.42 l=0.15 nf=1
    XP1 out in vdd vdd sky130_fd_pr__pfet_01v8 w=0.84 l=0.15 nf=1
    .ends inverter
    .end
    


## 3. Testbench

The testbench places the DUT between a supply, an input source and a load capacitor,
just like the tutorial's `inverter_test` schematic.
Each analysis then programs the input source: a DC sweep, a square wave or a small AC signal.


```python
def inverter_testbench(dut: oxymorph.Circuit) -> oxymorph.Circuit:
    two_terminals = [oxymorph.port("p"), oxymorph.port("n")]
    bench = oxymorph.module(
        "__top__"
    )  # oxymorph writes this module's instances at the top level
    bench.add(
        oxymorph.module_reference("Xdut", dut.top_module),
        oxymorph.module_reference("VDD", "vsource", value=SUPPLY_VOLTAGE),
        oxymorph.module_reference("VIN", "vsource", value=0.0),
        oxymorph.module_reference(
            "CLOAD", "capacitor", value=LOAD_CAPACITANCE
        ),
    )
    bench.connect("in", ("Xdut", "in"), ("VIN", "p"))
    bench.connect("vdd", ("Xdut", "vdd"), ("VDD", "p"))
    bench.connect("out", ("Xdut", "out"), ("CLOAD", "p"))
    bench.connect(
        "0", ("Xdut", "gnd"), ("VDD", "n"), ("VIN", "n"), ("CLOAD", "n")
    )
    testbench = oxymorph.Circuit(
        name="inverter_testbench", top_module="__top__"
    ).add(bench)
    for module in dut.modules:
        testbench.add(module)
    for device in dut.ext_modules:
        testbench.add_ext(device)
    testbench.add_ext(
        oxymorph.ext_module(
            "vsource", ports=two_terminals, properties={"spice_prefix": ""}
        )
    )
    testbench.add_ext(
        oxymorph.ext_module(
            "capacitor", ports=two_terminals, properties={"spice_prefix": ""}
        )
    )
    return testbench


# square wave: v1 v2 delay rise fall width period
SQUARE_WAVE = f"0 SUPPLY_VOLTAGE 0 100p 100p 900p 2n"
ANALYSES = {
    "dc": [f"dc VIN 0 SUPPLY_VOLTAGE 0.005", "wrdata dc.txt v(out)"],
    "tran": [
        f"alter @VIN[pulse] = [ SQUARE_WAVE ]",
        "tran 10p 15n",
        "wrdata tran.txt v(in) v(out)",
    ],
    "ac": [
        "alter @VIN[dc] = {trip_point_v}",
        "alter @VIN[acmag] = 1",
        "ac dec 50 1k 100G",
        "wrdata ac.txt vm(out)",
    ],
}


def spice_deck(
    dut: oxymorph.Circuit, analysis: str, trip_point_v: float = 0.0
) -> str:
    netlist = oxymorph.write_spice(inverter_testbench(dut)).replace(
        ".end\n", ""
    )
    commands = "\n".join(ANALYSES[analysis]).format(trip_point_v=trip_point_v)
    return f"{netlist}SPICE_LIBRARY\n.control\n{commands}\n.endc\n.end\n"


print(spice_deck(schematic, "ac", trip_point_v=0.9))
```

    * inverter_testbench
    Xdut in out vdd 0 inverter
    VDD vdd 0 1.8
    VIN in 0 0
    CLOAD out 0 1e-14
    .subckt inverter in out vdd gnd
    XN1 out in gnd gnd sky130_fd_pr__nfet_01v8 w=0.42 l=0.15 nf=1
    XP1 out in vdd vdd sky130_fd_pr__pfet_01v8 w=0.84 l=0.15 nf=1
    .ends inverter
    .option scale=1e-6
    .lib '~/.ciel/sky130A/libs.tech/ngspice/sky130.lib.spice' tt
    .control
    alter @VIN[dc] = 0.9
    alter @VIN[acmag] = 1
    ac dec 50 1k 100G
    wrdata ac.txt vm(out)
    .endc
    .end
    


## 4. Simulation before layout

ngspice runs the foundry BSIM4 models in batch mode; each analysis writes a small text table.
From the DC sweep we read the trip point (where `out = in`) and the output swing.
The AC sweep, biased at the trip point, gives the small-signal bandwidth.


```python
def run_ngspice(deck: str, analysis: str, label: str) -> np.ndarray:
    (BUILD / f"{label}_{analysis}.cir").write_text(deck)
    run = subprocess.run(
        ["ngspice", "-b", f"{label}_{analysis}.cir"],
        cwd=BUILD,
        capture_output=True,
        text=True,
    )
    if run.returncode != 0:
        raise RuntimeError(run.stdout[-2000:] + run.stderr[-2000:])
    return np.loadtxt(BUILD / f"{analysis}.txt")


def first_crossing(
    time: np.ndarray, signal: np.ndarray, level: float, rising: bool
) -> float:
    """When `signal` first crosses `level` (interpolated between samples)."""
    direction = 1 if rising else -1
    index = np.flatnonzero(
        (direction * (signal[:-1] - level) < 0)
        & (direction * (signal[1:] - level) >= 0)
    )[0]
    fraction = (level - signal[index]) / (signal[index + 1] - signal[index])
    return float(time[index] + fraction * (time[index + 1] - time[index]))


def measure_inverter(
    dut: oxymorph.Circuit, label: str
) -> tuple[dict[str, float], dict[str, np.ndarray]]:
    dc = run_ngspice(spice_deck(dut, "dc"), "dc", label)
    input_v, output_v = dc[:, 0], dc[:, 1]
    trip_point_v = float(
        np.interp(0.0, (output_v - input_v)[::-1], input_v[::-1])
    )
    ac = run_ngspice(spice_deck(dut, "ac", trip_point_v), "ac", label)
    frequency, gain = ac[:, 0], ac[:, 1]
    corner_gain = gain[0] / np.sqrt(2)
    if gain.min() >= corner_gain:
        raise ValueError("the AC gain never drops 3 dB")
    # interpolate the -3 dB point between sweep points (log frequency)
    log_corner = first_crossing(
        np.log10(frequency), gain, corner_gain, rising=False
    )
    tran = run_ngspice(spice_deck(dut, "tran"), "tran", label)
    time, input_wave, output_wave = tran[:, 0], tran[:, 1], tran[:, 3]
    half = SUPPLY_VOLTAGE / 2
    fall_delay = first_crossing(
        time, output_wave, half, rising=False
    ) - first_crossing(time, input_wave, half, rising=True)
    rise_delay = first_crossing(
        time, output_wave, half, rising=True
    ) - first_crossing(time, input_wave, half, rising=False)
    metrics = {
        "trip_point_v": trip_point_v,
        "swing_v": float(output_v.max() - output_v.min()),
        "bandwidth_mhz": 10**log_corner / 1e6,
        "fall_delay_ps": fall_delay
        * 1e12,  # input rising at VDD/2 to output falling at VDD/2
        "rise_delay_ps": rise_delay * 1e12,
    }
    waveforms = {"dc": dc, "ac": ac, "tran": tran}
    return metrics, waveforms


pre_layout, pre_layout_waveforms = measure_inverter(schematic, "pre_layout")
pd.Series(pre_layout, name="pre-layout")
```


    trip_point_v       0.889769
    swing_v            1.799999
    bandwidth_mhz    253.455871
    fall_delay_ps     77.340685
    rise_delay_ps     89.887751
    Name: pre-layout, dtype: float64


```python
def plot_waveforms(waveforms: dict[str, dict[str, np.ndarray]]) -> None:
    figure, (dc_axis, tran_axis, ac_axis) = plt.subplots(
        1, 3, figsize=(13, 3.6)
    )
    for label, data in waveforms.items():
        dc_axis.plot(data["dc"][:, 0], data["dc"][:, 1], label=label)
        tran_axis.plot(
            data["tran"][:, 0] * 1e9, data["tran"][:, 3], label=label
        )
        ac_axis.semilogx(
            data["ac"][:, 0], 20 * np.log10(data["ac"][:, 1]), label=label
        )
    tran_axis.plot(
        data["tran"][:, 0] * 1e9, data["tran"][:, 1], "k:", label="input"
    )
    dc_axis.set(title="DC transfer", xlabel="in (V)", ylabel="out (V)")
    tran_axis.set(
        title="Square-wave response",
        xlabel="time (ns)",
        ylabel="V",
        xlim=(0, 6),
    )
    ac_axis.set(
        title="Small-signal gain at the trip point",
        xlabel="frequency (Hz)",
        ylabel="gain (dB)",
    )
    for axis in (dc_axis, tran_axis, ac_axis):
        axis.grid(alpha=0.3)
        axis.legend()
    figure.tight_layout()


plot_waveforms({"ngspice": pre_layout_waveforms})
assert 0.3 * SUPPLY_VOLTAGE < pre_layout["trip_point_v"] < 0.7 * SUPPLY_VOLTAGE
assert pre_layout["swing_v"] > 0.9 * SUPPLY_VOLTAGE
```


    
![png](inverter_design_flow_files/inverter_design_flow_9_0.png)
    


### The same testbench in circulax

circulax is a differentiable circuit simulator written in JAX.
It cannot read the foundry BSIM4 cards, so we fit its square-law MOSFET to them:
the threshold voltage at 100 nA·W/L and the on-current at `Vgs = Vds = VDD`.
The fit captures the DC behaviour; it has no gate capacitance, so its transient is only a rough guide.


```python
import jax
import jax.numpy as jnp
from circulax import compile_circuit
from circulax.components.electronic import (
    NMOS,
    PMOS,
    Capacitor,
    PulseVoltageSource,
    VoltageSource,
)

jax.config.update("jax_enable_x64", True)


def fit_square_law(
    model: str, width_um: float, polarity: int
) -> dict[str, float]:
    supply = polarity * SUPPLY_VOLTAGE
    deck = "\n".join(
        [
            f"* {model} drain current",
            f"X1 d g 0 0 {model} w={width_um} l=GATE_LENGTH",
            f"VD d 0 {supply}",
            "VG g 0 0",
            SPICE_LIBRARY,
            ".control",
            f"dc VG 0 {supply} {polarity * 0.01}",
            "wrdata idvg.txt i(VD)",
            ".endc",
            ".end",
        ]
    )
    data = run_ngspice(deck, "idvg", model)
    gate_v, drain_a = np.abs(data[:, 0]), np.abs(data[:, 1])
    threshold_v = float(
        np.interp(1e-7 * width_um / GATE_LENGTH, drain_a, gate_v)
    )
    kp = (
        2
        * drain_a[-1]
        / ((width_um / GATE_LENGTH) * (SUPPLY_VOLTAGE - threshold_v) ** 2)
    )
    return {
        "Kp": kp,
        "W": width_um * 1e-6,
        "L": GATE_LENGTH * 1e-6,
        "Vth": polarity * threshold_v,
    }


nmos_fit = fit_square_law(NMOS_MODEL, NMOS_WIDTH, +1)
pmos_fit = fit_square_law(PMOS_MODEL, PMOS_WIDTH, -1)
pd.DataFrame({"NMOS": nmos_fit, "PMOS": pmos_fit})
```


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>NMOS</th>
      <th>PMOS</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>Kp</th>
      <td>9.835699e-05</td>
      <td>3.342365e-05</td>
    </tr>
    <tr>
      <th>W</th>
      <td>4.200000e-07</td>
      <td>8.400000e-07</td>
    </tr>
    <tr>
      <th>L</th>
      <td>1.500000e-07</td>
      <td>1.500000e-07</td>
    </tr>
    <tr>
      <th>Vth</th>
      <td>6.053622e-01</td>
      <td>-4.614442e-01</td>
    </tr>
  </tbody>
</table>
</div>


circulax reads a netlist as a dictionary of instances and connections.
`circulax_netlist` (in `tool_bridges.py`, in `notebooks/`) builds it from the same oxymorph testbench,
so both simulators see the same circuit.


```python
from tool_bridges import circulax_netlist

CIRCULAX_MODELS = {
    "ground": lambda: 0,
    "vsource": VoltageSource,
    "vpulse": PulseVoltageSource,
    "capacitor": Capacitor,
    NMOS_MODEL: NMOS,
    PMOS_MODEL: PMOS,
}


def simulate_with_circulax(dut: oxymorph.Circuit) -> dict[str, np.ndarray]:
    netlist = circulax_netlist(
        inverter_testbench(dut), {NMOS_MODEL: nmos_fit, PMOS_MODEL: pmos_fit}
    )
    sweep_v = jnp.linspace(0.0, SUPPLY_VOLTAGE, 361)
    dc_circuit = compile_circuit(netlist, CIRCULAX_MODELS)
    dc_out = dc_circuit.port(dc_circuit.dc(params={"VIN.V": sweep_v}), "out")
    netlist["instances"]["VIN"] = {
        "component": "vpulse",
        "settings": {
            "v1": 0.0,
            "v2": SUPPLY_VOLTAGE,
            "td": 0.0,
            "tr": 100e-12,
            "tf": 100e-12,
            "pw": 900e-12,
            "per": 2e-9,
        },
    }
    tran_circuit = compile_circuit(netlist, CIRCULAX_MODELS)
    times = jnp.linspace(0.0, 15e-9, 1501)
    solution = tran_circuit.transient(
        t0=0.0, t1=15e-9, dt0=10e-12, saveat=times, max_steps=100_000
    )
    tran_in, tran_out = (
        tran_circuit.port(solution.ys, "in"),
        tran_circuit.port(solution.ys, "out"),
    )
    return {
        "dc": np.column_stack([sweep_v, dc_out]),
        "tran": np.column_stack([times, tran_in, times, tran_out]),
    }


circulax_waveforms = simulate_with_circulax(schematic)
circulax_dc = circulax_waveforms["dc"]
circulax_trip_point_v = float(
    np.interp(
        0.0,
        (circulax_dc[:, 1] - circulax_dc[:, 0])[::-1],
        circulax_dc[::-1, 0],
    )
)
print(f"trip point, ngspice:  {pre_layout['trip_point_v']:.3f} V")
print(f"trip point, circulax: {circulax_trip_point_v:.3f} V")
```

    trip point, ngspice:  0.890 V
    trip point, circulax: 0.937 V


```python
figure, (dc_axis, tran_axis) = plt.subplots(1, 2, figsize=(10, 3.6))
for label, data in {
    "ngspice (BSIM4)": pre_layout_waveforms,
    "circulax (square law)": circulax_waveforms,
}.items():
    dc_axis.plot(data["dc"][:, 0], data["dc"][:, 1], label=label)
    tran_axis.plot(data["tran"][:, 0] * 1e9, data["tran"][:, 3], label=label)
dc_axis.set(title="DC transfer", xlabel="in (V)", ylabel="out (V)")
tran_axis.set(
    title="Square-wave response",
    xlabel="time (ns)",
    ylabel="out (V)",
    xlim=(0, 6),
)
for axis in (dc_axis, tran_axis):
    axis.grid(alpha=0.3)
    axis.legend()
figure.tight_layout()
```


    
![png](inverter_design_flow_files/inverter_design_flow_14_0.png)
    


## 5. Layout

The layout follows the tutorial's floorplan, from top to bottom: a VDD metal-1 rail over an N+ well tap,
the PMOS in its n-well, one vertical poly gate shared by both transistors with the input contact on its left,
the NMOS, and a GND rail over a P+ substrate tap; a metal-1 strap on the right joins the drains into the output.
The PDK transistors (guard rings off) always draw a poly contact above and below the gate,
stacked poly → licon → li1 → mcon → metal 1, and the two facing ones merge into the input contact.
The taps come from `bulk_tap`, a PDK cell sized from the DRC values it is given; the constants below set the spacings.


```python
GATE_PAD_OFFSET_NMOS = 0.275  # PDK nfet: gate edge to its poly-contact centre
GATE_PAD_OFFSET_PMOS = 0.32  # PDK pfet: the same
CONTACT_HALF = 0.085  # licon.1 / ct.1: 0.17 um cuts
POLY_PAD_HALF = 0.165  # licon.8a: 0.08 poly around the cut
GATE_PAD_METAL1_HALF = (0.145, 0.115)  # the PDK's metal-1 over a poly contact
CONTACT_GAP = (
    0.21  # >= ct.2 0.19: mcon spacing between the two facing poly contacts
)
NWELL_ENCLOSURE_OF_PDIFF = (
    0.5  # the PDK pfet's n-well reaches its poly contacts (>= difftap.8)
)
SD_METAL1_X = (0.105, 0.335)  # the PDK's source/drain metal-1 strips, |x|
STRAP_X = (0.30, 0.53)  # m1.2: 0.155 from the poly-contact metal 1
OUTER_PAD_METAL1_RIGHT = (
    0.25  # (0.25 + 0.145) x 0.23 = 0.091 um^2 >= m1.6 0.083
)
PAD_TO_RAIL = (
    0.52  # li.3 0.17 and m1.2 0.14 between a gate contact and the tap
)
RAIL_HEIGHT = 0.48
CELL_HALF_WIDTH = 1.2  # rails < 3 um wide keep the 0.14 um m1.2 spacing


def rectangle(
    component: gf.Component,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    layer: tuple[int, int],
) -> None:
    component.add_polygon(
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer=layer
    )


@gf.cell
def inverter_layout() -> gf.Component:
    c = gf.Component()
    # transistors, mirrored so their drains face right as in the tutorial
    c.add_ref(
        nfet(gate_width=NMOS_WIDTH, gate_length=GATE_LENGTH, guard_ring=False)
    ).dmirror_x()
    pmos = c.add_ref(
        pfet(gate_width=PMOS_WIDTH, gate_length=GATE_LENGTH, guard_ring=False)
    ).dmirror_x()
    nmos_pad_y = (
        NMOS_WIDTH / 2 + GATE_PAD_OFFSET_NMOS
    )  # its upper poly contact
    pmos_pad_y = (
        nmos_pad_y + 2 * CONTACT_HALF + CONTACT_GAP
    )  # the PMOS's lower poly contact
    pmos_y = pmos_pad_y + PMOS_WIDTH / 2 + GATE_PAD_OFFSET_PMOS
    pmos.dmovey(pmos_y)

    # the input contact: the two facing poly contacts merged,
    # with a metal-1 tab out to the input pin on the left
    rectangle(
        c,
        -POLY_PAD_HALF,
        nmos_pad_y,
        POLY_PAD_HALF,
        pmos_pad_y,
        LAYER.polydrawing,
    )
    rectangle(
        c,
        -POLY_PAD_HALF - 0.02,
        nmos_pad_y,
        POLY_PAD_HALF + 0.02,
        pmos_pad_y,
        LAYER.npcdrawing,
    )
    rectangle(
        c,
        -POLY_PAD_HALF,
        nmos_pad_y,
        POLY_PAD_HALF,
        pmos_pad_y,
        LAYER.li1drawing,
    )
    pad_x, pad_y = GATE_PAD_METAL1_HALF
    rectangle(c, -pad_x, nmos_pad_y, pad_x, pmos_pad_y, LAYER.met1drawing)
    input_y = (nmos_pad_y + pmos_pad_y) / 2
    input_pin_x = -CELL_HALF_WIDTH + 0.2
    rectangle(
        c,
        input_pin_x - 0.15,
        input_y - 0.13,
        0,
        input_y + 0.13,
        LAYER.met1drawing,
    )

    # the outer poly contacts: metal 1 widened to the minimum area
    for y in (-nmos_pad_y, pmos_y + PMOS_WIDTH / 2 + GATE_PAD_OFFSET_PMOS):
        rectangle(
            c,
            -pad_x,
            y - pad_y,
            OUTER_PAD_METAL1_RIGHT,
            y + pad_y,
            LAYER.met1drawing,
        )

    # taps under the rails
    gnd_y = -nmos_pad_y - PAD_TO_RAIL
    vdd_y = pmos_y + PMOS_WIDTH / 2 + GATE_PAD_OFFSET_PMOS + PAD_TO_RAIL
    tap_width = 2 * CELL_HALF_WIDTH - 0.43  # N tap n-well spans the cell
    c.add_ref(bulk_tap(doping="n", width=tap_width)).dmovey(vdd_y)
    c.add_ref(bulk_tap(doping="p", width=tap_width)).dmovey(gnd_y)
    for y in (vdd_y, gnd_y):
        rectangle(
            c,
            -CELL_HALF_WIDTH,
            y - RAIL_HEIGHT / 2,
            CELL_HALF_WIDTH,
            y + RAIL_HEIGHT / 2,
            LAYER.met1drawing,
        )
    nwell_bottom = pmos_y - PMOS_WIDTH / 2 - NWELL_ENCLOSURE_OF_PDIFF
    rectangle(
        c,
        -CELL_HALF_WIDTH,
        nwell_bottom,
        CELL_HALF_WIDTH,
        vdd_y + 0.42,
        LAYER.nwelldrawing,
    )

    # sources to the rails (left), drains joined by the output strap (right)
    x0, x1 = STRAP_X
    rectangle(c, -x1, gnd_y, -x0, 0, LAYER.met1drawing)
    rectangle(c, -x1, pmos_y, -x0, vdd_y, LAYER.met1drawing)
    rectangle(c, x0, 0, x1, pmos_y, LAYER.met1drawing)

    # pins: label + port on metal 1 for each terminal
    output_x = (x0 + x1) / 2
    pins = {
        "vdd": (0, vdd_y),
        "gnd": (0, gnd_y),
        "in": (input_pin_x, input_y),
        "out": (output_x, input_y),
    }
    for name, (x, y) in pins.items():
        c.add_label(name, position=(x, y), layer=LAYER.met1label)
        c.add_port(
            name,
            center=(x, y),
            width=0.2,
            orientation=90,
            layer=LAYER.met1drawing,
            port_type="electrical",
        )
    c.flatten()
    return c


layout = inverter_layout()
gds_path = layout.write_gds(BUILD / "inverter.gds")
layout.plot()
plt.savefig(BUILD / "inverter.png", dpi=200)
print(f"cell size: {layout.dxsize:.2f} um x {layout.dysize:.2f} um")
```

    cell size: 2.40 um x 4.62 um


    
![png](inverter_design_flow_files/inverter_design_flow_16_1.png)
    


kweb serves the layout to an interactive viewer when you run the notebook (pan, zoom, toggle layers).
The static picture above is what ends up in the PDF.


```python
os.environ["KWEB_FILESLOCATION"] = str(
    BUILD
)  # kweb reads this when it is imported
from kweb.server_jupyter import start as start_kweb  # noqa: E402

start_kweb()
IFrame(
    "http://localhost:8081/view?file=inverter.gds", width="100%", height=500
)
```


## 6. Design rule check (DRC)

DRC runs locally with drcgen, gdsfactory's Python port of the foundry rules, from a
[doplaydo/drctesting](https://github.com/doplaydo/drctesting) checkout in its own environment.
Its sky130 rule set has only 17 of the 262 foundry rules (wells, implants, threshold layers), so we also check,
with `klayout.db`, the front-end rules of the sky130A KLayout deck that this cell exercises.


```python
import klayout.db as kdb


def run_drc(gds: Path) -> dict[str, int]:
    report = gds.with_suffix(".lyrdb")
    command = [
        "uv",
        "run",
        "--project",
        str(DRCTESTING_PROJECT),
        "python",
        "run_drcgen.py",
        DRC_RULE_SET,
        str(gds),
        str(report),
    ]
    result = subprocess.run(
        command, capture_output=True, text=True, check=True
    )
    return json.loads(result.stdout.splitlines()[-1])


def front_end_drc(gds: Path) -> dict[str, int]:
    """Front-end rules of the sky130A KLayout deck, in nm.

    From libs.tech/klayout/drc/sky130A.lydrc of a sky130A install.
    """
    library = kdb.Layout()
    library.read(str(gds))
    top = library.top_cell()
    names = {
        "nwell": LAYER.nwelldrawing,
        "diff": LAYER.diffdrawing,
        "tap": LAYER.tapdrawing,
        "poly": LAYER.polydrawing,
        "npc": LAYER.npcdrawing,
        "nsdm": LAYER.nsdmdrawing,
        "psdm": LAYER.psdmdrawing,
        "licon": LAYER.licon1drawing,
        "li": LAYER.li1drawing,
        "mcon": LAYER.mcondrawing,
        "m1": LAYER.met1drawing,
    }
    r = {
        name: kdb.Region(
            top.begin_shapes_rec(library.layer(*gds_layer))
        ).merged()
        for name, gds_layer in names.items()
    }
    difftap, gate, poly_licon = (
        r["diff"] + r["tap"],
        r["diff"] & r["poly"],
        r["licon"] & r["poly"],
    )
    projection = kdb.Region.Projection
    checks = {
        "difftap.1": difftap.width_check(150),
        "difftap.3": difftap.space_check(270),
        "difftap.8": r["nwell"].enclosing_check(r["diff"] & r["psdm"], 180),
        "difftap.9": (r["diff"] & r["nsdm"]).separation_check(r["nwell"], 340),
        "difftap.10": r["nwell"].enclosing_check(r["tap"] & r["nsdm"], 180),
        "difftap.11": (r["tap"] & r["psdm"]).separation_check(r["nwell"], 130),
        "poly.1a": r["poly"].width_check(150),
        "poly.2": r["poly"].space_check(210),
        "poly.4": (r["poly"] - gate)
        .separation_check(r["diff"], 75, False, projection)
        .polygons()
        .with_area(0, 1, True),
        "poly.5": (r["poly"] - gate).separation_check(r["tap"], 55),
        "poly.6": gate.separation_check(
            r["tap"], 300, False, projection
        ).polygons()
        & r["diff"],
        "npc.1": r["npc"].width_check(270),
        "npc.2": r["npc"].space_check(270),
        "npc.4": r["npc"].separation_check(gate, 90),
        "nsdm.1/psdm.1": r["nsdm"].space_check(380)
        + r["psdm"].space_check(380),
        "nsdm.2/psdm.2": r["nsdm"].width_check(380)
        + r["psdm"].width_check(380),
        "nsdm_psdm_overlap": r["nsdm"] & r["psdm"] & difftap,
        "licon.1": r["licon"].edges().with_length(170, True),
        "licon.2": r["licon"].space_check(170),
        "licon.5": r["diff"].enclosing_check(r["licon"], 40),
        "licon.8": r["poly"].enclosing_check(r["licon"], 50),
        "licon.11": (r["licon"] & difftap).separation_check(gate, 55),
        "licon.13": (r["licon"] & difftap).separation_check(r["npc"], 90),
        "licon.14": poly_licon.separation_check(difftap, 190),
        "licon.15": r["npc"].enclosing_check(poly_licon, 100),
        "licon.17": (r["poly"] & r["tap"]).edges() - r["tap"].edges(),
        "li.1": r["li"].width_check(170),
        "li.3": r["li"].space_check(170),
        "li.6": r["li"].with_area(0, 56100, False),
        "ct.1": r["mcon"].edges().with_length(170, True),
        "ct.2": r["mcon"].space_check(190),
        "ct.4": r["mcon"] - r["li"],
        "m1.1": r["m1"].width_check(140),
        "m1.2": r["m1"].space_check(140),
        "m1.4": r["m1"].enclosing_check(r["mcon"], 30),
        "m1.6": r["m1"].with_area(0, 83000, False),
        "nwell.1": r["nwell"].width_check(840),
        "nwell.2a": r["nwell"].space_check(1270),
    }
    return {
        rule: hits.count() for rule, hits in checks.items() if hits.count()
    }


# a deliberately bad shape first: drcgen must flag an n-well half the
# 0.84 um minimum width, or its clean result means nothing
probe = gf.Component("drc_probe")
probe.add_polygon(
    [(0, 0), (2, 0), (2, 0.42), (0, 0.42)], layer=LAYER.nwelldrawing
)
assert (
    run_drc(probe.write_gds(BUILD / "drc_probe.gds")).get("nwell.1", 0) >= 1
), "drcgen missed a known violation"

drc_violations = run_drc(gds_path) | front_end_drc(gds_path)
signoff["DRC clean"] = not drc_violations
print("DRC violations:", drc_violations or "none")
IFrame(
    "http://localhost:8081/view?file=inverter.gds&rdb=inverter.lyrdb",
    width="100%",
    height=500,
)
```

    DRC violations: none


### What a failing DRC run looks like

Here is the same inverter with two common metal-1 mistakes: a line 0.07 um wide below the GND rail, half the 0.14 um minimum width (m1.1),
and the output strap stretched to 0.1 um from the VDD rail, closer than the 0.14 um minimum spacing (m1.2);
on its way up the strap also passes 0.05 um from the upper gate contact's metal 1, so m1.2 is flagged twice.
Both rules come from the `klayout.db` front-end check, which counts violations but writes no marker file,
and drcgen's sky130 set has no metal rules, so its report `inverter_drc_errors.lyrdb` stays empty and there is nothing to step through in kweb.


```python
@gf.cell
def inverter_with_drc_errors() -> gf.Component:
    c = gf.Component()
    c.add_ref(inverter_layout())
    vdd_y = layout.ports["vdd"].dcenter[1]
    gnd_y = layout.ports["gnd"].dcenter[1]
    # metal-1 line 0.07 um wide, below the GND rail (rule m1.1)
    gnd_rail_bottom = gnd_y - RAIL_HEIGHT / 2
    rectangle(
        c,
        -CELL_HALF_WIDTH,
        gnd_rail_bottom - 0.57,
        CELL_HALF_WIDTH,
        gnd_rail_bottom - 0.5,
        LAYER.met1drawing,
    )
    # output strap ending 0.1 um below the VDD rail (rule m1.2)
    strap_left, strap_right = STRAP_X
    vdd_rail_bottom = vdd_y - RAIL_HEIGHT / 2
    rectangle(
        c,
        strap_left,
        0,
        strap_right,
        vdd_rail_bottom - 0.1,
        LAYER.met1drawing,
    )
    return c


broken_drc_layout = inverter_with_drc_errors()
broken_drc_gds = broken_drc_layout.write_gds(BUILD / "inverter_drc_errors.gds")
broken_drc_violations = run_drc(broken_drc_gds) | front_end_drc(broken_drc_gds)
# if these are not caught, the clean result above means nothing
assert {"m1.1", "m1.2"} <= broken_drc_violations.keys(), broken_drc_violations
pd.Series(broken_drc_violations, name="violations").rename_axis("rule")
```


    rule
    m1.1    1
    m1.2    2
    Name: violations, dtype: int64


## 7. Layout versus schematic (LVS)

gflvs extracts the transistors and nets from the layout and compares them with the oxymorph schematic,
using the PDK's default rules, `sky130.lvs.rules.DEFAULT_LVS_CONFIG`: device templates (which shapes form a
transistor and its terminals; the transistors use gflvs's `mosfet` base template) and layer connectivity.
Poly is traced outside resistor bodies, so both poly contacts of a transistor share its gate net;
a "reach" region around the gate ties the tap under the rail to its transistor;
and drain and source are interchangeable, so the mirrored transistors still match.


```python
import gflvs
from sky130.lvs.rules import DEFAULT_LVS_CONFIG

lvs_clean, extracted_netlist, layout_to_netlist, lvs_report = gflvs.lvs(
    schematic, layout, DEFAULT_LVS_CONFIG
)
signoff["LVS clean"] = lvs_clean
print("LVS:", "the netlists match" if lvs_clean else "MISMATCH")
# "ERC/open" lines are near misses (bounding boxes overlap, shapes do not)
print(
    pd.Series([item.category for item in lvs_report.items], dtype=str)
    .value_counts()
    .to_string()
)
```

    LVS: the netlists match
    ERC/open    16


```python
devices = [
    reference
    for device in layout_to_netlist.devices
    for reference in device.device_references
]
lvs_summary = pd.DataFrame(
    {
        "layout": [
            len(layout_to_netlist.nets),
            sum(d.class_name == PMOS_MODEL for d in devices),
            sum(d.class_name == NMOS_MODEL for d in devices),
        ],
        "schematic": [4, 1, 1],
    },
    index=["nets", "pmos", "nmos"],
)  # the same summary as the tutorial's "Net-list summary"
assert all(
    any(t.name == "BODY" for t in device.terminals) for device in devices
), "a transistor has no body tap"
lvs_summary
```


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>layout</th>
      <th>schematic</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>nets</th>
      <td>4</td>
      <td>4</td>
    </tr>
    <tr>
      <th>pmos</th>
      <td>1</td>
      <td>1</td>
    </tr>
    <tr>
      <th>nmos</th>
      <td>1</td>
      <td>1</td>
    </tr>
  </tbody>
</table>
</div>


### What a failing LVS run looks like

Two classic mistakes: a metal-1 bridge that runs the output strap on into the VDD rail, shorting the output to VDD,
and a schematic whose NMOS is twice as wide as the one drawn.
gflvs names each problem; the tables list only errors, because the `ERC/open` warnings also show up on the clean run above.


```python
from gflvs.gflvs_schema import LvsErrorSeverity


def lvs_errors(report) -> pd.DataFrame:
    errors = [
        item
        for item in report.items
        if item.severity == LvsErrorSeverity.LVS_ERROR_SEVERITY_ERROR
    ]
    return pd.DataFrame(
        {
            "category": [error.category for error in errors],
            "message": [error.comment for error in errors],
        }
    )


@gf.cell
def inverter_with_short() -> gf.Component:
    c = gf.Component()
    c.add_ref(inverter_layout())
    vdd_y = layout.ports["vdd"].dcenter[1]
    # the output strap runs on into the VDD rail
    strap_left, strap_right = STRAP_X
    rectangle(c, strap_left, 0, strap_right, vdd_y, LAYER.met1drawing)
    c.add_ports(layout.ports)
    c.flatten()
    return c


shorted_layout = inverter_with_short()
shorted_clean, *_, shorted_report = gflvs.lvs(
    schematic, shorted_layout, DEFAULT_LVS_CONFIG
)
print("output shorted to VDD:")
print(lvs_errors(shorted_report).to_string(index=False))

wrong_size_clean, *_, wrong_size_report = gflvs.lvs(
    inverter_schematic(nmos_width=2 * NMOS_WIDTH), layout, DEFAULT_LVS_CONFIG
)
print("schematic NMOS twice as wide as the layout:")
print(lvs_errors(wrong_size_report).to_string(index=False))
assert not shorted_clean and not wrong_size_clean
```

    output shorted to VDD:
                  category                                         message
    LVS/net_count_mismatch net:electrical: 4 in the reference, 3 in layout
    schematic NMOS twice as wide as the layout:
                  category                                                                                               message
    LVS/parameter_mismatch inverter_layout/inverter_layout/sky130_fd_pr__nfet_01v8_0: w is 0.84 in the reference, 0.42 in layout


## 8. Parasitic extraction (PEX)

gfpex computes the resistance of every wire and contact and the capacitance
of every net, to the substrate and between nets, from the PDK's process
stack (`DEFAULT_PEX_RULES_CONFIG`). It reads the record gflvs wrote as is:
LVS's cross-reference names everything after the schematic, and the pins
come from the layout's ports.


```python
import gfpex
from sky130.pex.rules import DEFAULT_PEX_RULES_CONFIG
```

Extraction, then back-annotation: every transistor terminal becomes a node of the extracted RC network,
and the result is a SPICE subcircuit with the same pins as the schematic.


```python
extracted_inverter, pex_report = gfpex.ParasiticExtractor().extract(
    schematic,
    layout_to_netlist,
    DEFAULT_PEX_RULES_CONFIG,
    gfpex.PexConfig(
        mode=gfpex.PexExtractionMode.R_C_CC,
    ),
)
post_layout_spice = oxymorph.write_spice(extracted_inverter)
(BUILD / "inverter_post_layout.spice").write_text(post_layout_spice)
elements = {
    line.split()[0][0].upper()
    for line in post_layout_spice.splitlines()
    if line and line[0].isalpha()
}
signoff["PEX done"] = {"R", "C"} <= elements
print("\n".join(post_layout_spice.splitlines()[:12]), "\n...")
display(pex_report.resistance_table.round(2))
display(
    pex_report.capacitance_table.groupby("net")["capacitance_ff"]
    .sum()
    .round(3)
    .to_frame("total capacitance (fF)")
)
```

    * inverter
    .subckt inverter in out vdd gnd
    XN1 N1/drain N1/gate N1/source N1/body sky130_fd_pr__nfet_01v8 w=0.42 l=0.15 nf=1
    XP1 P1/drain P1/gate P1/source P1/body sky130_fd_pr__pfet_01v8 w=0.84 l=0.15 nf=1
    Rgnd_0 gnd N1/body 43.0914
    Rgnd_1 gnd N1/source 71.4968
    Rgnd_2 N1/body N1/source 294127
    Rin_0 in N1/gate 6.1638
    Rin_1 in P1/gate 8.1606
    Rin_2 N1/gate P1/gate 7.37343
    Rout_0 out N1/drain 71.2482
    Rout_1 out P1/drain 105.102 
    ...


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>net</th>
      <th>source</th>
      <th>sink</th>
      <th>resistance_ohm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>0</th>
      <td>gnd</td>
      <td>gnd</td>
      <td>N1/body</td>
      <td>43.09</td>
    </tr>
    <tr>
      <th>1</th>
      <td>gnd</td>
      <td>gnd</td>
      <td>N1/source</td>
      <td>71.48</td>
    </tr>
    <tr>
      <th>2</th>
      <td>gnd</td>
      <td>N1/body</td>
      <td>N1/source</td>
      <td>114.54</td>
    </tr>
    <tr>
      <th>3</th>
      <td>in</td>
      <td>in</td>
      <td>N1/gate</td>
      <td>4.41</td>
    </tr>
    <tr>
      <th>4</th>
      <td>in</td>
      <td>in</td>
      <td>P1/gate</td>
      <td>5.09</td>
    </tr>
    <tr>
      <th>5</th>
      <td>in</td>
      <td>N1/gate</td>
      <td>P1/gate</td>
      <td>4.87</td>
    </tr>
    <tr>
      <th>6</th>
      <td>out</td>
      <td>out</td>
      <td>N1/drain</td>
      <td>71.25</td>
    </tr>
    <tr>
      <th>7</th>
      <td>out</td>
      <td>out</td>
      <td>P1/drain</td>
      <td>105.10</td>
    </tr>
    <tr>
      <th>8</th>
      <td>out</td>
      <td>N1/drain</td>
      <td>P1/drain</td>
      <td>176.35</td>
    </tr>
    <tr>
      <th>9</th>
      <td>vdd</td>
      <td>vdd</td>
      <td>P1/body</td>
      <td>15.02</td>
    </tr>
    <tr>
      <th>10</th>
      <td>vdd</td>
      <td>vdd</td>
      <td>P1/source</td>
      <td>105.27</td>
    </tr>
    <tr>
      <th>11</th>
      <td>vdd</td>
      <td>P1/body</td>
      <td>P1/source</td>
      <td>120.26</td>
    </tr>
  </tbody>
</table>
</div>


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>total capacitance (fF)</th>
    </tr>
    <tr>
      <th>net</th>
      <th></th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>gnd</th>
      <td>0.590</td>
    </tr>
    <tr>
      <th>in</th>
      <td>1.037</td>
    </tr>
    <tr>
      <th>out</th>
      <td>0.271</td>
    </tr>
    <tr>
      <th>vdd</th>
      <td>0.319</td>
    </tr>
  </tbody>
</table>
</div>


## 9. Simulation after layout

The extracted inverter drops into the same testbench as the schematic one.
We compare trip point, output swing and bandwidth; each must stay within 10% of the pre-layout value.


```python
post_layout, post_layout_waveforms = measure_inverter(
    extracted_inverter, "post_layout"
)
comparison = pd.DataFrame(
    {"pre-layout": pre_layout, "post-layout": post_layout}
)
comparison["change (%)"] = 100 * (
    comparison["post-layout"] / comparison["pre-layout"] - 1
)
gated = ["trip_point_v", "swing_v", "bandwidth_mhz"]
signoff["post-layout within 10%"] = bool(
    (comparison.loc[gated, "change (%)"].abs() <= 10).all()
)
plot_waveforms(
    {"pre-layout": pre_layout_waveforms, "post-layout": post_layout_waveforms}
)
comparison.round(3)
```


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>pre-layout</th>
      <th>post-layout</th>
      <th>change (%)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>trip_point_v</th>
      <td>0.890</td>
      <td>0.890</td>
      <td>-0.005</td>
    </tr>
    <tr>
      <th>swing_v</th>
      <td>1.800</td>
      <td>1.800</td>
      <td>-0.000</td>
    </tr>
    <tr>
      <th>bandwidth_mhz</th>
      <td>253.456</td>
      <td>235.830</td>
      <td>-6.954</td>
    </tr>
    <tr>
      <th>fall_delay_ps</th>
      <td>77.341</td>
      <td>83.396</td>
      <td>7.829</td>
    </tr>
    <tr>
      <th>rise_delay_ps</th>
      <td>89.888</td>
      <td>97.622</td>
      <td>8.604</td>
    </tr>
  </tbody>
</table>
</div>


    
![png](inverter_design_flow_files/inverter_design_flow_33_1.png)
    


## 10. Sign-off summary


```python
summary = pd.Series(signoff, name="result").map({True: "PASS", False: "FAIL"})
display(summary.to_frame())
assert all(signoff.values()), signoff
```


<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>result</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>DRC clean</th>
      <td>PASS</td>
    </tr>
    <tr>
      <th>LVS clean</th>
      <td>PASS</td>
    </tr>
    <tr>
      <th>PEX done</th>
      <td>PASS</td>
    </tr>
    <tr>
      <th>post-layout within 10%</th>
      <td>PASS</td>
    </tr>
  </tbody>
</table>
</div>

