#!/usr/bin/env python3
"""Phase 10B.3 §7 — final held-out evaluation (protocol-10b.3-v1).

Runs the three hash-pinned detectors (frozen baseline, frozen advanced candidate, WebRTC agg2)
over datasets/prepared-final (openvad-final-heldout-v1) with the frozen Phase 10B.2 metric stack.
split == "final": there is no tuning split and NO parameter may move (protocol §5).

Design copies run_benchmark_v2.py (single read per file, integrity assert, process pool) and
changes exactly three things: STAGING dir, expected split label, output dir. Detectors and
metrics are imported, not re-implemented, so protocol drift is impossible by construction.

Run:  tools/venv/bin/python analysis/benchmark/run_final_eval.py [--jobs 6]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))

import run_benchmark_v2 as rbv2                      # noqa: E402  (detectors, agg_block, process core)
from event_metrics_v2 import EventMatchConfig        # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-final"
RESULTS = REPO / "analysis" / "benchmark" / "results-final"
CFG = EventMatchConfig()   # protocol §3: 10B.2 defaults, adopted verbatim


def process_one(m: dict) -> list:
    assert m["split"] == "final", f"protocol violation: split {m['split']}"
    apath = STAGING / m["file"]
    gpath = STAGING / (m["file"] + ".gt.npy")
    h, x = rbv2._load_array_and_hash(apath)
    if m.get("sha256") and h != m["sha256"]:
        raise AssertionError(f"manifest mismatch {m['file']}: {h} != {m['sha256']}")
    gt = np.frombuffer(gpath.read_bytes(), dtype=np.uint8)
    preds = {
        "pcm-default": rbv2.pcm_default_predict(x),
        "candidate-fixed": rbv2.candidate_fixed_predict(x),
        "webrtc-agg2": rbv2.webrtc_predict(x, 2),
    }
    out = []
    for det, pred in preds.items():
        row = {"recording": m["id"], "condition": m["condition"], "split": "final",
               "detector": det, "seconds": m["seconds"], "gt_kind": m["gt_kind"]}
        row.update(rbv2.frame_metrics(pred, gt))
        row.update(rbv2.event_metrics_v2(pred, gt, cfg=CFG))
        out.append(row)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=6)
    args = ap.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    with ProcessPoolExecutor(max_workers=max(1, args.jobs)) as ex:
        for chunk in ex.map(process_one, entries, chunksize=8):
            rows.extend(chunk)

    fields = list(rows[0].keys())
    with open(RESULTS / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    groups = {}
    for r in rows:
        groups.setdefault((r["condition"], r["detector"]), []).append(r)
    summary = []
    for (cond, det), rs in sorted(groups.items()):
        lat_on = [r["onset_lat_ms_mean"] for r in rs if r["onset_lat_ms_mean"] is not None]
        lat_off = [r["offset_lat_ms_mean"] for r in rs if r["offset_lat_ms_mean"] is not None]
        summary.append({
            "condition": cond, "detector": det, "split": "final", "recordings": len(rs),
            "total_seconds": round(sum(r["seconds"] for r in rs), 1),
            "frame_f1_mean": round(float(np.mean([r["frame_f1"] for r in rs])), 4),
            "frame_recall_mean": round(float(np.mean([r["frame_recall"] for r in rs])), 4),
            "frame_precision_mean": round(float(np.mean([r["frame_precision"] for r in rs])), 4),
            "frame_fpr_mean": round(float(np.mean([r["frame_fpr"] for r in rs])), 4),
            "fp_frames_total": sum(r["fp_frames"] for r in rs),
            "false_positive_frames_per_hour": round(
                sum(r["fp_frames"] for r in rs) * 3600 / sum(r["seconds_eval"] for r in rs), 1),
            "fp_events_total": sum(r["fp_events"] for r in rs),
            "tp_events_total": sum(r["tp_events"] for r in rs),
            "fn_events_total": sum(r["fn_events"] for r in rs),
            "false_events_per_hour_pooled": round(
                sum(r["fp_events"] for r in rs) * 3600 / sum(r["seconds_eval"] for r in rs), 2),
            "event_precision_mean": round(float(np.mean([r["event_precision"] for r in rs])), 4),
            "event_recall_mean": round(float(np.mean([r["event_recall"] for r in rs])), 4),
            "event_f1_mean": round(float(np.mean([r["event_f1"] for r in rs])), 4),
            "false_active_ratio": rbv2.agg_block([r["false_active_ratio"] for r in rs]),
            "longest_false_activation_s": rbv2.agg_block([r["longest_false_activation_s"] for r in rs]),
            "stuck_on_records": sum(1 for r in rs if r["detector_stuck_on"]),
            "onset_latency_ms": rbv2.agg_block(lat_on),
            "offset_latency_ms": rbv2.agg_block(lat_off),
            "gt_too_short_dropped": sum(r["gt_too_short_dropped"] for r in rs),
            "one_to_many": sum(r["one_to_many"] for r in rs),
        })
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    flat = []
    for s in summary:
        r = dict(s)
        for k in ("false_active_ratio", "longest_false_activation_s", "onset_latency_ms", "offset_latency_ms"):
            b = r.pop(k)
            for kk, vv in b.items():
                r[f"{k}_{kk}"] = vv
        flat.append(r)
    with open(RESULTS / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
        w.writeheader()
        w.writerows(flat)
    print(f"final held-out eval: {len(entries)} recordings x 3 detectors -> {RESULTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
