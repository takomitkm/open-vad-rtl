#!/usr/bin/env python3
"""Phase 10B.6 — compare key envelope configs from aggregate.csv (read-only helper)."""
import csv
from pathlib import Path

AGG = Path("/home/takomi/workspace/open-vad-rtl/analysis/benchmark/results-10b.6-parameter-envelope/aggregate.csv")
KEYS = ("condition", "event_recall_mean", "coverage_rate", "pred_runs_per_rec", "gt_events_per_rec",
        "false_events_per_hour_pooled", "stuck_on_records", "onset_lat_p95_of_rec_mean",
        "frame_recall_mean", "frame_fpr_mean", "max_run_frames_p50", "event_f1_mean")


def show(rows, cid):
    print(f"== {cid}")
    for r in rows:
        if r["cfg"] != cid:
            continue
        vals = " ".join(f"{k.split('_')[0][:6]}={r.get(k, '')}" for k in KEYS[1:])
        print(f"  {r['condition']:10s} {vals}")


rows = list(csv.DictReader(open(AGG, encoding="utf-8")))
for cid in ("S1_1000000_250000", "S1_1000000_1000", "S1_100000_1000", "S1_10000_1000",
            "S2_300000_1000_1_40", "S3_150000_1000_1_20"):
    show(rows, cid)
