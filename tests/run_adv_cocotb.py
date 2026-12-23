#!/usr/bin/env python3
"""Build and run the advanced PCM VAD cocotb differential test (Icarus)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner  # noqa: E402

RTL = [str(ROOT / "rtl" / "pcm_vad_adv.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"


def main() -> int:
    runner = get_runner("icarus")
    build_dir = str(RUNS / "sim_build" / "adv")
    Path(build_dir).mkdir(parents=True, exist_ok=True)
    runner.build(sources=RTL, hdl_toplevel="pcm_vad_adv", build_dir=build_dir)
    since = time.time() - 1
    runner.test(hdl_toplevel="pcm_vad_adv", test_module="test_adv",
                test_dir=str(TESTS), build_dir=build_dir)
    xml = TESTS / "results.xml"
    nfail = xml.read_text(errors="ignore").count("<failure") if xml.exists() and xml.stat().st_mtime >= since else -1
    print(f"adv cocotb failures={nfail}")
    return 1 if nfail != 0 else 0


if __name__ == "__main__":
    sys.exit(main())
