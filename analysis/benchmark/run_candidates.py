#!/usr/bin/env python3
"""Phase 6 candidate evaluation and ablation on the prepared corpus.

- Tunes the candidate on the DEV split only (frozen params written to results/).
- Evaluates frozen candidate and baseline pcm-default on DEV and TEST splits.
- Verifies the vectorized fixed-point predictor is bit-exact with model/candidate_vad.py
  on a subset of recordings.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "model"))
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from candidate_vad import CandidateVad, FRAME_LEN  # noqa: E402
from run_benchmark import STAGING, metrics, latency_metrics  # noqa: E402

RESULTS = REPO / "analysis" / "benchmark" / "results"


def features_signbit(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = len(x) // FRAME_LEN
    fr = x[: n * FRAME_LEN].reshape(n, FRAME_LEN).astype(np.int64)
    e = (fr * fr).sum(axis=1) >> 8
    zcr = ((fr[:, 1:] < 0) != (fr[:, :-1] < 0)).sum(axis=1)
    return e, zcr


def candidate_predict(e: np.ndarray, zcr: np.ndarray, onset: int, offset: int,
                      zcr_max: int, mod_shift: int = 3, ema_shift: int = 6,
                      onset_frames: int = 3, offset_frames: int = 5) -> np.ndarray:
    state = 0; oc = 0; qc = 0
    zema = None; eema = None
    out = np.zeros(len(e), dtype=np.uint8)
    for i in range(len(e)):
        ev = int(e[i]); zv = int(zcr[i])
        if zema is None:
            zema = zv << 8; eema = ev << 8
        else:
            zema += ((zv << 8) - zema) >> ema_shift
            eema += ((ev << 8) - eema) >> ema_shift
        eema_i = eema >> 8
        steady = abs(ev - eema_i) <= (eema_i >> mod_shift)
        music_like = (zema > (zcr_max << 8)) and steady
        if state == 0:
            if ev >= onset and not music_like:
                if oc == onset_frames - 1:
                    oc = 0; qc = 0; state = 1
                else:
                    oc += 1
            else:
                oc = 0
        else:
            if ev < offset or music_like:
                if qc == offset_frames - 1:
                    oc = 0; qc = 0; state = 0
                else:
                    qc += 1
            else:
                qc = 0
        out[i] = state
    return out


def verify_bit_exact(entries, feats) -> int:
    """Compare CandidateVad.process_frame outputs with vectorized predictor on short clips."""
    checked = 0
    for e in entries:
        if e["split"] != "dev" or e["condition"] != "clean":
            continue
        x = np.load(STAGING / e["file"])
        frames = x[: (len(x) // FRAME_LEN) * FRAME_LEN].reshape(-1, FRAME_LEN)
        if len(frames) > 400:
            continue
        m = CandidateVad()
        vec = candidate_predict(*feats[e["id"]], onset=1_000_000, offset=250_000,
                                zcr_max=125, mod_shift=3, ema_shift=6)
        for i, fr in enumerate(frames):
            r = m.process_frame([int(s) for s in fr])
            assert r.speech_active == bool(vec[i]), f"bit-exact mismatch {e['id']} frame {i}"
            checked += 1
        if checked >= 2000:
            break
    print(f"bit-exact verification frames={checked}")
    return checked


def eval_config(entries, feats, split, detector, fn):
    rows = []
    for e in entries:
        if e["split"] != split:
            continue
        pred = fn(e)
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        m = metrics(pred, gt)
        m.update(latency_metrics(pred, gt))
        m.update(recording=e["id"], condition=e["condition"], split=split,
                 detector=detector, seconds=e["seconds"])
        rows.append(m)
    return rows


def aggregate(rows):
    out = {}
    for r in rows:
        out.setdefault((r["condition"], r["detector"], r["split"]), []).append(r)
    summary = []
    for (cond, det, split), rs in sorted(out.items()):
        f1s = [x["f1"] for x in rs]
        summary.append({
            "condition": cond, "detector": det, "split": split,
            "recordings": len(rs),
            "f1_mean": round(float(np.mean(f1s)), 4),
            "recall_mean": round(float(np.mean([x["recall"] for x in rs])), 4),
            "precision_mean": round(float(np.mean([x["precision"] for x in rs])), 4),
            "fpr_mean": round(float(np.mean([x["fpr"] for x in rs])), 4),
            "false_alarms_per_hour_mean": round(float(np.mean([x["false_alarms_per_hour"] for x in rs])), 2),
        })
    return summary


def main() -> int:
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    # compute features once
    feats = {}
    for e in entries:
        x = np.load(STAGING / e["file"])
        feats[e["id"]] = features_signbit(x)
    print("features computed", len(feats))

    verify_bit_exact(entries, feats)

    # DEV-only tuning: grid over zcr_max and mod_shift; objective maximize (clean_f1 - music_fpr)
    dev = [e for e in entries if e["split"] == "dev"]
    best = None
    for zcr_max in (118, 122, 125):
        for mod_shift in (3, 4):
            preds = {e["id"]: candidate_predict(*feats[e["id"]], 1_000_000, 250_000,
                                               zcr_max=zcr_max, mod_shift=mod_shift) for e in dev}
            def m_of(cond):
                rs = []
                for e in dev:
                    if e["condition"] != cond:
                        continue
                    gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
                    rs.append(metrics(preds[e["id"]], gt))
                return float(np.mean([r["f1"] for r in rs])), float(np.mean([r["fpr"] for r in rs])), float(np.mean([r["false_alarms_per_hour"] for r in rs]))
            c = m_of("clean"); m = m_of("music-only")
            score = round(c[0] - m[1], 4)
            print(f"tune zcr_max={zcr_max} mod_shift={mod_shift} cleanF1={c[0]:.4f} musicFPR={m[1]:.4f} FA/h={m[2]:.0f} score={score}")
            if best is None or score > best[0]:
                best = (score, zcr_max, mod_shift)
    _, zcr_max, mod_shift = best
    print(f"FROZEN candidate: onset=1000000 offset=250000 zcr_max={zcr_max} mod_shift={mod_shift} ema_shift=6")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "candidate-frozen-params.json").write_text(json.dumps({
        "onset_thresh": 1_000_000, "offset_thresh": 250_000,
        "zcr_max": zcr_max, "mod_shift": mod_shift, "ema_shift": 6,
        "onset_frames": 3, "offset_frames": 5, "tuned_on": "dev split only",
    }, indent=2), encoding="utf-8")

    # Evaluate frozen candidate and baseline on dev + test
    from run_benchmark import model_predict
    rows = []
    for split in ("dev", "test"):
        rows += eval_config(entries, feats, split, "candidate-fixed",
                            lambda e: candidate_predict(*feats[e["id"]], 1_000_000, 250_000,
                                                        zcr_max=zcr_max, mod_shift=mod_shift))
        for e in entries:
            if e["split"] != split:
                continue
            x = np.load(STAGING / e["file"])
            gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
            pred = model_predict(x, 1_000_000, 250_000)
            m = metrics(pred, gt)
            m.update(latency_metrics(pred, gt))
            m.update(recording=e["id"], condition=e["condition"], split=split,
                     detector="pcm-default", seconds=e["seconds"])
            rows.append(m)

    with open(RESULTS / "candidate-per-recording.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    summary = aggregate(rows)
    with open(RESULTS / "candidate-summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    with open(RESULTS / "candidate-summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("wrote candidate results")
    return 0


if __name__ == "__main__":
    sys.exit(main())
