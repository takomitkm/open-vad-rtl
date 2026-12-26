#!/usr/bin/env python3
"""Phase 10B.12.1: render the report tables from the machine-readable JSON/log results."""
from __future__ import annotations
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "analysis/asic/phase-10b.12.1"
L = ROOT / "log/phase-10b.12.1"
DOC = ROOT / "docs/phase-10b.12.1-c-pipeline-experiment.md"

CONFIGS = []
for p in range(2, 8):
    CONFIGS += [f"p{p}_A_full", f"p{p}_A_short", f"p{p}_B_full"]


def bitexx_table():
    rows = []
    for tag in CONFIGS:
        log = L / f"matrix-{tag}.log"
        if not log.exists():
            rows.append(f"| {tag} | (missing) | | | | |")
            continue
        t = log.read_text(errors="ignore")
        def grab(pat, grp=1):
            m = re.search(pat, t)
            return m.group(grp) if m else "-"
        directed = grab(r"directed: (\d+) frames")
        rnd = grab(r"random windows: (\d+) frames")
        streams = grab(r"continuous streams: (\d+) streams")
        sfr = grab(r"continuous streams: \d+ streams, (\d+) frames")
        fails = grab(r"total_failures=(\d+)")
        rows.append(f"| {tag} | {directed} | {rnd} | {streams} | {sfr} | failures={fails} |")
    hdr = ("| config | directed frames | random-window frames | multi-frame streams | "
           "stream frames | result |\n|---|---:|---:|---:|---:|---:|")
    return hdr + "\n" + "\n".join(rows)


def generic_table():
    m = json.loads((A / "generic-synth-matrix.json").read_text())
    b = m[0]
    rows = []
    rows.append(f"| **baseline r2_vad** | - | - | - | {b['total_cells']:,} | +0 | {b['ff']:,} | +0 | {b['tracker_ltp']} | {b['top_ltp']} |")
    for d in m[1:]:
        tag = d["tag"]
        p, _, suf = tag.partition("_")
        rows.append(f"| {tag} | {d['p']} | {d['sched']} | {d['floor_form']} | {d['total_cells']:,} | "
                    f"{d['total_cells']-b['total_cells']:+d} | {d['ff']:,} | {d['ff']-b['ff']:+d} | "
                    f"{d['tracker_ltp']} | {d['top_ltp']} |")
    hdr = ("| config | p | sched | floor | total cells | Δ vs base | FF | ΔFF | tracker ltp | top ltp |\n"
           "|---|---:|---|---|---:|---:|---:|---:|---:|---:|")
    return hdr + "\n" + "\n".join(rows)


def libre_table():
    files = sorted(A.glob("synth-*.json"))
    base = json.loads((A / "synth-baseline.json").read_text())
    rows = []
    rows.append(f"| **baseline r2_vad (125ns)** | {base['num_cells']:,} | +0 | {base['area_um2']:,.1f} | +0 | "
                f"{base['sequential_area_um2']:,.1f} | +0 |")
    for f in files:
        if f.name == "synth-baseline.json":
            continue
        d = json.loads(f.read_text())
        tag = d["tag"]
        rows.append(f"| {tag} | {d['num_cells']:,} | {d['num_cells']-base['num_cells']:+d} | "
                    f"{d['area_um2']:,.1f} | {d['area_um2']-base['area_um2']:+,.1f} | "
                    f"{d['sequential_area_um2']:,.1f} | "
                    f"{d['sequential_area_um2']-base['sequential_area_um2']:+,.1f} |")
    hdr = ("| config | cells | Δcells | area µm² | Δarea | seq area µm² | Δseq |\n"
           "|---|---:|---:|---:|---:|---:|---:|")
    return hdr + "\n" + "\n".join(rows)


if __name__ == "__main__":
    doc = DOC.read_text()
    doc = doc.replace("{{BITEXX_TABLE}}", bitexx_table())
    doc = doc.replace("{{GENERIC_TABLE}}", generic_table())
    doc = doc.replace("{{LIBRELANE_TABLE}}", libre_table())
    DOC.write_text(doc)
    print("filled tables into", DOC)
