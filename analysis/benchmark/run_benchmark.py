#!/usr/bin/env python3
"""Phase 5 baseline benchmark.

Runs the frozen detectors over the prepared corpus manifest and produces per-recording,
per-condition, and aggregate metric CSV/JSON. All detectors are pure software
(the bit-exact Python golden model = RTL behavior per Phase 3/4.2 differential evidence).

    ~/workspace/open-vad-rtl/tools/venv/bin/python analysis/benchmark/run_benchmark.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
from pcm_vad_model import PcmVadModel  # noqa: E402

import webrtcvad  # noqa: E402

STAGING = Path.home() / "workspace" / "_openvad_mig" / "datasets" / "prepared"
RESULTS = REPO / "analysis" / "benchmark" / "results"
FRAME = 256
SR = 16000


def frames_of(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME
    return x[: n * FRAME].reshape(n, FRAME)


def model_predict(x: np.ndarray, onset: int, offset: int) -> np.ndarray:
    """Golden-model decision path on precomputed frame energies (identical semantics:
    PcmVadModel.push computes the same energy and calls _decide)."""
    m = PcmVadModel(frame_len=FRAME, onset_thresh=onset, offset_thresh=offset)
    fr = frames_of(x).astype(np.int64)
    energies = (fr * fr).sum(axis=1) >> 8
    out = []
    for e in energies:
        r = m._decide(int(e))
        out.append(1 if r.speech_active else 0)
    return np.array(out, dtype=np.uint8)


def webrtc_predict(x: np.ndarray, aggressiveness: int) -> np.ndarray:
    """30 ms WebRTC frames, 10 ms hop, majority-vote resample to the 16 ms grid."""
    v = webrtcvad.Vad(aggressiveness)
    b = x.astype(np.int16).tobytes()
    n_windows = len(x) // FRAME
    out = np.zeros(n_windows, dtype=np.uint8)
    per_grid = 16 // 10 + 1          # 16 ms grid covered by 2-3 10 ms decisions
    for i in range(n_windows):
        start = i * FRAME
        votes = []
        for k in range(per_grid):
            ws = (start + k * 160) * 2          # 10 ms hop; byte offset = 2 bytes/sample
            we = ws + 960                       # 30 ms window = 480 samples = 960 bytes
            if we > len(b):
                break
            try:
                votes.append(1 if v.is_speech(b[ws:we], SR) else 0)
            except Exception:
                break
        out[i] = 1 if votes and sum(votes) * 2 > len(votes) else 0
    return out


def energy_predict(x: np.ndarray, thresh: int) -> np.ndarray:
    out = []
    for fr in frames_of(x):
        e = int((fr.astype(np.int64) ** 2).sum() >> 8)
        out.append(1 if e >= thresh else 0)
    return np.array(out, dtype=np.uint8)


def metrics(pred: np.ndarray, gt: np.ndarray) -> dict:
    n = min(len(pred), len(gt))
    p, g = pred[:n].astype(bool), gt[:n].astype(bool)
    tp = int(np.sum(p & g)); fp = int(np.sum(p & ~g))
    fn = int(np.sum(~p & g)); tn = int(np.sum(~p & ~g))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    seconds = n * FRAME / SR
    return {
        "frames": n, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
        "fnr": round(fn / (tp + fn), 4) if tp + fn else 0.0,
        "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0,
        "false_alarms_per_hour": round(fp * 3600 / seconds, 2) if seconds else 0.0,
    }


def segments(mask: np.ndarray):
    """Yield (start, end_exclusive) frame index pairs of runs of True."""
    out = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def latency_metrics(pred: np.ndarray, gt: np.ndarray) -> dict:
    """Onset/offset latency (ms) over matched segments and clipped speech.

    A predicted segment matches a ground-truth segment if the overlap is >= 50% of the
    shorter segment's length. Onset latency = pred_start - gt_start; offset latency =
    pred_end - gt_end (both in ms; positive = detector lags). Clipped speech = ground-truth
    speech frames not covered by any predicted segment.
    """
    ms = 16  # ms per frame
    ps, gs = segments(pred.astype(bool)), segments(gt.astype(bool))
    onsets, offsets = [], []
    for g0, g1 in gs:
        for p0, p1 in ps:
            ov = min(g1, p1) - max(g0, p0)
            if ov <= 0 or ov < 0.5 * min(g1 - g0, p1 - p0):
                continue
            onsets.append((p0 - g0) * ms)
            offsets.append((p1 - g1) * ms)
            break
    covered = np.zeros(len(gt), dtype=bool)
    for p0, p1 in ps:
        covered[p0:p1] = True
    missed = gt.astype(bool) & ~covered
    clipped_frames = int(missed.sum())
    return {
        "onset_latency_ms_mean": round(float(np.mean(onsets)), 1) if onsets else None,
        "offset_latency_ms_mean": round(float(np.mean(offsets)), 1) if offsets else None,
        "matched_segments": len(onsets),
        "gt_segments": len(gs),
        "clipped_speech_frames": clipped_frames,
        "clipped_speech_pct": round(100.0 * clipped_frames / max(1, int(gt.sum())), 2),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    manifest_path = STAGING / "manifest.jsonl"
    entries = [json.loads(l) for l in manifest_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    # verify manifest integrity
    for m in entries:
        got = sha256_file(STAGING / m["file"])
        assert got == m["sha256"], f"manifest mismatch {m['file']}"

    # frozen configurations; pcm-tuned parameters come from dev-only tuning (tune_dev.py)
    configs = [
        ("pcm-default", lambda x: model_predict(x, 1_000_000, 250_000)),
        ("webrtc-agg2", lambda x: webrtc_predict(x, 2)),
        ("webrtc-agg3", lambda x: webrtc_predict(x, 3)),
        ("energy-only", lambda x: energy_predict(x, 1_000_000)),
    ]
    fp = RESULTS / "frozen-params.json"
    if fp.exists():
        frozen = json.loads(fp.read_text(encoding="utf-8"))
        configs.insert(1, ("pcm-tuned", lambda x, o=frozen["onset_thresh"], q=frozen["offset_thresh"]: model_predict(x, o, q)))

    rows = []
    for m in entries:
        x = np.load(STAGING / m["file"])
        gt = np.frombuffer((STAGING / (m["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        for name, fn in configs:
            pred = fn(x)
            mm = metrics(pred, gt)
            mm.update(latency_metrics(pred, gt))
            mm.update(recording=m["id"], condition=m["condition"], split=m["split"],
                      detector=name, seconds=m["seconds"])
            rows.append(mm)

    with open(RESULTS / "per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # aggregate per condition x detector x split
    agg = {}
    for r in rows:
        key = (r["condition"], r["detector"], r["split"])
        agg.setdefault(key, []).append(r)
    summary = []
    for (cond, det, split), rs in sorted(agg.items()):
        f1s = [r["f1"] for r in rs]
        recs = [r["recall"] for r in rs]
        precs = [r["precision"] for r in rs]
        fpah = [r["false_alarms_per_hour"] for r in rs]
        onsets = [r["onset_latency_ms_mean"] for r in rs if r["onset_latency_ms_mean"] is not None]
        offsets = [r["offset_latency_ms_mean"] for r in rs if r["offset_latency_ms_mean"] is not None]
        entry = {
            "condition": cond, "detector": det, "split": split,
            "recordings": len(rs), "total_seconds": round(sum(r["seconds"] for r in rs), 2),
            "f1_mean": round(float(np.mean(f1s)), 4),
            "f1_ci95": round(float(1.96 * np.std(f1s) / np.sqrt(len(f1s))), 4) if len(rs) > 1 else None,
            "recall_mean": round(float(np.mean(recs)), 4),
            "precision_mean": round(float(np.mean(precs)), 4),
            "fpr_mean": round(float(np.mean([r["fpr"] for r in rs])), 4),
            "false_alarms_per_hour_mean": round(float(np.mean(fpah)), 2),
            "onset_latency_ms_mean": round(float(np.mean(onsets)), 1) if onsets else None,
            "offset_latency_ms_mean": round(float(np.mean(offsets)), 1) if offsets else None,
            "clipped_speech_pct_mean": round(float(np.mean([r["clipped_speech_pct"] for r in rs])), 2),
        }
        summary.append(entry)
    with open(RESULTS / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()))
        w.writeheader()
        w.writerows(summary)
    with open(RESULTS / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    # machine-readable fingerprint of inputs
    with open(RESULTS / "manifest-fingerprint.txt", "w", encoding="utf-8") as f:
        f.write(hashlib.sha256(manifest_path.read_bytes()).hexdigest() + "  manifest.jsonl\n")
        f.write(f"entries={len(entries)}\n")
    print(f"evaluated {len(entries)} recordings x {len(configs)} detectors; summary at {RESULTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
