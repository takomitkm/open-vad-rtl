#!/usr/bin/env python3
"""Phase 10B.12.1: generic-Yosys synth matrix (same command as Phase 10B.10 baseline anchor:
read_verilog -sv; hierarchy -top; synth -top; stat; ltp -noff) for the 18 candidate configs.

Parses: total cells / FF (sequential) cells / combinational cells / ltp per module.
Writes analysis/asic/phase-10b.12.1/generic-synth-<tag>.json + summary.
"""
from __future__ import annotations
import json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis/asic/phase-10b.12.1"
LOGD = ROOT / "log/phase-10b.12.1/synth"
OUT.mkdir(parents=True, exist_ok=True)
LOGD.mkdir(parents=True, exist_ok=True)

RTL = ["rtl/r2_vad.sv", "rtl/r2_vad_c_pipeline.sv"]


def run_yosys(tag, script):
    log = LOGD / f"{tag}.generic.log"
    r = subprocess.run(["yosys", "-p", script], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    log.write_text(r.stdout + r.stderr, encoding="utf-8")
    return r.returncode, r.stdout + r.stderr


def parse(s):
    # last top-module block of stats: find last occurrence of "Number of cells:" (top stat)
    cells = [int(m.group(1)) for m in re.finditer(r"Number of cells:\s+(\d+)", s)]
    total = cells[-1] if cells else -1
    # FF breakdown from the last stat block's cell listing (between last '=== <top> ===' and 'checking/ltp')
    # collect sequential cell counts from the last top-level listing:
    last_block = s
    idx = s.rfind("Number of cells:")
    if idx >= 0:
        seg = s[idx: idx + 4000]
        ff = 0
        for m in re.finditer(r"\$_(S?DFF[A-Z0-9_]*)\s+(\d+)", seg):
            ff += int(m.group(2))
    else:
        ff = 0
    ltp = {}
    for m in re.finditer(r"Longest topological path in ([^\s]+) \(length=(\d+)\)", s):
        name = m.group(1)
        ltp[name] = int(m.group(2))
    # pick the tracker/top ltp by suffix
    tracker = top = None
    for k, v in ltp.items():
        if "r2_tracker" in k:
            tracker = v
        if k in ("r2_vad", "r2_vad_c") or k.endswith("\r2_vad_c") or k.endswith("r2_vad_c"):
            top = v
    return dict(total_cells=total, ff=ff, comb=total - ff if total > 0 else -1,
                tracker_ltp=tracker, top_ltp=top, all_ltp=ltp)


def one(tag, p, sched, form):
    if tag == "baseline":
        script = f"read_verilog -sv {RTL[0]}; hierarchy -top r2_vad; synth -top r2_vad; stat; ltp -noff"
    else:
        script = (f"read_verilog -sv {RTL[0]} {RTL[1]}; "
                  f"chparam -set P_CUT {p} -set SCHED {sched} -set FLOOR_FORM {form} r2_vad_c; "
                  f"hierarchy -top r2_vad_c; synth -top r2_vad_c; stat; ltp -noff")
    rc, log = run_yosys(tag, script)
    d = parse(log)
    d.update(tag=tag, p=p, sched=sched, floor_form=form, rc=rc)
    (OUT / f"generic-synth-{tag}.json").write_text(json.dumps(d, indent=2), encoding="utf-8")
    print(tag, "rc", rc, "cells", d["total_cells"], "ff", d["ff"], "ltp", d["tracker_ltp"], "/", d["top_ltp"])
    return d


if __name__ == "__main__":
    res = [one("baseline", 0, 0, 0)]
    for p in range(2, 8):
        for sched, form, suf in ((0, 0, "A_full"), (0, 1, "A_short"), (1, 0, "B_full")):
            res.append(one(f"p{p}_{suf}", p, sched, form))
    (OUT / "generic-synth-matrix.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print("wrote generic-synth-matrix.json")
