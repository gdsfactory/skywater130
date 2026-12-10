# PEX rules for gfpex — SkyWater130

`sky130/pex/rules.py` holds the default parasitic-extraction rules for
[gfpex](https://github.com/doplaydo/gf-pex) (>= 0.4), a `gfschema.Technology`: layers and GDS pairs, LVS computed
layers, the process stack (z, thickness, dielectric k), sheet/contact/via
resistances and the Magic-style capacitance tables. The data is carried over
from gf-pex 0.4.0 `gfpexconfg/sky130A.py` (KPEX sky130A technology definition and
Magic `sky130A.tech` defaults), with four deliberate departures: the MiM plate
over met4 is named `cap2m` as in `LAYER`, the duplicate li1-over-nwell overlap
is dropped, and the `iox` sidewall dielectric has k = 3.9 (SiO2) instead of the
source's 0.39. The dielectrics the source repeats after each metal variant get
unique names (`nild5_capm`, `nild6_cap2m`, `capild_met4`).

## Installation

gfpex and gfschema are optional: the `pex` extra installs them from the private GDSFactory+ package index
(`gfp-private` in `pyproject.toml`). Its credentials come from the environment.

```bash
export UV_INDEX_GFP_PRIVATE_USERNAME=user UV_INDEX_GFP_PRIVATE_PASSWORD=<GF+ API key>
uv sync --extra pex
```

## Usage

```python
from sky130.pex.rules import DEFAULT_PEX_RULES_CONFIG, build_pex_rules_config  # gfschema.Technology
```

## Provenance tags

Section comments in `rules.py` say where the numbers come from:

| Tag | Meaning |
|---|---|
| `FOUNDRY <source>` | value stated by a foundry document |
| `DERIVED <formula>` | computed from foundry values (C = 8.854·k/t aF/µm², Rs = ρ/t, ...) |
| `ASSUMED <source>` | borrowed from an open PDK / tool (here KPEX and Magic) or literature |
| `PALACE-FIT` | fitted with gf-pex `benchmarks/palace_benchmark.py` |

The global capacitance fitting factors (`ci.fitting_factors`, between the `BEGIN`/`END fitted capacitance
factors` markers) are fitted against FasterCap Maxwell matrices. They were fitted on gfpex 0.3.1's box-level
interfaces; gfpex 0.4 computes capacitance on coarse polygons and they have not been refit. A Palace fit
of the per-layer coefficients (fringe, sidewall, side-overlap) is pending.

## Running the tests

```bash
make test-pex   # uv run --extra pex pytest tests/test_pex_sky130.py -v
```

The tests skip when gfpex is not installed. CI runs them through the manual
`Test PEX rules with gfpex` workflow; the repo needs the `UV_INDEX_GFP_PRIVATE_USERNAME` and
`UV_INDEX_GFP_PRIVATE_PASSWORD` secrets for the private index.
