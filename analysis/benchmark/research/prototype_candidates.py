#!/usr/bin/env python3
"""Phase 6 prototype: evaluate candidate VAD features on the DEV split only.

Candidates are float prototypes for research; the selected one is later re-implemented
as a bit-exact fixed-point model (model/candidate_vad.py).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "analysis" / "benchmark"))
from run_benchmark import STAGING, FRAME, metrics  # noqa: E402


def features(x: np.ndarray) -> dict:
    n = len(x) // FRAME
    fr = x[: n * FRAME].reshape(n, FRAME).astype(np.int64)
    e = ((fr * fr).sum(axis=1) >> 8).astype(np.float64)
    zcr = (np.diff(np.sign(fr), axis=1) != 0).sum(axis=1).astype(np.int32)
    return {"e": e, "zcr": zcr}


def fsm(e, zcr, onset, offset, zcr_max, mode="zcr"):
    state = 0
    oc = 0
    qc = 0
    out = np.zeros(len(e), dtype=np.uint8)
    nf = 0.0
    ema = e[0] if len(e) else 0.0
    for i in range(len(e)):
        ev = e[i]
        zv = zcr[i]
        if mode == "zcr":
            speech_ok = (ev >= onset) and (zv <= zcr_max)
            quiet_ok = (ev < offset) or (zv > zcr_max)
        elif mode == "adapt":
            # bounded attack/release noise floor
            if ev < nf:
                nf -= (nf - ev) / 4.0
            else:
                nf += (ev - nf) / 32.0
            speech_ok = (ev > nf * onset) and (zv <= zcr_max)
            quiet_ok = (ev < nf * offset) or (zv > zcr_max)
        elif mode == "mod":
            speech_ok = (ev > ema * onset) and (zv <= zcr_max)
            quiet_ok = (ev < ema * offset) or (zv > zcr_max)
            ema += (ev - ema) / 32.0
        else:
            raise ValueError(mode)
        if state == 0:
            if speech_ok:
                if oc == 2:
                    oc = 0; qc = 0; state = 1
                else:
                    oc += 1
            else:
                oc = 0
        else:
            if quiet_ok:
                if qc == 4:
                    oc = 0; qc = 0; state = 0
                else:
                    qc += 1
            else:
                qc = 0
        out[i] = state
    return out


def main() -> int:
    entries = [json.loads(l) for l in (STAGING / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    dev = [e for e in entries if e["split"] == "dev"]
    feats, gts, conds = [], [], []
    for e in dev:
        x = np.load(STAGING / e["file"])
        gt = np.frombuffer((STAGING / (e["file"] + ".gt.npy")).read_bytes(), dtype=np.uint8)
        feats.append(features(x))
        gts.append(gt)
        conds.append(e["condition"])
    print("dev recordings", len(dev))

    def score(preds, split_filter=None):
        f1s = []
        fprs = []
        for p, g, c in zip(preds, gts, conds):
            if split_filter and c not in split_filter:
                continue
            m = metrics(p, g)
            f1s.append(m["f1"])
            fprs.append(m["fpr"])
        return float(np.mean(f1s)), float(np.mean(fprs))

    # Evaluate candidate modes on dev
    for mode in ("zcr", "adapt", "mod"):
        if mode == "zcr":
            grid = [(o, int(o * r), z) for o in (500_000, 1_000_000, 2_000_000)
                    for r in (0.25, 0.5) for z in (110, 116, 122, 255)]
        elif mode == "adapt":
            grid = [(o, int(o * 0.5), z) for o in (2.0, 3.0, 4.0) for z in (110, 116, 122, 255)]
        else:
            grid = [(o, int(o * 0.8), z) for o in (1.05, 1.2, 1.4) for z in (110, 116, 122, 255)]
        best = None
        for onset, offset, zmax in grid:
            preds = [fsm(f["e"], f["zcr"], onset, offset, zmax, mode) for f in feats]
            f1_clean, _ = score(preds, {"clean"})
            f1_all, fpr_all = score(preds)
            f1_music_fpr = score(preds, {"music-only"})[1]
            key = (round(f1_clean, 4), round(f1_all, 4), -round(f1_music_fpr, 4))
            if best is None or key > best[0]:
                best = (key, onset, offset, zmax, f1_clean, f1_all, f1_music_fpr)
        k, on, off, zmax, f1c, f1a, fprm = best
        print(f"BEST {mode}: onset={on} offset={off} zmax={zmax} f1_clean={f1c:.4f} f1_all={f1a:.4f} music_fpr={fprm:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
