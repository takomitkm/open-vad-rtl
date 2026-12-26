#!/usr/bin/env python3
"""Build and run the r2_thrs standalone unit vectors (Layer 1.3)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner  # noqa: E402

RTL = [str(ROOT / "rtl" / "r2_vad.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"


def main() -> int:
    runner = get_runner("icarus")
    build_dir = str(RUNS / "sim_build" / "r2_thrs_unit")
    Path(build_dir).mkdir(parents=True, exist_ok=True)
    runner.build(sources=RTL, hdl_toplevel="r2_thrs", build_dir=build_dir)
    since = time.time() - 1
    runner.test(hdl_toplevel="r2_thrs", test_module="test_r2_thrs_unit",
                test_dir=str(TESTS), build_dir=build_dir)
    cands = [TESTS / "results.xml", Path(build_dir) / "results.xml", Path.cwd() / "results.xml"]
    xml = next((c for c in cands if c.exists() and c.stat().st_mtime >= since), None)
    nfail = xml.read_text(errors="ignore").count("<failure") if xml else -1
    print(f"r2-thrs-unit failures={nfail}")
    return 1 if nfail != 0 else 0


if __name__ == "__main__":
    sys.exit(main())
