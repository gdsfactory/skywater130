"""gdsfactoryplus is a dev-only dependency: never installed with the PDK."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_runtime_lock_has_no_proprietary_packages() -> None:
    cmd = "uv export --frozen --no-dev --all-extras --no-hashes --no-emit-project"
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
