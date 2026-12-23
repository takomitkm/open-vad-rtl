#!/usr/bin/env python3
"""Summarize all LibreLane runs for baseline/advanced VAD into PPA/timing tables."""
from __future__ import annotations
import csv, json, re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOTS = {
    "baseline-10a": REPO / "asic" / "sky130" / "pcm_vad" / "runs",
    "baseline": REPO / "asic" / "sky130" / "pcm_vad_ts" / "runs",
    "advanced": REPO / "asic" / "sky130" / "pcm_vad_adv" / "runs",
}

def parse_synth(log_path: Path):
    if not log_path.exists():
        return None, None, None
    txt = log_path.read_text(errors="ignore")
    cells = None
    area = None
    seq = None
    for m in re.finditer(r'^\s*(\d+)\s+([0-9.Ee+]+)\s+cells\s*$', txt, re.M):
        cells = int(m.group(1))
    for m in re.finditer(r'Chip area for module \'[^\']+\':\s*([0-9.]+)', txt):
        area = float(m.group(1))
    for m in re.finditer(r'^\s*(\d+)\s+[0-9.Ee+]+\s+sky130_fd_sc_hd__df\w+', txt, re.M):
        seq = int(m.group(1))
    return cells, area, seq

def main():
    rows = []
    for design, root in ROOTS.items():
        if not root.exists():
            continue
        for run in sorted(root.glob("RUN_*")):
            resolved = run / "resolved.json"
            metrics = run / "final" / "metrics.json"
            if not metrics.exists():
                continue
            period = None
            if resolved.exists():
                try:
                    period = json.loads(resolved.read_text()).get("CLOCK_PERIOD")
                except Exception:
                    pass
            m = json.loads(metrics.read_text())
            cells, sarea, seq = parse_synth(run / "06-yosys-synthesis" / "yosys-synthesis.log")
            rows.append({
                "design": design, "run": run.name, "clock_period_ns": period,
                "synth_cells": cells, "synth_area_um2": sarea, "synth_seq": seq,
                "final_instances": m.get("design__instance__count"),
                "stdcell_instances": m.get("design__instance__count__stdcell"),
                "sequential_cells": m.get("design__instance__count__class:sequential_cell"),
                "core_area_um2": m.get("design__core__area"),
                "die_area_um2": m.get("design__die__area"),
                "utilization": m.get("design__instance__utilization"),
                "route_wirelength": m.get("route__wirelength"),
                "global_route_wirelength": m.get("global_route__wirelength"),
                "setup_wns": m.get("timing__setup__wns"),
                "setup_tns": m.get("timing__setup__tns"),
                "setup_ws": m.get("timing__setup__ws"),
                "setup_violations": m.get("timing__setup_vio__count"),
                "hold_wns": m.get("timing__hold__wns"),
                "hold_ws": m.get("timing__hold__ws"),
                "hold_violations": m.get("timing__hold_vio__count"),
                "magic_drc": m.get("magic__drc_error__count"),
                "klayout_drc": m.get("klayout__drc_error__count"),
                "route_drc": m.get("route__drc_errors"),
                "lvs_errors": m.get("design__lvs_error__count"),
                "lvs_unmatched_net": m.get("design__lvs_unmatched_net__count"),
                "lvs_unmatched_device": m.get("design__lvs_unmatched_device__count"),
                "antenna": m.get("route__antenna_violation__count"),
                "max_slew_violations": m.get("design__max_slew_violation__count"),
                "max_cap_violations": m.get("design__max_cap_violation__count"),
                "max_fanout_violations": m.get("design__max_fanout_violation__count"),
                "power_total": m.get("power__total"),
                "setup_ws_ss": m.get("timing__setup__ws__corner:max_ss_100C_1v60"),
                "setup_ws_tt": m.get("timing__setup__ws__corner:nom_tt_025C_1v80"),
                "setup_ws_ff": m.get("timing__setup__ws__corner:nom_ff_n40C_1v95"),
            })
    out = REPO / "analysis" / "asic"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ppa-runs.json").write_text(json.dumps(rows, indent=2))
    if rows:
        with open(out / "ppa-runs.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(r["design"], r["run"], "P=", r["clock_period_ns"], "cells=", r["synth_cells"],
              "area=", r["synth_area_um2"], "final=", r["final_instances"], "util=", r["utilization"],
              "WNS=", r["setup_wns"], "TNS=", r["setup_tns"], "vio=", r["setup_violations"],
              "drc=", r["magic_drc"], r["klayout_drc"], r["route_drc"], "lvs=", r["lvs_errors"])

if __name__ == "__main__":
    main()
