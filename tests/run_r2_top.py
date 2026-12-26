#!/usr/bin/env python3
"""Build and run the TOP-LEVEL continuous-sample-stream differential + throughput tests.

Separate build dir from run_r2_cocotb.py so the two sim jobs never contend for objects/.
Usage:
  tools/venv/bin/python tests/run_r2_top.py               # synth streams + 12 real recordings
  R2_TOP=full tools/venv/bin/python tests/run_r2_top.py   # all 919 (long)
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner  # noqa: E402

RTL = [str(ROOT / "rtl" / "r2_vad.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"
SIM = os.environ.get("R2_SIM", "verilator")
TAG = os.environ.get("R2_BUILD_TAG", "sweep")


def main() -> int:
    runner = get_runner(SIM)
    build_dir = str(RUNS / "sim_build" / f"r2top_{SIM}_{TAG}")
    Path(build_dir).mkdir(parents=True, exist_ok=True)
    if SIM == "verilator":
        runner.build_args = ["-Wall", "-Wno-fatal"]
    runner.build(sources=RTL, hdl_toplevel="r2_vad", build_dir=build_dir)
    since = time.time() - 1
    xml = Path(build_dir) / "results.xml"
    runner.test(hdl_toplevel="r2_vad", test_module="test_r2_top",
                test_dir=str(TESTS), build_dir=build_dir, results_xml=str(xml))
    cands = [xml, TESTS / "results.xml", Path.cwd() / "results.xml"]
    xml = next((c for c in cands if c.exists() and c.stat().st_mtime >= since), None)
    cands = [TESTS / "results.xml", Path(build_dir) / "results.xml", Path.cwd() / "results.xml"]
    xml = next((c for c in cands if c.exists() and c.stat().st_mtime >= since), None)
    nfail = xml.read_text(errors="ignore").count("<failure") if xml else -1
    print(f"r2-top cocotb failures={nfail}")
    return 1 if nfail != 0 else 0


if __name__ == "__main__":
    sys.exit(main())
