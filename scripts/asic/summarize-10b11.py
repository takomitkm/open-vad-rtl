#!/usr/bin/env python3
"""Phase 10B.11: turn extracted per-scenario JSONs into an aligned markdown table block.
Usage: summarize-10b11.py label1=json1 label2=json2 ...   (labels = periods like '20ns')
Emits a markdown table; missing values show as '—' (never guessed).
"""
import json
import sys

ROWS = [
    ("stdcell count",            "metrics", "design__instance__count__stdcell"),
    ("sequential cells",         "metrics", "design__instance__count__class:sequential_cell"),
    ("comb (multi-in) cells",    "metrics", "design__instance__count__class:multi_input_combinational_cell"),
    ("clock buffers",            "metrics", "design__instance__count__class:clock_buffer"),
    ("timing-repair buffers",    "metrics", "design__instance__count__class:timing_repair_buffer"),
    ("fill cells",               "metrics", "design__instance__count__class:fill_cell"),
    ("SRAM macros",              "metrics", "design__instance__count__macros"),
    ("stdcell area um^2",        "metrics", "design__instance__area__stdcell"),
    ("  seq area um^2",          "metrics", "design__instance__area__class:sequential_cell"),
    ("  comb area um^2",         "metrics", "design__instance__area__class:multi_input_combinational_cell"),
    ("core area um^2",           "metrics", "design__core__area"),
    ("die area um^2",            "metrics", "design__die__area"),
    ("utilization",              "metrics", "design__instance__utilization"),
    ("setup WNS ns",             "metrics", "timing__setup__ws"),
    ("setup TNS ns",             "metrics", "timing__setup__tns"),
    ("setup viol endpoints",     "metrics", "timing__setup_vio__count"),
    ("  worst setup corner",     "metrics", "worst_corner_setup"),
    ("hold WNS ns",              "metrics", "timing__hold__ws"),
    ("hold TNS ns",              "metrics", "timing__hold__tns"),
    ("route DRC errors",         "metrics", "route__drc_errors"),
    ("magic DRC",                "metrics", "magic__drc_error__count"),
    ("klayout DRC",              "metrics", "klayout__drc_error__count"),
    ("LVS errors",               "metrics", "design__lvs_error__count"),
    ("XOR diff",                 "metrics", "design__xor_difference__count"),
    ("antenna violating nets",   "metrics", "antenna__violating__nets"),
    ("max slew violations",      "metrics", "design__max_slew_violation__count"),
    ("wirelength um",            "metrics", "route__wirelength"),
    ("power W",                  "metrics", "power__total"),
    ("worst path start",         "sta.worst_setup_path", "startpoint"),
    ("worst path end",           "sta.worst_setup_path", "endpoint"),
    ("worst path cells",         "sta.worst_setup_path", "cells_on_path"),
    ("wall s",                   "runtime", "wall_clock_s"),
    ("max RSS MB",               "runtime", "max_rss_mb"),
]


def get(d, sec, key):
    sub = d.get(sec, {}) if "." not in sec else d
    if "." in sec:
        a, b = sec.split(".")
        sub = d.get(a, {}).get(b, {})
    v = sub.get(key)
    if v is None:
        return "—"
    if isinstance(v, float):
        if abs(v) >= 1000:
            return f"{v:,.0f}"
        if abs(v) >= 10:
            return f"{v:.1f}"
        return f"{v:.4f}"
    return str(v)


def main():
    cols = []
    for arg in sys.argv[1:]:
        label, path = arg.split("=", 1)
        cols.append((label, json.load(open(path, encoding="utf-8"))))
    if not cols:
        print("no inputs")
        return 1
    header = "| metric | " + " | ".join(l for l, _ in cols) + " |"
    sep = "|---" * (len(cols) + 1) + "|"
    print(header)
    print(sep)
    for name, sec, key in ROWS:
        cells = [get(d, sec, key) for _, d in cols]
        print(f"| {name} | " + " | ".join(cells) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
