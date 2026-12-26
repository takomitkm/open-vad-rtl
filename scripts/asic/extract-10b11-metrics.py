#!/usr/bin/env python3
"""Phase 10B.11: extract PPA numbers from a LibreLane run into a JSON summary.

Every number traces to a file under <run_dir>: final/metrics.json, 55-openroad-stapostpnr
per-corner max.rpt/min.rpt, final/nl/*.v instance histogram, step-directory completion.
Usage: python3 extract-10b11-metrics.py <run_dir> <out.json> [period_ns] [flow_log]
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

STEPS = {
    "synthesis": "yosys-synthesis",
    "floorplan": "openroad-floorplan",
    "global_placement": "openroad-globalplacement",
    "detailed_placement": "openroad-detailedplacement",
    "clock_tree_synth": "openroad-cts",
    "global_route": "openroad-globalrouting",
    "detailed_route": "openroad-detailedrouting",
    "signoff_sta": "openroad-stapostpnr",
    "gds_streamout": "klayout-streamout",
    "magic_drc": "magic-drc",
    "klayout_drc": "klayout-drc",
    "lvs": "netgen-lvs",
}
KEYS = [
    "design__instance__count", "design__instance__count__stdcell",
    "design__instance__count__class:sequential_cell",
    "design__instance__count__class:multi_input_combinational_cell",
    "design__instance__count__class:clock_buffer",
    "design__instance__count__class:timing_repair_buffer",
    "design__instance__count__class:inverter", "design__instance__count__class:tap_cell",
    "design__instance__count__class:fill_cell", "design__instance__count__class:antenna_cell",
    "design__instance__count__macros", "design__instance__count__padcells",
    "design__instance__area", "design__instance__area__stdcell",
    "design__instance__area__class:sequential_cell",
    "design__instance__area__class:multi_input_combinational_cell",
    "design__instance__area__class:fill_cell", "design__instance__area__class:tap_cell",
    "design__instance__area__class:clock_buffer",
    "design__instance__area__class:timing_repair_buffer",
    "design__die__area", "design__core__area",
    "design__instance__utilization", "design__muxes",
    "timing__setup__ws", "timing__setup__wns", "timing__setup__tns", "timing__setup_vio__count",
    "timing__hold__ws", "timing__hold__wns", "timing__hold__tns", "timing__hold_vio__count",
    "route__drc_errors", "magic__drc_error__count", "klayout__drc_error__count",
    "design__lvs_error__count", "design__xor_difference__count",
    "magic__illegal_overlap__count", "antenna__violating__nets", "antenna_diodes_count",
    "design__max_slew_violation__count", "design__max_cap_violation__count",
    "route__wirelength", "route__wirelength__max", "route__net",
    "power__total",
]


def corner_ws(mets, family):
    pref = f"timing__{family}__ws__corner:"
    return {k[len(pref):]: v for k, v in mets.items() if k.startswith(pref)}


def worst_corner(tab):
    return min(tab, key=lambda c: tab[c]) if tab else None


def first_path_block(rpt: Path):
    """Parse the FIRST Startpoint..Endpoint block (report_checks worst path)."""
    txt = rpt.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Startpoint:.*?(?=\nStartpoint:|\Z)", txt, re.S)
    if not m:
        return None
    block = m.group(0)
    sp = re.search(r"Startpoint: (\S+)", block)
    ep = re.search(r"Endpoint: (\S+)", block)
    pt = re.search(r"Path Type: (\w+)", block)
    inst = re.findall(r"(\S+)/(\S+) \((sky130_fd_sc_hd__\w+)\)", block)
    seen = {}
    for name, pin, cell in inst:
        if name not in seen:
            seen[name] = cell
    hist = Counter(seen.values())
    arr = re.search(r"data arrival time\s*$", block, re.M)
    arrivals = re.findall(r"^\s+[\d.]+\s+data arrival time", block, re.M)
    slacks = re.findall(r"^\s+([-\d.]+)\s+slack \((VIOLATED|MET)\)", block, re.M)
    return {
        "data_arrival_ns": float(arrivals[-1].split()[0]) if arrivals else None,
        "startpoint": sp.group(1) if sp else None,
        "endpoint": ep.group(1) if ep else None,
        "path_type": pt.group(1) if pt else None,
        "slack": float(slacks[0][0]) if slacks else None,
        "cells_on_path": len(seen),
        "cell_hist_on_path": dict(hist.most_common()),
    }


def netlist_hist(nl: Path):
    txt = nl.read_text(encoding="utf-8", errors="replace")
    c = Counter(re.findall(r"^\s+(sky130_fd_sc_hd__\w+)\s+\S+\s*\(", txt, re.M))
    return dict(c.most_common())


def parse_time_v(log):
    if not log or not Path(log).exists():
        return {}
    txt = Path(log).read_text(encoding="utf-8", errors="replace")
    out = {}
    mm = re.search(r"Elapsed \(wall clock\) time.*?:\s*([\d:]+)", txt)
    if mm:
        parts = [float(x) for x in mm.group(1).split(":")]
        secs = parts[-1]
        mul = 60
        for p in reversed(parts[:-1]):
            secs += p * mul
            mul *= 60
        out["wall_clock_s"] = round(secs, 1)
    mm = re.search(r"Maximum resident set size \(kbytes\): (\d+)", txt)
    if mm:
        out["max_rss_mb"] = round(int(mm.group(1)) / 1024, 1)
    return out


def main():
    run = Path(sys.argv[1])
    out = Path(sys.argv[2])
    period = sys.argv[3] if len(sys.argv) > 3 else None
    log = Path(sys.argv[4]) if len(sys.argv) > 4 else None

    mets = json.loads((run / "final/metrics.json").read_text(encoding="utf-8"))
    res = {"run": str(run), "period_ns": period, "metrics": {}, "sta": {}, "steps": {},
           "runtime": parse_time_v(log) if log else {}}
    for k in KEYS:
        if k in mets:
            res["metrics"][k] = mets[k]

    for fam in ("setup", "hold"):
        tab = corner_ws(mets, fam)
        res["sta"][f"{fam}_ws_by_corner"] = tab
        wc = worst_corner(tab)
        if wc:
            res["metrics"][f"worst_corner_{fam}"] = wc
            for suf in ("ws", "wns", "tns"):
                key = f"timing__{fam}__{suf}__corner:{wc}"
                if key in mets:
                    res["metrics"][f"{fam}_{suf}_worst_corner"] = mets[key]

    stap = run / "55-openroad-stapostpnr"
    if stap.is_dir():
        wsc = res["metrics"].get("worst_corner_setup") or "max_ss_100C_1v60"
        rpt = stap / wsc / "max.rpt"
        if rpt.exists():
            res["sta"]["worst_setup_path"] = first_path_block(rpt)
            res["sta"]["worst_setup_corner"] = wsc
        whc = res["metrics"].get("worst_corner_hold")
        if whc:
            hrpt = stap / whc / "min.rpt"
            if hrpt.exists():
                res["sta"]["worst_hold_path"] = first_path_block(hrpt)

    dirs = {d.name: d for d in run.iterdir() if d.is_dir()}
    for label, needle in STEPS.items():
        d = next((v for k, v in dirs.items() if needle in k), None)
        nonempty = False
        if d:
            nonempty = any(f.is_file() and f.stat().st_size > 0 for f in d.iterdir())
        res["steps"][label] = {"dir": d.name if d else None, "done": nonempty}

    nld = run / "final" / "nl"
    if nld.is_dir():
        vs = sorted(nld.glob("*.v"))
        if vs:
            res["netlist_hist"] = netlist_hist(vs[0])

    out.write_text(json.dumps(res, indent=2, sort_keys=True), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
