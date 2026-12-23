#!/usr/bin/env python3
"""Tune PCM VAD thresholds on the DEV split only; freeze and write frozen-params.json.

Objective: maximize mean dev F1; tie-break toward fewer false alarms/hour (higher is better
score tuple (f1, -fa/h)). The decision FSM is the same algorithm as model/pcm_vad_model.py
(bit-exact fixed point) applied to precomputed per-frame energies for speed.

Grid: onset in GRID_ONSET, offset = onset * ratio for ratio in GRID_RATIO (all legal under
the Phase 4.2 contract: 0 <= offset <= onset <= 2^31-1).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from run_benchmark import STAGING, FRAME, metrics  # noqa: E402

GRID_ONSET = [100_000, 250_000, 500_000, 1_000_000, 2_000_000]
GRID_RATIO = [1.0, 0.5, 0.25]


def energies_of(x: np.ndarray) -> np.ndarray:
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    return (fr * fr).sum(axis=1) >> 8


def fsm_predict(energies: np.ndarray, onset: int, offset: int) -> np.ndarray:
    state = 0
    onset_cnt = 0
    quiet_cnt = 0
    out = np.zeros(len(energies), dtype=np.uint8)
    for i, e in enumerate(energies):
        if state == 0:
            if e >= onset:
                if onset_cnt == 2:          # ONSET_FRAMES=3 default
                    onset_cnt = 0
                    quiet_cnt = 0
                    state = 1
                else:
                    onset_cnt += 1
            else:
                onset_cnt = 0
        else:
            if e < offset:
                if quiet_cnt == 4:          # OFFSET_FRAMES=5 default
                    onset_cnt = 0
                    quiet_cnt = 0
                    state = 0
                else:
                    quiet_cnt += 1
            else:
                quiet_cnt = 0
        out[i] = state
    return out


def main() -> int:
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    dev = [e for e in entries if e["split"] == "dev"]
    cached = []
    for e in dev:
        x = np.load(STAGING / e["file"])
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        cached.append((energies_of(x), gt))

    best = None
    for onset in GRID_ONSET:
        for ratio in GRID_RATIO:
            offset = int(onset * ratio)
            f1s, fpah = [], []
            for en, gt in cached:
                m = metrics(fsm_predict(en, onset, offset), gt)
                f1s.append(m["f1"])
                fpah.append(m["false_alarms_per_hour"])
            score = (round(float(np.mean(f1s)), 4), -round(float(np.mean(fpah)), 2))
            print(f"onset={onset:>9} ratio={ratio:<5} f1={score[0]:.4f} fa/h={-score[1]:.2f}")
            if best is None or score > best[0]:
                best = (score, onset, offset)
    print(f"FROZEN: onset={best[1]} offset={best[2]} (dev f1={best[0][0]}, fa/h={-best[0][1]})")
    out = REPO / "analysis" / "benchmark" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "frozen-params.json").write_text(
        json.dumps({"onset_thresh": best[1], "offset_thresh": best[2],
                    "tuned_on": "dev split only", "dev_f1_mean": best[0][0]}, indent=2),
        encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
