"""Run a doplaydo/drctesting `drcgen` rule set on a GDS file and save a KLayout .lyrdb report.

Usage (drctesting pins its own kfactory, so it runs in its own environment):

    uv run --project <drctesting checkout> python run_drcgen.py <gf180|sky130|ihp> <layout.gds> <report.lyrdb>

Prints a JSON object {rule name: violation count} on stdout.

The two patches below restore the foundry-deck semantics for drcgen bugs that flag clean layouts
(see ExplorationBackyard/inverter-tutorial-issues.md). Remove them once drctesting is fixed.
"""

from __future__ import annotations

import importlib
import json
import sys
from collections import Counter

import klayout.db as kdb
from drcgen import functions as drc_functions


def enclosure_violations(
    inner: kdb.Region, outer: kdb.Region, value_um: float
) -> kdb.Region:
    """Like `outer.enclosing(inner, value)` in the foundry decks: shapes outside `outer` are not checked."""
    # ponytail: drops the foundry decks' extra "inner partly outside outer" term (CO.3/CO.4/DF.4c have it,
    # PL.4 does not); restore per rule when drctesting fixes its helper.
    return (
        drc_functions.enclosed_by(inner, outer, value=value_um)
        .polygons()
        .merged()
    )


def with_explicit_inverse(method_name: str) -> None:
    """KLayout resolves `with_angle(min, max)` / `with_length(min, max)` to the `(value, inverse)` overload."""
    original = getattr(kdb.Edges, method_name)

    def patched(self, *args):
        is_range = len(args) == 2 and not isinstance(args[1], bool)
        return (
            original(self, *args, False) if is_range else original(self, *args)
        )

    setattr(kdb.Edges, method_name, patched)


if __name__ == "__main__":
    pdk_name, gds_path, report_path = sys.argv[1:4]
    with_explicit_inverse("with_angle")
    with_explicit_inverse("with_length")
    drc_module = importlib.import_module(f"drcgen.{pdk_name}.drc")
    if hasattr(drc_module, "_enclosure_violations"):
        drc_module._enclosure_violations = enclosure_violations
    report = drc_module.run(gds_path)
    report.save(report_path)
    rule_names = {
        category.rdb_id(): category.name()
        for category in report.each_category()
    }
    print(
        json.dumps(
            Counter(
                rule_names[item.category_id()] for item in report.each_item()
            )
        )
    )
