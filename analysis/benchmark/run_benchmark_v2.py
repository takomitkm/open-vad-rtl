#!/usr/bin/env python3
"""Phase 10B.2 benchmark v2 (EVAL-3/EVAL-4).

Runs the three detectors (baseline golden model, advanced candidate frozen params,
WebRTC agg2) over the v2 corpus (`prepared-v2`, fixed ground truth) with the v2 metric
stack: frame-level metrics (canonical `false_positive_frames_per_hour`) AND configurable
event-level metrics (merging, short-event rules, one-to-one matching, stuck-on views).

Rules honored:
 - identical audio/labels/matching rules for all detectors;
 - WebRTC keeps its audited 16 kHz / 30 ms / 10 ms-hop configuration (documented adapter);
 - NO tuning on the test split (frozen params only);
 - dev/test reported separately; per-recording rows preserved.

I/O design (this storage shows slow large-file reads): each audio file is read EXACTLY ONCE,
its bytes feed BOTH the SHA-256 integrity check and the numpy array decode (no separate
full-corpus hashing pass), and files are processed in a small process pool so disk waits
overlap CPU. Default 4 workers (tunable via --jobs) to avoid overloading a constrained host.

Aggregates per (condition, detector, split):
 - means, medians, P95 and worst sample for the key event metrics (not just the mean);
 - stuck-on recording counts.

Output: analysis/benchmark/results-v2/{per-recording.csv,summary.csv,summary.json}
Run:  ~/workspace/open-vad-rtl/tools/venv/bin/python analysis/benchmark/run_benchmark_v2.py [--jobs N] [--no-verify]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))

from pcm_vad_model import PcmVadModel                       # noqa: E402
from candidate_vad import FRAME_LEN                          # noqa: E402
from run_benchmark import webrtc_predict                    # noqa: E402
from event_metrics_v2 import (EventMatchConfig, event_metrics_v2,  # noqa: E402
                              frame_metrics)
from run_candidates import features_signbit, candidate_predict  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-v2"
RESULTS = REPO / "analysis" / "benchmark" / "results-v2"
SR = 16000
CFG = EventMatchConfig()


def frames_of(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME_LEN
    return x[: n * FRAME_LEN].reshape(n, FRAME_LEN)


def pcm_default_predict(x: np.ndarray) -> np.ndarray:
    m = PcmVadModel(frame_len=FRAME_LEN, onset_thresh=1_000_000, offset_thresh=250_000)
    fr = frames_of(x).astype(np.int64)
    e = (fr * fr).sum(axis=1) >> 8
    return np.array([1 if m._decide(int(v)).speech_active else 0 for v in e], dtype=np.uint8)


def candidate_fixed_predict(x: np.ndarray) -> np.ndarray:
    e, zcr = features_signbit(x)
    return candidate_predict(e, zcr, 1_000_000, 250_000, zcr_max=122, mod_shift=3, ema_shift=6)


def agg_block(vals):
    v = np.asarray([x for x in vals if x is not None], dtype=float)
    if not len(v):
        return {"mean": None, "median": None, "p95": None, "worst": None}
    if len(v) <= 1:
        return {"mean": round(float(v[0]), 4), "median": round(float(v[0]), 4),
                "p95": round(float(v[0]), 4), "worst": round(float(v[0]), 4)}
    return {"mean": round(float(np.mean(v)), 4), "median": round(float(np.median(v)), 4),
            "p95": round(float(np.percentile(v, 95)), 4),
            "worst": round(float(np.max(v)), 4)}


def _load_array_and_hash(path: Path):
    """Single read: bytes -> (sha256hex, ndarray)."""
    data = path.read_bytes()
    h = hashlib.sha256(data).hexdigest()
    arr = np.load(io.BytesIO(data))
    return h, arr


def process_one(m: dict) -> list:
    apath = STAGING / m["file"]
    gpath = STAGING / (m["file"] + ".gt.npy")
    h, x = _load_array_and_hash(apath)
    if m.get("sha256") and h != m["sha256"]:
        raise AssertionError(f"manifest mismatch {m['file']}: {h} != {m['sha256']}")
    gt = np.frombuffer(gpath.read_bytes(), dtype=np.uint8)
    out = []
    preds = {
        "pcm-default": pcm_default_predict(x),
        "candidate-fixed": candidate_fixed_predict(x),
        "webrtc-agg2": webrtc_predict(x, 2),
    }
    for det, pred in preds.items():
        fr = frame_metrics(pred, gt)
        ev = event_metrics_v2(pred, gt, cfg=CFG)
        row = {"recording": m["id"], "condition": m["condition"], "split": m["split"],
               "detector": det, "seconds": m["seconds"], "gt_kind": m["gt_kind"]}
        row.update(fr)
        row.update(ev)
        out.append(row)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    args = ap.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
               if l.strip()]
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
        groups.setdefault((r["condition"], r["detector"], r["split"]), []).append(r)
    summary = []
    for (cond, det, split), rs in sorted(groups.items()):
        lat_on = [r["onset_lat_ms_mean"] for r in rs if r["onset_lat_ms_mean"] is not None]
        summary.append({
            "condition": cond, "detector": det, "split": split, "recordings": len(rs),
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
            "false_active_ratio": agg_block([r["false_active_ratio"] for r in rs]),
            "longest_false_activation_s": agg_block([r["longest_false_activation_s"] for r in rs]),
            "stuck_on_records": sum(1 for r in rs if r["detector_stuck_on"]),
            "onset_latency_ms": agg_block(lat_on),
            "gt_too_short_dropped": sum(r["gt_too_short_dropped"] for r in rs),
            "one_to_many": sum(r["one_to_many"] for r in rs),
        })
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    flat = []
    for s in summary:
        r = dict(s)
        for k in ("false_active_ratio", "longest_false_activation_s", "onset_latency_ms"):
            b = r.pop(k)
            for kk, vv in b.items():
                r[f"{k}_{kk}"] = vv
        flat.append(r)
    with open(RESULTS / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
        w.writeheader()
        w.writerows(flat)
    print(f"benchmark v2: {len(entries)} recordings x 3 detectors -> {RESULTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
