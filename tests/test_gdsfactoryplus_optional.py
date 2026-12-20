"""gdsfactoryplus is an opt-in extra: a plain install never pulls it."""

import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent

requires_uv = pytest.mark.skipif(
    shutil.which("uv") is None, reason="uv is not installed"
)


def test_pyproject_gdsfactoryplus_only_in_its_extra() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    extras = data["project"]["optional-dependencies"]
    assert extras["gdsfactoryplus"] == ["gdsfactoryplus"]
    assert not any(
        "gdsfactoryplus" in r
        for name, reqs in extras.items()
        if name != "gdsfactoryplus"
        for r in reqs
    )
    assert not any("gdsfactoryplus" in r for r in data["project"]["dependencies"])
    assert not any(
        "gdsfactoryplus" in r
        for group in data.get("dependency-groups", {}).values()
        for r in group
    )


@requires_uv
def test_other_extras_have_no_proprietary_packages() -> None:
    cmd = (
        "uv export --frozen --no-dev --all-extras --no-extra gdsfactoryplus"
        " --no-hashes --no-emit-project"
    )
    out = subprocess.run(
        cmd.split(), cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert not [
        ln
        for ln in out.stdout.splitlines()
        if ln.startswith(("gdsfactoryplus", "gsim"))
    ]


@requires_uv
def test_default_closure_has_no_proprietary_packages() -> None:
    cmd = "uv export --frozen --no-hashes --no-emit-project"
    out = subprocess.run(
        cmd.split(), cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert not [
        ln
        for ln in out.stdout.splitlines()
        if ln.startswith(("gdsfactoryplus", "gsim"))
    ]


def test_import_sky130_pulls_no_gdsfactoryplus() -> None:
    code = "import sys, sky130; assert 'gdsfactoryplus' not in sys.modules"
    subprocess.run([sys.executable, "-c", code], check=True)
