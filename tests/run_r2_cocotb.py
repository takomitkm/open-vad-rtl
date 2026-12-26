#!/usr/bin/env python3
"""Build and run the R2 cocotb differential tests (Layer 2a, frame-level).

Usage:
  tools/venv/bin/python tests/run_r2_cocotb.py            # sample (40 recordings)
  R2_REAL=full tools/venv/bin/python tests/run_r2_cocotb.py  # all 919 recordings
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner  # noqa: E402

RTL = [str(ROOT / "rtl" / "r2_vad.sv"), str(ROOT / "tb" / "r2_frame_top.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"
SIM = os.environ.get("R2_SIM", "verilator")
# R2_BUILD_TAG isolates build dir + results.xml so a sweep run and a regression run never
# contend (shared dir => relink races on the running executable and a shared results.xml
# lets the earlier finisher's XML be misread by the later one).
TAG = os.environ.get("R2_BUILD_TAG", "sweep")


def main() -> int:
    runner = get_runner(SIM)
    build_dir = str(RUNS / "sim_build" / f"r2_{SIM}_{TAG}")
    Path(build_dir).mkdir(parents=True, exist_ok=True)
    if SIM == "verilator":
        runner.build_args = ["-Wall", "-Wno-fatal"]
    runner.build(sources=RTL, hdl_toplevel="r2_frame_top", build_dir=build_dir)
    since = time.time() - 1
    xml = Path(build_dir) / "results.xml"
    runner.test(hdl_toplevel="r2_frame_top", test_module="test_r2_core",
                test_dir=str(TESTS), build_dir=build_dir, results_xml=str(xml))
    cands = [Path(build_dir) / "results.xml", TESTS / "results.xml", Path.cwd() / "results.xml"]
    xml = next((c for c in cands
                if c.exists() and c.stat().st_mtime >= since), None)
    nfail = xml.read_text(errors="ignore").count("<failure") if xml else -1
    print(f"r2 cocotb failures={nfail}")
    return 1 if nfail != 0 else 0


if __name__ == "__main__":
    sys.exit(main())
