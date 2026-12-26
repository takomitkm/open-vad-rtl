#!/usr/bin/env python3
"""Build + run the C-pipeline candidate differential (tests/test_r2c_top.py) for a config matrix.

Each (P_CUT, SCHED, FLOOR_FORM) config gets its own Verilator build with -G parameter overrides,
then runs the full test set. Results appended to a JSON + text log under log/phase-10b.12.1.

  tools/venv/bin/python tests/run_r2c_top.py                # sample scope (12 recordings), all configs
  R2C_TOP=full tools/venv/bin/python tests/run_r2c_top.py   # 919 recordings (nightly; one config ok)
  R2C_ONLY=p4_A_full tools/venv/bin/python tests/run_r2c_top.py   # single config
Env passed through to the test module: R2C_P/R2C_SCHED/R2C_FORM/R2C_TOP/R2C_MAXF.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "venv" / "lib" / "python3.12" / "site-packages"))
from cocotb_tools.runner import get_runner  # noqa: E402

RTL = [str(ROOT / "rtl" / "r2_vad.sv"), str(ROOT / "rtl" / "r2_vad_c_pipeline.sv")]
RUNS = ROOT / "runs"
TESTS = ROOT / "tests"
LOGD = ROOT / "log" / "phase-10b.12.1"
SIM = os.environ.get("R2C_SIM", "verilator")

# config matrix: p=2..7; A(full), A(short), B(full). B(short) intentionally omitted
# (shortcut is a Schedule-A drain-cycle path optimisation; B's decide already reads drained T).
CONFIGS = []
for p in range(2, 8):
    CONFIGS.append((p, 0, 0, f"p{p}_A_full"))
    CONFIGS.append((p, 0, 1, f"p{p}_A_short"))
    CONFIGS.append((p, 1, 0, f"p{p}_B_full"))


def one_config(p, sched, form, tag) -> dict:
    runner = get_runner(SIM)
    build_dir = str(RUNS / "sim_build" / f"r2c_{SIM}_{tag}")
    Path(build_dir).mkdir(parents=True, exist_ok=True)
    # NB: cocotb 2.0 build() resets build_args from its parameter -> pass BOTH via build(...) kwargs.
    # parameters= emits -G<name>=<value> (verilator) so P_CUT/SCHED/FLOOR_FORM take effect.
    runner.build(sources=RTL, hdl_toplevel="r2_vad_c", build_dir=build_dir,
                 build_args=["-Wall", "-Wno-fatal"], clean=True,
                 parameters={"P_CUT": p, "SCHED": sched, "FLOOR_FORM": form})
    os.environ["R2C_P"] = str(p)
    os.environ["R2C_SCHED"] = str(sched)
    os.environ["R2C_FORM"] = str(form)
    xml = Path(build_dir) / "results.xml"
    if xml.exists():
        xml.unlink()
    since = time.time() - 1
    runner.test(hdl_toplevel="r2_vad_c", test_module="test_r2c_top",
                test_dir=str(TESTS), build_dir=build_dir, results_xml=str(xml))
    cands = [xml, TESTS / "results.xml", Path.cwd() / "results.xml"]
    got = next((c for c in cands if c.exists() and c.stat().st_mtime >= since), None)
    txt = got.read_text(errors="ignore") if got else ""
    nfail = txt.count("<failure") + txt.count("<error")
    return {"config": tag, "p": p, "sched": "B" if sched else "A",
            "floor_form": "short" if form else "full",
            "xml": str(got) if got else "MISSING", "failures": nfail}


def main() -> int:
    LOGD.mkdir(parents=True, exist_ok=True)
    only = os.environ.get("R2C_ONLY")
    sel = [c for c in CONFIGS if not only or c[3] == only]
    results = []
    rc = 0
    for p, sched, form, tag in sel:
        print(f"== candidate config {tag} (p={p} sched={'B' if sched else 'A'} form={'short' if form else 'full'})", flush=True)
        try:
            r = one_config(p, sched, form, tag)
        except Exception as e:  # noqa: BLE001 - capture build/test failure per config
            r = {"config": tag, "p": p, "sched": "B" if sched else "A",
                 "floor_form": "short" if form else "full", "xml": "EXCEPTION",
                 "failures": -1, "error": str(e)[:400]}
        results.append(r)
        print(f"   {tag}: failures={r['failures']}", flush=True)
        if r["failures"] != 0:
            rc = 1
    (LOGD / "cocotb-matrix.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    if only:
        (LOGD / f"cocotb-matrix-{only}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    tot = sum(r["failures"] for r in results if r["failures"] > 0)
    print(f"run_r2c_top: configs={len(results)} total_failures={tot} exit={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
