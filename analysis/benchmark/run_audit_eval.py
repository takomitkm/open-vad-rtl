#!/usr/bin/env python3
"""Phase 10B.1 Part A audit evaluation.

Recomputes, from the ORIGINAL prepared manifest and frozen detectors (no re-tuning, same
dev/test split), the separated metric families:
  - frame-level confusion (tp/fp/fn/tn) + precision/recall/F1/FPR
  - event-level detection precision/recall, false speech events/hour, missed speech events
  - false-positive frame fraction, onset/offset latency
Writes results-audit/ (new; does not touch historical results/ or results-full/).
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
import numpy as np
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model")); sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from pcm_vad_model import PcmVadModel            # noqa: E402
from candidate_vad import CandidateVad, FRAME_LEN # noqa: E402
from run_benchmark import webrtc_predict, metrics, latency_metrics  # noqa: E402
from event_metrics import event_metrics           # noqa: E402
from run_benchmark_full import pcm_default_predict, candidate_predict  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared"
RESULTS = REPO / "analysis" / "benchmark" / "results-audit"

def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    ents = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    for e in ents:
        x = np.load(STAGING / e["file"])
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        secs = len(gt) * FRAME_LEN / 16000.0   # evaluated-frame wall time (consistent denominator)
        preds = {
            "pcm-default": pcm_default_predict(x),
            "candidate-fixed": candidate_predict(x),
            "webrtc-agg2": webrtc_predict(x, 2),
        }
        for name, pred in preds.items():
            fr = metrics(pred, gt)
            fr.update(latency_metrics(pred, gt))
            ev = event_metrics(pred, gt)
            # corrected frame FA/hour using evaluated seconds
            fr["false_alarms_per_hour_frame"] = round(fr["fp"] * 3600 / secs, 1) if secs else 0.0
            fr.pop("false_alarms_per_hour", None)
            row = {"recording": e["id"], "condition": e["condition"], "split": e["split"],
                   "detector": name, "seconds": round(secs, 3)}
            row.update(fr); row.update(ev)
            rows.append(row)
    fields = list(rows[0].keys())
    with open(RESULTS / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    # aggregate
    agg = {}
    for r in rows:
        agg.setdefault((r["condition"], r["detector"], r["split"]), []).append(r)
    summ = []
    for (cond, det, split), rs in sorted(agg.items()):
        summ.append({
            "condition": cond, "detector": det, "split": split, "recordings": len(rs),
            "total_seconds": round(sum(r["seconds"] for r in rs), 1),
            "frame_f1": round(float(np.mean([r["f1"] for r in rs])), 4),
            "frame_recall": round(float(np.mean([r["recall"] for r in rs])), 4),
            "frame_precision": round(float(np.mean([r["precision"] for r in rs])), 4),
            "frame_fpr": round(float(np.mean([r["fpr"] for r in rs])), 4),
            "fp_frames_total": sum(r["fp_frames"] for r in rs),
            "fp_frame_fraction": round(float(np.mean([r["false_positive_frame_fraction"] for r in rs])), 4),
            "frame_FA_per_hour": round(sum(r["fp_frames"] for r in rs) * 3600 / sum(r["seconds"] for r in rs), 1),
            "fp_events_total": sum(r["fp_event"] for r in rs),
            "event_FA_per_hour": round(sum(r["fp_event"] for r in rs) * 3600 / sum(r["seconds"] for r in rs), 2),
            "event_precision": round(float(np.mean([r["event_precision"] for r in rs])), 4),
            "event_recall": round(float(np.mean([r["event_recall"] for r in rs])), 4),
            "missed_speech_events": sum(r["missed_speech_events"] for r in rs),
            "onset_latency_ms_mean": (lambda v: round(float(np.mean(v)),1) if v else None)([r["onset_latency_ms_mean"] for r in rs if r["onset_latency_ms_mean"] is not None]),
            "offset_latency_ms_mean": (lambda v: round(float(np.mean(v)),1) if v else None)([r["offset_latency_ms_mean"] for r in rs if r["offset_latency_ms_mean"] is not None]),
        })
    with open(RESULTS / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summ[0].keys())); w.writeheader(); w.writerows(summ)
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summ, f, indent=2)
    print(f"audit eval: {len(ents)} recordings x 3 detectors -> {RESULTS}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
