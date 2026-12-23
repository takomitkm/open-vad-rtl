#!/usr/bin/env python3
"""Render per-condition metric bar charts from summary.csv (matplotlib, no network)."""
from __future__ import annotations
import csv
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).resolve().parent / "results"


def main() -> int:
    with open(RESULTS / "summary.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("no summary rows")
        return 1
    conds = sorted({r["condition"] for r in rows}, key=lambda c: (c.split("-")[0], c))
    dets = sorted({r["detector"] for r in rows})
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    metrics = [("f1_mean", "F1"), ("recall_mean", "Recall"),
               ("precision_mean", "Precision"), ("false_alarms_per_hour_mean", "False alarms/hour")]
    for ax, (key, label) in zip(axes.flat, metrics):
        width = 0.8 / len(dets)
        for i, det in enumerate(dets):
            vals = []
            for c in conds:
                m = [r for r in rows if r["condition"] == c and r["detector"] == det and r["split"] == "test"]
                vals.append(float(m[0][key]) if m else 0.0)
            ax.bar([j + i * width for j in range(len(conds))], vals, width, label=det)
        ax.set_xticks([j + 0.4 * width for j in range(len(conds))])
        ax.set_xticklabels(conds, rotation=45, ha="right", fontsize=8)
        ax.set_title(label)
        ax.legend(fontsize=8)
    fig.tight_layout()
    out = RESULTS / "metrics.png"
    fig.savefig(out, dpi=120)
    print(f"saved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
