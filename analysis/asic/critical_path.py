#!/usr/bin/env python3
"""Extract worst setup path summary from a LibreLane run (post-PnR STA slow corner)."""
from __future__ import annotations
import re, sys
from collections import Counter
from pathlib import Path

def main():
    run = Path(sys.argv[1])
    corner = sys.argv[2] if len(sys.argv) > 2 else "max_ss_100C_1v60"
    sta = run / "55-openroad-stapostpnr" / corner / "max.rpt"
    viol = run / "55-openroad-stapostpnr" / corner / "violator_list.rpt"
    txt = sta.read_text(errors="ignore")
    first = txt.split("Startpoint:")[1]
    start = "Startpoint:" + first.splitlines()[0]
    print(start)
    for line in first.splitlines():
        if line.startswith("Endpoint:") or "slack (" in line:
            print(line)
    # cell instances along path
    types = re.findall(r'sky130_fd_sc_hd__[a-z0-9_]+', first)
    print("cell_types:", Counter(types).most_common(10))
    print("nets:", len(re.findall(r'\(net\)', first)))
    # endpoint mapping via final netlist
    nl = run / "final" / "nl"
    nlfile = next(nl.glob("*.nl.v"), None) if nl.exists() else None
    m = re.search(r'Endpoint:\s*(\S+)', first)
    if m and nlfile:
        inst = m.group(1)
        nltext = nlfile.read_text(errors="ignore")
        mm = re.search(r'sky130_fd_sc_hd__dfxtp_2\s+' + re.escape(inst) + r'\s*\([^;]*?\.Q\(([^)]*)\)', nltext, re.S)
        if mm:
            print("endpoint_Q:", mm.group(1))
    if viol.exists():
        lines = [l for l in viol.read_text().splitlines() if l.startswith("[setup")]
        print("violating_endpoints:", len(lines))
        for l in lines[:8]:
            print(" ", l)

if __name__ == "__main__":
    main()
