#!/usr/bin/env python3
from __future__ import annotations
import csv
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]
rows = list(csv.DictReader(open(REPO / "analysis" / "asic" / "ppa-runs.csv")))
def get(design, period):
    for r in rows:
        if r["design"] == design and str(r["clock_period_ns"]) == str(period):
            return r
    return None
def f(v):
    try: return f"{float(v):.4f}"
    except: return str(v)
# clock table
lines = ["| Clock period | Design | Setup WNS (ns) | Setup TNS (ns) | Setup viol. | Hold WNS (ns) | Max slew viol. | DRC/LVS |", "|---:|---|---:|---:|---:|---:|---:|---|"]
for p in ("20","50","100","500","488"):
    for d in ("baseline","advanced"):
        r = get(d,p)
        if not r: continue
        lines.append(f"| {p} ns | {d} | {f(r['setup_wns'])} | {f(r['setup_tns'])} | {r['setup_violations']} | {f(r['hold_wns'])} | {r['max_slew_violations']} | {r['magic_drc']}/{r['klayout_drc']}/{r['lvs_errors']} |")
table = "\n".join(lines)
p = REPO / "docs" / "phase-10b-clock-architecture.md"
s = p.read_text(encoding="utf-8")
if "<!-- TIMING_SCENARIO_TABLE -->" in s:
    s = s.replace("<!-- TIMING_SCENARIO_TABLE -->", table)
else:
    # replace existing table if already filled
    import re
    s = re.sub(r"\| Clock period \| Design.*?(?=\n\n|\Z)", table, s, count=1, flags=re.S)
p.write_text(s, encoding="utf-8")
# timing analysis pending rows
p = REPO / "docs" / "phase-10b-timing-analysis.md"
s = p.read_text(encoding="utf-8")
for pval in ("500","488"):
    for d in ("baseline","advanced"):
        r = get(d,pval)
        if not r: continue
        # replace row starting with | pval ns | pending...
        s = s.replace(f"| {pval} ns | pending | pending | pending | pending | pending | pending |",
                      f"| {pval} ns | {f(r['setup_wns'])} | {f(r['setup_tns'])} | {r['setup_violations']} | {f(r['hold_wns'])} | {r['max_slew_violations']} | {r['magic_drc']}/{r['klayout_drc']}/{r['lvs_errors']} |")
# fill max slew placeholders
s = s.replace("| 50 ns | 0 | 0 | 0 | 0 | (see PPA CSV) | 0 / 0 |", f"| 50 ns | 0 | 0 | 0 | 0 | {get('baseline','50')['max_slew_violations']} | 0 / 0 |")
s = s.replace("| 100 ns | 0 | 0 | 0 | 0 | (see PPA CSV) | 0 / 0 |", f"| 100 ns | 0 | 0 | 0 | 0 | {get('baseline','100')['max_slew_violations']} | 0 / 0 |")
s = s.replace("| 100 ns | 0 | 0 | 0 | 0 | (see PPA CSV) | 0 / 0 |", f"| 100 ns | 0 | 0 | 0 | 0 | {get('advanced','100')['max_slew_violations']} | 0 / 0 |")
p.write_text(s, encoding="utf-8")
print("finalized tables")
