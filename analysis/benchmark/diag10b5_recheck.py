#!/usr/bin/env python3
"""Phase 10B.5 §1 — recompute dev aggregates from RAW per-recording rows (no summary reuse).

Reads analysis/benchmark/results-v3-dev/per-recording.csv, recomputes the same aggregate
definitions used by run_v3_eval.py, and diffs them against summary.csv. Writes
results-10b.5-diagnostics/recheck-aggregates.json. Baseline (pcm-default) and advanced rows
both recomputed.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
RES = REPO / "analysis" / "benchmark" / "results-v3-dev"
OUT = REPO / "analysis" / "benchmark" / "results-10b.5-diagnostics"


def agg_block(vals):
    v = np.asarray([x for x in vals if x is not None and x != ""], dtype=float)
    if not len(v):
        return None
    if len(v) == 1:
        return {"mean": round(float(v[0]), 4), "median": round(float(v[0]), 4),
                "p95": round(float(v[0]), 4), "worst": round(float(v[0]), 4)}
    return {"mean": round(float(np.mean(v)), 4), "median": round(float(np.median(v)), 4),
            "p95": round(float(np.percentile(v, 95)), 4), "worst": round(float(np.max(v)), 4)}


def num(x):
    return None if x in (None, "", "None") else float(x)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(RES / "per-recording.csv", encoding="utf-8")))
    assert len(rows) == 1838, f"expected 1838 rows (919 x 2), got {len(rows)}"
    groups = {}
    for r in rows:
        groups.setdefault((r["condition"], r["detector"]), []).append(r)
    recomputed = {}
    for (cond, det), rs in sorted(groups.items()):
        secs_eval = sum(num(r["seconds_eval"]) for r in rs)
        recomputed[f"{cond}|{det}"] = {
            "recordings": len(rs),
            "total_seconds": round(sum(num(r["seconds"]) for r in rs), 1),
            "seconds_eval": round(secs_eval, 1),
            "frame_f1_mean": round(float(np.mean([num(r["frame_f1"]) for r in rs])), 4),
            "frame_recall_mean": round(float(np.mean([num(r["frame_recall"]) for r in rs])), 4),
            "frame_precision_mean": round(float(np.mean([num(r["frame_precision"]) for r in rs])), 4),
            "frame_fpr_mean": round(float(np.mean([num(r["frame_fpr"]) for r in rs])), 4),
            "fp_frames_total": int(sum(int(num(r["fp_frames"])) for r in rs)),
            "false_positive_frames_per_hour": round(sum(int(num(r["fp_frames"])) for r in rs) * 3600 / secs_eval, 1),
            "tp_events_total": int(sum(int(num(r["tp_events"])) for r in rs)),
            "fp_events_total": int(sum(int(num(r["fp_events"])) for r in rs)),
            "fn_events_total": int(sum(int(num(r["fn_events"])) for r in rs)),
            "false_events_per_hour_pooled": round(sum(int(num(r["fp_events"])) for r in rs) * 3600 / secs_eval, 2),
            "event_precision_mean": round(float(np.mean([num(r["event_precision"]) for r in rs])), 4),
            "event_recall_mean": round(float(np.mean([num(r["event_recall"]) for r in rs])), 4),
            "event_f1_mean": round(float(np.mean([num(r["event_f1"]) for r in rs])), 4),
            "false_active_ratio": agg_block([num(r["false_active_ratio"]) for r in rs]),
            "longest_false_activation_s": agg_block([num(r["longest_false_activation_s"]) for r in rs]),
            "stuck_on_records": sum(1 for r in rs if r["detector_stuck_on"].lower() == "true"),
            "onset_latency_ms": agg_block([num(r["onset_lat_ms_mean"]) for r in rs]),
            "offset_latency_ms": agg_block([num(r["offset_lat_ms_mean"]) for r in rs]),
            "one_to_many": int(sum(int(num(r["one_to_many"])) for r in rs)),
            "gt_too_short_dropped": int(sum(int(num(r["gt_too_short_dropped"])) for r in rs)),
        }

    # compare with summary.csv
    srows = list(csv.DictReader(open(RES / "summary.csv", encoding="utf-8")))
    mismatches = []
    for s in srows:
        key = f"{s['condition']}|{s['detector']}"
        rec = recomputed.get(key)
        if not rec:
            mismatches.append({"key": key, "err": "missing recomputed group"})
            continue
        for k in ("frame_f1_mean", "frame_recall_mean", "frame_precision_mean", "frame_fpr_mean",
                  "fp_frames_total", "false_positive_frames_per_hour", "tp_events_total",
                  "fp_events_total", "fn_events_total", "false_events_per_hour_pooled",
                  "event_precision_mean", "event_recall_mean", "event_f1_mean",
                  "stuck_on_records", "one_to_many", "gt_too_short_dropped"):
            a, b = s.get(k), rec.get(k)
            an, bn = num(a), num(b)
            if an is None or bn is None or abs(an - bn) > 0.011:
                mismatches.append({"key": key, "field": k, "summary": a, "recomputed": b})
        for blk in ("onset_latency_ms", "offset_latency_ms", "longest_false_activation_s", "false_active_ratio"):
            for stat in ("mean", "median", "p95", "worst"):
                col = f"{blk}_{stat}"
                a, b = num(s.get(col)), (rec.get(blk) or {}).get(stat)
                if (a is None) != (b is None) or (a is not None and b is not None and abs(a - b) > 0.011):
                    mismatches.append({"key": key, "field": col, "summary": s.get(col), "recomputed": b})
    # headline table (baseline) for the report
    base = {c.split("|")[0]: v for (c, v) in recomputed.items() if c.endswith("|pcm-default")}
    out = {
        "rows": len(rows), "groups": len(recomputed),
        "recomputed_matches_summary": not mismatches,
        "mismatches": mismatches,
        "headline_pcm_default": {c: {
            "evt_recall": v["event_recall_mean"], "evt_prec": v["event_precision_mean"],
            "evt_f1": v["event_f1_mean"], "fp_ev_h": v["false_events_per_hour_pooled"],
            "frame_fpr": v["frame_fpr_mean"], "frame_recall": v["frame_recall_mean"],
            "stuck_on": v["stuck_on_records"], "tpE": v["tp_events_total"],
            "fpE": v["fp_events_total"], "fnE": v["fn_events_total"],
            "onset_lat": v["onset_latency_ms"], "longest_fa": v["longest_false_activation_s"],
        } for c, v in sorted(base.items())},
    }
    (OUT / "recheck-aggregates.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("rows:", len(rows), "groups:", len(recomputed))
    print("mismatches vs summary.csv:", len(mismatches))
    for m in mismatches[:10]:
        print("  ", m)
    print("RESULT:", "PASS" if not mismatches else "FAIL")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
