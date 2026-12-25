#!/usr/bin/env python3
"""Phase 10B.4 exploration (dev split only): baseline metrics + ZCR/energy feature stats.

Not part of the frozen metric stack; produces evidence for Hybrid design choices.
Outputs: analysis/benchmark/results-hybrid-10b.4/explore-baseline.json,
         analysis/benchmark/results-hybrid-10b.4/explore-features.json
Run: tools/venv/bin/python analysis/benchmark/hybrid_explore.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
sys.path.insert(0, str(REPO / "model"))

from event_metrics_v2 import EventMatchConfig, event_metrics_v2, frame_metrics  # noqa: E402
from pcm_vad_model import PcmVadModel  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared-hybrid-dev"
OUT = REPO / "analysis" / "benchmark" / "results-hybrid-10b.4"
FRAME = 256
SR = 16000


def frames_of(x):
    n = len(x) // FRAME
    return x[: n * FRAME].reshape(n, FRAME)


def feats(x):
    fr = frames_of(x).astype(np.int64)
    energy = (fr * fr).sum(axis=1) >> 8
    sign = (fr < 0)
    zcr = (sign[:, 1:] != sign[:, :-1]).sum(axis=1).astype(np.int32)
    return energy, zcr


def baseline_predict(energy):
    m = PcmVadModel(frame_len=FRAME, onset_thresh=1_000_000, offset_thresh=250_000)
    return np.array([1 if m._decide(int(e)).speech_active else 0 for e in energy], dtype=np.uint8)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    cfg = EventMatchConfig()
    base_rows = []
    # feature probes accumulated per condition
    probe = {}
    for i, e in enumerate(ents):
        x = np.load(STAGING / e["file"])
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        energy, zcr = feats(x)
        pred = baseline_predict(energy)
        fr = frame_metrics(pred, gt)
        ev = event_metrics_v2(pred, gt, cfg=cfg)
        row = {"id": e["id"], "condition": e["condition"], "seconds": e["seconds"]}
        row.update(fr); row.update(ev)
        base_rows.append(row)
        # activation runs
        d = np.diff(np.concatenate([[0], pred, [0]]))
        starts = np.where(d == 1)[0]; ends = np.where(d == -1)[0]
        lens = ends - starts
        c = probe.setdefault(e["condition"], {"runs": [], "zcr_active": [], "e_active": [], "zcr_inactive": [], "steady_active": 0, "active_frames": 0, "n": 0, "secs": 0.0})
        c["n"] += 1; c["secs"] += e["seconds"]
        if len(lens):
            c["runs"].extend(int(v) for v in lens)
        act = pred.astype(bool)
        c["active_frames"] += int(act.sum())
        c["total_frames"] = c.get("total_frames", 0) + int(len(pred))
        if act.any():
            c["zcr_active"].append(zcr[act])
            c["e_active"].append(energy[act])
        if (~act).any():
            c["zcr_inactive"].append(zcr[~act])
        if i % 200 == 0:
            print(f"{i}/{len(ents)}", flush=True)

    # baseline summary
    by = {}
    for r in base_rows:
        by.setdefault(r["condition"], []).append(r)
    summ = {}
    for cond, rs in sorted(by.items()):
        summ[cond] = {
            "n": len(rs),
            "event_f1_mean": round(float(np.mean([r["event_f1"] for r in rs])), 4),
            "event_recall_mean": round(float(np.mean([r["event_recall"] for r in rs])), 4),
            "event_precision_mean": round(float(np.mean([r["event_precision"] for r in rs])), 4),
            "fa_per_hour": round(sum(r["fp_events"] for r in rs) * 3600 / sum(r["seconds_eval"] for r in rs), 2),
            "frame_recall_mean": round(float(np.mean([r["frame_recall"] for r in rs])), 4),
            "frame_fpr_mean": round(float(np.mean([r["frame_fpr"] for r in rs])), 4),
            "stuck_on": int(sum(1 for r in rs if r["detector_stuck_on"])),
            "tp_events": int(sum(r["tp_events"] for r in rs)),
            "fp_events": int(sum(r["fp_events"] for r in rs)),
            "fn_events": int(sum(r["fn_events"] for r in rs)),
            "onset_lat_mean": round(float(np.mean([r["onset_lat_ms_mean"] for r in rs if r["onset_lat_ms_mean"] is not None])), 2) if any(r["onset_lat_ms_mean"] is not None for r in rs) else None,
            "onset_lat_p95_rec": round(float(np.percentile([r["onset_lat_ms_p95"] for r in rs if r["onset_lat_ms_p95"] is not None], 95)), 2) if any(r["onset_lat_ms_p95"] is not None for r in rs) else None,
            "longest_fa_worst": round(float(max(r["longest_false_activation_s"] or 0 for r in rs)), 2),
        }
    (OUT / "explore-baseline.json").write_text(json.dumps({"summary": summ, "rows": base_rows}, indent=2), encoding="utf-8")
    print("baseline summary:")
    for k, v in summ.items():
        print(" ", k, v)

    # feature stats per condition
    fstats = {}
    for cond, c in sorted(probe.items()):
        za = np.concatenate(c["zcr_active"]) if c["zcr_active"] else np.array([0])
        zi = np.concatenate(c["zcr_inactive"]) if c["zcr_inactive"] else np.array([0])
        ea = np.concatenate(c["e_active"]) if c["e_active"] else np.array([0])
        runs = np.array(c["runs"]) if c["runs"] else np.array([0])
        fstats[cond] = {
            "n": c["n"], "secs": round(c["secs"], 1),
            "active_frac": round(float(c["active_frames"]) / max(1, c.get("total_frames", 1)), 4),
            "zcr_active_p10_p50_p90": [round(float(np.percentile(za, p)), 1) for p in (10, 50, 90)],
            "zcr_inactive_p50_p90": [round(float(np.percentile(zi, p)), 1) for p in (50, 90)],
            "energy_active_p10_p50_p90": [round(float(np.percentile(ea, p)), 0) for p in (10, 50, 90)],
            "run_len_frames_p50_p90_p99_max": [int(np.percentile(runs, p)) for p in (50, 90, 99)] + [int(runs.max())],
        }
    (OUT / "explore-features.json").write_text(json.dumps(fstats, indent=2), encoding="utf-8")
    print("feature stats:")
    for k, v in fstats.items():
        print(" ", k, v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
