#!/usr/bin/env python3
"""Phase 10B full-MUSAN evaluation addendum.

Adds noise-only / speech+noise conditions and the advanced candidate detector to the existing
Phase 5 protocol. Baseline (pcm-default), advanced (candidate-fixed, Phase 6 frozen params)
and WebRTC references are all evaluated with identical frames/metrics/splits. No threshold
tuning happens on the test split; the frozen parameters from Phase 6 are used as-is.
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from pcm_vad_model import PcmVadModel  # noqa: E402
from candidate_vad import CandidateVad, FRAME_LEN  # noqa: E402
from run_benchmark import webrtc_predict, metrics, latency_metrics  # noqa: E402
import webrtcvad  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared"
RESULTS = REPO / "analysis" / "benchmark" / "results-full"


def frames_of(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME_LEN
    return x[: n * FRAME_LEN].reshape(n, FRAME_LEN)


def pcm_default_predict(x: np.ndarray) -> np.ndarray:
    m = PcmVadModel(frame_len=FRAME_LEN, onset_thresh=1_000_000, offset_thresh=250_000)
    out = []
    for fr in frames_of(x).astype(np.int64):
        e = int((fr * fr).sum() >> 8)
        r = m._decide(e)
        out.append(1 if r.speech_active else 0)
    return np.array(out, dtype=np.uint8)


def candidate_predict(x: np.ndarray) -> np.ndarray:
    # Frozen Phase 6 parameters: onset=1e6, offset=250k, zcr_max=122, mod_shift=3, ema_shift=6.
    # Uses the bit-exact vectorized predictor verified against CandidateVad in Phase 6/7.
    from run_candidates import features_signbit, candidate_predict as cand_pred
    e, zcr = features_signbit(x)
    return cand_pred(e, zcr, 1_000_000, 250_000, zcr_max=122, mod_shift=3, ema_shift=6)


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = []
    for m_ in entries:
        x = np.load(STAGING / m_["file"])
        gt = np.frombuffer((STAGING / (m_["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        for name, pred in (
            ("pcm-default", pcm_default_predict(x)),
            ("candidate-fixed", candidate_predict(x)),
            ("webrtc-agg2", webrtc_predict(x, 2)),
        ):
            mm = metrics(pred, gt)
            mm.update(latency_metrics(pred, gt))
            mm.update(recording=m_["id"], condition=m_["condition"], split=m_["split"],
                      detector=name, seconds=m_["seconds"])
            rows.append(mm)
    with open(RESULTS / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    agg = {}
    for r in rows:
        agg.setdefault((r["condition"], r["detector"], r["split"]), []).append(r)
    summary = []
    for (cond, det, split), rs in sorted(agg.items()):
        summary.append({
            "condition": cond, "detector": det, "split": split, "recordings": len(rs),
            "total_seconds": round(sum(r["seconds"] for r in rs), 2),
            "f1_mean": round(float(np.mean([r["f1"] for r in rs])), 4),
            "f1_ci95": round(float(1.96 * np.std([r["f1"] for r in rs]) / np.sqrt(len(rs))), 4) if len(rs) > 1 else None,
            "recall_mean": round(float(np.mean([r["recall"] for r in rs])), 4),
            "precision_mean": round(float(np.mean([r["precision"] for r in rs])), 4),
            "fpr_mean": round(float(np.mean([r["fpr"] for r in rs])), 4),
            "false_alarms_per_hour_mean": round(float(np.mean([r["false_alarms_per_hour"] for r in rs])), 2),
            "onset_latency_ms_mean": (lambda v: round(float(np.mean(v)), 1) if v else None)([r["onset_latency_ms_mean"] for r in rs if r["onset_latency_ms_mean"] is not None]),
            "offset_latency_ms_mean": (lambda v: round(float(np.mean(v)), 1) if v else None)([r["offset_latency_ms_mean"] for r in rs if r["offset_latency_ms_mean"] is not None]),
            "clipped_speech_pct_mean": round(float(np.mean([r["clipped_speech_pct"] for r in rs])), 2),
        })
    with open(RESULTS / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"full evaluation: {len(entries)} recordings x 3 detectors -> {RESULTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
